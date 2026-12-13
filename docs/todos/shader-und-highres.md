# Shaders and the high-resolution textures

Status 12.12.2026. Read-only investigation on branch `experiment/weltkarte`. This
paper plus one index line in `docs/todos/README.md` are the only repository
changes; `welt.js`, `check_welt.js`, `build_welt.py`, `serve_welt.py`, the PoC
scripts and every data build stayed untouched. Probe
scripts: `~/.cache/llb-shader-probe/` (`probe_highres.py`, `probe_refs.py`,
`probe_chains.py`, `probe_shader.py`, `probe_shader2.py`, `probe_dxbc.py`,
`probe_rdef.py`, `probe_landscape.py`). Every number below comes from those
scripts against `~/Applications/Games/Der Herr der Ringe Online`; record IDs are
given so each claim can be re-run.

The question this paper answers: can the atlas draw the client's ground **and**
lighting instead of a bake, is `client_highres.dat` a better source than what we
use, and are the client's shaders readable enough to copy them?

**The short answer.** Our export already uses the high-resolution levels — the
highres archives hold exactly the largest mip of each texture, and the reader
picks it up today. And the shaders are readable at source level: the client
carries its own generated GLSL (`#version 110`) next to D3D9 bytecode and
D3D11 DXBC in the same records. The terrain shader's math is therefore not a
guess to calibrate but a text to port.

---

## 1. What the live PoC shows — and what it does not

Three Bree blocks (117/119 town, 119/117 farmland, 119/120 forest) are drawn
three times from the same camera and the same heightfield: live from client
data, bake, radar. Measured in Chromium 1440×900 on an M3
(`~/.cache/llb-weltkarte-poc-live/`, documented in
`experimente/weltkarte/3d/poc-live/KONZEPT.md`).

| | Radar | Bake v3/v4 | Live PoC |
| --- | --- | --- | --- |
| Source | client radar image, 200 px per block | layer masks + albedo, 1024 px per block | layers, masks, native DXT albedo |
| Sharpness | 200 px per 0.8-unit block: a paving stone is a handful of painted pixels | 1024 px per block, then **deliberately blurred**: `unit_mip` picks 16 px (u 0.3), 32 px (u 0.15) or 64 px (u 0.1) | the client's own mip chain, 1024²/2048² top level |
| Colour | painted map art (warm brown roofs, green trees) | pulled toward the radar's low frequency, therefore greener and brighter than the client albedo | the albedo as authored |
| Lighting | none, it is a picture | none, the hillshade is a separate 2D mode | `N·L` + ambient 0.42, optional static 1024² shadow map |
| Cost | 128/256 px tiles, ~11–14 KiB per block | ~94–842 KiB per block | 23.3 MiB for three blocks (15 textures), 0.98 MiB masks, 118 KiB geometry, 25.8 MiB GPU, 39 draws, 17.6 k triangles, 60 fps |
| Where it breaks | near view | near view | data gaps, objects, water |

So the PoC proves three things and only three:

1. the ground can be assembled in the browser from the client's own layers,
   masks and DXT textures, at 60 fps in an ordinary view;
2. the UV formula measured from the bake is correct for planar layers — road,
   crossing and square land in the same place in all three panels;
3. the data gaps are real and visible: the forest block has 29.9 % area without
   any layer alpha. The bake hides that with radar; live shows background there.

What is missing against the game, in the order a player notices it:

- **Lighting is invented.** Sun direction is the atlas's, ambient is 0.42, and
  the shader works in sRGB space. The client's real numbers and its real math
  were not used (section 3 shows what they are).
- **The baked light and shadow masks are unused.** Object shaders sample
  `Sampler_BakedLight`, `Sampler_BakedShadow` and `Sampler_DirLightMaskAndAmbOcc`;
  the PoC samples none of them, so objects and ground do not sit in the same
  light.
- **Objects are coarser than the client.** The atlas packs building albedos into
  a 256² array and plants into 128²; the client files are 1024² (one is 2048²).
  That is a format decision of the atlas, not a limit of the data (section 2).
- **Water is bound but not complete.** The PoC now draws the reviewed water
  extent with the client's own program (record `2B0007FD`, blocks 00/01) and an
  additive gloss pass on the ground (blocks 28/29 of `2B0009C7`). Missing: the
  four water textures, the wave compute simulation, the shoreline terms, the
  water mesh, and the material-name → pass table. Measured, ported and assumed
  parts: `experimente/weltkarte/3d/poc-live/shader/WATER.md`.
