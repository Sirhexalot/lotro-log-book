# Scene calibration against the game screenshots

Status 12.12.2026. Reader: 29 screenshots and the live ground PoC. The question:
which scene values (sun, ambient, fog, gamma) and which night/lantern values are
**now evidenced by the game's own images**, and how far the ported client shader
is from them in RGB steps.

Sources: `~/.cache/llb-spielbilder/` (16 night images 15.14–15.18, 13 day images
15.41–15.46), the client DATs under `~/Applications/Games/Der Herr der Ringe
Online`, and the PoC package built from them. Probe and measurement scripts:
`~/.cache/llb-shader-probe/{probe_nacht*.py,flaechen.py}`; renders and comparison
images under `~/.cache/llb-weltkarte-poc-live/{nacht,szene}/`. No screenshot was
retouched; all patch means are straight 8-bit RGB means of the stored PNGs.

## 1. What the images show

**Coordinates to blocks.** The client UI coordinates are the atlas units of the
site: `atlas = ORIGIN + client / 200` with `ORIGIN = (-146.8, -124.4)`, and one
block is 0.8 units. So `block x = (W + 146.8) / 0.8`, `block y = (S + 124.4) /
0.8` (W and S as positive numbers). Evidence: the gate entity
`breeland_bree_westgate` sits at block-local `(58.53, 86.61)` of block
`(bx 117, by 118)`, which converts to `29.57S 52.90W` — the UI in the image reads
`29.6S 53.0W`. Nothing here is fitted.

| Image (local time) | Place (UI) | Block (bx/by) | Light | Motif |
|---|---|---|---|---|
| 15.14.25 | Tinnudir 12.6S 67.4W | 99/139–140 | dusk | ruins courtyard, braziers |
| 15.14.36 | Tinnudir 12.7S 67.2W | 99/139 | night, stars | brazier pool on paving |
| 15.14.44 | Tinnudir 12.7S 67.4W | 99/140 | night | grass, paving under trees |
| 15.14.51 | Tinnudir 12.7S 67.4W | 99/140 | night | camp, tents |
| 15.15.01 | Tinnudir 12.6S 67.4W | 99/140 | night | shore, water, boats |
| 15.15.08 | Tinnudir 12.6S 67.5W | 99/140 | night | pier, lake reflections |
| 15.15.11 | Tinnudir 12.6S 67.5W | 99/140 | night | shore, dusk band at horizon |
| 15.15.16 | Tinnudir 12.6S 67.5W | 99/140 | night, stars | keep across the water |
| 15.17.22 | Bree Westtor 29.6S 53.0W | 117/118 | night | gate, cobbles, two gate lamps |
| 15.17.33 | Bree 29.6S 52.9W | 117/118 | night | cobble close-up under the gate |
| 15.17.40 | Bree 29.6S 52.8W | 117.5/118 | night | square, 4-lamp post, lit windows |
| 15.17.45 | Bree 29.6S 52.8W | 117.5/118 | night | street, 3-lamp post, windows |
| 15.17.52 | Bree 29.4S 52.8W | 118/118 | dusk | stable yard, purple sky |
| 15.18.06 | Bree 29.2S 52.6W | 117/119 | dusk | grass field, warm horizon |
| 15.18.13 | Gutshof Windsicht 29.1S 52.6W | 117/119 | dusk | farmhouse, 3 lit windows, lamp post |
| 15.18.17 | Gutshof Windsicht 29.1S 52.6W | 117/119 | dusk | town panorama, purple sky |
| 15.41.09 | Bree 29.1S 52.6W | 117/119 | day, low warm sun | vista over the town |
| 15.43.57 | Bree 29.1S 52.5W | 117/119 | day | path to the west gate |
| 15.44.06 | Bree 29.3S 52.6W | 117/118 | day | gate approach |
| 15.44.22 | Bree 29.6S 52.3W | 118/118 | day | street with 3-lamp post |
| 15.45.26 | Bree 29.6S 52.1W | 118/118 | day | timber houses, paving |
| 15.45.33 | Bree 29.6S 52.0W | 118/118 | day | street, timber façades |
| 15.45.39 | Bree 29.6S 51.9W | 118/118 | day | street, paving |
| 15.45.46 | Bree 29.6S 51.8W | 118/118 | day | “Tor zum Gasthaus” |
| 15.45.52 | Bree 29.6S 51.7W | 118/118 | day | rock, low houses, tooltip |
| 15.46.05 | Bree 29.6S 51.5W | 119/118 | day | square, timber houses |
| 15.46.13 | Bree 29.6S 51.5W | 119/118 | day | square, shadows, cobbles |
| 15.48.38 | — (map screen) | — | — | built-in map, no 3D frame |

