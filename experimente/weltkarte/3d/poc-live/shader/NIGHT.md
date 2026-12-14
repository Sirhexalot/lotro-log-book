# Night profile and lantern lights

The night scene is not invented: the profile key, the light colours, ranges and
falloffs come from the local client, and the terrain shader that consumes them
is the ported `2B0009C7` vertex loop. This note records the bytes and the wiring;
the pixel comparison against the game screenshots is in
[`docs/todos/scene-calibration.md`](../../../../../docs/todos/scene-calibration.md).

## Profile keys

`client_general.dat` record `0x1A000000` (`BreelandDefault` / `FairFairFair`,
linked in [SCENE.md](SCENE.md)) holds 13 keys. The keys around the night half,
parsed by `~/.cache/llb-shader-probe/probe_bree_scene.py` with the same
`<4f I 3f I I f 4I` layout as the daylight key:

| t | key offset | fog near/range | fog colour | dir colour | ambient scalar | ambient colour |
|---|---|---|---|---|---|---|
| 0.79 | `0x0b34` | 200 / 1800 | `#D861351A` = 216,53,26 | `#FFBC61` | 0.20 | `#E2E6F0` |
| 0.80 | `0x0ccc` | 200 / 1700 | `#BF513446` = 81,52,70 | `#B7817C` | 0.20 | `#6D82B3` |
| 0.835 | `0x0ffc` | 100 / 1400 | `#FF010206` = 1,2,6 | `#6066B4` | 0.20 | `#D7C4DE` |
| 0.86 | `0x1194` | 100 / 350 | `#A5070912` = 7,9,18 | `#4A539E` | 0.20 | `#7D7993` |
| 0.0 | `0x000c` | 1000 / 2500 | `#FF010206` | `#4A519E` | 0.20 | `#7D7993` |

The scalar at key `+0x14` is `0.55` in every key; the PoC multiplies the dir
colour with it, as it does for the daylight key. The alpha byte of the packed
colours changes through dusk (`#3F…`, `#66…`, `#A5…`, `#F2…`, `#FF…`); its
runtime role is unresolved and the PoC ignores it, exactly as [SCENE.md](SCENE.md)
already states for the daylight fog colour.

## Light entities

Entity property definitions in `client_gamelogic.dat` (`0x34000000`) carry a
day/night light script per entity:

| Property id | Name | Type |
|---|---|---|
| `0x1000151C` | `Light.Script@Entity.Night.m_fLightRange` | float |
| `0x1000151D` | `Light.Script@Entity.Day.m_cLightDiffuse` | colour |
| `0x1000151F` | `Light.Script@Entity.Night.m_fLightFalloff` | float |
| `0x10001520` | `Light.Script@Entity.Night.m_bLightActivated` | bool |
| `0x10001522/23` | `…Day/Night.m_wLightDiffuseIntensity` | wave form |
| `0x10001526/28` | `…Day/Night.m_cLightSpecular` | colour |
| `0x1000152A/2C/2E` | `…Day.m_fLightRange`, `m_bLightActivated`, `m_fLightFalloff` | float/bool/float |
| `0x1000152D` | `Light.Script@Entity.Night.m_cLightDiffuse` | colour |

Block `by=118, bx=117` (the Bree west gate block, `0x80217576`) holds 424
entities, 16 of them light entities (`probe_nacht2.py`):

| Entity | Position (block-local) | diffuse bytes | intensity | range | falloff | day range |
|---|---|---|---|---|---|---|
| `LIGHT - double lantern` (gate) | 66.93, 84.29, 397.68 | `[172,230,255,255]` | 0.6 | 13.0 | 0.30 | 1.0 |
| `LIGHT - single lantern` | 90.05, 97.95, 392.24 | `[172,230,255,255]` | 0.6 | 4.0 | 0.10 | 1.0 |
| `LIGHT - single lantern` | 93.76, 75.81, 392.67 | `[172,230,255,255]` | 0.6 | 4.0 | 0.10 | 1.0 |
| `LIGHT - house` | 106.45, 76.90, 391.74 | `[172,230,255,255]` | 0.4 | 8.5 | 0.10 | 1.0 |
| `LIGHT - focus` | 141.16, 56.55, 394.49 | `[49,177,254,255]` | 0.6 | 20.0 | 0.30 | 1.0 |

