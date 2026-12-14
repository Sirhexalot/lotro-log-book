# Relief prototypes: Bree and Cardolan

Standalone experiment on branch `experiment/weltkarte`. It reads the local
client and the existing terrain cache, writes only to
`~/.cache/llb-weltkarte-3d`, and touches neither the live map application nor
its routes, data or release files.

## What it shows

One small Bree-land excerpt:

- region 1, blocks x 114–123 and y 114–126 (130 blocks);
- frame −55.6…−47.6 east, −33.2…−22.8 north (8.0 × 10.4 game units);
- Bree, Archet, Gutfangsee, the Greenway crossing and the Chetwood edge;
- 76 landmarks and 168 quest givers from the website data.

The page has two modes:

- **Relief 2D** — the radar terrain mosaic multiplied by a hillshade from the
  client height maps. The raw terrain image remains selectable. Markers sit on
  the exact `lon`/`lat` projection.
- **3D** — the same height grid as a WebGL2 heightfield, the radar mosaic as
  texture, orbit/pan/zoom and a vertical exaggeration slider. Markers are
  projected through the same camera. Markers that lie behind terrain from the
  current camera position are hidden, so nothing shines through a hill.
  **W A S D** moves the view over the landscape (Q/E down/up, Shift faster),
  the wheel zooms down to 0.6 units, dragging rotates and a right drag pans.
  A click on a marker opens a small card with its kind, name, place and a link
  to its page on llb.sirhexalot.de (`target="_blank"`). One sample object mesh
  from `client_mesh.dat` can be switched on as an untextured proof of the mesh
  pipeline; it starts off.

## Inputs

- Client: `~/Applications/Games/Der Herr der Ringe Online`
  (`client_cell_1.dat`, `client_mesh.dat`). `build_object.py` imports the DAT
  reader from `~/Developer/Lotro/lotro-dat-exporter/llb`.
- Height maps: `0x80000000 + region*0x10000 + x*0x100 + y`, 33×33 `uint16`
  samples, 5 world units apart, read with
  `~/Developer/Lotro/lotro-dat-exporter/llb/dat/heightmap.py`.
- Terrain: the existing cache under
  `~/.cache/llb-terrain/public/<stand>/r1/0/<Y>_<X>.webp`.
- Markers: `daten/landmarken.json` and `daten/auftraggeber.json` from the main
  checkout.

No new DAT export is needed. The height maps are read directly; the radar tiles
are reused from the existing terrain build.

## Run

```bash
python3 experimente/weltkarte/3d/build_bree.py --ziel "$HOME/.cache/llb-weltkarte-3d/bree"
python3 experimente/weltkarte/3d/build_object.py --ziel "$HOME/.cache/llb-weltkarte-3d/bree"
python3 experimente/weltkarte/3d/serve.py --ziel "$HOME/.cache/llb-weltkarte-3d/bree"
open http://127.0.0.1:8821/
```

`build_bree.py` also accepts `--client`, `--gelaende`, `--daten` and `--ziel`.
`build_object.py` accepts `--mesh`, `--client` and `--ziel`. For the atlas with
the area drop-downs see below; it is the normal entry (8830).

## More areas

`--karte <map id> --region <n>` builds any client map frame. Five targets:

```bash
# Moria · Übersicht (region 2, relief + 3D)
python3 experimente/weltkarte/3d/build_bree.py \
  --karte 268442355 --region 2 --lod 2 \
  --name 'Moria · Übersicht' --ziel "$HOME/.cache/llb-weltkarte-3d/moria-gesamt"

# Moria · Zelem-melek (region 2, relief + 3D)
python3 experimente/weltkarte/3d/build_bree.py \
  --karte 268442347 --region 2 --lod 1 \
  --name 'Moria · Zelem-melek' --ziel "$HOME/.cache/llb-weltkarte-3d/moria-zelem"

# Mordor · Gorgoroth (region 4, relief + 3D)
python3 experimente/weltkarte/3d/build_bree.py \
  --karte 268452166 --region 4 --lod 2 \
  --name 'Mordor · Gorgoroth' --ziel "$HOME/.cache/llb-weltkarte-3d/mordor-gorgoroth"

# Mordor · Udûn (region 4, relief + 3D)
python3 experimente/weltkarte/3d/build_bree.py \
  --karte 268452254 --region 4 --lod 1 \
  --name 'Mordor · Udûn' --ziel "$HOME/.cache/llb-weltkarte-3d/mordor-udun"
```

Each target also runs on its own port (8826 Moria, 8827 Gorgoroth, 8828 Udûn,
8829 Moria Übersicht), but the atlas on 8830 is the normal entry.

**Moria in 3D is a deliberate approximation.** Its height maps describe a
multi-level interior with shafts and ceilings. As one heightfield the halls
become a relief of canyons; the 2D relief remains the exact picture. The
Zelem-melek tiles (63/63) and height maps (234/234) are complete; the overview
map has 67/108 terrain tiles, so 41 areas stay black there.

The Mordor frames are rectangles around the drawn map, so the terrain of
neighbouring zones appears at the edges (the green lowland south of Gorgoroth is
Nurn, not a gap). The three missing Gorgoroth tiles stay visible as a dark edge.

The vertical scale is normalised per area: the full height range is about 14 % of
the frame at the default 2× exaggeration, so Bree's hills and Mordor's mountains
stay readable. `--vertikal <value>` overrides it with a fixed scale per client
unit.

## Atlas with area dropdowns

The area folders sit under `~/.cache/llb-weltkarte-3d`; serving that root gives
the three drop-downs on top (Region → Gebiet → Untergebiet), like the live map:

```bash
python3 experimente/weltkarte/3d/build_atlas.py
python3 experimente/weltkarte/3d/serve.py --ziel "$HOME/.cache/llb-weltkarte-3d" --port 8830
open http://127.0.0.1:8830/
```

`build_atlas.py` writes `gebiete.json` and a root `index.html` and holds the one
table that assigns every built folder to its region, area and sub-area. A page
under the atlas loads `../gebiete.json`; a single-area server has no such file,
so the bar stays hidden there. Region and area changes jump to the first
sub-area of the new selection; the sub-area itself selects the page.

`index.html` lists the areas; the Bree folder moved to `bree/`, its server now
serves that directory (`--ziel "$HOME/.cache/llb-weltkarte-3d/bree"`).

## Seamless 3D world (all maps)

The per-area pages above remain, but the world app is the one with **all maps in
three drop-downs and only 3D**. It streams blocks around the camera, so walking
or flying crosses map borders without a page reload.

```bash
NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/export_welt_navigation.js
python3 experimente/weltkarte/3d/build_welt.py
python3 experimente/weltkarte/3d/serve_welt.py
open http://127.0.0.1:8840/
```

