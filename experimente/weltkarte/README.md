# World-map mosaic experiment (Phase 1)

Isolated experiment on branch `experiment/weltkarte`. It does not touch the
live map application, its routes, data, images or release files.

## Goal

Build continuous region mosaics from the own client terrain cache, test area
surfaces at a dense zoom, and try a hybrid of drawn map and terrain. Measure
what a "zoom from Middle-earth down to the ground" would actually look like
with the radar tiles alone.

## Inputs

- `daten/karten.json` from the main checkout (ignored by git).
- The terrain cache under `~/.cache/llb-terrain/public/<stand>/`.
  Current stand used here: `413a712f64bb`.

No new DAT export is needed.

## Run

```bash
python3 experimente/weltkarte/build_mosaik.py \
  --karten /Users/adrian/Developer/Lotro/lotro-log-book/daten/karten.json \
  --gelaende ~/.cache/llb-terrain/public/413a712f64bb \
  --ziel ~/.cache/llb-weltkarte
```

`platzierung.json` drives the surfaces. `--lod` overrides the LOD.

## Outputs

Written only to `~/.cache/llb-weltkarte/`:

- `r2_lod4.webp` and `r2_lod4_thumb.webp`
- `r3r4_lod4.webp` and `r3r4_lod4_thumb.webp`
- `report.json`
- `vorschau.html` (drag, wheel, double-click)
- `norcrofts_karte.webp`, `norcrofts_gelaende.webp`, `norcrofts_hybrid.webp`
- `breeland_karte.webp`, `breeland_gelaende.webp`, `breeland_hybrid.webp`
- `ausschnitt_report.json` and `vorschau_ausschnitt.html`
- `r2_karte_gewarped.webp`, `r2_region_hybrid.webp`, `r2_region_hybrid50.webp`
- `hybrid_report.json`
- `norcrofts_gelaende_lod0.webp` and `prototyp.html`

## Method

- One canvas per coordinate region.
- Rohan belongs to r2 (Rhovanion), not to its own coordinate space.
- r3 and r4 share one coordinate space: the Minas Tirith anchor and factor are
  identical. The combined surface draws r4 over r3 where r4 has tiles.
- No cross-region placement in Phase 1. r1, r5, r6 and r14 stay separate.
- Coverage is counted twice: as filled cells of the bounding box at the build
  LOD, and as terrain cells inside the mapped landscape (1-unit raster from
  landscape maps with tier <= 3, compared with LOD 0 tiles).

## Results (LOD 4)

| Surface | Image | Bounding box | Mapped landscape | File |
|---|---|---|---|---|
| Rhovanion (r2) | 2400 × 3000 px | 110 / 180 cells = 61.1 % | 8.469 / 10.704 = 79.1 % | 0.7 MB |
| Gondor + Mordor (r3/r4) | 2800 × 2800 px | 82 / 196 cells = 41.8 % | 6.577 / 8.367 = 78.6 % | 0.5 MB |

Connectivity of the terrain cells (4-connected):

- r2: 3 components, largest 105 / 110 cells = 95.5 %.
- r3/r4: 8 components, largest 58 / 82 cells = 70.7 %.

## Visual finding

The built terrain is mostly one connected band, but the bounding box is half
empty. At region zoom the canvas reads as a band with large black holes, not as
a closed map. Gondor is a band in the north, Mordor a separate block, and the
state seam between r3 and r4 is visible where r4 takes over.

At area zoom the terrain is dense. The Google-Maps feeling can therefore work
from the area level downwards; at region level it needs a filled base behind
the terrain (the drawn region map, a stylised fill, or hand-painted gaps).

## Area surfaces (LOD 2)

```bash
python3 experimente/weltkarte/build_ausschnitt.py \
  --karten /Users/adrian/Developer/Lotro/lotro-log-book/daten/karten.json \
  --gelaende ~/.cache/llb-terrain/public/413a712f64bb \
  --bilder /Users/adrian/Developer/Lotro/lotro-log-book \
  --ziel ~/.cache/llb-weltkarte --lod 2
```

