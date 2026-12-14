# Bree: Bodenvorlagen je Schicht und die drei Messkanten

**An der Kante mit 28,58 RGB-Stufen bei voller Deckung wechselt der Materialstapel nachweislich. Ein Wechsel der Client-Vorlage für dieselbe Schicht ist dort nicht belegt.** Das Farmlandgras `2` hat links Dreiecke an 16 der 32 Messpositionen und dort jeweils natives Masken-Alpha **255**. Rechts steht dieselbe Material-ID samt Maske in der Blocktabelle, jedoch mit **0 Dreiecken**. Die zehn beidseits aktiven Materialien haben unter der XY-Annahme beidseits dieselben Vorlagenkandidaten. Der Inhaltswechsel ist damit lokalisiert; wie viel er zu den 28,58 Stufen beiträgt und welche Vorlage der Spielclient tatsächlich bindet, lässt sich offline aus diesen Daten nicht bestimmen.

## A. Was in den Block- und Materialzeilen steht

Koordinaten immer **`(bx,by)`**; die Record-ID kodiert `0x8001XXYY`. Die frühere Schreibweise `118_122` in `licht-masken/bloecke.json` ist **`by_bx`** und bezeichnet `80017A76`, also `(122,118)`. Beide Lesarten der angefragten Koordinaten sind unten enthalten. Die Stichprobe umfasst die Gegend um das Kameraziel (`bx ≈ 119,5`, `by ≈ 117,2`), die drei Messkanten sowie diese vier Koordinaten.

- `client_cell_1.dat`: Schichttabellen an Recordoffset **`0x1160`**; 17 Byte je Zeile `<u32 Material, u32 Maske, u8 Flag, u16 Indexstart, u16 Dreiecke, u16 Low, u16 Span>`. Indexfenster gegen `Low/Span` geprüft. **240** Zeilen in **16** Blöcken; **204** haben Dreiecke. Zeilen mit 0 Dreiecken bleiben im Export nachvollziehbar, zählen aber nicht als aktive Schicht.
- `client_general.dat`, `19000000`: **48** referenzierte Materialzeilen, alle mit 90 Byte Tail nach dem Namen. Tail-Felder (Offsets dezimal): `+0` Schichtreihenfolge, `+4` Diffuse-DID, `+8…+35` Texturkoordinaten/Transformation, `+36` Projektionsachse (`1/2/3`), `+40…+43` kleine Einzelbytes, `+45` bei vier Zeilen Float-Muster (`0,11` bzw. `0,20`), `+66` Normal-DID oder null, `+86` spätes Float-/UV-Feld (`8,0` in 37 Zeilen; u. a. auch `0,0`, `15,0`, `70,0`). Die unbekannten Felder und Zwischenbytes sind in [Materialien.tsv](Materialien.tsv) mit Rohwerten und Recordoffset enthalten. `+70…+75` ist durchgehend null. Weder `+45` noch `+86` ist ein identifizierter Selektorwert.
- Vergleich: `m1` (`Ground_Grass_Green_Yellow`, Tail `0x117`) hat Diffuse `40001109`, Normal `0`, `+40 = 00 00 00 00`; `m2` (`Ground_Grass_Green_Farmland`, `0x209`) hat Diffuse `40015178`, Normal `40015179` **bei demselben `+40`**. `m13` (`Cliff_Farmland_Top`, `0xCBD`): `40019DB9` / `40019DBA`, `+40 = 00 00 01 00`; `m678` (`Cliff_Bree_Top`, `0x1D9BD`): `4001838F` / `40018391`, `+40 = 00 01 01 00`. Alle vier stehen auf Projektionswert `3`. `m11/m12` und `m676/m677` tragen hingegen `2/1`; die folgende einheitliche XY-Rechnung setzt diese Seitenschichten ausdrücklich ebenfalls auf `3` und ist für sie kein Nachweis der nativen XY-Projektion.

### Die sieben Bits: Name und DAT-Eingang getrennt