The export records the visible area cards, names, order and group headings
from `/de/karte/` in `~/.cache/llb-weltkarte-3d/navigation-de.json`. Refresh it
when the website's overview changes. By default the export reads the public
map; `LLB_MAP_URL` can point at a local preview. The build works offline from
that snapshot and reads sub-areas from `web/gebiete-de.js`, plus `karten.json`,
map thumbnails and the marker catalogues from the main checkout.

- `gebiete.json` — the overview sections, areas and sub-areas, with the
  geographic frame and game region for each map;
- `minimap/` — the German game-map thumbnails for the camera navigator;
- `marker-<region>.json` — compact landmarks and quest givers per game region;
- `haeuser-1.json` — the Bree house placements and near-view triangles;
- `abdeckung.json` — which blocks have a terrain tile in the local cache;
- `meta.json` — origins, block size, height scale per game region;
- `welt.html`, `welt.css`, `welt.js`.

`serve_welt.py` serves that folder plus `/hoehe/<region>/<bx>/<by>` (33×33
uint16 from `client_cell_<region>.dat`) and
`/kachel/<region>/<by>_<bx>.webp` (LOD-0 terrain tile from the local stand).

**Controls (Google-Earth style):** dragging grabs the ground point under the
cursor and keeps it pinned there (the grab plane runs through that exact terrain
point, not through the camera height); Shift+drag or the right button turns and
tilts; the wheel and a double click zoom toward the point under the cursor;
`+`/`−` zoom in steps; `Einpassen` returns to the current area; `W A S D` fly
over the ground with a short acceleration ramp, `Q/E` lower and lift up to four
units; `Norden` and `Draufsicht` reset the view. A click on a marker opens its
card with the Log Book link (`target="_blank"`).
The foot of each marker is projected onto the same terrain triangle used for
drawing. Terrain in front hides the marker. In the minimap, the arrow identifies
the camera's horizontal position and heading. Click or drag on the map (or
focus it and use the arrow keys) to move the camera at the same angle and
distance. If the camera is outside all available frames, the selected map
stays available for navigation without projecting a false camera position.

**Streaming and preload:** each block is a 33×33 mesh (0.8 game units) with its
own LOD-0 tile; the radius depends on the camera distance (7…12 blocks). A second
ring ahead of the camera is preloaded, the marker files of every region are
fetched in the background, and textures load nearest-first. Blocks stay in
memory until they are well out of view.

**Height grid orientation (important):** the client stores the 33×33 heights
column-major (`i * 33 + j`, `i` west-east, `j` south-north). Reading them in
storage order transposed the whole relief; that produced the cracks, the
stretched slopes and the mismatched shading. `loadHeight()` now transposes into
`j * 33 + i`. Adjacent blocks then share their border samples exactly: measured
on blocks 119/117 and their east and north neighbours, all 33 edge values match
on both edges (difference 0). No feathering is needed.

**Fog:** measured on the horizontal distance from the camera target, not on the
eye distance, so a steep or high view keeps its centre clear. Its colour matches
the page background, which hides the edge of the loaded ring.

**Tiles without data:** radar tiles outside a map's drawn area have no pixels.
The fragment shader mixes towards the flat ground colour by the tile's alpha, so
such blocks read as ground instead of black holes. A tile request that failed is
retried up to four times, a height request three times and after a pause again,
so a dropped connection no longer leaves a hole in the ground.

**Zoom range:** `MIN_DIST` 1.2 / `MAX_DIST` 10 game units. At 1.2 the radar image
is magnified roughly fourfold (200 px per 0.8 units, about 250 px per game
unit); that is also the limit the website uses for its terrain view. Closer
would only enlarge pixels.

Check:

```bash
NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/check_welt.js
```

It checks the drop-downs, block streaming, that a grab keeps the ground point
under the cursor, that the wheel zoom keeps the point under the pointer, the
double-click zoom, WASD, Q/E, right-button turning, the marker card with the Log
Book link and the jump to Moria.

## Live ground package: base grid, tiers, block bundles (12.12.2026)

`build_live_boden.py` writes the browser-ready ground package from the client
DATs; `welt.js` streams it. Three steps were built and measured in this order.

**Base grid (package version 10).** Every block also carries the client's 32x32
base material grid (`Block.basis`) and, per cell, the share of layer alpha, zlib
packed (median 248 B). The renderer draws those cells as a flat underlay under
the layer stack, on the same lattice corners and the same a-d diagonal, fully
opaque, before the block's own layers. It therefore fills exactly the cells the
layers leave empty: the forest block 119_120 showed 28.6 % of its area as radar
before and 4.9 % after (measured on screen as the share of pixels that do not
change when the live layers are switched on). The shared border heights of
119_120/119_119 are 33 of 33 identical, so no seam can appear. A grid is only
accepted when all 1,024 cells name a material of the client table; the two
interior records 115_119 and 116_117 fail that test and get no underlay
(`ohneBasis` in the manifest).

**Tiers (version 11).** Near (< 2.6 units from the camera target) draws the whole
layer stack, middle (2.6-5.2) the three highest layers, far beyond that nothing:
the painted radar image carries the distant ground. The layer stack thins out
**per fragment by depth rank** (`uLayerFade`: the highest three fade to the far
boundary, the ones below them to the near boundary) over a band wider than a
block; a per-block fade produced block-shaped patches. The radar is continuous
across block borders, so the far area has no block edges at all.

