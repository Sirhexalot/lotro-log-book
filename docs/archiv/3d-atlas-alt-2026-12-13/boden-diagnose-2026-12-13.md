# Ground diagnosis — 13 December 2026

Read-only findings from the 3D atlas work. The atlas itself is unchanged and serves `welt.js` 1acd2e95 on 127.0.0.1:8840.

## Client and engine

- Engine: Turbine G3, in-house. No Unreal/Unity middleware in the renderer.
- Install: `~/Applications/Games/Der Herr der Ringe Online`. Files: `lotroclient.exe` 26,535,504 B; `D3D11GraphicsCore.dll` 1,373,456 B; `D3D10GraphicsCore.dll`; `OpenGLGraphicsCore.dll` 3,599,500 B; `NullGraphicsCore.dll`. Qt4, MFC71 and OpenAL32 belong to the UI and audio, not the renderer.
- Strings in `lotroclient.exe`: `c_TriplanarTextureScale` 1x, `c_LandscapeShadowColor` 2x, "Turbine" 17x, "G3" 81x. But "Render_Mat" 0x and "OpacityAlpha" 0x in the executable and in all graphics DLLs: the template names exist only in the DATs.
- Shaders sit in the DATs as readable source: 512 records of family 0x2B, 506 carry GLSL (#version 110), all 512 DXBC (SM4), 456 D3D9 bytecode. Nine records carry the landscape constant set: 2B0009C7, 9CD, 9D1, 9D8, 9DD, A0A, A0B, A1D, A96.

## Terrain shader (read from the GLSL)

- Triplanar weights |n|^5, not |n|^3.
- Overlay mix driven by slope (smoothstep on the upward component), shifted by `c_SnowBlendingEdgeFactor`.
- Per-vertex colour tint, once per repeat via c41.xyz.
- Lighting: clamp(N·L·dirColor + ambient) + vertexColor.
- Slope-based specular: pow(n.y, gloss*10).
- Fog: fog*fogColor + (1-fog)*2*color — the colour is doubled before the fog mix.
- A full-screen pass for gamma, contrast and bloom follows, with runtime values.

## Render material templates and the selector (the key result)

- Record 0x28000002 (26,135 B) holds 388 names, 194 of them `Render_Mat_Terrain_*`: 96 with `_OpacityAlphaTex`, 96 with `_BakedLightTex`, 96 with `_EmissiveGlow`, 72 with `_TSNormalTexSRT`, 48 with `_ColorAndGlossTexSRT`.
- All 194 bind a shader directly. The name key stands in the header entry before the DID; example bytes 48 00 00 00 3f 07 00 2b -> template 0x48, shader 2B00073F. Full list: `~/.cache/llb-boden-back/passbindung/Vorlagen.tsv`.
- None of the 194 points at the nine triplanar landscape shaders.
- `LandscapeMesh` combines the projection with seven runtime feature bits into a selector; a table built in the program translates the selector into a numeric DAT key and hence a shader DID. All 192 projection-related templates match (192 of 192). The two depth-complexity templates are loaded by the diagnostic path via fixed keys. Evidence: `~/.cache/llb-boden-back/engine/Selektor.tsv` (192 rows with file offset, selector, feature bits, name key, shader DID) and `Bericht.md` there.
- Example: overlay XY projection without further features gives selector 0x190 -> key 0x025 -> shader 2B000768 (`Render_Mat_Terrain_Overlay_XYProj_ColorTexSRT_OpacityAlphaTex`).
- Open: which feature bits are active for a concrete Bree draw was not observed.
- The 0x19 material row fields and a hash of the names do not explain the selection in this path (excluded).

## No baked light for terrain

- The nine landscape shaders declare only ColorAndGloss(+2), TSNormal(+2), runtime shadow maps and LightProjector. No BakedLight, no DirLightMaskAndAmbOcc.
- Block and landblock records carry no lightmap; the landblock carries InteriorAmbientLight only. The only per-block masks are A8 coverage masks (Bree: 47 of 49 blocks, 128 to 512 px).
- The client therefore lights its terrain at runtime as well; there is no baked terrain light to sample.

## Sky profiles and light

- Tables 0x11, 0x12, 0x14 to 0x19 carry no light. Daylight sets live in family 0x1A (Bree: 1A000000, 13 time keys), reachable via 0x15 and `Environment_LocalSky`.
- Per profile: fog near/range/colour, directional intensity and colour, ambient scalar 0.20 with colour 226/230/240, hemispheric colour. The hemispheric component contributes nothing because top and bottom are equal in all 13 keys. No shadow or gamma values.
- Open: the fields 15 and 150 are not decoded (sun angle or not), and the region does not select a profile itself.
- The atlas now uses the real values: ambient 0.20, directional 0.55, lit+lit before fog. Grass hue changed by less than 1.6 degrees.

## Ground package

- 7 regions, 52,974 of 52,974 blocks, manifest format 12, 433,071 masks without a single deviation.
- Block = 33x33 heights, layer table, index buffer, base matrix. The base matrix as underlay reduced the forest gap from 28.61 to 4.93 percent.
- Cold start per region 0.7 to 2.3 s to the first image; GPU memory 88 to 387 MiB, of which 301.6 MiB texture arrays.
- Highest resolution is already used: all 749 ground textures have their top mip in the highres archives (1024 and 2048). Masks are never high resolution.

## The rectangular raster

- Not cache, not filtering, not mip, not shadow. Proven cause: the renderer thins the material stack per block differently (rank-based culling); where the remaining layers do not cover, the radar underlay shows through — black rectangles in the coverage image `~/.cache/llb-boden-back/kachelraster/bree-deckung.png`.
- Counter-proof: drawing all layers and switching rank culling off lowers the edge jump from 31.27 to 9.76 of 255; block interior 9.94 to 9.32.
- Two fixes were built and both reverted:

| attempt | edges | image | cost |
| --- | --- | --- | --- |
| 1 full base layer | 33.26 -> 9.76, all 96 pairs covered | flat angular green area at the road | draws 498 -> 1,261 |
| 2 base only in gaps | 11.09 / 28.58 / 17.78 | black rectangle remains, edge angular | draws +8 %, triangles +9.3 %, fps fine |

- Excluded: mip level 0, flat normals, shadows off, the 1024/512 ring in live mode, differing edge texels of the main masks (byte-identical).
- New observation: one edge jumps by 28 levels even with full coverage, so two different ground materials probably meet there. Hypothesis, not proven — it depends on the open selector question.

## Objects

- 224,353 placements, 38,057 trees in 836 meshes, one shared pool (format 8, 4,001 meshes).
- Four bugs fixed: aux geometry read as a LOD step, LOD step never reset, depthmask meshes in the colour pass, object origin halved globally.
- Bree at distance 8: 595,887 instead of 1,163,658 triangles (-49 %); at 16: 487,829 instead of 919,495 (-47 %), each with two to three times as many visible objects. Object foot per region below 0.05 atlas units.

## Meadow and shadows

- Grass material and hue match the client (hue 64.7 to 77.1 degrees against 63.9). The flatness comes from missing local shading and missing vegetation, not from material choice.
- Shadows: one 2048 square map, extent 30, 9-tap PCF at the true texel. The near cascade was rejected because crowns broke into detached quads.

## Open questions

1. Which template a block gets in practice: the selector is proven, the active feature bits per draw are not observed.
2. Are fields 15 and 150 sun angles?
3. Which runtime values apply to gamma, contrast, bloom and the fog range?

## Evidence and cost

- Reports: `~/.cache/llb-boden-back/{passbindung,engine,kachelraster,deckung-fix,deckung-fix2,licht-und-gras,licht-masken,schatten-licht,kante}/{Bericht.md,bericht.md}`.
- OpenRouter month: 74.12 of 100 USD on 13.12.; the Codex 5-hour pool was exhausted, the week 47 %.

## Bundle rule: base grid, layer triangles or nothing (13.12.)

The earlier count "6,137 bundles without a base and without a covering layer" is a statement about the bundle, not about the DAT record. A structural reading of all 6,135 affected records plus 20 normal, 20 empty and the 2 special records finds no header field that separates the groups (`0x8` is always 0, `0xC` always 1,089, the `0x8021` reference is set in both classes). The class follows from two body features:

| class | rule | bundles |
| --- | --- | ---: |
| layer triangles | table with at least one row `faces > 0` and a matching index buffer | 46,839 (2 of them one degenerate triangle only) |
| base only | every table row `faces = 0`, followed by the sentinel `84 00` and a complete 32x32 `u16` material grid (1,024 cells) | 2,412 |
| nothing | neither a table, nor `84 00`, nor a grid | 3,723 |
| | total | 52,974 |

The split is complete and disjoint: 46,839 + 2,412 + 3,723 = 52,974. The two special records `80017574` (116_117) and `80017773` (115_119) are not empty; they are interior records with two tables, the first holding one degenerate triangle.

**Reader fix.** `experimente/weltkarte/3d/build_boden.py`: `layer_tables` (:246) no longer skips a table whose rows all carry `faces = 0` when the sentinel and a complete grid follow; `parse_record` (:285) takes the first table with a non-zero triangle area as geometry (`geometry_table`), else the base table; `Client.block` passes the regional material table for validation. `build_live_boden.py::block_basis` and `build_live_regionen.py` stayed unchanged. `welt.js` needed two lines because a block without a layer row was otherwise never drawn: `loadLiveBlock` keeps the fine 33x33 grid for a basis bundle in the distance, `renderLive` draws layers for such a block when it carries a basis and the fine buffer (without the second line the far part drew 33x33 indices on a 17x17 grid, `GL_INVALID_OPERATION: Vertex buffer is not big enough`).

| quantity | before | after |
| --- | ---: | ---: |
| bundles rebuilt | - | 2,414 (2,412 base grids, 2 second tables) |
| bundles byte-identical | - | 50,560 of 52,974 |
| `ohneSchichten` | 6,135 | 3,723 |
| `ohneBasis` | 6,137 | 3,723 |
| triangles region 1 | 73,542,336 | 73,553,692 (+11,356 = 5,166 + 6,192 - 2 degenerate) |
| bundle bytes | 2,027,175,024 | 2,027,535,024 |
| ground textures | 729 | 729 |

The hash lists cover every bundle (`buendel-vorher.sha256`, `buendel-nachher.sha256`, 52,974 rows each sorted by path); the deviations stand in `buendel-abweichend.txt` and are exactly the target set, 462/569/356/331/663/16/17 per region 1/2/3/4/5/6/14. Mask check: 469 masks compared, 0 deviations, plus 25 masks of the two rebuilt special bundles, 0 deviations. `check_regionen.py`: 52,974 of 52,974 blocks, none missing. `tests/test_boden_leser.py`: 20 tests OK.

Coverage image: the black rectangle right of Bree is gone, 29,966 pixels clearly lighter, 0 clearly darker. Bree edge jump 51.30 / 28.00 / 20.49, identical in both states to the decimal; 32/32/31 pairs below 250 of 255 coverage in both. Performance at distance 8 with objects: 697 to 722 draws (+25), 312,872 to 324,228 triangles (+11,356), 35.60 to 35.34 fps; at 3: 498 to 510 draws, 219,593 to 224,758 triangles; at 1.5: 381 to 393 draws, 165,937 to 171,102 triangles. The pooled fps at 1.5 was distorted by machine load from a second session (minimum frame time identical at 15.6 to 15.7 ms in all six cells); no basis block lies inside the Bree view, the nearest base-grid block is 19 blocks away.

Delivered `welt.js` during that run: `fd09445c39608f00ca3f637e6f651a38ee10eb29fdd15fdc90578a235705c7ed` (294,160 B); `liveboden/manifest.json` `d86d3cf88b5b4053bf2f31cf53d6f933d9d5959dc4dbfed75289a14336d0b2ff`. The working copy at that time was `7c698d6e…`, identical changes plus a foreign line `OBJ_PACKAGE_VERSION = 9` from the object session, which was not delivered because the object package on port 8840 was format 8.

Evidence: `~/.cache/llb-boden-back/buendel-regel/` (rule report, `probe.py`, `leser.py`, `samples.json`, `alle.json`, `nachbarn.json`, `verteilung.json`, `links.json`) and `~/.cache/llb-boden-back/leser-basis/` (fix report, `rebau.py`, before/after hash lists, `vorher/` with the saved originals, `build_boden-aenderung.diff`, `welt-aenderung.diff`).

## Water in Bree: stored as an object, discarded as "Sonstiges" (13.12.)

The pond north-east of Bree in landblock `120_120` has its own water surface in the client. The placement stands in `client_cell_1.dat`, record `80217878`, entity `011787800000003C`, type `7 Physics`, `sc_water_volume_130x130.entity`, physics DID `47000FCB` (setup `1F000DEF`, rig `04000D72`, render mesh `06001394`), local world position `(72.7400; 52.5000; 389.7600)`, render and physics scale 1. The mesh is a horizontal 130 x 130 area with 1,352 triangles (26 x 26 cells), `Z = 0` local, so `Z = 389.76` in the landblock. Three `Entity_Monitors` with the same outline carry `PathMap_IsWater`, `Volume_IsLiquid`, `Volume_WaterDeep` (`78000073`, -20 to -1), `Volume_WaterWading` (`78000074`) and `Volume_WaterSurface` (`78000075`, -0.5 to 0). The geometry is marked `Translucent = 1`, `Render_RenderPhase = 2`. The appearance override `200011B3` / key `10001134` names shader `2B0000A8`; the base material is `3100053C` with `2B0000A9`.

The ground under it is a different record: `80017878` holds the terrain, its 32x32 grid starts at `+0xAD83` and carries material IDs only, no water level and no water flag. At the pond the ground stands at 387.8611, about 1.90 below the mesh. 161 of 166 affected base cells carry material `6 Dirt_Mud_Marsh` (albedo `40000E0F`, layer mask `4100EB45`), 5 carry `2 Ground_Grass_Green_Farmland`; material `123 Dirt_Riverbed_Silty` is named in the record but holds 0 triangles.

`build_objekte.py` reads the placement, classifies it as `Sonstiges` and drops it before the mesh is resolved; the mesh `06001394` is missing from both delivered object packages. The atlas therefore shows the terrain and its radar colour at this spot, with no transparent water pass at all: no pond mesh, no water textures, no refraction, reflection, depth or shoreline term. Landscape water in the `8051` patches is separate (one level per profile, not one per patch: `80517278` carries profile `0x29` at 376.47061 and `0x01` twice on other levels) and is not read by the floor package either. An independent count over the property references finds 1,931 placements with a water monitor and a first colour draw in 30 mesh DIDs; that set overlaps the other evidence sets and is not a complete water count. Open: which DXBC variant ran for the concrete pond, and the complete engine slot and override table.

Evidence: `~/.cache/llb-boden-back/wasser-befund/` (report, `probe_teich.py`, `teich.txt`, `teich-radar.png`, `radar.jpg`, `probe_shader.py`, `shader.txt`, `texturen.jpg`) and `~/.cache/llb-boden-back/entity-klassen/` (block tables of the four checked landblocks).

## Entity classes and the render flag rule (13.12.)

The client type of an entity is readable independently of its name: `EntityDescLoader.decodeEntityDesc` looks the type field up in enum DID `587202705 = 0x23000091` in `client_general.dat` (27 defined types, 9 observed: `2 Decal`, `3 GeneratorPoint`, `6 Weenie`, `7 Physics`, `9 Light`, `16 TeleportDestination`, `19 SegmentNode`, `23 PatrolPoint`, `31 LBIOnly`). Only `7 Physics` currently produces object rows; no entity of the defined type `25 Particle` appears in the read window, which says nothing about particles in the world, because `fx_…` names occur inside type `7`.

Name-based filtering demonstrably hides renderable geometry: the pond in Bree, parts of the Orthanc and ring-wall segments in the surrounding Isengard blocks. Plain mesh existence would in turn add helper objects: a four-times placed blocker owns a valid triangle mesh and a colour shader, yet its physics record switches it off explicitly with `Render_Draw=0` (property `0x244`; further fields read: `Render_NeverAddToScene` `0x1B2`, `Render_IsDepthCarvingMask` `0x1AF`, `Render_RenderPhase` `0x68E`). The rule the data supports is therefore layered: `7 Physics` with a stored placement, a valid indexed triangle set in a plausible `Draw 1` group and a surface pass; negative evidence from an explicit `Render_Draw=0`, `Render_NeverAddToScene=1` or `Render_IsDepthCarvingMask=1`; light, decal, spawn and path nodes never become walls because a proxy mesh hangs on them; an unknown setup, a missing mesh or an uninterpreted shader pass is not proven invisibility.

Measured reach: 51,021 block records from the eight installed cell archives, 3,344,205 entity rows, no read errors (region 15 carries none of these records). 233,202 object rows as of that reading, 1,385,493 dropped by the name filter, 801,599 by type, suffix or missing position, 923,909 by the block dungeon and 2 by the chain filter. 107,638 separate cells with a non-zero mesh DID are not entity rows. In the open world at least one of the three read render properties applied to 93,548 positioned `Physics` rows. After the structural check, **1,283,531 additional placements on 14,940 different mesh DIDs** remain candidates (first `Draw 1` header with a colour or water signature, no excluding render property); 1,138,810 fall into "other / undetermined", and the name groups masonry (115,936), vegetation (344) and `fx_` (26,171) are evaluation groups, not client classes. The number of objects that should actually be drawn, including all water, effect, variant and unexplained cases, cannot be derived from this reading; that figure stays open. Validation covered slot lengths, index-buffer bounds and the first draw header for the world run, and the full triangle check only for 203 examined mesh DIDs.

Evidence: `~/.cache/llb-boden-back/entity-klassen/` (`Bericht.md`, `Typen-und-Zahlen.md`, four block tables, `mesh-belege.json`, `wasser-monitore.json`, `inventar.py`, `belege.py`, `wasser-zaehlen.py`, `tabellen.py`) and `~/.cache/llb-boden-back/export-regel/`.

## The three coverage fixes, all taken back (13.12.)

The two attempts named in the table above are joined by a third. All three reach full coverage at the three measured edges and all three were reverted; the trees and port 8840 serve `1acd2e95c84e09b0c51836932a8eee02206383b393d0acd61bfaefe7a2282b96` again. Numbers from one paired acceptance run each, same Bree camera (region 1, target `(-51.22; 1.0146875; -30.64)`, `lift=1`, `yaw=0.35`, `pitch=0.58`), Chromium/ANGLE Metal, canvas 1440 x 735 at DPR 1, 32 pixel pairs per edge.

| attempt | what it drew | edge jump (120,119)->(120,120) / (119,119)->(120,119) / (118,119)->(118,120) | inner | draws / triangles at 3 | fps at 3 | verdict |
| --- | --- | --- | --- | --- | --- | --- |
| 1 full base layer | the existing material base over the complete 33x33 height grid, gaps filled with the layer of the largest stored triangle area | 8.66 / 10.43 / 10.19 (mean 9.76) | 10.20 / 7.83 / 9.93 (mean 9.32, -2.99 against the 1-step tolerance) | 498 -> 1,261; 219,593 -> 454,817 | 58.20 -> 57.83 | flat angular green area at the road, basis 19 -> 630 draws and 9,522 -> 163,840 triangles |
| 2 base only in gaps | the selected layer triangles rasterised into 64x64 per block, packed masks read bilinearly, remaining transparency `∏(1-α)` | 11.09 / 28.58 / 17.78 (mean 19.15) | 14.10 / 11.75 / 13.03 (pooled 12.88 against 12.30) | 498 -> 538 (+8.03 %); 219,593 -> 240,127 (+9.35 %) | 57.82 -> 58.18 | second edge fails at 28.58, black rectangle remains, 95 -> 6 pairs below 250 coverage |
| 3 base cells by drawn coverage | `cells[cell] >= 250` replaced by a per-cell test whether a loaded, drawn layer carries both triangles opaquely and has not yet faded | 10.96 / 10.46 / 11.56 | 9.89 (-2.53) / 7.45 (-2.59) / 9.13 (-5.35) | 498 -> 1,034 (+107.63 %); 219,593 -> 340,083 (+54.87 %) | 59.02 -> 58.54 | draws and triangles over budget, inner changed too far, flat angular green areas at distance 3, black rectangle `80017574` still visible |

At distance 1.5 attempt 1 went 381 -> 913 draws and 165,937 -> 331,207 triangles (60.01 -> 59.63 fps), attempt 2 381 -> 409 draws and 165,937 -> 180,327 triangles (+8.67 %, 60.00 -> 59.99 fps), attempt 3 381 -> 773 draws and 165,937 -> 257,229 triangles. Candidate hashes: attempt 1 `6af6cfcf892db336f59f649ba5f1fcf22ead540e14d927c5053bd6e36147a042`, attempt 2 `6c1ee850c45826e0129c3c02ea87a4653a3a07652b6ca31cf2232ea50c2064dc`, attempt 3 `3fadd7f075cbabd9ec061093f4b592020b497cd74c5794f7c45b9f97d13fa7f3`. In all three runs `git status --short --branch` was identical before and after; nothing was committed or pushed.

Common reading of the three: closing the holes in the coverage image does not make the colour right, and the smallest of the three still adds about 8 % of the draws. The open selector question (which template a block really gets) stays the blocker for a data-side solution.

Evidence: `~/.cache/llb-boden-back/{deckung-fix,deckung-fix2,basisregel}/{Bericht.md,bericht.md}` with `messwerte.json`, `profile.csv`, `bildrate.json`, `welt-kandidat.diff`, `sha256.txt`, `fahrt.json` and the images of each run.

## Cache state after the consolidation (13.12.)

Deleted after an explicit check (no open file handle via `lsof`; for the stage folders also no report of 13.12. that refers to them). Their reports, the JSON below 5 MB and the images those reports link are archived under `~/.cache/llb-backup/aufraeumen-2026-12-13/berichte/`:

| what | files | size |
| --- | ---: | ---: |
| three world copies of the stopped coverage run (`objektfix/welt-probe`, `welt-nachher`, `welt-vorher`) | 334,524 | 14,986.2 MB |
| `kachelraster/probe.HJW77D` (world copy of that run) | 111,504 | 5,016.4 MB |
| 14 stage folders from 11./12.12. (`gebiet`, `regionen`, `regionen-smoke`, `stufe9` to `stufe13`, `v1-ausgeliefert`, `v2` to `v4`, `probe10a`, `bruchtal-welt-Mx1cx4`) | 5,531 | 1,630.6 MB |
| 20 old world and object states under `~/.cache/llb-weltkarte-3d` | 232,726 | 5,735.3 MB |
| `serve-8840.log`, `objektfix/serve-884*.log`, `objektfix/__pycache__` | 5 | 238.2 MB |

27.61 GB of file size were removed, the file system reports 7.31 GB free (used 418,218,864 kB before, 410,551,484 kB after). The difference is APFS block sharing: the world copies hold cloned blocks of the ground package that stays in `~/.cache/llb-weltkarte-3d/welt`, so only their changed files cost space. `serve-8840.log` is deleted but its 220 MB stay allocated to the running `serve_welt.py` (PID 2875, fds 1 and 2) until that server restarts.

Kept: `~/.cache/llb-weltkarte-3d/{welt,objekte,objekte-flag-20261213}`, every `Bericht.md`, `bericht.md`, `Messung.md`, every JSON below 5 MB and every image those reports link, `kachelraster/{Bericht.md,bree-deckung.png,profile.csv}`, `objektfix/{bilder,vorher}`, and the stage folders with a report of 13.12. (`basisregel`, `kante`, `licht-und-gras`, `leser-basis`, `buendel-regel`, `wasser-befund`, `entity-klassen`, `deckung-fix`, `deckung-fix2` and the others). Protocol: `~/.cache/llb-backup/aufraeumen-2026-12-13/deleted.json`; the archived stage reports lie in `~/.cache/llb-backup/aufraeumen-2026-12-13/berichte/`.

`meshes` did not exist under `~/.cache/llb-weltkarte-3d` (the meshes lie inside `objekte/`); nothing was removed there.

## Afternoon run: reader basis, entity classes, class candidate (13.12.)

Numbers read in the later runs of the same day. Where a section above already names a state, these lines repeat it in short form and add the measured values.

### Reader basis

- `experimente/weltkarte/3d/build_boden.py` `c56a2c13…`, 2,414 bundles rebuilt, 50,560 byte-identical.
- `ohneSchichten` / `ohneBasis` 6,135 / 6,137 -> 3,723; 469 masks compared, 0 deviations.
- `tests/test_boden_leser.py`: 20 tests green.
- Coverage: 29,966 pixels clearly lighter, 0 clearly darker.
- Delivered `welt.js` `fd09445c…`, `liveboden/manifest.json` `d86d3cf8…`.
- The frame rate under foreign load cannot be read as a decrease; the minimum frame time was the same in all cells.

### Entity classes and the flag rule

- The name filter is wrong; `Render_Draw=0` excludes blocker bodies.
- Missing under the name filter were Orthanc parts, 24 of 36 ring-wall placements and the water mesh `06001394`.
- 14,940 mesh DIDs carry 1,283,531 candidate placements.

### Class candidate

- Inventory TSV: 19,194 DIDs, 8,900 taken, 10,294 excluded; the 8,900 are the class candidate's accepted mesh DIDs.
- 7,620 is a file count, not a pool count: mesh binary files in the build folder, one file per LOD stage (`~/.cache/llb-weltkarte-3d/objekte-flag-20261213/meshes`, 7,620 `.bin` for 4,194 pool meshes).
- Ferne Auen: 51 of 103 blocks with a file, 3,614 of 8,525 placements, 0 of 71 blocker bodies in the pool.
- Bree: the 27 buildings unchanged.
- **Open:** 4,623 of the 4,911 missing IIDs lie in blocks that already have an object file, so the 52 block list covers only 288 of them.

### Goals

- The main goal stays the ground.
- The object work serves the second goal: all trees and buildings.

Evidence: `~/.cache/llb-boden-back/export-regel/` (`Bericht.md`, `inventur.tsv`, `ferne-auen.json`, `ferne-auen-luecke.tsv`, `restpaare.json`, `vergleich-pools.json`) and `~/.cache/llb-weltkarte-3d/objekte-regel-20261213/` (`bericht.json`, `inventur.tsv`). No commit; the working tree is unchanged by this entry.
