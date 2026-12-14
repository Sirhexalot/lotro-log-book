# Leser-Basis: Basistabelle ohne Dreiecke und entartete erste Tabelle

**Ein Fix nach der belegten Regel aus `~/.cache/llb-boden-back/buendel-regel/Bericht.md`.**
Der Leser verwirft keinen Block mehr, dessen Tabelle nur `faces = 0` hat, wenn hinter
ihr die Kennung `84 00` und das 32×32-Raster stehen; bei den zwei Records mit einer
entarteten ersten Tabelle wird die zweite als Geometrie genommen. Neu gebaut sind
**2.412 + 2 Bündel**; die übrigen **50.560** sind bytegleich.

## 1. Änderung am Leser

`experimente/weltkarte/3d/build_boden.py` (SHA-256 vorher `31705e85…`, nachher s. unten):

| Stelle | vorher | nachher |
|---|---|---|
| `layer_tables` | überspringt jede Tabelle, deren Zeilen alle `faces = 0` haben (`:246`) | nimmt sie auf, wenn hinter den Zeilen `84 00` und ein vollständiges 1024×u16-Raster folgen (`base_grid`); mit der Materialtabelle der Region muss **jede** Zelle ein Material nennen |
| `parse_record` | `primary = tables[0]` (`:285`) | `geometry_table(tables)`: erste Tabelle mit Dreiecken, deren Fläche nicht überall null ist; sonst die Basistabelle |
| `parse_record` | `basis = base_matrix(…primary…)` | bei der Basistabelle die im Raster gefundenen Werte, sonst unverändert `base_matrix` |
| `Client.block` | `parse_record(data, did)` | reicht `self.materials` als Prüftabelle durch |

`build_live_boden.py::block_basis` bleibt unverändert: es nimmt `block.basis`, sobald
alle Zellen ein Material nennen, und genau das liefert der korrigierte Leser jetzt.
`build_live_regionen.py` bleibt unverändert.

`experimente/weltkarte/3d/welt/welt.js` (nur hier, weil der Block ohne Schichtzeile
sonst nie gezeichnet wird; eine Datenlösung gibt es nicht, `liveLayerRows()` filtert
Zeilen mit `faces = 0` heraus):

- `loadLiveBlock`: ein Bündel mit Basis behält das feine 33×33-Gitter auch in der
  Ferne (`farOnly = false`, leeres Indexfeld statt `null`). Ohne Schichtzeile wächst
  ein Block später nie in dieses Gitter (`noLayers`), die Unterlage braucht es sofort.
- `renderLive`: `drawLayers` gilt auch für einen Block ohne Schichtzeilen, wenn er
  eine Basis **und** den feinen Puffer hat (`entry.basis && entry.ibo`).

Ohne die zweite Zeile zeichnete der Fernteil die 33×33-Indizes der Basis auf ein
17×17-Gitter (`GL_INVALID_OPERATION: Vertex buffer is not big enough`), gemessen und
behoben; der Lauf danach meldet 0 WebGL-Fehler.

## 2. Neu gebaute Bündel

`rebau.py` liest je Region die Zeilen mit `d ≤ 1`, wendet den korrigierten Leser an
und schreibt nur die Blöcke neu, die jetzt eine Basis (oder eine echte Tabelle)
haben. Werkzeug: derselbe `block_bundle`-Aufruf wie `build_live_regionen.py`.

| Region | geprüft | neu gebaut | davon Basistabelle | davon entartete erste Tabelle |
|---|---:|---:|---:|---:|
| 1 | 1.483 | 462 | 460 | 2 |
| 2 | 1.909 | 569 | 569 | 0 |
| 3 | 577 | 356 | 356 | 0 |
| 4 | 1.037 | 331 | 331 | 0 |
| 5 | 962 | 663 | 663 | 0 |
| 6 | 96 | 16 | 16 | 0 |
| 14 | 73 | 17 | 17 | 0 |
| **Summe** | **6.137** | **2.414** | **2.412** | **2** |

Die 3.723 Blöcke ohne Tabelle, ohne `84 00` und ohne Raster bleiben unverändert
(`read_block` liefert weiter ein Höhenfeld ohne Schichten).

