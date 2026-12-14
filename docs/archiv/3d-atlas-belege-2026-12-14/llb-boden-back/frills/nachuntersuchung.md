# Bree-Frills: Shader, Platzierung und Dreiecke

13.12.2026 · Lesung der lokalen DATs und statische Disassemblierung der Win32-`lotroclient.exe` (`5004.0071.5497.4027 lotro_live`). DAT-Offsets zählen ab Record-Anfang, EXE-Adressen sind virtuelle Adressen. Die Untersuchung knüpft an [Bericht.md](Bericht.md) an. Es gab keinen Spiel-/Browserlauf und keinen Build.

## 1. Reaktiver Shader

Die **belegten Quellshader** sind `2B0007A6` und `2B0007D1`: `47000828 → 06000C6A → 310006BD → 2B0007A6` für den Atlas `4100985A` und `47006200 → 06006464 → 31005475 → 2B0007D1` für `4112C911`. In diesen beiden Shaderrecords stehen Alpha-Test und Distanznebel, aber weder `c_Time` noch `c_ReactiveFrillConfig`. Der Frill-Code holt das Rendermodell aus der Entity (`0xCE21C3–0xCE2222`, `0xCE22E1–0xCE2306`). Er liest außerdem separat `Render_Frill_IsOpaque` (Property-ID `0x4C0`, `0xCE2242–0xCE224A`) und `Render_Frill_AnimationIntensity` (`0x6DA`, `0xCE2259–0xCE2288`). Die Property-Namen stehen in `client_gamelogic.dat:34000000`; in den beiden Beispiel-Entities stehen Animationsintensitäten `0,20` (`47000828`) und `0,15` (`47006200`). Damit ist die Animationseinstellung dieser Quellen belegt; die Bindung eines konkreten reaktiven Ersatzshaders am Draw Call ist es noch nicht.

**Reaktive Record-Indizes** (niederwertige ID ab `2B000000`, keine vermuteten DXBC-Passnummern):

| Index und DID | Vertexprogramm | Erster GLSL-Fragmentpass |
|---|---|---|
| 1 · `2B000001` | `c_Time`, `c_ReactiveFrillConfig`; GLSL ab `+0x29F4` | `c_AlphaTestThreshold`, gespeicherter Wert `0,10`; verwirft bei `TexturAlpha − Schwelle − 0,001 < 0` |
| 3 · `2B000003` | dieselben Uniform-Namen; andere Vertexvariante ab `+0x2A04` | gleicher Test, gespeicherter Wert `0,60` |
| 5 · `2B000005` | erstes GLSL-Vertexprogramm bytegleich zu Index 1 (`+0x294C`) | kein `c_AlphaTestThreshold`; verwirft bei `VertexAlpha < 0,001` vor dem Textursample |
| 7 · `2B000007` | erstes GLSL-Vertexprogramm bytegleich zu Index 3 (`+0x295C`) | gleicher Vertex-Alpha-Test wie Index 5 |

Beim ersten GLSL-Vertexprogramm von Index 1 ist `c_Time` Register 11 und `c_ReactiveFrillConfig` Register 16 (`+0x28FA`, `+0x297D`). Der Zeitanteil `2 × c_Time.x` läuft zusammen mit `x + 0,75y` durch einen gebundenen Sinus; die Verschiebung nutzt feste Faktoren `0,1428/0,08` und das Vertexgewicht `vs_v2.w` (`+0x2EE0–0x3060`). Das belegt ein zeitabhängiges Schwanken, keinen separaten Windvektor. Der zweite Term verwendet den Abstand in Shader-`xz` zur Position in `c_ReactiveFrillConfig.xz`, geteilt durch `.w`, begrenzt dessen Wirkung auf `0…0,8` und verschiebt radial und abwärts (`+0x3060–0x3310`). Das ist der lokale Reaktionseffekt; davon getrennt sind `c_DistanceFogNear/Range/Color` und `c_OpacityFogProperties` sowie die CPU-Staffel für `Render.FrillDistance` (`0,8,10,12,14,16` Sektoren, `0xCE201B–0xCE207F`, `0xCE2337–0xCE239C`). `FrillEngine.ReductionDistance` und `DepthFadeDistance` sind eigene Einstellungen, ebenso `Render_Frill_AllowDistanceReduction` (`0xAA4`, `0xCE2227–0xCE223A`). **Index 1 oder 3 lässt sich aus einem DXT3-Atlas mit Alpha nicht auswählen**: DDS-Format, Property-Name und Shader-Default ersetzen die noch fehlende Laufzeitbindung.

