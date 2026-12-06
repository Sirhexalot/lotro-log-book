# Vorkommen (crafting resources)

**Status as of:** 04.12.2026. **Status:** built (list, detail, large maps,
search and MCP).

A raw material is a node kind from the client's resource table ("Eichenzweige",
"Silbererz", "Wüstenartefakt"). The catalogue carries **158 kinds with recorded
spots** on **158 map sheets** — **1.221 kind–map pairs**, **666.032 spots** and
**365 areas** in every language. 22 further kinds of the resource table have no
recorded placement; they stay out of the list, the pages and the MCP, because
there is nothing to show.

## Pages

| Page | Address |
|---|---|
| All resources | `/de/vorkommen/`, `/en/resources/`, `/fr/ressources/` |
| One resource | `/de/vorkommen/<ID>/`, `/en/resources/<ID>/`, `/fr/ressources/<ID>/` |

The menu entry **Vorkommen** stands under *Gegenstände*. The list uses the
shared filter model and table: search, profession, crafting tier, sorting by
name, tier or number of spots, 30 rows per page. A row names name, profession,
tier, spots and map count. The tier is the game's own name (Lehrling, Geselle …
Westfold, Sul Madásh), taken from the recipe rows so the crafting page and the
resource pages never word the same number differently; sorting stays numeric.

The detail page stacks **one large map per map sheet** where the resource
occurs, all under each other:
- game map at 1024×768, the terrain preview at 1280×960, one switch
  **Spielkarte / Gelände** above the stack for all maps (remembered in
  `mql.vorkommenansicht`),
- the recorded spots as a canvas overlay (one ring per placement),
- name, areas, spot count and a link **Im Kartenwerkzeug öffnen** with
  `?vorkarte=<map>&vorkommen=<art id>` per map,
- a list of the areas with their counts and their main map.

Pictures and point files load lazily. Without JavaScript the map picture and
the area list stay readable; the map tool link works.

## Data and derivation

| Source | Use |
|---|---|
| `lotro-data/resource-markers.json` | node kind, profession, crafting tier, localized names and the placements (category 50) |
| `lotro-data/geo-areas.json` | area and room names per language, area → map |
| `daten/vorkommen/<map>.json` | positions per map and type index |
| `web/vorkommen-<language>.js` | area counts, area → map, names |
| `~/.cache/llb-terrain/public/<version>` | game/terrain pictures and tiles |

`tools/vorkommen_viewmodel.py` builds the index and page models for
`tools/build_php_data.py`; `tools/build_gelaende_gross.py` writes the 1280×960
terrain previews from the existing pyramid, without a new DAT export. The
detail page carries only map id, type index and frame; the points stay in
`web/vorkommen/<map>.js` and are fetched per section.

The frame is the same for game and terrain picture, so a pin keeps its place
when the view switches. Position and frame are the client's own values, never
an estimate.

Since 06.12.2026 the generator reads no Companion XML any more: the markers come
from `export_resource_markers.py`, which resolves the client's generator chains,
quest target positions and map notes and classifies every node from its own
record. Against Companion's `markers-*.xml` the placements match except for 83
extra markers (client nodes Companion filters out) and 19 missing ones; the
parent zone matches for every comparable marker, so area and map are identical.
The map definitions themselves (`parchmentMaps.xml`, `maps/maps/maps.xml`,
`maps/links.xml`) still come from the Companion data — that is the separate map
layers stage.

## Search and MCP

- The central search carries type **`o`** (Vorkommen), because `v` already
  means virtues. `build_vorkommen.py` writes `suche-vorkommen-<language>.json`
  only for kinds with spots, each row with the **eight-digit page id**; the
  row's link uses the language's segment (`/de/vorkommen/`,
  `/en/resources/`, `/fr/ressources/`), never the German word for all three.
  Run `build_suche.py` afterwards — the search index is a separate build step
  and it stayed at its 22.11. state until 04.12., which hid the whole type from the search.
- MCP type **`resource`** (`vorkommen`): `search_catalog` returns name,
  profession, tier, maps and the page URL; `get_entry` adds the area list and
  the map links. A resource question must use the node name ("Eichenzweige"),
  not the crafted material ("Eichenholz"). The catalogue has no respawn times,
  node counts per visit or gathering mechanics.
- Item pages link their Vorkommen rows to the resource page where one exists;
  the map action stays the precise jump into the map tool.

## Rules

- Only kinds with at least one recorded placement become a page. No invented
  spot and no empty „Keine Vorkommen belegt“ row in the list.
- Counts are unique placements per area, not variants or probabilities.
- A map without a game or terrain picture would break the detail page;
  `tools/build_release.py::pruefen()` refuses such a release.
- A broad name query can still match several kinds ("Eichen" matches
  Eichenzweige and Schwere Eichenzweige); the list and MCP keep them apart.

Tests: `tests/test_vorkommen.py` (layer), `tests/test_vorkommen_seiten.py`
(list, detail, languages, MCP rows, localized sitemap section),
`tests/browser_vorkommen.js` (filters, stacked maps, toggle, canvas, the
central search link, DE/EN/FR).