The property stores bytes `[b, g, r, a]`: the same value on a fire light in
Tinnudir is `[0,151,255,255]`, i.e. rgb(255,151,0) — an orange — while
`[172,230,255,255]` is rgb(255,230,172), a warm lantern white. `Day.m_fLightRange
= 1.0` on every lamp means the lamp is effectively off in daylight, which is what
the daylight screenshots show.

A second, older light set on portal entities uses flat `LightDiffuse` /
`LightRange` / `LightFalloff` / `LightDiffuseIntensity`; `LIGHT - *` entities use
the day/night script above. Both exist in the same block, so the client has not
one uniform light record but a property set per entity. The Bree gate uses the
scripted one.

## The shader input

`2B0009C7` VS block 00 already contains the per-vertex light loop (`shader/
terrain-client-2B0009C7.js`, VSM 106–131):

- `ARRAYBASE_16 + i` (uniform vectors 16..23): `c_PointLightX_DiffuseColorTimes
  MatColorAndSquaredRange`, rgb = colour, w = **squared range**
- `ARRAYBASE_24 + i` (vectors 24..31): `c_PointLightX_WorldSpacePositionAnd
  AttenDistSquared`, xyz = world position, w = **attenuation**
- `i0 = {count, start, step}`, `i1.x` = number of directional lights

Per light: `att = 1 / (1 + d² · w24)`, gated by `d² < w16`, times
`max(N·L, 0)`, times the rgb and added to the vertex colour. There is no separate
baked light input in this shader. `poc.js` now writes the three gate lamps into
vectors 16–18 / 24–26 with `i0 = (3, 0, 1)`; without `?nacht=` the arrays stay
zero as before.

## Baked light masks at night

`Landblock_LightMap` (`0x07E3`) and `Landblock_CeilingLightMap` (`0x07E2`) exist
as DataFile properties in the registry, but the three inspected Bree blocks carry
**no block-level property set** (`probe_nacht2.py`: 0 sets in every block), and
the object base passes used in the PoC bind no `Sampler_BakedLight` at all
([OBJECTS.md](OBJECTS.md)). For this scene the baked masks are therefore neither
available nor evidenced; the PoC adds no invented mask. Whether another Bree
material or an interior pass reads them is open.

## What the PoC does

`shader/nacht-scene.js` holds the keys and the three lanterns. The page flags:

```
?nacht=0.86          eye-level view at the gate (west of it, looking east)
?nacht=0.86&nah      plan view over the gate paving
?nacht=0.86&post     applies the existing gamma/brightness/contrast test
?nacht=0.86&atten=0.1  diagnostic: scales the lantern attenuation
?nacht=0.86&ohne-lichter  lanterns off, to isolate their share
?tag&nah / ?tag      day comparison on block by=118, bx=119 (29.6S 51.5W)
```

The gate and house meshes are not in the terrain package, so both views measure
**ground surfaces**, not the gate arch. That is stated in the comparison report
rather than faked with a substitute mesh.

## Result (short)

With key `0.835` and no post the night paving is 10–13 RGB steps darker than the
game; key `0.86` plus the assumed `+0.11` brightness lands within 0.3/0.1/6.4
steps of two game patches, while the day paving fits without post within
2.9/4.3/11.3. The lantern with the record falloff as attenuation adds 1 RGB step;
the game's brazier pool is 16–42 steps, so the falloff → attenuation mapping is
the open runtime value. Numbers, patches and the image census are in
[`docs/todos/scene-calibration.md`](../../../../../docs/todos/scene-calibration.md).
