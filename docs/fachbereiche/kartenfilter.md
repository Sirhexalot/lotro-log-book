# Map list, topic filter and detail (15.12.2026)

The map application (`/de/karte/`, `/de/karte/taten/`, EN and FR alike) uses the
2026-12-15 catalogue (schema 3) for its left list, its map filter and its detail
pane. The quest finder's separate topic data stays unchanged; the map now reads
the client's journal topic directly.

## Schema-3 geography and map tree

The map tree and the left list group entries by the explicit catalogue paths
(`geo`/`gek`): region → zone → area. The visible `areatree-<lang>.js` file is
generated from the schema-3 `area_tree`/`areas.json` by
`tools/build_gebiete.py`; hidden test and placeholder nodes are filtered, the
21 `area_aliases` resolve persisted old keys, and self-merged zone nodes keep
their `client_ids` and `icon`. A colon in a zone name
(`Tales of Yore: Azanulbizar` / `Alte Geschichten: Azanulbizar`) stays one
label; area names that exist under several zones are distinct nodes through
their parent/key path.

`?gebiet=` paths and `MQL_GEO.normalizePathString()` accept canonical labels,
new-shaped `{region, zone, area}` paths, stable keys and old area keys; a
persisted old key is migrated to its canonical pipe path on load. Entry shards
are split per region/zone (`MQL_SHARD_GEO` in the start file); map shards and
detail shards keep their map/region keys for map dots and detail panes.
Entries without an explicit place path (thematic sections such as epic story,
festivals, crafting, missions) keep their existing tree and special views
unchanged.

## Counters and the map list (15.12.2026)

Every visible number on a geographic node uses the same counted set:

- Tree nodes, landscape tiles, map tabs and the detail pane use
  `zaehle(zaehlEintraege(knoten))` with `gezaehlt()`; session play (`x`),
  monster play (`mp`), alternatives excluded by a completed choice (`e`) and
  story instance parts are not counted.
- Filter facets (`data-filterzahl`, topic and deed-type counts) call
  `zaehleListe()` and use the same `gezaehlt()` rule. `Alle`, the progress
  states, topics and deed types therefore agree with the node totals. Without
  imported progress the progress group stays hidden; the topic or deed-type
  filter remains usable.
- Non-counted rows stay visible in the list, dimmed with their note
  (`Sitzungsspiel`, `Monsterplay`, `nicht möglich`), but are not part of any
  number or filter facet. For lists rendered completely, the counted rows equal
  the displayed count and the list holds the counted rows plus the marked
  non-counted rows.
- Every summary row in `karten-start-<lang>.js` names in `sf` the shard that
  carries its compact entry (`tools/build_karten_kurz.py`). `ladeGebietsDaten()`
  loads exactly those shards for the node's summary set and then synchronises
  the node list from the summary; the old heuristic remains only as a fallback
  for start files without `sf`. This also fills merged multi-map territories
  (Eastemnet, Westemnet, Anórien, Croftlands, Entwash, Fangorn …) and very
  large zones such as Rhovanion completely, so a tile count never has fewer
  list rows than counted entries.
- A click on a multi-map territory card opens that territory's merged list
  behind its evidenced cover map; the tile count, detail total, filter count
  and list agree. The sub-map links under the card open one map's node as
  before.
- **Deed view (15.12.2026):** in the deed view (`MQL_ART === 'taten'`,
  `/de/karte/taten/` and the EN/FR routes) map cards, sub-map links and map
  tabs with zero counted deeds are omitted. The rule uses the same
  `zaehle(zaehlEintraege(knoten)).gesamt` as the counters (`tatenKarteLeer`
  in `web/app.js`); regions and display groups without a remaining card leave
  no empty heading or jump mark. The quest map view and the shared area/tree
  navigation keep all maps. Dunland keeps its five evidenced cards
  (Dunland-Überblick, Dunland, Isengart, Nan Curunír, Pforte von Rohan) and
  the 22/88 counter; `tests/browser_karten_taten.js` checks DE/EN/FR.

## Flat geographic list

