# Bree terrain detail: normals, shadow and material rotation

The scene still uses the fair-weather profile `1A000000` and the uniform
assumptions in [SCENE.md](SCENE.md). This is a local PoC. No runtime bindings
were captured from the game.

## Normal maps

In `client_general.dat:19000000`, each material has a four-byte ID and a
length-prefixed name followed by a 90-byte tail. Offset `+4` of that tail is
the colour texture reference; `+16` is the rotation float; `+66` is the
normal texture reference (zero when absent). Twelve of the 24 materials
actually drawn across the three Bree blocks reference seven distinct normal
chains. Each referenced record is a kind-2 texture with a list of surface IDs.
The map channels independently corroborate the identification: R/G are
centred near the neutral tangent coordinates, and the blue ranges are
consistent with predominantly positive tangent Z. `2B0009C7` PS `01` reads
R/G from its `Sampler_TSNormal`/`Sampler_TSNormal2` inputs; B and A are not
reinterpreted as extra material parameters.

| Materials | Normal chain | Top mip |
|---|---|---|
| 0, 2 (farmland grass) | `40015179` | `410FE44B`, 512² BGR8 |
| 10 (scalloped cobblestone) | `40001161` | `41009E94`, 512² BGR8 |
| 11–13 (farmland cliff) | `40019DBA` | `4120242E`, 2048² DXT3 |
| 520 (Dunland brown soil) | `40015180` | `410FE687`, 512² DXT5 |
| 674 (broken scalloped cobblestone) | `40018342` | `411345B6`, 512² DXT3 |
| 675 (Bree dirt) | `4001838E` | `411349F1`, 1024² DXT1 |
| 676–678 (Bree cliff) | `40018391` | `4120242D`, 2048² DXT3 |

`export_paket.py` writes the same KTX container as for albedo, with the
stored client mips down to 4×4. DXT payloads are copied, and the two BGR8
chains are byte-swizzled to RGB8, not recompressed. The WebP normal fallback
is lossless and decoded without colour-space conversion; native RGB8 KTX
does not require S3TC. Missing references use the existing flat PoC sampler.
Seven KTX files add 14,680,700 bytes.

The default scene has hemisphere strength zero, and this variant computes
directional lighting from the vertex normal. It therefore does not turn the
cobble normals into per-pixel direct highlights. Normal maps can affect the
slope overlay, and the paired slope diagnosis enables the hemisphere term
explicitly to show the input's effect. Neither the light direction nor the
hemisphere diagnosis is a new finding about the sky record.

## Shadow

The original GLSL PS `01` does not sample a shadow map. In the **same**
`2B0009C7` record the DXBC PS at `0x35AB7` (index 11, zero-based) binds
`Texture_LightShadowDepthTexture` and its sampler at slot 4, and
`Texture_LightShadowSplitMapTexture` and its sampler at slot 5. There are six
`sample_c_lz` instructions against texture 4 and sampler 4. A separate PS
at `0x2C692` (index 5) also compares depth six times but has two cube index
textures at slots 5 and 6. `c_LandscapeShadowColor` and its range occur in
the reflected constants; they do not in themselves evidence an authored
shadow texture. These resource lists do not contain a `DirectionalShadow`
or `AmbientOcclusion` terrain input.

The inspected block data do not establish which shadow permutation the
client used for this view, its transforms/splits/filter state or a
per-block directional/AO map. The `0x8001` layer references are A8 coverage
masks. The suspected `0x8041` surface links resolve to JPEGs (for example
`41132F9F`/`4100EB3E`, format 500), and nearby `0x8051` surface slots include
the same small textures across adjacent patches; neither observation
establishes an AO binding. The region's grayscale `4100000F` is an
overview-shaped image with labels, not evidence of a per-block shadow.

The fallback is a projected depth comparison, the part actually evidenced
in the DXBC shader. The PoC uses one orthographic 1024² terrain depth map and
one filtered hardware compare per fragment; its transform, bias and use on the
directional contribution are PoC choices. Ambient and fog retain their
existing equations. It does not claim the client's splits, filtering,
LandscapeShadow colour path or any baked mask. It rebuilds when the test sun
vector changes. Terrain is the only caster in this page.