| Area | Image | Tiles | Frame covered |
|---|---|---|---|
| Die Norhofen (East Rohan) | 1359 × 1019 px | 48 / 48 | 100.0 % |
| Breeland | 1932 × 1449 px | 99 / 99 | 99.8 % |

Each area writes three images: the drawn area map, the terrain and a 50 %
overlay. The overlays align: roads, rivers, towns and mountains sit on top of
each other. Area maps are georeferenced, so this bridge is exact.

## Region hybrid (r2)

```bash
python3 experimente/weltkarte/build_hybrid.py \
  --report ~/.cache/llb-weltkarte/report.json \
  --gelaende ~/.cache/llb-terrain/public/413a712f64bb \
  --bild /Users/adrian/Developer/Lotro/lotro-log-book/Karten/268453619.png \
  --ziel ~/.cache/llb-weltkarte
```

Six manual control points (Gundabad, Erebor, Lake-town, Felegoth, Caras
Galadhon, Dol Guldur) give an affine fit with residuals of 0.59–2.44 game
units. The landmarks fit, but the picture does not: the drawn Rhovanion map
lands as a tilted patch and its interior does not sit on the terrain. The
region map is an illustration, not a projection; a few control points cannot
turn it into one.

Consequence: use the **area maps** as the georeferenced bridge, not the region
map. The region map stays the overview picture; the terrain takes over at the
area level.

## Area zoom prototype (Norcrofts)

```bash
python3 experimente/weltkarte/build_prototyp.py \
  --karten /Users/adrian/Developer/Lotro/lotro-log-book/daten/karten.json \
  --landmarken /Users/adrian/Developer/Lotro/lotro-log-book/daten/landmarken.json \
  --gelaende ~/.cache/llb-terrain/public/413a712f64bb \
  --ziel ~/.cache/llb-weltkarte
open ~/.cache/llb-weltkarte/prototyp.html
```

- Terrain at LOD 0 for the area frame: 5435 × 4076 px, 616 tiles, 2.9 MB WebP.
- The drawn area map and the terrain share the georeferenced frame.
- At fit the drawn map is visible. Between 1.4× and 2.6× it fades into the
  terrain; from 2.6× the terrain is alone. Zoom is clamped to 8× fit.
- Markers come from real game coordinates: Elthengels (65.3 % / 42.6 %) and
  Stadt des Waldmeisters (43.6 % / 12.9 %).
- Checked in Chromium at 1440 × 1000: no page errors; at 3.2× the mode reads
  "Gelände", the drawn layer is at opacity 0, and the Elthengels marker sits on
  the town in both layers.

## Prototype route (all areas)

`prototyp/server.py` serves a standalone prototype on `127.0.0.1:8820`. It is
separate from the live application: no route, template or asset of the site is
used or changed.

```bash
python3 experimente/weltkarte/prototyp/server.py --port 8820
```

Routes:

- `/` — prototype page
- `/mittelerde` — world stage with the drawn Middle-earth map
- `/aufgaben` — area stage with quests, deeds and filters
- `/app.js`, `/app.css`, `/mittelerde.*`, `/aufgaben.*` — prototype assets
- `/data/areas.json` — 167 named landscape areas (tier 2/3 with a
  georeferenced frame)
- `/data/world.json` — six regions, their marks and area lists
- `/data/counts.json` — quest and deed counts per area
- `/data/markers.json` — positioned landmarks keyed by map id
- `/karte/<id>` — drawn map (world, region or area), German WebP first, PNG
  fallback
- `/gelaende/r<R>/<L>/<Y>_<X>.webp` — terrain tile from the local cache

The page picks the LOD from the current scale (target tile size about 256 px),
loads only visible tiles, and reuses them while panning. The drawn map fades
between 1.4× and 2.6× fit. Markers are off by default and use the area map id;
they are clipped to the area frame.

Hardening:

- Tiles are `div` backgrounds, not `<img>` elements. A failed request becomes a
  hatched "no terrain in the client" cell instead of a broken image.
