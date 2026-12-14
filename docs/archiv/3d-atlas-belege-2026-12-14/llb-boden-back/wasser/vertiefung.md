# Wasser vertieft: Tiefenverlauf, Ufersaum, Wellen, Fresnel (13.12.2026)

Ergänzt `Bericht.md`. Nur gelesen, nichts geändert, kein Commit, kein Server, keine Ports.

**Kurzantwort vorab:** Die *Oberflächen*-Formeln (Wellennormalen, Brechung/Spiegelung,
Fresnel, Specular, Overbright und ihre Reihenfolge) sind aus dem lesbaren GLSL-Pixel-Shader
des Appearance-Overrides `2B0000A8` **belegt** (Block `@+0xa622`). Der **Tiefenverlauf und der
Ufersaum** liegen dagegen in einem Programm, das den `DepthStencil`-Sampler nutzt und nur als
kompiliertes D3D-Bytecode (kein GLSL-Quelltext) vorliegt — deren *genaue* Formel (Kanal,
Linearisierung, smoothstep-Grenzen) ist aus den Daten **nicht belegt** (kein lesbarer Shader,
kein Disassembler in der Umgebung). Belegt sind dort nur die Konstanten und ihre Werte.

---

## 1. Konstantentabelle vollständig — Name → Offset → Größe → Namens-Hash

Gelesen aus der `MaterialShaderConstants`-Tabelle des ersten Programms von `2B0000A8`
(`client_general.dat`, Einträge à 24 Byte: `hash u32 | offset u32 | size u32 | 0 | typ u32
(float=0x314, vec4=0x7dc) | 0`; erste Tabelle bei Datei-Offset `+0x109e`, Namen ab `+0x130e`).
Die Offsets decken exakt die in der Aufgabe genannten (48/96/128/144/148/152) — **belegt**.

| # | Konstante | Offset (Byte) | Größe | Namens-Hash |
|---|---|---|---|---|
| 1 | c_WaterNormal0SpeedU | 0 | float | 0x06d0 |
| 2 | c_WaterNormal0SpeedV | 4 | float | 0x06e5 |
| 3 | c_WaterNormal1SpeedU | 8 | float | 0x06fa |
| 4 | c_WaterNormal1SpeedV | 12 | float | 0x070f |
| 5 | c_WaterNormal2SpeedU | 16 | float | 0x0724 |
| 6 | c_WaterNormal2SpeedV | 20 | float | 0x0739 |
| 7 | c_WaterNormal0Scale | 24 | float | 0x074e |
| 8 | c_WaterNormal1Scale | 28 | float | 0x0762 |
| 9 | c_WaterNormal2Scale | 32 | float | 0x0776 |
| 10 | c_WaterWaveAmplitude | 36 | float | 0x078a |
| 11 | c_WaterWaveFrequency | 40 | float | 0x079f |
| 12 | c_WaterWaveSpeed | 44 | float | 0x07b4 |
| 13 | **c_WaterSpecularColor** | **48** | vec4 | 0x07c5 |
| 14 | c_WaterSpecularPower | 64 | float | 0x07ec |
| 15 | c_WaterRefractionBumpDistortionAmount | 68 | float | 0x0801 |
| 16 | c_WaterReflectionBumpDistortionAmount | 72 | float | 0x0827 |
| 17 | c_WaterFresnelExponent | 76 | float | 0x084d |
| 18 | c_WaterFresnelBias | 80 | float | 0x0864 |
| 19 | c_WaterOverbrightAmount | 84 | float | 0x0877 |
| 20 | **c_WaterColor** | **96** | vec4 | 0x088f |
| 21 | c_WaterFakeSpecularThreshold | 112 | float | 0x089c |
| 22 | c_WaterFogAmount | 116 | float | 0x08b9 |
| 23 | **c_WaterFogColor** | **128** | vec4 | 0x08ca |
| 24 | **c_WaterShorelineMaxDepth** | **144** | float | 0x08da |
| 25 | **c_WaterFogMinDepth** | **148** | float | 0x08f3 |
| 26 | **c_WaterFogDepthFactor** | **152** | float | 0x0906 |

Wichtig: Der **Namens-Hash** (0x06d0…0x0906) ist **nicht** der Appearance-Key des
Parameter-Records (0x07d0…0x07db). Das sind zwei getrennte Hash-Räume: der Namens-Hash
identifiziert die Konstanten-Deklaration im Shader, der Appearance-Key den Material-Instanz-
Parameter. Die Verbindung steht in der Appearance-Instanz (Datei `200011B3`, binär, Key
`10001134`), nicht im Shader-Record selbst.

