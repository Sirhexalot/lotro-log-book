# Breakpoints

One scale for the components, one axis for the shell, three deliberate single
cases. Before 08.12.2026 the stylesheets carried eighteen almost identical
phone values (600, 640, 641, 720, 760, 768), which is why two components could
switch to their mobile layout at different widths.

## The scale

| Group | Values | Meaning |
|---|---|---|
| Components | **700, 900, 1000, 1200, 1400** | Phone/tablet, compact desktop, desktop, wide, widest |
| Band bounds | 701, 901, 999 | Upper bound of a `min-width` band; never a step of its own |
| Shell | 768, 992, 1200, 1400 | `--huelle`: 720 / 960 / 1140 / 1320 px content width |
| Single cases | 359, 420, 520 | Narrowest map bar, advisor column, adventure legend |

The shell is its own axis on purpose: pulling 768 down to 700 would give a
720-px window a 720-px shell plus its padding, so the header would overflow.
992 is the same for the 960-px content width.

## What moved (08.12.2026)

| Old | New | Where |
|---|---|---|
| 600, 640, 641, 720, 760 | 700 (641 → 701) | lists, tables, start, catalog, place, advisor, adventure |
| 980 | 900 | adventure |
| 1099 | 999 | upper bound of the start-page band |
| 1100 | 1000 | start, progress dashboard |
| 1240 | 1200 | map landscape column, old map stylesheet |

Visible consequence: between 1000 and 1099 the start page now shows the wide
hero (text left, map right) instead of the narrow centred one; between 701 and
760 the text pages use the desktop spacing; between 901 and 980 the adventure
page uses its compact layout. Checked with screenshots before/after at 680,
740, 950, 1050 and 1220 px on start, vendor list, quest page, map and finder —
no horizontal overflow at any width.

## Adding a value

A new breakpoint needs an entry in `ERLAUBT` in `tests/test_breakpoints.py`
and a row in this table. The test refuses any px value in a `@media` condition
that is not listed, and it also fails when one of the five component steps
disappears from the CSS.

## Checks

- `tests/test_breakpoints.py` — the values, the component set, the shell axis,
  and that no old phone value returns.
- `tests/browser_entitaeten_matrix.js`, `browser_filter_php.js`,
  `browser_reiter.js` — the layouts at 390 and the desktop widths.
- The **Breiten** section of the component gallery (`/de/bausteine/`) shows the
  page in 390/768/1000/1280 iframes side by side.