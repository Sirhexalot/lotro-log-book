# Wegschlamm: Textur, Farbe und Projektion

**Befund:** Die exportierte PNG ist pixelgleich mit der richtigen, braunen Schlammtextur. Der Prototyp mischt Client- mit Atlas-Einheiten und dreht seine Projektionsachsen im falschen Koordinatensystem. Damit tastet er einen viel zu großen, falsch ausgerichteten Fleck ab. Die 43 Draws und 139.456 Dreiecke belegen nur die Draw-Aufrufe; welche Fragmente sichtbar waren, wurde hier nicht gemessen.

`DID+…` sind Byteoffsets im entpackten DAT-Record; EXE-Adressen sind VAs (`lotroclient.exe`, `.text`-Dateioffset = VA − `0x400C00`).

## 1. Was in 4100AFB3 steckt

`client_highres.dat:4100AFB3`: `+0x08/+0x0C` = 512 × 512, `+0x10` = `44 58 54 33` (DXT3/BC2, explizites 4-Bit-Alpha), `+0x14` = 262.144 Payload-Bytes ab `+0x18`. Alle 262.144 Pixel gemessen: mittleres RGB **107,54 / 86,65 / 58,84**, für `A>0` **108,72 / 87,38 / 59,95**. Kein sichtbarer Pixel ist exakt grau; die braune Farbe steckt im RGB. Alpha zeichnet einen unregelmäßigen Schlammfleck mit weichem Rand; die vier äußersten Pixelreihen/-spalten haben durchgehend Alpha 0. Mitte `(256,256)` = `(121,94,63,255)`.

```text
A          0     17   34   51   68   85  102  119  136  153  170  187  204  221  238    255
Pixel 108789  10361 5779 4342 3610 3213 2978 2864 2809 2879 3019 3283 3830 4922 7919  91547
```

**41,50 %** volltransparent, **34,92 %** vollopak, mittleres Alpha **117,51/255**. ASCII: Mittel je 32×32 Pixel in Texturreihenfolge; Skala ` .:-=+*#%@` in zehn gleichen Stufen von 0 bis 255. Helligkeit = `0,299R + 0,587G + 0,114B`, ohne Alpha-Gewichtung.

```text
Alpha               Helligkeit
|   .:.          |  |:---------------|
|   +%*+:        |  |:---------------|
|  .#@@@#.       |  |----------------|
| .+@@@@%.       |  |----------------|
| .%@@@@@#%%-    |  |----------------|
| :%@@@@@@@@%:   |  |--------------:-|
| .*@@@@@@@@@+.  |  |----------------|
|  +@@@@@@@@@@#= |  |----------------|
|  -@@@@@@@@@@@* |  |----------------|
| .*@@@@@@@@@@@* |  |----------------|
| .%@@@@@@@@@@*. |  |----------------|
| .#@@@@@@@@@:   |  |-::-------------|
|  .-+*@@@@@=    |  |----------------|
|     .#@@@@:    |  |----------------|
|      -#%%%.    |  |--:-----------:-|
|                |  |----------------|
```

## 2. Farbquelle und PS-Blöcke

`client_general.dat:2B000760`: GLSL-VS `+0x10DC`, `+0x10B5` benennt `c_MaterialDiffuseColor` (`vs_c11`); `+0x1417` setzt `V = VertexRGBA * MaterialRGBA`. Materialdefault `(1,1,1,1)` bei `+0x129`, kein Farboverride in `30000DD4`. Die Dekalvorlage `client_gamelogic.dat:47000B49+0x3E` führt `0xB4 DecalVolume_ColorAndOpacity`, Wert **`FFFFFFFF`** bei `+0x46`, also Weiß/vollopak für diese Vorlage.

GLSL-PS ab `+0x167F`: ein Sample bei `+0x17BE`, RGB-Multiplikation mit `V.rgb` bei `+0x18D2`, Faktor **2** und Distanznebel bei `+0x18F6–0x1961`, Ausgabe bei `+0x1993`. Formel: `mix(2 * Texel.rgb * V.rgb, FogColor, FogFactor)`. DXBC bestätigt es: VS `+0x02E1`, Farb-`mul` bei `+0x08DD`; PS `+0x0981` (SHDR `+0x0D6D`), Sample `+0x0DD5`, RGB-`mul`/Verdopplung `+0x0E41/+0x0E5D`, Nebel `+0x0E79/+0x0EB1`. Farbe kommt also aus der Textur, moduliert über Vertex- und Materialfarbe.

## 3. Alpha und Schwelle

`FragAlpha = Texel.a * Vertex.a * Material.a` (`2B000760+0x1417/+0x18B4`, DXBC `+0x0E25`); gespeicherter Blend `SRCALPHA, INVSRCALPHA, ADD` (`+0x19E6 = 05 06 01`). Der PS verwirft **vor** der Multiplikation, wenn `Texel.a ≤ c_AlphaTestThreshold` (GLSL `+0x17F8/+0x1881`, DXBC `+0x0DF9/+0x0E19`). Das Materialflag `+0x19EC = 00` schaltet den Test aus; `+0x19F1` speichert zwar **0,9**, aber die EXE setzt bei abgeschaltetem Flag je nach Pfad **0 oder −1** (VA `0xC17699–0xC176E6`). Effektiv also höchstens komplett transparente Texel verwerfen; kein Cutout bei 0,9 (auch nicht bei 0,8 aus dem Shaderkopf).