- **Clipped and mis-stacked layer edges.** Coplanar layers need a depth offset;
  a few triangle edges still show a seam.

---

## 2. `client_highres.dat`: what it is, and whether we already use it

### Size and content

| Archive | Size | Entries | Content |
| --- | ---: | ---: | --- |
| `client_highres.dat` | 4,287,627,264 B (4.09 GB) | 15,456 | 15,451 surface records + 5 records `0xFF…` (manifest/hash, 12–156 B) |
| `client_highres_aux_1.datx` | 4.09 GB | 14,589 | 14,586 surfaces |
| `client_highres_aux_2.datx` | 4.09 GB | 40,570 | 40,567 surfaces |
| `client_highres_aux_3.datx` | 878 MiB | 8,307 | 8,305 surfaces |
| `client_surface.dat` | 4.09 GB | 441,074 | 441,069 surfaces |
| `client_surface_aux_1.datx` | 4.09 GB | 542,279 | 542,276 surfaces |
| `client_surface_aux_2.datx` | 2.76 GB | 366,496 | 366,493 surfaces |

The highres files contain **only surfaces**, no other record family. The DIDs of
surface and highres do not overlap at all (the 5 shared DIDs are the `0xFF`
manifests), so this is not a second, parallel texture library: it is the **top
mip level** of the same chains.

A texture is referenced by a `0x40xxxxxx` record in `client_general.dat`
(kind 2, then the mip list, then 8 bytes with `0f 00 00 00`). Example
`0x40000E0F` (`Dirt_Brown_A`):

```
41007B9F  highres   1024x1024 DXT1   512 KiB   <- top level
41007BA0  surface    512x512  DXT1   128 KiB
41007BA1  surface    256x256  DXT1    32 KiB
…          surface        …    …          …
41007BA7  surface      4x4    DXT1     8 B
```

The level stored in a highres archive is one mip **larger** than the level
beneath it, i.e. four times the pixels. `0x4001838F` is the extreme:
2048×2048 DXT3 in `highres_aux_2`, then 1024×1024 in `surface`.

### How much of the library is high-resolution

- `client_general.dat` holds **81,356** texture records of this kind. **78,923
  (97.0 %)** have their top mip in one of the four highres archives
  (highres 15,450 / aux_1 14,601 / aux_2 40,567 / aux_3 8,305). The rest tops
  out in a surface archive and has no high-resolution variant installed.
- Edge sizes of the 15,451 surfaces in `client_highres.dat`: 2048 → 48,
  1024 → 777, 512 → 846, 256 → 386, 128 → 129, 64 → 19, 32 → 2, 16 → 2.
  Format split: DXT1 1,187, DXT5 471, raw BGRA 170, raw BGR 266, DXT3 115.

### The ground (all four material tables of the client)

`0x19000000` Eriador (1,098 materials), `0x19000001` (1,236), `0x19000002` (620),
`0x19000007` (1,422) — 4,376 entries, **749 unique ground texture records**:

| Top level | Level beneath (surface-only) | Textures | Formats |
| --- | --- | ---: | --- |
| 1024² | 512² | 613 | DXT3 440, DXT1 140, DXT5 33 |
| 2048² | 1024² | 39 | DXT3 38, DXT1 1 |
| 512² | 256² | 84 | DXT3 70, DXT1 13, DXT5 1 |
| 256² | 128² | 8 | DXT3 7, raw 1 |
| 16² / 64² | 8² / 32² | 2 | raw |

**All 749 have their top mip in a highres archive.** In bytes: the top levels
sum to 502.1 MiB, the level beneath them to 125.7 MiB — the top levels carry
about 376 MiB more than the base level would need.

Named examples (record: top archive → base level):

| Material (Eriador table) | Record | Top | Base |
| --- | --- | --- | --- |
| `Bottom_Layer_Grass_Farmland` | `40015178` | 1024² DXT3, highres | 512², surface |
| `Ground_Grass_Green_Yellow` | `40001109` | 1024² DXT1, highres | 512², surface |
| `Dirt_Brown_A` / `Dirt_Mud_Marsh` / `Dirt_Mud_Dark` | `40000E0F` | 1024² DXT1, highres | 512², surface |
| `Road_Cobblestone_Dwarf` | `4000115B` | 1024² DXT5, highres | 512², surface |
| `Cover_Eregion_Grass_Green` | `40017272` | 1024² DXT3, highres_aux_1 | 512², surface |
| (one 2048² example) | `4001E69D` | 2048², highres_aux_2 | 1024², surface_aux_1 |
| `Cover_Eredluin_Snow_A` | `40000CB3` | 1024² DXT3, highres | 512², surface |