## 2. Werte aus `30006BA7` (der gebundene Appearance-Override, 29 Einträge)

Vollständig geparster Record (`client_general.dat`, Key → Typ → Wert), **belegt**:

**Vektoren (vec4):**

| Key | Wert (linear RGBA) | RGB 8-bit | Zuordnung |
|---|---|---|---|
| 0x07d0 | (0.286 / 0.251 / 0.200 / 0.556) | 73 / 64 / 51 | gemeinsame Diffuse-Konstante (Override; Default in allen Wasser-Shadern identisch (0.447/0.556/0.654)) |
| **0x07d6** | (0.294 / 0.329 / 0.369 / 1.0) | 75 / 84 / 94 | **c_WaterSpecularColor** (Specular-Kandidat, dunkler Blaugrau) |
| **0x07d9** | (0.784 / 0.792 / 0.812 / **0.942**) | 200 / 202 / 207 | **c_WaterColor** (Kandidat, α=0,94 = das Appearance-α der Physik) |
| 0x07da | (0.137 / 0.149 / 0.149 / 1.0) | 35 / 38 / 38 | **c_WaterFogColor** (Kandidat, dunkel) |
| 0x07db | (0.753 / 0.773 / 0.804 / 1.0) | 192 / 197 / 205 | diffuser/Reflexions-Kandidat (hell) |

**Skalare (float), 23 Stück:**

| Key | Wert | Key | Wert | Key | Wert |
|---|---|---|---|---|---|
| 0x0414 | 0.0 | 0x0421 | 0.005 | 0x042b | 0.175 |
| 0x0415 | 0.0 | 0x0422 | 0.01 | 0x042c | 1.0 |
| 0x0416 | 0.0 | 0x0423 | 0.015 | 0x0492 | 1.0 |
| 0x0417 | 0.03 | 0x0424 | 0.001 | 0x0493 | 2.0 |
| 0x0418 | 0.075 | 0x0425 | −0.01 | 0x0495 | 0.007 |
| 0x041a | 0.3 | 0x0426 | −0.0125 | | |
| 0x041b | 10.0 | 0x0427 | 10.0 | | |
| 0x041e | 800.0 | 0x0428 | 1.0 | | |
| | | 0x042a | 0.9 | | |

**Textur:** Key `0x0bc3` → `40000DDD` (NormalTexture).

**Zur Key→Name-Zuordnung der Skalare** (ehrlich): die genaue Zuordnung einzelner Key-Werte zu
`c_WaterShorelineMaxDepth`/`c_WaterFogMinDepth`/`c_WaterFogDepthFactor` bzw. zu den
Normal-/Wellen-Konstanten ist **nicht strukturell belegt** — die Bindungsliste liegt in der
binären Appearance-Instanz `200011B3`, nicht im Shader. Gesichert ist nur die *Zahl der*
Skalare (23 Schlüssel ↔ 23 float-Konstanten) und die Vec4-Zuordnung per **Wertsemantik**
(gestützt, nicht bewiesen). Deshalb stehen über den Skalaren nur die Werte, keine Namen; nur
wo die Formel (Abschnitt 3) eine Rolle quantitativ festnagelt (z. B. SpecularPower groß ~10²),
ist der Kandidat benannt.

## 3. Formeln aus dem PS `2B0000A8` (Block `@+0xa622`, GLSL)

Sampler dieses Programms: `ps_s0` = **NormalTexture** (3 Scroll-Samples), `ps_s1` =
**FrameBufferTexture** (Brechung), `ps_s2` = **ReflectionTexture** (Spiegelung).
Register `ps_c0…ps_c14` über `ps_uniforms_vec4[15]`. Kein `DepthStencil` in *diesem* Block.

### 3.1 Wellennormalen — **Textur, nicht prozedural** (belegt)

