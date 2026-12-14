# Bree daylight scene

The three PoC blocks resolve to **BreelandDefault**, and its fair-weather
profile resolves to **`0x1A000000`**. That profile contains 13 time keys. The
PoC takes colour, light intensity and fog candidates from its daylight
plateau. The link to the profile and the bytes are verified; the mapping from
those packed fields to runtime uniforms is still provisional. No live client
constants were captured.

## Region record and its tables

All offsets are zero-based, all integers and IEEE floats little-endian.
`client_general.dat` has seven records (`0x0F000000`, `…01`, `…02`, `…05`,
`…06`, `…08`, `…09`), all 114 bytes. In `0x0F000000`:

| Offset | Bytes / type | Region 1 value |
|---|---|---|
| `0x00` | `00 00 00 0f` / u32 | Record ID |
| `0x04` | `01 00 00 00` / u32 | Region 1, same region as the Bree landblock archive |
| `0x08` | `0f 00 00 41` / DID | `4100000F`; resolves to a 512 × 512 surface in `client_surface.dat`; its role here is unknown |
| `0x0C`–`0x1F` | five u32-shaped words | `2, 1468, 1244, 0, 0`; meanings unknown |
| `0x20` | `0a d7 a3 3b` / f32 | `0.005`; field's role here unverified |
| `0x24`–`0x69` | seven 10-byte records | Six-byte prefix `01 01 00 00 00 00` followed by a full u32 DID; prefix semantics unknown |
| `0x6A`–`0x71` | `01 00 01 00 00 00 00 19` | Four-byte prefix with unknown semantics, then the u32 material-table DID |

The changing bytes previously seen as short indices are the low bytes of the
**full DIDs**. All eight targets resolve in the archive:

| Offset in region | Target | What the target contains |
|---|---|---|
| `0x24` | `11000000` | Scene index. At `+0x04`, self DID; `+0x08`, count 745, then 745 × 17 bytes. At `+0x4E5`: `<u32,u32,DID,f32,u8>` = `(70, 1, 02000041, 1.0, 1)`. The scene DID resolves; the scalar and flag are unnamed. |
| `0x2E` | `12000000` | Terrain/scene-selection table. Entry `8` at `+0x3A2` has a one-byte length and `Breeland_Breefields`, then `2, 69, 0.70710677, 0` (`u32,u32,f32,u8`). At `+0x3C7` starts a count 13 and 13 u32 pairs, first `(2,0)`, `(65,1)` … `(76,12)`. These are scene indices (the keys occur in `0x11`), not shadow-cascade or light coefficients. Meanings of the preceding four fields unverified. |
| `0x38` | `14000000` | Encounter table. `+0x0C` count 16; the first entry includes the length-prefixed `No Encounter` at `+0x15`, followed by entries such as `The Shire`, `Tower Hills` and `Ered Luin`. No Bree scene values identified here. |
| `0x42` | `15000007` | Weather-to-local-sky table, shared by every inspected region record. The clear Bree entry and alternates are decoded below. |
| `0x4C` | `16000000` | Water-material table. At `+0x16` count 47; from `+0x17` 47 × 33 bytes (`u32,u8,DID,6×f32`), no trailing bytes. First slot `1` refers to `3100068B` (`+0x1C`) → `2B0000A8`, a shader with `c_WaterColor`, `c_WaterWaveAmplitude` and `c_WaterFogColor`. Its `24.0` f32 at `+0x34` is not a time-of-day value established for the terrain. |
| `0x56` | `17000000` | Fog-like entries, separate from the sky profile. At `+0x50`: `9000.0, 10000.0, 0.0, 1.0` (four f32), byte `00`, packed `FFFFFFFF` at `+0x61`. At `+0x88` nine more records of 123 bytes, each starts with a u32 key; key `9` at `+0x461` has `40, 1200, 0.8, 1`, byte `01`, packed `FFA0723A` at `+0x4B5`. The EXE contains `AsyncCache_FogDesc_MaxCount`; no evidence assigns any of these rows to clear-day Bree or gives them runtime units. |
| `0x60` | `18000000` | Landblock property descriptors. At `+0x1721`, property `0x1D8` (`Environment_LocalSky`), map key `0x1000000F`; index 16 at `+0x17B2` contains `d8 01 00 00 70 00 00 10`. |
| `0x6A` | `19000000` | Ground material table; count 1,098 at `+0x04`. First entry id 0, length-prefixed `Bottom_Layer_Grass_Farmland`, albedo `40015178`. |

