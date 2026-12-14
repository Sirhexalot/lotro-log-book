# Water and the gloss pass

Status 12.12.2026, branch `experiment/weltkarte`. Reads the client's water
program, binds a water surface for the Bree river and the Evendim lake from the
reviewed water areas, and binds the client's specular variant of the terrain
shader as an additive gloss pass. Nothing here is published; the client data and
shader text stay local.

Everything below is either **evidence** (a record ID, an offset, a shader line, a
measured number) or marked **assumption**. Numbers were produced by
`check_wasser.js` (Chromium 1440×900, Apple M3, `--use-angle=metal`) and
`export_paket.py --szene fluss|see`; the raw inventory lies in
`~/.cache/llb-weltkarte-poc-live/wasser/inventar/`.

---

## 1. The water program: record `2B0007FD`

`client_general.dat`, record `0x2B0007FD`, 108,981 bytes, six GLSL blocks =
three VS/PS pairs. `shader/extrahiere_shader.py`'s block finder plus
`export_wasser.py` produced the inventory; the text of every block is next to
this file in `~/.cache/llb-weltkarte-poc-live/wasser/inventar/`.

| Block | Stage | Offset | Constants | Samplers | Role |
| ---: | --- | ---: | ---: | --- | --- |
| 00 | VS | `0x3CE0` | 18 | — | water vertex program, scroll UVs + fog + eye vector |
| 01 | PS | `0x471C` | 14 | 5 | water **with** reflection |
| 02 | VS | `0x5864` | 18 | — | byte-identical to block 00 |
| 03 | PS | `0x624A` | 12 | 4 | water **without** reflection |
| 04 | VS | `0x19425` | 39 + 2 ivec | — | coloured geometry VS (per-vertex light) |
| 05 | PS | `0x1A252` | 2 | 2 | `Sampler_Color` / `Sampler_Color2` colour pass |

Blocks 04/05 are not water: they are a colour pass that shares the record. The
two water pixel shaders differ in exactly the reflection path (see 1.4), which
is the quality switch the engine sets at runtime.

### 1.1 Vertex program (block 00, `0x3CE0`)

Constants, from the table that precedes the block (byte offset / 16 = register):

| Register | Name | Used for |
| --- | --- | --- |
| c0–c3 | `c_ModelToClipMatrix` | `gl_Position = dot(v0, c0..c3)` |
| c4–c6 | `c_ModelToWorldMatrix` | world position rows |
| c7 | `c_ContiguousWorldBlockOffset` | local block coordinate `T4.zw = (world.xz − c7.xy) · 0.00625` |
| c8 | `c_Time` | drives all scroll offsets |
| c9 | `c_WorldSpaceEyeOrigin` | `T3.xyz = eye − world` |
| c10 | `c_DistanceFogNear` | fog |
| c11 | `c_DistanceFogRange` | fog |
| c12–c17 | `c_WaterNormal0/1/2SpeedU/V` | six scroll speeds, one pair per normal layer |

Three things come out of it that matter for a port:

1. **`T4.zw` is a local block coordinate 0…1**, computed by the shader itself
   (`(world.xz − blockOffset) · 0.00625`, i.e. /160). That is why the PoC can
   cut its quad with a 200×200 coverage mask: the shader already carries the
   exact per-block parameter.
2. **`T3.w` is the distance fog factor**, `(dist − near + (−100)) / range`.
3. `T2` is the clip position, `T1` two more scroll offsets; block 01 reads
   `T2.w` for the perspective divide of the screen-space sample.

### 1.2 Pixel program with reflection (block 01, `0x471C`)

Samplers, in the record's own order:

| Slot | Name | Read at |
| --- | --- | --- |
| s0 | `Sampler_NormalTexture` | two scrolled UVs, lines 54–55 |
| s1 | `Sampler_FlowTexture` | line 47 (two scroll offsets from its RG) |
| s2 | `Sampler_NoiseTexture` | line 42 (distortion of the normal UVs) |
| s3 | `Sampler_FrameBufferTexture` | line 78 — the **refraction** sample |
| s4 | `Sampler_ReflectionTexture` | line 76 — the **reflection** sample |