- The current LOD stays in the DOM for 900 ms after a change, so a fast zoom
  does not blank the surface while the next LOD loads.
- The next finer LOD and a one-tile margin around the view are prefetched after
  500 ms of quiet.
- Tile keys include the region; the cache survives area switches.
- Zoom is capped by native tile size (about 420 px per LOD-0 tile) instead of a
  fixed factor.
- Pinch zoom, keyboard `+`/`-`/`0`/arrows, resize handling and a 0.75-px tile
  overlap are in place.
- The drawn map is preloaded on area change; the old image stays until the new
  one is ready.

Checked in Chromium:

- 167 areas in the selector, German names from `labels/de/parchmentMaps.xml`.
- Norhofen: 15 tiles at LOD 3 on fit; 30 tiles at LOD 1 at 3.2×; 20 tiles at
  LOD 0 at 7.5×; mode "Gelände", drawn layer at opacity 0.
- Breeland: 35 tiles at LOD 3 on fit, 51 in-frame markers when enabled.
- Nud-melek T.A. 1981: 20 tiles at LOD 2 on fit, 12 hatched holes; the status
  names them ("12 Lücken"). The holes are real missing client terrain.
- Angmar at 7.5×: 28 LOD-0 tiles, no holes.
- Mobile 390 × 844: no horizontal overflow, 8 tiles at LOD 4 on fit.
- Tile seams were hidden with the 0.75-px overlap; without it, fractional CSS
  scaling left a visible grid.

## World stage: `/mittelerde`

`/mittelerde` is the top level next to `/` and `/aufgaben`. It shows the drawn
world map `268437554` (1024 × 768) and six region marks from
`/data/world.json`. Selecting a region switches the map image to that region's
own client map and shows its area list beside it; **‹ Mittelerde** returns to
the world map. Every area links into the area stage
(`/aufgaben?vorkarte=<area>`) and to the map alone (`/?vorkarte=<area>`).
`?region=<id>` restores a region and its map; the address follows every
selection. The language and basis parameters (`lang`, `basis`) travel into
both target links. A selected region starts fitted at 1.0× so all available
area links are visible; wheel, +/− and
double-click zoom up to 4×, dragging pans the image, and **Einpassen** resets
the view. Direct child areas with an evidenced game-map link are marked on the
region image; selecting one opens that area in the existing terrain/map stage.

The regions are the six children of the world map in
`companion/lotro-maps-db/links.xml`; positions are the link coordinates scaled
to the 1024 × 768 image. All 167 named areas resolve through their parent chain
to one of them:

| Region | Areas | Quests | Deeds |
|---|---|---|---|
| Eriador | 38 | 5.263 | 996 |
| Rhovanion | 36 | 2.395 | 468 |
| Rohan | 25 | 1.711 | 78 |
| Gondor | 34 | 873 | 173 |
| Mordor | 19 | 1.132 | 137 |
| Haradwaith | 15 | 1.352 | 303 |

The area list carries the existing counts; nothing is summed from a new data
source. A region without areas shows a note instead of an empty list; the
current data assigns every named area.

Checked in Chromium:

- Six marks on the image, all inside the parchment frame; names and area counts
  match the lists.
- Clicking "Rohan" shows 25 areas, 1.711 quests and 78 deeds; "Gondor" 34 areas
  and links such as `/aufgaben?vorkarte=268451115&lang=de`.
- The first area link opens the area stage on that area (Entholz, 20 tiles).
- `?region=268450901` restores Gondor and marks it.
- Selecting Mordor replaces the world map with Mordor's 1024 × 768 client map
  at 1.0×. Its directly linked named area marks are visible; the wheel and
  + button zoom further, **Einpassen** restores 1.0×, **‹ Mittelerde** returns
  to the world view, and reloading `?region=268453620` restores the map and its
  19-area list.
- Mordor's map has five directly linked named areas (Gorgoroth, Morgultal,
  Draugardh, Das Ödland and Nord-Ithilien); their marks open the matching area
  in `/aufgaben`.
  Cross-region links such as Rohan and Gondor are not presented as Mordor areas.
