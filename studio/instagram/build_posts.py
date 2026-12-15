#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""C.F.D.L. — generador de publicaciones para Instagram.

ENTRADA   posts/<id>.json      un brief por publicación (JSON, escrito a mano)
SALIDA    out/<id>/01.png      la imagen (o varias, si es carrusel)
          out/<id>/caption.txt el texto que acompaña a la imagen
          out/<id>/alt.txt     el texto alternativo, una línea por lámina
          out/index.html       entrada y salida enfrentadas, para revisar

Una publicación son SIEMPRE dos cosas: imagen y texto. El generador escribe las
dos; si el brief no trae texto, emite un andamio marcado [PENDIENTE] y el
linter no deja pasar la publicación hasta que alguien lo escriba.

Sólo biblioteca estándar: aquí no hay Pillow, ImageMagick ni PyYAML. Por eso
los datos son JSON y todo el tratamiento de imagen ocurre en CSS/SVG en el
momento del render. El diseño vive en src/_shared.css, no en este archivo:
este archivo emite estructura y propiedades personalizadas.

    python3 build_posts.py --lint --verificar --indice
    bash render.sh
"""
import os, sys, json, glob, re, html, datetime, copy

HERE  = os.path.dirname(os.path.abspath(__file__))
RAIZ  = os.path.normpath(os.path.join(HERE, "..", ".."))
SRC   = os.path.join(HERE, "src")
OUT   = os.path.join(HERE, "out")
POSTS = os.path.join(HERE, "posts")
EJEM  = os.path.join(HERE, "ejemplos")
CAL   = os.path.join(RAIZ, "content", "events", "calendario-eventos.md")

# ── formatos ───────────────────────────────────────────────────────────────
# Las tres proporciones que usa Instagram. 4:5 es la de feed (la que más
# superficie ocupa en el scroll); 1:1 para lo que también se cruza a otras
# plataformas; 9:16 para historias.
FORMATOS = {"feed": (1080, 1350), "cuadrado": (1080, 1080), "historia": (1080, 1920)}
FMT_ALIAS = {"4:5": "feed", "1:1": "cuadrado", "9:16": "historia",
             "story": "historia", "square": "cuadrado", "post": "feed"}

# LA PALETA VIENE DE studio/palette/, no se redeclara aquí. Antes había un
# THEMES con los dos duotonos y un bloque .tema-* en _shared.css con los mismos
# valores: dos copias de lo mismo esperando a divergir.
#
# Un TONO es un color de la paleta puesto a trabajar como banda de la pieza.
# Reemplaza a los dos temas enteros: el suelo es siempre el papel, y lo que
# cambia es de quién es la banda.
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "..", "palette"))
from paleta import TONOS, HEX as PALETA_HEX, clave as _clave   # noqa: E402

TONO_DEF = "zafiro"

# EL SUELO es lo que se ve: los tres fondos de cfdl.site. El tono queda como
# dato del brief (de qué ciclo es la pieza) pero ya no pinta nada: el sitio es
# negro, blanco, ámbar y zafiro, sin pasteles, e Instagram va igual.
SUELOS = ("negro", "blanco", "zafiro")
SUELO_DEF = "blanco"
# Los nombres viejos siguen valiendo para no romper los briefs ya escritos.
ALIAS = {"pink": "rosa", "citrine": "ámbar", "citrina": "ámbar",
         "naufrago": "náufrago", "ambar": "ámbar"}

MESES = ["enero","febrero","marzo","abril","mayo","junio",
         "julio","agosto","septiembre","octubre","noviembre","diciembre"]
MES_ABBR = {"ene":1,"feb":2,"mar":3,"abr":4,"may":5,"jun":6,
            "jul":7,"ago":8,"sep":9,"oct":10,"nov":11,"dic":12}
DIAS = ["lunes","martes","miércoles","jueves","viernes","sábado","domingo"]

PLANTILLAS = {"evento","ciclo","recordatorio","cita","portada","retrato",
              "programa","datos","resumen","pieza","numero"}
# Tope de bloques de contenido por lámina. No es un consejo. En el feed una
# imagen se ve a ~430 pt: meter el inventario entero de un cartel impreso deja
# el cuerpo de texto a ~8 px reales. El carrusel es la válvula de escape.
TOPES = {"evento":6, "recordatorio":4, "cita":3, "portada":5, "retrato":6,
         "numero":4, "pieza":5, "datos":8, "programa":9, "ciclo":9, "resumen":6}

CTA = re.compile(r"\b(únete|unete|descubre|no te lo pierdas|reserva ya|apúntate|"
                 r"apuntate|corre|date prisa|últimas plazas|ultimas plazas|"
                 r"desliza|swipe|link en bio)\b", re.I)
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿️←-⇿]")
# Detección de Title Case. Una palabra funcional capitalizada a media frase lo
# sugiere («La Fractura Profiláctica»), pero no basta: los nombres propios
# españoles llevan artículo dentro («Lorca en La Habana», «El Almíbar»). Lo que
# sí discrimina es que no quede NINGUNA palabra funcional en minúscula: si la
# hay, la frase está en caja de frase y el artículo alto es parte de un nombre.
_FUNC = ("de|del|la|el|los|las|un|una|y|o|en|a|al|ante|con|sin|por|para|"
         "que|su|sus|lo|se|como|desde|hasta|entre|sobre|tras")
_F_ALTA = re.compile(r"(?<!^)\b(" + _FUNC.title().replace("|", "|") + r")\b")
_F_BAJA = re.compile(r"\b(" + _FUNC + r")\b")


def parece_title_case(t):
    """Dos señales, ninguna de las cuales marca un nombre propio.

    A · palabra funcional capitalizada a media frase → «Publicar De Otra Manera».
    B · la frase ABRE con artículo y todo lo demás va en alta → «La Fractura
        Profiláctica». Que abra con artículo es lo que la separa de un nombre de
        persona: «Pablo Martín Sánchez» también va todo en alta, pero no empieza
        por artículo.
    Las dos exigen que no quede ninguna funcional en minúscula: si la hay, la
    frase está en caja de frase y el artículo alto es parte de un nombre
    («Lorca en La Habana»)."""
    if _F_BAJA.search(t):
        return False
    if _F_ALTA.search(t):
        return True
    pal = [w for w in t.split() if w[:1].isalpha()]
    return bool(len(pal) >= 3
                and re.match(r"^(" + _FUNC.title() + r")$", pal[0])
                and all(w[:1].isupper() for w in pal))


def esc(s): return html.escape(str(s), quote=True)
def hex01(h):
    h = h.lstrip("#")
    return tuple(round(int(h[i:i+2], 16)/255, 3) for i in (0, 2, 4))
def fecha_larga(iso):
    d = datetime.date.fromisoformat(iso)
    return DIAS[d.weekday()], f"{d.day} de {MESES[d.month-1]}", str(d.year)


def ruta(p):
    """Rutas de brief → rutas relativas a src/*.html.

    Un brief escribe `docs/gallery/x.jpg` (desde la raíz del repo) o
    `assets/retratos/x.jpg` (desde el módulo). Resolverlo aquí evita que quien
    escribe un brief tenga que contar cuántos `../` hacen falta.
    """
    if p.startswith(("http://", "https://", "data:")): return p
    if p.startswith(("docs/", "content/", "studio/", "skills/")): return "../../../" + p
    return "../" + p.lstrip("./")


def ruta_abs(p):
    if p.startswith(("http://", "https://", "data:")): return None
    if p.startswith(("docs/", "content/", "studio/", "skills/")): return os.path.join(RAIZ, p)
    return os.path.join(HERE, p.lstrip("./"))


def medidas(p):
    """(ancho, alto) de un JPEG o PNG, leyendo sólo la cabecera. Hace falta
    para saber si una foto es vertical o apaisada y componer el marco sin
    recortarla nunca."""
    a = ruta_abs(p)
    if not a or not os.path.exists(a): return None
    with open(a, "rb") as fh:
        d = fh.read(26)
        if d[:8] == b"\x89PNG\r\n\x1a\n":
            return int.from_bytes(d[16:20], "big"), int.from_bytes(d[20:24], "big")
        if d[:2] != b"\xff\xd8": return None
        fh.seek(2)
        while True:
            m = fh.read(4)
            if len(m) < 4 or m[0] != 0xFF: return None
            n = int.from_bytes(m[2:4], "big")
            if 0xC0 <= m[1] <= 0xCF and m[1] not in (0xC4, 0xC8, 0xCC):
                c = fh.read(5)
                return int.from_bytes(c[3:5], "big"), int.from_bytes(c[1:3], "big")
            fh.seek(n - 2, 1)


def load_defaults():
    with open(os.path.join(HERE, "defaults.json"), encoding="utf-8") as f:
        return json.load(f)


def resolver(v, tabla):
    if isinstance(v, str):
        return tabla.get(v, {"nombre": v, "ciudad": "", "marca": v})
    return v or {}


# ── la marca del colectivo ─────────────────────────────────────────────────
# La espiral de studio/brand, en las versiones trazadas que usa el sitio
# (docs/assets/logo/): el texto ya es contorno, así que no depende de que la
# fuente cargue, y todo va en currentColor — el color lo pone el CSS.
_LOGOS = {}
def svg_marca(pieza="linea", cls="marca"):
    """«linea» (espiral + C.F.D.L.) o «nombre» (espiral + el nombre entero)."""
    if pieza not in _LOGOS:
        with open(os.path.join(RAIZ, "docs", "assets", "logo", f"cfdl-{pieza}.svg"),
                  encoding="utf-8") as fh:
            _LOGOS[pieza] = fh.read().strip()
    return _LOGOS[pieza].replace("<svg ", f'<svg class="{cls}" ', 1)


def marca_cfdl(s):
    """La firma del pie. Va siempre, salvo `"marca_cfdl": false`.

    Los valores antiguos (sigla, logo, logo+sigla, logo-mono…) siguen
    aceptándose y dan todos la «línea»; `nombre` da el nombre desplegado."""
    v = s.get("marca_cfdl", "linea")
    if not v: return ""
    # En el pie la marca mide ~50 px: ahí toca la espiral de densidad «pequeno»,
    # la misma que usa la navegación del sitio. La grande se empasta.
    pieza = "nombre" if str(v).endswith("nombre") else "linea-pequeno"
    return f'<div class="marca-fila">{svg_marca(pieza)}</div>'


def b_marca_grande(s):
    """La marca como titular: la «línea» (o el «nombre») a gran tamaño, como en
    la portada del sitio."""
    v = s.get("marca_grande")
    if not v: return ""
    pieza = "nombre" if v == "nombre" else "linea"
    return f'<div class="marca-grande">{svg_marca(pieza, "marca")}</div>'


# ── bloques ────────────────────────────────────────────────────────────────
# Cada uno devuelve "" si su dato no está. Ése es el mecanismo de «todo bloque
# es opcional»: la plantilla enumera bloques, los datos deciden cuáles existen.
def b_marca_lugar(s):
    v = s.get("marca_lugar")
    return f'<div class="marca-lugar">{esc(v)}</div>' if v else ""

def b_cabecera(s, ciclos):
    """La fila de arriba: etiqueta a la izquierda, dato a la derecha, y un
    filete debajo. Es lo que ordena la lámina — y lo que evita escribir encima
    de las fotos."""
    c = resolver(s["ciclo"], ciclos) if s.get("ciclo") else {}
    izq = c.get("nombre") or s.get("antetitulo") or s.get("marca_lugar") or ""
    f = s.get("fecha") or {}
    der = s.get("cabecera")
    if der is None:
        if s["plantilla"] == "portada" and f.get("texto"):
            der = f["texto"] + (f" de {f['anio']}" if f.get("anio") else "")
        elif c and s.get("antetitulo"): der = s["antetitulo"]
        elif c: der = c.get("lema", "")
    if not (izq or der): return ""
    return (f'<div class="cabecera"><span>{esc(izq)}</span>'
            f'<span class="der">{esc(der or "")}</span></div>')


def _cuerpo(lineas, tope=150, suelo=64):
    """Cuerpo del titular según su línea más larga: un nombre corto va enorme,
    un título largo baja hasta caber en la caja de 912 px. Minion ronda los
    0,47 em por carácter."""
    m = max((len(l) for l in lineas), default=1)
    return max(suelo, min(tope, int(912 / (0.47 * max(m, 6)))))


def _marco(f, lado=""):
    """La foto enmarcada: entera, en su proporción, sin recorte. Si es
    vertical, el texto de acompañamiento va a su lado."""
    wh = medidas(f["src"])
    v = bool(wh and wh[0] < wh[1])
    st = f'style="--foto-brillo:{f["brillo"]}"' if f.get("brillo") else ""
    lado = f'<div class="lado">{lado}</div>' if (lado and v) else ""
    return (f'<div class="marco {"mv" if v else "mh"}" {st}>'
            f'<img src="{esc(ruta(f["src"]))}" alt="">{lado}</div>'), v


def b_strapline(s, ciclos):
    c = s.get("ciclo")
    if not c: return ""
    c = resolver(c, ciclos)
    t = c.get("nombre", "")
    if c.get("lema"): t += f" — {c['lema']}"
    return f'<div class="strapline mt2">{esc(t)}</div>'

def b_antetitulo(s):
    return ""    # el antetítulo vive en la cabecera (b_cabecera)

def b_titular(s, cls="hero"):
    v = s.get("titular")
    if not v: return ""
    ls = v if isinstance(v, list) else [v]
    # una cadena suelta puede partirse sola: se mide como si fueran dos líneas
    med = ls if isinstance(v, list) else ([v] if len(v) <= 16 else [v[:len(v)//2 + 3]])
    return (f'<div class="{cls} mt4" style="--fs-auto:{_cuerpo(med)}px">'
            + "<br>".join(esc(l) for l in ls) + "</div>")

def b_subtitular(s):
    v = s.get("subtitular")
    return f'<div class="sub mt2">{esc(v)}</div>' if v else ""

def b_fecha(s):
    f = s.get("fecha")
    if not f: return ""
    t = esc(" ".join(x for x in [f.get("dia_semana"), f.get("texto")] if x))
    if f.get("anio"): t += f' <span class="anio">{esc(f["anio"])}</span>'
    return f'<div class="fecha mt8">{t}</div>'

def b_hora(s):
    h = s.get("hora")
    if not h: return ""
    t = " ".join(x for x in [h.get("prefijo"), h.get("texto")] if x)
    if h.get("sufijo"): t += h["sufijo"]
    return f'<div class="hora mt2">{esc(t)}</div>'

def b_meta(s, lugares):
    lug = resolver(s.get("lugar"), lugares) if s.get("lugar") else {}
    if not lug.get("nombre"): return ""
    d = lug["nombre"] + (f", {lug['ciudad']}" if lug.get("ciudad") else "")
    t = f"{s['tipo']} — {d}" if s.get("tipo") else d
    return f'<div class="meta">{esc(t)}</div>'

def b_presentacion(s):
    v = s.get("presentacion")
    return f'<div class="meta mt4">{esc(v)}</div>' if v else ""

def b_bio(s):
    v = s.get("bio")
    return f'<div class="bio mt6 fitcheck">{esc(v)}</div>' if v else ""

def b_aforo(s):
    v = s.get("aforo")
    return f'<div class="aforo mt2">{esc(v)}</div>' if v else ""

def _foto(f, extra=""):
    forma = f.get("forma", "banda")
    # Color natural, como en el sitio. Los duotonos se retiraron: un brief
    # antiguo que los pida sale en color.
    trat  = f.get("tratamiento", "color")
    if trat.startswith("duo"): trat = "color"
    st = []
    if f.get("encuadre"):  st.append(f'--encuadre:{f["encuadre"]}')
    if f.get("contraste"): st.append(f'--foto-contraste:{f["contraste"]}')
    if f.get("brillo"):    st.append(f'--foto-brillo:{f["brillo"]}')
    grano  = " grano" if f.get("grano") else ""
    sangre = " sangre" if forma in ("banda", "media", "alta") else ""
    if f.get("ajuste") == "entera": extra += " entera"
    return (f'<div class="foto f-{forma} t-{trat}{grano}{sangre}{extra}" '
            f'style="{";".join(st)}"><img src="{esc(ruta(f["src"]))}" alt=""></div>')

def b_foto(s):
    f = s.get("foto")
    return _foto(f) if f else ""

def b_rejilla(s):
    """Rejilla de fotos. Fuerza la forma «rej»: con la forma por defecto cada
    foto salía a sangre —1080 px de ancho y márgenes negativos— dentro de una
    rejilla de dos columnas, y reventaba el lienzo."""
    fs = s.get("fotos") or []
    if not fs: return ""
    n = min(len(fs), 4)
    celdas = "".join(_foto({**f, "forma": "rej"}) for f in fs[:4])
    return f'<div class="rejilla n{n} mt6 fitcheck">{celdas}</div>'

def b_portadas(s):
    ps = s.get("portadas") or []
    if not ps: return ""
    return ('<div class="portadas mt6">'
            + "".join(f'<img src="{esc(ruta(p["src"]))}" alt="">' for p in ps)
            + "</div>")

def b_logos(s, cls=""):
    """Logos ajenos: lugar, coproductores, quien financia.

    Llegan como vengan y por defecto se pasan a tinta plana. Un cartel en dos
    tintas con un rectángulo corporativo a todo color deja de ser un cartel
    del colectivo; con el filtro, la página sigue siendo suya."""
    L = s.get("logos")
    if not L: return ""
    if isinstance(L, dict): L = [L]
    trat = s.get("logos_trat", "tinta")
    alto = s.get("logos_alto")
    st = f'style="--logo-h:{alto}px"' if alto else ""
    cred = s.get("logos_cred")
    piezas = "".join(f'<img src="{esc(ruta(l["src"]))}" alt="{esc(l.get("alt",""))}">'
                     for l in L)
    if cred: piezas = f'<div class="cred">{esc(cred)}</div>' + piezas
    return f'<div class="logos t-{trat} {cls}" {st}>{piezas}</div>'

def b_agenda(s):
    fs = s.get("agenda") or []
    if not fs: return ""
    out = []
    for r in fs:
        f = " ".join(x for x in [r.get("dia"), r.get("fecha")] if x)
        out.append(f'<div class="fila"><div class="f">{esc(f)}</div>'
                   f'<div class="n">{esc(r.get("nombre",""))}</div></div>')
    return f'<div class="agenda mt8 fitcheck">{"".join(out)}</div>'

def b_programa(s):
    its = s.get("programa") or []
    if not its: return ""
    out = []
    for i in its:
        d = f'<div class="d">{esc(i["detalle"])}</div>' if i.get("detalle") else ""
        out.append(f'<div class="it"><div class="h">{esc(i.get("hora",""))}</div>'
                   f'<div><div class="t">{esc(i.get("titulo",""))}</div>{d}</div></div>')
    return f'<div class="programa mt8 fitcheck">{"".join(out)}</div>'

def b_datos(s):
    fs = s.get("datos") or []
    if not fs: return ""
    out = "".join(f'<div class="fila"><div class="k">{esc(k)}</div>'
                  f'<div class="v">{esc(v)}</div></div>' for k, v in
                  (list(d.items())[0] for d in fs))
    return f'<div class="datos mt8 fitcheck">{out}</div>'

def b_cita(s):
    c = s.get("cita")
    if not c: return ""
    o = f'<div class="cita-txt fitcheck">«{esc(c["texto"])}»</div>'
    if c.get("fuente"): o += f'<div class="cita-src mt8">{esc(c["fuente"])}</div>'
    return o

def b_numero(s):
    n = s.get("numero")
    if not n: return ""
    u = f'<span class="u"> {esc(n["unidad"])}</span>' if isinstance(n, dict) and n.get("unidad") else ""
    v = n["valor"] if isinstance(n, dict) else n
    return f'<div class="numero">{esc(v)}{u}</div>'

def b_tecnica(s):
    v = s.get("tecnica")
    return f'<div class="meta mt4">{esc(v)}</div>' if v else ""

def b_pie(s, tag, n, total):
    izq = marca_cfdl(s)
    pag = ""
    if s.get("paginacion", total > 1) and total > 1:
        pts = " · ".join((f'<span class="hoy">{i}</span>' if i == n else str(i))
                         for i in range(1, total + 1))
        pag = f'<div class="pag">{pts}</div>'
    marca = tag.replace("·", "<span class=sep>·</span>")
    return (f'<div class="pie mt8"><div class="izq">{izq}'
            f'<div class="tag">{marca}</div></div>{pag}</div>')


# ── recetas ────────────────────────────────────────────────────────────────
def receta(s, d, n, total):
    lugares, ciclos, tag = d["lugares"], d["ciclos"], d["tag"]
    p = s["plantilla"]
    foto = b_foto(s)
    sup = med = inf = ""

    if p == "evento":
        sup = b_marca_lugar(s) + b_strapline(s, ciclos)
        med = (b_antetitulo(s) + b_titular(s) + b_subtitular(s) + b_fecha(s)
               + b_hora(s) + b_presentacion(s) + b_bio(s) + b_portadas(s))
        inf = b_meta(s, lugares) + b_aforo(s) + b_logos(s, "logos-pie") + b_pie(s, tag, n, total)

    elif p == "ciclo":
        sup = b_marca_lugar(s) + b_strapline(s, ciclos)
        c = resolver(s.get("ciclo"), ciclos) if s.get("ciclo") else {}
        hero = b_titular(s) or (f'<div class="hero mt4">{esc(c.get("nombre",""))}</div>' if c else "")
        lema = (f'<div class="sub mt2">{esc(c["lema"])}</div>'
                if c.get("lema") and not s.get("subtitular") else b_subtitular(s))
        med = b_antetitulo(s) + hero + lema + b_agenda(s) + b_hora(s)
        inf = b_meta(s, lugares) + b_aforo(s) + b_logos(s, "logos-pie") + b_pie(s, tag, n, total)

    elif p == "recordatorio":
        med = (b_marca_grande(s) + b_antetitulo(s) + b_titular(s, "display")
               + b_subtitular(s) + b_fecha(s) + b_hora(s) + b_bio(s))
        inf = b_meta(s, lugares) + b_aforo(s) + b_pie(s, tag, n, total)

    elif p == "cita":
        med = b_cita(s)
        inf = b_logos(s, "logos-pie") + b_pie(s, tag, n, total)

    # Portada: la foto ocupa el lienzo entero y el texto se apoya encima, sobre
    # un velo. Es la lámina 1 natural de un carrusel.
    elif p == "portada":
        med = ""
        bajo = b_subtitular(s) + b_bio(s)
        if s.get("foto"):
            med, vertical = _marco(s["foto"], bajo)
            if vertical: bajo = ""
        inf = (b_marca_grande(s) + b_titular(s) + bajo + b_hora(s)
               + b_meta(s, lugares) + b_logos(s, "logos-pie")
               + b_pie(s, tag, n, total))
        foto = ""

    # Retrato: foto y texto en dos columnas. Da aire a un nombre largo sin
    # tener que encoger la foto a una banda.
    elif p == "retrato":
        lado = s.get("lado", "izq")
        cols = (_foto(s["foto"], " ") if s.get("foto") else "")
        txt = (f'<div>{b_antetitulo(s)}{b_titular(s)}{b_subtitular(s)}'
               f'{b_fecha(s)}{b_hora(s)}{b_bio(s)}{b_portadas(s)}</div>')
        med = (f'<div class="par {lado}">'
               + (cols + txt if lado == "izq" else txt + cols) + "</div>")
        sup = b_marca_lugar(s) + b_strapline(s, ciclos)
        inf = b_meta(s, lugares) + b_aforo(s) + b_logos(s, "logos-pie") + b_pie(s, tag, n, total)
        foto = ""

    elif p == "programa":
        sup = b_marca_lugar(s) + b_strapline(s, ciclos)
        med = b_antetitulo(s) + b_titular(s) + b_subtitular(s) + b_programa(s)
        inf = b_meta(s, lugares) + b_aforo(s) + b_logos(s, "logos-pie") + b_pie(s, tag, n, total)

    elif p == "datos":
        sup = b_marca_lugar(s) + b_strapline(s, ciclos)
        med = b_antetitulo(s) + b_titular(s) + b_datos(s)
        inf = b_aforo(s) + b_logos(s, "logos-pie") + b_pie(s, tag, n, total)

    # Resumen: lo que se publica DESPUÉS del evento. Rejilla de fotos y dos
    # frases. El colectivo ya tiene 39 fotos publicadas en docs/gallery/.
    elif p == "resumen":
        sup = b_marca_lugar(s) + b_strapline(s, ciclos)
        med = (b_antetitulo(s) + b_titular(s) + b_subtitular(s) + b_rejilla(s)
               + b_bio(s) + b_portadas(s))
        inf = b_meta(s, lugares) + b_logos(s, "logos-pie") + b_pie(s, tag, n, total)

    # Pieza: obra generativa de docs/output/. El sitio ya describe cada una
    # como «Técnica — detalle»; aquí se reutiliza tal cual.
    elif p == "pieza":
        sup = b_antetitulo(s)
        med = b_titular(s) + b_subtitular(s) + b_tecnica(s) + b_bio(s)
        inf = b_logos(s, "logos-pie") + b_pie(s, tag, n, total)

    elif p == "numero":
        sup = b_antetitulo(s)
        med = b_numero(s) + b_subtitular(s) + b_bio(s)
        inf = b_meta(s, lugares) + b_logos(s, "logos-pie") + b_pie(s, tag, n, total)

    else:
        raise SystemExit(f"plantilla desconocida: {p}")

    # La cabecera es la misma en todas las plantillas y se lleva el ciclo y
    # el antetítulo: ya no se repiten en el cuerpo.
    sup = b_cabecera(s, ciclos)
    # Una foto en su fila va enmarcada y entera, nunca en banda recortada.
    if foto and s.get("foto") and s["foto"].get("forma", "banda") != "sangre":
        foto = _marco(s["foto"])[0]
    return sup, med, foto, inf


# ── el cartel ──────────────────────────────────────────────────────────────
# Segundo estilo de lámina (`"estilo": "cartel"`): la letra es la imagen. El
# nombre ocupa media hoja, la fecha se escribe en cifras enormes («27.11») y la
# foto va en un solo color. Mismos briefs, misma paleta; cambia la composición.
def _cifra(s):
    """«27 de noviembre» → «27.11». Vacío si la fecha no se deja leer."""
    m = re.match(r"\s*(\d{1,2}) de (\w+)", (s.get("fecha") or {}).get("texto", ""))
    if not m or m.group(2).lower() not in MESES: return ""
    return f"{int(m.group(1))}.{MESES.index(m.group(2).lower()) + 1:02d}"


def _lineas_c(v, ancho=11):
    """Parte un titular en líneas cortas: en el cartel cada palabra pesa."""
    if isinstance(v, list): return v
    out, cur = [], ""
    for w in str(v).split():
        if cur and len(cur) + 1 + len(w) > ancho: out.append(cur); cur = w
        else: cur = (cur + " " + w).strip()
    return out + ([cur] if cur else [])


def _cuerpo_c(lineas, tope, alto):
    """El cuerpo sale de la línea más larga y del alto disponible. Minion, con
    el interletrado cerrado, ronda los 0,45 em por carácter."""
    m = max(len(l) for l in lineas)
    return int(min(tope, 936 / (0.45 * max(m, 4)), alto / (0.84 * len(lineas))))


def _titular_c(lineas, tope=262, alto=700):
    if not lineas: return ""
    return (f'<div class="c-tit" style="font-size:{_cuerpo_c(lineas, tope, alto)}px">'
            + "<br>".join(esc(l) for l in lineas) + "</div>")


def _alto_tit(lineas, tope, alto=9999):
    """Alto en px que ocupará _titular_c con esos mismos argumentos."""
    if not lineas: return 0
    return int(_cuerpo_c(lineas, tope, alto) * (0.84 * len(lineas) + 0.04))


# Alto útil de la lámina de feed (1350) sin márgenes, cabecera ni separaciones.
_UTIL = 1350 - 66 - 60 - 30 - 26 * 3


def _foto_c(f, alto=640, ancho=468):
    """La foto del cartel: en un solo color (crema y negro) salvo
    `"tratamiento": "color"`. `zoom` y `encuadre` la acercan dentro de su
    marco — sólo para perder fondo, nunca para cortar a nadie."""
    wh = medidas(f["src"]) or (3, 4)
    w = min(ancho, alto * wh[0] / wh[1])
    st = [f"width:{w:.0f}px", f"aspect-ratio:{wh[0]}/{wh[1]}"]
    if f.get("zoom"):      st.append(f'--zoom:{f["zoom"]}')
    if f.get("encuadre"):  st.append(f'--origen:{f["encuadre"]}')
    if f.get("contraste"): st.append(f'--foto-contraste:{f["contraste"]}')
    if f.get("brillo"):    st.append(f'--foto-brillo:{f["brillo"]}')
    cls = "c-foto color" if f.get("tratamiento") == "color" else "c-foto"
    return (f'<div class="{cls}" style="{";".join(st)}">'
            f'<img src="{esc(ruta(f["src"]))}" alt=""></div>')


def receta_cartel(s, d, n, total):
    lugares, ciclos, tag = d["lugares"], d["ciclos"], d["tag"]
    p = s["plantilla"]
    # Foto a sangre: la imagen es el fondo (lo monta emit) y aquí la lámina se
    # compone como si no tuviera foto, con el texto apoyado abajo —o arriba,
    # con `"texto": "arriba"`—, donde no pise una cara.
    sangre = (s.get("foto") or {}).get("forma") == "sangre"
    if sangre:
        arriba = s["foto"].get("texto") == "arriba"
        s = {k: v for k, v in s.items() if k != "foto"}
    c = resolver(s["ciclo"], ciclos) if s.get("ciclo") else {}
    f, h = s.get("fecha") or {}, s.get("hora") or {}
    tit, ante = s.get("titular"), s.get("antetitulo", "")
    izq, der = c.get("nombre", ""), s.get("cabecera")
    if p == "ciclo" and not tit:
        tit, izq = c.get("nombre", ""), ""
        if der is None: der = c.get("lema", "")
    elif p == "portada" and not tit and ante:
        tit, ante = ante, ""              # sin titular, la etiqueta crece
    cif = _cifra(s)
    promovido = False
    if not tit and p in ("evento", "recordatorio", "retrato", "pieza", "numero") and s.get("subtitular"):
        tit, promovido = s["subtitular"], True      # sin titular, sube el subtítulo
    if der is None:
        hora = " ".join(x for x in (h.get("prefijo"), h.get("texto")) if x)
        cuando = " — ".join(x for x in (f.get("dia_semana"), hora, f.get("anio")) if x)
        der = ante if (izq and ante) else cuando
        # a sangre no hay cifra grande: la fecha entera sube a la cabecera
        if sangre and p == "portada" and cif and not (izq and ante):
            der = cif + (f".{f['anio']}" if f.get("anio") else "")
    if not izq: izq = ante
    if not izq: izq, der = der, ""
    sup = (f'<div class="c-cab"><span>{esc(izq)}</span>'
           f'<span class="der">{esc(der or "")}</span></div>') if (izq or der) else ""
    sub = (f'<div class="c-sub">{esc(s["subtitular"])}</div>'
           if s.get("subtitular") and not promovido else "")
    bio = f'<div class="c-bio">{esc(s["bio"])}</div>' if s.get("bio") else ""
    cifra = f'<div class="c-cifra">{cif}</div>' if cif else ""
    pie = b_pie(s, tag, n, total)
    meta = b_meta(s, lugares)
    med = foto = ""
    abajo = lambda x: f'<div class="c-bajo"><div class="c-lado">{x}</div></div>' if x else ""

    if p in ("evento", "recordatorio", "retrato"):
        cab = cifra + '<div class="c-filete"></div>' if cif else b_fecha(s)
        inf = meta + b_aforo(s) + b_logos(s, "logos-pie") + pie
        h_inf = 100 + 46 * bool(meta) + 46 * bool(s.get("aforo"))
        if s.get("foto"):
            # con foto la cifra cede sitio; la foto va abajo, entera
            ls = _lineas_c(tit or "", 14)
            cab = cab.replace("c-cifra", "c-cifra menor")
            alto = _UTIL - h_inf - (350 if cif else 90)
            if vertical_de(s["foto"]):
                # vertical: la foto a la derecha, el nombre apoyado a su lado
                med = cab
                foto = ('<div class="c-bajo mv"><div class="c-lado">'
                        + _titular_c(ls, 150, 320) + sub + bio + '</div>'
                        + _foto_c(s["foto"], min(640, alto), 440) + '</div>')
            else:
                med = cab + _titular_c(ls, 150, 270) + sub
                resto = alto - _alto_tit(ls, 150, 270) - (130 if sub else 0)
                foto = ('<div class="c-bajo c-izq">'
                        + _foto_c(s["foto"], max(260, min(520, resto)), 936 if not bio else 560)
                        + (f'<div class="c-lado">{bio}</div>' if bio else "") + '</div>')
        elif cif:
            med = cab + _titular_c(_lineas_c(tit or "", 14), 190, 360) + sub + bio
        else:
            # sin fecha: el titular arriba, lo secundario abajo
            med = b_marca_grande(s) + _titular_c(_lineas_c(tit or "", 14), 262, 620)
            foto = abajo(sub + bio)

    elif p == "portada":
        inf = meta + b_logos(s, "logos-pie") + pie
        resto = _UTIL - 100 - 46 * bool(meta)
        ls = _lineas_c(tit or "")
        if s.get("foto"):
            vertical = vertical_de(s["foto"])
            lado = cifra + (sub.replace("c-sub", "c-sub claro") or bio)
            if vertical:
                med = _titular_c(ls, 262, 450)
                ph = _foto_c(s["foto"], min(640, resto - _alto_tit(ls, 262, 450)), 468)
            else:
                wh = medidas(s["foto"]["src"]) or (3, 2)
                h_l = (150 if cif else 0) + (60 if (sub or bio) else 0)
                h_f = min(936 * wh[1] / wh[0],
                          max(380, resto - h_l - 26 - _alto_tit(ls, 220)))
                med = _titular_c(ls, 220, resto - h_l - 26 - h_f)
                ph = _foto_c(s["foto"], h_f, 936)
            foto = (f'<div class="c-bajo {"mv" if vertical else "mh"}">'
                    + (f'<div class="c-lado">{lado}</div>' if lado else "") + ph + '</div>')
        else:
            med = (b_marca_grande(s) + _titular_c(ls, 168 if sangre else 262, 620)
                   + sub + bio)

    elif p == "cita":
        q = s.get("cita") or {}
        t = esc(q.get("texto", ""))
        n_ = len(q.get("texto", ""))
        fs = 170 if n_ <= 60 else 148 if n_ <= 85 else 124 if n_ <= 120 else 104 if n_ <= 170 else 86
        if q.get("acento") and esc(q["acento"]) in t:
            t = t.replace(esc(q["acento"]), f'<span class="ac">{esc(q["acento"])}</span>', 1)
        med = f'<div class="c-cita" style="font-size:{fs}px">{t}</div>'
        inf = b_logos(s, "logos-pie") + pie

    elif p == "pieza":
        med = _titular_c(_lineas_c(tit or "", 16), 200, 600) + sub + b_tecnica(s)
        foto = abajo(bio)
        inf = b_logos(s, "logos-pie") + pie

    elif p == "datos":
        med = _titular_c(_lineas_c(tit or "", 16), 200, 420)
        foto = abajo(b_datos(s))
        inf = b_aforo(s) + b_logos(s, "logos-pie") + pie

    elif p == "programa":
        med = _titular_c(_lineas_c(tit or "", 16), 200, 420) + sub
        foto = abajo(b_programa(s))
        inf = meta + b_aforo(s) + b_logos(s, "logos-pie") + pie

    # Número: la cifra hace de fecha —enorme, en el color de acento— y lo que
    # la explica va debajo del filete.
    elif p == "numero":
        nm = s.get("numero") or ""
        v, u = (nm.get("valor", ""), nm.get("unidad", "")) if isinstance(nm, dict) else (nm, "")
        u = f'<span class="u">{esc(u)}</span>' if u else ""
        med = (f'<div class="c-cifra num">{esc(v)}{u}</div><div class="c-filete"></div>'
               + _titular_c(_lineas_c(tit or "", 14), 190, 360) + sub)
        foto = abajo(bio)
        inf = meta + b_logos(s, "logos-pie") + pie

    # Resumen: hasta tres fotos en fila, enteras y a la misma altura. El alto
    # sale del ancho: cada foto conserva su proporción, ninguna se recorta.
    elif p == "resumen":
        ls = _lineas_c(tit or "", 14)
        med = _titular_c(ls, 220, 400) + (bio.replace("c-bio", "c-sub") if bio else sub)
        inf = meta + b_logos(s, "logos-pie") + pie
        fs = (s.get("fotos") or [])[:3]
        if fs:
            rs = [(lambda wh: wh[0] / wh[1])(medidas(f["src"]) or (3, 2)) for f in fs]
            resto = (_UTIL - 100 - 46 * bool(meta) - _alto_tit(ls, 220, 400)
                     - (150 if (bio or sub) else 0))
            h = min((936 - 12 * (len(fs) - 1)) / sum(rs), resto)
            foto = ('<div class="c-bajo c-fila">'
                    + "".join(_foto_c(f, h, 936) for f in fs) + '</div>')

    else:  # ciclo
        med = _titular_c(_lineas_c(tit or ""), 220, 420) + sub + b_agenda(s) + b_hora(s)
        inf = meta + b_aforo(s) + b_logos(s, "logos-pie") + pie
    if sangre and not arriba:
        med, foto = "", f'<div class="c-sobre">{med}{foto}</div>'
    return sup, med, foto, inf


def _velo_c(s):
    """El velo de una lámina a sangre. Las plantillas de mucho texto (anuncio
    con cifra, ciclo, programa, datos, número) oscurecen la foto entera; las
    demás, sólo la franja donde va la letra. `"velo"` en la foto lo fuerza."""
    f = s["foto"]
    if f.get("velo"): return "v-" + f["velo"]
    if f.get("texto") == "arriba": return "v-arriba"
    lleno = s["plantilla"] in ("ciclo", "programa", "datos", "numero") or (
        s["plantilla"] in ("evento", "retrato") and _cifra(s))
    return "v-lleno" if lleno else ""


def vertical_de(f):
    wh = medidas(f["src"]) or (3, 4)
    return wh[0] < wh[1]


# ── canario ────────────────────────────────────────────────────────────────
CANARIO = (
 "addEventListener('load',function(){"
 "var st=document.querySelector('.stage');if(!st)return;"
 "var R=st.getBoundingClientRect(),mal=[];"
 "function marca(e){e.style.outline='3px solid #ff00a0';}"
 # 1 · nada puede salirse del lienzo
 "st.querySelectorAll('*').forEach(function(el){"
 "if(el.classList.contains('canary'))return;"
 "var b=el.getBoundingClientRect();if(!b.width&&!b.height)return;"
 "if(b.top<R.top-1||b.bottom>R.bottom+1||b.left<R.left-1||b.right>R.right+1){"
 "marca(el);mal.push('fuera del lienzo');}});"
 # 2 · las zonas no pueden pisarse
 "var z=['.zona-sup','.zona-med','.zona-foto','.zona-inf']"
 ".map(function(q){var e=st.querySelector(q);"
 "return e&&e.getBoundingClientRect().height?e:null;}).filter(Boolean);"
 "for(var i=0;i<z.length-1;i++){"
 "var a=z[i].getBoundingClientRect(),c=z[i+1].getBoundingClientRect();"
 "if(a.bottom>c.top+1){marca(z[i]);marca(z[i+1]);mal.push('zonas solapadas');}}"
 # 3 · ni dos textos entre sí
 "var t=[].slice.call(st.querySelectorAll('*')).filter(function(e){"
 "return e.children.length===0&&e.textContent.trim()"
 "&&e.getBoundingClientRect().width;});"
 "for(var i=0;i<t.length;i++)for(var j=i+1;j<t.length;j++){"
 "var a=t[i].getBoundingClientRect(),b=t[j].getBoundingClientRect();"
 "if(a.left<b.right-2&&b.left<a.right-2&&a.top<b.bottom-2&&b.top<a.bottom-2){"
 "marca(t[i]);marca(t[j]);mal.push('textos superpuestos');}}"
 "if(mal.length)st.insertAdjacentHTML('beforeend',"
 "'<div class=\"canary\">'+mal[0]+'</div>');});"
)

PAGE = """<!doctype html>
<html lang="es" class="f-{fmt}"><head><meta charset="utf-8">
<title>C.F.D.L. — {id} · {n}</title>
<link rel="stylesheet" href="_paleta.css">
<link rel="stylesheet" href="_shared.css">
</head><body>
<div class="stage tono-{tono} suelo-{suelo} sup-{sup} v-{var} {extra} fitcheck">
{fondo}
<div class="zona-sup">{z1}</div>
<div class="zona-med">{z2}</div>
<div class="zona-foto">{zf}</div>
<div class="zona-inf">{z3}</div>
</div>
<script>{canario}</script>
</body></html>
"""


def emit(brief, d, forzar_tema=None, forzar_fmt=None, debug=False):
    pid = brief["id"]
    fmts = [forzar_fmt] if forzar_fmt else (
        brief.get("formatos") or [brief.get("formato", "feed")])
    fmts = [FMT_ALIAS.get(f, f) for f in fmts]
    for f in fmts:
        if f not in FORMATOS: raise SystemExit(f"{pid}: formato desconocido «{f}»")
    varios = len(fmts) > 1
    slides = brief["slides"]
    total = len(slides)
    hechos = []

    for fmt in fmts:
        for i, raw in enumerate(slides, 1):
            s = dict(raw)
            # Ojo: ALIAS.get(x, <defecto>) se tragaba los nombres válidos —
            # el que no estaba en ALIAS caía al valor por defecto y todo salía
            # igual. El alias se resuelve sobre sí mismo.
            th = (forzar_tema or s.get("tono") or s.get("theme")
                  or brief.get("tono") or brief.get("theme")
                  or d.get("tono", TONO_DEF))
            th = ALIAS.get(th, th)
            if th not in TONOS:
                raise SystemExit(f"{pid}: tono desconocido «{th}» "
                                 f"(hay {', '.join(TONOS)})")
            if s.get("plantilla") not in PLANTILLAS:
                raise SystemExit(f"{pid}: plantilla desconocida «{s.get('plantilla')}»")
            for k in ("marca_lugar", "logos", "logos_trat"):
                if i == 1 and k not in s and k in brief: s[k] = brief[k]
            # el ciclo es de la publicación entera: encabeza todas las láminas
            if "ciclo" not in s and "ciclo" in brief: s["ciclo"] = brief["ciclo"]

            fs0 = s.get("foto")
            if fs0 and fs0.get("forma") == "sangre" and s["plantilla"] != "portada":
                s.setdefault("superficie", "oscuro")
            estilo = s.get("estilo") or brief.get("estilo") or d.get("estilo", "hoja")
            z1, z2, zf, z3 = (receta_cartel if estilo == "cartel" else receta)(s, d, i, total)

            # Portada y cualquier lámina con foto «sangre»: la imagen va al
            # fondo con un velo, y las zonas se le montan encima.
            fondo, extra = "", []
            fs = s.get("foto")
            if s["plantilla"] == "portada" and not (
                    estilo == "cartel" and fs and fs.get("forma") == "sangre"):
                pass
            elif fs and fs.get("forma") == "sangre" and estilo == "cartel":
                # en cartel la foto de fondo va en un solo color, como las demás
                # (un brief antiguo que pida duotono sale también en un color)
                fondo = (_foto({**fs, "tratamiento": "color" if fs.get("tratamiento") == "color" else "bn"})
                         + f'<div class="velo {_velo_c(s)}"></div>')
                extra += ["con-sangre", "c-sangre"]
            elif fs and fs.get("forma") == "sangre":
                fondo = zf + f'<div class="velo {s.get("velo","")}"></div>'
                zf = ""
                extra.append("con-sangre")
            if s.get("alinear") == "der": extra.append("al-der")
            if s.get("recto"): extra.append("recto")
            extra.append("p-" + s["plantilla"])
            if estilo == "cartel": extra.append("e-cartel")
            if debug: extra.append("debug")

            suelo = s.get("suelo") or brief.get("suelo") or d.get("suelo", SUELO_DEF)
            if suelo not in SUELOS:
                raise SystemExit(f"{pid}: suelo desconocido «{suelo}» "
                                 f"(hay {', '.join(SUELOS)})")
            page = PAGE.format(
                id=esc(pid), n=i, fmt=fmt, tono=_clave(th),
                sup=s.get("superficie", "claro"), var=s.get("variante", "centro"),
                suelo=suelo, extra=" ".join(extra), fondo=fondo,
                z1=z1, z2=z2, zf=zf, z3=z3, canario=CANARIO)
            # Una carpeta por publicación: al publicar quieres las imágenes y
            # su texto juntos, no repartidos por tipo de archivo.
            base = f"{pid}/{i:02d}" + (f"-{fmt}" if varios else "")
            plano = base.replace("/", "~")   # src/ se mantiene plano
            with open(os.path.join(SRC, plano + ".html"), "w", encoding="utf-8") as fh:
                fh.write(page)
            hechos.append((plano, base, *FORMATOS[fmt], fmt))
    return hechos


# ── imagen + texto: las dos mitades de una publicación ─────────────────────
def sidecars(brief, d):
    pid = brief["id"]
    cap = brief.get("caption") or {}
    texto = cap.get("texto")
    if not texto:
        # Andamio a partir de los datos. No intenta la voz del colectivo: eso
        # es escritura, no formato. El linter no deja publicar un andamio.
        s0 = brief["slides"][0]
        lug = resolver(s0.get("lugar"), d["lugares"]) if s0.get("lugar") else {}
        ln = []
        if s0.get("tipo") and lug.get("nombre"):
            ln.append(f"{s0['tipo']} — {lug['nombre']}"
                      + (f", {lug['ciudad']}" if lug.get("ciudad") else ""))
        f, h = s0.get("fecha") or {}, s0.get("hora") or {}
        if f:
            ln.append(" ".join(x for x in [f.get("dia_semana"), f.get("texto")] if x)
                      + (f", {h['texto']}" if h.get("texto") else ""))
        if s0.get("aforo") or d.get("aforo"): ln.append(s0.get("aforo") or d["aforo"])
        texto = "[PENDIENTE — escribir en voz C.F.D.L.]\n\n" + "\n".join(ln) \
                + f"\n\n{d['sitio']}"
    et = cap.get("etiquetas", d.get("etiquetas_por_defecto", []))
    if et: texto += "\n\n" + " ".join("#" + e.lower().lstrip("#") for e in et)
    dst = os.path.join(OUT, pid)
    os.makedirs(dst, exist_ok=True)
    with open(os.path.join(dst, "caption.txt"), "w", encoding="utf-8") as fh:
        fh.write(texto.rstrip() + "\n")
    alts = [f"{i:02d}: {s.get('alt','[FALTA texto alternativo]')}"
            for i, s in enumerate(brief["slides"], 1)]
    with open(os.path.join(dst, "alt.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(alts) + "\n")
    return texto


# ── linter ─────────────────────────────────────────────────────────────────
def cadenas(s):
    for k in ("titular","subtitular","antetitulo","bio","aforo","presentacion",
              "marca_lugar","alt","tecnica"):
        v = s.get(k)
        if isinstance(v, list): yield from ((k, x) for x in v)
        elif isinstance(v, str): yield (k, v)
    if isinstance(s.get("cita"), dict): yield ("cita", s["cita"].get("texto",""))

CONTENIDO = ("antetitulo","titular","subtitular","fecha","hora","foto","fotos",
             "portadas","bio","presentacion","agenda","programa","datos","cita",
             "numero","tecnica","aforo","tipo")

def lint(brief, d, caption):
    pid, w = brief["id"], []
    for i, s in enumerate(brief["slides"], 1):
        tag, p = f"{pid}-{i:02d}", s.get("plantilla")
        # una foto de fondo no es un bloque más: no ocupa sitio en la lámina
        fondo = (s.get("foto") or {}).get("forma") == "sangre"
        n = sum(1 for k in CONTENIDO if s.get(k) and not (k == "foto" and fondo))
        if n > TOPES.get(p, 99):
            w.append(f"{tag}: {n} bloques, el tope de «{p}» es {TOPES[p]} — "
                     f"reparte en más láminas del carrusel")
        if not s.get("alt"): w.append(f"{tag}: sin texto alternativo")
        for f in ([s["foto"]] if s.get("foto") else []) + (s.get("fotos") or []) \
                 + (s.get("portadas") or []) + (
                     s.get("logos") if isinstance(s.get("logos"), list)
                     else [s["logos"]] if s.get("logos") else []):
            a = ruta_abs(f["src"])
            if a and not os.path.exists(a):
                w.append(f"{tag}: no existe el archivo — {f['src']}")
        for k, v in cadenas(s):
            if "!" in v or "¡" in v: w.append(f"{tag}.{k}: signo de exclamación")
            if EMOJI.search(v):      w.append(f"{tag}.{k}: emoji")
            if " - " in v:           w.append(f"{tag}.{k}: guion suelto donde va raya (—)")
            if CTA.search(v):        w.append(f"{tag}.{k}: llamada a la acción")
        t = s.get("titular")
        t = " ".join(t) if isinstance(t, list) else (t or "")
        if parece_title_case(t):
            w.append(f"{tag}.titular: parece Title Case — la casa usa caja de frase")
        if isinstance(s.get("titular"), str) and len(s["titular"]) > 40:
            w.append(f"{tag}.titular: {len(s['titular'])} caracteres sin saltos "
                     f"explícitos — usa una lista de líneas")
        if s.get("bio") and len(s["bio"]) > 340:
            w.append(f"{tag}.bio: {len(s['bio'])} caracteres (máx ~340)")
        ct = (s.get("cita") or {}).get("texto", "")
        if len(ct) > 150:
            w.append(f"{tag}.cita: {len(ct)} caracteres — desborda a tamaño de "
                     f"display; recorta el fragmento")
    if len(brief["slides"]) > 6:
        w.append(f"{pid}: {len(brief['slides'])} láminas (máx recomendado 6)")
    if "!" in caption or "¡" in caption or EMOJI.search(caption) or CTA.search(caption):
        w.append(f"{pid}.caption: exclamación, emoji o llamada a la acción")
    if "[PENDIENTE" in caption:
        w.append(f"{pid}.caption: es un andamio — una publicación es imagen Y "
                 f"texto; falta escribirlo en voz C.F.D.L.")
    return w


# ── contraste con el calendario ────────────────────────────────────────────
ENTRADA = re.compile(
    r"^\*\*(?P<dia>[^·*]+?)\s*·\s*(?P<titulo>.+?)\*\*"
    r"(?:\s*\*\((?P<sem>[^,)]+?)(?:,\s*(?P<hora>\d{1,2}:\d{2}))?\)\*)?"
    r"\s*—\s*(?P<lugar>.+?)\s*$")

def leer_calendario():
    if not os.path.exists(CAL): return {}
    ev, anio = {}, None
    for ln in open(CAL, encoding="utf-8"):
        ln = ln.rstrip("\n")
        m = re.match(r"^##\s+(\d{4})\s*$", ln)
        if m: anio = int(m.group(1)); continue
        m = ENTRADA.match(ln)
        if not m or not anio: continue
        md = re.search(r"(\d{1,2})\s+([a-záéíóú]+)", m.group("dia"))
        if not md or md.group(2)[:3] not in MES_ABBR: continue
        try:
            iso = datetime.date(anio, MES_ABBR[md.group(2)[:3]], int(md.group(1))).isoformat()
        except ValueError: continue
        ev[iso] = {"sem": (m.group("sem") or "").strip().lower(),
                   "hora": m.group("hora") or "",
                   "lugar": m.group("lugar").strip(),
                   "titulo": m.group("titulo").strip()}
    return ev

def verificar(brief, cal):
    """Avisa, nunca rellena: un relleno silencioso haría que un brief pareciera
    autoritativo sin serlo. El calendario manda sobre los hechos."""
    pid, w = brief["id"], []
    if not brief.get("evento_ref") and not any(
            s.get("fecha") or s.get("agenda") for s in brief["slides"]):
        return []
    ref = brief.get("evento_ref")
    if not ref:
        m = re.match(r"(\d{4}-\d{2}-\d{2})", pid)
        ref = m.group(1) if m else None
    if not ref: return [f"{pid}: sin evento_ref ni fecha en el id"]
    if ref not in cal:
        return [f"{pid}: {ref} no está en calendario-eventos.md — actualiza "
                f"primero el calendario"]
    c = cal[ref]
    sem_real, _, _ = fecha_larga(ref)
    for i, s in enumerate(brief["slides"], 1):
        f, h = s.get("fecha") or {}, s.get("hora") or {}
        if f.get("dia_semana") and f["dia_semana"].strip().lower() != sem_real:
            w.append(f"{pid}-{i:02d}: dice «{f['dia_semana']}» pero {ref} cae en {sem_real}")
        if c["hora"] and h.get("texto") and h["texto"] != c["hora"]:
            w.append(f"{pid}-{i:02d}: hora {h['texto']} ≠ calendario {c['hora']}")
        lug = s.get("lugar")
        if lug and c["lugar"]:
            nom = lug if isinstance(lug, str) else lug.get("nombre", "")
            if nom and nom.split()[-1].lower() not in c["lugar"].lower() \
                    and c["lugar"].split()[-1].lower() not in nom.lower():
                w.append(f"{pid}-{i:02d}: lugar «{nom}» ≠ calendario «{c['lugar']}»")
    return w


# ── hoja de revisión: entrada y salida enfrentadas ─────────────────────────
HOJA_CSS = """
*{box-sizing:border-box}
body{font:14px/1.6 ui-monospace,SFMono-Regular,Menlo,monospace;
     background:#12121a;color:#e8e8ef;margin:0;padding:40px 44px}
h1{font:400 15px/1.3 system-ui;letter-spacing:.24em;text-transform:uppercase;
   color:#fff;margin:0 0 6px}
.intro{font:400 14px/1.7 system-ui;color:#9a9ab0;max-width:900px;margin:0 0 36px}
.intro b{color:#e8e8ef;font-weight:500}
.intro code{background:#22222e;padding:2px 6px;border-radius:3px;font-size:13px}
h2{font:400 13px/1.3 system-ui;letter-spacing:.16em;text-transform:uppercase;
   color:#fff;margin:0;padding:0}
.post{border:1px solid #2a2a38;border-radius:6px;margin:0 0 28px;overflow:hidden}
.cab{display:flex;align-items:baseline;gap:16px;flex-wrap:wrap;
     background:#1b1b26;padding:14px 18px;border-bottom:1px solid #2a2a38}
.chip{font:400 11px/1 system-ui;letter-spacing:.1em;text-transform:uppercase;
      background:#2e2e3e;color:#b9b9cc;padding:5px 9px;border-radius:3px}
.chip.t{background:#332f8a;color:#fff4d6}
.chip.f{background:#714a00;color:#ffb923}
.lam{display:grid;grid-template-columns:1fr 470px;gap:0;border-top:1px solid #2a2a38}
.lam:first-of-type{border-top:0}
.ent,.sal{padding:18px}
.ent{border-right:1px solid #2a2a38;min-width:0}
.rot{font:400 10px/1 system-ui;letter-spacing:.22em;text-transform:uppercase;
     color:#6f6f88;margin-bottom:10px}
pre{margin:0;white-space:pre-wrap;word-break:break-word;font-size:12.5px;
    line-height:1.55;color:#c9c9dc}
.k{color:#8fb6ff}.s{color:#ffd28a}.n{color:#a6e3a1}.b{color:#f38ba8}
.sal img{width:430px;display:block;border:1px solid #2a2a38}
.sal .nom{font-size:11px;color:#6f6f88;margin-top:8px}
.txt{background:#1b1b26;border-top:1px solid #2a2a38;padding:18px;
     display:grid;grid-template-columns:1fr 1fr;gap:18px}
.txt pre{font:400 13.5px/1.65 system-ui;color:#dcdce8;white-space:pre-wrap}
.falta{color:#ff7ab8}
"""

def _json_color(o):
    t = json.dumps(o, ensure_ascii=False, indent=2)
    t = html.escape(t)
    t = re.sub(r'&quot;([^&]*?)&quot;(\s*:)', r'<span class="k">"\1"</span>\2', t)
    t = re.sub(r'(:\s)&quot;(.*?)&quot;', r'\1<span class="s">"\2"</span>', t)
    t = re.sub(r'(:\s)(-?\d+\.?\d*)', r'\1<span class="n">\2</span>', t)
    t = re.sub(r'(:\s)(true|false|null)', r'\1<span class="b">\2</span>', t)
    return t


def indice(briefs, d, hechos):
    """La página que contesta a «¿cómo es la entrada y cómo es la salida?».

    Cada lámina se muestra con el JSON exacto que la produjo al lado de la
    imagen que salió, y debajo el texto que la acompaña. Nada de adivinar qué
    clave hizo qué."""
    sec = []
    for b in briefs:
        pid = b["id"]
        s0 = b["slides"][0]
        fmts = b.get("formatos") or [b.get("formato", "feed")]
        # El resto del cromo de esta hoja es deliberadamente ajeno a la
        # paleta: es una herramienta de revisión, no una pieza, y conviene que
        # no se confunda con lo que está mirando. Los chips sí la usan porque
        # nombran el tono de la pieza.
        chips = (f'<span class="chip t">'
                 f'{b.get("tono", b.get("theme", d.get("tono", TONO_DEF)))}'
                 f'</span>'
                 + "".join(f'<span class="chip f">{FMT_ALIAS.get(f,f)} '
                           f'{FORMATOS[FMT_ALIAS.get(f,f)][0]}×'
                           f'{FORMATOS[FMT_ALIAS.get(f,f)][1]}</span>' for f in fmts)
                 + "".join(f'<span class="chip">{s["plantilla"]}</span>'
                           for s in b["slides"]))
        lams = ""
        for i, s in enumerate(b["slides"], 1):
            pngs = [h[1] for h in hechos if h[1].startswith(f"{pid}/{i:02d}")]
            imgs = "".join(
                f'<img src="{p}.png" alt=""><div class="nom">out/{p}.png</div>'
                for p in pngs if os.path.exists(os.path.join(OUT, p + ".png")))
            lams += (f'<div class="lam"><div class="ent">'
                     f'<div class="rot">entrada · posts/{html.escape(pid)}.json '
                     f'→ slides[{i-1}]</div><pre>{_json_color(s)}</pre></div>'
                     f'<div class="sal"><div class="rot">salida</div>{imgs}</div></div>')
        cap = os.path.join(OUT, pid, "caption.txt")
        alt = os.path.join(OUT, pid, "alt.txt")
        ct = open(cap, encoding="utf-8").read() if os.path.exists(cap) else ""
        at = open(alt, encoding="utf-8").read() if os.path.exists(alt) else ""
        cls = ' class="falta"' if "[PENDIENTE" in ct else ""
        sec.append(
            f'<div class="post"><div class="cab"><h2>{html.escape(pid)}</h2>{chips}</div>'
            f'{lams}'
            f'<div class="txt"><div><div class="rot">salida · out/{html.escape(pid)}'
            f'/caption.txt — el texto de la publicación</div>'
            f'<pre{cls}>{html.escape(ct)}</pre></div>'
            f'<div><div class="rot">salida · out/{html.escape(pid)}/alt.txt — '
            f'texto alternativo por lámina</div><pre>{html.escape(at)}</pre></div>'
            f'</div></div>')

    doc = (f'<!doctype html><meta charset="utf-8">'
           f'<title>C.F.D.L. — Instagram · entrada y salida</title>'
           f'<style>{HOJA_CSS}</style>'
           f'<h1>C.F.D.L. — Instagram</h1>'
           f'<p class="intro">Cada fila enfrenta <b>la entrada</b> —el JSON exacto de esa '
           f'lámina en <code>posts/&lt;id&gt;.json</code>— con <b>la salida</b>: el PNG y, '
           f'debajo, el texto que lo acompaña. Una publicación son siempre las dos cosas.<br>'
           f'Las imágenes se muestran a <b>430&nbsp;px</b>, el ancho real en el feed de un '
           f'teléfono: <b>si la fecha no se lee aquí, el cartel ha fallado</b>, por bien que '
           f'se vea a 1080. La maquetación se ajusta en <code>src/_shared.css</code>, '
           f'nunca en el Python.</p>'
           + "".join(sec))
    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
        f.write(doc)


# ── principal ──────────────────────────────────────────────────────────────
def main():
    a = sys.argv[1:]
    tema = None
    # --pink y --citrine siguen aceptándose: eran los dos temas, y ahora son
    # dos de los cinco tonos.
    for k, v in (("--pink", "rosa"), ("--rosa", "rosa"),
                 ("--citrine", "ámbar"), ("--citrina", "ámbar"),
                 ("--ambar", "ámbar"), ("--zafiro", "zafiro"),
                 ("--moho", "moho"), ("--naufrago", "náufrago")):
        if k in a: tema = v
    fmt = None
    if "--formato" in a:
        fmt = FMT_ALIAS.get(a[a.index("--formato")+1], a[a.index("--formato")+1])
        if fmt not in FORMATOS:
            raise SystemExit(f"formato desconocido; usa {', '.join(FORMATOS)}")
    solo = a[a.index("--solo")+1] if "--solo" in a else None
    debug = "--debug" in a

    os.makedirs(SRC, exist_ok=True); os.makedirs(OUT, exist_ok=True)
    d = load_defaults()

    fich = sorted(f for f in glob.glob(os.path.join(POSTS, "*.json"))
                  if not os.path.basename(f).startswith("_"))
    ejemplos = set()
    if "--ejemplos" in a and os.path.isdir(EJEM):
        ej = sorted(glob.glob(os.path.join(EJEM, "*.json")))
        ejemplos = {os.path.splitext(os.path.basename(f))[0] for f in ej}
        fich += ej
    if solo:
        fich = [f for f in fich if solo in os.path.basename(f)]
    if not fich:
        print("no hay briefs que construir"); return

    # Sólo el HTML generado: _shared.css se escribe a mano y debe sobrevivir.
    for f in glob.glob(os.path.join(SRC, "*.html")): os.remove(f)

    briefs, avisos, hechos, gemelos = [], [], [], []
    for fp in fich:
        with open(fp, encoding="utf-8") as fh: b = json.load(fh)
        b.setdefault("id", os.path.splitext(os.path.basename(fp))[0])
        hechos += emit(b, d, tema, fmt, debug)
        cap = sidecars(b, d)
        briefs.append(b)
        if "--lint" in a: avisos += lint(b, d, cap)
        # --oscuro: cada publicación sale además en negro, en out/<id>-oscuro/.
        # Lo blanco pasa a negro; lo que ya era zafiro se queda.
        if "--oscuro" in a and b["id"] not in ejemplos:
            g = copy.deepcopy(b)
            g["id"] += "-oscuro"
            g["estilo"] = "cartel"
            if g.get("suelo", "blanco") == "blanco": g["suelo"] = "negro"
            for sl in g["slides"]:
                if sl.get("suelo") == "blanco": sl["suelo"] = "negro"
            hechos += emit(g, d, tema, fmt, debug)
            sidecars(g, d)
            gemelos.append(g)

    # render.sh no puede adivinar el tamaño de ventana de cada página: se lo
    # decimos aquí, en texto plano, para no meter jq ni python en el bash.
    with open(os.path.join(SRC, "_sizes.txt"), "w", encoding="utf-8") as fh:
        for plano, base, W, H, _ in hechos: fh.write(f"{plano} {base} {W} {H}\n")

    if "--verificar" in a:
        cal = leer_calendario()
        print(f"calendario: {len(cal)} entradas datadas")
        for b in briefs:
            # Un ejemplo ilustra una plantilla; no anuncia nada que el
            # calendario tenga que confirmar.
            if b["id"] not in ejemplos: avisos += verificar(b, cal)

    if "--indice" in a:
        indice(briefs + gemelos, d, hechos)
        print("hoja de entrada/salida → out/index.html")

    porfmt = {}
    for *_, f in hechos: porfmt[f] = porfmt.get(f, 0) + 1
    detalle = ", ".join(f"{v} en {k}" for k, v in sorted(porfmt.items()))
    print(f"{len(briefs)} briefs, {len(hechos)} láminas ({detalle}) → src/*.html")
    print(f"{len(briefs)} carpetas en out/ — imagen(es) + caption.txt + alt.txt")
    if avisos:
        print(f"\n{len(avisos)} aviso(s):")
        for x in avisos: print("  ·", x)
    elif "--lint" in a or "--verificar" in a:
        print("sin avisos")


if __name__ == "__main__":
    main()