Constants:

| Register | Name | Role in the code |
| --- | --- | --- |
| c0 | `c_DistanceFogColor` | final fog mix |
| c1 | `c_FakeDirLight_WorldSpaceDirection` | half vector for the specular |
| c2 | `c_FakeDirLight_DiffuseColor` | diffuse weight |
| c3 | `c_FakeDirLight_SpecularColor` | specular colour |
| c4 | `c_WaterNormal0Scale` | normal tile scale |
| c5 | `c_WaterSpecularColor` | second specular colour scale |
| c6 | `c_WaterSpecularPower` | `pow(N·H, c6)` |
| c7 | `c_WaterRefractionBumpDistortionAmount` | screen-space offset from the normal |
| c8 | `c_WaterFresnelExponent` | `pow(…, 1/c8.x)` |
| c9 | `c_WaterFresnelBias` | `… × c9.x` |
| c10 | `c_WaterOverbrightAmount` | final gain |
| c11 | `c_WaterColor` | colour multiply of the mixed water |
| c12 | `c_WaterFogAmount` | water-internal fog |
| c13 | `c_WaterFogColor` | water-internal fog colour |

The computation, in the order of the instructions:

1. **Wave normal**: two samples of the normal map at two scroll offsets, each
   expanded to a signed vector, mixed by `fract()` of a noise-driven offset and
   normalised (lines 37–65). The result is *one* water normal, not a triplanar
   set.
2. **Fresnel**: `f = c9.x · pow(|1 − |N·V||, 1/c8.x)` (lines 66–71), where V is
   the normalized `T3` eye vector. This is the only place the viewing angle
   enters the water colour.
3. **Screen-space UV**: `uv = 0.5 + 0.5·(clip.xy / clip.w)` plus a normal-driven
   offset scaled by `c7` (lines 72–79).
4. **Two samples at that UV**: reflection (`s4`) and framebuffer (`s3`).
5. **Specular**: `pow(N·H, c6) · c3 · c5` with `H` from the light direction
   (lines 83–92).
6. **Water colour and fog**: the refracted sample is fogged with
   `c12`/`c13` (depth-based), mixed with the reflection by the Fresnel term,
   multiplied by `c11` and `c10`, specular added, then distance fog with `c0`
   (lines 93–101).

**Depth in this record:** neither water pixel block declares a depth sampler or a
depth texture. "Depth" enters only as (a) the clip-space `w` of `T2`, used for
the perspective divide of the screen-space sample, (b) the view distance in
`T3`, and (c) in block 03 a linear fade `clamp(viewDistance·0.1 − 0.5)·c10`.
`c_WaterShorelineColor`, `c_WaterShorelineMaxDepth`,
`c_DepthBasedOpacityOffset`, `c_InteractiveWaterStart/Extent` and
`c_WaterFoamTileU/V` are named in the record's constant pool but appear in
**neither** block's constant table (14 and 12 entries, checked), so no readable
water block uses a depth texture, a shoreline or foam.

There is **no** depth-texture read and **no** shoreline term in this block:
`c_WaterShorelineColor`, `c_WaterShorelineMaxDepth` and
`c_InteractivWaterStart/Extent` are named in the record's constant pool but are
read by other permutations, not by block 01.

### 1.3 The variant without reflection (block 03, `0x624A`)

Same vertex program, 12 constants, four samplers. It samples the framebuffer
directly at the distorted screen UV, derives a depth-ish fade from
`clamp(dist·0.1 − 0.5) · c10` and mixes framebuffer and water colour with it.
The Fresnel constants and `Sampler_ReflectionTexture` do not exist here, so this
is the low-quality/`no reflections` permutation. Which one the client picks for
Bree is a runtime setting that is not in the DAT.

### 1.4 Where compute shaders are involved

