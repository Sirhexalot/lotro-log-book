# World-map mosaic experiment (Phase 1)

Isolated experiment on branch `experiment/weltkarte`. It does not touch the
live map application, its routes, data, images or release files.

## Goal

Build continuous region mosaics from the own client terrain cache and measure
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

## Limits

- Holes are real missing client terrain, not export errors.
- The combined r3/r4 surface uses one time state per place; it does not show
  before and after battle at the same time.
- No claim of a global coordinate system. Only r3/r4 is a proven shared frame.
- Not part of the live map. No route, menu entry or release integration.
