# Umschalten des ausgelieferten Atlas auf den Klassenkandidaten (8840)

Datum: 13.12.2026. Repo `/Users/adrian/Developer/Lotro/lotro-log-book-weltkarte`
(Zweig `experiment/weltkarte`), **nichts committet**. Einziger Schreiber an 8840.

## 1. Sicherung

```
rsync -aH --delete ~/.cache/llb-weltkarte-3d/welt/ \
                      ~/.cache/llb-weltkarte-3d/welt-vor-flaggruppe-20261213/
```

| | Wert |
|---|---|
| Dateien | **111.504** (Dateibaum identisch mit dem alten `welt/`, `diff` leer) |
| Größe | **4,9 GB** (`du -sk` 5.093.808 KB; mit Ersparnis durch Hardlinks) |
| `welt.js` | `fd09445c39608f00ca3f637e6f651a38ee10eb29fdd15fdc90578a235705c7ed` |
| `objekte/pool-1.json` | `e3ced3bea32fcf717a33fb74105f2158cbe415b489b5d9403ae55a26dfd2b061` |

## 2. Umschalten

```
rsync -a --delete ~/.cache/llb-weltkarte-3d/welt-flag/ \
                   ~/.cache/llb-weltkarte-3d/welt/
```

- Danach ist `welt/` **byte-identisch** mit `welt-flag/`: `rsync -n -i --delete
  welt-flag/ welt/` liefert 0 Zeilen, kein Rest alter Dateien.
- Gegenüber dem alten Stand: **1.487 Dateien neu**, **446 entfernt**
  (u. a. 446 alte `*-opaque.webp`), 20.257 Dateien mit geändertem Inhalt
  (Pool, Blockdateien, Meshes, Texturen). Gesamt 112.545 Dateien, 4,8 GB.
- `objekte/index.json`: **Format 10, 4.194 Meshes, 1.374 Texturen**;
  `objekte/pool.json`: Format 10, Klassen
  `Gebäude, Baum, Pflanze, Sonstiges, Türen und Tore, Requisiten, Mauerwerk, Wasser`.
- Alle sieben Regionspools (`pool-1…6,14`) antworten als Format 10.

## 3. Server 8840

- Alter Prozess (PID 52165, Standardordner) beendet, neu gestartet mit
  `python3 experimente/weltkarte/3d/serve_welt.py` (ohne `--welt`, also
  Standardordner `~/.cache/llb-weltkarte-3d/welt`), PID 70974, Protokoll
  `~/.cache/llb-weltkarte-3d/serve-8840-nach-umschalten.log`.
- **8843 und 8844 nicht angefasst**, beide weiter 200.

## 4. Abnahme

Probe: `probe_regel.js`, Label `umgeschaltet`, Abstände 1,5 und 3,
Bilder `bilder/umgeschaltet-*.png`, Zahlen `bilder/probe-umgeschaltet.json`.
Keine fps-Reihe ausgewertet (heute bereits gemessen: Draws 1,12–1,30×).

| Prüfung | Ergebnis |
|---|---|
| 8840 antwortet | **200** (16.095 Anfragen im Lauf, **kein 404** außer 3× `/favicon.ico`) |
| Poolformat im Browser | **10** an allen vier Kameras |
| Isengard (Region 2, Block 71,98) | **Turm und Ringmauer stehen**: 172 Objekte / 67 Draws / 269.256 Dreiecke bei Abstand 3 (vorher 92 / 29 / 168.026, Bild zeigte nur Bruchstücke). Je Klasse: 83 Gebäude, 68 Mauerwerk, 8 Wasser, 13 Bäume |
| Bree-Teich (120_120, Teich 06001394) | **Wasserfläche sichtbar** (491 Objekte / 73 Draws, 3 Wasser bei 1,5; 1.003 / 126 / 16 Wasser bei 3). Fläche erscheint weiterhin weiß – bekannter Stand, Wasser-Look ist ein eigener Schritt |
| Bree-Stadt | **unverändert**: gleiche Häuserzeilen und Straßen wie `vorher-bree-stadt-3.png`; nur der Teich links oben kommt als Wasserfläche hinzu (3.032 / 290 / 1.357.956 gegen 2.872 / 248 / … vorher) |
| Konsolenfehler | **0** (`probe-umgeschaltet.json`, `errors: []`) |
| Sperrkörper | **0 von 71** im Pool: `ferne_auen.py` gegen den neuen Stand meldet `clientZeilenMitFlag 71`, `davonImPool 0` (`ferne-auen-nach-umschalten.json`). Die vier Orthanc-`sc_impassable_platform` fehlen ebenfalls |