A material grid per block was built as the far ground as well (32x32 base grid,
128x128 palette indices in the bundle, plus compressed 128^2 texture arrays from
the client's own mip levels, `fern.bin`). It is **not used** in normal operation:
the derived grid's one-material-per-cell edges are hard where the client's masks
are soft, and at distance 8 the far mesh is rejected by the depth test against
the radar anyway (`farDraws` 288, image pixel-identical to `farDraws` 0). It stays
available for comparison with `?fern=raster`.

Measured with `probe_lod.js` on the same camera as the earlier reports (the
streamer replans by position, so the probe nudges the camera and calls
`__welt.liveReplan()`; a purely zoomed camera keeps the block set of the previous
distance):

| distance | blocks | draws before -> after | fps | p95 | GPU |
| ---: | ---: | --- | --- | --- | --- |
| 1.5 | 221 | 884 -> 365 | 40.8 -> 55.2 | 35.0 -> 33.3 ms | 164.1 -> 115.4 MiB |
| 3 | 221 | 1,184 -> 538 | 40.8 -> 56.4 | 33.4 -> 31.9 ms | 164.1 -> 115.4 MiB |
| 8 | 384 | 2,648 -> 767 | 24.0 -> 59.2 | 50.1 -> 17.1 ms | 199.4 -> 118.1 MiB |

Block tiling, measured as the mean colour of each block's interior (objects off)
against its eastern neighbour over 204 blocks: median 15.80 (v9: 25.22), p90
65.47 (v9: 64.26); the colour step across block borders sits below the interior
step (ratio 0.85, v9 1.045). `probe_far.js` reproduces every number and carries
the far tier's debug modes (material colour, coverage, flat).

Vertex attributes are packed (normalised int8 normals, normalised uint16 cell
coordinate, the unused clientZ attribute is gone), far blocks load a 17x17
lattice and no layer index (they grow from the heights in memory when they come
closer), and masks are loaded only for the layers the tier draws.

Probes: `probe_basis.js` (base grid, versions 10), `probe_lod.js` (tiers),
`check_paket.py` (bundle format and losslessness). Reports and images:
`~/.cache/llb-boden-back/stufe10/` and `~/.cache/llb-boden-back/stufe11/`.

## Cardolan top-down

The same builder can use a client map frame. Cardolan (268454004) is the first
whole-area test; it is top-down only and uses LOD 2 (200×200 tiles over 3.2 game
units), because LOD 1 would be 4450×3337 and LOD 0 is far too large for one
image.

```bash
python3 experimente/weltkarte/3d/build_bree.py \
  --karte 268454004 --lod 2 --modi relief --marker-default off \
  --ziel ~/.cache/llb-weltkarte-3d/cardolan
python3 experimente/weltkarte/3d/serve.py \
  --ziel ~/.cache/llb-weltkarte-3d/cardolan --port 8822
open http://127.0.0.1:8822/
```

Result: 2250×1700 relief image, 104/108 LOD-2 tiles (96.3 %) and 1530/1530
height maps. The four missing tiles are at the southern frame edge in the local
terrain stand `070cf04009ac`; they stay a visible gap, not an invented fill. The
markers start off so the relief itself can be judged; the live map's quest dots
remain untouched and would sit on top after integration.

Check:

```bash
NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/check_cardolan.js
```

## Baked light masks

The heightmap records carry a per-block reference to a 128×128 8-bit surface
mask. Decoded from `client_surface.dat` / `client_surface_aux_1.datx`, the
first usable mask per block is normalised (mean 180, standard deviation 45),
upscaled to the block tile and feathered. Blended as `0.72 + 0.28 × mask` it
adds baked shadows and depth to the radar texture; it does not add colour.

```bash
python3 experimente/weltkarte/3d/build_bree.py --licht
python3 experimente/weltkarte/3d/serve.py --ziel "$HOME/.cache/llb-weltkarte-3d/bree-light" --port 8825
```

Coverage: 129/130 Bree blocks and 1400/1530 Cardolan blocks. The Bree town shows
the effect clearly; rural Cardolan is subtler. The mask is a lighting/detail
layer from the 3D terrain record, not the missing material colour table.

## Deeper terrain records

Each block also has a `0x8041` record with five material indices (for example
719, 2046, 717, 553, 1028). They address the sorted `0x8051` records (6,141 in
region 1). A `0x8051` record carries a 99×99 grid and five surface textures; the
grid reads as a normal/detail map (the first records are stripe/test patterns),
not as a colour map. The five surface IDs in the tail are a common detail set
(`0x4100000c`, `0x41000000`, `0x41000004`, `0x4100001d`, `0x41000015`); the
higher `0x41…` values inside the grid are mostly noise, not texture references.
The colour/material table and the mesh format are still open.

## Bree houses in the world atlas

`build_welt.py` calls `build_bree_houses.py` and writes `haeuser-1.json` directly
to the atlas output directory. It contains 10 fixed placements in blocks
`(119, 117)` and `(119, 118)`, with 53,037 near-view triangles from six client
meshes. `serve_welt.py` serves the file as static JSON. The **Häuser** button
defaults to on and remembers its setting in the browser. The atlas draws an
untextured mesh only when its terrain block has loaded. It shares the terrain
lighting and depth buffer.

The exporter finds the entity IID in the decoded landblock and checks its
physics ID and position before reading the placement quaternion. Two reference
chains:

- `0117775000000005` → `470011F7` → `1F00047D` → `0400044F` →
  `0600083D` (8,483 triangles).
- `0117776000000286` → `4700120B` → `1F000352` → `04000349` →
  `06000737` (3,776 triangles).

The `hkBaseObject` record ends in the mesh ID. The exporter checks vertex
bounds and takes only the first draw group. Positions combine local scale
(`Render_AdjustableScale`), yaw and placement. Horizontal coordinates use the
terrain block origin and divide client distances by 200. Moving the north axis
from Y to Z reverses triangle order, so back-face culling keeps the exterior
faces. No offset is applied to the two reference footprints.

Buildings use their own vertical ratio: `points` carry final world heights at
0.005 per client unit, while the terrain keeps 0.0025. The viewer must use the
Y values as they are and must not multiply them again. Each entry also carries
`base` (lowest Y), `ground`, `roof`, `height`, the rotated `footprint`
(`mitte`, `halb`, `gier`) and `terrace`: the deepest terrain above `base`
inside the footprint. The viewer needs that depth to carve the heightfield so
the slope no longer cuts through the walls.

`check_welt.js` checks the layer, terrain intersections, region changes and
local persistence. It captures ground-level and overhead comparisons under
`~/.cache/llb-weltkarte-3d` (or `LLB_WELT_BILDER`) and measures frame rate from
the same ground-level viewpoint with the layer off and on.

## Bree vegetation in the world atlas

The world build calls `build_bree_trees.py` and exports the named static
vegetation from blocks 116–122 east by 115–121 north. It follows inherited
entity definitions to their visual setup, and uses the recorded position,
quaternion and optional per-axis scale. The atlas places the origin at terrain
scale and uses the same local vertical scale as the houses. It keeps one set of
geometry and one texture array for the Bree sample. Each visible mesh is one
instanced draw, restricted to placements in loaded terrain blocks and the
camera frustum. The **Bäume** toggle starts on and persists locally.

The 56-byte `0x30000112` vertex stage has UVs at byte 24; the 60-byte entity
stage has colour at byte 24 and UVs at byte 28. Image alpha is preserved. The
vegetation shader uses two-sided surfaces and discards alpha below 0.5 only on
textures with samples on both sides of that threshold. Two bark textures
have alpha below 0.5 throughout, so discarding on those materials would erase
the trunks.

The inventory records the albedo alpha fractions and triangle count for
each material slot in each resolved draw group. All 18 two-group meshes in
the tree, bush, shrub and sapling subset have a smaller second group. The
WebGL layer uses the first group; the switching distances are not known.
The geometry probe found no isolated planar two-triangle cards in that
subset, but did find crossed cards in the smaller ground plants. The probe
does not rule out subdivided or connected leaf planes within a larger mesh.

The wider survey can be rerun without changing the preview:

```bash
python3 experimente/weltkarte/3d/build_bree_trees.py --eriador \
  --ziel "$HOME/.cache/llb-weltkarte-3d/vegetation-survey/welt"
```

`eriador-erhebung.json` in the output's parent directory lists each Bree
type/name and its placement count, the per-mesh vegetation evidence, and
three Eriador name-based inventories. The narrower building group excludes
recognisable component heads such as `house_roof` or `wall_tower`, and
retains full-house variants such as `house_row_wall_tudor`. The broad
`structural-name` group includes pieces and props; the door group overlaps
it. These groups measure the observed static entity names and are not an
exhaustive building taxonomy. `Supported` means the mesh's vertex/index
slots and first draw group are readable; it does not verify each material,
animation, door state or placement geometry.

## Object pipeline for every landblock

`build_objekte.py` is the data side of "all trees and buildings in the atlas".
It walks every landblock of the chosen regions, selects each static entity by
the render flags the client stores on it, follows
the visual chain entity → physics `0x47…` → setup `0x1F…` → rig `0x04…` → mesh
`0x06…`, and writes a deduplicated object atlas. `build_welt.py` copies the
prepared package into the served world folder; the viewer streams it block by
block (see *Objects in the world atlas* below).

```bash
# Eriador, all 9.702 landblocks (408 dungeon blocks excluded)
python3 experimente/weltkarte/3d/build_objekte.py --region 1

# one rectangle only (Bree blocks 116–122 × 115–121)
python3 experimente/weltkarte/3d/build_objekte.py --region 1 --bereich 116,122,115,121 \
  --ziel "$HOME/.cache/llb-weltkarte-3d/objekte-bree"

# counts only, no files (the report then carries the census and the inventory)
python3 experimente/weltkarte/3d/build_objekte.py --alle-regionen --nur-messung

# ten named Bree placements and triangle/bounds checks
python3 experimente/weltkarte/3d/build_objekte.py --pruefen "$HOME/.cache/llb-weltkarte-3d/objekte"
```

**Selection (13.12.2026).** The name no longer decides whether an object is
exported; it only documents the find. What decides is the flag set the client
stores on the placement: `Render_Draw = 0`, `Render_NeverAddToScene = 1` and
`Render_IsDepthCarvingMask = 1` keep an object out, read from the physics
record and from the placement's own property set. An Isengard blocker proves
that a valid mesh plus a colour shader is no evidence of visibility; four
helpers (`PatrolPoint`, spawn point, segment node, `LBIOnly`) carry the same
switches. The evidence and the per-block audit are in
`~/.cache/llb-boden-back/entity-klassen/Bericht.md`.

The rollout boundary after the flags is what the report proves per object:
water surfaces (material water shader or `Volume_WaterSurface` +
`Volume_IsLiquid`) and the individually decoded meshes of the report (Orthanc
family, Isengard ring wall, Bree pond), plus everything the name classes
carried before. Effects and the unexplained rest stay out and are counted:
1.291.626 placements of the 1.527.340 candidates. The reasons are in the build
report and in `inventur.tsv`, one line per mesh DID (DID, name, class, taken,
reason, placements, triangles).

**Why the boundary sits at the mesh and not at the class.** Opening the whole
proven classes (masonry and building parts by name) delivers Ferne Auen —
1.656 of 1.683 masonry placements, 865 of 889 building parts, 51 of the 103
blocks that had no object file get one — but it costs 514 MiB of texture
arrays instead of 305, 2,9× triangles at Orthanc (1,5 units), and it crashed
the renderer at a Bree camera in the measurement run. The class build stays
under `~/.cache/llb-weltkarte-3d/objekte-regel-20261213` with its own report;
the delivered package is the mesh boundary. Closing that gap is a load and LOD
task, not a filter question.

Tower components of a monument are
buildings even when the name carries no building word: the four Orthanc tips
(`st_isn_orthanc_top_fang_a`–`d`) stand at the same placement origin as
`st_isn_orthanc_tower_base`, their meshes sit in the same tower family
(`06004F5E`–`06004F6B`) and their entity→physics→setup→rig→mesh chain resolves.
Measured in region 2, block (71,98) and four region-1 blocks: 20 placements.

### Output layout

`<ziel>/manifest.json` carries the format version, class and sub-kind tables,
the name table, the block index, the per-mesh manifest and the material →
texture map. Each `region-<n>/bloecke/<bx>-<by>.json` is one compact block:

```text
{r, bx, by, materialien: [Material-ID…],
 objekte: [[Klasse, IID, Mesh-Index, x, y, z, qx, qy, qz, qw, sx, sy, sz,
            Unterart-Index, Material-Indizes, Name-Index]…]}
```

- `x` east and `z` north are atlas units (`ORIGIN + block * 0.8 + client / 200`),
  `y` is the client height × `0.005`.
- The quaternion is `[x, y, z, w]` in atlas axes (client `(x, y, z)` becomes
  `(x, z, y)`); most placements are yaw-only, the report counts the others.
- The scale is reordered to `[east, up, north] = [sx, sz, sy]`.
- `meshes/<id>-l<n>.bin` holds one LOD stage: 8-byte magic `LLB3DOBJ`, five
  uint32 (version, slots, vertices, indices, reserve), positions `f32×3`, UVs
  `f32×2`, RGBA8 vertex colours and `uint16` indices. Container version is **2**:
  the byte layout is unchanged, the version marks the verified UV channel.
  The per-slot `vertexStart/vertexCount/indexStart/indexCount` and the slot
  materials are in the mesh manifest. UV channel: byte 28 in the 60-byte stage,
  byte 24 in the 56-byte stage and byte 24 in the 32-byte stage. The 32-byte
  stage was checked against the alternative offsets 12/16/20/28: at 24 the U
  range is 0.12…0.88 and V is 0.0…1.0 with no value outside 0..1, while the
  other offsets read tangent/normal data or leave multiples of one unit. The
  exporter reports `uvAnteilAusserhalb`, `uvVerschieden` and `uvBereich` per
  stage and in `bericht.md`; a mesh whose UVs collapse to one pair would be
  reported as `ohneUvDaten` (0 in the current Eriador build). Across Eriador the
  median share of vertices outside 0..1 is 70.8 % (0 %…100 %, 1,054 of 1,777
  meshes with a majority outside).
- `texturen/<texture id>.webp` and the material manifest hold the albedo map,
  source archive, original size and the measured alpha fraction. Plants need
  the alpha test; bark textures with an entirely low alpha channel must not be
  discarded. Building albedos whose DXT3 alpha is uniformly low are written as
  RGB: carrying that non-opacity alpha through WebP made the browser drop the
  colour of those texels and left black specks on roofs and walls. The texture
  folder shrank from 70.3 MB to 63 MB with that change.

`bericht.json` and `bericht.md` record placements, meshes, textures, bytes,
per-block timing and a load-time sample; `pruefung.json` holds the checks.

### LOD

Every draw group of a mesh record is one staged level, in the record's order
(kind 1 = primary geometry, kind 2 = distant/impostor geometry). The stage
manifest lists its triangles, vertex count, bounds, surface area and `detail =
sqrt(area / triangles)` in atlas units. The switch follows the terrain rule:

```text
d = detail × viewHeight / (0.8284 × 1 px)
```

`bericht.json` → `lod` groups the distances per class and transition at
1080 px; the viewer can recompute them from each stage's `detail` and its own
canvas height. A mesh with one group never switches.

## Objects in the world atlas

`build_welt.py` copies the prepared package into `welt/objekte/` and the world
app streams it around the camera. Nothing is loaded wholesale:

- `objekte/pool-<region>.json` — the compact mesh and texture pool: material →
  albedo layer, one entry per mesh with its LOD stages and slot ranges;
- `objekte/r<region>/<by>_<bx>.json` — one object list per landblock;
- `objekte/meshes/<id>-l<n>.bin` — one binary per mesh and LOD stage;
- `objekte/texturen/<texture>.webp` — the albedos, one file per texture.

The viewer fetches a block list only when its terrain block is drawn and lies
within 44 world units (55 blocks) of the camera, with at most eight block
requests in flight. A mesh is fetched when a visible block first references it
(five parallel requests); its albedo layers follow lazily. Blocks outside the
radius are dropped, meshes without a referencing block are released after 12 s.

**Drawing.** The loaded blocks are grouped by mesh. Each visible mesh is one
`drawElementsInstanced` call of its chosen LOD stage, with origin, quaternion
and scale as per-instance attributes. The class ID from the exporter remains
the first value of each placement row and is also used in the mesh pool:

| Class ID | Export class | Switch | Default |
| --- | --- | --- | --- |
| 0 | Gebäude | Gebäude | On |
| 1, 2 | Baum, Pflanze | Bäume | On |
| 3 | Sonstiges | — | Not drawn |
| 4 | Türen und Tore | Türen | Off |
| 5 | Requisiten | Requisiten | On |

Switches apply to geometry and its shadows and persist under
`mql.welt.gebaeude`, `mql.welt.baeume`, `mql.welt.tueren` and
`mql.welt.requisiten`; buildings still read the older `mql.welt.haeuser` value.
The door layer uses the static mesh without playing an animation. It excludes
explicitly open variants (`open` or `opened` in the client filename) listed
in `offeneTuernamen`; those placements remain in the object package.

**Textures.** Two `TEXTURE_2D_ARRAY`s hold the albedos (`SRGB8_ALPHA8`,
mipmapped), split by the class of the mesh that uses them:

| Array | Layer size | Layers | GPU memory |
| --- | --- | --- | --- |
| buildings | 256 px | 611 (610 + white) | 203.7 MiB |
| trees and plants | 128 px | 671 (670 + white) | 55.9 MiB |
| total | | | **259.6 MiB** |

A non-square albedo is tiled into its square layer and each vertex carries the
repeat factor; the shader **divides** the client UV by it, so one copy of the
albedo maps to one UV unit. Multiplying instead doubled the frequency of every
2:1 albedo and made walls look like vertical planks — that was the visible
texturing defect, not a missing UV attribute. The per-slot layer index and the
array (building/plant) travel as vertex attributes, so one draw per stage and
one array lookup stay intact. Only the layers a loaded mesh uses are uploaded.

The 256 px decision comes from a 1:1 comparison at the closest camera distance
(`beweis-uv/nah-128.png` vs `nah-256.png`): timber framing, plaster and shingle
rows are visibly cleaner at 256, while at the ordinary viewing distance the two
are close (edge energy 28.6 vs 25.1 on the same crop). One array for everything
at 256 would cost 427 MiB; splitting by class pays 256 only for the 610 building
albedos and keeps the 670 bark/leaf albedos at 128. A distance-based layer size
is impossible with a fixed-size texture array, so the class split is the
workable form of "higher resolution only where the player looks closely".
Texture data on disk is 118.2 MB for the 1280 albedos after dropping the
non-opacity DXT3 alpha of building albedos.

**Albedo repair and pool format 3.** The old export resized the RGBA DXT3 image
before dropping its shine alpha. Pillow weights colour by alpha, so 337
non-cutout albedos lost their colour: the brown roof band of atlas `41133969`
(v 0.6) went from 66/49/15 to 0/0/0. `build_objekte.py` now converts to RGB
before the resize, and `repair_objektfarben.py` re-exported the 337 files into
`objekte/texturen`.

**Albedo alpha belongs to the shader (pool format 9).** Whether albedo alpha
may cut out is a property of the material's pixel shader, not of the texture's
alpha histogram. Only a shader that binds `Sampler_ColorAndOpacity` reads alpha
as opacity; `ColorAndGloss`/`Color` records carry a gloss or shine mask in the
same channel (measured for the Orthanc shaft `2B0006EB`, the Bree house
`2B000700`/`2B000771` and `2B00078E` in
`~/.cache/llb-boden-back/objekte-befund/materialien.txt`; per shader in
`~/.cache/llb-boden-back/objektfix/shader-tabelle.txt`). `material_texture`
therefore marks a material opaque when its shader does not bind that sampler,
writes the shader DID into the material record, and exports the albedo as RGB
in a separate `-opaque.webp` file only when that changes the pixels — materials
that share a source texture keep their own interpretation. Of 744 materials the
atlas had treated as cutout, 431 keep it (foliage and doors) and 313 become
opaque. `build_welt.py` still measures the texture's alpha share for the
generated tree far cards, because that choice asks which albedo has real holes
and not whether the renderer cuts out.

The current pool/cache version is **9**. The page versions `welt.js`; the
viewer sends the matching `OBJ_PACKAGE_VERSION` with each pool, block, mesh
and texture request, and refuses a pool of another format. Object assets use
`Cache-Control: public, max-age=3600`, so the version also invalidates cached
packages without changing the mesh binary format.

**Vertex tint.** Three dosages were measured on the same Bree houses and the
same radar pixels (top-down, `~/.cache/llb-objektfarbe/2026-12-11`): full
multiplication ΔE 9.5 / 22.8 / 11.5, `mix(tint, 1, 0.5)` 12.8 / 25.2 / 16.5,
tint on the ambient term only 12.1 / 24.6 / 15.5. The brighter variants move
away from the darker radar; full multiplication also keeps the highest edge
energy on two of the three houses. It stays the standard.

**Roof grey against a painted radar.** The client roof is grey: the pitched
faces sample atlas `41133969` at v 0.7–0.9, mean 90/99/90 (original DAT
88–93/97–101/89–91). The radar paints warm brown roofs at the same houses:
60.2/64.3/48.5 (`06000737`), 51.1/39.1/20.8 (`06000F6A`) and 49.8/54.1/41.4
(`0600083D`), ΔE against the roof albedo 14.1 / 27.2 / 19.4. The warm roof
clusters of the Bree-town crop average 73/63/42 (ΔE 18.4) and cover 32.2 %.
This is painted map art, not a seasonal variant: the client ships one Bree
image (`1090552116`), the map has green trees, and three sampled roads and
yards match the client's baked ground within ΔE 2.4–6.7 (a fourth point lies in
shadow or under a tree, ΔE 14.8). Do not invent a warm roof material.