Masks (`0x41xxxxxx`, A8, format code 28) are **not** in the highres files: they
live in `surface_aux_2` and stay at 128²/256²/512². The A8 layer alpha is
therefore never "high-resolution", which is consistent with its job — it only
moves a layer edge inside a block.

### Objects

The built object package uses 1,318 albedo textures. Native edge: **2048 → 50,
1024 → 878, 512 → 305, 256 → 62, 128 → 9, 64 → 11, 32 → 2, 4 → 1**. 1,315 of
1,318 come from a highres archive. The atlas downsamples all of them to 256²
(buildings) and 128² (plants) by design.

### Verdict on "do we already use the best source?"

**Yes.** `source()` in `build_boden.py` / `build_live_boden.py` / `build_objekte.py`
searches every texture archive for each mip DID. Because the DIDs are disjoint,
the archive order (`surface` first for ground, `highres` first for objects) makes
no difference: the largest level simply only exists in the highres file and is
found there. The delivered packages confirm it — the live ground package's top
textures are 1024²/2048², and the PoC's own tables show `stufen: 9/10`
(starting at 1024/2048).

What is left on the table is therefore **not** a source question:

- the **bake** throws resolution away on purpose (1024 px per block, then a
  16/32/64-px blur chosen by material scale);
- the **object atlas** throws it away on purpose (256²/128² arrays).

Both are decisions we can change; neither needs a new export from the client.

---

## 3. The shaders: where they are, in which format, and whether they are usable

### Inventory (`client_general.dat`, record family `0x2B`)

**512 shader records**, `0x2B000000` … `0x2B0001FF`. One record holds a family of
permutations of the same shader; the big ones are 1.1–1.5 MB. Each record can
carry up to three representations of the same program side by side:

| Representation | Where | Count (client-wide) | Readability |
| --- | --- | --- | --- |
| **Generated GLSL source**, `#version 110`, `attribute`/`gl_TexCoord`/`texture2D` | 506 of 512 records | **14,156 blocks** (VS+PS) | **plain text**, one block per permutation, with a uniform name table (`c_WorldSpaceEyeOrigin`, `c_TriplanarTextureScale`, … and byte offsets) directly in front of each block |
| **D3D11 DXBC**, SM4.0 (`vs_4_0`/`ps_4_0`), RDEF/ISGN/OSGN/SHDR/STAT | all 512 records | **34,184 containers** (17,092 VS + 17,092 PS) | valid containers, verifiable signatures, constant-buffer layout, creator string `Microsoft (R) HLSL Shader Compiler 9.27.952.3022`; stored checksum does **not** match (engine-assembled), so a tool must not reject them on that |
| **D3D9 bytecode**, SM1.1/2.0/3.0 with `CTAB` constant tables | 456 records carry CTAB | 13,910 vs/ps_2_0 pairs, 54 vs/ps_1_1, 14 vs/ps_3_0 | valid token streams, constant names readable, disassembly possible |

No HLSL source is in the client (`float4`, `cbuffer`, `Texture2D`, `technique`:
0 hits). The GLSL is the engine's own translation of that HLSL and is what makes
the shaders effectively open.

The DX11 path is real and installed: the game folder contains
`D3D10GraphicsCore.dll`, `D3D11GraphicsCore.dll`, `OpenGLGraphicsCore.dll` and
`d3dcompiler_47.dll`. Family `0x2D` adds three **compute shaders** (DXBC), e.g.
`0x2D000000` = HDAO post-process with `g_txDepth`, `cbHDAO`, and
`0x2D000002` = water simulation with `cbWaterSim`.

### Which shader is the ground?

Nine records carry the landscape constant set:
`2B0009C7`, `2B0009CD`, `2B0009D1`, `2B0009D8`, `2B0009DD`, `2B000A0A`,
`2B000A0B`, `2B000A1D`, `2B000A96` (1.24–1.46 MB each). `2B0009C7` alone holds
72 `vs_2_0`/`ps_2_0` pairs and 90 `vs_4_0`/`ps_4_0` pairs (180 DXBC containers),
i.e. 162 vertex and 162 pixel programs in one record.

