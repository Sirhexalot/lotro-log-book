# Boden aus Schichten und Masken: Beleg aus dem LOTRO-Client

14.12.2026 · DAT-Offsets zählen ab Beginn des entpackten Records; EXE-Offsets ab Beginn der Datei (`lotroclient.exe`, Win32, `5004.0071.5497.4027`). Blockkoordinaten sind `(bx, by)`, Region 1.

## 1. Maskenbedeutung

Ein Wort des 32×32-Rasters enthält **genau eine regionale Material-ID als Little-Endian-`u16`**. Es ist weder ein Bitfeld noch ein Paar von 8-Bit-Schichtindizes. Die ID schlägt in `client_general.dat:19000000` nach (`0F000000 +0x006A` verweist auf diese Tabelle). Die getrennte 17-Byte-Blockzeile enthält dieselbe Material-ID bei `+0`, ihre optionale Masken-DID bei `+4` und den Dreiecksbereich bei `+0x09/+0x0B`. Die Überlagerung kommt aus mehreren solchen Zeilen mit eigener Geometrie und A8-Deckung, nicht aus weiteren Bits des Rasterworts.

| Block in `client_cell_1.dat` | Zwei echte Rasterwerte | Gegenprobe: Schicht und Textur |
|---|---|---|
| Bree-Stadt `(118,117)`, `80017675` | Sentinel `+0x7E7C: 84 00`; Zelle 0 `+0x7E7E: A3 02` → **675** (684 von 1.024 Zellen); Zelle 16 `+0x7E9E: 02 00` → **2** (253). | Es gibt nur **10** Blockzeilen; 675 kann keine lokale Zeilennummer sein. Material 675 `Dirt_Bree` steht in Blockzeile `+0x11CA` mit Maske `41134A3E` und 1.958 Dreiecken; `19000000 +0x1D87C` → Albedo `40018390`. Material 2 bei `+0x1175` → `4100E895`, 1.336 Dreiecke; `19000000 +0x020D` → `40015178`. In Zelle 0 treffen in der Rechenprobe **beide** Zeilen die Mitte, obwohl das Raster dort nur 675 nennt. |
| Wiese `(122,118)`, `80017A76` | Sentinel `+0xBEA1: 84 00`; Zelle 0 `+0xBEA3: 00 00` → **0** (229 von 1.024); Zelle 528 `+0xC2C3: 01 00` → **1** (388). | Material 0 `Bottom_Layer_Grass_Farmland`, Blockzeile `+0x1164`, ohne A8, 1.198 Dreiecke; `19000000 +0x002C` → `40015178`. Material 1 `Ground_Grass_Green_Yellow`, Blockzeile `+0x1175`, A8 `4100EE08`, 1.690 Dreiecke; `19000000 +0x011B` → `40001109`. In Zelle 0 treffen in der Rechenprobe die Zeilen mit IDs **0 und 2** die Mitte. Ein Rasterwert 0 bedeutet also weder „leer“ noch „keine Schicht“. |
| A8-Maske aus der Wiesenzeile | `client_surface.dat:4100EE08 +0x08`: 128 × 128, `+0x10`: Format `0x1C`, `+0x14`: 16.384 Byte. | 1 Byte Deckung je Texel ab `+0x18`, Werte 0–255 (Mittel 156,3). Das native Format- und Alpha-Verhalten ist unten belegt. |

