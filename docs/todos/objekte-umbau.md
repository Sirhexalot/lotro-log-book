# Object overhaul: every tree and building, instancing, LOD, load time

Status 13.12.2026. Work in `experimente/weltkarte/3d` on branch
`experiment/weltkarte`; nothing committed or published. The full measurement
record with images is outside the repository:
`~/.cache/llb-objekte/umbau/bericht.md` and `…/umbau/bilder/`.

## What this paper answers

The object layer of the atlas drew 224,353 placements, but 52–138 draws and
919,495–2.4 M triangles per view, and its LOD was decided per **mesh**: the
nearest instance in view forced every instance of that mesh to the near stage.
Visibility hung on the detail value of the last stage, which is not monotonic
for 61 meshes, and most trees ended before the fog. This paper records the
rebuild that fixed those three things and the loading on top.

## Changes

| Piece | Change |
|---|---|
| LOD | per instance: instances are collected per (mesh, stage); the 8 % hysteresis lives on the row. One instanced draw per visible (mesh, stage). |
| Visibility | own limit per mesh from its **widest** stage × `OBJ_VIS_TAIL` (1.15, triangles 0.87 px), capped at `OBJ_FAR + BLOCK`; per-row dead band `OBJ_VIS_MARGIN` (1.04). |
| Object pixel budget | `OBJ_PIXEL_ERROR = 1.5` px (terrain stays 1 px). One constant; 1.35 px is measured too. |
| Tree far forms | 729 generated crossed cards (4 triangles) with the tree's own crown material and vertex tint, appended where the client chain ends before the fog; UV rectangle from the slot's own vertices. Bark-only trees (90) and all plants get none. |
| Loading | stage 0 first, further stages and their textures on demand; while a stage is in flight the nearest loaded stage is drawn, so no hole. |
| Pool | one `objekte/pool.json` (format 8) with `regionen` block lists; pool, meshes and texture arrays survive a region switch. |
| Bug | a released mesh left its batch pointing at the old (emptied) mesh, so reloaded meshes were counted but not drawn; the batch now follows the current mesh. |

The seven regional pool files were byte-identical apart from `region` and
`bloecke`; that was verified over every key before the shared pool was built.

## Measurements (Bree camera, 1440×900, live ground)

| Distance | Instances | Draws | Triangles before | Triangles after |
|---:|---:|---:|---:|---:|
| 1.5 | 1,994 | 218 | 1,636,311 | 1,294,887 (−21 %) |
| 3 | 2,898 | 247 | 1,830,996 | 1,276,916 (−30 %) |
| 8 | 2,986 | 214 | 1,163,658 | 595,887 (−49 %) |
| 16 | 4,142 | 209 | 919,495 | 487,829 (−47 %) |

Per region the object layer now starts in 1.5–2.3 s and is complete in 4.9–9.6 s,
with 8.9–47 MB fetched (pool 1.03 MB, once). Region 6: 2.3 s / 5.9 s / 8.9 MB.
The texture arrays stay at 301.6 MiB, so total object GPU memory is 317–387 MiB.
A region switch fetches nothing again (one pool load, mesh/stage/texture
counters unchanged on the way back).

## Decisions and their reasons

- **1.5 px object budget.** Per-instance LOD alone cannot cut the foreground,
  which is legitimate near detail. At 1.0 px the same views cost 1.16 M / 0.92 M
  triangles again; at 1.35 px they cost 700 k / 625 k with slightly crisper
  roofs. 1.5 px was chosen for the clear saving; the constant is the knob.
- **Cards instead of extending 3D stages.** 429 of 836 tree meshes have one
  stage; drawing their near mesh to the fog would multiply the triangle count
  by area. The card is the client's own crown texture and tint on two quads.
- **No cards for plants.** Their visible far forms are grass fields and hedges
  seen from above; a vertical card would be wrong and a flat one invented. The
  large grass-field meshes remain the biggest single post at distance 16
  (region 1: 428 k triangles).
- **No client far-form reuse.** The Mallorn far groups (12 untextured
  triangles, material `31000482`) are trunk stumps, not crowns; they stay in
  `aux` as before.

## Open points

- Texture LOD is untouched (301.6 MiB texture arrays); it only pays off with
  smaller arrays, not with later uploads — see
  [`shader-und-highres.md`](shader-und-highres.md).
- Foot-minus-ground is under 0.05 for at least one house and one tree in every
  region, but terraced areas (Haradwaith, Minas Tirith, old-story maps) show
  0.1–0.6 difference at the placement centre — a placement topic, unchanged
  by this rebuild.
- Region 14's object blocks (by 86–167) and its live-ground blocks (by 200–245)
  overlap in only 93 blocks, so the region check uses separate house and tree
  blocks there.
- The shadow pass groups per (mesh, stage) now; it was not measured on its own.
