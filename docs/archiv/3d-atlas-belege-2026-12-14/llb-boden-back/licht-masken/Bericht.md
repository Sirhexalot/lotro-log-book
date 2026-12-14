# Gelände-Lichtmasken im Client — was vorhanden ist und was nicht

Stand 13.12.2026, rein lesende Prüfung im Arbeitsordner
`/Users/adrian/Developer/Lotro/lotro-log-book-weltkarte`, Zweig `experiment/weltkarte`.
Kein Commit, keine Datei im Repo geändert, kein Spiel-/DAT-Schreibzugriff, kein Server
gestartet (8840 nicht angefasst). Alle Zahlen stammen aus den lokalen Client-DATs unter
`~/Applications/Games/Der Herr der Ringe Online`, gelesen mit `llb.dat.archive.DatArchive`
und dem Projektleser `experimente/weltkarte/3d/build_boden.py`. Skripte:
`~/.cache/llb-boden-back/licht-masken/probe/01…24_*.py`, Bilder unter
`~/.cache/llb-boden-back/licht-masken/bilder/`.

## Kurzfassung

**Der Client hat für Gelände keine mitgelieferte Licht-, Schatten- oder AO-Textur.**
Es gibt nichts zu sampeln. Was existiert, ist eine A8-**Abdeckungsmaske** je Schicht
(Deckung der Schicht innerhalb des Blocks), und die ist bereits im Einsatz. Die lokale
Verschattung im Spiel entsteht aus dem Echtzeit-Schattenwurf (Schattenkarten-Sampler
`Sampler_LightShadowDepthTexture` / `…SplitMap` / `…CubeIndex1|2` sind in den
Gelände-Records deklariert) und aus Objekten/Bewuchs, nicht aus einer Blocktextur.
Der Weg ist damit **„eigene Verschattung backen“**, nicht „Client-Maske auslesen“.

Belegt durch vier unabhängige Prüfungen:

| Prüfung | Ergebnis |
|---|---|
| Texturslots der 9 Gelände-Records (`0x2B`) | `ColorAndGloss`, `ColorAndGloss2`, `TSNormal`, `TSNormal2`, Schattenkarten, `LightProjector` — **kein** `Sampler_BakedLight`, `Sampler_BakedShadow`, `Sampler_DirLightMaskAndAmbOcc`, kein Opacity-Sampler |
| Texturslots des Geländeblocks `0x80017A76` | Höhen (33×33), Schichttabelle, Indexpuffer, Basismatrix — **keine** Texturreferenz |
| Properties des Landblocks `0x80217A76` | `InteriorAmbientLight` (Farbe) und `Ambient_SoundEnum_BlockMapOverride` — **kein** `Landblock_LightMap` (0x7E3), kein `Landblock_CeilingLightMap` (0x7E2) |
| Schichtzeilen der Bodenmaterialtabelle `0x19000000` | genau zwei Texturen: Diffuse (+4) und Normal (+66); +86 ist ein Float (UV-Skala), keine Textur |

## 1. `0x28000002` — was der Record wirklich enthält

`0x28000002`, 26.135 B. Aufbau (belegt):

| Bereich | Inhalt |
|---|---|
| `+0x00` | Record-ID, `+0x04` `0x00848105` (Hash/Kennung, Rolle offen), `+0x08…+0x20` Kopfwerte |
| `+0x1B … +0x0C23` | 385 Einträge à 8 B (`u32 Wert`, `u32 Namensindex`), 7 B Rest |
| `+0x0C2A … +0x65FA` | Namenstabelle, 388 Einträge `<u32 Index><u8 Länge><Name>`, Ende exakt bei 26.106 |

Die Namenstabelle enthält **388 Namen**, davon 258 `Render_*`, 219 `Render_Mat_*` und
**194 `Render_Mat_Terrain_*`** (96 davon `…_Overlay_…`). Slot-Token in den 194 Namen:

| Token im Namen | Anzahl |
|---|---:|
| `_ColorTexSRT` | 72 |
| `_ColorAndGlossTexSRT` | 48 |
| `_ColorAndOpacityTexSRT` | 72 |
| `_TSNormalTexSRT` | 72 |
| `_TSNormalAndGlossTexSRT` | 48 |
| ohne jeden Normal-Slot | 74 |
| `_OpacityAlphaTex` | 96 |
| `_BakedLightTex` | 96 |
| `_EmissiveGlow` | 96 |
| `_Overlay` (zweischichtig) | 96 |
| Projektionsvarianten `XYProj`/`XZProj`/`YZProj` | je 64 |