Record family `0x2D` holds three DXBC compute programs (shader model 5.0,
`0x50050`, RDEF resource tables read by `export_wasser.compute_inventory`):

| Record | Size | Reads | Writes | Constants |
| ---: | ---: | --- | --- | --- |
| `2D000000` | 20,788 B | `g_txDepth`, `g_SamplePoint` | `g_ResultTexture` | `cbHDAO`, `g_fHDAO*`, `g_QTimesZNear`, `g_f2ResultTexSize` |
| `2D000001` | 2,540 B | `g_PrevPosVelo` | `g_NewPosVelo`, `g_ResultNormalMap` | `cbWaterSim`, `g_fDamping`, `g_fSpringConst`, `g_fLevelForce`, `g_fNormalMult`, `g_fTimeStep`, `g_i2AppliedOffset` |
| `2D000002` | 1,672 B | `g_PosVelo`, `g_f2InteractionPos` | — (writes the position/velocity buffer) | `cbWaterSim`, `g_fDepth`, `g_fInvRadius`, `g_u2StartOffset` |

So the findings from the earlier paper hold and are now sharper: `2D000001` is a
**height-field wave simulation** on a grid (`spring`, `damping`, `timeStep`,
normal map output) and `2D000002` injects an **interaction** (a point with
radius and depth) — the ripples a character or object makes. `2D000000` is HDAO.
The technique table `0x28000002` names them `ComputeShader_WaterSimulationE`
and `ComputeShader_WaterInteractionF` plus the particle systems
`WaterRipplesParticleSystem` / `WaterBubblesParticleSystem`.

**Not decoded:** which pass record (`0x20xxxxxx`) dispatches them and how the
resulting normal map reaches `Sampler_NormalTexture`. The PoC therefore does not
simulate waves; it feeds the shader a periodic normal map (see 3.2).

---

## 2. The surface: heights and extent from the reviewed export

Source: `~/.cache/llb-water-areas-rebuild/catalogue/water-areas.json`
(kind `water-areas`, region 1, `resolution` 200, `mask_encoding`
`north-up-row-major-runs`, `height_sample_scale` 0.0305180…). Two areas are
`supported`:

| Area | Water height (client units) | Blocks | 200² wet pixels |
| --- | ---: | --- | ---: |
| `r1-breeland-west-river` | 376.4706115722656 | `121_116`, `121_115`, `122_115` | 4,109 + 7,839 + 18,700 |
| `r1-evendim-lake` | 337.2549133300781 | `138_100`, `138_101`, `139_100`, `139_101` | 39,044 + 17,778 + 32,959 + 2,574 |

`r1-shire-pond` is `confidence: candidate`, `outline_status: unresolved` and
therefore not renderable; it is not used.

**Height conversion (evidence, and it matches the ground port):** the client
height is `raw · 2000 / 65535`; the PoC display height is
`(raw/32 − 9) · 0.0025`. So the river plane sits at display y = 0.94125 and the
lake at 0.84086; `WELT.sy = 390.625` game units per display unit, `WELT.y0 =
8.789`.

**Mask orientation** (assumption, checked): the shard's runs are north-up
row-major, the height grid's row index grows north, so the mask is sampled at
`v = 1 − localZ/160` with `u = localX/160`. Cross-check against the height
grid: with row flip, 72.2 % of the mask's pixels of block `122_115` lie on
terrain below the water level, without it 66.5 %; the remainder are wet pixels
whose bed is at or above the level (the reviewed extent includes the marshy
margin). The water plane itself is drawn at the shard's level, so the mask — not
the height test — decides where water is visible.

The shard carries its own radar check per block. For `122_115` it lists
18,700 wet pixels against 14,571 dark-brown radar pixels, 14,480 of them
overlapping — the reviewed extent is about **28 % wider** than the radar there,
which is the marshy margin around the lake. The PoC follows the shard, so the
western lake in the images is as wide as the reviewed export says, not as wide
as the bake suggests.

