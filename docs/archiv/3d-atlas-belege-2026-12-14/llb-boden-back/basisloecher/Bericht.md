# Basislöcher – Bestandsprüfung des Bodenpakets auf 8840

**6.137 Blöcke ohne Basis und ohne flächendeckende Schicht.** Die im Auftrag vorausgesetzte kleine Zielgruppe liegt damit nicht vor. Es wurde kein Kandidat gebaut oder auf Port 8840 eingespielt.

| Region | Bündel | Ohne Basis, keine Dreiecke | Ohne Basis, nur entartete Dreiecke | Ohne Basis und Schichtfläche |
|---|---:|---:|---:|---:|
| 1 | 12.850 | 1.481 | 2 | 1.483 |
| 2 | 13.753 | 1.909 | 0 | 1.909 |
| 3 | 6.514 | 577 | 0 | 577 |
| 4 | 9.460 | 1.037 | 0 | 1.037 |
| 5 | 8.134 | 962 | 0 | 962 |
| 6 | 1.893 | 96 | 0 | 96 |
| 14 | 370 | 73 | 0 | 73 |
| **Gesamt** | **52.974** | **6.135** | **2** | **6.137** |

Die Anzahl basiert auf `basisBytes` im Header jedes vorhandenen LPK1-Bündels (Format 12); die Ergebnisse stimmen mit allen regionalen `ohneBasis`-Listen überein. Bei 6.135 Kandidaten sind der Indexpuffer leer und sämtliche Schicht-Indexanzahlen null. Die zwei übrigen Bündel haben keine Maske und genau je ein Dreieck. Dessen vorzeichenbehaftete doppelte Fläche im 33×33-Raster ist exakt null: `115_119` / `80017773`, `[0,324,0]`; `116_117` / `80017574`, `[256,0,256]`. Damit bleibt kein Dreieck, bei dem Maskenpixel ausgewertet werden müssten. Maschinelles Ergebnis: `deckung.json`.

## Sicherung und Vergleich

Alle 52.974 Einträge in `buendel-vorher.sha256` und `buendel-nachher.sha256` sind gleich; keine Abweichungen. `git-vorher.txt` und `git-nachher.txt` sind ebenfalls identisch (`experiment/weltkarte`, neun bereits geänderte und sechs bereits unversionierte Pfade). Kein Commit, kein Push. Die SHA-256-Werte der Sicherung unter `vorher/`:

| Datei | SHA-256 |
|---|---|
| `welt.js` (auch Arbeitsbaum und HTTP-Port 8840) | `1acd2e95c84e09b0c51836932a8eee02206383b393d0acd61bfaefe7a2282b96` |
| `liveboden/manifest.json` | `6189bb00b4243b3f6e7ac0466614ed8f8d7e096c6e825fa17861030546f12ef5` |
| `liveboden/bloecke/r1/115_119.pak.bin` | `1a0de5d183962c9463993f000a900a65273f1b3195a4be8c804ff6cf6697835a` |
| `liveboden/bloecke/r1/116_117.pak.bin` | `ecac11376904b3aa849c29ba223fc3208f892fdd3fc1d23624c12c6b71376c6b` |

`vor-deckung.png` und `vor-live.png` sind die archivierten Vergleichsbilder für den unveränderten Altstand. Ohne Kandidat sind das Schließen des Rechtecks, ein Nachher-Bild, Draws/Dreiecke, Bildrate und Kantensprünge nicht abgenommen.

## Offene Entscheidung

Soll der Fix ausdrücklich auf die zwei Bündel mit ausschließlich entarteten Schichtdreiecken begrenzt werden? Für beide verwirft der vorhandene Basisleser das bislang ausgelesene Raster (`build_live_boden.py`: `block_basis`). Ein reiner Bündelfix braucht deshalb zuerst eine belastbare Materialzuordnung aus dem jeweiligen Block.
