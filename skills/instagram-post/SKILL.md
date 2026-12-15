---
name: instagram-post
description: Create an Instagram post for C.F.D.L. — an event, a cycle, a reminder, a manifesto quote, a post-event recap, a generative piece — as an image (or carousel) plus its Spanish caption, in 4:5, 1:1 or 9:16. Use this when asked to announce an event on Instagram, make a poster or cartel for @cfueradelloc, prepare a social post or story for the collective, or turn a calendar entry into an image.
---

Turns an event into **an image and a text** — a post is always both — using
`studio/instagram/`. The script is deterministic; the judgement is yours.

## 1. Get the facts from the calendar, not from memory

`content/events/calendario-eventos.md` is the single source of truth for date, weekday,
time, venue and cycle. Read the entry first.

**If the event is not there, add it there first.** Announcing something the calendar does
not know about is how the two drift apart. `--verificar` warns but never auto-fills.

## 2. Decide the shape before writing any JSON

**Template** — eleven, listed with their block caps in `studio/instagram/README.md`:
`evento`, `ciclo`, `recordatorio`, `cita`, `portada`, `retrato`, `programa`, `datos`,
`resumen`, `pieza`, `numero`. One runnable example of each lives in
`studio/instagram/ejemplos/` — read those before inventing anything.

**How many slides.** One for a reminder or a quote. Three for an event: `portada` or
`evento`, then the text on `"superficie": "oscuro"`, then the practical details. Four for
a cycle. The block cap is enforced, because a feed image is seen at ~430 pt and the full
printed-poster inventory is illegible there.

**Format.** `feed` 1080×1350 by default. `historia` 1080×1920 for stories — note its
margins are large because Instagram's own UI covers the top and bottom. `cuadrado` when it
also goes elsewhere. `"formatos": ["feed","historia"]` renders the same brief in several.

**Look.** The posts look like cfdl.site. `"suelo"` picks the ground — `blanco` (default),
`zafiro` or `negro` — per post or per slide; keep posts light: black only now and then. Text is black and sapphire on
white, cream on dark; every text block shares one left edge (the date too); amber is only the mark and a tiny accent, never on sapphire. No pastels, no duotone,
no italics. In a carousel, vary the ground between slides instead of adding colour.

**Photo.** `docs/gallery/*.jpg` is already published and safe — reference it as
`docs/gallery/<file>.jpg` (paths are resolved from the repo root). Author portraits are in
Google Drive (`Eventos/<ciclo>/<autor>/`): copy them into
`studio/instagram/assets/retratos/` (a link into Drive, never in git) and check the
collective may publish them. A
type-only slide always beats a bad crop. Photos are always framed whole, in natural
colour, inside the margins — never full-bleed, never with text on top, never cropped.
A `portada` is the cover: ruled header (cycle left, date right), the photo, then the name
very large; with a portrait photo the `subtitular`/`bio` sit beside it.
A photo can also be the whole background: `"foto": {"forma": "sangre"}` (monochrome,
under a veil, text at the bottom or `"texto": "arriba"`). It is cropped to 4:5, so check
the render: no one cut by the edge, no face under the type.

There is a second, bolder style, `"estilo": "cartel"` (what `--oscuro` renders): giant
name, the date as giant numerals, monochrome cream-and-black photos, secondary text
resting on the footer. Photo `zoom`/`encuadre` may only lose background, never cut a
person; look at the render after setting them.

The collective's photo rules apply here too (see "Photo curation" in `CLAUDE.md` and
`studio/gallery/README.md`): **look at every photo before using it** (open the file, and open the render afterwards) and reject any where a person is cut by the edge of the frame — in the photo's own framing or in the slide; **never crop through a head**, no near-duplicate shots in one
carousel, and use the treated copies in `docs/gallery/` — never re-treat them.

**Logos.** The collective's spiral mark is drawn in every footer automatically
(`"marca_cfdl": false` removes it); `"marca_grande": "linea"` sets it large as the headline
of a `portada` or `recordatorio`. Other people's logos go in `assets/logos/` and default to
flat ink — see that folder's README. Don't switch them to `color` unless someone requires it.

**Book covers.** `portadas` draws a row of covers; the files live in `assets/portadas/`.
Two or three at most — they count against the slide's block cap.

## 3. Write the brief

One JSON file in `studio/instagram/posts/`, named `AAAA-MM-DD-slug.json`.
`posts/_ejemplo.json` lists every key. `plantilla` is the only required key in a slide;
everything else draws only if present, so omit rather than empty-string.

Write `caption.texto` and every slide's `alt`. Leave the caption out and the build emits a
`[PENDIENTE]` scaffold that the linter rejects — deliberately, because half a post is not
a post.

## 4. Copy

Read the **"Writing style — C.F.D.L. voice"** section of `CLAUDE.md` and apply it — it is
canonical for grammar, register, the spaced em dash, naming and captions.
`skills/brand-content` covers palette and typography. Don't restate those rules; follow them.

The linter mechanises part of it (no exclamation marks, no emoji, no calls to action —
including "desliza" and "link en bio" — no hyphen where an em dash belongs, no Title Case)
but it cannot tell you whether the sentence is any good. Two to four declarative sentences,
then the practical block. Hashtags are off by default and should stay off.

## 5. Build, render, look

```bash
cd studio/instagram
python3 build_posts.py --lint --verificar --indice
bash render.sh
open out/index.html
```

Fix every warning before showing anything. Then actually look: `out/index.html` puts the
input JSON, the rendered PNG and the caption side by side, with the image at **430 px, the
real width in a phone feed**. *If the date is not readable there, the poster has failed*,
however good it looks at 1080.

A magenta band on a render means the page failed its own check — something left the canvas,
two zones collided, or two texts overlapped. Never ship one.

Show the user the PNG **and** the caption text. Both, every time.

## 6. Tuning is CSS, never Python

Layout lives in `studio/instagram/src/_shared.css`. `open src/<id>-01.html` in a normal
Chrome tab — it is 1:1 — and edit that stylesheet in DevTools. `build_posts.py` emits
structure and data-driven custom properties; putting design decisions in it would mean a
regenerate-and-rerender cycle for every nudge.
