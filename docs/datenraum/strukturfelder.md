# Explicit structure fields in the website

The neutral catalogue's explicit structure fields (`lotro-dat-exporter/docs/catalogue-structure.md`)
replace the old deed category export and the map-path derivation for display and
filtering. They do not replace the game map path used for map dots, detail map
tabs and existing links: `f`/`fk` remain the map navigation path.

## Catalogue schema 3 and the area tree

Since the 2026-12-15 catalogue the neutral build is **schema 3** (builder schema
4; schema 3 adds the epic chain/station model, see
[`epische-geschichte.md`](../fachbereiche/epische-geschichte.md)).
`tools/catalogue_reader.py` accepts schema 3 strictly, reads the optional
`areas.json` (`schema: 1`, `kind: "areas"`, 679 client area rows) and exposes
the visible geography:

- `area_tree` keeps its region → zone → area keys and `parent` pointers. Keys
  are never parsed by splitting on `:`; a zone such as
  `zone:Tales of Yore: Azanulbizar` is one node and its level comes from its
  parent chain.
- Nodes with `hidden: true` (`test` or `placeholder`, 8 in `area_tree` and 7
  further rows only in `areas.json`) and their descendants are excluded from
  every website tree, filter, count, search context and map shard. Self-merged
  zone nodes keep their `client_ids` and `icon`; duplicate client rows point at
  the canonical tree key, hidden client rows get no tree key.
- The 21 removed legacy keys in `area_aliases` resolve to their canonical
  keys before labels, paths or filters are built. Persisted old keys in URLs,
  map `?gebiet=` addresses and filter state are resolved the same way on the
  browser side.

`build_daten.py` resolves the place keys through the visible `area_tree` into
the build language and writes the following fields into
`web/daten-taten-<lang>.js` and `web/daten-<lang>.js`:

| Web field | Catalogue source | Meaning |
|---|---|---|
| `reg`, `zon`, `are` | deeds/quests `regions`, `zones`, `areas` | localized names from `area_tree.labels`, canonical and visible only |
| `gpl` | zones and their parent regions | `[region, zone]` display/filter pairs; for deeds with a zone |
| `geo` | `regions`/`zones`/`areas` resolved through `parent` | complete localized region → zone → area paths, one triple per evidenced area (or zone); missing levels are `''` |
| `gek` | `regions`/`zones`/`areas` | parallel stable keys for `geo` (`region:…`, `zone:…`, `area:…`); `''` for a missing level |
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
| Quests | detail `targets`: `objective_index`, `condition_index`, `target_id` | target position tuple in `web/daten-<lang>.js`, `daten/quests-<lang>.json` and detail shards: `[map, lat, lon, step, objective_index, condition_index, target_id]` | the first four values keep the map app's long-standing shape; the condition metadata travels for clients that match a point to its objective. Block/cell/local coordinates stay technical catalogue fields and are not printed on the page |
| Items | `value` (copper), `item_class_label` | `val`, `icl` per language in `daten/items.json` | item page facts `Gegenstandsklasse` and `Wert` (gold/silver/copper formatted through `word.gold`, `word.silver`, `word.copper`); no item page shows a currency amount when `value` is absent or zero |
| Items | `icon_background`, `icon_shadow`, `icon_underlay` | `icb`, `ics`, `icu` in the item data | stored for the composed client icon; the item icon export carries only the single `ic` bitmap, so the existing 32×32 symbol tile shows `ic` and no invented shadow or underlay layer |
| Recipes | `xp`, `guild`, `one_time`, `facility`, `cooldown` | columns 22–26 of `web/rezepte-<lang>.js` and `recipe_view` | recipe page facts: Erfahrung, Einrichtung, Gildenrezept (Ja/Nein), Einmal-Rezept (Ja/Nein), Abklingzeit (`cooldown` in seconds formatted as whole days/hours: 18 Stunden, 2 Tage 18 Stunden, 6 Tage 18 Stunden); a missing value stays omitted |
| Deeds | `min_level` | `vl` in `daten/taten-<lang>.json` (already mapped by `catalogue_reader`) and `deed_view` | deed page fact `Benötigt Stufe`; the deed level stays its own `Stufe` label |
| Titles | `placement` (`before`/`after`), `template` | `pl`, `tpl` in `daten/titel.json`, `honor_view` `placement`/`template` | title page chip `Platzierung: vor dem Namen` / `nach dem Namen` when unambiguous, and a `Titelvorlage` fact with the localized client template (only quote markers cleaned; placeholders stay). `ranked` follows the template, not the already stripped display name |
| Virtues | description, `max_rank`, `min_level`, icon, trait id | `d`, `mr`, `ml`, `ic`, `tid` in `daten/tugenden.json` | virtue page description, facts `Benötigt Stufe` and `Höchstrang`; the icon (`ic`) is captured by `build_icons.py` and rendered through the entity header symbol |
| Travel | route fields `swift`, `paper_items`, `sold_by`, `masters` | `schnell`, `papier`, `verkauft`, `meister` in `daten/reise-<lang>.json` and `web/reise-<lang>.js` | `sold_by` expands a route into one leg per selling counter; `masters` name the seller NPC at that counter; `web/reise.js` prints `verkauft von <Name>` and `ohne Papierobjekte` when `papier` is false. Nodes without an NPC position stay without an invented map point |
| Bosses | `subspecies`, `alignment`, `class`, `class_filter`, `faction`, `gender`, `trophies`, `areas` | `phpdata/<lang>/bosses-index.json` | boss rows join distinct classification labels in the meta line and list faction, gender, trophy flag and placement areas in their details line; search includes the new fields |
| Housing | `characteristic_traits`; per homestead `house_plots`, `initial_instances`, `rollout_step`, `occupancy_threshold` | `daten/housing.json` from `tools/build_housing.py`, `phpdata/<lang>/housing-index.json` | new `Häuser & Siedlungen` page (`/de/haus/`, `/en/housing/`, `/fr/maison/`) lists each settlement with its template values and every house with type, description and characteristic traits; two developer test templates stay out (see [`haeuser.md`](../fachbereiche/haeuser.md)) |
| Landmarks | `placements` | `placements` in `daten/landmarken.json`; `landmark_view` returns resolved placements | base place and pins keep their old rule; every recorded placement keeps its coordinates and, where a map frame holds it, map position. A landmark with more than one placement shows a `Platzierungen` list with map and coordinates |
| Interiors | `requires` trait | `d` map (room id → localized trait name) in `web/kartenebenen-<lang>.js` | an interior map header names `Erfordert: <Trait>` when the client records a required trait for that room |