- Mobile 390 × 844: the panel moves below the map and scrolls into view after a
  selection; no horizontal overflow. Region marks drop their counts below
  600 px so Gondor and Mordor stay separate.
- `/` and `/aufgaben` link to the world stage; both pages stay error-free.
- The shared header no longer forces a 320-px height in its column layout
  (`.brand` uses `flex: 1 1 auto`): `/aufgaben` is 188 px high at 390 px, not
  452 px.

## Stage A + B: quests and deeds at `/aufgaben`

`/aufgaben` sits next to `/` on the same server. It reuses the tile stage and
area selector, and adds quest/deed layers and a filter panel without touching
the live map.

```bash
open http://127.0.0.1:8820/aufgaben
```

Layers and defaults:

- **Aufgaben** on, **Ziele** off, **Taten** off.
- At fit: only the area counts and the drawn map, no dots.
- From 1.4× to 2.6×: clusters of quest givers and deed locations (56-px cells).
- From 2.6×: individual points, points within 14 px are bundled.
- Clicking a point or cluster opens a popup with name, kind, level and two
  links: the existing detail page (`/de/aufgabe/<ID>/` or `/de/tat/<ID>/`) and
  the existing map (`/de/karte/?id=<ID>`, deeds with `?art=taten&id=`).
- **Taten** draws exact deed locations (`t`), hunting places (`h`, dashed) and
  places of related quests (`hz`, dotted). The popup names the type.

Filter panel (Stage B):

- **Filter** opens a panel over the map. Groups: **Stufe** (from/to),
  **Thema (Aufgaben)**, **Klasse (Aufgaben)**, **Herkunft (Aufgaben)**,
  **Belohnung** and **Suche** (name or giver).
- Each option carries its count from the current base set. Selections within a
  group are OR, groups are AND. Empty groups are hidden.
- Theme, class and origin come from the `tp` theme path of the quest catalogue;
  a deed cannot match them, so an active quest-only group excludes deed points.
- Belohnung uses the reward rows (`i` item, `v` virtue, `t` title, `tr` other)
  for quests and deeds.
- The filter is written to the address (`stufe_von`, `stufe_bis`, `thema`,
  `klasse`, `herkunft`, `belohnung`, `q`) and restored on reload. The area stays
  in `#area=…`, so a filter link keeps its area.
- Progress is not in the panel: it needs the imported character state, and the
  prototype has its own origin. The existing map keeps that filter.

Data endpoints:

- `/data/counts.json` — quest and deed counts for all named areas.
- `/data/area/<id>` — compact quests and deeds for one area, from
  `web/karten-daten/aufgaben|taten/de/map-<id>.js`, enriched with `tp`, `rw`
  and `g` for quests and `rw`, `h`, `hz` for deeds from
  `daten/quests-de.json` and `daten/taten-de.json`.
- `/data/find/<id>` — id lookup (`kind`, area, name, level).

Deep links accepted by the page:

- `?vorkarte=<map>` — area preselection, also a region id (first named child).
- `#map-<id>` — direct map address.
- `?id=<ID>` — quest or deed; the page opens its area, switches the layer on,
  centres the point and opens the popup.
- `?lang=de|en|fr` — language of the link-out paths.
- `?basis=<url>` — base for the link-out; default `https://llb.sirhexalot.de`,
  use `?basis=http://127.0.0.1:8817` for a local preview.

Measured against the current shards:

- 167 named areas (technical "Karte 268…" fragments are filtered out).
- 12.726 quests and 2.155 deeds in those area shards; 14.881 lookup ids.
- 2.392 quests live in shards outside the named areas; they stay searchable in
  the existing catalogue and map, but `/data/find` cannot resolve them.
- Most deeds have no exact location. The deed layer therefore draws the
  evidenced `t`, `h` and `hz` points only; a deed without one stays without a
  dot. Angmar's 172 deeds alone produce 112 clusters at 3.2×.

