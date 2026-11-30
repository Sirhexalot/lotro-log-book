# Map-source data contracts

This contract describes the read-only inventory produced by
`tools/audit_kartenquellen.py`. It is not a website payload contract and does
not authorize new map layers. Generated audit files belong outside the
repository, for example under `~/.cache/`.

## Source records

### Client map markers

Source: `maps/markers/markers-<region>-<x>-<y>.xml`, with translated names
from `maps/labels/<language>/markers.xml`.

Each source `<marker>` is an independent raw row. The filename's first number
is retained as `region`; it is not derived from coordinates. The extractor
keeps the source marker ID, category, DID, label, parent zone, longitude and
latitude. DID labels are looked up independently in DE, EN and FR.

### Map links

Source: `maps/links.xml`. Each `<link>` is a directed source record. All source
attributes are retained as strings. The extractor additionally parses
`from` and `to` as two-number arrays when possible, and reports whether each
endpoint resolves to a map or geographic-area ID known to the loaded client
data.

The pair parser does not assign a coordinate system. In particular, a link
position on an overview image is not interchangeable with a world or interior
longitude/latitude. A link is not, by itself, proof of geographic containment.

### Dungeons and interior map frames

Source: `dungeons.xml`, `maps/maps/maps.xml`, and localized
`labels/<language>/dungeons.xml`.

The dungeon ID, source name and `basemapId` are joined to the interior-map
frame used by `tools/zonen.py::innenkarten()`. The resulting frame includes
map ID, image filename, source map name, bounds and image ID. This establishes
a client basemap/frame association only; it does not assert that a localized,
cropped website image exists or that every marker fits that frame.

## JSON Lines output

An output file is UTF-8 JSON Lines: one JSON object per source row, no enclosing
array. The optional paths are supplied with `--marker-jsonl`, `--link-jsonl`
and `--dungeon-jsonl`. The output is an audit extract, not a stable website API.

### Marker row

| Field | Type | Meaning |
| --- | --- | --- |
| `marker_id` | string or null | Source marker ID |
| `category` | integer | Client marker category |
| `did` | integer or null | Client data ID referenced by the marker |
| `label_source` | string | Raw marker label, HTML entities decoded |
| `parent_zone` | integer or null | Source `parentZoneId` |
| `longitude`, `latitude` | finite number or null | Source coordinates; null means absent or invalid |
| `region` | integer | Region parsed from the marker filename |
| `map_id` | integer or null | Resolved map ID; null when unresolved |
| `map_resolution` | string | `interior-frame`, `interior-outside-frame`, `world-frame`, `no-map-frame`, or `missing-coordinate` |
| `names` | object | `de`, `en`, `fr` DID labels; each value is string or null |

An interior `parent_zone` is resolved only against the corresponding dungeon
frame and only when the point lies inside that frame. It is not then retried
against a world map. Other markers are resolved against the world-map bounds
for their source region, preferring the deepest map in the map hierarchy and
then the map nearer its centre. Unresolved rows remain in the extract.

The default detailed categories are 50, 70, 71, 72, 73, 74, 77 and 78.
`--categories` changes that selection; `--all-categories` includes all marker
categories in the marker extract. Aggregate counts still cover every category.
Category IDs are preserved as source values; the audit does not claim that
every category is appropriate as a player-facing layer.

### Link row

All source attributes are strings and remain present. Additional fields:

| Field | Type | Meaning |
| --- | --- | --- |
| `from_pair`, `to_pair` | two finite numbers or null | Parsed source pair in original order, without coordinate-system conversion |
| `parent_known`, `target_known` | boolean | Endpoint ID occurs in loaded map, interior-map or geographic-area IDs |
| `target_is_interior` | boolean | Target is an interior map ID in `GameMaps` |

### Dungeon row

| Field | Type | Meaning |
| --- | --- | --- |
| `id` | integer | Dungeon ID |
| `name_source` | string | Source dungeon name, HTML entities decoded |
| `basemap_id` | integer or null | Source basemap ID |
| `map` | object or null | Interior map/frame returned by `innenkarten()` |
| `name` | object | `de`, `en`, `fr` localized names, falling back to the source name |

The `map` object, when present, contains `map`, `bild`, `name`, `west`,
`south`, `east`, `north` and `bild_id`. `map` here means a client map/frame
association, not verified website image availability.

## Derived website layers

`tools/build_kartenebenen.py` turns categories 77, 78, 71, 72 and 73 into the
optional map layers documented in
[`../fachbereiche/kartenebenen.md`](../fachbereiche/kartenebenen.md). It keeps
the source row per map, layer, kind and rounded coordinate and drops plant
markers that stand on a recorded crafting spot. Category 50 stays with the
resource layer (`build_vorkommen.py`); the audit extract remains the wider
inventory and is not a website payload.

## Current audit snapshot

The run against the locally installed Companion lore found 4,657,412 marker
rows across all categories. In the default selected categories, map assignment
is an inventory heuristic, not a proof that each point is correctly drawn.
The run found 2,557 map links (two with at least one unresolved endpoint) and
1,324 dungeon records with a client interior frame, representing 1,311 distinct
interior map IDs.

These are source-row counts, not unique places, live object counts, image-file
counts or player-facing coverage. Marker duplicates/variants are retained.
Names can be absent even when a source label exists. The extractor does not
infer patrol routes, object availability, respawn, loot, or current game state.
Re-run the audit after a client-data refresh; these figures are not permanent
constants.

## Reproduce

From the repository root:

```bash
python3 tools/audit_kartenquellen.py
python3 tools/audit_kartenquellen.py \
  --marker-jsonl "$HOME/.cache/llb-map-markers-audit.jsonl" \
  --link-jsonl "$HOME/.cache/llb-map-links-audit.jsonl" \
  --dungeon-jsonl "$HOME/.cache/llb-map-dungeons-audit.jsonl"
```

The report and optional extracts are written outside the checkout. The marker
JSONL can be very large.
