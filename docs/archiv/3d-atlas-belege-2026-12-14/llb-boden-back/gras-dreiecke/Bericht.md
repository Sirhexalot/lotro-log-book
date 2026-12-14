# Bree: Rohprüfung der Grasdreiecke an Messkante 2

**Verdikt: echte DAT-Daten.** Im rechten Block `(bx,by) = (120,119)`, Record `80017877`, hat Material 2 im indizierten Schichtstapel tatsächlich **0 Indizes und 0 Vertices**. Der Leser verliert keine Dreiecke dieser Schicht. Der Block kodiert die Grasfläche aber in seiner **32×32-Basismatrix**: Alle 117 Zellmittelpunkte ohne irgendein indiziertes Schichtdreieck liegen in Zellen mit Material 2. Der belegte Datenweg für diesen Boden ist damit das Basisraster. Ob der Spielclient dieses Raster direkt als Unterlage zeichnet oder daraus eine Ersatz-/Ferngeometrie erzeugt, ist ohne Laufzeitbeobachtung oder nachgewiesene Codebindung nicht entschieden.

## Quelle und Byte-Beleg

Beide `0x8001`-IDs fehlen im Index von `client_general.dat`. Die rohen Höhen-, Schicht- und Indexrecords liegen in **`client_cell_1.dat`**; `client_general.dat` enthält den zugehörigen Materialstamm `19000000`. Alle Offsets unten beziehen sich auf den zusammengesetzten Record-Inhalt, nicht auf die Position im Archiv. Die Werte sind Little Endian.

Die dritte Zeile beginnt in beiden Records bei `0x1186`. Format: `u32 Material | u32 Maske | u8 Flag | u16 erste Indexposition | u16 Dreiecke | u16 kleinste Vertex-ID | u16 Vertexspanne`.

```text
Links  80017777: 02 00 00 00 | 7c ea 00 41 | 00 | 80 10 | 66 07 | 00 00 | 41 04
Rechts 80017877: 02 00 00 00 | 35 eb 00 41 | 01 | 00 00 | 00 00 | 00 00 | 00 00
```

Rechts stehen an `0x1191–0x1192` die zwei Nullbytes für die Dreiecksanzahl, an `0x1195–0x1196` die zwei Nullbytes für die Vertexspanne. Links ergibt `66 07` = **1.894 Dreiecke** = **5.682 Indizes** im Bytebereich `[0x3334,0x5f98)`. Rechts ist die Folge aller 16.440 Indizes lückenlos an die aktiven Zeilen vergeben; nach Material 1 (Indexposition 1.619) beginnt unmittelbar Material 66 (1.620). Die rechte Masken-DID ist gültig: `4100EB35` enthält im Oberflächenarchiv eine 128×128-A8-Maske mit 14.767 vollständig deckenden Texeln. Maske und Flag liefern der Zeile keinen gespeicherten Index- oder Vertexbereich; die genaue Laufzeitbedeutung von Flag `01` ist offen.

## Schichttabellen, Zeile für Zeile

„Indexposition“ ist die Nummer im gemeinsamen Indexpuffer, ab 0 und einschließlich beider Grenzen. „Erster/letzter Wert“ sind die Vertex-IDs an diesen beiden Positionen. „Span / benutzt“ trennt die deklarierte Vertexspanne von der Anzahl tatsächlich verschiedener referenzierter IDs. Jeder Block hat 1.089 Höhen-Vertices (IDs 0 bis 1.088, rohes `u16`-Höhenraster bei `[0x10,0x892)`).

### Links: `(119,119)` / `80017777`

`0x1160`: `0c 00 00 00` = 12 Schichten. Indexpuffer `[0x1234,0xae4c)`, 19.980 Indizes. Basismatrix `[0xae4e,0xb64e)`.