`title.placement` is taken only when all merged client names of one title agree
on the same placement; conflicting placements leave the field out. The title
template follows the same conflict rule per language. Recipes keep `guild` and
`one_time` as booleans (`true`/`false`) once the catalogue carries them, so an
explicit `false` is shown as `Nein` rather than confused with a missing value.
Catalogue fields without a visible surface in the website (emote lists,
places/deeds player data in phase 2, raw target block/cell/local coordinates or
item icon layer bitmaps not present in the asset export) stay in the neutral
catalogue or are carried only where a page model uses them; no page invents a
value to fill the gap.

Deed type labels live in `i18n/<lang>.json` (`word.deed_type_<key>`) and are
used by `build_taten.py` and `tools/php_viewmodel.py`; the old
`Accomplishment_Category` export (`2026-11-03/deeds.json`) is no longer read for
deed types. `build_belohnungen.py` reads the catalogue `type` field as well.

## Placement paths and the map tree

For a deed with explicit zones, `build_daten.py` still creates one placement
path per zone in `pl`/`pk` for the shared map-tile navigation
(`tools/build_gebiete.py`, `MQL_GEBIETE`):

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

The map application's own entry tree and list counts now come from the explicit
schema-3 paths (`geo`/`gek`), completed by the visible `areatree-<lang>.js`
frame: region → zone → area. Map ids are attached to a node only when exactly
one game map carries that node's name; entries without an explicit place path
keep the old map/theme fallback. Map dots, objective maps and detail shards
still use the original `f`/`fk` path. `tools/build_gebiete.py` reads `pl`/`pk`
first and `f`/`fk` for records without placement paths for its map tiles;
configuration validation and the existing `f`/`fk` contracts are untouched.

## Deed page chips and context

Deed pages show "Gebiet" chips and facts from the explicit `geo` groups
(region → zone → area; several areas of a zone are grouped in parentheses,
several zones or regions are joined with ` · `). Old pseudo labels such as
"Weitere Inhalte > Ohne Gebiet" never appear as a place. A pure type deed without
an evidenced zone/region has neither an area chip nor a Gebiet fact; a type deed
with an evidenced path zone shows that real zone. The quest page uses the first
explicit region → zone → area path for its place trail, chips and SEO text.
"More deeds in this area" in `build_taten.py` and `related_area` in the PHP view
model are indexed by every explicit zone of the deed, so a Moria deed lists all
171 other Moria deeds and each multi-zone deed is reachable from each of its
zones.

## Filters

