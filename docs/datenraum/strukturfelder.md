# Explicit structure fields in the website

The neutral catalogue's explicit structure fields (`lotro-dat-exporter/docs/catalogue-structure.md`)
replace the old deed category export and the map-path derivation for display and
filtering. They do not replace the game map path used for map dots, detail map
tabs and existing links: `f`/`fk` remain the map navigation path.

## Catalogue to web model

`tools/catalogue_reader.py` keeps the language-neutral catalogue fields on the
compact record shape. `build_daten.py` resolves the place keys through
`area_tree` into the build language and writes the following fields into
`web/daten-taten-<lang>.js` and `web/daten-<lang>.js`:

| Web field | Catalogue source | Meaning |
|---|---|---|
| `reg`, `zon`, `are` | deeds/quests `regions`, `zones`, `areas` | localized names from `area_tree.labels` |
| `gpl` | zones and their parent regions | `[region, zone]` display/filter pairs; for deeds with a zone |
| `pl`, `pk` | deeds `regions`/`zones`; quests `zones` for task-board zones | placement paths (labels and map ids) for the map tree; one path per affected zone |
| `type`, `dtype` | deeds `type` | localized deed type label and its language-neutral key (`slayer`, `reputation`, `class`, `explorer`, `lore`, `event`, `race`) |
| `cls`, `dfilter`, `dtab`, `dgroup` | deeds `class`, `deed_filter`, `deed_tab`, `deed_group` | optional class key and client classification |
| `topic`, `event`, `cls`, `origin`, `cid`, `wev` | quests `topic`, `event`, `class`, `origin`, `category_id`, `world_event_ids` | client journal topic and event/class/origin evidence |

Deeds always carry `reg`/`zon`/`are`/`gpl` (empty arrays for a pure type deed
without an evidenced place). Quests carry `reg`/`zon`/`are`/`gpl` when the
catalogue evidences a place (task-board quests always, empty for a task without
a zone), plus the new topic/event/class/origin fields.
Existing fields (`r`, `z`, `u`, `f`, `fk`, `th`, `tp`) stay unchanged, so
existing map paths, detail map shards, bookmarks and URLs keep working.

Deed type labels live in `i18n/<lang>.json` (`word.deed_type_<key>`) and are
used by `build_taten.py` and `tools/php_viewmodel.py`; the old
`Accomplishment_Category` export (`2026-11-03/deeds.json`) is no longer read for
deed types. `build_belohnungen.py` reads the catalogue `type` field as well.

## Placement rule: every affected landscape and area

For a deed with explicit zones, `build_daten.py` creates one placement path per
zone in `pl`/`pk`:

- When the zone label resolves in the game map tree, the path is the map tree
  chain and its map ids, so the deed lands in the existing landscape/area tile
  (for example Rhovanion > Moria or Rhovanion > Düsterwald).
- When no map matches the zone label (for example Rohan > Ackerland or
  Rohan > Rohan - Ost-Emnet), the path is the explicit region and zone labels
  with a null map id. `tools/build_gebiete.py` keeps such entries in the shared
  navigation as zone tiles; the map application shows them as labelled tiles
  with an empty image slot and their entry count.
- **Multi-zone deeds appear in every affected landscape and area tile.** This
  follows the catalogue's union evidence and means that a deed evidenced in two
  zones is counted in both zone tiles; its page also lists "More deeds" for each
  zone. Region-level counts deduplicate by deed id.
- A deed without an evidenced region/zone keeps no placement path (`pl` absent)
  and falls back to the old map/section path only for the map tree, so it does
  not get an invented area.
- **Event-only zones are no landscapes.** `tools/eventzonen.py` decides
  generically: a zone whose visible quests are all `topic=event` (in the
  2026-12-14 catalogue `zone:Festival Grounds`) is not placed as a landscape
  or area tile. Entries in such a zone get a region-only path (for example
  `[['Eriador']]`) or an explicit empty path, so their event quests remain
  findable under "Feste und Ereignisse" and in region Eriador without a
  "Festplatz" tile or area entry. The rule is documented in the catalogue as
  `quest_category:114`; the catalogue itself is not changed.
- **Task-board quests (`topic=task`)** carry `pl`/`pk` from their evidenced
  catalogue zone. The 301 visible tasks with a zone (did_position of the task
  board) are placed into their landscapes and area pages; the 239 tasks without
  a zone carry an explicit empty `pl: []` and stay unassigned. The task-board
  topic tile and finder facet `?topic=board` still cover all 540 tasks via the
  explicit `topic` field.