| Zeile @ Offset | Material-ID | A8-Maske | Flag | Indexanzahl | Erste…letzte Indexposition | Erster…letzter Wert | Vertex-ID min…max | Vertices: Span / benutzt |
|---|---:|---|---:|---:|---|---|---|---|
| 0 @ `0x1164` | 0 | — | 0 | 2166 | 0…2165 | 56…1041 | 23…1074 | 1052 / 481 |
| 1 @ `0x1175` | 1 | `411C46E3` | 0 | 2058 | 2166…4223 | 57…835 | 24…836 | 813 / 407 |
| 2 @ `0x1186` | 2 | `4100EA7C` | 0 | 5682 | 4224…9905 | 33…1055 | 0…1088 | 1089 / 1016 |
| 3 @ `0x1197` | 66 | `4100EA7D` | 0 | 126 | 9906…10031 | 118…190 | 85…223 | 139 / 34 |
| 4 @ `0x11a8` | 3 | `411980A0` | 0 | 2280 | 10032…12311 | 44…1034 | 11…1067 | 1057 / 510 |
| 5 @ `0x11b9` | 58 | `4100EA7F` | 0 | 114 | 12312…12425 | 33…102 | 0…103 | 104 / 31 |
| 6 @ `0x11ca` | 11 | `4100EA80` | 0 | 72 | 12426…12497 | 53…60 | 20…93 | 74 / 22 |
| 7 @ `0x11db` | 12 | `4100EA81` | 0 | 72 | 12498…12569 | 53…60 | 20…93 | 74 / 22 |
| 8 @ `0x11ec` | 13 | `4100EA82` | 0 | 960 | 12570…13529 | 41…1048 | 8…1081 | 1074 / 249 |
| 9 @ `0x11fd` | 676 | `411C46EA` | 0 | 1272 | 13530…14801 | 33…1032 | 0…1065 | 1066 / 313 |
| 10 @ `0x120e` | 677 | `411C46DD` | 0 | 1278 | 14802…16079 | 33…1032 | 0…1065 | 1066 / 313 |
| 11 @ `0x121f` | 678 | `411C46F1` | 0 | 3900 | 16080…19979 | 33…1049 | 0…1082 | 1083 / 788 |

### Rechts: `(120,119)` / `80017877` (`119_120` in `by_bx`-Schreibweise)

`0x1160`: `0e 00 00 00` = 14 Schichten. Indexpuffer `[0x1256,0x92c6)`, 16.440 Indizes. Basismatrix `[0x92c8,0x9ac8)`.

| Zeile @ Offset | Material-ID | A8-Maske | Flag | Indexanzahl | Erste…letzte Indexposition | Erster…letzter Wert | Vertex-ID min…max | Vertices: Span / benutzt |
|---|---:|---|---:|---:|---|---|---|---|
| 0 @ `0x1164` | 0 | — | 0 | 582 | 0…581 | 33…1087 | 0…1088 | 1089 / 159 |
| 1 @ `0x1175` | 1 | `411C46B5` | 0 | 1038 | 582…1619 | 51…988 | 18…1021 | 1004 / 259 |
| 2 @ `0x1186` | 2 | `4100EB35` | 1 | **0** | — | — | — | **0 / 0** |
| 3 @ `0x1197` | 66 | `4100EB36` | 0 | 912 | 1620…2531 | 38…1054 | 5…1055 | 1051 / 226 |
| 4 @ `0x11a8` | 3 | `4100EB37` | 0 | 2538 | 2532…5069 | 58…1052 | 25…1085 | 1061 / 565 |
| 5 @ `0x11b9` | 5 | `411980CE` | 0 | 0 | — | — | — | 0 / 0 |
| 6 @ `0x11ca` | 6 | `411980CF` | 0 | 36 | 5070…5105 | 1065…1038 | 1032…1071 | 40 / 14 |
| 7 @ `0x11db` | 57 | `411980D0` | 0 | 0 | — | — | — | 0 / 0 |
| 8 @ `0x11ec` | 11 | `4100EB3B` | 0 | 2010 | 5106…7115 | 54…1087 | 21…1088 | 1068 / 514 |
| 9 @ `0x11fd` | 12 | `4100EB3C` | 0 | 1860 | 7116…8975 | 54…1087 | 21…1088 | 1068 / 479 |
| 10 @ `0x120e` | 13 | `4100EB3D` | 0 | 4464 | 8976…13439 | 49…1087 | 16…1088 | 1073 / 876 |
| 11 @ `0x121f` | 676 | `411C46AA` | 0 | 546 | 13440…13985 | 58…774 | 25…807 | 783 / 156 |
| 12 @ `0x1230` | 677 | `411C46AB` | 0 | 546 | 13986…14531 | 58…774 | 25…807 | 783 / 156 |
| 13 @ `0x1241` | 678 | `411C46AE` | 0 | 1908 | 14532…16439 | 37…903 | 4…936 | 933 / 487 |