**Evidence images** live in `~/.cache/llb-weltkarte-3d/beweis-uv/`: the same
mesh `0600083D` and a Bree tree at ground level and top-down, each with the
object layer on and off (`haus-bodennah-mit/ohne`, `haus-draufsicht-mit/ohne`,
`baum-bodennah-mit/ohne`, `baum-draufsicht-mit/ohne`), the same frames with a
flat albedo under `ohne-textur/`, and the 128/256 pair `nah-128` / `nah-256`.
`check_welt.js` writes its own pairs (`bree-objekte-bodennah-*`,
`bree-objekte-draufsicht-*`). What lands where on `0600083D`: material
`31005ADA` → texture `41133969` (stone, timber and plank sheet) on the walls,
`31005AD9` → `4113395A` (masonry blocks) on the plinth and chimney, `31005B04` →
`41133C06` (mossy stone-slab coursing) on the roof, `31005B07` → `411347E6`
(window panes, cutout) on the windows. Bree trees use `41008A40` for bark and
`41008A48` for the leaf cutout; the leaf alpha is real and stays RGBA, the bark
alpha is dropped like every other non-cutout albedo.

**LOD and culling.** A stage switch follows the terrain rule with hysteresis
(8 % dead band): `d = detail × canvasHeight / (0.8284 × 1 px)`. One stage is
chosen per mesh from its nearest visible instance, so a mesh is still one
draw. The coarsest stage also culls: a mesh smaller than one pixel at its
distance is skipped. At rest the layer reports zero stage changes per second;
a fresh measurement flight switches up to 54 times in five seconds, a
warmed one 3.