The left list below a landscape or area is one flat list of that geographic
node's entries. The old `quest.a`/`quest.ak` sections (sub-areas and quest
groups with fold headers) are removed. Rows are ordered by geography: the
first explicit `geo` path and then the entry name (`geografieSchluessel()` and
`MQL_SORT.compare` in `web/app.js`). The detail facts show the complete
explicit region → zone → area path (several paths joined with ` · `). The
visible schema-2 area tree is merged with the authored Old Stories maps
without duplicating a node that already exists in the area tree; an authored
map without entries (Nud-melek, 1981 T.A.) keeps its hidden node. The map
tree, map dots, tabs and the epic special view keep their existing structure;
`web/epik.js` is not changed.

## Topic filter

Only quests carry the client journal topic `topic` (15 values: `regional`,
`epic`, `task`, `event`, `class`, `origin`, `craft`, `mission`, `instance`,
`delving`, `reputation`, `allegiance`, `neighbour`, `special`, `housing`).
`build_daten.py` writes it from the catalogue's `topic` field (the theme path
`tp` remains available for the finder). The map start summary
(`window.MQL_KARTEN_SUMMARY`, `tools/build_karten_kurz.py`) keeps `topic` so
the overview and the first-paint state know the topic without a shard.

The filter dialog (`php/templates/app/karte.twig` and `web/index.html`) carries
the new fieldset `#kartenfilter-themen` with one checkbox per topic occurring
on the current geographic node, plus already selected topics. Labels come from
`i18n/<lang>.json` (`app.kartenfilter_thema`, `app.kartenthema_<key>`) through
`web/texte-i18n.js`; no new page-local dictionary is added.

- Counts behave like the finder facets: search and the progress filter narrow
  the base for the topic numbers, while the topic selection itself does not.
  The progress numbers are narrowed by the selected topics. The numbers stay
  visible while filtering, so a selected topic keeps its number.
- Several topics are OR-linked. A quest without a known topic does not match an
  active topic filter. The filter applies to the list, the map markers and the
  counts through `gefiltert()` and `zustand.treffer`; the active group counts as
  one active filter in the button label (`Filter · n`).
- The choice is stored in `mql.kartenfilter.<lang>.thema` and restored on the
  next visit. Reset clears topics together with progress, search and reward.
  The topic group appears without an imported character as well; the progress
  group stays hidden until progress exists.
- Deeds keep their reward filter and have no topic group. The epic special
  view (`?gebiet=Epische Geschichte`) renders its own tree and ignores the map
  topic filter, so a previously selected map topic never empties the epic view.
- Task-board recognition (16.12.2026): the finder and overview accept the
  neutral `topic=task` (category 112) as well as the old localised `a`
  section label, so all 540 visible tasks are reachable under
  **Aufgabenbrett**. The task facts from `tasks.json` are shown on the same
  quest pages; no separate task-board list exists (see
  [catalogue enrichment](datenanreicherung.md)).

## Deed type filter

The deeds view (`/de/karte/taten/`, EN `/en/map/deeds/`, FR
`/fr/carte/prouesses/`) offers **Taten-Typ** / **Deed type** / **Type de
prouesse** in the same filter dialog. It reads the neutral catalogue's
`dtype` key (the localized `type` label is the fallback text in data, never the
old `a`/`category` field, so “Monsterplay” stays only a journal note and never
becomes a type). The seven keys are `slayer`, `explorer`, `lore`, `class`,
`reputation`, `event` and `race`, in that order; only types occurring on the
current geographic node are shown (Angmar shows the five present there, a map
with all kinds shows all seven; an already selected type remains visible with
zero so it can be removed). Labels come from `i18n/<lang>.json`
(`app.kartenfilter_tatentyp`, `app.kartentyp_<key>`) via `web/texte-i18n.js`.

