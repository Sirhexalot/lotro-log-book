# Atlas state — 13 December 2026

Verified state of the 3D atlas on branch `experiment/weltkarte`: the ground
reader, the light, the appearance of water and the second house colour, the decal
export, the stand delivered on port 8840, and what is still open. Every number
below is taken from the reports under `~/.cache/llb-boden-back/` named in each
section; nothing was measured again for this page. The investigation behind it is
in [`boden-diagnose-2026-12-13.md`](boden-diagnose-2026-12-13.md), the object
rebuild in [`objekte-umbau.md`](objekte-umbau.md), the scene values in
[`scene-calibration.md`](scene-calibration.md) and the shader question in
[`shader-und-highres.md`](shader-und-highres.md).

The experimental code lives under `experimente/weltkarte/3d/` and is not part of
the published website; it reads the locally installed client and writes only to
`~/.cache`.

## Ground reader: the bundle rule and the base grid

A ground bundle is one of three classes, and the split is complete and disjoint
over all 52,974 blocks:

| class | rule | bundles |
| --- | --- | ---: |
| layer triangles | at least one table row with `faces > 0` and a matching index buffer | 46,839 |
| base only | every row `faces = 0`, then the sentinel `84 00` and a complete 32x32 `u16` material grid | 2,412 |
| nothing | neither a table, nor `84 00`, nor a grid | 3,723 |

The reader used to discard a bundle whose table only had `faces = 0`, which lost
the base grid of 2,412 blocks; two special records carry a degenerate first table
and their second table is the geometry. `experimente/weltkarte/3d/build_boden.py`
now takes the first table with a non-zero triangle area as geometry, else the base
table, and accepts a base table when the sentinel and a complete grid follow.

| quantity | before | after |
| --- | ---: | ---: |
| bundles rebuilt | — | 2,414 (2,412 base grids, 2 second tables) |
| bundles byte-identical | — | 50,560 of 52,974 |
| `ohneSchichten` / `ohneBasis` | 6,135 / 6,137 | 3,723 / 3,723 |
| triangles region 1 | 73,542,336 | 73,553,692 (+11,356) |
| ground textures | 729 | 729 |

Coverage image: the black rectangle right of Bree is gone, 29,966 pixels clearly
lighter, 0 clearly darker; 469 masks compared, 0 deviations. `welt.js` needed two
lines so that a base-only bundle is drawn at all in the distance. Evidence:
`~/.cache/llb-boden-back/{buendel-regel,leser-basis}/{Bericht.md,bericht.md}`.

## Light

- The nine landscape shaders declare `ColorAndGloss`, `TSNormal`, runtime shadow
  maps and `LightProjector`. **No** baked light, no `DirLightMaskAndAmbOcc`: the
  client lights its terrain at runtime as well, so there is no baked terrain light
  to sample.
- Daylight sets live in family `0x1A` (Bree `1A000000`, 13 time keys), reachable
  via `0x15` and `Environment_LocalSky`: fog near/range/colour, directional
  intensity and colour, ambient scalar 0.20 with colour 226/230/240. The
  hemispheric component contributes nothing, because top and bottom are equal in all
  13 keys. No shadow or gamma values are stored.
- The atlas uses the real values: ambient 0.20, directional 0.55, lit before fog.
  Grass hue changed by less than 1.6 degrees and matches the client (64.7 to 77.1
  degrees against 63.9).
- Shadows: one 2048 square map, extent 30, 9-tap PCF at the true texel; the near
  cascade was rejected because crowns broke into detached quads.

Evidence: `~/.cache/llb-boden-back/{licht-und-gras,licht-masken,schatten-licht}/`.
The two profile fields the light report left open are the sun angles in the next
section.

## Sun angle: interpreted, reference frame open

The two unnamed fields of a `0x1A` profile are two `f32` **angles in degrees**
that fix the direction light of the profile, constant per profile (per region, not
per time of day).

- Field 1 runs over a full turn (−45 to 320 degrees), field 2 over half a turn
  (0 to 158 degrees). Structurally field 1 is an azimuth, field 2 a polar angle
  with `height = field 2 − 90`.
- Bree `1A000000` reads 15 / 150: azimuth 15 degrees east of north, 60 degrees
  above the horizon. Rohan `1A0001B4` reads 50 / 158: 68 degrees. Moria
  `1A0000A8` reads 0 / 10: 80 degrees below the horizon, which fits the cave.
- 877 of 891 readable profiles keep both angles over every time key; 14 switch
  them in steps (Moria, the dim and dawnless profiles).