Der Selektor ist `(3 << 7) | Bits`, wenn `LandscapeMesh` den bekannten Vorlagenzweig nimmt und XY verwendet. Der Unterschied zwischen den Namensvarianten ist durch `engine/Selektor.tsv` belegt. **Keiner der folgenden DAT-Eingänge ist ein direkt ausgelesenes Laufzeitbit.**

| Bit | Bedeutung im Vorlagenzweig | Zuordnung in der konkreten Schicht |
|---|---|---|
| `b0` (`0x01`) | **Belegt:** `ColorAndOpacityTexSRT`, Opazität im Farbsampler (`Sampler_ColorAndOpacity` anstelle von `Sampler_Color`); unabhängig vom zusätzlichen Maskensampler. | **Nicht ableitbar:** Schicht-A8 gehört als Kandidat zu `b4`. `+40`-Byte 0 ist etwa bei Blumen/Scree sowie Bree-Ziegeln gesetzt, aber kein belegter Eingang für `[ebx+0xA8]` und die Laufzeitfreigabe. |
| `b1` (`0x02`) | **Belegt, abhängig von `b3`:** Bei `b3=0` wählt es `ColorAndGlossTexSRT`; bei `b3=1` trägt der Normal-Slot den Glanz. Kein allgemeiner zusätzlicher Glanzsampler. | **Nicht ableitbar:** `+41` und `+42` sind plausible Schalterkandidaten (sieben Zeilen `00 01 01 00`, drei `00 00 01 00`, vier `01 01 00 00`, jeweils mit Normal-DID), aber keine eindeutige Zuweisung zu den im Code geprüften Objektbytes `+0xA9…+0xAB`. Ein DXT3-Farbbild kann Alpha speichern; das beweist seine Nutzung als Glanz nicht. |
| `b2` (`0x04`) | **Belegt:** `TSNormalTexSRT` oder `TSNormalAndGlossTexSRT` ist vorhanden. | **Belegt als Ressource, plausibel als Bit:** Normal-DID am Materialtail `+66`; `m1=0`, `m2=40015179`. Der Code setzt das Bit erst nach geprüftem Laden von `[ebx+0xE4]` und weiteren Freigaben (`C39988…C39A2A`). Eine vorhandene DID allein garantiert keine aktive Normalmap. |
| `b3` (`0x08`) | **Belegt:** Glanz im kombinierten Normal-Slot (`TSNormalAndGlossTexSRT`); in der Tabelle nur mit `b2=1` und `b1=1`. | **Nicht ableitbar:** `+66` belegt die Flat-/Normal-Ressource, nicht die Behandlung ihres Alpha-Kanals. Die Entscheidung in `C39D2A…C39D72` hängt zusätzlich an den Objektbytes und den anderen lokalen Laufzeitmerkmalen. Die Rohbytes `+40…+43` sind nicht bis zu diesen Objektbytes verfolgt. |
| `b4` (`0x10`) | **Belegt:** Overlay mit zusätzlichem `OpacityAlphaTex`, physisch `Sampler_OpacityAlpha`. | **Plausibel:** Die Schichtzeile im Block hat die separate A8-DID (`+4` relativ zur 17-Byte-Schichtzeile), die `0x19`-Zeile nicht. `0` bei 16 aktiven Grundschichten, nicht null bei 188 aktiven Schichten. Der Code prüft einen Passparameter und den Standardwert (`C397FB…C39818`); der konkrete Weg Block-A8 → Passparameter ist offen. Ein gesetzter `flags`-Wert ist kein Ersatz: die 188 aktiven maskierten Zeilen haben `flags=0`. |
| `b5` (`0x20`) | **Belegt:** `_BakedLightTex`. | **DAT-Bit nicht ableitbar; `0` plausibel:** Kein entsprechender Eingangs-DID in diesen Material-/Blockdaten laut `licht-masken/Bericht.md`; Laufzeitflag und Kapazitätsprüfung in `C39819…C3982B`. `Sampler_BakedShadow` kommt schon bei `b5=0` vor und ist kein Beleg für eine an diesem Draw gebundene Licht- oder Schattenkarte. |
| `b6` (`0x40`) | **Belegt:** `_EmissiveGlow`. | **DAT-Bit nicht ableitbar; `0` plausibel:** Kein identifizierter Emissive-DID im gelesenen Tail; `+45` liefert Floats bzw. null, keinen identifizierten Texturverweis. Der Client lädt für dieses Bit aus `[ebx+0xE8]` (`C39ADC…C39B3C`); dessen Datenherkunft bleibt offen. |