Data cost per scene: the masks ship as run lists (river: 4.1 + 7.8 + 18.7 k
pixels → 11.6 KB JSON), the program as one 7.4 KB JSON (VS + PS text), and the
PoC's own textures are generated in the browser (see below). No client water
texture was exported — none of the four water slots has an evidenced DID yet.

---

## 3. The PoC binding

`poc-live/wasserszene.js` (water) and `poc-live/glanzpass.js` (gloss),
wired in `poc.js`; page `index.html?wasser=fluss` or `?wasser=see`. The package
comes from `export_paket.py --szene fluss|see`, which writes
`~/.cache/llb-weltkarte-poc-live/paket/<scene>/`.

### 3.1 What is ported, what is added

| Piece | Source | Note |
| --- | --- | --- |
| VS/PS instructions | blocks 00 and 01, verbatim | `attribute`→`in`, `gl_TexCoord`→varyings, `texture2D`→`texture` |
| Constant upload | the record's own table order | `vs_uniforms_vec4[0..17]`, `ps_uniforms_vec4[0..13]` |
| Water height | shard `water_height` | converted through the same law as the ground |
| Water quad | **PoC**: one 0.8-unit quad per block | the client's water mesh is not exported |
| Coverage | **PoC**: `discard` where the reviewed mask is 0 | the client's mesh is already cut to the water body |
| Refraction source | **PoC**: the frame copied into a texture | WebGL cannot sample the bound target; the client reads its framebuffer |
| Reflection source | **PoC**: a generated sky gradient | `Sampler_ReflectionTexture`'s producer is not in the DAT |
| Wave normals | **PoC**: generated slopes | the client's normal/flow/noise textures are not exported |
| Blue tint | **PoC**: `mix(framebuffer, 0.075/0.30/0.50, 0.90)` at the framebuffer sample | the client composites the bed unchanged; the user asked for blue water, and the bake shows a grey slab |

One rendering detail: the water path renders into an offscreen frame and blits
it back (the PS needs a copy of the scene), and WebGL2 refuses to blit into a
multisampled default framebuffer. The two water scenes therefore run with
`antialias: false`; every other scene keeps MSAA. The ground looks the same but
its edges alias, which is a property of this proof, not of the client.

Note on "palette A": no decision note with that name exists in this repository
(`git grep -i 'palette'` finds nothing about water). The blue here is a PoC
choice derived from `c_WaterColor`, not a recorded decision.

### 3.2 Values that are PoC choices (not in the DAT)

`c_WaterSpecularPower` 60, `c_WaterNormal0Scale` 11, `c_WaterFresnelExponent`
2.4, `c_WaterFresnelBias` 0.55, `c_WaterRefractionBumpDistortionAmount` 0.016,
`c_WaterOverbrightAmount` 1.02, `c_WaterColor` (0.055, 0.24, 0.47),
`c_WaterFogAmount` 0.28, `c_WaterFogColor` (0.04, 0.15, 0.30), wave speeds
(0.31, 0.19, 0.23, 0.13, −0.11, 0.097). Sun and fog come from the Bree scene
record (`shader/bree-scene.js`), i.e. from the same unverified runtime mapping
documented in SCENE.md.

---

## 4. The gloss pass

The technique table names `Render_TerrainFakeSpecularEnvMapTexture`. In the
terrain shader record `2B0009C7` exactly two pixel blocks carry that path:

| Block | Offset | Constants | Samplers |
| ---: | ---: | --- | --- |
| 19 | `0x12C2AC` | 6 (`c_MaterialDiffuseColor`, `c_Light0_DiffuseColorTimesMatColorAndSquaredRange`, …) | 4 textures + `Sampler_LightProjector` (cube) |
| 29 | `0x13635A` | 9, adds `c_MaterialSpecularPower` (c6), `c_Light0_SpecularColorTimesMatColor` (c8), `c_WorldSpaceEyeOrigin` (c3) | same |