**Open:** the exact reference frame. The conversion of the two angles into the
world vector happens in the client executable and is not readable from the DATs, so
which degree value is north and whether the height is exactly `field 2 − 90` stays
unproven. The image counter-check gives `≤ 38` degrees for a measured shadow
against 60 from the profile; a later implementation that took the fields over
unchanged would shorten the Bree shadow to about 0.45 of its length. Evidence:
`~/.cache/llb-boden-back/sonnenwinkel/Bericht.md`.

## Water: appearance, evidence and limits

The pond north-east of Bree is a placed object, not a terrain flag: landblock
`120_120`, entity `011787800000003C`, `sc_water_volume_130x130.entity`, mesh
`06001394`, a 130 x 130 area with 1,352 triangles at `Z = 389.76`. The ground
below stands at 387.8611, about 1.90 lower.

- The export now writes three untextured water materials with their stored flat
  colour. The pond material `3100053C` carries `0x07d5` = RGB(98,126,156).
- Delivered pond: mid-blue **120/136/150**, **0 % white** (before 248/248/247,
  92 % white); overhead view 118/134/147, 0 % white.
- The other two water materials (`31006748`, `310099AF`) carry **white** in the
  client record and stay white; the export invents no colour.

**Limits:** there is no transparent water pass. No refraction, reflection, depth or
shoreline term, no foam; the DXBC programmes that use `DepthStencilTexture`,
`FoamTexture`, `c_WaterShorelineMaxDepth` and `c_WaterFogMinDepth` were read but
not observed on the concrete pond. Landscape water in the `8051` patches is
separate: one level per profile (a patch can carry several), not per patch, and the
ground package does not read it. Evidence:
`~/.cache/llb-boden-back/{wasser-befund,ausliefern}/`.

## Second house colour: numbers

The Bree Tudor house binds `2B000771` for facade and roof and `2B000700` for base
and windows; `2B00078E`, `2B00070E` and `2B0006F5` belong to other houses. The
shader multiplies `ColorAndGloss2 × ColorAndGloss × vertex colour`; the second
texture was missing completely.

| quantity | value |
| --- | --- |
| materials with a second colour | 38 |
| different textures | 18, together 227,180 B WebP |
| pool | format 11, own 256² array, 19 layers, 6,640,981 B (6.33 MiB) |
| GPU textures per scene | 305.4 to 311.7 MiB |
| vertex | 52 to 64 B, +19.3 % for the loaded stages of one view |

At the image, factor 1.0 is the standard: 39.8 % of the wall pixels change, the
mean falls 6.9 %, the roof blue/red ratio moves from 0.92 to 0.99 against 0.98 in
the game image. Factor 0.5 is ineffective (0.0 % changed pixels: only the white
mask field is sampled), 2.0 is visibly wrong (a blue band across the wall,
contrast 109 to 80).

**Open:** the UV parameter `03EC` is an offset, not a scale. At scale 1.0 a
vertical offset of about +0.3 correlates 0.693 with the albedo; 0.5 as a multiplier
is excluded. What is missing is a look at register `c12`/`c13` of `2B000771` VS 00.
Normals and resolution are separate posts: normals cost at least 126 MB GPU plus
tangents (24 B per vertex), the resolution cap sits at 512 in the export and 256 in
the pool. Evidence: `~/.cache/llb-boden-back/hausmaterial/{Bericht.md,umsetzung.md}`.

## Decal export

Decals are type-2 entities; the client type is read, never the name. The exporter
now carries `Dekal` as its last class (index 8, so stored object rows keep their
mesh indices) and follows the chain `0x47` physics → `0x31` pass → `0x2B` shader →
`0x30` parameter stage → `0x40` texture group.

| quantity | value |
| --- | ---: |
| decals written | 7,272 in 647 block files |
| without a texture / duplicate IID | 0 / none |
| without `ortho` on the placement | 703 (9.7 %, mostly light and stain decals) |
| regions exported | 1, 2, 14 (all outside dungeons) |

Written per row: `iid`, `name`, `position`, `quaternion`, `ortho`, `vorlage`,
`pass`, `shader`, `textur`, `grund`. Not stored, because not on the placement:
receiver flags, `DecalVolume_DepthBias`, the UV axes and the six clip planes, and
the `0.008 × normal` depth offset. The receiver, clip, UV and depth rules are
proven (`dekals/regeln.md`); the renderer pass is deliberately not built, because
the GPU depth/blend state and the per-mesh filters are still open. Evidence:
`~/.cache/llb-boden-back/dekals/{Bericht.md,regeln.md,export.md}`.

## The stand on port 8840

`~/.cache/llb-boden-back/ausliefern/Bericht.md` records the switch:

| point | result |
| --- | --- |
| stand | `~/.cache/llb-welt-neu`, 112,738 files, 5.00 GB |
| object pool | format 11, 4,194 meshes, 1,432 materials, 1,374 albedos |
| second colour | 18 textures for 38 materials |
| water | 3 untextured materials with flat colour, pond mid-blue |
| objects per region | identical to the old stand, 235,714 placements over 13,110 blocks |
| GPU per scene | +8.0 to +12.9 MiB, of which +6.3 MiB second colour |
| image difference | Bree town 5.89 % of pixels, pond 2.1 to 3.3 %, forest and Isengard 0.3 % |
| eagle flight | minimum 1,507 units above the terrain at a 1.5 limit |
| 8840 | switched, answers 200, format 11 |
| rollback | `~/.cache/llb-weltkarte-3d/welt` unchanged, hashes equal before and after |

The higher block counts per region are additional empty block files (decal and
helper rows); they do not change the object count. The stand was built with
`cp -Rc` (own inodes, no hardlink trap), so the old stand stays a valid way back.

## The tiled raster is still open

The right-angled patches in the live ground come from the renderer thinning the
material stack per block differently (rank-based culling): where the remaining
layers do not cover, the radar underlay shows through. The counter-proof of
drawing all layers and switching rank culling off lowers the edge jump at three
measured edges from 31.27 to 9.76 of 255, the block interior from 9.94 to 9.32.

Three fixes were built and all reverted:

| attempt | edges | cost at distance 3 | verdict |
| --- | --- | --- | --- |
| 1 full base layer | 8.66 / 10.43 / 10.19 | draws 498 → 1,261, triangles 219,593 → 454,817 | flat angular green area at the road |
| 2 base only in gaps | 11.09 / 28.58 / 17.78 | +8.03 % draws, +9.35 % triangles | black rectangle remains |
| 3 base cells by drawn coverage | 10.96 / 10.46 / 11.56 | +107.63 % draws, +54.87 % triangles | black rectangle still visible, inner changed too far |

Excluded: mip level 0, flat normals, shadows off, the 1024/512 bake ring, radar,
depth. One edge still jumps 28 levels with full coverage, so two different ground
materials probably meet there. The blocker stays the open selector question: which
template a block gets in practice. Evidence:
`~/.cache/llb-boden-back/{kachelraster,deckung-fix,deckung-fix2,basisregel}/`.

## Vegetation rules and the two gaps

The client has one material gate, `AllowProceduralContent`, and it is checked per
grown candidate in the **32x32 base material grid**, not in the visible A8 masks:
material value `00` rejects the candidate, `01` passes this one test. In the
Eriador table 968 of 1,098 rows are `01` and 130 are `00`. Names are no
blocklist: 8 of 99 `Road_` rows and 83 of 361 `Cliff_` rows carry `00`.

The 17x17 scene grid (`289` dwords at `+0xCDC`) decides which scene a support
point evaluates: bits 0–7 are the terrain group, bits 8–14 the variant. A proven
empty scene record means no candidate from that support point. For 75 of the 103
grass sources the slope test is `0.766 ≤ normal.z ≤ 1` (40 degrees) and
`dot(n_i,n_j) ≥ 0.9848` (10 degrees); the other 28 skip that face test.

**The two gaps:**

1. The `00/00` pair in the Bree town block (71 of 289 cells) has no explicit
   variant row and stays on a runtime fallback that is not reconstructed.
2. The runtime candidate itself is not reproducible offline: the seed and the
   placement transformation, the concrete atlas shader/alpha test of the draw and
   the collision shape of the frill killers are not fully proven. The rebuild was
   therefore stopped before any code change.

Evidence: `~/.cache/llb-boden-back/{bewuchs-regel,bewuchs-umbau,frills}/`.

## Queue

1. **Block template selector** — observe which feature bits a concrete Bree draw
   uses; it blocks every data-side coverage fix. 192 of 192 projection templates
   match the selector table.
2. **Tiled raster** — keep a covering base layer stable across near and middle
   distance in `welt.js`, computed from the effective stack; estimated half to one
   day plus the same image probe.
3. **Water pass** — decide whether to build the transparent pass and the pond mesh
   from the proven material chain; the DXBC shoreline and foam path is read but not
   observed.
4. **Second colour UV offset** — read `2B000771` VS 00 registers `c12`/`c13` to
   decide offset versus scale; then the roof band can go.
5. **Normals, then resolution** — separate posts behind the second colour, with
   the costs named above.
6. **Decal renderer** — the receiver, clip, UV and depth rules are proven; the
   renderer pass is a separate step with the GPU depth/blend state still open.
7. **Vegetation** — close the two gaps, then a deterministic export with the same
   density and only a smaller radius.
8. **Sun angle** — read the executable conversion before the two angles go into
   the renderer.
9. **Repository** — the `3d/` folder and its tests are not committed yet; the
   reader and decal tests run against it and skip when it is absent.