## 4. UV und kleinster Fix

`X,Y,Z` sind die mit der Client-Quaternion rotierten lokalen Achsen in `(Ost,Nord,Höhe)`. Projektion entlang `+Y`, Zentrum `C = A + Y·sy/2`; `sx,sy,sz` sind volle OrthoScale-Kanten (`client_cell_1.dat:80217475+0x11EB`, **8,400014** je Achse). Für den beschnittenen Empfängerpunkt **vor** dem Normalenversatz:

```text
u = 0,5 + dot(P−C, X)/sx
v = 1 − (0,5 − dot(P−C, Z)/sz) = 0,5 + dot(P−C, Z)/sz
```

EXE VA `0xC21215–0xC212A3` (Zentrum), `0xC1CA42–0xC1CA5D` (Kehrwerte), `0xC1CDC4–0xC1CE4B` (UV), `0xC1CFD2–0xC1D009` (`0,008 × N` danach, in Client-Einheiten). Der VS reicht UV unverändert durch (`2B000760+0x15E4`). **Sampler U/V = WRAP (`REPEAT`)**: `2B000760+0x0F71/+0x0F72` (DXBC-Pass) bzw. `+0x19C2/+0x19C3` (GLSL) = `01 01`; Loader VA `0xC49DD1–0xC49E1E` schreibt die zwei Bytes, VA `0xCF387B–0xCF38E4` leitet sie direkt an D3D9 `ADDRESSU=1`/`ADDRESSV=2` weiter, Wert `1 = D3DTADDRESS_WRAP`. Innerhalb des beschnittenen Volumens läuft jede Achse einmal von 0 bis 1; kein Kacheln über die Empfängerfläche.

**Zuerst den Projektionsraum korrigieren.** `build_dekals.py:39–50` speichert den Anker als `(Ost/200,Höhe/400,Nord/200)` mit Atlas-Ursprung, lässt aber Quaternion und OrthoScale in Client-Einheiten. `welt/welt.js:7886–7927` addiert und skalar­multipliziert beides direkt im Atlas und verwendet `0,008` als Atlas-Versatz (bei flachem Boden **400×** zu groß). Beim Beispiel `0117475000000022` ist der horizontale Suchrahmen damit **11,666 × 9,150** Atlas-Einheiten statt **0,05833 × 0,05630**. Kleinste Korrektur: Atlas-Empfängerpunkte per `Dclient=(200·ΔatlasX,200·ΔatlasZ,400·ΔatlasY)` zurück in Client-Einheiten holen, Zentrum, Beschnitt und UV dort berechnen; den Client-Normalenversatz ebenfalls erst danach in Atlas-Einheiten übertragen. Die Suchbox aus den acht korrekt transformierten Ecken bilden. Das bestehende Raster mit Schritt **0,25** (`welt.js:7907`) ist dann gröber als der ganze Fleck: am gezeichneten Terrainraster bzw. an dessen Empfängerdreiecken schneiden, statt ein grobes Quad darüberzulegen. Für Materialtreue die oben belegte Modulation übernehmen (`welt.js:7813–7818` hat derzeit ein eigenes Lichtmodell und gibt unverändertes Texel-Alpha aus).

Der Fehler im Projektionsraum erklärt den falschen Maßstab und die falsch liegende Textur; ein reproduzierbarer visueller Nachweis fehlt. Der Beispielanker liegt sogar auf `Ground_Grass_Shire_Green_C` (`client_cell_1.dat:80017475+0x159C`); die in `regeln.md` geprüften Weglagen dieser Probe schneiden das korrekte Volumen nicht. Ein exakt auf der Straße sichtbarer Fleck ist dort daher kein belastbares Abnahmekriterium.

## 5. Ist die Texturkette richtig?

Ja. `client_gamelogic.dat:47000B49+0x1A → 310007B7`; der **22-Byte**-Pass `client_general.dat:310007B7+0x04 → 2B000760`, `+0x10 → 30000DD4`. Die **27-Byte**-Parameterstufe nennt bei `+0x04` genau **einen** Parameter (`0x0BB8` ab `+0x08`, vier Nutzbytes) mit `40001317` bei `+0x12`; der PS sampelt nur `s0` (`Sampler_ColorAndOpacity`, `2B000760+0x0A39`). `40001317+0x05` zählt **acht Mipstufen**; die Referenzen `+0x09–0x28` (`4100AFB3…4100AFBA`) ergeben **512, 256, 128, 64, 32, 16, 8, 4** px je Achse, alle DXT3. Es gibt keine zweite Schmutztextur in diesem Pass.
*** End Patch