Checks in Chromium:

- `/aufgaben`: 67 quests / 0 deeds in Norhofen; 0 dots at fit; 6 dots and 2
  clusters at 3.2×; popup with detail and map links.
- `?vorkarte=268453621` resolves to the named "Der Große Fluss", not a numeric
  Karte id.
- `?id=7002EEF7` opens Norhofen, enables objectives, zooms to 3.2× and opens
  "Raus aus den Schwierigkeiten".
- `?id=70005BB6` opens Breeland, enables the deed layer, zooms to 3.2× and
  opens "Die Hügelgräberhöhen".
- `?id=70005C10` opens Angmar, enables the deed layer, zooms to 3.2× and shows
  a popup with "Tat · Jagdort · Stufe 41" (a deed with only `h` points).
- Filter checks in Norhofen: "Epische Geschichte" 7 / 67; level from 80 17 / 67;
  reward "Titel" 1 / 67; search "Wett" 1 / 67. The address carries the filter
  and a reload restores it.
- Angmar with **Taten** on: 325 quests / 172 deeds, 112 clusters at 3.2×; the
  clusters open entry lists and name hunting places as such.
- Mobile 390 × 844: no horizontal overflow; the layer bar wraps; the filter
  panel is 366 px wide inside the stage.

Stage C is still open: progress from the import, the detail column, and layers
for resources, vendors and interiors. The popup already links into the existing
map, so those views remain in place.

## Relief and 3D prototype (`3d/`)

A second step after the mosaic: one small Bree excerpt with height maps and a
WebGL heightfield. It reads 130 blocks (region 1, x 114–123, y 114–126) and
writes only to `~/.cache/llb-weltkarte-3d`.

```bash
python3 experimente/weltkarte/3d/build_bree.py --ziel "$HOME/.cache/llb-weltkarte-3d/bree"
python3 experimente/weltkarte/3d/build_object.py --ziel "$HOME/.cache/llb-weltkarte-3d/bree"
python3 experimente/weltkarte/3d/serve.py --ziel "$HOME/.cache/llb-weltkarte-3d/bree"
open http://127.0.0.1:8821/
```

The page has **Relief 2D** (radar mosaic × client height hillshade) and **3D**
(the same height grid, orbit/pan/zoom, vertical exaggeration, orthographic
“Draufsicht”). Markers come from `daten/landmarken.json` and
`daten/auftraggeber.json`; the Bree marker check reports 0.00 px deviation from
the affine `lon`/`lat` projection. In 3D, markers behind terrain are hidden so
nothing shines through a hill; **W A S D** moves over the landscape and the
wheel zooms down to 0.6 units. A click on a marker opens a small card with kind,
name and place and links to the entry on llb.sirhexalot.de in a new tab. One
sample object mesh from `client_mesh.dat` is available as an untextured proof
of the mesh pipeline (`build_object.py`, off by default); its colour table and
scene placement are still open. Details and limits: `3d/README.md`.

**Moria and Mordor.** `--karte <map id> --region <n>` builds any client map
frame:

```bash
# Moria · Übersicht, relief + 3D
python3 experimente/weltkarte/3d/build_bree.py --karte 268442355 --region 2 \
  --lod 2 --name 'Moria · Übersicht' \
  --ziel "$HOME/.cache/llb-weltkarte-3d/moria-gesamt"

# Moria · Zelem-melek, relief + 3D
python3 experimente/weltkarte/3d/build_bree.py --karte 268442347 --region 2 \
  --lod 1 --name 'Moria · Zelem-melek' \
  --ziel "$HOME/.cache/llb-weltkarte-3d/moria-zelem"

# Mordor · Gorgoroth, relief + 3D
python3 experimente/weltkarte/3d/build_bree.py --karte 268452166 --region 4 \
  --lod 2 --name 'Mordor · Gorgoroth' \
  --ziel "$HOME/.cache/llb-weltkarte-3d/mordor-gorgoroth"

# Mordor · Udûn, relief + 3D
python3 experimente/weltkarte/3d/build_bree.py --karte 268452254 --region 4 \
  --lod 1 --name 'Mordor · Udûn' \
  --ziel "$HOME/.cache/llb-weltkarte-3d/mordor-udun"
```