The day walk is one street sequence at 29.6S from 52.5W to 51.5W; the useful
calibration frames are 15.46.13 (block 119/118, PoC package) and 15.44.22/15.45.39
(same materials, other blocks). 15.48.38 is a map screen and carries no scene
light. The night pair at the west gate (15.17.22/33) and the Tinnudir brazier
(15.14.36) carry the night calibration.

15.18.06/13/17 and 15.41.09/15.43.57 lie on the **original PoC farmland block**
`by=119, bx=117` (29.1–29.2S, 52.5–52.6W), so they can be rendered in the
existing package (`?tag&farm&nah`, image `bild-tag-farm.png`). The frame touches
the block's south edge, so the package boundary is visible; the grass colour is
compared in the summary table.

## 2. The four quantities

| Quantity | Status | Evidence / number |
|---|---|---|
| **Sun direction** | **partly evidenced** | Elevation from the shadow in 15.46.13: character height ≈ 110 px, shadow ≈ 140 px → ≈ 38°, and the shadow is foreshortened, so the true sun is *lower* than the assumed 46°. Azimuth: the shadow points left-down, but the map heading of the frame is not readable, so the azimuth stays open. |
| **Ambient at day** | **evidenced as a range, not as one value** | The shadowed stone wall in 15.46.13 is `(57.4, 58.1, 56.8)`; the sunlit paving beside it `(102.3, 96.0, 78.2)`. A shadow/non-shadow ratio of 0.60 with a neutral tint is what ambient × albedo must produce; the profile's `0.20 × (226,230,240)` gives 0.177–0.188, which fits when the wall albedo is darker than the paving. |
| **Fog** | **not image-verified** | The PoC's blocks span 160–240 units; the day fog starts at 300 and the night fog at 100 units. Within a 240-unit frame the fog contributes ≤ 10 %, so the screenshots cannot measure the fog colour. In 15.41.09 the far hills are `(120, 105, 95)`-lean, the recorded fog colour is `(97,118,138)` — a blue-grey; the difference is sky dome + haze, not a measured fog constant. **Open.** |
| **Gamma** | **evidenced as ≈ 1.0 for the day** | The PoC's day paving without post is `(99.4, 100.3, 66.9)`, the game `(102.3, 96.0, 78.2)` — Δ `(-2.9, +4.3, -11.3)`. A gamma of 1.01 (or any curve) is within that scatter. The client's `brightness=1.11` is *not* visible as a plain +0.11 in the day image; its mapping remains open. |

The day candidates are not one key: the warm sky and the ~38° shadow suggest the
keys next to the plateau (`0.275` `#FFEA99`, `0.75` `#FFEA99` at 0.25 alpha) rather
than the flat `0.31`/`0.65` midday keys. Without an in-game clock in the frame the
day fraction is not pinned; that is the missing input, not a missing image.

## 3. Night profile — what is now belegt

`0x1A000000` keys at `0x0ccc` (0.80), `0x0ffc` (0.835), `0x1194` (0.86), `0x000c`
(0.0); see [NIGHT.md](../../experimente/weltkarte/3d/poc-live/shader/NIGHT.md) for
the byte table. The measured night paving (PoC patch x 560–820, y 100–700 of
`bild-nacht-*-nah.png`; game patches on the unlit road of 15.17.22 and 15.17.40):

| Profile | PoC paving | Game paving | Δ to 15.17.40 | Δ to 15.17.22 |
|---|---|---|---|---|
| 0.80, no post | (60.3, 44.7, 36.3) | | +4.2, −10.2, −19.1 | −0.9, −14.4, −27.1 |
| 0.835, no post | (48.1, 42.8, 45.9) | | −8.0, −12.1, −9.5 | −13.1, −16.3, −17.5 |
| 0.86, no post | (26.9, 26.1, 32.9) | | −29.2, −28.8, −22.5 | −34.3, −33.0, −30.5 |
| 0.835 + post | (77.1, 71.8, 74.9) | | +21.0, +16.9, +19.5 | +15.9, +12.7, +11.5 |
| **0.86 + post** | **(55.8, 55.0, 61.8)** | 15.17.40 (56.1, 54.9, 55.4) / 15.17.22 (61.2, 59.1, 63.4) | **−0.3, +0.1, +6.4** | **−5.4, −4.1, −1.6** |