Their constants are unambiguous landscape terms: `c_ContiguousWorldBlockOffset`
(the origin of the block grid), `c_TriplanarTextureScale`,
`c_SnowBlendingEdgeFactor`, `c_SnowBlendingOpacity`,
`c_LandscapeShadowColor` and `c_LandscapeShadowColorRange` (the terrain shadow
colour), plus the
global lighting set (`c_AmbientLight`, `c_HemisphericAmbientLight`,
`c_DirLightX_*`, `c_PointLightX_*`, `c_Light0_*` with attenuation, fog near/range/
colour, `c_ShadowMapQuality`, `c_LightProjectorMatrix`,
`c_WorldSpaceClippingPlane0`). Their samplers are exactly the terrain set:
`Sampler_ColorAndGloss`, `Sampler_ColorAndGloss2`, `Sampler_TSNormal`,
`Sampler_TSNormal2`, plus the shadow maps and `Sampler_LightProjector`.

### The technique table

`client_general.dat` record `0x28000002` (26,135 B) holds 388 readable name
strings, 114 of them `Render_*` material templates and 53 of those
`Render_Mat_Terrain_*`. That is the missing "which shader for which surface"
table, at least by name:

```
Render_Mat_Terrain_XYProj_ColorTexSRT
Render_Mat_Terrain_XYProj_ColorAndGlossTexSRT_TSNormalTexSRT
Render_Mat_Terrain_XYProj_ColorAndOpacityTexSRT_BakedLightTex_EmissiveGlow
Render_Mat_Terrain_Overlay_XYProj_ColorTexSRT_OpacityAlphaTex      (9 overlay names)
…                                            XZProj …   YZProj …
Render_DistantLandscapeMaterialTemplate(_NormalMapped)
Render_LandscapeNormalGenMaterialTemplate
Render_TerrainFakeSpecularEnvMapTexture
```

Three things follow from these names, and they matter for the PoC:

1. terrain comes in **projection variants** XY/XZ/YZ — exactly the triplanar
   split the PoC approximates for cliffs;
2. terrain is a **single-layer or a two-layer (overlay) template** — 9 overlay
   names, and **all 9 carry `_OpacityAlphaTex`**: the client's overlay material
   reads an opacity texture. That is exactly the PoC's "mask as alpha"
   construction, so the approach is the client's own, not an invention. Which
   texture is bound to that slot for a given block layer is not traced yet;
   the PS reads the mix factor from the slope as well (see below), so both a
   slope-driven overlay and an opacity-driven overlay exist;
3. optional `BakedLightTex`, `EmissiveGlow` and a fake-specular environment
   texture exist per template.

Which 0x20 "pass" record references which 0x2B shader can be enumerated
(`0x200031DD` → `2B0009CD` + stage `0x300091AE`, and so on); the mapping from
material name to pass is a table lookup we have not decoded yet — it is the last
missing link, not a fundamental one.

### What the terrain shader actually does (read from the GLSL)

From `2B0009C7`, block at `0x1197fe` (single-layer PS) and the snow/overlay
variant. Reproduced verbatim, with the meaning added:

- **Triplanar weights**: the PS squares the normal twice and multiplies once
  more, so the weights are |n_x|⁵, |n_y|⁵, |n_z|⁵, normalised — the dominant axis
  dominates sharply. Cliffs are handled by the shader, not by cutting them out
  of the layer stack.
- **Per layer**: three projections sampled at three UVs, blended by those
  weights; normal maps come from `Sampler_TSNormal(2)`, gloss from the colour
  map's alpha.
- **Layer mix**: `mix(base, overlay, f)`, where `f` is the *up component of the
  world normal* clamped, scaled by a constant and put through `x² · (3 − 2x)` —
  a smoothstep. The overlay is therefore slope-driven (rock on steep faces,
  grass on flats), and `c_SnowBlendingEdgeFactor` shifts that threshold. In the
  VS a further term adds `c41.xyz` once per repeat, weighted by the upward
  component, into the vertex colour — the client's per-vertex tint term (the
  `c_SnowBlending*` names live in the PS constant block, so the snow tint is
  vertex-side).
- **Lighting**: `clamp(N·L · dirColor + ambient, 0, 1) + vertexColor`, then
  multiplied with albedo. `vertexColor` is where the per-vertex light loop in
  the VS writes its accumulated directional and point lights (arrays at
  `ARRAYBASE_16`/`24`, squared-distance attenuation, `N·L` clamped).
