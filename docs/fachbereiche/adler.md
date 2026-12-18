# Adler 3D viewer integration

The Adler viewer is an optional local 3D flight over Middle-earth. Its local
server runs on `http://127.0.0.1:8946` and serves
`/prototyp/adler-kompakt-eriador.html?region=<key>&area=<key>`.

## Configuration (`php/src/Adler.php`)

- `Adler::aktiv()` is the single switch: loopback hosts (`127.0.0.1`,
  `localhost`, `::1`) turn it on; every public host keeps it off. The
  environment variable `LLB_ADLER_AKTIV` overrides either direction.
- `Adler::basis()` defaults to `http://127.0.0.1:8946`; `LLB_ADLER_BASIS`
  overrides it (trailing slash stripped).
- `Adler::ROUTEN` prepares `/de/adler/`, `/en/eagle/` and `/fr/eagle/`. They
  are not wired into navigation or the router yet, so the public site has no
  dead links; the start-page feature and every viewer action are rendered only
  while `Adler::aktiv()` is true.
- `Adler::link()` builds only `?region=` and `?area=` with the exact
  `encodeURIComponent` encoding; a missing or invalid side falls back to the
  general viewer URL without query. No `map`, `lat`, `lon`, `kind` or `id`
  parameters exist.
- `web/adler-link.js` is the browser twin (`window.MQL_ADLER`): general URL,
  `link(region, area)`, coverage lookups (`linkFuerKarte`, `linkFuerArea`) and
  the anchor helper. The server injects `window.MQL_ADLER_KONFIG`.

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

- Start page (`app/start.twig`, `start-<lang>.twig`): local-only feature
  "Flieg wie ein Adler durch Mittelerde" with one action to the explicit
  covered Bruchtal area (`region:Eriador`, `area:The Trollshaws:Rivendell Valley`).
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

## Checks

- `python3 tools/adler_abdeckung.py --pruefen`
- `python3 -m unittest tests.test_adler tests.test_sprachinventur tests.test_texte_i18n tests.test_abstaende tests.test_breakpoints`
- `node tests/test_adler_link.js`
- `NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_adler.js http://127.0.0.1:8817`
- Local screenshots from that run live under `~/.cache/llb-screens/adler-2026-12-18/`.