So the night shape (blue-lavender, N·L from the same direction) is right and the
absolute level picks the key: `0.86` with the assumed `+0.11` brightness lands
within 0.3–6.4 RGB on two different frames; `0.835` is then 17–21 too bright, and
without post 8–13 too dark. The day fits *without* post, so the `+0.11` mapping
cannot be right in both cases — one of the two is still an unverified uniform.
That is the cleanest statement the images allow.

## 4. Lanterns — belegt, and the one open runtime value

The gate block holds 16 light entities with day/night diffuse, intensity, range
and falloff (NIGHT.md). The gate lamp is a **point light**, `rgb(255,230,172)`,
intensity 0.6, range 13.0, falloff 0.3, day range 1.0 (off). The shader loop that
consumes them is the client's own and is wired in the PoC.

Measured: with the record's falloff used as the attenuation, the three lamps move
the night paving by **+1.1, +0.9, +0.5** RGB — invisible. The game's fire pool at
Tinnudir (15.14.36) is **+25…+42 / +16…+27 / +5…+19** RGB over the surrounding
paving (near patch `(152.3,124.8,106.1)`, far `(109.7,98.3,86.3)`). A diagnostic
render with the attenuation scaled by 0.1 (`?atten=0.1`, i.e. 0.03/0.01) gives a
visible warm patch, `(61.5,59.4,64.2)` in the pool against `(53.2,55.6,55.5)`
outside — +8.3/+3.8/+8.7, still smaller than the fire.

So: **the record's `m_fLightFalloff` (0.1–0.5) is not the shader's `w24`
attenuation.** The point light, its colour, range and night gating are belegt; the
mapping of the falloff value to the uniform is the remaining runtime value, and
it is bounded by the images to roughly 0.02–0.05.

## 5. Baked light masks

`Landblock_LightMap` and `Landblock_CeilingLightMap` exist as DataFile properties,
but the inspected Bree blocks carry no block-level property set, and the object
base passes of the gate block's materials bind no `Sampler_BakedLight`
([OBJECTS.md](../../experimente/weltkarte/3d/poc-live/shader/OBJECTS.md)). Nothing is
added to the PoC; for this scene no baked mask is evidenced.

## 6. Sky and water

- The PoC has no sky dome: the background is the distance fog colour. The game's
  night sky at the gate is `(54.6, 52.1, 56.7)`, the day haze `(140.5,135.7,100.9)`
  and `(184.1,153.0,121.8)` near the sun. The fog colour (`1,2,6` at night) is
  53 steps darker than the game sky, so **fog ≠ sky**. A sky dome or gradient is
  not in the data we read and was not invented.
- Tinnudir water: the images show a dark, brown-black lake with a faint warm
  reflection band and no visible wave detail at night. The shore is block
  `(99,140)`; the water surface is *not* in the terrain package and the PoC's
  water shard covers other lake blocks, so **no Tinnudir water render** is
  produced here. Next step: add `(99,139)–(100,140)` to `WASSER_BLOCKS` and export
  the water layer for that block group.

## 7. What the 29 images are good for

| Use | Images | Value |
|---|---|---|
| Night paving/gate colour | 15.17.22, 15.17.33, 15.17.40 | key selection 0.86 (+post), paving Δ ≤ 6 |
| Lantern/fire pool | 15.14.36, 15.18.13 | falloff mapping bounded (0.02–0.05), warm window colour |
| Night sky/dusk band | 15.15.11, 15.15.16, 15.17.52, 15.18.17 | sky not modelled; horizon colour described, not used |
| Night water | 15.15.01, 15.15.08, 15.15.11 | water needs a separate export |
| Day paving / timber | 15.46.13, 15.45.4x | day paving Δ ≤ 11, texture scale issue visible |
| Day sun/ambient | 15.46.13 | 38° elevation, shadow/light ratio 0.60 |
| Day sky/fog | 15.41.09, 15.18.06 | warm haze; fog not separable in 240 units |

Not usable for calibration: the UI-heavy chat frames, the icon bar, and every
patch covered by the HUD. All measured boxes avoid it; the patch overlay images
(`flecken-*.png`) document exactly what was measured.

## 8. Open items and next step

1. **Day fraction.** One screenshot with the client clock or `/time` in the UI
   pins the daylight key; without it the 0.275/0.31/0.75 choice stays open.
2. **Post mapping.** Decide whether `brightness=1.11` is an additive uniform, a
   device gamma ramp, or part of the bloom; today it is the only value that makes
   the night fit and the day overshoot.