## Verified Bree lookup

1. Bree town `(x=119,y=117)` in `client_map_1.dat`, record `0x80117775`,
   contains map key `0x1000000F` with u16 index `16`. The farmland and forest
   PoC records `0x80117577` and `0x80117877` have the same pair.
2. The descriptor at `0x18000000 + 0x17B2` maps it to the value `0x10000070`.
   Client property definition `0x1D8` uses enum record `0x230000E9`:
   `0x10000070 = BreelandDefault`.
3. `0x15000007 + 0x2C` stores `4`. Starting at `+0x30`, four
   groups have a 49-byte header beginning with a weather enum, then a u32
   count and variable rows. Their weather IDs are named in `0x230000E8`.
   Each Bree row starts `70 00 00 10 00 00 00 00 00 01 00 00 00`
   (sky enum, unknown u32, unknown byte, count 1); the single entry is a
   `<DID, f32>` pair:

   | Offset | Weather | Sky DID and scalar |
   |---|---|---|
   | `0x0137` | `FairFairFair` (`0x10000001`) | `1A000000`, `1.0` |
   | `0x1507` | `FairRainyFair` (`0x10000008`) | `1A000018`, `1.0` |
   | `0x275D` | `FairCloudyFair` (`0x10000004`) | `1A00002B`, `1.0` |
   | `0x3974` | `FairStormFair` (`0x1000000B`) | `1A000038`, `1.0` |

   Remaining data after `+0x4AAE` uses a different header and is not decoded.
   At `+0x4BD3` the Bree enum appears again beside `1A000000`; its selector
   is unknown.

## Daylight key and uniform values

`0x1A000000` starts with `00 00 00 00 00 00 00 1a 0d 00 00 00`:
zero, DID, count 13. The first key starts at `+0x0C`; its length is
`128 + 20 × u32(key+0x38)` (408 bytes for all 13 keys). This walks the
ordered `0..1` keys exactly to the trailer at `+0x14C4`. `FairRainyFair`
has different fog candidates at the same time fraction, independently
supporting the weather lookup.

At `+0x066C` (`0.31`) and `+0x0804` (`0.65`) the fields below are
identical except for the time. The PoC selects `0.5` (the middle of a
daylight plateau; nominal noon **if** fraction 0 begins at midnight).
This does not date a screenshot or identify the camera's live time.

| Key offset | Record bytes | PoC interpretation / value |
|---|---|---|
| `+0x00` | `52 b8 9e 3e` or `66 66 26 3f` | Fraction of day, dimensionless |
| `+0x04/+0x08` | `00 00 96 43 00 40 1c 45` | `c_DistanceFogNear = 300`, `c_DistanceFogRange = 2500`, client world units assumed; full fog at 2800. The value 550 follows 1000 at key `0.20`, consistent with a range rather than an absolute far distance; exact engine semantics unverified. |
| `+0x0C` | `00 00 00 00` | Zero; role unknown |
| `+0x10` | `8a 76 61 00` | `c_DistanceFogColor = (97,118,138)/255`, normalized RGB; fourth byte is `0`; whether this disables or modifies fog in the client is unknown. The PoC supplies RGB directly. |
| `+0x14` | `cd cc 0c 3f` | Directional intensity candidate `0.55`, dimensionless |
| `+0x18/+0x1C` | `00 00 70 41 00 00 16 43` | `15.0, 150.0`; plausible angles in degrees, but axis, units, and trajectory are unverified. `c_DirLightX_WorldSpaceDirection` uses the negative normalized atlas vector `(-0.5, 0.72, 0.48)` (dimensionless, approximately 46° elevation toward the light). This direction is an assumption. |
| `+0x20/+0x24` | `ff ff ff ff ff ff ff ff` | Two packed whites; PoC maps the first × `0.55` to `c_DirLightX_DiffuseColorTimesMatColor = (0.55,0.55,0.55)`; role of the second unverified. At t=0 the corresponding colours differ (`FF4A519E`, `FF727272`). |
| `+0x28/+0x2C/+0x30` | `cd cc 4c 3e f0 e6 e2 ff f0 e6 e2 ff` | Scalar `0.20` and two `FFE2E6F0` colours. `c_MaterialDiffuseTimesAmbientLight = 0.20 × (226,230,240)/255` (normalized RGB). Exact colour-space conversion and upper/lower assignment are unverified. |
| `+0x34` | `8b 76 6c a5` | Third packed colour `A56C768B`, role unknown. `c_MaterialDiffuseTimesHemisphericAmbientLight = (0,0,0)` by assumption; the PoC does not treat the third colour as a known lower or upper light. |