**Placement height.** The exporter writes a placement origin at the building
vertical ratio (0.005 per client unit) while the terrain uses 0.0025. The
viewer halves the origin only (`OBJ_ORIGIN_Y = 0.5`); the mesh's own Y values
already carry the building ratio. Without that correction the objects float
about one world unit above the ground.

**Numbers (Eriador, Bree, 1440 × 1000, Apple M3):** 52,768 objects in 3,462
blocks, 1,809 meshes with 107.3 MB of binaries, 665 textures. In the static
Bree view the layer streams 1,576 blocks, keeps 290 meshes / 30 MB and 113
albedo layers (112 in use), and draws 1,956 instances in 113 draws on top of 55
terrain draws. In the 4.8-unit Bree flight the peak is 101 terrain draws + 153
object draws (2,400 instances, 2.36 M triangles), 59.8 fps, p95 18.1 ms (17.9 ms
with the layer off; before the two-array change 17.4 ms). The 113–153 object draws are the visible client meshes (about 100
building types alone in Bree); the earlier Bree sample had only six house
meshes and 46 tree draws. A fresh page reaches its first frame with terrain and objects
in about 2.0 s (1.25 s terrain only); returning to Bree after a region switch
takes about 15.1 s, the terrain ring plus the larger 256 px layer upload. A
batched multi-mesh draw would be the next step if
the old 160-draw total has to be a hard cap.