```
n2 = 2·(s0@t0.zw − 0.5)
n1 = 2·(s0@t0.xy − 0.5) + n2
n0 = 2·(s0@t1.xy − 0.5) + n1          // Gewichtung Sample0:Sample1:Sample2 ≈ 2:2:1
N  = normalize(n0)                     // ps_r0.xyz = ps_r1.xyz · (1/sqrt(dot(…)))
```
Die Normalen kommen aus **drei** Samples derselben Normal-Textur an drei UVs (`t0.xy`, `t0.zw`,
`t1.xy`), ungleich gewichtet summiert und normalisiert. Das **Scrollen** steckt in den
Vertex-Texcoords: der VS (Block `@+0x9130`) trägt `c_WaterNormal*Speed × Zeit` auf die UVs
(dort `cos/sin`, `vs_uniforms_vec4[28]`); der PS sieht nur das Ergebnis. `c_WaterWave*` sind
die **Vertex-Welle** (Amplitude/Frequenz/Speed der Flächenauslenkung), kein Teil der
Normalen-Faltung im PS.

### 3.2 Brechung / Spiegelung (belegt)

```
reflect/refract-Weltnormal M  = (dot(N,t4), dot(N,t5), dot(N,t6))   // Tangentenrahmen
refractUV = ProjektionsUV + M.xz · c4.x        // c4 = c_WaterRefractionBumpDistortionAmount
reflectUV = ProjektionsUV + M.xz · c3.x        // c3 = c_WaterReflectionBumpDistortionAmount
refraction = texture(s1, refractUV)
reflection = texture(s2, reflectUV + (0.003))  // ps_c16.x = 0.003
```

### 3.3 Abstandsausblendung der Spiegelung (belegt, aber **kein** Wasser-Tiefenverlauf)

```
dist          = |viewVec|                    // aus 1/ps_r2.w, ps_r2.w = inversesqrt(dot(t3,t3))
reflectionFall = clamp((dist − 5.0) · 0.1, 0, 1)   // ps_c16 = (0.003, 4.0, −5.0, 0.1) HARTCODIERT
```
Das ist eine **entfernungsabhängige** Ausblendung der Spiegelung (nahe = mehr Spiegelung),
**kein** Tiefenverlauf gegen den Grund. `c_WaterFogMinDepth`/`c_WaterFogDepthFactor` werden in
diesem PS **nicht** benutzt.

### 3.4 Fresnel (belegt) — Schlick, **kein** expliziter Brechungsindex

```
NdotV    = |dot(normalize(viewDir), N)|
fresnel  = c5.x + (1 − c5.x) · pow(1 − NdotV, c6.x)
           c5 = c_WaterFresnelBias, c6 = c_WaterFresnelExponent     // ps_c5/ps_c6
```
Schlick-Näherung: `F0 = c_WaterFresnelBias`, Exponent `c_WaterFresnelExponent`. Ein
Brechungsindex (IOR) kommt **nicht** vor; die Rolle des Luft→Wasser-Reflexionsgrads bei
senkrechtem Blick übernimmt der Bias.

### 3.5 Specular + Fake-Specular (belegt)

```
fake   = (clamp(N.xy − c11.x, 0, 1) · 4.0).x + (…).y        // c11 = c_WaterFakeSpecularThreshold, ×ps_c16.y
R      = normalize(viewDir − eyePos)                        // ps_c1 = c_WorldSpaceEyeOrigin
spec   = pow(clamp(dot(R, N), 0, 1), c7.x)                  // c7 = c_WaterSpecularPower
```

### 3.6 Reihenfolge der Terme (belegt, PS-Blöcke als Registerfolge)

```
1. vegetationmix = refractFarbe (mit c13/c12/c14 getönt, mit reflectionFall skaliert)
2. mix          = mix(vegetationmix, reflection, fresnel)      // Fresnel mischt Spiegelung über Brechung
3. mix         *= c10.xyz                                     // c_WaterColor (Tint)
4. endfarb      = mix · c9.x                                   // c_WaterOverbrightAmount
                + (spec + fake) · c2.xyz · c8.xyz              // c_WaterFogColor · c_WaterSpecularColor
5. endfarb      = mix(endfarb, Sekundärfarbe(v1), v1.w)        // Overbright-Übergabe
6. alpha        = c0.w
```
Kurz: `WaterColor · (Brechung↔Spiegelung per Fresnel) · Overbright + (Spec+Fake)·FogColor·SpecularColor`.

### 3.7 Tiefenverlauf / Ufersaum — **Formel nicht belegt**