The selection is an OR list stored as `typ` in
`mql.kartenfilter.<lang>`; an empty list means all types and Default is all
types. Counts are facets like the topic numbers: they respect search, progress
and the reward filter but not the type selection itself; the progress numbers,
list and map markers follow the selected types. The active group counts as one
filter in the `Filter · n` badge, reset clears types together with progress,
search and reward, and the reward select stays visible below the type rows
without overlap. The topic and type fieldsets share the `.kartenfilter-optionen`
CSS layout.
- Layout (15.12.2026, follow-up): the topic fieldset is a single column for
  every viewport (`#kartenfilter-themen`), with checkbox, label and a
  right-aligned tabular count badge on each row. Labels wrap only at spaces
  (`overflow-wrap: normal; word-break: normal; hyphens: none`), so single words
  such as „Aufgabenbrett“ or „Herkunftsaufgaben“ stay intact in DE, EN and FR.
  The popup is wider (`min(360px, …)`) and its height is capped by the viewport
  (`min(72vh, 580px, calc(100vh - 235px))`); header and footer are visible on
  desktop too, the content area scrolls inside, and selected rows keep the
  `--auswahl` background while their badge takes the accent border. Mobile
  keeps one column with 44-px rows and the full-width bottom sheet.

## Detail pane

Quest details name the topic as a fact (`Thema` / `Topic` / `Thème`) instead of
the old `quest.a` value, and the geographic fact comes from the explicit
region → zone → area path. A missing topic leaves the field out; deeds show
their explicit place groups (all areas of a zone in parentheses, zones or
regions joined with ` · `) and keep their own `Tatart` without a topic row.
`quest.a` remains in the web payload only for legacy caches and the old story
helper; the list and the detail no longer read it for grouping or labels.

## Multi-map territories and cover images (15.12.2026)

The schema-2 area tree has client territories that cover several existing game
maps and have no single map image of their own. The overview never leaves an
empty image area and never invents an image, a map or a name:

