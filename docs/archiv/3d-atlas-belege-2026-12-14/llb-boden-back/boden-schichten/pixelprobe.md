# Pixelprobe Schichten: Stimmt die Blend-Annahme?

14.12.2026 · rein offline (Python/PIL, DAT `client_cell_1.dat` + `client_general.dat`, Schichten-Paket `~/.cache/llb-boden4/welt/schichten` = Inhalt v3 ohne BakedShadow), **kein Browser, kein Server, 8840 nicht angefasst**. Messdaten: `pixelprobe-final.json`, `grasprobe.json`; Skripte `pixelprobe.py`, `finalprobe.py`, `grasprobe.py`.

## Was gerechnet wurde

- Licht wie im Schichten-Shader: `lit = srgbZuLinear(albedo) * clamp(ambient + hemi*n.y + d*sun, 0, 1)`, `col = linearZuSrgb(lit + lit)`, Sonne 0,55, Ambient 0,20·(226,230,240)/255, hemi 0, Licht `normalize([-0.568,0.616,-0.545])`; **ohne** BakedShadow und ohne Material-DiffuseColorScale.
- Schichtzeilen aus `index.json` (Reihenfolge gespeichert), Albedo aus den KTX-Mipketten (DXT1/3, gegen DAT-Dekodierung bytegleich geprüft), A8-Masken aus `masken/a8-*.bin` bilinear mit `vMaskUv=(i/32,j/32)`, UV `uEff/vEff·(cos·clientX−sin·clientY, …)`, Textur-LOD aus Bildschirmableitung, 8-Bit-Blending nach jeder Schicht.
- Raster-ID aus `block.basis[j*32+i]` (32×32-Raster je Block).
- Vergleichsflächen nach Material/Raster im genannten Block gewählt (Gras in `122_118`, Weg/Dirt in `122_119`, Fels/Cliff in `120_119`); die alten Stufe-3/4-Bildschirmboxen lagen teils in Nachbarblöcken (z. B. die Grasbox bei y=600 in `122_117`).
- Spielreferenz (saubere Boxen aus `stufe4.md`, `spielbilder.json`): Gras `[110,50, 116,82, 66,02]` (Y′ 111,81), Weg `[88,81, 81,58, 56,64]` (Y′ 81,32), Fels `[115,03, 97,53, 66,40]` (Y′ 99,00).

## Blend-Annahmen

| Annahme | Formel | Ergebnis | Urteil |
|---|---|---|---|
| **A** | `dst = src·a + dst·(1−a)` | Gras −20,6 % Y′ (linear −39 %, Faktor 1,64), Weg +5,1 %, Fels −1,4 % | beste der fünf; Weg/Fels getroffen, Gras bleibt zu dunkel |
| **B** | wie A, aber `a²` | Gras −21,1 %, Weg +3,1 %, Fels −3,0 % | leicht dunkler bei Teiltransparenz, rettet Gras nicht |
| **C** | Alpha-Test `a>0`, oberste Schicht überschreibt | Gras −18,6 %, Weg +11,1 %, Fels +2,0 % | hellt Fels/Gras etwas, überschießt Weg, falsche Materialkanten |
| **D** | wie A, Maske vorher sRGB-dekodiert | Gras −21,1 %, Weg +2,9 %, Fels −3,2 % | praktisch B (Teilmasken wirken wie kleineres Alpha), rettet Gras nicht |
| **E** | additiv `dst += src·a` | Gras +85,9 %, Weg +207,2 %, Fels +107,6 % | völlig überbelichtet, ausgeschlossen |

### Mittlere Farbe je Annahme (RGB 8-Bit, Y′-Abweichung gegen Spiel)

| Fläche (n) | Spiel | A | B | C | D | E |
|---|---|---|---|---|---|---|
| Gras `122_118` (639) | 110,50/116,82/66,02 | 86,56/93,50/48,08 · **−20,6 %** | 85,16/93,21/48,54 · −21,1 % | 93,65/94,55/48,37 · −18,6 % | 84,99/93,17/48,59 · −21,1 % | 204,6/216,6/130,3 · +85,9 % |
| Weg/Dirt `122_119` (175) | 88,81/81,58/56,64 | 100,96/83,80/56,55 · **+5,1 %** | 96,38/83,12/53,69 · +3,1 % | 109,47/87,44/62,41 · +11,1 % | 95,65/83,14/53,31 · +2,9 % | 252,86/253,5/204,66 · +207,2 % |
| Fels/Cliff `120_119` (280) | 115,03/97,53/66,40 | 113,10/96,62/61,90 · **−1,4 %** | 108,72/95,83/61,15 · −3,0 % | 120,95/98,82/63,21 · +2,0 % | 108,08/95,75/61,06 · −3,2 % | 215,55/207,76/153,81 · +107,6 % |

## 5 Einzelpixel mit Schichtdaten

`raster` = Basismaterial-ID/Namen aus dem 32×32-Raster; `a` = A8-Maskenwert (0..1); `tex` = Albedo-Textur am Punkt (8-Bit); `col` = beleuchtete Schicht.