**Wichtig — hier ist die Grenze der Belegbarkeit:** der Record enthält **keine
Texturreferenzen und keine Slot-Bindungstabelle je Vorlage**. Er trägt Namen plus ein
Wert-/Index-Tableau. Ob dieses Tableau „Vorlage → Shader“ ist, lässt sich **nicht**
belegen:

- die 194 Geländezeilen führen 194 verschiedene Werte (überwiegend `0x2B…`, aber auch
  `0x41…`, `0x2A…`, `0x20…` und `0x0E…`), während nur **9** Shader-Records überhaupt den
  Gelände-Konstantensatz tragen (s. §2);
- die Korrelation „Name enthält `_BakedLightTex`“ gegen „zugeordneter `0x2B`-Record
  enthält `Sampler_BakedLight`“ ergibt 59 / 34 / 50 / 40 (Name ohne·Record ohne /
  Name ohne·Record mit / Name mit·Record ohne / Name mit·Record mit) — kein Zusammenhang;
- 11 der 194 Werte sind gar keine lesbaren Records (10 × `0x41…`, 1 × `0x0E…`),
  `0x411ACAC2` existiert in keiner Texturarchivdatei.

**Ergebnis für Aufgabe 1:** die Slots sind nur über die **Namen** belegbar, nicht über
eine Bindungstabelle. Die Namen sagen, welche Slot-Kombinationen der Client *kennt* —
nicht, dass eine davon für Gelände eine Lichttextur bindet.

## 2. Welche `0x2B`-Records Gelände zeichnen

Belegt über den Gelände-Konstantensatz (`c_TriplanarTextureScale`,
`c_SnowBlendingEdgeFactor`, `c_SnowBlendingOpacity`, `c_ContiguousWorldBlockOffset`):
**genau 9 Records** tragen die ersten drei, 20 Records den Block-Offset allein
(die übrigen 11 sind Wasser/VFX, u. a. `2B0007FD` interaktives Wasser).

| Record | Bytes | `Sampler_BakedLight` | `BakedShadow` | `DirLightMaskAndAmbOcc` | Schattenkarten | ColorAndGloss | TSNormal |
|---|---:|---:|---:|---:|---:|---:|---:|
| `2B0009C7` | 1.458.366 | 0 | 0 | 0 | 48 / 32 / 32 / 16 | 148 | 122 |
| `2B0009CD` | 1.265.492 | 0 | 0 | 0 | 48 / 32 / 32 / 16 | 148 | 152 |
| `2B0009D1` | 1.268.455 | 0 | 0 | 0 | 48 / 32 / 32 / 16 | 148 | 115 |
| `2B0009D8` | 1.283.688 | 0 | 0 | 0 | 48 / 32 / 32 / 16 | 148 | 120 |
| `2B0009DD` | 1.351.671 | 0 | 0 | 0 | 48 / 32 / 32 / 16 | 148 | 122 |
| `2B000A0A` | 1.395.450 | 0 | 0 | 0 | 48 / 32 / 32 / 16 | 148 | 152 |
| `2B000A0B` | 1.410.019 | 0 | 0 | 0 | 48 / 32 / 32 / 16 | 148 | 152 |
| `2B000A1D` | 1.239.701 | 0 | 0 | 0 | 48 / 32 / 32 / 16 | 148 (`ColorAndDye`) | 123 (`TSNormalAndGloss`) |
| `2B000A96` | 1.442.309 | 0 | 0 | 0 | 48 / 32 / 32 / 16 | 148 | 122 |

(Schattenkarten = `Sampler_LightShadowDepthTexture` / `…SplitMapTexture` /
`…CubeIndex1Texture` / `…CubeIndex2Texture`.) Das sind **Laufzeit**-Schattenkarten, keine
mitgelieferte Textur; im GLSL-Text dieser Records werden sie nicht gelesen (die
GLSL-Permutationen decken den Tag-Pass ohne Schatten ab), deklariert sind sie.

