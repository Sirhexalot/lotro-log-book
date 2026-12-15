# Map list, topic filter and detail (15.12.2026)

The map application (`/de/karte/`, `/de/karte/taten/`, EN and FR alike) uses the
2026-12-15 catalogue for its left list, its map filter and its detail pane. The
quest finder's separate topic data stays unchanged; the map now reads the
client's journal topic directly.

## Flat geographic list

The left list below a landscape or area is one flat list of that geographic
node's entries. The old `quest.a`/`quest.ak` sections (sub-areas and quest
groups with fold headers) are removed. Rows are ordered by geography: the
first explicit place path (`pl` for deeds, `f` for quests, `gpl` fallback) and
then the entry name (`geografieSchluessel()` and `MQL_SORT.compare` in
`web/app.js`). The map tree, map dots, tabs and the epic special view keep
their existing structure; `web/epik.js` is not changed.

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
the old `quest.a` value. A missing topic leaves the field out; deeds keep their
own `Tatart` and have no topic row. `quest.a` remains in the web payload only
for legacy caches and the old story helper; the list and the detail no longer
read it for grouping or labels.

## Tests and checks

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
- Existing checks `tests/test_kartenstart.py` and
  `tests/browser_karte_filter.js` cover the start files, progress facets and
  map-ID entry.
