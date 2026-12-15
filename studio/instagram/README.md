# Instagram — C.F.D.L.

Genera las publicaciones de [@cfueradelloc](https://www.instagram.com/cfueradelloc/) a
partir de datos estructurados, en la identidad del colectivo.

Mismo método que `studio/tshirts/`: un emisor en Python de sólo biblioteca estándar
escribe `src/*.html`, y `render.sh` los fotografía con Chrome sin cabeza. Sin paso de
compilación, sin dependencias.

## Entrada y salida

**Una publicación son siempre dos cosas: una imagen y un texto.** El generador escribe
las dos.

```
ENTRADA                        SALIDA
posts/<id>.json  ──────────▶   out/<id>/01.png       la imagen
                               out/<id>/02.png       …y las demás, si es carrusel
                               out/<id>/caption.txt  el texto que la acompaña
                               out/<id>/alt.txt      el alternativo, una línea por lámina

                               out/index.html        todo lo anterior, enfrentado
```

**Una carpeta por publicación.** Al publicar abres `out/<id>/`, arrastras los PNG en
orden de nombre y copias `caption.txt`. Nada que buscar entre archivos sueltos.

Con varios formatos el nombre lo dice: `01-feed.png`, `01-historia.png`.

Un brief mínimo y lo que produce:

```json
{
  "id": "2025-12-12-angela-mallen",
  "suelo": "blanco",
  "slides": [{
    "plantilla": "evento",
    "ciclo": "en-voz-alta",
    "titular": ["Ángela", "Mallén"],
    "tipo": "Lectura",
    "fecha": { "dia_semana": "viernes", "texto": "12 de diciembre", "anio": "2025" },
    "hora":  { "prefijo": "a partir de las", "texto": "19:30" },
    "lugar": "perecquiana",
    "alt": "Cartel de la lectura de Ángela Mallén."
  }],
  "caption": { "texto": "Cerramos «En voz alta» con Ángela Mallén…", "etiquetas": [] }
}
```

`plantilla` es la única clave obligatoria de una lámina. **Todo lo demás es un bloque que
se dibuja si está y desaparece si no** — por eso el mismo archivo sirve para un cartel
denso y para uno de tres líneas. Referencia completa y anotada en `posts/_ejemplo.json`.

**`out/index.html` es la pieza que hay que abrir para revisar**: enfrenta el JSON exacto
de cada lámina con el PNG que salió y con su texto. Las imágenes se muestran a 430 px, el
ancho real en el feed de un teléfono — *si la fecha no se lee ahí, el cartel ha fallado*.

## Reproducir

```bash
python3 build_posts.py --ejemplos --lint --verificar --indice
bash render.sh
open out/index.html
```

| bandera | qué hace |
|---|---|
| `--formato feed\|cuadrado\|historia` | fuerza la proporción en toda la tirada |
| `--ejemplos` | construye también `ejemplos/`, un brief por plantilla |
| `--solo <texto>` | sólo los briefs cuyo nombre contenga ese texto |
| `--lint` | voz de la casa, topes de bloques, archivos y textos alternativos que faltan |
| `--verificar` | contrasta fecha, hora y lugar con `content/events/calendario-eventos.md` |
| `--indice` | la hoja de entrada/salida en `out/index.html` |
| `--debug` | superpone la retícula, el recorte 3:4 y la zona insegura de historias |
| `SCALE=2 bash render.sh` | maestro al doble (Instagram recorta a 1080 de ancho) |
| `bash render.sh <texto>` | renderiza sólo las páginas que casen |

## Formatos

Las tres proporciones que usa Instagram. Un brief puede pedir varias a la vez con
`"formatos": ["feed","cuadrado","historia"]`; entonces la salida lleva el formato en el
nombre (`<id>-01-historia.png`).

| clave | tamaño | para qué |
|---|---|---|
| `feed` *(por defecto)* | 1080×1350 (4:5) | la publicación de feed; la que más superficie ocupa en el scroll |
| `cuadrado` | 1080×1080 (1:1) | cuando también se cruza a otras plataformas |
| `historia` | 1080×1920 (9:16) | historias. Márgenes de 260/300 px porque ahí es donde la interfaz de Instagram tapa el contenido |

Cada formato reajusta la escala tipográfica: lo que respira a 1920 de alto se ahoga a 1080.

## Plantillas

| plantilla | qué es | tope de bloques |
|---|---|---|
| `evento` | una sesión: nombre, fecha, hora, lugar, foto opcional | 6 |
| `ciclo` | varias fechas en una tabla, con hora y lugar comunes | 9 |
| `recordatorio` | nombre, fecha, hora y nada más | 4 |
| `cita` | fragmento del manifiesto, sólo tipografía | 3 |
| `portada` | foto a toda página con el texto encima — la lámina 1 natural de un carrusel | 5 |
| `retrato` | foto y texto en dos columnas; da aire a un nombre largo | 6 |
| `programa` | secuencia con horas y detalle por acto | 9 |
| `datos` | información práctica en pares clave/valor | 8 |
| `resumen` | lo que se publica *después*: rejilla de fotos y dos frases | 6 |
| `pieza` | obra generativa de `docs/output/`, con su «Técnica — detalle» | 5 |
| `numero` | una cifra a gran tamaño (14,4 km, una edición, un aforo) | 4 |

**El tope de bloques es real, no un consejo.** La anatomía completa de un cartel impreso
—lugar, ciclo, presentación, sigla, nombre, día, hora, foto, portadas, bio, aforo, web,
QR— es un inventario de A3 que se lee a un brazo de distancia. En el feed esa imagen se ve
a ~430 pt: meter los trece bloques deja el cuerpo de texto a ~8 px reales. El carrusel es
la válvula de escape, y el linter la obliga.

## El aspecto: el de cfdl.site

Las publicaciones se ven como el sitio (`docs/assets/css/base.css`):

- **Tres suelos** — `"suelo": "blanco"` (por defecto), `"zafiro"` o `"negro"`, por
  publicación o por lámina. Sin papel, sin grises, sin pasteles.
- **Una tinta** — crema sobre lo oscuro, con lo secundario al 66 %; sobre blanco, negro y
  zafiro. El ámbar es sólo la marca y un acento mínimo, y nunca va sobre zafiro.
- **La hoja.** Cada lámina se compone igual: arriba, una cabecera con filete —etiqueta
  a la izquierda (el ciclo o el `antetitulo`), dato a la derecha (la fecha en `portada`,
  o lo que diga `"cabecera"`)—; en medio, el contenido; abajo, la marca y la paginación.
  Todo el texto comparte el mismo margen izquierdo.
- **El cartel** es el estilo por defecto (`"estilo": "cartel"` en `defaults.json`;
  `"estilo": "hoja"` en una publicación o lámina vuelve a la hoja enmarcada). Cubre
  todas las plantillas: `resumen` pone hasta tres fotos en fila, enteras y a la misma
  altura; `numero` escribe la cifra como si fuera la fecha. En el cartel el nombre ocupa media lámina, la fecha se escribe en cifras
  («27.11») en el color de acento, lo secundario se apoya en el pie y el vacío no se
  reparte. Las fotos salen en un solo color, crema y negro (`"tratamiento": "color"` las
  deja como son); `"zoom"` y `"encuadre"` las acercan dentro de su marco — sólo para
  perder fondo, nunca para cortar a nadie. En una cita, `"acento": "…"` pinta esas
  palabras. Vale sobre los tres suelos.
- **La foto como fondo.** `"foto": {"src": "…", "forma": "sangre"}` en cualquier lámina
  pone la foto a toda página, en un solo color y bajo un velo; el texto se apoya abajo
  (`"texto": "arriba"` lo sube) y la fecha pasa a la cabecera. La foto se recorta al
  4:5 de la lámina: mira el render y mueve `"encuadre"` hasta que nadie quede cortado
  ni tapado por la letra. Ejemplo: `ejemplos/ej-15-sangre.json`.
- **Versión oscura.** `python3 build_posts.py --oscuro` saca además cada publicación en
  negro y en cartel, en `out/<id>-oscuro/`; `out/oscuro.html` las reúne.
- **Fotos enmarcadas, enteras, en color natural.** Nunca se escribe encima de una foto ni
  se recorta: va dentro de los márgenes, en su proporción. Si es vertical, el
  `subtitular` y la `bio` van a su lado; si es apaisada, debajo del titular.
- **Titulares a medida.** El cuerpo sale de la línea más larga: un nombre corto llega a
  150 px, un título largo baja hasta caber.
- **Tipografía** — Minion redonda en titulares (sin cursiva: sólo hay Regular y la
  cursiva sería falsa), Futura en versales para las etiquetas.
- `tono` sigue aceptándose en los briefs antiguos, pero ya no pinta nada.

## Logotipos

- **La marca del colectivo** es la espiral de `studio/brand`, en las versiones trazadas
  de `docs/assets/logo/`. Va en el pie de cada lámina (la «línea» de densidad `pequeno`)
  salvo `"marca_cfdl": false`. `"marca_grande": "linea"` la pone como titular, a gran
  tamaño, en `portada` y `recordatorio`.
- **Los logos ajenos** (lugar, colaboradores, quien financia) son archivos que se dejan a
  mano en `assets/logos/` y por defecto se pasan a **tinta plana**. Ver
  `assets/logos/README.md`.

## Dónde se toca cada cosa

- **`posts/*.json`** — la fuente escrita a mano. Un fichero por publicación.
- **`ejemplos/*.json`** — un brief por plantilla, ejecutable. Es la documentación real.
- **`src/_shared.css`** — **la superficie de ajuste**: retícula, escala, formatos,
  tratamiento de foto. Se escribe a mano; `build_posts.py` no la genera nunca. Para afinar
  un cartel: `open src/<id>-01.html` en una pestaña de Chrome —es 1:1— y edita esta hoja en
  DevTools. El Python emite estructura, no diseño.
- **`defaults.json`** — lo que no cambia: marca de contacto, aforo, lugares, ciclos.
- **`ref/`** — capturas de referencia del perfil real. Entrada, no salida.

## Decisiones que conviene no deshacer sin pensarlo

- **Un carrusel no es otro formato.** Son N imágenes del mismo tamaño. Una sola vía de código.
- **La fecha es la carga útil**, no una etiqueta: va en serif de display, no en sans versaleada.
- **Todo al mismo margen.** La fecha va alineada con el resto del texto. Hubo un
  desplazamiento fuera de la retícula y se retiró: se leía como un error.
- **El acento es puntuación** —un separador, el año, la lámina activa— nunca un campo.
- **Los colores salen de `studio/palette/`** (`src/_paleta.css`, generado con
  `python3 paleta.py --css`). `_shared.css` sólo los nombra: ningún hexadecimal a mano.
- **El fallback de las tipografías es `monospace` a propósito.** Si Chrome no carga los OTF,
  todo sale en Courier y el fallo es imposible de pasar por alto. Un fallback «Georgia,
  serif» daría un cartel creíble pero fuera de marca, que es peor.
- **El canario.** Cada página se autoexamina al renderizar y estampa una banda magenta si
  algo se sale del lienzo, si dos zonas se pisan o si dos textos se solapan. Los tres casos
  han ocurrido durante el desarrollo y ninguno rompía nada visiblemente en el HTML.

## Límites conocidos

- **Las fotos de `docs/gallery/` son casi todas apaisadas** (1600 px de ancho; hay unas
  pocas verticales). Por eso `foto.forma` es `banda` por defecto (1080×608, sin recorte
  en las 16:9): un recorte vertical tira medio encuadre y suele cortar cabezas.
- **El QR no se genera.** En Instagram apenas sirve —no se escanea la pantalla que tienes en
  la mano— y codificarlo sin dependencias son ~200 líneas.
- **Los retratos de autor y las portadas están en Drive** (`Eventos/<ciclo>/<autor>/`).
  Se copian a `assets/retratos/` y `assets/portadas/`, que son enlaces a
  `CFDL/Contenido/GitHub` — tampoco entran en git.
- **El perfil real no se ha podido leer** (exige inicio de sesión). Las plantillas se
  dedujeron de los carteles del Drive, del CSS del sitio y de las reglas de voz de
  `CLAUDE.md`. Deja capturas en `ref/` para afinarlas.