Ground-level and top-down screenshots with and without the layer, plus the
same pair in Hobbiton, are written by `check_welt.js` under
`~/.cache/llb-weltkarte-3d`:

```bash
NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/check_welt.js
```

## Shadows and terrain pads (12.12.2026)

The world app draws one directional shadow map for the loaded view, and the
ground under a building footprint is lowered onto the building base.

**Shadow map.** One 2048² depth cascade covers 30 × 30 world units around the
camera target (1.46 cm per texel) from the existing sun direction
`normalize(-0.5, 0.72, -0.48)`. Depth is `DEPTH_COMPONENT24`, sampled with a
3 × 3 PCF kernel, a constant depth bias of 0.0005 (≈3.4 cm along the light) and
a normal offset of 1.5 texels (≈2.2 cm). Buildings and vegetation write into
the map; vegetation is alpha-tested with the same cutout threshold as the colour
pass. The terrain receives shadows but casts none. A second cascade and its
uniforms are prepared (`shadow.count`), but the single cascade was kept: the
measured pass and image pairs did not justify the extra cost.

The depth pass runs only when the map is stale: after the camera target moved
4.5 units, or at most once per second while object blocks still stream. While
the camera rests the pass does not run at all. In the 5-second Bree flight the
map refreshed 2–5 times; a refresh costs 229–301 draws / 6,046–9,856 instances
and 0.2–2.8 ms. Frame p95 was 18.0–18.3 ms with shadows versus 18.0–18.3 ms
without; the differences are within run-to-run noise. The **Schatten** button
toggles the map (`mql.welt.schatten`); all evidence pairs below were taken with
the same camera, once with and once without it.

**Terrain pads.** Every loaded building gets a rotated footprint from its mesh
bounds. Terrain vertices that belong to a triangle under the footprint (plus a
fixed 0.16-unit margin, independent of LOD) are lowered to the building base,
never more than 0.5 units below their original height. Where pads overlap, the
lower base wins, so no wall is cut; the neighbour then stands slightly above
the ground and its stone skirt covers the gap. The skirt is one instanced draw
of a unit rectangle ring with the masonry albedo (`4113395A`), from the base
down to the lowest ground on the footprint perimeter, capped at the same
0.5-unit depth. It is only drawn where the gap exceeds 0.006 units.

Measured in Bree with 566 loaded buildings: 460 footprints were cut before
(worst 0.120 units into the wall), all 460 improved, and the worst residual is
0.000 (float noise) at the sample points. The deepest pad was 0.223 units, the
skirt carried 3,764 instances in one draw. The pads are applied over a few
frames while the object blocks arrive; a sweep per anchor revision catches
nodes that were built before their anchor block loaded. At rest the settled
terrain seam is 6 × 10⁻⁸; the seam metric excludes 17,030 samples that lie on
pad edges, because a terrace step is a deliberate discontinuity. `ankerAus(false)`
turns the pads off at runtime for the before/after pairs.