- **Specular is slope-based**: `pow(clamp(n.y), gloss·10)`, then smoothstepped
  and scaled by the specular strength. There is no half-vector for terrain;
  upward-facing glossy surfaces (wet cobbles, roofs) get the sheen. The
  `TerrainFakeSpecularEnvMapTexture` variant adds a `textureCube` reflection.
- **Fog and the gamma quirk**: the PS writes
  `out = fogFactor·fogColor + (1 − fogFactor)·2·color` — the colour is **doubled**
  before the fog mix. That 2× is not a bug in the translation: the same `2.0`
  sits in the constant vector `(-0.5, 2.0, -2.0, 3.0)` used for normal expansion
  and the smoothstep, and the client's post-process shader carries
  `c_FrameBufferGammaBrightnessOffsetAmount`,
  `c_FrameBufferGammaContrastOffsetAmount`,
  `c_FrameBufferGammaGammaOffsetAmount` and `c_FrameBufferBloomRGBAmount` — a
  full-screen brightness/contrast/gamma/bloom stage with **runtime** values.
- **Alpha**: output alpha is a constant (`ps_c5.w`); the terrain shader does not
  write layer coverage into alpha. The blend state is fixed-function and comes
  from engine code, not from the shader.

### What is *not* in the data

The shaders define the math; the scene parameters are set at runtime and are not
stored in the DATs: sun direction and colour at a given time of day, ambient and
hemispheric ambient values, fog near/range/colour per zone, the framebuffer
gamma/brightness values, shadow-map setup, which named material a given layer
gets, and the pass order. Those must be measured from the running client
(screenshot with known camera and time) or taken from the zone/light records
(`0x0F00000x` region settings reference per-region tables `0x11`, `0x12` and
`0x14`–`0x19`; that is the next thing to decode).

For objects the shaders are equally readable (`2B00078E` colour,
`2B00070E` colour-and-opacity, `2B0006F5` with 504 bodies), and their sampler
list names exactly what the PoC lacks: `Sampler_BakedLight`,
`Sampler_BakedShadow`, `Sampler_DirLightMaskAndAmbOcc`,
`Sampler_ColorAndOpacity`, `Sampler_TSNormal`, `Sampler_Environment`.

---

## 4. Three ways forward

Cost figures are estimates for one developer, not measurements.

### A — Take the shaders over (recommended)

Port the client's terrain and object GLSL to WebGL2 GLSL ES 3.00
(`attribute`→`in`, `gl_TexCoord`→explicit varyings, `texture2D`→`texture`,
constant uniforms → UBO/uniform array). Use the client's own constant and
sampler names so every uniform is traceable. Then calibrate the runtime values
(sun, ambient, fog, gamma) against client screenshots at known times.

- **Effort**: terrain VS+PS port and uniforms 2–4 days; layer/pass wiring from
  the `Render_Mat_Terrain_*` names 2–3 days; light/fog/gamma calibration 3–5
  days; objects with baked light/shadow masks 3–4 days; water (2B0007FD) 3–5
  days. Total roughly 2–3 weeks on top of the streaming work already costed in
  the PoC concept.