Sichtprüfung der Bilder: `bilder/umgeschaltet-isengard-3.png` gegen
`bilder/vorher-isengard-3.png` (Turm vollständig, Ringmauer geschlossen),
`bilder/umgeschaltet-bree-teich-1.5.png` (geschlossene Wasserfläche),
`bilder/umgeschaltet-bree-stadt-3.png` gegen `bilder/vorher-bree-stadt-3.png`.

## 5. Hashes (neuer Stand)

```
2ce7e66171d99271b05fb913637852441c031c13d22b485c52ffdd5106baf61a  welt/welt.js
8521fdc5884026e37686693a5313fafad10e4340ad5edf5141fa4796577c651f  welt/objekte/pool-1.json
36dfa25015e9ae71d0f68b50fef03e794b479a6401312e4d76fdc96e2b436b94  welt/objekte/pool.json
014c8a55dd713590b70b9d779d3c059f42b3b925844f1b4c094e2ab0b32afdb8  welt/objekte/index.json
```

Ein Objekt-**manifest.json** gibt es im Weltpaket nicht (nur die Manifeste der
Textur- und Bodenordner: `haus-tex/`, `baum-tex/`, `liveboden*/`); als
Paketinventar dient `objekte/index.json` oben.

**Nachtrag 19:12 — fremde Änderung nach dem Umschalten:** Um 19:10 wurden
`welt/welt.js` (307.659 statt 294.592 Bytes) und `welt/welt.html` von einer
anderen Sitzung neu geschrieben (Flugmodus: `flugStarten`/`flugBeenden`/
`flugProtokoll` in `window.__welt`). Das ist **nicht** Teil dieses Auftrags und
wurde nicht zurückgenommen. Der Pool ist unberührt: `rsync -n -i welt-flag/
welt/` meldet nur diese zwei Dateien. Aktuell ausgeliefert:
`welt.js d46e4f87b51d06054b8e59eac937278343b0c4b68a8440f3caadd719b36775db`.
Nachprüfung am laufenden 8840 (19:12): Poolformat 10, Klassen mit Mauerwerk und
Wasser, Flug-API vorhanden, **0 Konsolenfehler**. Der Prozess auf 8840 ist
inzwischen PID 99027 (`serve_welt.py --port 8840 --welt …/welt`, 19:11) und
zeigt auf den umgeschalteten Stand.

## 6. Rücknahme

Kein Anlass – alle Prüfungen bestanden. Falls nötig:

```
rsync -aH --delete ~/.cache/llb-weltkarte-3d/welt-vor-flaggruppe-20261213/ \
                      ~/.cache/llb-weltkarte-3d/welt/
```

danach 8840 neu starten. Die Sicherung bleibt unverändert liegen.

## 7. Grenzen

- Abnahme an vier Kameras und zwei Abständen; Standbilder eines streamenden
  Viewers, kein Dauerlastprofil.
- Ferne Auen gewinnt in diesem Paket kaum Mauerwerk (1.093 statt 1.094
  Platzierungen); die breite Mauerwerksfreigabe war der zurückgenommene
  Klassenlauf (8.900 Meshes, an der GPU gescheitert), nicht dieses Paket.
- `welt/` und `welt-flag/` teilen sich weiterhin Hardlinks für unveränderte
  Dateien; ein künftiger In-Place-Bau in `welt-flag` kann `welt` berühren.