## 2. Wo der Client Frills zulässt

1. **Szene pro Stützstelle.** Das 17×17-Raster in `client_cell_1.dat` hat den Zähler `+0xCD8 = 289` und die Vierbytezeilen ab `+0xCDC`; Zugriff `17*x+y` (`0x95131C–0x951365`, `0x955270`). `12000000` löst Geländegruppe/Variante in einen Szenenschlüssel auf, `11000000` den Schlüssel in den 0x02-Record. Leere Listen haben beispielsweise den DID `020000CA` (Zeilenzähler 0); Typ 3 folgt einer Unterszene (`0x9559D0–0x955A00`). Das ist die nachgewiesene Materialauswahl. Der Generator prüft danach noch Position/Blockübereinstimmung (`0x9552BC–0x955319`); ein zusätzlicher Test des Alpha-Pixels der indizierten Bodenschicht ist in diesem Pfad nicht belegt. Das innere Raster umfasst 256 Stützstellen; der letzte Sektor kann die Zeile/Spalte 16 zusätzlich abfragen (`0xCE195A–0xCE1A01`).
2. **Höhe und Neigung je Quellenzeile.** Die absolute Höhenprüfung ist `min ≤ Z ≤ max` in `0x8B153D–0x8B1558` (Runtime-Felder `+0x6C/+0x70`, in der Serialisierung `0x8B37BC/0x8B37DB`, DAT-Zeile `+0x7F/+0x83`). Alle 103 Zeilen von `020000E0` und `020003A2` enthalten `−FLT_MAX/+FLT_MAX`; das Höhenband schränkt sie praktisch nicht ein. Die Flächenprüfung läuft aus `0x94E634–0x94E6D3`, wenn der Radius (Runtime `+0xB4`, DAT `+0x8B`) positiv ist. `0x8B1A8B–0x8B1AB1` verlangt für jede der geprüften Flächen `Normalen-Z ∈ [+0xBC,+0xB8]`; `0x8B1B9E–0x8B1C17` verlangt zudem, dass das Skalarprodukt je Flächenpaar mindestens `+0xC0` ist. Serialisierung `0x8B3887–0x8B38E7` entspricht den DAT-Feldern `+0x90/+0x94/+0x98`. Bei **50/78** Zeilen von `020000E0` und **25/25** von `020003A2`: Radius **0,50**, `Normalen-Z ≥ 0,76604444` (**40°**), Skalarprodukt `≥ 0,98480773` (**10°** Differenz). Bei den **28/78** übrigen E0-Zeilen und den **27** gemischten Waldzeilen in `020000DF` ist der Radius **0**, wodurch diese Flächenprüfung übersprungen wird. Das andere Cosinusfeld `+0x55` genügt nicht als Nachweis: selbst diese 28 E0-Zeilen tragen dort cos 40°. Kollision/Abstand zu Ausschlussobjekten liegt zusätzlich im Pfad `0x94E4E5–0x94E50D` und `0x94E6D9–0x94E79B`; der bekannte `frill_killer` liegt in `80217878+0x20CA`.
3. **Zwei Stichproben je Quelle.** Das aus Szene/Block/Position gesäte `R < p` benutzt `p` aus `+0x31` (`0x9555D6`, `0x8B17B0–0x8B17ED`); ein verfehlter Wurf lässt den Aufrufer mit der nächsten Quellenzeile weitergehen (`0x9557D4–0x9557E6`). Bei einem Entity-Kandidaten zieht `0x95531F–0x955345` unabhängig davon im Code ein weiteres `R` aus `[0,1]` und übernimmt nur bei `R ≤ Render.FrillDensity`. Die beiden Szenen haben `Σp = 54,6` und `17,5`; die Dichte `0,75` aus der Ausgangslage ergibt zusammen im Modell **54,075 Quellmeshes je Auswertung**. Der gesichtete separate Preferences-Stand unter `~/Documents/07_Hobbys/Gaming/The_Lord_of_the_Rings_Online/UserPreferences.ini` enthält `1,00 / UltraHigh`; für direkten Vergleich rechne ich hier durchgehend mit **0,75**, ohne ein aktives Profil zu unterstellen.