- **Risk**: runtime constants are not in the DAT (medium); the material-name →
  pass table is not decoded yet (medium, but bounded); rights (unchanged from
  today's situation, still a decision for publication, not for the prototype).
- **What a player sees**: ground and objects in the client's own light — the
  same smoothstep layer edges, triplanar cliffs, per-vertex lamps, distance fog,
  gloss on cobbles and roofs, and baked light/shadow masks that make objects sit
  on the ground instead of floating.

### B — Rebuild and calibrate

Write a shader from the same standard model (splat, N·L, ambient + sun + fog)
and tune it against screenshots without reading the client's source.

- **Effort**: 1–2 weeks of iteration.
- **Risk**: high. The 2× pre-fog factor, the smoothstep layer edge, the |n|³
  triplanar weights and the per-vertex light accumulation are exactly the parts
  a from-scratch model gets "almost" right; without them the image stays
  plausible but not equal, and every zone adds new tuning.
- **What a player sees**: close, and visibly "not the game" in the transitions
  (layer edges, cliff faces, fog colour).

### C — Stay with bake and radar

Keep the current atlas images, no shader work.

- **Effort**: zero.
- **Risk**: the near view stays what it is. The bake is 1024 px per block and
  blurred by design; radar is 200 px and is painted art, not material. Objects
  stay at 256²/128². None of this can be repaired by more baking.
- **What a player sees**: a beautiful painted map at distance and a soft,
  stylised ground up close — the same as today, and no way to fix the trees.

### How large is the chance to reconstruct the real ground shader from DXBC?

**Large, and the GLSL makes it larger than DXBC alone would.** The split is:

| Piece | In the data? | Confidence |
| --- | --- | --- |
| Terrain VS+PS math (layers, triplanar, normals, specular, per-vertex lights, fog, snow) | yes, as GLSL source and as SM4 DXBC and as SM2 asm | **95 %** |
| Which samplers and constants, with names and byte offsets | yes (`#define` tables, RDEF cbuffers, CTAB) | **95 %** |
| Which material template a layer uses | names yes (`Render_Mat_Terrain_*`), name→pass table not yet decoded | **70 %** today, high after decoding |
| Sun/ambient/fog/gamma **values** | no, runtime | low from data, high from screenshots |
| Fixed-function blend state and pass order | no, engine code | medium |
| Object lighting with baked masks | yes, shader + mask textures | **90 %** |

A DXBC decompiler (or simply the GLSL that is already there) yields readable
pseudo-HLSL, which is exactly what a port needs. What no decompiler gives is the
scene: the numbers the engine feeds the uniforms. That is the calibration part,
and it is bounded: one clear day, one known sun position, one screenshot pair
per zone type is enough to fit it, because the formulas themselves are fixed.

---

## 5. Recommendation

**Take path A, staged, and start with the terrain shader we can already read.**

1. **Read, don't guess.** Port `2B0009C7` (single-layer) and an overlay variant
   to WebGL2, with the client's uniform names. Replace the PoC's `N·L` +
   ambient 0.42 by the client's terms: ambient + hemispheric ambient,
   directional light, per-vertex lights from `gl_FrontColor`, fog with the 2×
   factor, the slope smoothstep and the opacity-driven overlay.
2. **Use the material names as the contract.** All nine overlay templates carry
   `_OpacityAlphaTex`: an overlay layer reads an opacity texture, which is the
   PoC's model. Decode the name → pass table and bind the block's A8 mask there,
   then the last doubt about the blend model is gone.
3. **Add the baked masks.** `Sampler_BakedLight`, `Sampler_BakedShadow` and
   `Sampler_DirLightMaskAndAmbOcc` are the client's own precomputed light; they
   are cheap textures and fix the "objects float" impression.
4. **Calibrate what the data cannot tell.** Sun, ambient, fog and gamma from
   client screenshots at a fixed time of day; then freeze them per zone.
5. **Then water, then native object textures** (the resolution is already in the
   files; only the atlas's 256/128 arrays throw it away). Water and the gloss
   pass have been started this way: `shader/WATER.md` in the PoC documents the
   ported shader, the evidenced extent and the values that are still assumed.

Path B remains the fallback if the port stalls; path C is the honest default
only as long as we do not want the near view. Doing nothing but baking more
cannot fix trees, layer edges or light, because the bake has no shader.

Two things to decide outside this paper: the rights question for publishing
client-derived shader code and textures (same class of question as the terrain
images already withheld), and the streaming budget for native textures (already
costed in `docs/todos/` and the PoC concept).

---

## 6. What a player sees (one paragraph)

Im 3D-Prototyp siehst du über Bree denselben Boden wie im Spiel: Pflastersteine
mit Fugen, Feldwege, Gras und Felsen, und wo zwei Materialien aneinandergrenzen,
laufen sie weich ineinander statt hart zu stoppen. Der Boden ist dann kein
gemaltes Bild mehr — Straßenverlauf, Kreuzung und Platz liegen genau da, wo sie
im Spiel liegen, nur schärfer, weil die Texturen aus dem Spiel selbst kommen.
Gebäude und Bäume bekommen ihr Licht und ihren Schatten aus den Daten des Spiels
zurück, statt frei im Raum zu stehen. Was noch fehlt, sind Wasser, Wellen und die
letzten Lichtwerte des Tages; die lassen sich erst aus Bildern des laufenden
Spiels genau einstellen. Bis dahin zeigt die Karte im Fernblick weiter die
gemalte Karte und im Nahblick den Boden aus den Spieldaten.
