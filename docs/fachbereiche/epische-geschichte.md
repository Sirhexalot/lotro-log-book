# Epic story: chain, stations, side content and view

Status as of 15.12.2026. The epic model is resolved once in the exporter and
catalogue; the website only consumes it.

## Catalogue model (schema 3)

`catalogue.json` (schema 3) carries:

- `epic_chains`: ten chains with `id`, `order`, `start` (only Before the
  Shadow) and ordered `books` (`id`, `order`, `kind`, `stations`).
- `epic_stations`: 908 stations with `id`, chain/book membership, `kind`,
  `chapter`, global `order`, `members`, transitive `implies`, and
  `counts_progress`.
- Per epic quest, `epic`: `chain`, `chain_order`, `start`, `book`,
  `book_order`, `book_kind`, `role` (`chapter`, `instance`, `side`),
  `side_kind` for side content, `station`, `chapter`, `order`,
  `counts_progress`, `variants` and `implies`.
- Build facts: 1.551 visible epic quests, 10 chains, 61 books, 908 stations
  (901 with `counts_progress: true`), including 37 Before-the-Shadow stations
  (6 prologue with `counts_progress: false`, 11 + 8 + 12 counted book stations)
  plus side and afterword entries. Prologue chapter 2 of Before the Shadow is
  one station with 13 members (12 variants), never 12 or 13 rows.

The raw quest progress remains unchanged. The website does not infer chapters,
variants or prerequisites from translated titles. `MQL_EPIK_KAPITEL` applies
the character's imported progress to the catalogue model:

1. A directly completed quest completes its station (`epic.station` / member
   list); one completed variant suffices.
2. A completed station marks every station in its catalogue `implies` list as
   fulfilled; those are marked as implied (`aus Kette erfüllt`).
3. `role: side` entries are shown separately and are never fulfilled by chain
   implication and never counted.
4. `counts_progress: false` stations (prologues) are shown without a progress
   mark but do not count towards totals.
5. A chain marked `start` (Before the Shadow) is suggested by the progress
   dashboard only when the character already has progress there.

## Website data and view

- `tools/build_epik.py --katalog <schema-3-dir>` (or `LLB_CATALOGUE`) reads
  the catalogue and `daten-<sprache>.js`, resolves localized chain/book names
  from the catalogue path labels, and writes `web/epik-<sprache>.js` with
  `gruppen` (chains/books), `stationen` (flat station index with members and
  implication indices), side entries per book and the 1.551 quest rows. It does
  not read plugin Lua or guess chapter membership.
- `web/epik-kapitel.js` is small and data-driven: `zustand()`,
  `fortschritt()`, `naechste()`, `waehleZeile()` and `kapitelName()`. The epic
  view and the progress dashboard use the same module.
- `web/epik.js` renders ten groups (volumes I–V, Before the Shadow, four story
  arcs), folding books and showing one row per station. Variants and instance
  parts are referenced in the station row (instance note) instead of separate
  rows; side content sits in a separate `Nebeninhalt` section (or the prologue
  block when the book contains only prologue rows). Prologue rows carry `pr: 1`
  from the catalogue's `book_kind: prologue`; `web/app.js` shows the prologue
  note instead of the progress choice. The view uses the map app only through
  `SONDER` and the generic host object; the generic paging never flattens the
  tree.
- The view opens on the large game map; the drawn Middle-earth map is the
  terrain background only while terrain is active. A map-dot click calls
  `zeige(quest)`, opens the station row and scrolls to it. Search and the
  progress filter narrow the tree; groups and books without hits disappear and
  open automatically. Filter counts on the epic view count counted stations.
- `web/epik-<sprache>.js` is generated and ignored by git. `web/epik.js`,
  `web/epik-kapitel.js` and `web/epik.css` are versioned;
  `tests/test_epik.py` keeps the release guard.

## Checks

```bash
python3 -m unittest tests.test_epik
node tests/test_epik_kapitel.js
LLB_URL=http://127.0.0.1:8817 NODE_PATH=<global node_modules> node tests/browser_epik.js
LLB_URL=http://127.0.0.1:8817 NODE_PATH=<global node_modules> node tests/browser_fortschritt_dashboard.js
```

Rebuild used: `python3 build_daten.py --katalog <dir> --sprache <lang>`,
`python3 tools/build_taten_daten.py --katalog <dir>`,
`python3 tools/build_gebiete.py --katalog <dir>`,
`python3 tools/build_karten_kurz.py`,
`python3 tools/build_epik.py --katalog <dir>`, then `tools/build_php_data.py`
and the release builder (which runs `build_epik.py` again).