The map app builds its tree and summary counts from `pl`/`pk` (idempotent when
a multi-zone deed is loaded from several map or region shards), while map dots,
objective maps and detail shards still use the original `f`/`fk` path.
`tools/build_gebiete.py` reads `pl`/`pk` first and `f`/`fk` for records without
placement paths (deeds keep their old map tabs beside `pl`); configuration
validation and the existing `f`/`fk` contracts are untouched. The PHP area
pages use the explicit quest paths for their member lists.

## Deed page chips and context

Deed pages show a "Gebiet" chip and fact from the explicit `gpl` groups (region
and all zones, zones joined with commas). Old pseudo labels such as
"Weitere Inhalte > Ohne Gebiet" never appear as a place. A pure type deed without
an evidenced zone/region has neither an area chip nor a Gebiet fact; a type deed
with an evidenced path zone shows that real zone. "More deeds in this area" in
`build_taten.py` and `related_area` in the PHP view model are indexed by every
explicit zone of the deed, so a Moria deed lists all 171 other Moria deeds and
each multi-zone deed is reachable from each of its zones.

## Filters

- **Deed finder** (`web/karten-tatenfilter.js`): the existing URL groups
  `geography` and `kind` remain; their labels are now "Gebiet" / "Area" / "Zone"
  and "Taten-Typ" / "Deed type" / "Type de prouesse". `kind` options and matches
  use the localized catalogue `type` (falling back to the old category only for
  legacy fixtures without the field). `geography` builds its region zone tree
  from `gpl`; a multi-zone deed matches each of its zones, and region facet
  counts count each deed once. Facet counting uses the same predicate as the
  visible list.
- **Deed index and embedded deed lists** (`web/aufgaben-filter.js` with rows
  from `tools/related_filter_data.task_rows`): `geography` uses `places` (all
  explicit region/zone pairs) and `type` uses the localized deed type. The
  public list definition keeps its existing group ids (`geography`, `type`,
  `reward`, ...), so existing URLs stay valid.
- **Quest finder** (`web/karten-aufgabenfilter.js`): keeps its group ids,
  option values and URL codec. Geography reads explicit `pl` paths first
  (tasks with a zone, region-only event quests, tasks with an explicit empty
  path), then falls back to `f`/`fk` or `r`/`z` for records without `pl`; the
  old `Festplatz` map path is therefore not a finder area. The existing topic
  value `festivals` (Feste und Ereignisse) matches catalogue `topic = event` and
  any quest with an `event` key, so all festival quests are findable; the alias
  value `event` is accepted as well. The topic value `board` matches
  `topic = task` as well as the legacy localized category, so it covers all 540
  visible tasks. Class and origin facets keep reading the theme path `tp`
  (client keys in the URL, localized labels) and stay fully functional; the
  explicit `cls`/`origin` fields are available in the model for consumers.
  Embedded quest/deed lists also drop event-only zone names from their places
  while keeping the region; deed context lists exclude event-only zones from
  "same area" (`deed_index`/`build_taten.py`).

## Tests

`tests/test_strukturfelder.py` checks the localized type counts (visible deeds:
slayer 2,270, reputation 1,203, class 610, explorer 502, lore 501, event 375,
race 1), explicit place placement (Moria 172, Mirkwood 53, Croftlands 55,
Rohan-Eastemnet 23, multi-zone in every zone), quest fields, chips/facts and
"More deeds" lists. `tests/test_strukturfilter.js` pins the deed finder, quest
finder and shared deed list predicates and facet counts.
`tests/test_eventzonen.py` pins the generic event-only zone rule (including
Festival Grounds in the 2026-12-14 catalogue). `tests/test_aufgabenuebersicht.py`
pins the map overview rules: no Festplatz tile/area, 105 Festival Grounds event
quests region-only in Eriador, the 301 task zones (Nordhöhen 46, Angmar 33,
Einsame Lande 31, Evendim 31, Trollhöhen 27 …), the 239 tasks with `pl: []`,
the 15,122 quests / 5,462 deeds totals and the 540-task board topic;
`tests/test_aufgabenfinder_geografie.js` covers finder geography and facet
counts for these paths.
