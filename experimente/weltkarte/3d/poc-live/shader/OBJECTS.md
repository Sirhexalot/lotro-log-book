# Bree objects: client passes and native textures

The test scene uses actual outdoor placements from Bree block `(119,117)` over
the existing client terrain renderer. The house, walls and trees do **not** use
the three initially requested shader records. Their material records lead to
five other shaders. Both stages of each of those five daytime base passes run
in WebGL2; the adapter changes the GLSL interface, supplies the scene/material
inputs and uses the existing terrain shadow map for cast shadows.

## What the three requested records read

Source: `client_general.dat`. The byte-checked GLSL extraction finds 36 VS and
36 PS bodies in **each** record, plus 180 `DXBC` signatures in each. Body
numbers below are zero-based in the GLSL sequence (VS even, PS odd).
`index.json` records every variant's lexical texture-call order, coordinate
operands, named binding slots, constants with byte offsets and sizes, and
literal vectors. The records contain no occurrences of `Sampler_BakedLight`,
`Sampler_BakedShadow` or `Sampler_Environment`. `Sampler_LightProjector` is a
cube texture in these variants, but projects light; it is not an environment
reflection. The old terrain/high-res note conflated sampler names from
different shader records.

| Record | Byte size | Pixel bodies, in texture-call order |
|---|---:|---|
| `2B00078E` | 1,098,537 | 24 × directional/AO (`s2`), colour (`s0`), TS normal (`s1`); 4 × colour, normal; 4 × projector cube, colour, normal (19/29/57/67); 2 × no texture (31/69); 2 × normal only (33/71) |
| `2B00070E` | 1,132,897 | 24 × colour/opacity (`s0`), normal (`s1`), directional/AO (`s2`); 6 × colour/opacity, normal; 4 × colour/opacity, normal, projector cube (19/29/57/67); 2 × colour/opacity only (31/69) |
| `2B0006F5` | 1,089,909 | 30 × colour/opacity, normal; 4 × colour/opacity, normal, projector cube (19/29/57/67); 2 × colour/opacity only (31/69). No directional/AO sampler in the record. |

This is the order in GLSL text, not an assertion about GPU scheduling or
whether a read occurs after a fragment has been discarded. For PS `01`
(`+0xDA603`, `+0xE0C19`, `+0xD7E50`, respectively), let
`n = normalize(2 * (normal.rgb - 0.5))`, `H` be the named hemisphere-light
constant, `A` ambient, `U` the VS's tangent-space up and `V` the accumulated
per-vertex light. Then `ambient = saturate(A + dot(n,U) * H)`.

- `78E/70E`: `out.rgb = mix(2 * albedo.rgb * (ambient * mask.a + V), fogRGB, fog)`.
  The base pass reads the mask's **alpha** for ambient; it does not use its RGB.
  In `78E` PS `09` RGB multiplies the direct diffuse and specular terms.
  Specifically, with tangent-space light `L`, eye/light half-vector `B` and
  mask `M`: `lit = albedo * (ambient*M.a + V + saturate(dot(n,L))*M.rgb*D)`;
  `out.rgb = mix(2*lit + pow(saturate(dot(n,B)), power)*specular*M.rgb, fogRGB, fog)`.
  PS `19` instead multiplies the light-projector colour by albedo, light
  colour, normal-facing attenuation and fog transmission.
- `6F5`: `out.rgb = mix(2 * albedo.rgb * (ambient + V), fogRGB, fog)`.
- `78E` outputs `A.w` as alpha; `70E` and `6F5` discard at
  `alpha <= threshold` and output `albedo.a * A.w` otherwise. All three base
  passes also discard against the clipping-plane result from the VS.
- PS `01` uniform vector order is `fogRGB, A, H` for `78E`, and
  `fogRGB, A, threshold, H` for `70E/6F5`. Each vector occupies 16 bytes.
  The respective literal vectors are `(-0.5, 2, 0, 0)` and `(-1, -0, -0.5, 2)`.
  The VS base pass computes fog `saturate((distance(eye,worldPos)-near)/range)`.
  Its lighting loop accumulates directional terms `saturate(N·L)*colour`
  and point terms `saturate(N·L)*colour/(1+d²*attenuation)` inside each
  light's squared range. Full per-permutation constants are in the index.