| Pixel | Block / Zelle / raster | Schichten (mid, Albedo-DID, Maske, a, tex → col) | A | B | C | D | E |
|---|---|---|---|---|---|---|---|
| W1 `(670,390)` | `122_118` / (20,30) / **1** `Ground_Grass_Green_Yellow` | mid0 `40015178` ohne Maske a=1 `[72,8;89,3;47,8]`→`[75,92,50]`; mid1 `40001109` `4100EE08` a=0,8267 `[100,2;93,0;45,9]`→`[103,96,48]`; mid40 `4000119A` `4100EE0A` a=0,2705 `[103,4;105,4;37,4]`→`[107,109,39]` | 100,99,46 | 95,96,48 | 107,109,39 | 94,96,48 | 255,255,166 |
| W2 `(670,470)` | `122_118` / (23,18) / **0** `Bottom_Layer_Grass_Farmland` | mid0 a=1 `[76,6;93,9;51,6]`→`[80,98,55]`; mid1 `40001109` `4100EE08` a=0,8063 `[95,2;87,6;43,3]`→`[99,92,46]`; mid40 a=0,0055 | 95,93,48 | 92,94,49 | 105,107,37 | 92,94,49 | 255,255,158 |
| Weg1 `(549,730)` | `122_119` / (31,4) / **5** `Dirt_Brown_A` | mid1 `40001109` `4100EE15` a=1 →`[102,93,49]`; mid2 `40015178` `4100EE16` a=0; mid3 `40001119` `4100EE1A` a=1 →`[124,100,71]`; mid5 `40000E0F` `4100EE1B` a=0,9789 →`[64,52,32]`; mid270 `4000111E` `4100EE1F` a=0,6984 →`[105,74,54]` | 93,68,48 | 86,64,44 | 105,74,54 | 84,63,43 | 255,255,254 |
| Weg2 `(567,709)` | `122_119` / (30,5) / **5** `Dirt_Brown_A` | mid1 a=1 →`[105,97,50]`; mid2 a=0,2572 →`[74,94,48]`; mid3 a=0,9966 →`[120,101,70]`; mid5 a=0,8918 →`[64,54,35]`; mid270 a=0,9284 →`[105,74,54]`; mid272 `4000111E` `4100EE21` a=0,4335 →`[105,74,54]` | 103,73,53 | 102,73,52 | 105,74,54 | 102,73,52 | 255,255,255 |
| F1 `(561,474)` | `120_119` / (31,27) / **13** `Cliff_Farmland_Top` | mid0 `40015178` a=1 →`[63,80,43]`; mid1 `40001109` `411C46B5` a=0,0012; mid66 `400011AE` `4100EB36` a=0; mid11 `40019DB9` `4100EB3B` a=0,3297 →`[93,71,41]`; mid13 `40019DB9` `4100EB3D` a=0,4744 →`[102,83,55]` | 87,80,48 | 74,80,46 | 102,83,55 | 73,80,45 | 223,227,138 |

## Befund

**Keine Annahme reproduziert alle drei Flächen.** A ist die beste: Weg (+5,1 %) und Fels (−1,4 % Y′) passen, aber Gras bleibt mit −20,6 % Y′ (linear −39 %, Faktor 1,64) deutlich zu dunkel. B und D ändern Gras praktisch nicht (die Grasmasken sind dort nahe 1 bzw. Albedo identisch) und dunkeln nur teiltransparente Overlays leicht ab; C hellt Fels/Gras nur wenig und überhellt Weg; E ist additiv klar falsch (+86 bis +207 %).

**Der fehlende reale Faktor ist nicht das Blending und nicht der Masken-Farbraum** (D ≈ B, kein Gewinn). Er liegt in der Helligkeit/Farbe des Albedos bzw. der Beleuchtung: Gras bräuchte linear ~1,64 und zudem mehr Rot (Spiel/A: R 1,28, G 1,25, B 1,37), während Weg mit A schon eher zu rot ist (R +13,7 %) und Fels fast exakt sitzt. Ein globaler Licht-/Gamma-Faktor würde den Weg überhellen; reines „Albedo nicht sRGB-dekodieren“ (Textur-Gamma) ergäbe für Gras ~[149,164,122] und damit ein viel zu helles, entsättigtes Bild. Übrig bleibt **Vertexlicht/gebackenes Gebietslicht bzw. eine material-/gebietsabhängige Farbtönung oder ein anderes Grasmaterial** (Material-DiffuseColorScale/BakedShadow waren ausgeschlossen); die verglichene Spiel-Grasfläche ist zudem eine First-Person-Aufnahme mit Grasbüscheln/Bewuchs, kein identischer Block.

## Kleinste Änderung im Shader

Da **keine** Blend-Annahme passt, wird keine Blend-Änderung vorgeschlagen: die aktuelle Zeile (`albedo = srgbZuLinear(t.rgb) * schatten; lit = albedo * clamp(...); col = linearZuSrgb(lit + lit);` in `welt.js` Stufe 4 Z. 7835–7837, Alpha/Blend Z. 7828 bzw. `gl.blendFunc(SRC_ALPHA, ONE_MINUS_SRC_ALPHA)` Z. 3968) bleibt unverändert. Eine belegte Korrektur müsste am fehlenden Licht/Albedo ansetzen, nicht an der Blend-Formel.