## Vier Leserfallen geprüft

1. **90 oder 126 Byte:** Diese Längen betreffen den Tail nach dem Namen im Materialstamm; die Blockzeile hat 17 Byte. Im Eriador-Stamm `19000000` gehen 1.098 Zeilen mit 90-Byte-Tails exakt bis zum Recordende `0x200b0`. Bei Material 2 beginnt der Tail an `0x209`; `+90` führt an `0x263` zum nächsten Header (`fb 02 00 00 1a 43 6f 76`), `+126` an `0x287` ergibt `72 01 40 9a 99 99 3e 9a`. Damit lässt sich die Null der separaten Blockzeile weder erzeugen noch verschieben.
2. **Indexfenster:** Beide Blöcke verlangen **+4** nach dem Tabellenende. Links stehen dort `c0 00 0c 4e`, rechts `c0 00 38 40`; das letzte `u16` entspricht jeweils exakt der Gesamtlänge des Indexpuffers. Bei `+0` und `+2` gerät diese Zahl fälschlich als Vertex-ID in Material 0 (19.980 links bzw. 16.440 rechts; gültige IDs enden bei 1.088). Nur `+4` unter den neun geprüften Offsets (`+0…+8`) erfüllt alle Vertexgrenzen. Die Positivkontrolle `80016F68` ergibt hingegen `+1` (`0x121f → 0x1220`).
3. **Weitere Layertabelle:** Der byteweise Scan ab Ende des Höhenrasters bis Recordende findet pro Zielblock nur die Tabelle bei `0x1160` mit validen Indexfenstern. Dieselbe Probe findet bei der Innenraumkontrolle `80023190` zwei Tabellen (`0x5fda`, `0xad96`). `parse_record()` aus `experimente/weltkarte/3d/build_boden.py` liefert für beide Zielblöcke dieselben Indexanfänge und Schichtzahlen und keine zweite Tabelle.
4. **Basisraster und nicht referenzierte Vertices:** Das Basisraster folgt auf `84 00` und enthält jeweils genau 1.024 `u16`-Materialwerte. Links wird jede Vertex-ID in mindestens einem indizierten Dreieck verwendet; Material 2 steht in 668 Basiszellen. Rechts werden 1.029 Vertex-IDs verwendet. Alle übrigen **60** Höhenvertices ordnen sich Material 2 zu, wenn die Eckkoordinaten auf das 32×32-Raster geklemmt werden. **14** rechte Zellen mit Material 2 haben sogar vier nie referenzierte Ecken. Insgesamt stehen rechts **707** Zellen auf Material 2 (davon 14 in der Randspalte zur Kante).

### Was die Basis erklärt

Die 60 unreferenzierten Vertices allein lokalisieren kein Loch an der Messkante. Deshalb wurde zusätzlich die Vereinigung aller indizierten Schichtdreiecke in der XY-Projektion geometrisch geprüft, ohne Alpha und ohne Atlas-Fades: Rechts liegen **117/1.024 Zellmittelpunkte** und **1/32 Profilpunkte** außerhalb aller Schichtdreiecke. Jeder dieser fehlenden Punkte trägt im Basisraster Material 2. Links fehlt bei dieser Probe kein Punkt. Damit ist der rechte Block ein konkreter Basisraster-Fall; das Bild einer Karte, die nur die indizierten Schichten zeichnet, ist kein Nachweis für ein Loch im Spielclient. Welcher Client-Draw das Raster nutzt und ob er die A8-Maske dabei auswertet, lässt sich aus den Rohbytes dieser Records nicht ablesen.

## Reproduktion

`python3 -B ~/.cache/llb-boden-back/gras-dreiecke/rohprobe.py` liest die DATs mit der read-only Archivklasse und dekodiert die Zielrecords unabhängig vom Gelände-Parser. [Rohdaten.md](Rohdaten.md) enthält Record-Hashes, Offsetproben, Matrixbelegungen, Maskendaten und beide Positivkontrollen. [Git vorher](git-vorher.txt) und [Git nachher](git-nachher.txt) dokumentieren den Arbeitsbaum vor und nach der Prüfung.