**Tiefenkomplexität ist kein achtes oder ersetzendes Bit.** Es sind zwei Direktvorlagen für den Diagnosepfad außerhalb des Selektors: Schlüssel `0x165` → `2B00053D` (`DepthComplexity_Blackout`) und `0x166` → `2B00053C` (`DepthComplexity`). Die Schichtreihenfolge am Tail `+0` ist dafür kein Eingangsmerkmal.

### Bedingte Blockzuordnung

Rechenszenario: XY, bekannter Bodenvorlagenzweig, `b2` folgt der Normal-DID, `b4` der separaten Masken-DID, `b0/b1/b3/b5/b6=0`. Es gibt **eine Vorlage je Schicht**, nicht je Block. Zahlen sind Schichten mit Dreiecken, keine Draw-Aufrufe oder Flächenanteile. Wenn beispielsweise Glanz statt reinem Farb-/Normal-Slot aktiv ist, kommt statt `0x190` auch `0x192` in Betracht (Color+Gloss), statt `0x194` unter anderem `0x196` (Color+Gloss, dazu Normal) oder `0x19E` (Gloss im Normal-Slot). Ohne Laufzeitwerte sind deren Häufigkeiten unbekannt.

| Kürzel | Selektor → Schlüssel → Shader | Vorlagenname (ohne `Render_Mat_Terrain_`) |
|---|---|---|
| G | `0x180 → 0x094 → 2B000732` | `XYProj_ColorTexSRT` |
| GN | `0x184 → 0x093 → 2B0006FB` | `XYProj_ColorTexSRT_TSNormalTexSRT` |
| O | `0x190 → 0x025 → 2B000768` | `Overlay_XYProj_ColorTexSRT_OpacityAlphaTex` |
| ON | `0x194 → 0x071 → 2B000759` | `Overlay_XYProj_ColorTexSRT_TSNormalTexSRT_OpacityAlphaTex` |

| Block `(bx,by)` | 0x8001-Record | G | GN | O | ON | Aktiv / Zeilen |
|---|---|---:|---:|---:|---:|---:|
| 118,117 | `80017675` | 0 | 1 | 4 | 5 | 10/10 |
| 118,118 | `80017676` | 0 | 1 | 5 | 7 | 13/16 |
| 118,119 | `80017677` | 0 | 1 | 9 | 6 | 16/21 |
| 118,120 | `80017678` | 0 | 1 | 9 | 6 | 16/16 |
| 118,122 | `8001767A` | 1 | 0 | 4 | 3 | 8/10 |
| 119,117 | `80017775` | 0 | 1 | 3 | 7 | 11/14 |
| 119,118 | `80017776` | 0 | 1 | 5 | 10 | 16/22 |
| 119,119 | `80017777` | 0 | 1 | 4 | 7 | 12/12 |
| 119,120 | `80017778` | 0 | 1 | 5 | 7 | 13/16 |
| 119,122 | `8001777A` | 1 | 0 | 3 | 3 | 7/8 |
| 120,117 | `80017875` | 0 | 1 | 4 | 8 | 13/17 |
| 120,118 | `80017876` | 0 | 1 | 4 | 7 | 12/12 |
| 120,119 | `80017877` | 0 | 1 | 4 | 6 | 11/14 |
| 120,120 | `80017878` | 0 | 1 | 5 | 6 | 12/17 |
| 122,118 | `80017A76` | 0 | 1 | 7 | 5 | 13/13 |
| 122,119 | `80017A77` | 0 | 1 | 8 | 12 | 21/22 |
| **Summe** | | **2** | **14** | **83** | **105** | **204/240** |

Einzelne Schichten (Material-IDs, in Blockreihenfolge innerhalb der Gruppe):