Limits: the terrain never casts shadows, so a hill does not shade a house; near
shadows are 1.46 cm/texel, not a second high-resolution cascade; a building
whose pad would need more than 0.5 units of depth keeps its cut; and pads are
only applied to `Gebäude` (class 0), never to a door, prop or miscellaneous
object. The ten older Bree houses still carry the separate `haeuser-1.json`
terrace code path, which the atlas no longer uses.

Evidence pairs in `~/.cache/llb-weltkarte-3d/`: `bree-schatten-bodennah-mit/ohne`,
`bree-schatten-abstand8-mit/ohne`, `hang-haus-{1,2,3}-vorher/nachher` (top-down)
and `hang-haus-{1,2,3}-seite-vorher/nachher` (3/4 view). `shadowmap-debug.png`
shows the depth map itself.

## Sample object mesh in the single-area viewer

`build_object.py` extracts one static mesh from `client_mesh.dat` into
`object.bin` and `object.json`; the 3D view loads both and draws the mesh at the
landmark closest to the middle of the map.

```bash
python3 experimente/weltkarte/3d/build_bree.py
python3 experimente/weltkarte/3d/build_object.py
python3 experimente/weltkarte/3d/serve.py
```

The sample is drawn as an untextured shape from its positions and indices,
shaded with computed face normals. It is scaled larger than real size so it can
be seen when zoomed in, placed on the landmark closest to the middle of the map,
and off by default. The toolbar switch **Objekt** shows it; its position and
rotation are proof-only, not the client placement.

Open: the material texture table (`0x0BB8`/`0x0BC3`), the exact attribute order
inside the 56-byte stride, and the mesh-to-entity placement. Until those are
decoded, the prototype shows geometry, not game materials.

### Record layout

A static mesh record has this header: id, flags, material count, the material
DIDs, the material count again, the stage DID, the vertex count, then eight
bytes. The vertices follow at a 56-byte stride. After the vertex block come 16
unknown bytes, then three uint32 (`0`, `1`, index count), then the uint16 index
buffer:

```text
0x00  id
0x04  flags
0x08  material count
0x0C  material DIDs
...   material count again, stage DID, vertex count, 8 bytes
0x24  vertices (count × 56 bytes)
      +16 bytes unknown
      uint32 0, uint32 1, uint32 index count
      index count × uint16
```

Verified examples:

| Mesh | Vertices | Stride | Indices | Index offset |
| --- | ---: | ---: | ---: | ---: |
| `0x06006224` | 1.148 | 56 | 5.754 | `0xFB60` |
| `0x0600000E` | 304 | 56 | 1.128 | `0x42C0` |
| `0x06000009` | 158 | 56 | 630 | `0x22D0` |
| `0x0600001F` | 93 | 56 | 420 | `0x1498` |

Positions are float3 at offset 0; a UV candidate sits at offset 16. The material
chain is `0x0600000E → 0x31000036 → shader 0x2B0006F5 → stage 0x30000037`. The
shader has five input elements (position, normal, texture coordinate, tangent,
binormal), which matches 56 bytes, but the exact order is still open.

The layout validates against geometry, not just plausibility: of 17.606
single-material records with a plausible index header, 3.379 form a closed
surface (every edge shared by exactly two triangles, no degenerate triangle).
`0x06006224` has 1.918 triangles and 91 % shared edges; the four examples above
have 0 degenerate triangles. Multi-material records are not decoded yet: they
carry several material DIDs and use different block sizes.

## Check

With the server running:

```bash
python3 experimente/weltkarte/3d/check_object.py
NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/check.js
NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/check_areas.js
NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/check_atlas.js
```

`check_areas.js` walks the running area servers, skips a target that is not
running, and checks WASD movement and the closer zoom in each 3D view.
`LLB_AREAS="Name|url,…"` overrides the list. `check_atlas.js` checks the three
drop-downs and their navigation on the atlas server (8830).

`check_object.py` re-reads four verified mesh records, checks the index header
and the geometry (no degenerate triangles, most edges shared) and compares the
exported `object.bin` with `object.json`. `check.js` checks coverage, marker
counts, the Bree marker position (0.00 px deviation from the affine projection),
the 2D zoom labels, WebGL, the 3D markers, WASD movement, the closer wheel zoom
(15.1 → 3.6 units), the sample object (default off, canvas changes when it is
shown), markers hidden behind terrain (146 of 244 visible in a grazing view with
3× relief), the orthographic top view (244 visible), the label toggle, console
errors and the phone layout. Screenshots are written to
`~/.cache/llb-weltkarte-3d/check-*.png`.

## Drawn-map check

```bash
python3 experimente/weltkarte/3d/compare_drawn.py
open ~/.cache/llb-weltkarte-3d/compare-drawn-relief.png
```

Crops the georeferenced Bree-land map (268437653) to the prototype frame and
blends it with the relief. Roads, rivers, Bree, Archet and Stadel sit on top of
each other; the image is the visual proof for the frame and the markers.

## Outputs

All under `~/.cache/llb-weltkarte-3d`:

- `height.bin` — Float32 height grid, row-major from north to south, 321×417.
- `terrain.webp` — 2000×2600 radar mosaic.
- `relief.webp` — the same mosaic multiplied by the hillshade.
- `markers.json` — landmarks and quest givers in the frame.
- `object.bin`, `object.json` — one sample object mesh with positions, UVs,
  indices, offsets and bounds.
- `meta.json` — frame, grid, height range, tile and height counts, source paths.
- `viewer.html`, `viewer.css`, `viewer.js` — copied from this folder.

## Local state backup and restore

The generated atlas state lies in `~/.cache` and is not reproducible from the
repository alone. `stand_sichern.py` packs it into one archive with a manifest;
`stand_zurueckspielen.py` checks and restores it.

```bash
python3 experimente/weltkarte/3d/stand_sichern.py
python3 experimente/weltkarte/3d/stand_sichern.py --ziel /Volumes/backup
```

What goes in: the terrain tiles and raw download stands (`llb-terrain`, about
1.3 GB processed plus 6.1 GB raw), the world viewer output (`llb-weltkarte-3d`:
`haeuser-1.json`, `gebiete.json`, `marker-*.json`, `minimap/`, single-area
builds and check images), the baked ground images (`llb-boden-back`), the
house/mesh probes (`llb-haus-probe`) and the three small measurement folders
(`llb-boden-probe`, `llb-adler-probe`, `llb-stream-probe`). Members are stored
relative to `$HOME`, so a restore can target any root.

`manifest.json` next to the archive records the date, source paths, member
paths, file count, payload size, archive size and SHA-256, the stand ids
(terrain version from `public/manifest.json`, navigation hash, house JSON hash,
meta hashes) and a full inventory of every `~/.cache/llb-*` entry with size and
reason. Website release builds, PHP/Twig/browser caches and helper files stay
out; `--ohne-rohstaende` also leaves out the 6.1 GB of downloaded raw tiles.
The manifest marks the viewer bundle (`welt.*`/`viewer.*`, 30 files) as pure
runtime copies from this folder.