Moria in 3D is an approximation: the interior's shafts and ceilings become a
relief of canyons; the 2D relief stays the exact picture. The Mordor frames
include real neighbouring terrain at the edges (the green lowland south of
Gorgoroth is Nurn). The vertical scale is normalised per area (full height range
≈ 14 % of the frame at 2×).

**Atlas with three drop-downs.** The area folders live under
`~/.cache/llb-weltkarte-3d`; serving that root gives Region → Gebiet →
Untergebiet on top, like the live map:

```bash
python3 experimente/weltkarte/3d/build_atlas.py
python3 experimente/weltkarte/3d/serve.py --ziel "$HOME/.cache/llb-weltkarte-3d" --port 8830
open http://127.0.0.1:8830/
```

`build_atlas.py` holds the table folder → region → area → sub-area and writes
`gebiete.json` plus a root `index.html`. The per-area servers (8821 Bree now
serving `bree/`, 8826 Moria, 8827 Gorgoroth, 8828 Udûn, 8829 Moria Übersicht)
keep working; there the bar stays hidden because `../gebiete.json` is missing.

**Seamless 3D world (all maps).** The world prototype streams terrain blocks
around the camera and puts every map into three drop-downs, without a 2D view:

```bash
NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/export_welt_navigation.js
python3 experimente/weltkarte/3d/build_welt.py
python3 experimente/weltkarte/3d/serve_welt.py
open http://127.0.0.1:8840/
```

The drop-downs use the German map overview and its sub-area catalogue.
The minimap shows the camera position and direction; click or drag to move
the camera. Dragging in the main view pins the grabbed ground point under the
cursor, Shift+drag or the right button turns and tilts, the wheel and a double
click zoom toward the pointer, +/− step the zoom, Einpassen returns to the area,
W A S D fly and Q/E lower and lift. The next blocks are preloaded in the view
direction and textures load nearest-first. Markers open a card with the Log Book
link (`target="_blank"`).

Heights and tiles load block by block from the client cells and the local
terrain cache. The client stores its 33×33 heights column-major; reading them in
storage order transposed the relief and caused the cracks and stretched slopes,
so `loadHeight()` transposes. The border samples of neighbouring blocks then
match exactly. Blocks without a tile show the flat ground colour, failed requests
are retried, and the close zoom stops at about fourfold magnification of the
250 px-per-unit radar image. The height factor is fixed per game region and half
of the first draft (region 1 `0.0025`, region 4 `0.001`). Details and limits:
`3d/README.md`.

Check:

```bash
NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/check_welt.js
```

Check:

```bash
NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/check.js
NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/check_atlas.js
```

**Cardolan top-down.** The builder also takes a client map frame:

```bash
python3 experimente/weltkarte/3d/build_bree.py --karte 268454004 --lod 2 \
  --modi relief --marker-default off --ziel "$HOME/.cache/llb-weltkarte-3d/cardolan"
python3 experimente/weltkarte/3d/serve.py --ziel "$HOME/.cache/llb-weltkarte-3d/cardolan" --port 8822
open http://127.0.0.1:8822/
```

2250×1700 relief, 104/108 LOD-2 tiles, 1530/1530 height maps; no 3D tab. The
four missing tiles at the southern edge are a real gap in the local terrain
stand. Check with `check_cardolan.js`.

**Baked light masks.** `--licht` reads the per-block 128×128 masks from the
heightmap records and blends them into the relief. Bree light:
`bree-light`, port 8825. Cardolan light: `--lod 1 --licht`, port 8824.

## Limits

- Holes are real missing client terrain, not export errors.
- The combined r3/r4 surface uses one time state per place; it does not show
  before and after battle at the same time.
- No claim of a global coordinate system. Only r3/r4 is a proven shared frame.
- Not part of the live map. No route, menu entry or release integration.