| Block | Grundschicht | O | ON |
|---|---|---|---|
| 118,122 | G: `187` | `186, 296, 3, 5` | `11, 12, 13` |
| 119,122 | G: `187` | `186, 296, 5` | `11, 12, 13` |
| 122,118 | GN: `0` | `1, 40, 66, 3, 4, 5, 7` | `2, 45, 11, 12, 13` |
| 122,119 | GN: `0` | `1, 40, 66, 3, 5, 7, 58, 57` | `2, 270, 271, 272, 11, 12, 13, 14, 15, 16, 485, 598` |

[Schichten.tsv](Schichten.tsv) enthält dieselbe Zuordnung für **jede** Zeile der 16 Blöcke, mit Masken, Textur-DIDs, Recordoffset, Dreiecksanzahl und vollem Vorlagennamen. [Bloecke.tsv](Bloecke.tsv) enthält die Häufigkeiten.

## B. Kantenvergleich

Die Vorarbeit misst gerenderte **Atlas**-Pixel, keinen Draw-Mitschnitt des LOTRO-Clients. Die folgenden Shader-IDs sind Client-Kandidaten und können die alten Atlasmessungen nicht als Client-Shaderwechsel erklären. Neu geprüft: Für die gleichen 32 Weltpositionen je Seite (Abstand `0,0125` zur Kante) zeigen die nativen Indizes, ob ein Material überhaupt ein Dreieck am Messpunkt hat. Der Test an diesen Weltpositionen ist keine Rückrechnung aus den gerundeten Bildpixeln. Die Aufschlüsselung jedes Materials steht in [Kanten-Geometrie.tsv](Kanten-Geometrie.tsv).

| Kante (linke → rechte Seite in Messrichtung) | Alt / voller Stapel ohne Rang-Ausblendung (`kachelraster`) | Vorlagenkandidaten der aktiven Schichten, links : rechts | Befund |
|---|---:|---|---|
| 1: `(120,119) → (120,120)`, `z = −28,4` | `46,18 → 8,66` | GN 1 / O 4 / ON 6 : GN 1 / O 5 / ON 6 | Kandidatenmenge gleich. Unter den beidseits aktiven Schichten bleiben die Vorlagen gleich, u. a. `12/13` jeweils ON, native Maskenränder bytegleich. Inhaltlich linkes Gras `1` (O) an 15 Positionen, rechtes Gras `2` (ON) an 32 Positionen geometrisch vorhanden. Das große ursprüngliche Rechteck folgt dennoch der bereits belegten Unterlage und der Deckung (Basis aus: `3,03`). |
| 2: `(119,119) → (120,119)`, `x = −50,8` | `26,22 → 10,43` | GN 1 / O 4 / ON 7 : GN 1 / O 4 / ON 6 | Kandidatenmenge gleich. Alle zehn beidseits aktiven Materialien haben gleiche Kandidaten, z. B. `0` GN, `1` O und `678` ON. `2` (ON) und `58` (O) haben nur links aktive Dreiecke; `6` (O) nur rechts. Von diesen drei erreicht `2` das untersuchte Kantenprofil (16/32 links). Die rechts eingetragene Zeile `2` hat `flags=1`, Maske `4100EB35`, **keine** Dreiecke. |
| 3: `(118,119) → (118,120)`, `z = −28,4` | `21,41 → 10,19` | GN 1 / O 9 / ON 6 : GN 1 / O 9 / ON 6 | Selbst die Häufigkeiten sind gleich, der Inhalt nicht: `2` (ON) 27/32 geometrisch links; `187` (O) ist beidseits aktiv, liegt an diesen Positionen aber 0/32 links und 31/32 rechts. `676/677` mit bytegleichem Maskenrand haben hier nur links Dreiecke an den Messpositionen; `678` links 24/32, rechts 0/32. Gleicher Maskenrand heißt daher nicht gleicher Schichtbeitrag. |