Gegenprobe: 96 Records enthalten `Sampler_BakedLight`, 192 `Sampler_BakedShadow`,
2 `Sampler_DirLightMaskAndAmbOcc` (`2B00070E`, `2B00078E`). **Keiner davon** trägt
`c_TriplanarTextureScale`; es sind Objekt-/VFX-Shader (`2B0006F4`, `…6FA`, `…702`,
`…6FC`, `…707` mit `ColorAndOpacity` + `BakedLight` + `BakedShadow`, 120–258 KB).
Das deckt sich mit `poc-live/shader/OBJECTS.md`: auch die Bree-Objekte binden keine
`BakedLight`-Textur.

## 3. Die Prüfblöcke: welche Texturrecords tatsächlich gebunden sind

Prüfkamera steht auf **Block `bx 122 / by 118` = `0x80017A76`**, Landblock `0x80217A76`;
Nachbarn `bx 121` (`0x80017976`), `bx 123` (`0x80017B76`), `by 117` (`0x80017A75`),
`by 119` (`0x80017A77`). Je Block die stärksten Schichten mit ihrem Texturrecord
(oberste Mipstufe, alle vorhanden und lesbar):

| Block | Schicht | Flächen | Albedo-Record | Oberste Stufe | Bytes | Archiv |
|---|---|---:|---|---|---:|---|
| 122/118 | `Ground_Grass_Green_Yellow` | 1.690 | `40001109` | `4100A255` 1024² DXT1 | 524.288 | `client_highres.dat` |
| 122/118 | `Bottom_Layer_Grass_Farmland` | 1.198 | `40015178` | `410FE431` 1024² DXT3 | 1.048.576 | `client_highres.dat` |
| 122/118 | `Dirt_Plants_Patchy` | 864 | `40001119` | `4100A2E4` 1024² DXT1 | 524.288 | `client_highres.dat` |
| 122/118 | `Cliff_Farmland_Top` | 816 | `40019DB9` | `411A1DEA` 2048² DXT3 | 4.194.304 | `client_highres_aux_1.datx` |
| 121/118 | `Ground_Grass_Green_Farmland` | 2.004 | `40015178` | `410FE431` 1024² DXT3 | 1.048.576 | `client_highres.dat` |
| 121/118 | `Road_Dirt_Brown_A` | 454 | `40000E0F` | `41007B9F` 1024² DXT1 | 524.288 | `client_highres.dat` |
| 123/118 | `Ground_Grass_Shire_Green_C` | 794 | `4000119A` | `4100A094` 1024² DXT1 | 524.288 | `client_highres.dat` |
| 122/117 | `Dirt_Evendim_Lakebed_Mud` | 714 | `400011B6` | `4100A18D` 1024² DXT1 | 524.288 | `client_highres.dat` |
| 122/119 | `Cliff_Farmland_Top` | 744 | `40019DB9` | `411A1DEA` 2048² DXT3 | 4.194.304 | `client_highres_aux_1.datx` |

Das sind die Slots **ColorAndGloss** (Diffuse) und **TSNormal** (Normal, in der
`0x19`-Zeile bei +66). Ein dritter Slot existiert nicht: die Zeilen von `0x19000000`
(1.098 Materialien) tragen bei +4 die Diffuse und bei +66 die Normaltextur; `+86`
sieht wie ein `0x41`-Record aus, ist aber ein Float (`0x41000000` = 8.0,
`0x41800000` = 16.0, nur 11 verschiedene Werte über 1.001 Zeilen) = UV-Skala.

**Eine Licht-, Schatten- oder AO-Textur ist an keinem der geprüften Slots gebunden.**
Der Vollständigkeit halber die beiden einzigen weiteren Texturkandidaten, die der
Client für Gelände mitbringt, und warum sie keine Lichtmasken sind:

- **Regions-Oberfläche** aus `0x0F000000`+0x08 → `4100000F` (512², BGR, 786.432 B) bzw.
  `410D9AE6` (512², 1.048.576 B) für die Regionen 2/3/4/5/6/14. Beide sind
  **Texturatlas-Seiten**: der größte Teil der Fläche ist schwarz, darin wenige
  Materialkacheln (Grauwert-Mittel 19,2 bzw. 9,8; Hochpass 0,92 bzw. 1,46). `4100000F`
  wird von 147 Records referenziert, u. a. Wasser- und Decal-Shadern. Kein Gelände-Sampler liest sie.
  Export: `bilder/region-1-4100000F.png`, `bilder/region-2-410D9AE6.png`.