Zahlen im Paket: `ohneSchichten` 6.135 → **3.723**, `ohneBasis` 6.137 → **3.723**
(je Region 1.021 / 1.340 / 221 / 706 / 299 / 80 / 56 — genau die „nichts"-Spalte
des Regelberichts). Dreiecke Region 1: 73.542.336 → **73.553.692** (+11.356 =
5.166 + 6.192 − 2 entartete). Bündelbytes 2.027.175.024 → **2.027.535.024**.
Texturen unverändert 729 (kein neues Material braucht eine neue Textur).

## 3. Bytegleichheit

`buendel-vorher.sha256` / `buendel-nachher.sha256`: je 52.974 Einträge, sortiert
nach Pfad. Abweichend: **2.414**, Liste in `buendel-abweichend.txt`, Verteilung
462/569/356/331/663/16/17. Die abweichende Menge ist **exakt** die Zielgruppe:
die 2.412 Blöcke mit Basistabelle (aus dem Record neu bestimmt, `ziel.json`) und
die zwei Records `80017574` (116_117) und `80017773` (115_119). Kein weiterer
Unterschied, auch nicht in Region 2–14.

## 4. Maskenprüfung

`check_paket.py --stichprobe 60`: 469 Masken verglichen, **0 Abweichungen**;
Format 12, 7 Regionen, 52.974 Pakete, Median 43.092 B, p95 96.592 B,
Bibliothek 1.933,61 MiB. Zusätzlich die Masken der beiden neu gebauten
Stub-Bündel einzeln gegen die DAT geprüft: 25 Masken, **0 Abweichungen**.

`check_regionen.py`: 52.974/52.974 Blöcke, **0 fehlend**, ohne Schichten 3.723,
Bruchtal-Beispielblock vorhanden.

## 5. Test

```
python3 -m unittest tests.test_boden_leser
Ran 20 tests … OK
```

Neu darin: Basistabelle mit Kennung wird angenommen (`80019028`, Raster 537),
ohne Kennung bleibt der Block ein Höhenfeld (`80012F62`), entartete erste Tabelle
weicht der zweiten (`80017574`), und die drei Client-Fälle
`test_80017574_and_80017773_use_their_second_table`,
`test_80019028_carries_its_base_grid`, `test_80012F62_stays_a_heightfield`.
Die bestehenden Fälle (Region 1 bytegleich, Innenraum-Decke, Materialtabelle)
bleiben unverändert grün.

## 6. Bild

[Deckung vorher/nachher](messung/vergleich-deckung.png) ·
[Live vorher/nachher](messung/vergleich-live.png) ·
[Ausschnitt Bree](messung/vergleich-live-ausschnitt.png) ·
[die drei Basisblöcke](messung/vergleich-basisbloecke.png) ·
[Stadtbilder 8/3/1,5](messung/stadt-vergleich.png) ·
[Haus/Weg markiert](messung/haus-weg-3-markiert.png)

**Deckung:** Im Deckungsbild (Live-Pass weiß) ist das schwarze Rechteck bei
Bree rechts der Mitte verschwunden. Pixelzählung über das ganze Bild:
29.966 Pixel deutlich heller, **0 Pixel deutlich dunkler** — kein neues Loch.

**Die zwei Records:** 116_117 (`80017574`) und 115_119 (`80017773`) zeichnen
jetzt ihre zweite Tabelle: 5.166 bzw. 6.192 Dreiecke, 15 Zeilen, Deckungslücke
0,0 statt 0,9958/0,9951. Im Bild ist die Fläche rechts der Straße jetzt Boden
statt flacher Radarfläche.

**Drei Basisblöcke** (Stichprobe, Kamera je Blockmitte, Objekte aus):

| Block | ID | vorher | nachher |
|---|---|---|---|
| 101_113 | `80016571` | dunkles Loch im Blockinneren | Basismaterial (braun/grün) bedeckt die Fläche |
| 136_99 | `80018863` | dunkelgrünes Loch | helle Unterlage, Fläche gedeckt |
| 145_110 | `8001916E` | dunkelgrünes Loch | Grasgrün, Fläche gedeckt |

## 7. Leistung Bree (gepaart, gleiche Kamera)

<!-- MESSUNG -->

## 8. Nahbereich

[Haus/Weg bei 1,5 markiert](messung/haus-weg-1.5-markiert.png) ·
[bei 3](messung/haus-weg-3-markiert.png) · [bei 8](messung/haus-weg-8-markiert.png)

Die drei markierten Ausschnitte zeigen Haus und Weg unverändert; die Änderung
liegt in den beiden Stub-Blöcken weiter rechts (siehe Ausschnitt oben).

## 9. Stand und Sicherung

<!-- STAND -->