`c_WaterShorelineMaxDepth`/`c_WaterFogMinDepth`/`c_WaterFogDepthFactor` sind als Konstanten
belegt, werden aber **nicht** vom lesbaren Oberflächen-PS benutzt. Sie gehören zu dem Programm
mit dem `Sampler_DepthStencilTexture` (bei den 4-/5-Sampler-Programmen, Namen ab `+0x21e7`/
`+0x4eec`; zusätzlich als `c_WaterShorelineColor` ab `+0x75ca`). Dieses Programm liegt **nur
als DXBC** vor (kein `#version 110`-Block, kein GLSL-Quelltext). Welcher DepthStencil-Kanal
gelesen, wie linearisiert und mit welchen smoothstep-Grenzen ist damit **nicht belegt**; ein
Disassembler (dxc/fxc/spirv-*) ist in der Umgebung nicht vorhanden. Kein Improvisieren:
draufzählen ist der falsche Weg, deshalb bleibt die Formel offen.

## 4. Ist-Stand unseres Renderers (`experimente/weltkarte/3d/welt/welt.js`)

- **Wasser-Flachfarbe:** `welt.js:6721–6737` — `albedo = uWater.rgb`, dann
  `beleuchtung = clamp(uAmbient + uHemi·N.y + NdotL·uSun)`, `lit = albedo·beleuchtung`,
  `lit = lit·(2−uWaterOn)` (Wasser überspringt das 2×-Overbright), sRGB-Encode, danach nur
  Distanznebel `fog = smoothstep(uFogNear, uFogFar, vDist)`, Alpha `uWater.a`.
- **Wasser-Quelle:** `meshWasser` `welt.js:1291–1305` (Klasse 7 + Material-Farbe aus dem Pool),
  Uniform-Schreiben `welt.js:1996–1998`, Deklaration `welt.js:6665`, Locs `6770–6771`.
- **Vorhandene Off-Screen-Ziele:**
  - **Schatten-Tiefenkarten** (lichtraum, für Sonnen-Schatten): `welt.js:6839–6863`
    (`DEPTH_COMPONENT24`, `s.size`), Render `6947–6965`. Das ist **Lichtperspektive**, nicht
    die Kamera-Szenentiefe, die Wasser bräuchte.
  - **Temporäres RGBA-Offscreen** `welt.js:5741–5777` nur für die Bild-Schärfung (Vorverarbeitung),
    keine persistente Szenen-Farbkopie.
- **Was fehlt:**
  1. **Szenen-Tiefentextur in Kameraperspektive** — nicht vorhanden. Die Szene rendert direkt
     in den Canvas-Standard-Framebuffer; dessen Depth-Buffer wird nicht als Textur gebunden.
  2. **Kopie der opaken Farbe** für Brechung — nicht vorhanden.
  3. **Spiegelungsquelle** (gespiegelter Szenen-Render) — nicht vorhanden.

Damit ist die heutige Wasserfläche: **Flachfarbe + Beleuchtung + Distanznebel**. Von der
belegten Oberflächen-Pipeline fehlen Wellennormalen, Fresnel, Brechung, Spiegelung; vom
Tiefen-Verhalten Tiefenverlauf und Ufersaum ganz.

## 5. Aufwand / Wirkung und Baureihenfolge

Ohne Import eines neu anzulegenden Passes machbar:

| Teil | neuer Pass nötig? | Aufwand | Wirkung allein |
|---|---|---|---|
| **Fresnel** (N·V) | **nein** (Kamera+Fflachnormale vorhanden) | klein (reine PS-Rechnung) | mäßig ohne Spiegelung zum Mischen |
| **Wellennormalen** (Normalscroll) | **nein** (Normal-Textur `40000DDD` + Scroll, PS-beleuchtung) | mittel (Textur laden, UV-Scroll) | mäßig (Rippel-Licht), Teich lokal eben |
| **Tiefenverlauf/Ufersaum** | **ja** (Szenentiefe in Kameraperspektive) | hoch | **am stärksten**: Uferring + dunklere Mitte |
| **Brechung** | ja (Farbkopie opak) | mittel–hoch | mittel (schlammiger Grund verzerrt) |
| **Spiegelung** | ja (gespiegelter Re-Render) | am höchsten | hoch, aber nur bei stiller Oberfläche |