## Rotation and instruction fidelity

The two paving materials (10 and 674) both store `300.0` degrees; the
tilled-plants material 20 stores `90.0` and material 21 `0.0`. In PS `01`
there is no rotation slot. The PoC applies the bake's signed rotation matrix
at the sampler boundary, around the existing block-local UV origin, with
independent angles for base and overlay. The sampled tangent XY rotates back
by the transpose before the client's exact unpack. The exact client SRT
origin, mapping to this permutation, and UV binding are unconfirmed.

The arithmetic bodies still compare 53/53 VS and 86/86 PS to the DAT GLSL.
For the runtime variants the differences are explicit input adapters:
rotated sampler coordinates/tangent axes, direct-light visibility and the
existing A8 alpha. Flat passes that already take opacity zero compile the
same PS with that input as a constant, allowing the driver to eliminate
the unused overlay work. The new input adapters are not claimed to be
verbatim client instructions. The default flat pass also specializes its
already-zero hemisphere uniform, so the compiler can skip normal samples
that cannot contribute with those exact inputs. The general and overlay
passes retain the normal samplers.

## Reproduce

From `experimente/weltkarte/3d/poc-live/`, with the existing three-block bake
and radar data available:

```bash
python3 shader/probe_bree_details.py
python3 shader/vergleiche_port.py
python3 export_paket.py --ziel "$HOME/.cache/llb-weltkarte-poc-live/feinheit/paket"
python3 serve_poc.py --paket "$HOME/.cache/llb-weltkarte-poc-live/feinheit/paket"
NODE_PATH=/opt/homebrew/lib/node_modules node check_feinheit.js
```

`feinheit/` holds the comparisons at 1.5/3/8 with the previous yaw/pitch,
the paving close-up and its rotation-off pair, and a slope normal-map
diagnosis. The paired `schatten-und-rotation*` shots keep the camera fixed;
the lower sun there is diagnostic, to expose terrain self-shadow while the
paving is on screen. The shadow is visible on the slope at the upper right;
`beleg-schatten-und-rotation.png` shows matching crops with shadow and rotation
disabled independently. The difference images amplify the pixel deltas for
inspection.

## Measured result

Chromium/ANGLE Metal on Apple M3, 1440 × 900 viewport (1440 × 778 canvas,
DPR 1). `messung.json` holds three runs of 90 **individual render** GPU
queries per pose, before and after the change. Each query begins immediately
before the draw and ends just after it, excluding the gap between frames and
the one-off shadow bake. The table shows the median of the three run means.
The baseline query skips normal downloads and runs the unadapted client
equations with neutral normal textures.

| Camera | Baseline GPU ms/frame | Details GPU ms/frame | Details fps |
|---|---:|---:|---:|
| 1.5 | 1.59 | 1.55 | 123.3 |
| 3 | 1.35 | 1.32 | 121.7 |
| 8 | 1.24 | 1.21 | 123.3 |
| Paving close-up | 3.36 | 3.37 | 122.8 |

All three standard cameras meet 2.4 ms; the extreme close-up is already above
that in the baseline and shows no meaningful new cost. Both runs draw the
same 39 calls and 17,608 triangles. With S3TC the browser loads 41,419,616 B
instead of 26,738,916 B (68 instead of 61 requests). Estimated GPU storage
including the comparison images is 62,749,604 B instead of 47,370,556 B;
terrain assets alone are 41,138,084 B instead of 25,759,036 B. With S3TC
forced off, the raw KTX/WebP path loaded all seven normals with no WebGL
errors (22,732,590 B total).

Water and the paving gloss pass are now bound in their own scene and pass; what
they carry, what they assume and what is still missing is in
[WATER.md](WATER.md). Object light masks and casters remain open. Pixel parity
with the game remains unmeasured.
