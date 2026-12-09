# Rules for links and type

Status as of 09.12.2026. These rules apply to all website pages and supplement the
common design rules in `AGENTS.md`.

## Links by function

- **Text links** carry the body colour (`--text`) and a visible underline. The
  accent belongs to the primary action and the active state, so a page full of
  references does not read as a field of blue. Hover and keyboard focus turn a
  text link accent (`--akzent`).
- **Visited text links** keep the body colour. There is no own visited colour.
- **The primary action** — the one filled button of a page
  (`data-art="haupt"`) — and every **active state** (current tab, current
  navigation entry, selected control, pressed toggle) carry the accent.
- **Breadcrumbs and footer links** are subordinate: muted text colour, no
  permanent underline; on hover and keyboard focus they are highlighted.
- **Buttons and button-like links** keep a surface and receive an explicit text
  colour. A secondary bordered button keeps the accent label; a text action
  beside a button follows the text link rule.
- **Navigation, tiles, result surfaces and map links** keep their respective
  own component rendering: the name in body colour, the accent on hover. The
  surface change already signals that the whole row is clickable, so it is not
  additionally underlined like a text link.
- Keyboard focus must be clearly visible (`:focus-visible`, accent ring).
- No page may fall back to the browser's default link blue; `gemeinsam.css`
  sets a body-colour floor for every anchor and the component rules refine it.

## Colours and information roles

- Introduce no new colour. Gold stays in the mark and wordmark, the accent is
  the interface colour, and semantic colours keep their own role.
- Semantic colours, especially item rarities, must not be
  overwritten by a general link rule.
- No broad rule like `.katalog-seite a { color: ... }`: it overrides
  breadcrumbs, footer links, buttons and semantically coloured content.
- Define link states deliberately via role and component. With exceptions from
  general rules always check colour and decoration together.

## Type

- The website font is locally delivered Roboto from `web/fonts/`; do not include a
  Google Fonts URL. Monospace remains a separate special case for code
  (`--mono`).
- Use font family (`--schrift`), weights (`--gewicht-*`), line heights
  (`--zeile-*`) and font sizes (`--text-*`) centrally in `gemeinsam.css`.
  The base levels are body text `--text-normal`, operation
  `--text-bedienung`, section `--text-abschnitt` and title `--text-titel`;
  compact levels only for dense metadata and map labels.
- Do not arbitrarily shrink metadata and operating notes. Mobile tabs
  remain at least at the operation level; dense map controls
  may be compact only if legibility and operability are preserved.
- The hierarchy and the line flow must work on desktop, tablet and mobile;
  cause no additional horizontal page overflow on narrow
  displays.

## Check on changes

Check representative application and catalogue pages, among them content links,
breadcrumbs, buttons, tiles and semantically coloured titles. Consider hover,
keyboard focus, visited states, DE/EN/FR as well as desktop, tablet and mobile.
After CSS changes on catalogue pages check in particular
that no links fall back to browser default blue.

The implementation lies in `web/gemeinsam.css` and the area CSS files.

## Map actions on detail pages (23.11.2026)

A place that the game data really records may offer a map action. The address
carries the target in the query, so it is shareable and survives a reload:

- Quest or deed: `?id=<ID>` opens the area, selects the entry and jumps to its
  most precise map.
- Vendor: `?vorkarte=<map>&haendler=<ID>` turns the vendor layer on, limits the
  view to that vendor and marks it. A vendor detail links every recorded place;
  a short vendor source (up to five) on an item or recipe page offers the same
  places as an expandable "Wo" list. A vendor list row keeps only its detail
  link.
- Landmark or quest giver: `?vorkarte=<map>&punkt=<lat>,<lon>&name=<name>`
  draws one temporary marker. It is not a quest dot and does not change the
  list or the filter. Without a recorded coordinate no link and no pin exist.

**"Wo" never appears inside any list.** On item and recipe detail pages, a
source group of up to five entries is rendered as short source rows; each
source's "Wo" disclosure sits beside, not inside, that list row. From six
entries the shared filter list takes over and contains no place disclosures.
Recipe sources use the same threshold and the separate vendor/barter filter
adapters as item sources. A source row in a filtered list carries identity and
classification only; repeating places in every row would add noise and
duplicate links. The item and recipe models build the same place entries the
vendor page shows (`vendor_source_places` in `php_viewmodel.py`), so name,
chain, coordinates and both actions read the same on both pages; nothing is
merged, because the vendor page lists every recorded position as well.

The "Wo" list is a `<details>` element from the shared place component
(`ort.quellen` in `components/ort.twig`), so it works without JavaScript. On
item and recipe pages it sits beside the short source row, never inside a
filtered list row or another link.
