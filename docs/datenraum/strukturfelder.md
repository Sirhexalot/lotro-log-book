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
| `pl`, `pk` | deeds `regions`/`zones` | placement paths (labels and map ids) for the map tree; one path per affected zone |
| `type`, `dtype` | deeds `type` | localized deed type label and its language-neutral key (`slayer`, `reputation`, `class`, `explorer`, `lore`, `event`, `race`) |
| `cls`, `dfilter`, `dtab`, `dgroup` | deeds `class`, `deed_filter`, `deed_tab`, `deed_group` | optional class key and client classification |
| `topic`, `event`, `cls`, `origin`, `cid`, `wev` | quests `topic`, `event`, `class`, `origin`, `category_id`, `world_event_ids` | client journal topic and event/class/origin evidence |

Deeds always carry `reg`/`zon`/`are`/`gpl` (empty arrays for a pure type deed
without an evidenced place). Quests carry `reg`/`zon`/`are`/`gpl` when the
catalogue evidences a place, plus the new topic/event/class/origin fields.
Existing fields (`r`, `z`, `u`, `f`, `fk`, `th`, `tp`) stay unchanged, so
existing map paths, detail map shards, bookmarks and URLs keep working.

## Fields of the 2026-12-15 catalogue

The published 15 December 2026 catalogue adds fields on several entity types.
They travel through the readers and page models as follows (missing values
stay absent; no page prints a placeholder):

| Entity | Catalogue field | Web / page model | Visible surface and note |
|---|---|---|---|
| Quests | `contains_instance_quest`, `can_bestow_inside_instance`, `show_raid_in_journal`, `auto_share` | booleans in `daten/quests-<lang>.json` and `build_daten.py` (`True` when set) | `tools/php_viewmodel.quest_view` adds a `Ja`/`Nein` fact per set flag with `word.*` labels; the cost value has no currency unit in the catalogue and is printed as its bare number |
| Quests | `pay_to_repeat_cost` | positive integer in web data | fact with `word.pay_to_repeat_cost`; only present when the client supplies a positive value |
| Quests | `topic` (and `tp`) | `topic` in web data, map shard and `MQL_KARTEN_SUMMARY` | map topic filter and detail `Thema` fact; see [`kartenfilter.md`](../fachbereiche/kartenfilter.md); the quest finder keeps its existing theme path and alias |
| Items | `value` (copper), `item_class_label` | `val`, `icl` per language in `daten/items.json` | item page facts `Gegenstandsklasse` and `Wert` (gold/silver/copper formatted through `word.gold`, `word.silver`, `word.copper`); no item page shows a currency amount when `value` is absent or zero |
| Items | `icon_background`, `icon_shadow`, `icon_underlay` | `icb`, `ics`, `icu` in the item data | carried for the composed client icon; the website shows the single item symbol from `ic` and no separate shadow or underlay layer |
| Recipes | `xp`, `guild`, `one_time`, `facility` | columns 22–25 of `web/rezepte-<lang>.js` and `recipe_view` | recipe page facts: Erfahrung, Einrichtung, Gildenrezept (Ja/Nein), Einmal-Rezept (Ja/Nein); a missing catalogue value stays omitted |
| Titles | `placement` (`before`/`after`) | `pl` in `daten/titel.json`, `honor_view` `placement` | title page chip `Platzierung: vor dem Namen` / `nach dem Namen` when unambiguous |
| Virtues | description, `max_rank`, `min_level`, icon, trait id | `d`, `mr`, `ml`, `ic`, `tid` in `daten/tugenden.json` | virtue page description, facts `Benötigt Stufe` and `Höchstrang`; the icon (`ic`) is captured by `build_icons.py` and rendered through the entity header symbol |
| Travel | route fields `swift` and `paper_items` | `schnell` and `papier` in `daten/reise-<lang>.json` and `web/reise-<lang>.js` | `swift` decides fast travel when present; `web/reise.js` labels a leg with `ohne Papierobjekte` when `papier` is false |
| Bosses | `subspecies`, `alignment`, `class`, `class_filter`, `faction`, `gender`, `trophies` | `phpdata/<lang>/bosses-index.json` | boss rows join distinct classification labels in the meta line and list faction, gender and trophy flag in their details line; search includes the new fields |
| Interiors | `requires` trait | `d` map (room id → localized trait name) in `web/kartenebenen-<lang>.js` | an interior map header names `Erfordert: <Trait>` when the client records a required trait for that room |

`title.placement` is taken only when all merged client names of one title agree
on the same placement; conflicting placements leave the field out. Recipes keep
`guild` and `one_time` as booleans (`true`/`false`) once the catalogue carries
them, so an explicit `false` is shown as `Nein` rather than confused with a
missing value. Catalogue fields that have no visible surface in the website (emote lists,
housing records, landmark placement variants or mob fields without a target
page) stay in the neutral catalogue or are carried only where a page model
uses them; no page invents a value to fill the gap.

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

The map app builds its tree and summary counts from `pl`/`pk` (idempotent when
a multi-zone deed is loaded from several map or region shards), while map dots,
objective maps and detail shards still use the original `f`/`fk` path.
`tools/build_gebiete.py` reads `pl`/`pk` first and `f`/`fk` for records without
placement paths; configuration validation and the existing `f`/`fk` contracts
are untouched.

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
  option values and URL codec. The existing topic value `festivals` (Feste und
  Ereignisse) now matches catalogue `topic = event` and any quest with an
  `event` key, so all festival quests are findable; the alias value `event` is
  accepted as well. Class and origin facets keep reading the theme path `tp`
  (client keys in the URL, localized labels) and stay fully functional; the
  explicit `cls`/`origin` fields are available in the model for consumers.
  The map application's own filter reads the explicit `topic` field directly
  (see [`kartenfilter.md`](../fachbereiche/kartenfilter.md)); in the deeds view
  its type filter reads the explicit `dtype` key and `type` label, never the
  old `a`/category value.

## Tests

`tests/test_strukturfelder.py` checks the localized type counts (visible deeds:
slayer 2,270, reputation 1,203, class 610, explorer 502, lore 501, event 375,
race 1), explicit place placement (Moria 172, Mirkwood 53, Croftlands 55,
Rohan-Eastemnet 23, multi-zone in every zone), quest fields, chips/facts and
"More deeds" lists. `tests/test_strukturfilter.js` pins the deed finder, quest
finder and shared deed list predicates and facet counts.