### Drei Blöcke: Zählung der Quellbelegung

Je Zelle steht **17×17 / inneres 16×16**. „Mit Quelle“ heißt mindestens eine gelesene Quellenzeile in der Szene oder einer ihrer Unterszenen, vor Zufall, Ausschlüssen und Draw; es ist keine gemessene Zahl tatsächlich bewachsener Stützstellen.

| Block | Stützstellen gesamt | Mit irgendeiner Quelle | Mit E0 oder A2 | Anzahl Verweise E0; A2 |
|---|---:|---:|---:|---:|
| Wald, `80017E7A` (Chetwood) | 289 / 256 | **289 / 256** | **289 / 256** | `0 / 0`; `289 / 256` |
| Wiese, `8001797C` (Breefields) | 289 / 256 | **287 / 254** | **284 / 253** | `256 / 225`; `417 / 378` |
| Stadt, `80017774` (Bree, Rathaus) | 289 / 256 | **137 / 115** | **125 / 104** | `69 / 57`; `176 / 152` |

Kontrollsummen: Im Wald sind `46/06` und `46/01` mit `266+23` Stützstellen belegt; beide enthalten je einen A2-Verweis. Die Wiese hat je zwei Stützstellen `45/00` (leerer `020000CA`) und `38/01` (Waldszene, nur am Rand, ohne E0/A2), und eine Farmland-Stützstelle mit Quellen, aber ohne E0/A2. In der Stadt sind `17+64+71=152` Stützstellen leer (`4B/00`, `01/00`, `00/00`); `80217774` ist durch `breeland_bree_town_hall` im lesenden [Entity-Auszug](../entity-klassen/blöcke-nah.json), Schlüssel `1:119,116`, belegt. Eine Unterszene kann pro Elternszene mehrfach aufgerufen werden; z. B. enthält `0200003D` `E0, A2, A2`, weshalb A2-Verweise die Zahl der Stützstellen übersteigen können.

## 3. Karten, Streuung und Budget

**Gemessene Meshgeometrie.** `client_mesh.dat`: Vertexzählung ab `+0x18`, Positionen als drei `float32` ab `+0x1C`, 56 Byte je Vertex; in diesen Records steht die Indexanzahl bei `Vertexende+32`, gefolgt von `u16`-Indizes. Maß ist maximale horizontale Ausdehnung eines Dreieckspaars (inklusive eines etwaigen horizontalen Diagonalanteils) × Z-Ausdehnung, jeweils in Client-Einheiten, vor Instanztransformation.

| Mesh | Karten / Dreiecke pro Mesh | Maße je Karte: horizontale Ausdehnung × Z-Ausdehnung |
|---|---|---|
| `06000C6A` (häufigste E0-Quelle, 50 Zeilen, `p=1`) | 15 planare Paare in 5 verbundenen Gruppen / 30 | **2,368–3,125 × 0,011–0,207**, Median 2,744 × 0,086 |
| `06006464` (A2, alle 25 Zeilen, `p=0,70`) | 33 getrennte, teils gebogene Zweidreiecksflächen / 66 | **0,611–1,797 × 0,607–0,957**, Median 0,846 × 0,840 |
| `0600629E/91/90` (weitere E0-Farben) | je 13 Zweidreiecksflächen / 26 | bei `0600629E`: **0,623–1,618 × 0,745–1,131**, Median 1,011 × 0,969 |
| `06000C6C` (`4700082A`, 5 E0-Zeilen) | keine eindeutige Kartenzahl angesetzt / 42 | zählt in der Dreieckssumme mit |