- `tools/zonenkarten.py` resolves evidenced associations for every visible
  zone and area node. `tools/build_gebiete.py` writes them into
  `web/areatree-<lang>.js` (`map` for one own tile, `maps` for several maps and
  `cover` for the card's title image) and aligns the `zone` tiles of
  `web/gebiete-<lang>.js`.
- Evidence rules, in order: (1) a localized name matching exactly one game map
  name across DE/EN/FR (map display prefix before `:` and a leading article are
  ignored), e.g. `Die Nordhöhen`/`Les Hauts du Nord` → map `268437634`,
  `Westfold` → `268449758`, `Großer Fluss` → `268447390`, `Wildermark` →
  `268449335`; (2) `lotro-data/map-definitions.json` map `areas` joined with
  `geo-areas.json` territories: a territory appearing on exactly one map gets
  that map (`Heledhris` `268455274`, `Parth Rhavas` `268455278`, `Adagím`
  `268454949`, `An Shêru` `268454941`, `Sûg Nidar` `268454943`, `Azanulbizar`
  `268453555`, `Ringló Vale` `268450894`), while several maps become the
  territory's `maps` list; maps that are the named own map of another zone are
  not borrowed as incidental sub-maps; (3) the explicit Rohan presentation
  groups `east-rohan`/`west-rohan` from `referenz/gebietsansicht.json` cover
  `Rohan - Eastemnet` (8 map cards including Harwick and Snowbourn) and
  `Rohan - Westemnet` (the 7 group cards including Edoras plus the two
  Glittering Caves map variants). Maps merged by `map_overrides.merge_into` are
  represented by their target card; only maps in `daten/karten.json` are used.
- The first evidenced map of a territory (lowest map ID; for Rohan the first
  map of its presentation group) is its `cover` title image. It is an existing
  game map of that territory, never a new or borrowed image. The overview
  renders it with the normal 320×240 preview and shows the localized note
  `Mehrere Karten · Unterkarten unten` / `Multiple maps · sub-maps below` /
  `Plusieurs cartes · sous-cartes ci-dessous` (`app.mehrere_karten` in
  `i18n/<lang>.json`), while the sub-maps from the area tree stay linked
  directly under the card (`data-karte`): Croftlands → `268448416`,
  `268448419`, `268448422`, `268448941`; Entwash → `268448413`, `268449749`;
  Fangorn → `268448410`, `268450628`; Eastemnet/Westemnet → their 8/9 map
  cards. A click on the card opens the territory's merged entry list with the
  cover map shown behind it; a click on a sub-map link opens the linked map.
  A map-less territory with no evidenced maps keeps its internal entry list as
  a fallback, while no empty image box is rendered.
- Multi-map territory card counts merge the entries of their maps once
  (deduplicated by catalogue ID), so the Rohan Eastemnet/Westemnet group cards
  no longer show 0 or only their direct zone entries. Single-map cards keep the
  explicit place path count and fall back to the map's entries when needed.
- Deeds carry both explicit placement (`pl`/`pk`) and the legacy map path
  (`f`/`fk`). `web/app.js` attaches the evidenced map IDs of both to the visible
  schema-2 area nodes (area/zone → map) and falls back to the old map-tree labels
  only where the area tree has no node for that map (e.g. Galtrev, Dunland
  overview, Ring of Isengard). `tools/build_karten_kurz.py` writes a deed into
  the data shard of every known map id in its `pk` rows and `fk` path and of
  every localized label that uniquely names a map, so a deed appears in every
  map list that its card counts, without duplicate entries.
- Theme-only `zone:Festival Grounds` (DE `Festplatz`, EN `Festival Grounds`,
  FR `Pré aux festivités`, maps `268445611`/`268454775`, including the former
  `Festinsel` card) is excluded from the geographic area tree and the landscape
  overview by `tools/zonenkarten.py` (`GEOGRAPHY_EXCLUDED_ZONE_KEYS`). The
  browser tree, finder geography adapters, reward-browser geography filter and
  map app (`MQL_GEO.isThemePlaceLabels/isThemePlaceKeys`) also hide its paths;
  the topic branch `Feste und Ereignisse` / `topic=festivals` and the festival
  cards/quests remain reachable through the theme path, and canonical `gek` keys
  stay in the catalogue data for that branch.
- Checks: `tests/test_zonenkarten.py` pins evidence rules, generated maps,
  covers, single/multi-map tiles and fallback alignment; `tests/browser_zonenkarten.js`
  checks DE/EN/FR desktop/mobile and light/dark, the 11 multi-map cards with
  cover images and sub-map links, Festival Grounds exclusion from overview and
  tree, the festivals topic link, opening the cover map, and matching deed
  card/list counts for Dunland and Nan Curunír.

## Tests and checks

- `tests/test_zonenkarten.py` and `tests/browser_zonenkarten.js`: zone map
  evidence, multi-map territory cover images, sub-map links, Festival Grounds
  exclusion and deed map counts in DE/EN/FR (details above).
- `tests/test_karte_thema.py`: templates, shared option CSS, all 15 topic
  labels and all seven deed-type labels in DE/EN/FR, catalogue topic set,
  `dtype` source (without old `a`/`category`), flat list and detail source
  checks, start summary and web data.
- `tests/browser_karte_thema.js` (against the local preview): flat list,
  topic numbers, OR selection, persistence, detail topic, reset, deeds without
  topic group, phone width and the epic special view with a stored map topic;
  the layout block checks all three languages in light and dark at 1280×900,
  a 1024×700 viewport and 390×844 with progress/scroll: one column, no broken
  words, right-aligned badges, visible header/footer and a popup inside the
  viewport.
- `tests/browser_karte_tatentyp.js`: deed type filter on Angmar — visible
  options and counts, OR selection, progress and reward interplay, list and
  markers, reset, `localStorage`, layout in DE/EN/FR light/dark, 1024×700 and
  390 px with progress/scroll, plus no overlap with the reward select.
- `tests/test_karten_sf.py`: every summary row names an existing shard that
  contains it, in DE/EN/FR for quests and deeds.
- `tests/browser_karten_zahlen.js`: every landscape card in DE/EN/FR agrees
  with tree, map tabs, detail total, filter count and list rows; large and
  multi-map territories are scrolled to the last row; sample map tabs agree
  with their lists.
- Existing checks `tests/test_kartenstart.py` and
  `tests/browser_karte_filter.js` cover the start files, progress facets and
  map-ID entry.
