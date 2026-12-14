# Fuentes — de dónde sale el contenido del sitio

Mapa entre cada sección del sitio y su material en bruto, que vive en el Google Drive del
colectivo (carpeta sincronizada localmente). **Trabajar por defecto sobre la copia local**; el
conector de Drive, sólo cuando haga falta (ver `CLAUDE.md`).

Raíz del Drive:

```
/Users/mduranfrigola/Library/CloudStorage/GoogleDrive-miquelduranfrigola@gmail.com/My Drive/Documents/Writing/CFDL
```

| Sección del sitio | Archivo(s) en el repo | Material original en el Drive |
|---|---|---|
| Eventos (`docs/eventos.html`) | `content/events/calendario-eventos.md` | `Eventos/<ciclo>/` — docs «Actividad», dosieres y `Carteles/` de cada ciclo (14.4, La Magistral, En Voz Alta, Libros del Baobab, Almíbar Off, Equinoccio Sound, Welcome Summer, Cines Casablanca, Salut Drets Acció). `Tragaluz/` sólo guarda el dossier de prensa de Vicente Navarro (sello El Tragaluz): archivo, no evento |
| Galería (`docs/galeria.html`) | `studio/gallery/originales/` → `tratar.py` → `docs/gallery/` | `Seleccion/` (ver su `SELECCION.md`), escogidas de las `Fotos/` de cada evento; los másteres, en `Contenido/GitHub/studio/gallery/originales/` |
| Manifiesto (`docs/manifiesto.html`) | `docs/assets/docs/Manifesto_Fuera_De_Lugar.pdf`, `docs/assets/images/` | `Contenido/Manifiesto/` — traducciones (ES/CA/EN/DE/FR/PT/AST) y `Manifiesto/Fotos/` |
| Branding (logo, tipografía) | `studio/brand/` → `docs/assets/logo/`; `docs/assets/fonts/` | `Branding/` — logo anterior, favicon, fuentes; `Contenido/GitHub/studio/brand/` — PNG y bocetos de la marca |
| Traducciones del manifiesto (referencia) | `skills/brand-content/references/manifesto/` | `Contenido/Manifiesto/` |
| Archivo de Instagram | — (sólo en el Drive) | `Instagram/` — copia de lo publicado en @cfueradelloc, con `index.md`; la escribe la skill `instagram-archive` |
| Instagram (@cfueradelloc) | `studio/instagram/posts/*.json` → `studio/instagram/out/*.png` | `Eventos/<ciclo>/Carteles/` — carteles anteriores; `Eventos/<ciclo>/<autor>/` — retratos y portadas |

## Cómo actualizar eventos
1. Edita `content/events/calendario-eventos.md` (la lista canónica).
2. Refleja los cambios en `docs/eventos.html` (estructura *Próximos* / *Pasados*).
3. Las fotos siguen el proceso de `studio/gallery/README.md` — nunca a mano en `docs/gallery/`.

## Cómo anunciar en Instagram
Las imágenes se generan en `studio/instagram/` (ver su README y la skill `instagram-post`).
El calendario manda: primero la entrada en `calendario-eventos.md`, después el brief.

## Archivo de Instagram
Lo publicado en [@cfueradelloc](https://www.instagram.com/cfueradelloc/) se descarga en
`Instagram/` del Drive con la skill `instagram-archive`
(`skills/instagram-archive/scripts/archive.sh chrome`). Cotejar su `index.md` con
`calendario-eventos.md` y resolver ahí las notas ⚠️ «por confirmar».

Mientras Instagram bloquee la descarga automática, el archivo vigente son las **capturas**
(`Instagram/Screenshot 2026-10-03 …png`, 34 publicaciones de jun 2025 a oct 2026); de ahí
sale la revisión del calendario del 3 oct 2026. Las plantillas de
`studio/instagram/` se dedujeron de los carteles del Drive; las publicaciones reales del
archivo sirven para afinarlas.