The deposited reference to the user's game image came with no accessible
original image bytes; the earlier `Client-Bild vs. Atlas` report likewise
records that it only had a description. The local October screenshot archive
listed files but their reads returned `EAGAIN` (iCloud). No render, thumbnail,
or retrospective description was used as pixel-calibration evidence.
All quantities above are record values or identified PoC assumptions.

## Post and image checks

- **Gamma/brightness/contrast:** `2B000A19 + 0xA4B`, uniform offsets c0 =
  contrast, c1 = brightness offset, c2 = gamma. The equation is
  `clamp(pow(rgb, 1/gamma) * contrast + brightnessOffset, 0, 1)`.
  The local `UserPreferences.ini` lists `gamma=1.01`, `contrast=1.00`,
  `brightness=1.11` (dimensionless UI settings). The PoC assumes uniform
  values `1.01`, `1.00`, `+0.11`; the mapping and client framebuffer colour
  space are unverified. This test switch starts **off**. When enabled the
  equation runs once on the blended 8-bit Live framebuffer only.
- **Bloom:** `2B00000A + 0x583` multiplies its input RGB by
  `c_FrameBufferBloomRGBAmount` (`ps_c1.xyz`). The local preferences have
  `bloomintensity=1.00` and `overbrightbloomfilter=False`; neither identifies
  the sampled, prepared bloom texture, RGB uniform, or compositing state.
  The switch displays as unavailable; there is no invented blur or glare.
- **Paving:** the town A8 masks for materials `10` and `674` select grid
  point `(22,13)` for the close-up. The two native DXT3 texture references
  `40001160` and `40018341` contain nonconstant alpha in mip 0 (nibbles 0–4
  out of 15, with most 0 or 1). The active `2B0009C7` PS `01` never reads
  albedo alpha. Its power term belongs to the slope overlay. PS `19`
  (`+0x12C2AC`) and `29` (`+0x13635A`) carry the fake-specular variant (gloss
  from the colour alpha, `c_MaterialSpecularPower`, a cube bound to
  `Sampler_LightProjector`); which pass the Bree road uses is still not
  decoded. The measured gloss of the two paving textures is 0.03 mean, so the
  road barely speculates by design — see [WATER.md](WATER.md) section 4.
  `pflaster-alpha.png` shows the stored alpha stretched across levels 0–4 to
  make it visible; it is not a shade or glow render.

The images are in `~/.cache/llb-weltkarte-poc-live/szene/`. Main comparisons
`vergleich-1-5.png`, `vergleich-3.png`, `vergleich-8.png` use the previous
camera yaw 0.35 / pitch 1.42 radians and the previous distance buttons.
Order: **Live with scene | Alt | Bake**. At the overhead `8`, eye height
is approximately `8 × 390.62 = 3125` client units above the target, so
the chosen fog is fully opaque on most rendered ground. The two additional
`nebel-8-flach*.png` frames keep the distance-8 orbit and use pitch `0.42`
radians to show the progression; the `-aus` frame only bypasses fog.
`pflaster-vergleich.png` and `pflaster-client.png` target the road at yaw
`0.35`, pitch `0.72`, orbit radius `0.17` PoC units.
`vergleich-post-test.png` and `pflaster-post-test.png` show the optional
correction. Pixel diffs in the comparison panels confirm both fog and post
change Live while leaving the other two panel crops identical.

Run `python3 probe_bree_scene.py` for byte offsets and parsed examples,
and `python3 vergleiche_port.py` for the unchanged terrain shader
(53/53 VS, 86/86 PS). Browser capture: `../serve_poc.py` and
`NODE_PATH=/opt/homebrew/lib/node_modules node ../check_shader.js`.

Next: resolve the runtime sky/lighting conversion (including the fog colour's
fourth byte and sun angles), trace baked object shadows, and decode the
material-name → pass table so the gloss pass stops being a switch. [DETAILS.md](DETAILS.md) records the
normal-map export, the terrain depth-compare evidence and the PoC rotation
adapter; the client SRT binding in PS `01` remains open.

The night half of the same record is in [NIGHT.md](NIGHT.md): keys `0.79`,
`0.80`, `0.835`, `0.86` with their bytes, the light entities of the Bree west
gate block and the first measurement against the game screenshots
(`docs/todos/scene-calibration.md`).