**Der konkrete Shader-/Samplerunterschied, falls O und ON verglichen werden:** Einzig `b2` kippt, also `0x190 → 0x194`, Schlüssel `0x025 → 0x071` und Shader `2B000768 → 2B000759`. Im ersten `ps_2_0`-CTAB beider Shader bleiben `Sampler_Color` auf `s0` und `Sampler_OpacityAlpha` auf `s1`. ON ergänzt `Sampler_TSNormal` auf `s2`; der in beiden CTABs vorhandene `Sampler_BakedShadow` rückt von `s2` auf `s3`. Das ist z. B. der Kandidatenunterschied zwischen linkem Gras `1` und rechtem Gras `2` an Kante 1 bzw. linkem `2` und rechtem `187` an Kante 3; keine Aussage darüber, welcher Layer den fertigen Farbwert dominiert. An Kante 2 entfällt der konkrete ON-Beitrag von `2` rechts ganz; er wechselt nicht zu einem anderen Shader für Material `2`. [Sampler.tsv](Sampler.tsv) nennt die Sampler und Namensoffsets aus den gezielten Recordfenstern.

**Was bei voller Deckung an Kante 2 bleibt.** `deckung-fix2/Bericht.md` misst im Versuch mit ergänzter Unterlage **28,58** an dieser Kante, **11,75** innen, Deckung **255** bei allen 32 Paaren. Der native linke Materialbeitrag `m2` ist bereits vor Einrechnung von Rang- und Distanzfades an 16/32 Positionen hart vorhanden (`4100EA7C`, A8 128², bilinear an den 16 durch Dreiecke belegten Positionen: **Minimum/Mittel/Maximum jeweils 255**). Das ist ein konkreter Material-/Maskenübergang trotz deckender Gesamtsumme. `m0` und `m2` teilen sich zwar Diffuse `40015178` und Normal `40015179`, aber Schichtreihenfolge, Maskierung und Rohfarbwerte bei `+62…+65` unterscheiden sich. Das gemeinsame `m1` hat zusätzlich den dokumentierten Randversatz von **18,54** Alpha-Stufen gegenüber **3,90** innen; seine Dreiecke an den exakten Messpositionen sind aber nur rechts auf 2/32 vorhanden, daher erklärt dieser Maskenrand den großen Sprung nicht allein. Beim vollen Stapel ohne Rang-Ausblendung sinkt der Kantenwert auf **10,43**. Materialverteilung und unterschiedliche Schichtgewichte bleiben somit die naheliegendste Erklärung; die einzelne RGB-Ursache ist nicht isoliert.

- **Höhenkante:** Alle 33 gemeinsamen Rohhöhen je Kante stimmen laut `kachelraster` überein. Ein Höhensprung am gemeinsamen Gitterrand ist damit ausgeschlossen; unterschiedliche Steigung gleich neben dem Rand bleibt möglich.
- **Normale/Beleuchtung:** Das alte Atlas-Gegenbild mit flachen Vertexnormalen lässt an Kante 2 den Sprung bestehen (`30,69`). Das spricht gegen Vertexnormalen als Hauptursache des ursprünglichen Sprungs; ein Beitrag anderer Normaltexturen oder lokaler Steigung im voll deckenden Versuch ist nicht eigens isoliert.
- **Texturrand:** Für dasselbe Material sieht der Atlas dieselbe weltbezogene Diffuse-/Normaltextur, also keinen separaten Farbtexturrand je Block. Blocklokale A8-Texel, ihre Filterung am Rand und anders belegte Dreiecke sind mögliche Restursachen; für `m2` ist das entfallende Dreiecksgebiet mit voll deckenden linken Maskensamples konkret belegt. Ein bloßer Mip- oder Filterwechsel erklärt dieses Fehlen nicht.

## Reproduktion

`python3 -B ~/.cache/llb-boden-back/vorlage-je-block/auswertung.py` liest die 16 einzelnen Zellrecords und die relevanten `0x19`-Zeilen in kleinen Fenstern und schreibt die TSVs. `python3 -B ~/.cache/llb-boden-back/vorlage-je-block/sampler.py` liest bis `0x3000` Byte je ausgewähltem `0x2B`-Record für den ersten D3D9-Pixelshader. Beide verwenden die vorhandenen DAT-Leser und die bereits erzeugten Tabellen; keine Beobachtung eines Client-Draws. `git-vorher.txt` und `git-nachher.txt` dokumentieren den Status des Arbeitsbaums.