Kosten konkret (laut `fahrt.json` zog der Teichblick ~185 k Dreiecke / ~64 Draws):
- **Tiefenverlauf/Ufersaum:** ein zusätzlicher Depth-only-Vorpass der opaken Sichtszene
  (~184 k Dreiecke, vergleichbar mit dem bestehenden Schattenpass, der das aus Lichtperspektive
  bereits tut) + 1 Tiefentextur in Bildauflösung (DEPTH_COMPONENT24, bei 1920×1080 ≈ 8 MB).
  Danach im Wasser-PS: `wassertiefe = szenenTiefe − wasserTiefe`, Ufer-/Fogfaktor aus
  `c_WaterShorelineMaxDepth`/`c_WaterFogMinDepth`/`c_WaterFogDepthFactor`.
- **Brechung:** 1 opake Farbtextur + 1 Resolve/Kopie nach dem opaken Pass.
- **Spiegelung:** 1 zusätzlicher Szenen-Durchgang (gespiegelt) → etwa noch einmal die Sichtszene.

Eine genaue Millisekundenzahl ist **ohne Bau nicht messbar**; die Dreiecks-/Draw-Zahlen oben
sind die belegten Ausgangswerte.

Empfohlene Reihenfolge (Wirkung pro Aufwand):

1. **Tiefenverlauf + Ufersaum zuerst** — stärkster sichtbarer Schritt (der Teich bekommt Ufer
   und Tiefenstaffelung), benötigt nur *einen* neuen Vorpass, und die Konstanten
   (`c_WaterShorelineMaxDepth`@144 = Key 0x0492, `c_WaterFogMinDepth`@148 = 0x0493,
   `c_WaterFogDepthFactor`@152 = 0x0495) samt Werten liegen vor. Aber: solange die DXBC-Formel
   nicht belegt ist, nur mit **als offen benannter** Form ansetzen, keine erfundenen Grenzen.
2. **Fresnel** praktisch gratis dazunehmen (hat mit dem neuen Vorpass erst dann Sinn, wenn es
   etwas zu mischen gibt — mit Brechung in Schritt 4).
3. **Wellennormalen** (Normal-Textur) für Rippel-Licht.
4. **Brechung** (Farbkopie).
5. **Spiegelung** zuletzt (teuerster Pass).

## 6. Belegt / nicht belegt im Überblick

| Teil | Status | Grund |
|---|---|---|
| Konstantentabelle (Name→Offset→Größe→Namens-Hash) | **belegt** | `MaterialShaderConstants`-Tabelle in `2B0000A8` (`+0x109e`) |
| Werte in `30006BA7` (Key→Typ→Wert) | **belegt** | Parameter-Record vollständig geparst |
| Vec4-Farbzuordnung (Specular/Water/Fog, α=0,94) | belegt („Kandidat“, stark) | Wertsemantik + α=0,94 = Appearance-α; strukturelle Bindung liegt in `200011B3`, nicht ausgelesen |
| Skalar-Key→Name (welche 0x04xx-Konstante welche) | **nicht belegt** | Bindungsliste nur in binärer Appearance-Instanz `200011B3` |
| Wellennormalen (Textur, 3 Samples, Scroll) | **belegt** | PS `@+0xa622`, Zeilenreihenfolge |
| Brechung/Spiegelung (UV-Perturbation) | **belegt** | PS `@+0xa622` |
| Fresnel (Schlick, F0=Bias, kein IOR) | **belegt** | PS `@+0xa622` |
| Reihenfolge der Terme | **belegt** | PS `@+0xa622` |
| Tiefenverlauf-Formel (DepthStencil-Kanal, Linearisierung, smoothstep) | **nicht belegt** | nur DXBC, kein GLSL, kein Disassembler |
| Ufersaum-Formel | **nicht belegt** | dito |
| Ist-Stand Renderer (kein Szenen-Tiefentextur/Farbkopie/Spiegelung) | **belegt** | `welt.js:6721–6737`, `6839–6863`, `5741–5777`, `1991–1998` |
| Laufzeitkosten (ms) | **nicht messbar** ohne Bau | nur belegte Dreiecks-/Draw-Zahlen (`fahrt.json`: ~185 k ≈ 64 Draws am Teichblick) |

## Reproduktion

```bash
cd ~/Developer/Lotro/lotro-dat-exporter
PYTHONPATH=. python3 -B - <<'PY'
from pathlib import Path
from llb.dat.archive import DatArchive
CLIENT = Path.home() / 'Applications/Games/Der Herr der Ringe Online'
with DatArchive(CLIENT / 'client_general.dat') as g:
    print(len(g.read(0x2B0000A8)), len(g.read(0x30006BA7)), len(g.read(0x30000A6C)))
PY
```