Block 28 (`0x1355BB`) is the only six-varying vertex program of the record and
carries `c_LightProjectorMatrix` (c10) next to the light-projector constants; it
writes `T4 = world position`, `T5 = world normal`, `T0 = projector clip + fog`.
That fixes the varying assignment PS 29 needs.

The specular math, verbatim from block 29's tail:

```
r0.xyz = normalize(c3 - v3) + v1            // V + N  -> half vector
r1     = normalize(r0.xyz)
r0.x   = saturate(dot(N, H))
r1.x   = pow(abs(r0.x), c6.x)               // c_MaterialSpecularPower
r0.x   = r8.w * r1.x * v0.y                 // r8.w = colour-and-gloss alpha
r0.xzw = r0.xxx * c8.xyz                    // c_Light0_SpecularColorTimesMatColor
r1     = textureCube(Sampler_LightProjector, v2.xyz)
r2.xyz = r1.xyz * c7.xyz * (N·V) * v0.y * r8.xyz
out    = (specular + 2 · environment) · (1 − fog)
```

Three consequences:

1. **Gloss is the alpha of `Sampler_ColorAndGloss`.** Measured on the two paving
   textures the Bree town uses (`40001160`, `40018341`, 1024² DXT3): mean alpha
   **0.030** and **0.025**, 95th percentile 0.13. The Bree road therefore barely
   speculates — not because our pass is weak, but because its stored gloss is.
2. **The cube is bound to a sampler the shader calls `Sampler_LightProjector`.**
   The material template name says "env map", the sampler name says "light
   projector". Its content is not in the DAT.
3. **The pass is additive and has no ambient term** — it is an extra pass on top
   of the base pass, which is why the terrain base pass also survives with
   specular switched off.

**What is not evidenced:** the name → pass table. We know the material
*template names* and we know which pass records reference the shader record, but
not which of them a given block layer uses, and not whether the Bree road is
drawn with the fake-specular permutation at all. The PoC therefore renders the
pass as an **additive second pass over every ground layer** with a switch
(`Glanz`), using the shader's math, with the albedo alpha as gloss — that is the
evidenced approximation, not the proven binding.

### 4.1 PoC implementation of the gloss pass

`glanzpass.js`: one program, six attributes from the existing block VAO, additive
(`ONE, ONE`), depth test on, depth write off. Half vector, power, gloss, specular
colour and the `2 ×` environment term are as quoted above; the env cube is a
64² sky gradient generated at draw time (content: PoC). Not ported: PS 29's
second, triplanar sampling of the normal maps — the base pass already resolves
normals, and re-sampling them would double the layer look without evidence.

---

## 5. Measurements

Chromium 1440×900, Apple M3, `check_wasser.js`; `messung.json` next to the
images. GPU time via `EXT_disjoint_timer_query_webgl2`, 3 × 30–40 frames.

### 5.1 Load

| | Requests | Transferred | First complete frame (three runs) |
| --- | ---: | ---: | --- |
| Bree river, water on | 67 | 14.93 MB | 152 / 186 / 335 ms |
| Bree river, water program skipped | 63 | 14.91 MB | 144 / 149 / 296 ms |
| Bree base scene (3 blocks, no water) | 61 | 26.76 MB | 172 / 184 / 296 ms |

The water is **11.6 KB of JSON** (mask runs + VS/PS text) plus 4 requests; the
masks upload as 160 KB of R8 (three blocks at 200²), the generated textures as
0.5 MB. Its share of the first frame is 8–39 ms across the runs — the same order
as the run-to-run spread itself, so: **tens of milliseconds, dominated by the
shader compile and the mask upload, not a load-time problem.**

### 5.2 Frame cost (river at distance 3, 1440×747)

| | Draws | Triangles | GPU per frame, medians of three runs |
| --- | ---: | ---: | --- |
| Water on | 42 | 22,120 | 1.58 / 1.58 / 1.36 ms |
| Water off | 39 | 22,114 | 1.45 / 1.69 / 1.23 ms |

