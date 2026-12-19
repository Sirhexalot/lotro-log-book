# Adler 3D viewer integration

The Eagle project is the optional 3D exploration mode. The localized
information/entry pages are `/de/adler/`, `/en/eagle/` and `/fr/eagle/`.
Local development can use the prototype server on `http://127.0.0.1:8946`.

## Configuration (`php/src/Adler.php`)

- `Adler::aktiv()` is the single switch: loopback hosts (`127.0.0.1`,
  `localhost`, `::1`) turn it on; every public host keeps it off. The
  environment variable `LLB_ADLER_AKTIV` overrides either direction.
- `Adler::basis()` defaults to `http://127.0.0.1:8946`; `LLB_ADLER_BASIS`
  overrides it (trailing slash stripped).
- `Adler::ROUTEN` and `Catalogue::APP` expose `/de/adler/`, `/en/eagle/` and
  `/fr/eagle/`, with canonical and alternate-language links. The PHP front
  controller already routes language paths, and Apache's language-path rule
  sends them to that controller.
- The launch URL is configurable with `LLB_ADLER_VIEWER_URL`; use a versioned
  same-origin viewer entry point for production. Local development defaults to
  `http://127.0.0.1:8946/prototyp/adler-kompakt-eriador.html`. The viewer remains
  disabled on public hosts unless `LLB_ADLER_AKTIV` explicitly enables it.
- Production pins `LLB_ADLER_VIEWER_URL` to
  `https://llb.sirhexalot.de/adler/preview/code/e78916c21aff2e0fe08c282a94cb066fefe81901fcfa9365b08844026eaf294d/`
  for existing map and place viewer links and `LLB_ADLER_3D_BASIS` to
  `https://llb.sirhexalot.de/adler/preview/code/82f5878bc826e6edfd5f6031a61135ac847ea0a94b417948446e48dc1aa0ed13/`
  for the standalone 3D routes and localized tab title. The PHP routing block sets both URLs and
  `LLB_ADLER_AKTIV=1` before the generic localized-route rule.
- The page, homepage card and launch actions are localized. The World menu
  keeps one Adler entry, **Über den 3D-Atlas**, which opens the information
  page. The start-page World card and feature button both lead to the
  localized information page. A fallback notice is shown when the viewer is
  unavailable; the page no longer links to the 2D map.
- `Adler::link()` builds only `?region=` and `?area=` with the exact
  `encodeURIComponent` encoding; a missing or invalid side falls back to the
  general viewer URL without query. No `map`, `lat`, `lon`, `kind` or `id`
  parameters exist.
- `web/adler-link.js` is the browser twin (`window.MQL_ADLER`): general URL,
  `link(region, area)`, coverage lookups (`linkFuerKarte`, `linkFuerArea`) and
  the anchor helper. The server injects `window.MQL_ADLER_KONFIG`.

## Standalone 3D route

The separate viewer route is `/de/adler/3d/`, `/en/eagle/3d/` and
`/fr/eagle/3d/`; arbitrary lowercase slug tails stay on the same route and are
interpreted by the viewer. The PHP router returns the standalone viewer
document without wrapping it in the LLB shell. `Adler3d` reads
`adler-kompakt-eriador.html` from the exact versioned code directory in the
release tree, injects a `<base>` plus localized canonical and `hreflang`
metadata, and otherwise leaves the viewer document intact. Its response is
`no-cache`.

The route is enabled when `LLB_ADLER_3D_BASIS` names a same-origin path of the
form
`https://llb.sirhexalot.de/adler/preview/code/<64-character-lowercase-hash>/`
and that code directory is present in the release tree. No remote request is
made and the viewer base is never taken from a request parameter. For isolated
front-controller tests only, `LLB_ADLER_3D_CODE_ROOT` can point at a temporary
fixture tree; production leaves it unset. The loader injects
`<base href="…/adler/preview/code/<hash>/">` as the earliest URL-bearing head
element, directly after the leading meta tags (charset, viewport, viewer meta)
and **before** `favicon.svg`, the viewer's bare-import import map and every
module script. This order is essential: placing `<base>` after the import map
made `"three": "./vendor/three.module.js"` resolve to `/de/adler/3d/vendor/…`
instead of the versioned code directory and left the viewer at 0 %.

The live 19.12.2026 routes are `/de/adler/3d/`, `/en/eagle/3d/` and
`/fr/eagle/3d/`; the default first tour starts at Bree's Westgate and resolves
to `/…/3d/eriador/bree-land/bree/`. The standalone viewer links from the landing
page CTA, the start-page feature, its World card and the World menu's
**Über den 3D-Atlas** use the localized routes/information page. Existing map
3D buttons and older `?region=&area=` links remain unchanged on the earlier
`e789…` viewer. The standalone title is localized and follows the selected
place (for example, DE `Bree · Flieg wie ein Adler durch Mittelerde`). The
final viewer build `82f5878…` also includes the Fangorn fix; its release files
were verified by the Eagle subchat as 55/55 HTTP 200 with matching bytes and
SHA hashes. The 19.12.2026 live check confirmed the Bree and Fangorn routes and
localized place titles in DE/EN/FR, with no failed requests or browser
exceptions. The information page/slider passed in all three languages; the
complete live release gate passed 27 page, 36 entity, 99 list, 18 redirect,
19 use-case, import and seven visual-reference checks, plus the 392,640-URL
inventory. The three start-page visual references were refreshed after
reviewing the localized Adler feature in the screenshots.