Vorhandene Strukturbelege: [Bündelregel](../buendel-regel/Bericht.md#3-die-felder-die-tatsächlich-trennen) für Raster und Layerzeilen, [A8-Vorarbeit](../licht-masken/Bericht.md#4-die-masken-die-es-gibt-a8-abdeckung-je-schicht) für die Maskenbilder.

## 2. Renderpfad und Blend

| Schritt | Beleg aus Clientdatei und Record |
|---|---|
| Basis- und Overlay-Programm | [`LandscapeMesh`-Selektor](../engine/Bericht.md): `lotroclient.exe +0x83982E…+0x8398DE`, belegt für **192** Varianten. Zwei Beispiele unter gleichen übrigen XY-Merkmalen: ohne Overlay `0x180` → Schlüssel `0x094`, `client_general.dat:28000002 +0x0537` → **`2B000732`**, `Render_Mat_Terrain_XYProj_ColorTexSRT`; mit Overlay `0x190` → `0x025`, `28000002 +0x0157` → **`2B000768`**, `Render_Mat_Terrain_Overlay_XYProj_ColorTexSRT_OpacityAlphaTex`. Die Beispiele sind konkrete Vorlagen, keine zur Laufzeit mitgeschnittenen Bree-Draws. |
| Bindung der A8-Maske | `lotroclient.exe +0x83A26A…+0x83A2D1` holt den Maskenverweis aus `Schichtzeile+4` und gibt ihn an den Vorlagenpfad weiter. `+0x838D90…+0x838D96` lädt ihn über die Terrain-Maskenroutine; diese akzeptiert Format **`0x1C`** (`+0x83862D`, Fehlermeldung zu A8 bei `+0x11F8D80`). Das geladene Texturobjekt hängt die Engine bei `+0x839B9B…+0x839BBE` unter Schlüssel **`0x0BCC`** ein; der Overlay-Record `2B000768` führt diesen Texturparameter bei `+0x08DE`. GLSL und `ps_2_0` zeigen dieselbe Slotfolge: Farbe `s0`, `Sampler_OpacityAlpha` **`s1`**, `Sampler_BakedShadow` `s2` (`2B000768 +0x1928/+0x193C/+0x1914`; GLSL-Samplerliste `+0x1A4D4`). |
| Reihenfolge | Der Win32-Client geht im nachgewiesenen Schichtpfad **in der gespeicherten Zeilenreihenfolge** vor: Nachschlag der Material-ID bei EXE `+0x83A1AD…+0x83A1BD`, Indexbereich ab `+0x83A1E1`, Passanlage bei `+0x83A2D1/+0x83A2FA`, nächste Zeile bei `+0x83A326/+0x83A336` (Stride `0x14` im Speicher, 17 B im DAT). In allen zehn Stichproben sind die Zeilen mit Dreiecken im Tiefenfeld aufsteigend. Beispiel `80017A76`: Material 0 dann 1 dann 2 (`+0x1164/+0x1175/+0x1186`), Tiefe `2 → 14 → 15` in `19000000 +0x0028/+0x0117/+0x0209`. Das ist kein Beleg für ein zusätzliches Sortieren im Client. |
| Deckungsformel | Im GLSL-PS `2B000768 +0x1A500` wird **`a = texture2D(s1, MaskenUV).a`** bei `+0x1A778` gelesen. `+0x1A7B2…+0x1A83B` verwirft bei `a ≤ c_AlphaTestThreshold.x` (Konstante `−1` bei `+0x1A53A`; der separate Clipping-Test liegt bei `+0x1A808`). Der verbleibende Quellalpha ist **`a × c_MaterialDiffuseTimesAmbientLight.w`** (`+0x1A892`, Ausgabe bei `+0x1A9E6`). Das belegt die Deckung des Overlays. Die feste Framebuffer-Blendfunktion des Clients ist damit noch nicht gelesen; `dst = src·α + dst·(1−α)` ist im Atlas implementiert, hier kein zusätzlicher Clientbefund. |

## 3. Vollständigkeit: zehn Stichproben

Geprüft wurden **sämtliche** Material-IDs im Basisraster und alle Materialzeilen, auch solche ohne Dreiecke: `19000000` → Albedo-Gruppe `0x40` → vorhandene und dekodierbare Oberflächen-Mips in den sieben Texturarchiven. `Tabelle/Raster` sind Offsets im angegebenen Cell-Record; `A8` zählt ausschließlich nicht-null Masken an Zeilen mit Dreiecken. Die Schichten je Zellmitte sind eine Kontrollmessung: Treffer im gespeicherten Dreieck und bilinear gesampeltes A8 > 0, ohne Basisbeitrag oder Laufzeit-Alpha-Test. `k:n` bedeutet `n` Zellen mit `k` Treffern; das Basisraster trägt in jeder Probe zusätzlich eine ID je Zelle.

| Probe | Block und Record | Tabelle / Raster | Albedo: Zeilen aufgelöst | A8: referenziert und vorhanden | Dreiecksschichten je Zellmitte `k:n` |
|---|---|---|---:|---:|---|
| Bree-Stadt | 118/117 `80017675` | `+0x1160 / +0x7E7E` | 10/10 | 9/9 | 1:393, 2:480, 3:81, 4:39, 5:28, 6:3 |
| Bree-Stadt | 119/117 `80017775` | `+0x1160 / +0xA1C8` | 14/14 | 10/10 | 1:292, 2:361, 3:189, 4:114, 5:54, 6:14 |
| Wiese | 122/118 `80017A76` | `+0x1160 / +0xBEA3` | 13/13 | 12/12 | 1:173, 2:335, 3:307, 4:99, 5:82, 6:23, 7:5 |
| Wiese | 123/118 `80017B76` | `+0x1160 / +0xB361` | 15/15 | 13/13 | 1:60, 2:263, 3:474, 4:165, 5:53, 6:9 |
| Alter Wald | 111/113 `80016F71` | `+0x1160 / +0x222A` | 6/6 | 4/4 | 0:854, 1:146, 2:22, 3:2 |
| Alter Wald | 112/112 `80017070` | `+0x1160 / +0x1AAA` | 6/6 | 2/2 | 0:901, 1:123 |
| Oststraße | 116/118 `80017476` | `+0x1160 / +0xA890` | 18/18 | 15/15 | 1:284, 2:299, 3:263, 4:111, 5:43, 6:24 |
| Grünweg | 116/122 `8001747A` | `+0x1160 / +0xA1B4` | 10/10 | 7/7 | 1:121, 2:491, 3:282, 4:108, 5:21, 6:1 |
| Boden am Bree-Teich | 120/120 `80017878` | `+0x1160 / +0xAD83` | 17/17 | 11/11 | 1:298, 2:342, 3:184, 4:108, 5:81, 6:10, 7:1 |
| Boden am Westsee | 115/122 `8001737A` | `+0x1160 / +0x7C81` | 9/9 | 5/5 | 1:296, 2:468, 3:232, 4:28 |

**118/118 Albedo-Zeilen, 50 verschiedene Material-IDs, 449/449 Albedo-Mips und 276/276 referenzierte Normal-Mips dekodierbar.** Alle 10.240 Rasterzellen lösen auf; keine Raster-ID kommt ohne passende Tabellenzeile vor. Alle **88/88** Masken an den **98** Dreiecksschichten sind vorhanden. In beiden Waldblöcken zeigt Material 29 `Ground_OldForest_Forest_Floor` die Bedeutung der Basis: bei je `+0x1186` stehen Flag 1 und 0 gespeicherte Dreiecke, das Raster nennt 29 in 1.018 bzw. 1.011 Zellen; beide A8s (`4100DE34`, `4100DF8A`) existieren, Albedo `19000000 +0x1BE6` → `40001138 +0x09` → `client_highres.dat:41009D24`.

**15 nicht auflösbare A8-Verweise** wurden zusätzlich gegen alle **33** installierten `client_*.dat`/`.datx`-Verzeichnisse geprüft. Jede dieser Zeilen hat **Flag 0, `faces=0` und null Vorkommen ihrer ID im Basisraster des jeweiligen Blocks**; der belegte Indexzweig überspringt solche Null-Dreiecks-Zeilen (`lotroclient.exe +0x83A1E1/+0x83A1E7`). Damit fehlt keine Textur einer indizierten Schicht. Die Namen, Zeilenoffsets und Masken-DIDs:

| Cell-Record | Zeilenoffset, Materialname, fehlende A8-DID |
|---|---|
| `80017775` | `+0x1197` `Dirt_Mud` → `4119809A`; `+0x1230` `Cover_Fo_Snow` → `4119809B`; `+0x1241` `Cliff_Eregion_Ravine_TopYY` → `4119809C` |
| `80017B76` | `+0x11A8` `Ground_Grass_Shire_Green_A` → `41198151` |
| `80017070` | `+0x1197` `Dirt_Mud_Marsh` → `41197EDF`; `+0x11A8` `Road_Dirt_Light` → `41197EE0` |
| `80017476` | `+0x1186` `Ground_Grass_Shire_Green_A` → `41197FD3` |
| `8001747A` | `+0x11CA` `Road_Mud_Dark` → `41197FDA` |
| `80017878` | `+0x11A8` `Dirt_Riverbed_Silty` → `411980D1`; `+0x11EC` `Road_Mud_Dark` → `411980D2`; `+0x120E` `Cliff_LoneLands_EW` → `411C46EB`; `+0x121F` `Cliff_LoneLands_NS` → `411C46EE`; `+0x1230` `Cliff_LoneLands_Top` → `411C46E0` |
| `8001737A` | `+0x1175` `Ground_Grass_Shire_Green_C` → `41197F9A`; `+0x1186` `Ground_Grass_Shire_Green_B` → `41197F9B` |

**Urteil: Der Geländeboden ist nach dem vereinbarten Stichprobenkriterium aus Basisraster, Materialschichten und A8-Masken baubar: Die Maskenbedeutung ist belegt, jede indizierte Schicht in allen zehn Blöcken löst auf.** Das Urteil gilt für den Boden einschließlich des Untergrunds der beiden Gewässer; die [Wasseroberflächen](../wasser-befund/Bericht.md) haben einen eigenen Renderpfad, und die Stichprobe belegt keine pixelgleiche Nachbildung des Client-Framebuffers.
*** End Patch
