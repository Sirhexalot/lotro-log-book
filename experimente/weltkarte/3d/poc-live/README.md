# Live ground renderer — proof of concept

Standalone experiment on branch `experiment/weltkarte`. It answers the question
whether the client ground can be drawn **live** (layers + masks + native DXT
albedo) instead of baking one image per block. The atlas on 8840, `welt.js`,
`check_welt.js`, `build_welt.py` and `serve_welt.py` are not touched.

## Run

```bash
python3 experimente/weltkarte/3d/poc-live/export_paket.py
python3 experimente/weltkarte/3d/poc-live/serve_poc.py      # 127.0.0.1:8850
open http://127.0.0.1:8850/
```

Browser measurement and the comparison images:

```bash
NODE_PATH=/opt/homebrew/lib/node_modules \
  node experimente/weltkarte/3d/poc-live/check_poc.js

# the client shader variant: old live | client shader | bake, plus fps/GPU time
NODE_PATH=/opt/homebrew/lib/node_modules \
  node experimente/weltkarte/3d/poc-live/check_shader.js

# water and gloss: heights, eight images, load/GPU/fps with water on and off
python3 experimente/weltkarte/3d/poc-live/export_paket.py --szene fluss
python3 experimente/weltkarte/3d/poc-live/export_paket.py --szene see
NODE_PATH=/opt/homebrew/lib/node_modules \
  node experimente/weltkarte/3d/poc-live/check_wasser.js
open 'http://127.0.0.1:8850/?wasser=fluss'     # and ?wasser=see, ?glanz=1
```

Night profile and lanterns (see [shader/NIGHT.md](shader/NIGHT.md)). The gate
block is not one of the three default blocks, so its package is exported
separately; the day comparison uses the block of the 29 screenshots:

```bash
python3 experimente/weltkarte/3d/poc-live/export_paket.py --ohne-vergleich \
  --bloecke "118,119;118,117;118,118;117,117" \
  --ziel "$HOME/.cache/llb-weltkarte-poc-live/szene/paket"
python3 experimente/weltkarte/3d/poc-live/serve_poc.py --port 8852 \
  --paket "$HOME/.cache/llb-weltkarte-poc-live/szene/paket"
NODE_PATH=/opt/homebrew/lib/node_modules \
  node experimente/weltkarte/3d/poc-live/check_szene.js
open 'http://127.0.0.1:8852/?nacht=0.86&nah'
open 'http://127.0.0.1:8852/?tag&nah'
```

`?nacht=<0.79|0.8|0.835|0.86>` selects the `0x1A000000` key; `&nah` is the plan
view, `&post` applies the gamma/brightness test, `&ohne-lichter` drops the three
gate lamps, `&atten=<factor>` scales their attenuation (diagnostic).

Everything generated lives under `~/.cache/llb-weltkarte-poc-live/`:
`paket/` (the browser package; `paket/fluss/` and `paket/see/` for the water
scenes), `bilder/` (screenshots), `shader/` (the client shader images and
`messung.json`), `wasser/` (water and gloss images, `messung.json`, the shader
inventory), `messung.json`, `objekt-kosten.json`.

The normal-map, rotation and terrain-shadow experiment is documented in
[shader/DETAILS.md](shader/DETAILS.md), with images and measurements in
`~/.cache/llb-weltkarte-poc-live/feinheit/`. The package sizes and performance
measurements below describe the earlier albedo-only run.

## What it shows

Three Bree blocks, at their real positions:

| Block | by/bx | Content |
| --- | --- | --- |
| Bree town | 117/119 | cobblestone, dirt, grass, cliffs |
| Farmland | 119/117 | fields, mud, farm tracks, cliff |
| Forest | 119/120 | grass, forest floor, outcrops, cliff |

The page draws the terrain twice: a depth prepass of the 33×33 height grid and
one blended pass per material layer. The layer's native A8 mask is the alpha;
its albedo is the client DXT3 mip chain uploaded as KTX.

Two fragment shaders are available and switchable in the header:

- **Client shader** (default) — the client's own terrain GLSL, ported from
  `client_general.dat` record `2B0009C7` (VS block 00, PS block 01). Triplanar
  `|n|⁵` weights, the slope smoothstep between two materials, per-vertex light,
  and the client's 2× pre-fog factor. See `shader/README.md`.