## What Bree actually binds

LOD 0 draw slot → instance material → `0x31` material header → `0x30` stage
properties → `0x40` texture chain → highest `0x41` surface in highres.
The exact stage payloads (including properties not used by the base pass),
the top surface IDs, dimensions, format and KTX size are in `szene.json`.
The KTX export keeps the native dimensions and original DXT mip payloads
(through the last mip whose two dimensions are at least four); one wall
normal is native uncompressed RGB8. No resized image enters the client path.

| Placements / material | Actual shader | First colour | Additional colour | Normal |
|---|---|---|---|---|
| Tudor house `…0352` mesh `0600083D`, wall `…0359` mesh `0600152B`: façade/roof `31005ADA` | `2B000771` | `4001824F` 1024×2048 DXT3 | `4001824E` 256×1024 DXT1 | `40018250` 512×1024 DXT1 |
| Same house and wall, flat stone `31005AD9` | `2B000771` | `40018251` 512² DXT3 | `40018274` 512² DXT1 | `40018275` 512² DXT1 |
| House, low stone `31005B04` | `2B000700` | `4001826B` 512² DXT3 | — | `40018270` 512² DXT1 |
| House, window `31005B07` | `2B000700` | `4001836C` 512² DXT3 | — | `40018271` 512² DXT1 |
| Field wall `…0204` mesh `06000EBF`: `31000765` | `2B0006EB` | `4000126A` 1024² DXT3 | — | `4000126B` 1024² RGB8 |
| Four deciduous placements `…0358`, `…036E`, `…04D9`, `…04DE`, trunk `3100057B` | `2B0006EB` | `40000EDE` 512×1024 DXT3 | — | `4001F980` 256×512 DXT1 |
| Same trees, leaves `3100057C` | `2B00073A` | `40000EDF` 1024² DXT3, opacity in A | — | — |
| Two reclaimed birches `…0029`, `…00F7`, mesh `06000BED`, trunk `310006A9` | `2B0006EB` | `40001056` 1024×2048 DXT3 | — | `40017C03` 512×1024 DXT1 |
| Same two birches, leaves `310006AA` | `2B0009B7` | `40001057` 512² DXT3, opacity in A | — | `4001F982` 512² DXT1, `TSNormalAndGloss` |

For **all** rows the selected base pass has **no binding** for BakedLight,
BakedShadow, DirLightMaskAndAmbOcc or Environment. On the house, the extra
`Sampler_ColorAndGloss2` is multiplied into RGB, and is not named a light/AO
map by the shader. For `31005ADA` the mean RGB of that texture is
`222.54/217.42/221.55`; the normal texture's mean is `126.83/126.67/232.77`.
Reversing the bind pictures the normal map as blue paint. The window stage
also refers to `4001826C` at `0BC5` and `0BCA`; it is exported but has **no**
read in that base pass. Its semantic role is unresolved. The mesh material
`31000482` is absent from the house's LOD 0 draw list.

`2B000771` PS `01` reads normal → first colour → second colour, transforms
the tangent-space normal using the named texture-matrix constant, and
multiplies `colour1 * colour2 * vertexTint * (ambient + V)`. `2B000700`
reads colour/gloss → normal and multiplies `colour * vertexTint *
(ambient + V)`. `2B0006EB` reads colour/gloss → normal and has the latter
equation without vertex tint. `2B00073A` reads colour/opacity only,
applies alpha rejection and multiplies by VS lighting; `2B0009B7` adds
the normal/gloss sample and pixel hemisphere term. These base passes double
RGB before distance fog. The 771/700 base passes do not use albedo alpha
as coverage despite the DXT3 alpha. Higher passes can use gloss.