3. **Lantern attenuation.** Fit `w24` against a known lamp-to-ground distance
   (one frame with a lamp and a measured stone grid); the images bound it to
   0.02–0.05, the record stores 0.1–0.5.
4. **Texture scale near view.** The day/night close-ups expose that the PoC's
   `c_TriplanarTextureScale = 200/u` makes one paving texel ≈ 1.3 units; the game
   resolves stones at that distance. This is a *scale* error, not a mip error,
   and it is what makes the near renders blurry.
5. **Fog and sky.** Both need a longer sight line than 240 units (a ridge or a
   water horizon) before the screenshots can measure them.
6. **Tinnudir water** export, as above.

The comparison images are `~/.cache/llb-weltkarte-poc-live/nacht/vergleich-nacht.png`
and `~/.cache/llb-weltkarte-poc-live/szene/vergleich-tag.png`; the number table is
`~/.cache/llb-weltkarte-poc-live/nacht/flaechen.json`.

## 9. Summary: data value vs image value

All numbers are mean RGB (0–255). “Data” is the client record fed through the
ported shader; “image” is the measured game patch; the last column is data minus
image in RGB steps.

| Quantity | Value from the data | Value from the image | Remaining difference |
|---|---|---|---|
| Night paving, key 0.835 | (48.1, 42.8, 45.9) | (56.1, 54.9, 55.4) / (61.2, 59.1, 63.4) | −8.0/−12.1/−9.5 and −13.1/−16.3/−17.5 |
| Night paving, key 0.86 | (26.9, 26.1, 32.9) | same | −29.2/−28.8/−22.5 |
| Night paving, key 0.86 + brightness +0.11 | (55.8, 55.0, 61.8) | same | **−0.3/+0.1/+6.4** and −5.4/−4.1/−1.6 |
| Night light colour | rgb(255,230,172), I 0.6 | warm lamp/fire pools, window light | colour consistent, attenuation see next row |
| Lantern effect on paving | +1.1/+0.9/+0.5 (range 13, falloff 0.3) | brazier pool +25…+42/+16…+27/+5…+19 | ≈ ×0.1 on the attenuation (fit 0.02–0.05) |
| Night fog colour | `(1,2,6)` at 0.835, `(7,9,18)` at 0.86 | night sky `(54.6,52.1,56.7)` | sky dome missing, +53 (fog is not the sky) |
| Day paving (plateau key) | (99.4, 100.3, 66.9) | (102.3,96.0,78.2) and (94.7,89.1,73.1) | −2.9/+4.3/−11.3 and +4.7/+11.2/−6.2 |
| Day grass (block 117/119 = farm) | (88.2, 91.2, 49.7) | (77.7, 69.5, 53.6) at 15.41.09 | +10.5/+21.7/−3.9 — different surfaces (green spring vs dry stalk), not a lighting measure |
| Day sun elevation | 46° (assumed atlas direction) | ≈ 38° from shadow/height 1.27 | ≈ 8° (azimuth open) |
| Day ambient | 0.20 × (226,230,240) = 0.177–0.188 | shadow/sun ratio 0.60 (wall 57.4,58.1,56.8 vs paving 102.3,96.0,78.2) | not separable without per-surface albedo; consistent in magnitude |
| Day fog | (97,118,138), near 300 / range 2500 | not measurable in a 240-unit frame | open |
| Gamma / brightness | 1.01 / 1.00 / +0.11 (UserPreferences) | day fits with no post, night needs +0.11 | mapping contradictory, open |

**Proven now.** The night ground colour and its blue-lavender cast come from the
client's own keys; key 0.86 plus the assumed brightness reproduces two game
frames within 0.3–6.4 steps, key 0.835 is the right shape but 8–13 too dark (or
17–21 too bright with post). The day ground is within 2.9/4.3/11.3 steps of the
plateau key. Lanterns are entity point lights with day/night colour, intensity,
range and falloff, consumed by the ported VS loop; their light is +1 RGB step with
the record's falloff, so the falloff → attenuation mapping is the single missing
runtime value for lamps (bounded to 0.02–0.05 by the images).

**Still open.** The day fraction (no clock in the frames), the sun azimuth, the
real fog constant (needs a longer sight line), the sky dome, the post mapping
(brightness +0.11 fits night, breaks day), and the near-view texture scale.
Tinnudir water is not rendered: the shore block `(99,140)` is known, the water
surface is not in the package.