All geographic filters build their tree from the explicit paths: **region →
zone → area**. The public tree path shape stays compatible (`{region, area,
teil}` where `area` is the zone and `teil` is the area or a deeper legacy map
label); a new-shaped `{region, zone, area}` object, stable keys (`region:…`,
`zone:…`, `area:…`) and the 21 old keys resolve through
`web/geografie.js` and `area_aliases`. Duplicate area names in different zones
stay distinct through their path and keys; a colon in a zone name never splits
the tree branch.

- **Quest finder** (`web/karten-aufgabenfilter.js`): keeps its group ids,
  option values and URL codec. The geography tree reads `geo` (falling back to
  the map path for legacy rows), matches every path of a multi-area quest and
  counts facets in one pass per matching path. The existing topic value
  `festivals` (Feste und Ereignisse) matches catalogue `topic = event` and any
  quest with an `event` key; the alias `event` is accepted as well. Class and
  origin facets keep reading the theme path `tp`.
- **Deed finder** (`web/karten-tatenfilter.js`): the existing URL groups
  `geography` and `kind` remain; labels are "Gebiet" / "Area" / "Zone" and
  "Taten-Typ" / "Deed type" / "Type de prouesse". `kind` options and matches
  use the localized catalogue `type`. `geography` builds region → zone → area
  from `geo` (falling back to explicit `gpl` pairs for legacy fixtures); a
  multi-zone deed matches each zone and each area path, facet counts count each
  deed once per option and old area keys in the address resolve through the
  alias map.
- **Deed index and embedded deed lists** (`web/aufgaben-filter.js` with rows
  from `tools/related_filter_data.task_rows`): `places` carries
  `region`/`zone`/`area` labels and `region_key`/`zone_key`/`area_key` for
  explicit `geo` rows (legacy `gpl` rows keep their two-field place shape).
  The geography tree reaches the area level; `type` and all other group ids
  stay unchanged, so existing URLs remain valid. The search text includes all
  three place levels.
- **PHP page models** (`tools/php_viewmodel.py`, `build_aufgaben.py`,
  `build_taten.py`): quest chips/trail and deed chips/facts use the explicit
  first path / all explicit region-zone-area groups instead of the old map
  path; links are added only when a label matches one catalogue map uniquely.
- **Related lists and item source filters** (`tools/build_php_data.py`,
  `tools/related_filter_data.py`): the embedded `filter-q`/`filter-d` rows and
  the large item source filters carry `geo`/`gek`; `task_rows()` exposes
  `places` with `region`/`zone`/`area` labels and stable keys, so relation
  lists, item-source lists and the deed index reach the area level.
- **Reward browser** (`build_belohnungen.py`, `web/belohnungen.js`): reward
  sources carry one or more explicit schema-3 paths with stable keys; the
  geographic filter tree and its URL state show region → zone → area. Rows
  without explicit geography keep their old map path as fallback. Reward names
  and item ids come from the prepared web rows and catalogue details.
- **Class profile** (`tools/build_class_data.py`, `web/klassen.js`): quest and
  deed rows include their rich `places` paths for the shared task filter, so
  the profile list reaches the area level and uses schema-3 labels.
- **Warbands, titles and factions** (`tools/build_php_data.py`): the warband
  and title/faction indexes resolve their source rows through the explicit
  `geo` paths (deepest evidenced area or zone under its region) and keep the
  old map path only as fallback; the PHP list classes accept string place keys.
- **MCP** (`tools/mcp_index.py`): quest and deed contexts and search extras use
  the explicit paths, so `search_catalog` names region, zone and area and the
  hidden nodes never appear.
- **Search** (`build_suche.py`): quest and deed rows use the explicit
  region → zone → area path as their searchable context, so area and zone
  names are findable; hidden nodes are absent because the web data excludes
  them.

## Tests

`tests/test_strukturfelder.py` checks the localized type counts (visible deeds:
slayer 2,270, reputation 1,203, class 610, explorer 502, lore 501, event 375,
race 1), explicit place placement (Moria 172, Mirkwood 53, Croftlands 55,
Rohan-Eastemnet 23, multi-zone in every zone), quest fields, chips/facts and
"More deeds" lists. `tests/test_strukturfilter.js` pins the deed finder, quest
finder and shared deed list predicates and facet counts. The schema-3 checks
live in `tests/test_areamigration.py` (reader, `areas.json`, hidden nodes,
aliases, client ids/icons, built web data, PHP models, reward paths, MCP and
search) and `tests/test_geografie.js` (helper, all 21 aliases in every URL
surface, colon zone, multi-zone paths, finder URL state).
`tests/browser_areamigration.js` covers DE/EN/FR browser surfaces, persisted
old keys in URL and filter memory, map detail and tree, and layout; see also
`tests/test_class_data.py` for the profile paths.