**Rechenmodell, kein sichtbarer Client-Zensus.** Für jede Zeile `q = 0,75 × p`; Erwartung `Σ(q × Gewicht)`, Streuung unter unabhängigen Würfen `√Σ(q × (1−q) × Gewicht²)` — das Gewicht ist die Zahl der Karten/Dreiecke **des ganzen Meshes**, weil dessen Karten gemeinsam erscheinen. Je E0-Aufruf sind damit `600,525` eindeutig zählbare Karten und `1.229,4` Dreiecke modelliert; je A2-Aufruf `433,125` Karten und `866,25` Dreiecke. Aufsummiert wird nur das innere Raster und nur E0/A2; andere Frills, Bäume, Gelände, Ränder und weitere Renderpässe fehlen. Die Modellstreuung enthält keine räumlichen Zusammenhänge der Seeds, Neigungs-/Objektfilter, Sichtkegel, Überdeckung oder Distanzreduktion.

| Block, nur E0/A2 | Karten: Erwartung ± Modell-σ | Dreiecke: Erwartung ± Modell-σ | Dreiecke ohne jede Ausdünnung, inneres Raster |
|---|---:|---:|---:|
| Wald `80017E7A` | 110.880 ± 1.318 | 221.760 ± 2.637 | 422.400 |
| Wiese `8001797C` | 298.839 ± 1.773 | 604.058 ± 3.578 | 1.149.300 |
| Stadt `80017774` | 100.065 ± 1.085 | 201.746 ± 2.184 | 383.952 |
| Ausgangsblock `80017878` | 104.404 ± 1.208 | 209.546 ± 2.421 | 398.986 |

Ein tatsächlicher sichtbarer Erwartungswert und seine Streuung sind ohne Sichtdaten oder vollständige Simulation der Platzierung und des Renderers nicht bestimmt. **Budget bei Abstand 1,5:** `FLUG.abstand = 1.5` ist im Prototyp die Höhe über Grund (`experimente/weltkarte/3d/welt/welt.js:273,7861–7872`); sie bestimmt nicht die Zahl sichtbarer Blöcke. Zwei vollständige Wiesenblöcke würden im Modell bereits **1.208.115 Dreiecke allein für E0/A2** belegen, drei **1.812.173**. Mit nur einem einzigen Zweidreiecks-Pass entspräche das gesamte Budget höchstens **750.000 Karten**; für Gras steht praktisch `(1.500.000 − andere eingereichte Dreiecke) / 2` zur Verfügung. Alpha-Test spart keine bereits eingereichten Dreiecke. Die Draws hängen von der Stapelung ab: als Rechenbeispiel zwei atlasweise zusammengefasste Pakete **bis zu zwei Draws pro Block und Pass**, beim Instanzieren der neun Original-Meshvarianten **bis zu neun pro Block und Pass**, bei jeweils einer Materialstufe und jeweils einem Draw je Paket. Die tatsächliche Client-Drawzahl ist offen.

## In drei Sätzen

Die Quellshader sind `2B0007A6/7D1`, und die reaktiven Indizes `1/3/5/7` mit `c_Time` und `c_ReactiveFrillConfig` sind belegt, ihre konkrete Wahl für die beiden Gras-Atlanten am Draw Call bleibt offen.  
Pro Stützstelle entscheidet zuerst die Geländevariante über die Quellen; anschließend folgen Quellenwurf, Höhenband, gegebenenfalls die Flächenprüfung (bei 75 der 103 untersuchten Graszeilen 40° Neigung und 10° zwischen Flächennormalen), Ausschlüsse und der Dichtewurf.  
Nur E0/A2 liegen bei Dichte 0,75 vor Aussortierung im inneren Raster modelliert bei rund 222.000 Dreiecken im Wald, 604.000 auf der Wiese und 202.000 in der Stadt, weshalb schon drei voll eingereichte Wiesenblöcke das 1,5-Millionen-Budget überschreiten würden.
*** End Patch