## Coverage (`tools/adler_abdeckung.py`)

The tool reads the Adler export
`../lotro-log-book-eagle/assets/stream/gebiete-neu.json` read-only, compares it
with `web/areatree-<lang>.js` and writes `web/adler-gebiete.json` and
`web/adler-gebiete.js`. Checked stock (15.12.2026 export): 8 regions, 78 zones,
630 areas.

Included are only complete areas (labels in all three languages, map ID, frame,
block window, cache region) that are not Festival Grounds/event areas and match
a level-2 areatree node in all three languages (same key, parent, normalised
label and client IDs). The current result is 615 areas, 4 excluded event areas
and 11 incomplete `Rohan - Eastemnet` areas.

Map IDs resolve deterministically to a covered level-2 area: a covered exact
level-2 areatree map node wins first (Bree `268437716` -> `area:Bree-land:Bree`);
otherwise covered areas directly mapped to the map in the Adler export are
candidates (Bruchtal `268437713` -> `area:The Trollshaws:Rivendell Valley`, The
Shire `268437678` -> `area:The Shire:The Hill`), and a level-1 zone map without
direct owners falls back to its covered level-2 zone children (Central Gondor
`268450882` -> `area:Central Gondor:Pelargir`). Among several candidates the
area with the most evidenced entries in the Adler export
(`evidence.quest_deed_entries`) wins, ties broken by area key. Single Adler map
owners keep the old `unique` rule. Result: 200 map IDs resolve (115
`exact-level2`, 59 `adler-map`, 19 `unique`, 7 `zone-descendant`), 184 of 186
level-1/2 maps are covered. Gaps: Ringló Vale `268450894` and Ikorbân Valley
`268454617` have no covered area; the Eriador overview `268437557` (tier 1,
three instance-like owners) and event/interior maps stay without a link.

## Surfaces

- Start page (`app/start.twig`, `start-<lang>.twig`): the feature
  "Flieg wie ein Adler durch Mittelerde." has one action to the localized
  information page. The World card carries **Adler 3D** to that same page
  while Adler is active; the main World menu keeps only **Über den 3D-Atlas**.
- Information/landing page (`app/adler.twig`, `web/adler.css`): the wide
  two-column hero combines localized first-person copy and a keyboard-operable
  four-image slider. Bree, Rivendell, Isengard and Forochel are real captures
  from the viewer, with controls, captions, localized alt text, reduced-motion
  handling, and no autoplay. The Bree tour is the primary CTA; there is no 2D
  map link. A desktop hint and three short personal paragraphs stay in the
  text column. `style.css` must not be loaded here: its application `main`
  grid columns squeeze the page. At 900 px and below, the image and copy stack;
  mobile keeps the CTA and hint visible.
- Main map (`app/karte.twig`, `web/app.js`): compact third link "3D" next to
  Gelände/Spielkarte (aria-label/title explain the new tab), opens a new tab,
  updates with every map change, hidden
  below 1000 px and hidden while an indoor room or an unresolved map is shown.
- Adventure overview, travel planner, resource detail, landmark detail and
  the shared place component (`components/ort.twig` + `web/ort.js`) show
  "In 3D ansehen" only for uniquely resolved outdoor maps; the picker updates
  its shared link when the active place row changes. The travel planner keeps
  one general link without query and adds specific links only on route map
  cards with an unambiguous area context.

## Known limits (live 19.12.2026)

- The viewer does not render NPCs or animals yet; loading those families is
  intentionally off by default.
- The Fangorn blue object meshes are still present in the live viewer build:
  the release ships without the Fangorn object filter fix.
- The viewer has no flight button; starting at Bree Westgate is the intended
  default.
- `<base>` order and import-map resolution are covered by
  `tests/test_adler.py`; the live loader HTML is checked for DE/EN/FR before
  release.

## Checks

- `python3 tools/adler_abdeckung.py --pruefen`
- `python3 -m unittest tests.test_adler tests.test_start_adler_text tests.test_adler_seite tests.test_sprachinventur tests.test_texte_i18n tests.test_abstaende tests.test_breakpoints`
- `node tests/test_adler_link.js`
- `NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_adler.js http://127.0.0.1:8817`
- `NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_adler_seite.js http://127.0.0.1:8817`
- `NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_menue_sync.js http://127.0.0.1:8817`
- Local screenshots from the start/map checks live under
  `~/.cache/llb-screens/adler-2026-12-18/`; the landing-page captures live under
  `~/.cache/llb-screens/adler-2026-12-19/`.
