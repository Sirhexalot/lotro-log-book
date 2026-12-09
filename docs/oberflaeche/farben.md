# Colour world, type and markers

Status: 09.12.2026. The site uses one colour world in a light and a dark version,
plus a separate set of marker colours that no theme may reuse.

## Three colour systems, not one

The earlier palette let a single gold carry the brand, the links, the buttons and
the markers at once. On warm paper that read as one beige field: the accent was
too close to the background, and every darkened marker turned brown. The three
jobs are now separate.

| System | Role | Token | Used by |
|---|---|---|---|
| Brand | mark and wordmark only | `--gold` | `.katalog-marke`, `.logo` |
| Interface | accent colour | `--akzent` | buttons, active controls, link hover, focus rings, progress bar fills |
| Markers | item quality, values, progress states | `--selten-1…5`, `--wert`, `--offen/--fertig/--laufend` | item names, set pieces, value rows, status chips, map pins |

Rules that follow from it:

- Gold appears in the logo and nowhere else. A gold button or a gold link is a
  bug.
- The accent carries interaction and progress bar fills. In the interface it
  marks the primary action, the active tab, the current navigation entry,
  a selected control, the focus ring and hover. Text links keep the body
  colour with an underline and turn accent
  on hover, so a page of references stays readable instead of turning blue. A
  heading, an eyebrow or a subheading never uses it; those use `--text` or
  `--schwach`.
- Marker colours are game semantics. They stay out of the interface palette and
  are identical in every colour world; only their per-theme value changes.
- A component references a token, never a hex value. `tests/test_theme.py`
  rejects a direct colour in any stylesheet but `gemeinsam.css`.

## The surface ladder

Light and dark each have four fixed steps, and depth comes from the step, not
from a shadow:

| Step | Light | Dark | Role |
|---|---|---|---|
| Page | `#f5f5f3` | `#151618` | `--grund` |
| Band | `#eaeae7` | `#1b1c1e` | `--kopf-flaeche`: header and footer |
| Card | `#fbfbfa` | `#222427` | `--fläche`, `--llb-flaechen-ton` |
| Quiet | `#f1f1ee` | `#2b2d31` | `--fläche-hell`: values, rewards, nested cards |

`data-ton="hell"` on a surface marks the quiet step, so a block inside a block
still reads. Borders use `--rand` (light `#d5d7d4`, dark `#404247`).

## Text and accent

| Token | Light | Dark | Contrast |
|---|---|---|---|
| `--text` | `#212326` | `#efefed` | 17,9 : 1 / 14,6 : 1 on the card |
| `--schwach` | `#595e62` | `#b3b6b9` | 7,6 : 1 / 6,8 : 1 |
| `--akzent` | `#294d93` | `#a9c5ff` | 7,7 : 1 / 7,6 : 1 |
| `--akzent-schrift` | `#fafafa` | `#151a27` | text on a filled accent |

## Markers

Item quality keeps the game's five hues as its own set, chosen per theme so a
16-px name stays readable on the card:

| Step | Light | Dark |
|---|---|---|
| Gewöhnlich | `#4a4a4a` | `#d8d2c4` |
| Ungewöhnlich | `#8a5e00` | `#e0c15c` |
| Selten | `#70428f` | `#b98cd6` |
| Episch | `#176b70` | `#6fc3c3` |
| Legendär | `#b5540a` | `#e6a94d` |

The quintessence is one rule in one place: item title, set piece, list row and
vendor row all read `--selten-n`. Earlier the light variants lived only in the
vendor stylesheet and the catalogue used the dark palette at 1,3 : 1.

Values use `--wert` (light `#2f6b3a`, dark `#8ab681`). All progress bars use
slate blue (`--akzent`) for the filled portion and keep a neutral track.
Progress status colours (`--offen`, `--fertig`, `--laufend`) are separate.

## Typography

Page title and section headings are serif (**Source Serif 4**, OFL, self-hosted
in `web/fonts/`), everything operated on stays sans (Roboto):

- `h1` and `h2` — Source Serif 4, weight 600. One rule covers the page title,
  the heading inside a surface, a plain section, a tab panel and a disclosure
  that acts as a heading, so the same level never renders in three weights.
- `h3` and below, plus tabs, filters, lists and values — Roboto.
- An application page (map, quest overview, finder) uses the same serif for its
  page title and its section headings — they are `h1`–`h3` there. `h4` and below
  stay sans, like the panels and filter groups they head.

## Where the theme is applied

`web/gemeinsam.css` owns the tokens; `web/theme-init.js` sets `data-theme`
before the first paint. `web/theme-light.css` only adapts surfaces that sit on
dark game art (map overlays, markers, loader) and never restates a token.