- **`Landblock_LightMap` (Property `0x000007E3`, Typ 20)** und `Landblock_CeilingLightMap`
  (`0x000007E2`) existieren im Property-Register, sind aber an keinem Block gesetzt;
  die geprüften Landblocks tragen nur `InteriorAmbientLight` (Farbe, z. B. 122/118 =
  `(57,50,54)`, 123/118 = `(51,62,74)`, 121/118, 122/117 und 122/119 gar nicht) und den
  Sound-Override. Eine Flächen-/Verlaufsinformation steckt darin nicht.

## 4. Die Masken, die es gibt: A8-Abdeckung je Schicht

Export je Block (`bilder/`): `maske-118_122-4100EE08.png` (Block 122/118, Maske der
stärksten Schicht, ×4 nächster Nachbar), `maske-118_121-4100EBCE.png`,
`maske-118_123-4100EF7F.png`, `maske-119_122-4100EE16.png`,
`maske-117_122-4100EDFB.png` (dort hat die stärkste Schicht
`Bottom_Layer_Grass_Farmland` gar keine Maske, die nächste schon), dazu die Albedos
(`albedo-118_122-4100A255.png` usw.).

Befund über die **49 Bree-Blöcke** (by 115…121 × bx 116…122):

| Kennzahl | Wert |
|---|---|
| Blöcke mit mindestens einer Schichtmaske | **47 / 49** |
| verschiedene Masken-Records in diesen Blöcken | 564 |
| Auflösungen | 128² A8 = 16.384 B (496×), 256² A8 = 65.536 B (56×), 512² A8 = 262.144 B (12×) |
| alle im Client vorhanden und lesbar | ja, `client_surface.dat` |
| gepoolte Werte (alle Masken, n = 14.942.208) | Mittel 21,6, Spanne 0…255, **88,88 % = 0**, 6,42 % ≥ 240 |
| Histogramm (16 Klassen à 16) | 13.280.141 · 81.576 · 66.362 · 58.885 · 55.489 · 56.253 · 58.349 · 59.156 · 51.507 · 40.529 · 36.225 · 35.167 · 33.664 · 33.892 · 35.892 · 959.121 |
| Auflösung relativ zu unserem Blockbild | 128² = **1/8 je Achse** (1/64 Fläche) unseres 1024²-Kernblocks, 1/4 des 512er-Rings, 1/2 der 256er-Fernstufe |

Beispielblock 122/118 (13 gezeichnete Schichten, 12 Masken): `4100EE08` (Gras,
1.690 Flächen) Mittel 156,3, Spanne 0…255, 52,2 % voll; `4100EE09` Mittel 31,2;
`4100EE13` (Fels) Mittel 28,0. Die Masken beschreiben also **Deckung**, nicht Helligkeit —
ein hoher Mittelwert heißt „diese Schicht liegt hier flächig“, nicht „hier ist es hell“.

## 5. Kleinster Weg im Gelände-Shader

Da keine Client-Lichtmaske existiert, sind es zwei Wege; der erste kostet **0 Byte**:

**(A) Schatten in das vorhandene Blockbild backen (0 Byte, empfohlen).**
Unser Kernblockbild ist 1024² pro Block (`~/.cache/llb-weltkarte-3d/welt/boden/r1/`,
`version.json`: 1.158 Blöcke = 49 Kern @1024, 1.109 Ring @512, 1.158 fern @256). Der
Atlas backt nur Schichten; Objekte und Bäume liegen als eigene Ebene darüber. Wird der
vorhandene Schattenwurf des Welt-Viewers (`uShadowNear/Far`, Belege in
`~/.cache/llb-weltkarte-3d/probe_terrain_shadow.js`, `terrain-shadowfactor.png`,
`shadow-terrain-only.png`) beim Backen mitgerechnet, verschwindet der Unterschied ohne
neuen Kanal, ohne neue UV-Zuordnung, ohne Ladezeit. Faktor: Multiplikation des bereits
berechneten `lit`-Terms mit dem Schattenfaktor (0…1), also `lit *= shadow`.

**(B) Eigene A8-Verschattungsmaske je Block (neuer Kanal).**
Form wie die Client-Maske, gleiche UV-Zuordnung wie das Blockbild (eine planare
0…1-Abbildung über den Block, wie beim Bodenbild), 128² = vier Texel je Geländezelle
(Block = 32×32 Zellen). Im Shader: `lit *= mix(1.0, m.a, k)` mit `k` als Stärke
(0,5–0,8 sinnvoll), im Fernpfad optional nur `m.a`.