The base VS and PS are ported by changing declarations and built-in names,
not the arithmetic. Vertex normals are from offset 12, the two tangent
vectors immediately after UV. On 8,483 nondegenerate Tudor triangles,
the mean absolute cosine of the first tangent with the UV `u` gradient was
0.960; for the second with the `v` gradient it was 0.937 (cross comparisons
0.178 and 0.173). The adapter supplies the verified mesh placements, the
[Bree scene profile](SCENE.md), identity texture transforms, white diffuse,
one directional light, zero point lights, and a non-clipping plane.
`0x0413` scalars `0.7` and `0.6` are used as the two leaf cutout thresholds;
their upload to the runtime alpha uniform was not observed. Tree sway,
additional light/specular passes, client fixed-function blend/cull state,
projector binding and runtime colour space are not reproduced. The working
shadow is **cast** by the same LOD 0 meshes (leaf alpha tested) into the PoC
depth map and **received by the terrain shader**. It is not a recovered
baked shadow or evidence of dynamic shadow reception in the object material.
This sample does not establish that other Bree materials or the rest of the
client lack baked or environment textures.

## Tree name rule

The original **6,683** count is a prior audit definition. Reapplying the
current `classify()` to the archived placement-name census, and counting
only trees not matched by the old vegetation rule, gives **6,815** across
the same seven regions: 2,400 / 1,396 / 480 / 1,451 / 813 / 0 / 275 for
regions 1/2/3/4/5/6/14. These are name-classification counts, not counts of
meshes verified to render. A separate raw exterior landblock walk found
**56** additional outdoor placements in the Bree 7×7 neighbourhood, of which
**two** are on the three ground blocks in this PoC. Both are multi-trunk
birches in the town block. The test switches those actual instances on and
off; it does not scatter thousands of trees in Bree. The manifest contains
the block IDs, IIDs and entity names so the selection can be checked.

## Size per object set

Bytes transferred if the set is loaded alone, deduplicated within the set.
The house and wall rows share two materials, so those rows do not add up
to the scene payload. JSON, terrain and shader compilation are excluded in
this table. All cases use the same LOD 0 geometry with the original vertex
attributes; the extra birches share one mesh.

| Set | Geometry | Old colour WebP | Client KTX (all sampled channels) |
|---|---:|---:|---:|
| Tudor house | 646,488 | 83,288 | 5,069,024 |
| Two walls | 12,800 | 65,380 | 9,612,664 |
| Four original trees | 116,316 | 9,812 | 2,184,800 |
| Two birches, incremental | 42,184 | 7,878 | 3,670,380 |

## Browser and image evidence

Chromium on Apple M3 / ANGLE Metal, 1440×900 (1440×778 canvas), loopback with
`Cache-Control: no-store`. The three fresh-context trials per mode measure
the first terrain-and-objects frame from navigation, including the static
shadow pass. Driver caches may persist across browser contexts. GPU figures
are the median of three batches of 40 frames, terrain and objects together;
the first-frame shadow pass is not in the steady-state timing. FPS is
animation frames delivered during a separate one-second sample. All modes
use the same 3 ground blocks, camera and placement LOD. A local load is not
a throughput estimate for mobile or the network.

| Mode | Object payload incl. manifest, B | Calculated object texture allocation, B | First image, ms (three trials) | GPU ms at 1.5 / 3 / 8 | FPS |
|---|---:|---:|---|---|---|
| Old 256/128 WebP, simple lighting | 935,868 | ≈1,922,389 | 118.5 / 115.4 / 103.8 | 1.115 / 1.025 / 0.969 | 60.3–60.5 |
| Native colour with the same simple lighting (image control) | 8,162,110 | 7,339,984 | — | — | — |
| Client passes and native KTX | 13,667,850 | 14,243,056 | 106.9 / 119.6 / 110.5 | 1.019 / 0.970 / 0.892 | 60.2–60.3 |
| Client passes with both birches | 17,380,414 | 17,913,048 | 124.2 / 132.0 / 145.8 | 1.172 / 1.051 / 1.000 | 60.3–60.4 |