- **Alt** — the earlier simple mixture, `ambient + (1 − ambient)·N·L` with an
  optional static 1024² terrain shadow map and per-layer UV rotation.

Bake and radar are planes on the same heightfield and the same camera, so the
comparison panels differ only in the texture/lighting source.

## Package

`paket/bloecke/<by>_<bx>.json` carries the layer table; heights and the uint16
index buffer are separate little-endian `.bin` files. Masks are native A8
`.bin`; albedo is `.ktx` (DXT1/3/5, the client's own mip chain) plus `.webp`
for browsers without `WEBGL_compressed_texture_s3tc`.

Per block (textures shared between blocks are counted again):

| Block | Textures | KTX | WebP | Masks | Geometry |
| --- | ---: | ---: | ---: | ---: | ---: |
| 117_119 Bree town | 7 | 12.00 MiB | 4.26 MiB | 448 KiB | 40 KiB |
| 119_117 Farmland | 10 | 14.67 MiB | 6.17 MiB | 400 KiB | 40 KiB |
| 119_120 Forest | 7 | 14.67 MiB | 5.17 MiB | 160 KiB | 36 KiB |

The unique package is 15 textures / 23.33 MiB KTX (9.33 MiB WebP), 33 masks /
0.98 MiB and 118 KiB geometry. The per-block sum is 42.43 MiB because six
textures are used by more than one block.

## Measured in Chromium 1440×900, Apple M3

- S3TC present; the client mip chain uploads without `generateMipmap`.
- 61 requests, 26.7 MB decoded (23.3 MiB KTX, 0.98 MiB masks, 1.1 MiB
  bake+radar, JSON), ready after 0.19 s, the first complete frame lands in the same frame
  (0.18 s from page start; both localhost).
- GPU allocation computed from the uploaded levels: 25.8 MiB live, 47.4 MiB
  including the comparison images. The driver does not report this number; it
  is the sum of the uploaded bytes.
- 39 draws / 17.6 k triangles for the three blocks; 45 draws / 29.9 k with the
  comparison panels.
- 60 fps at camera heights 1.5 / 3 / 8 units over Bree (vsync), 164–177 fps
  with the frame limiter off;
  p95 17.0–17.4 ms.
- The same run with the sun off is 60 fps; the shadow map is static (one depth
  pass after load), not a per-frame cascade.

## Fallback without S3TC

With `WEBGL_compressed_texture_s3tc` forced off, the same page loads the WebP
files (12.1 MB instead of 26.7), uploads RGBA with generated mips (118.7 MiB
GPU instead of 25.8) and reaches its first frame in 0.28–0.48 s instead of 0.18 s;
frame rate stays at 59–60 fps. The fallback works, the GPU cost is the problem.

## Honest limits

- The multi-layer material splat is not fully decoded: the readable terrain PS
  blends **two** materials over slope, not the A8 coverage, and it has no
  per-material rotation or mask sampler. The PoC therefore keeps the A8 mask as
  the pass alpha (one bridge line) and gives only the vertical cliff layers a
  second material. Which layer gets which `Render_Mat_Terrain_*` template is an
  open table (see `shader/README.md` section 6).
- The three blocks resolve to the fair-weather `BreelandDefault` sky profile.
  The PoC uses its daylight keys and labels the unverified runtime mapping.
  See [the scene record, assumptions and images](shader/SCENE.md).
- No terrain normal maps are in the package; a flat `(0,0,1)` is bound, so the
  normal stays geometric. The client's `Sampler_TSNormal` source is not exported.
- Water is a **separate scene and page state**, not part of the Bree default:
  `?wasser=fluss` / `?wasser=see` draw the reviewed water extent with the
  client's water program (record `2B0007FD`, blocks 00/01), and the `Glanz`
  switch binds the client's specular variant as an additive pass. Its textures,
  wave simulation and shoreline are **not** in this proof — see
  [shader/WATER.md](shader/WATER.md) for what is ported and what is assumed.
- The forest block `119_120` has a measured 29.9 % coverage gap in the bake
  (radar fallback); live shows the uncovered triangles as background because
  no layer mask claims them. A production renderer needs a defined fallback.
- Only three blocks are loaded. Region-wide streaming, texture eviction and a
  mobile budget are not tested here.
- Client-derived textures, geometry and shader code remain a rights question;
  this proof is local and not part of any release.