The water pass is **3 draws / 6 triangles**: one full-viewport frame copy plus
five texture samples per water pixel. Its cost sits inside the timer's noise
(±0.3 ms) on all three runs; fps stays at 60 with vsync.

### 5.3 Gloss pass (Bree paving close-up)

| | Draws | GPU per frame, medians of three runs | fps |
| --- | ---: | --- | ---: |
| Gloss off | 39 | 1.40 / 1.66 / 3.12 ms | 60.3 |
| Gloss on | 75 | 2.09 / 2.20 / 3.62 ms | 60.1 |

The additive pass redraws every layer: **+36 draws** and **+0.45–0.7 ms** GPU per
frame in the two clean runs. The third run measured everything 1.5–2× higher
(2.4–3.8 ms) — the machine was busy — so the delta, not the absolute number, is
the usable result. On a phone or with more blocks the pass belongs inside the
base pass instead of a second pass.

---

## 6. What the images show

`~/.cache/llb-weltkarte-poc-live/wasser/`:

| Image | Shows |
| --- | --- |
| `fluss-1_5`, `fluss-3`, `fluss-8` | the water surface at camera heights 1.5 / 3 / 8 over the river |
| `…-ohne-wasser` | the same frames with the water pass off |
| `fluss-schraeg` | grazing view: the Fresnel weight and the sky reflection are visible |
| `vergleich-3` | Live with water / Alt / Bake 1024 px, same camera |
| `evendim-3`, `evendim-3-ohne-wasser` | the lake from `r1-evendim-lake` (no bake exists for those blocks, only radar) |
| `pflaster-ohne-glanz`, `pflaster-mit-glanz`, `pflaster-bake` | paving close-up with the additive pass off / on, and the 1024-px bake of the same camera |
| `fluss-3-bake` | the same river camera as `fluss-3`, drawn from the 1024-px bake |

What the pictures show plainly:

- the **surface is in the right place**: the mask follows the river channel and
  the floodplain, and the lake outline matches the radar outlines the shard was
  traced against;
- it is **blue and shaded**, not the grey slab of the bake;
- the **waves are subtle**: they move the screen-space refraction and the
  Fresnel term, but at 1.5 units over the block they barely read as ripples.
  There is no foam, no shoreline fade and no interaction ripple;
- the **gloss** on paving is faint where it should be faint (gloss 0.03) and the
  visible sheen comes mostly from the invented env cube.

---

## 7. Honest distance to the client

| Piece | Status | Why |
| --- | --- | --- |
| Water math (normal waves, Fresnel, refraction, reflection, specular, fog) | **ported** | block 00/01 text, constant names and slots |
| Water extent and height | **evidenced** | reviewed water areas, 200² masks, block heights |
| Water normal/flow/noise/reflection textures | **missing** | no evidenced DID for any of the four slots |
| Wave simulation (spring/damping/interaction) | **missing** | compute shaders `2D000001/2` exist, dispatch not decoded |
| Shoreline (colour, depth fade, foam) | **missing** | constants exist; no water block reads them |
| Mesh / tessellation of the surface | **missing** | client water mesh not exported; flat quad per block |
| Gloss pass math | **ported** | block 19/29, block 28 varyings |
| Which materials get the gloss pass | **not evidenced** | name → pass table not decoded |
| Gloss channel (albedo alpha) | **evidenced and measured** | 0.03 mean on Bree paving |
| Env cube content | **invented** | `Sampler_LightProjector` producer unknown |
| Runtime values (spec power, fresnel bias, wave speeds, tint) | **assumed** | not in the DAT; must be calibrated against client screenshots |

In one sentence: the **shape, position and program** of the water are the
client's; its **textures, its wave simulation and its shore** are not, and the
gloss **path is the client's while the pass binding is not proven**. Against a
client screenshot the remaining gap is the water's high-frequency detail
(ripples, foam, shoreline) and the exact sheen on cobbles, not the surface's
placement or its lighting structure.