| Kosten | pro Block | 1 Region (1.158 Blöcke) | 7 Regionen |
|---|---:|---:|---:|
| A8 roh 128² | 16.384 B | 18,1 MiB | 126,7 MiB |
| PNG | 4.761 B | 5,3 MiB | 36,8 MiB |
| WebP verlustfrei | 3.988 B | 4,4 MiB | 30,8 MiB |
| WebP q80 | 1.830 B | 2,0 MiB | 14,1 MiB |

(128²-Maske `4100EE08` tatsächlich kodiert.) Die Datenmenge für sieben Regionen ist
damit abschätzbar, **wenn** je Region ähnlich viele Blöcke gebacken werden wie in
Region 1; unser Bodenpaket existiert derzeit nur für Region 1 (1.158 Blöcke), eine
Blockzahl je Region liegt nicht vor. Bei 256² statt 128² vervierfacht sich alles
(65.536 B roh, 72,5 MiB je Region).

Ein Hinweis zur Größenordnung: unser Kernblockbild hat bei 128 px einen mittleren
Hochpass von **2,22** (`bilder/vergleich-118_122.png`, linke Kachel); der Bericht
`licht-und-gras` nennt 1,8–2,3× mehr Hochpassenergie im Radar. Weg (A) zielt auf genau
diese Größe, weil dort echte Schattenkanten ins Bild kommen und nicht nur Rauschen.

## 6. Geprüfte Record-IDs (Gegenbeleg)

`0x2B0009C7`, `0x2B0009CD`, `0x2B0009D1`, `0x2B0009D8`, `0x2B0009DD`, `0x2B000A0A`,
`0x2B000A0B`, `0x2B000A1D`, `0x2B000A96` — je 0 Treffer für `Sampler_BakedLight`,
`Sampler_BakedShadow`, `Sampler_DirLightMaskAndAmbOcc`, `Sampler_ColorAndOpacity`,
`Sampler_OpacityAlpha`.
`0x2B00070E`, `0x2B00078E` — die einzigen Records mit `Sampler_DirLightMaskAndAmbOcc`
(je 300 Treffer), beide Objekt-Shader ohne Geländekonstanten.
96 Records mit `Sampler_BakedLight` — keiner mit `c_TriplanarTextureScale`.
`0x28000002` — 194 Geländenamen, keine Texturreferenz je Vorlage.
`0x80017A76`, `0x80017976`, `0x80017B76`, `0x80017A75`, `0x80017A77` — Blockrecords
ohne Texturreferenz.
`0x80217A76`, `0x80217976`, `0x80217B76`, `0x80217A75`, `0x80217A77` — Landblocks ohne
`Landblock_LightMap`.
`0x19000000` (+ `…0001`, `…0002`, `…0007`) — Schichtzeilen mit genau zwei Texturen.
`0x4100000F`, `0x410D9AE6` — Regionstexturen, Atlas-Seiten, keine Lichtmasken.
`4100EE08`, `4100EE09`, `4100EE0D`, `4100EBCE`, `4100EF7F`, `4100EE16`, `4100EDFB` — die
Abdeckungsmasken der Prüfblöcke (128² A8), die einzigen per-Block-Masken.

## 7. Offen

- Die Bedeutung der 385 Wert-/Indexzeilen in `0x28000002` bleibt offen; damit ist
  „Vorlage → Shader-Record“ nicht belegt. Für die Frage nach einer Geländelichtmaske
  ist das nicht entscheidend, weil die 9 Gelände-Records selbst keine Licht-Slots
  deklarieren.
- `InteriorAmbientLight` je Landblock (zwei der fünf geprüften Blöcke) ist eine Farbe;
  ob der Client sie auch für Außenblöcke verwendet, ist nicht belegt.
- Ob die 96 `_BakedLightTex`-Vorlagen im Spiel überhaupt gezeichnet werden, ist offen.
  Sollten sie gezeichnet werden, müsste der zugehörige Shader einen `BakedLight`-Sampler
  deklarieren; unter den Gelände-Records tut das keiner.
- Die Schatten-Permutationen der Gelände-Records liegen nur als DXBC/D3D9 vor, nicht als
  GLSL-Text; „das Gelände liest die Schattenkarte im Pixel-Pass“ ist damit aus den
  Sampler-Deklarationen und `c_ShadowMapFadeParameters`/`c_ShadowMapQuality` belegt,
  nicht aus GLSL-Zeilen.