Texture references and shader sources are in the manifest, with geometry
and textures fetched once per ID; in the browser, decoded resource bytes
for `/paket/objekte/` agree exactly with the object payload counters.
Full page package payloads (terrain and its comparison images included)
were 27,672,714 B old and 40,404,696 B client. With the birches the renderer
submits four more draws and 1,252 more triangles, from 54 draws / 28,285
triangles in either base mode. The texture allocation is derived from the
uploaded mip footprints, not a driver memory query. In this small scene
the most consequential cost difference is **bytes**, about 14.6× in the
object payload, rather than a steady frame-rate change.

- `vergleich-1-5.png`, `vergleich-3.png`, `vergleich-8.png`: same camera and
  same client terrain on both sides. The at-distance render uses the
  provisional Bree fog; `vergleich-8-ohne-nebel.png` also makes the small
  objects visible without it. The old panel reproduces the simple colour
  and tint equation with squared 256/128 WebP at the same placements;
  it does not recreate the full atlas's storage and fog/cascade pipeline.
- `vergleich-wand.png` and `wand-detail-alt-native-client.png`: façade.
  The strip is **old / native albedo with old light / native with client
  light**. The first two share one shader, camera, cutoff and cast-shadow
  setting. Native colour changes 134,969 pixels over 2/255 in at least
  one channel (12.03% of the whole near frame). The crop with the beams
  and plaster (x685–1045, y529–616) has mean neighbouring luma difference
  5.26 old vs 4.51 native-only, and 2.56 with the client pass. This is
  local contrast, **not** a resolution or sharpness score. The façade
  does not show a clear native-only sharpness gain at this camera, despite
  32× more top-level texels in its primary atlas (1024×2048 vs 256²).
  Changes to leaf cutouts are more apparent: small gaps in the crowns
  survive with the native texture. The change to the client pass mainly
  darkens the façade under these lighting inputs. KTX vs WebP also changes
  the filtering/mip and compression path; absent a matched game capture,
  this does not establish which picture is closer to the game.
- `schatten-mit-objekten.png` / `schatten-nur-gelaende.png`: toggling only
  object casters changes 16,832 pixels by more than 2/255 (1.50%). The
  change follows the building, walls and tree crowns on the ground.
- `birken-mit.png` / `birken-ohne.png`: two additional silhouettes and
  their local shadows, 2,758 changed pixels by the same criterion (0.25%),
  with fog disabled on both. The result changes the local view, not the
  overall wooded area in this scene. The remaining 54 in nearby blocks
  are outside this PoC's three ground blocks and are not drawn here.

The browser check passed without page/console errors and with WebGL
`NO_ERROR`. The independent terrain source check still reports 53/53
vertex and 86/86 pixel instructions unchanged.

## Run and inspect

From `experimente/weltkarte/3d/poc-live`:

```sh
python3 ../build_objekte.py --region 1 --bereich 117,120,117,120 \
  --mit-sonstiges --textur-max 256 --ziel "$HOME/.cache/llb-weltkarte-poc-live/objektquelle"
python3 export_objektszene.py
python3 serve_poc.py
NODE_PATH=/opt/homebrew/lib/node_modules node check_objektszene.js
python3 objekt_bildvergleich.py
```

The terrain package is the existing `export_paket.py` output. The comparison
is `/?objekte=vergleich`; `alt`, `native-alt` and `client` are single-panel modes;
`&baeume=1` includes the two additional birch placements. The browser test
uses ANGLE/Metal with S3TC and a 1440×900 viewport. The ground-only modes
remain available at `/`. Raw shader evidence: `~/.cache/llb-weltkarte-poc-live/objektshader-roh/`.
Local measurements and comparison PNGs: `~/.cache/llb-weltkarte-poc-live/objektszene/`.
The October reference stub is uniformly black and no matching game frame
was available; no atlas or radar capture is presented as a game image.