```bash
python3 experimente/weltkarte/3d/stand_zurueckspielen.py --probe
python3 experimente/weltkarte/3d/stand_zurueckspielen.py --ziel /tmp/restore-test
python3 experimente/weltkarte/3d/stand_zurueckspielen.py --ohne-laufzeit
```

`--probe` checks the archive hash, the member list against the manifest and the
file/byte counts without writing. A restore refuses on a size or hash deviation
(exit 3) and on a target that already holds data unless `--ueberschreiben` is
given (exit 4); after writing it verifies counts, hashes and the terrain
version. `--ziel /tmp/restore-test` writes `/tmp/restore-test/.cache/...` and
leaves `$HOME` untouched.

Measured on 11.12.2026: 252,765 files, 7.2 GB payload, 7.1 GB archive, 2.5 min;
SHA-256 `f5059344c378cc3c0a58c06b31c894dd34fd7a53c7cab3d06869b9e164a31e78`.
Probe 18 s; full restore into an empty root 1:44 and verified.

Start without a rebuild from the restored state:

```bash
python3 experimente/weltkarte/3d/serve_welt.py
open http://127.0.0.1:8840/
```

It serves the restored `welt/` folder and the processed tiles of the stand named
in `~/.cache/llb-terrain/public/manifest.json`. Block heights still come live
from `client_cell_<region>.dat`, so the installed game client stays required for
terrain geometry.

Regenerate instead of restoring when the client changed (new DAT, height maps or
a new terrain stand version) or when the website's area overview changed. A new
terrain stand needs the terrain export and `build_welt.py`; an overview change
needs `export_welt_navigation.js` and `build_welt.py`; changed marker catalogues
or house meshes need `build_welt.py`. Run `stand_sichern.py` again afterwards;
the manifest's stand ids tell which source state an archive holds.

`build_welt.py` refuses to shrink the marker set. When the giver catalogue in
the main checkout carries no `roles`/`places`, the run builds landmarks only
(2,728 rows instead of 7,549). If a build reaches less than 90 % of the quest
givers already in `welt/`, it leaves the existing `marker-*.json` untouched,
prints the per-region difference and keeps `meta.json` on the files on disk;
`--marker-erzwingen` writes the smaller set on purpose. On 11.12.2026 the
markers came back from `~/.cache/llb-stand/weltkarte-stand-20261211-1916.tar.zst`
that way: 7,549 rows, 4,821 of them quest givers.

## Method and numbers

- Height sample → world z: `raw / 32 − 9`. That relation is measured on 12,556
  entities in 63 Bree blocks: mean absolute residual 2.1, p95 9.1. It is an
  empirical calibration, not a client-documented scale; roofs, bridges and
  wagons explain the tail.
- The height grid is 321×417. One grid cell is 5 world units (0.025 game
  units). The map mesh has 32×32 quads per block, about 267,000 triangles.
- The hillshade uses a north-west light and true slopes. Vertical exaggeration
  affects the 3D silhouette and lighting; the 2D relief keeps the true slope.
- The 3D vertical scale is normalised per area: `verticalScale =
  0.07 × max(frame width, frame height) / height range`, so the full relief
  spans about 14 % of the frame at the default 2×. The measured Bree value is
  0.005 per client unit; `--vertikal` sets a fixed scale instead. Region 4
  heights are much larger in raw units than region 1, which is why the fixed
  Bree scale turned Udûn into walls.
- The excerpt is fully covered: 130/130 radar tiles in the terrain stand
  `070cf04009ac` and 130/130 height maps in the local client.

## What it deliberately does not show

- No textured objects and no scene placement. One static mesh record is shown as
  an untextured proof; there is no decoder for material colour tables, scene
  instances or the original game materials (`client_highres.dat`).
- No shadow casting, no object-vs-object occlusion. Only the terrain hides
  markers; the sample object does not hide markers behind it.
- No separate water surface. Water is the blue in the radar raster; the height
  field is a ground surface.
- No interiors, no caves, no overhangs. The heightfield cannot represent them.
- No time phases. Placements with a content layer (`layer >= 0x10000000`) are
  not a second scene; one client state is shown.
- No second region and no global coordinate system.
- Touch drag orbits the 3D view, but pinch zoom is not implemented yet. The
  browser check covers desktop; the phone layout is checked for overflow only.

## Acceptance checks

1. **Coverage** — `meta.json` reports 130/130 tiles and 130/130 height maps.
2. **Marker congruence** — in the orthographic relief view, landmarks and quest
   givers sit on the same pixels as in the 2D terrain and the georeferenced
   Bree-land map. The projection is the same affine `lon`/`lat` map used by the
   existing prototype (`experimente/weltkarte/prototyp/aufgaben.js`).
3. **Recognition** — Bree's street pattern, the Greenway crossing, Gutfangsee
   and the road to Archet are recognisable without labels; the feature markers
   (Bree, Archet, Gutfangsee, Grünwegkreuzung, Westtor, Altstein-Ruinen,
   Hohe Treppe) carry labels.
4. **No invented content** — only terrain, hillshade and evidenced markers.
5. **Boundary** — local prototype; not part of the live map, no release.

## Limits and open points

- The height map is a ground height field, not the client's landscape mesh. It
  cannot show cliffs with overhangs, caves or true water surfaces.
- Object geometry is decoded only for single-material static records with the
  56-byte stride. Multi-material records, skinned meshes, material colours and
  the mesh-to-entity placement are still open.
- The 3D view is a presentation of the same georeferenced frame, not a new
  source of truth. The drawn game map and the terrain remain the reference for
  names and positions.
- Publishing client-derived imagery remains a rights question; the terrain view
  itself was deliberately not published.

## Edge from live ground to the painted map

The painted radar image stops at the data footprint, while the height mesh
continues. The live ground therefore must not end as a carpet on a flat
plane. `updateRadarBoundary()` builds one RG8 field (513², ~526 KB) at a
region switch: R is the distance from the level-0 tile footprint, G a
deterministic noise for haze. The radar shader samples it per fragment and
blends the uncovered part into lit terrain relief and atmospheric haze; fully
transparent radar fragments leave the canvas untouched. The live pass reads
the same field once per vertex — `paintedAt()` stores it in the fourth normal
byte of the layer VBO (stride 4, attribute 3) — so layers, base grid and
radar fade along one shared boundary. Loading further blocks does not move
that boundary; the delivered radius stays as it was. Measurements, paired
before/after numbers and images: `~/.cache/llb-boden-back/kante/Bericht.md`
and `Paarmessung.md`.
