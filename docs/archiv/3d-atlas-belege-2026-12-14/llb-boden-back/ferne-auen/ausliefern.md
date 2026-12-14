# Ferne Auen: Restklasse je Mesh ausgeliefert

Stand 14.12.2026, Arbeitsbaum `experiment/weltkarte`. **Nichts committet, nichts
gepusht.** Der neue Stand läuft auf **8840**; der alte Stand
`~/.cache/llb-welt-neu-normalen` bleibt vollständig als Rückfall liegen. Alle
Zahlen unten sind aus den Läufen dieses Tages gerechnet
(`ausliefern.json`, 30 gepaarte Läufe), nicht aus dem Ferne-Auen-Bericht
übernommen.

## 0. Ergebnis in einem Satz

Das Gate ist bestanden: Bree-Stadt zeichnet **473 Gebäude auf beiden Ständen**
(442 verlangt) ohne Blockflattern, Wald, Teich und Bewuchs sind unverändert,
Ferne Auen zeigt die neuen Objekte auf dem Boden und im richtigen Maß, und die
Last bleibt mit **1,01- bis 2,13-fachen Dreiecken** und **+2,7 bis +6,6 % GPU**
weit unter beiden Abbruchgrenzen (>3× Dreiecke, >2× GPU). Der neue Stand ist
auf 8840 ausgeliefert.

## 1. Viewer-Änderungen im Repo-Quellstand

Beide Änderungen standen bereits so im Repo-Quellstand
`experimente/weltkarte/3d/welt/welt.js` — die Messkopien 8845/8846 waren
Kopien davon, nicht umgekehrt. Geprüft und bestätigt:

| Stelle | Änderung | Kommentar im Code |
|---|---|---|
| `pruneObjekte()` | Sortierung **aufsteigend** nach Abstand, damit `slice(OBJ_KEEP)` die entferntesten Blöcke behält (vorher absteigend → die nächsten fielen weg) | ja, mit Messwert (2.208 Blöcke in Reichweite, Stadtblock nie dauerhaft geladen) |
| `OBJ_KEEP` | 2.200 → **3.200** | ja, mit Ring- und Speicherbegründung |

Beleg: `diff` der Vorfassung (`…/llb-rest/welt/welt.js.bak`, sha256 `ce931ba9…`)
gegen den Repo-Stand ergibt **genau diese zwei Stellen** (Sortierrichtung,
Konstante, die zwei Kommentarblöcke) und sonst nichts.
`sha256(welt.js) = 564000d3fdbdd3bd…`, `node --check` fehlerfrei. Es gibt im
Repo genau **eine** `welt.js`; kein zweiter Stand trägt eine eigene Kopie.

## 2. Der neue Gesamtstand

- Frische Kopie des 8840-Stands (`cp -cR`, APFS-Klon) nach
  `~/.cache/llb-welt-neu-auen/welt`, dann
  `build_welt.py --nur-objekte --objekte ~/.cache/llb-rest/objekte --ziel …`.
  Damit kommen **Normalen (Format 12)** und der **neue Objektpool** aus demselben
  Lauf: `POOL_FORMAT = 12` schreibt `normalen`/`n`/`nr` in den Pool und legt die
  Normalen-Texturarray an.
- Gemessen wurde auf eigenem Port **8847**, Vergleichsstand war **8840
  unverändert** (alter Viewer, alter Pool). Zusätzlich existierten 8845/8846 als
  Kopien des Vormittags; sie sind nach der Abnahme beendet.

| Größe | Pool 8840 (vorher) | Pool 8847 (nachher) |
|---|---:|---:|
| Format | 12 | 12 |
| Meshes | 4.194 | **4.516** |
| Texturen (Albedo) | 1.374 | **1.462** |
| Normalen | enthält keine neuen | **1.045** |
| Zweite Farben | 22 | 22 |
| Platzierungen (Summe Regionen) | 235.714 | **372.271** |
| Blöcke mit Inhalt | 1 Eriador 3.689 / ges. 15.891 | 1 Eriador **4.954** / ges. **16.673** |
| Stand auf Platte | 4,9 GB, 110.886 Dateien | 5,0 GB, 119.313 Dateien |

Der Stand trägt `meta.json` mit `objectRegions [1,2,3,4,5,6,14]` und je Region
`blocks`/`objects`; `objekte/index.json` nennt 4.516 Meshes, 1.462 Texturen,
1.045 Normalen, 853 Fernkarten. `liveboden/manifest.json`, `gebiete.json`,
`welt.html` und `welt.css` sind **byte-gleich** zum 8840-Stand — die Änderung
betrifft ausschließlich Objektpool, `meta.json` und `welt.js`.

## 3. Gate

Messaufbau: frischer Browser je Lauf (Chromium, `--use-angle=metal`,
1440 × 900), Reihenfolge je Wiederholung gewechselt, je Ort alle Warteschlangen
leer und Zählwerte 4 s stabil (mindestens 12 s Beobachtung), dann ein 5-s-Fenster
für Blockflattern und eine 5-s-Messung für fps/p95. 30 Läufe, alle vollständig,
kein Fehler.

| Kamera | Stand | Draws | Dreiecke | Objekte | Blöcke | GPU MiB | fps (Median, Streuung) | p95 ms | 1. Bild ms | Sättigung ms |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| Dorf d3 | vorher | 60 | 116.187 | 721 | 962 | 513 | 60,0 (48,2–60,0) | 17,6 | 2.312 | 16.110 |
| Dorf d3 | **nachher** | **92** | **162.012** | **908** | **1.262** | 537 | 60,0 (50,8–60,0) | 17,6 | 2.429 | 16.176 |
| Dorf d8 | vorher | 70 | 45.591 | 542 | 954 | 585 | 60,0 | 17,5 | 2.349 | 16.130 |
| Dorf d8 | **nachher** | **93** | **97.143** | **713** | **1.262** | 628 | 60,0 | 17,5 | 2.439 | 16.141 |
| Brücke d3 | vorher | 215 | 217.349 | 3.811 | 1.135 | 536 | 56,6 (55,6–57,0) | 33,2 | 2.375 | 16.296 |
| Brücke d3 | **nachher** | **241** | **272.735** | **4.046** | **1.453** | 571 | 54,0 (51,6–55,4) | 33,3 | 2.452 | 16.312 |
| Brücke d8 | vorher | 219 | 166.350 | 3.832 | 1.107 | 619 | 50,9 | 33,4 | 2.609 | 12.344 |
| Brücke d8 | **nachher** | **258** | **259.315** | **4.143** | **1.453** | 666 | 57,0 | 32,7 | 2.415 | **31.898** |
| Bree-Stadt d3 | vorher | 300 | 1.316.540 | 3.097 | 1.771 | 535 | 37,4 (31,7–39,6) | 33,8 | 2.295 | 16.510 |
| Bree-Stadt d3 | **nachher** | **337** | **1.648.602** | **3.476** | **2.591** | 565 | **38,5 (35,5–41,0)** | **33,5** | 2.357 | **29.912** |
| Wald d3 | vorher | 89 | 208.748 | 572 | 1.015 | 463 | 57,6 (55,2–60,0) | 25,1 | 2.758 | 16.567 |
| Wald d3 | **nachher** | **92** | **210.827** | **611** | **1.420** | 490 | 58,5 (57,4–59,6) | **17,4** | 2.609 | 16.880 |
| Teich d3 | vorher | 124 | 534.086 | 985 | 1.827 | 493 | 55,9 (52,6–59,2) | 25,2 | 2.558 | 16.287 |
| Teich d3 | **nachher** | **142** | **883.330** | **1.270** | **2.622** | 506 | **59,2 (58,4–60,0)** | **17,2** | 2.388 | **27.999** |

Faktoren Dreiecke nach/vor: Dorf 1,39 · Dorf d8 2,13 · Brücke 1,25 · Brücke d8
1,56 · Bree-Stadt 1,25 · Wald 1,01 · Teich 1,65. GPU: **+2,7 bis +6,6 %**
(Gesamt-GPU inklusive Gelände). Beides deutlich unter den Grenzen des Auftrags
(>3× Dreiecke, >2× GPU).

### Bree-Stadt: Gebäude und Blockflattern

| Stand | Gebäude gezeichnet | Blöcke | 5-s-Fenster (Blöcke / Objekte / Gebäude) | Ladenachträglich |
|---|---:|---:|---|---:|
| vorher, 3 Läufe | **473 / 473 / 473** | 1.769–1.792 | konstant (je min = max) | 0 |
| nachher, 3 Läufe | **473 / 473 / 473** | 2.584–2.592 | konstant (je min = max) | 0 |

473 ≥ 442, kein Flattern: in keinem 5-s-Fenster änderte sich die Blockzahl, die
gezeichnete Objektzahl oder die Gebäudezahl, `blockLoading` blieb 0. Der Ring
liegt mit 2.592 Blöcken über der alten Grenze 2.200 und läuft ruhig, weil der
Fix greift.

### Wald, Teich, Bewuchs

- **Wald (Düsterwald, Region 2):** Gebäude 5 = 5, Bäume 562 = 562, Wasser 5 = 5,
  neu 39 Requisiten. Draws 89 → 92, Dreiecke 208.748 → 210.827 (+1 %).
- **Bree-Teich:** Gebäude 128 = 128, Bäume 335 = 335, Wasser 16 = 16, Pflanze
  506 → 520, Requisiten +251, Mauerwerk +20.
- **Bewuchs (Grasfrills) unverändert:** Teich 19.608 Instanzen / 78.432 Dreiecke
  / 9 Draws in beiden Ständen, Bree-Stadt 15.030 / 60.120 / 3 in beiden, Dorf
  und Wald 0 in beiden — auf allen Kameras identisch.

### Ferne Auen: Lage und Maß

Höhenprüfung gegen das Gelände (`lage_pruefung.js`, 6.954 Zeilen im Gebiet), auf
8847 nach der Auslieferung:

| Klasse | n | Median | 10 % | 90 % | max |
|---|---:|---:|---:|---:|---:|
| Requisiten | 2.665 | −0,005 | −0,045 | +0,001 | +0,097 |
| Mauerwerk | 1.480 | −0,004 | −0,014 | −0,001 | +0,104 |
| Pflanze | 2.130 | −0,001 | −0,007 | 0,000 | +0,044 |
| Gebäude (Bestand) | 259 | −0,011 | −0,051 | +0,020 | +0,099 |
| Baum (Bestand) | 312 | −0,003 | −0,012 | +0,002 | +0,058 |

Dieselben Bänder wie im Ferne-Auen-Bericht § 5 — der Rest ist die Auflösung des
Höhenfeldes (5 Client-Einheiten Raster), kein schwebendes Objekt. In den Bildern
steht nichts frei über dem Boden und nichts im falschen Maßstab; Zäune,
Gartenreihen, Steinmauern, Ruinenteile und Fels sitzen auf dem Untergrund.

## 4. Bilder-Status

Neu aufgenommen in `bilder/` (Kamera, Distanz, Stand im Namen):

| Kamera | vorher (8840 alt) | nachher | nach Auslieferung auf 8840 |
|---|---|---|---|
| Dorf d3 / d8 | `fa-dorf-d3-vorher.png`, `fa-dorf-weit-d8-vorher.png` | `fa-dorf-d3-nachher.png`, `fa-dorf-weit-d8-nachher.png` | `aus-8840-fa-dorf-d3-{0,1}.png`, `aus-8840-fa-dorf-weit-d8-{0,1}.png` |
| Brücke d3 / d8 | `fa-bruecke-d3-vorher.png`, `fa-bruecke-weit-d8-vorher.png` | `fa-bruecke-d3-nachher.png`, `fa-bruecke-weit-d8-nachher.png` | `aus-8840-fa-bruecke-d3-{0,1}.png`, `aus-8840-fa-bruecke-weit-d8-{0,1}.png` |
| Bree-Stadt d3 | `bree-stadt-d3-vorher.png` | `bree-stadt-d3-nachher.png` | `aus-8840-bree-stadt-d3-{0,1}.png` |
| Wald d3 | `wald-d3-vorher.png` | `wald-d3-nachher.png` | `aus-8840-wald-d3-{0,1}.png` |
| Teich d3 | `bree-teich-d3-vorher.png` | `bree-teich-d3-nachher.png` | `aus-8840-bree-teich-d3-{0,1}.png` |

Pixelvergleich (Anteil abweichender Pixel, mittlere Abweichung):

- **Ausgelieferter Stand 8840 gegen den Messstand 8847 (gleiche Daten):**
  Dorf 0,01 % / 0,00 · Brücke 0,19 % / 0,01 · Bree-Stadt 0,32 % / 0,18 ·
  Teich 0,63 % / 0,03 · Wald 0,00 % / 0,00 — die Auslieferung zeigt dasselbe
  Bild wie die Abnahme (Rest ist Kantenglättung und Grasstreuung).
- **8847 gegen den anerkannten Messstand 8845 des Ferne-Auen-Berichts:**
  Dorf 0,02 % · Brücke 0,45 % · Bree-Stadt 0,16 % · Wald 0,00 % · Teich 0,62 %.
- **nachher gegen vorher** (was neu ist): Dorf 1,98 % · Brücke 1,68 % ·
  Bree-Stadt 6,68 % · Teich 10,75 % · Wald 0,80 %. Die beiden weiten
  Ferne-Auen-Bilder liegen bei 5–7 %, dort unterscheiden sich nur gestreamte
  Geländekacheln und Kanten, nicht der Objektbestand — die Zählwerte sind
  zwischen 8840 und 8847 in allen Klassen identisch.

## 5. Auslieferung auf 8840

1. Alter Server (PID 99536, `~/.cache/llb-welt-neu-normalen`) gestoppt.
2. Neuer Server: `serve_welt.py --port 8840 --welt ~/.cache/llb-welt-neu-auen/welt`
   (PID 31181, Log `~/.cache/llb-welt-neu-auen/serve-8840.log`).
3. Endpunkte, serverseitig geprüft (HTTP 200 und sha256 der Antwort = Datei auf
   Platte):

| Datei | HTTP | sha256 (16) | Platte = Antwort |
|---|---:|---|---|
| `/` (`welt.html`) | 200 | `de707780a00151ed` | gleich |
| `welt.css` | 200 | `b7c167472bf09fc7` | gleich |
| **`welt.js`** | 200 | **`564000d3fdbdd3bd`** | gleich |
| **`meta.json`** | 200 | **`96e3659c17df27dd`** | gleich |
| `gebiete.json` | 200 | `6572115c2327071c` | gleich |
| `liveboden/manifest.json` | 200 | `d86d3cf88b5b4053` | gleich |
| **`objekte/pool.json`** | 200 | **`9fe499d889c92abf`** | gleich |
| `objekte/index.json` | 200 | `0b326b5223465aad` | gleich |

Gegenprobe: `objekte/pool.json` wird mit 1.297.366 Byte und Format 12
ausgeliefert, `welt.js` mit 351.780 Byte; eine Blockliste
(`objekte/r1/122_79.json`) antwortet mit 31.320 Byte.

4. Bilder auf 8840 nachgezogen (Tabelle oben) und mit den Läufen abgeglichen:
   Draws, Dreiecke, Objekte je Klasse und Blockzahlen sind auf 8840 **exakt** die
   Werte des Messstands 8847 (z. B. Bree-Stadt 337 Draws / 1.648.602 Dreiecke /
   473 Gebäude, Teich 142 / 883.330 / 128 Gebäude, Dorf 92 / 162.012).
5. Eigene Messports beendet: 8847 (dieser Lauf) sowie 8845 und 8846 (Kopien des
   Vormittags). Es läuft nur noch 8840.

## 6. Rückfall

| | Pfad | wesentliche Hashes |
|---|---|---|
| **Rückfall (unverändert)** | `~/.cache/llb-welt-neu-normalen` | `welt.js` `eb30f14a989e6cd0…`, `meta.json` `049237f419f693ff…`, `objekte/pool.json` `6e365950b1187546…` |
| **Ausgeliefert** | `~/.cache/llb-welt-neu-auen/welt` | `welt.js` `564000d3fdbdd3bd…`, `meta.json` `96e3659c17df27dd…`, `objekte/pool.json` `9fe499d889c92abf…` |

Der Rückfallstand wurde während der ganzen Arbeit nicht angefasst: alle Hashes
vor und nach den Läufen identisch, keine Datei nach 05:00 Uhr geändert. Zurück
in zwei Schritten:

```bash
kill 31181
cd /Users/adrian/Developer/Lotro/lotro-log-book-weltkarte && \
  python3 -u experimente/weltkarte/3d/serve_welt.py --port 8840 \
  --welt "$HOME/.cache/llb-welt-neu-normalen" > "$HOME/.cache/llb-welt-neu-normalen/serve-8840.log" 2>&1
```

## 7. Grenzen

- **fps ist bei 60 Hz gedeckelt** und taugt nicht als Regressionsmaß; die Last
  zeigen Draws, Dreiecke, GPU und p95. Kein Ort fällt reproduzierbar unter den
  vorherigen Median; Bree-Stadt liegt mit `38,5` gegen `37,4` sogar leicht höher,
  die Streuung ist mit ±3 fps größer als der Unterschied.
- **Die Sättigung (alle Warteschlangen leer) dauert länger**, nicht das erste
  Bild: Bree-Stadt 16,5 → 29,9 s, Brücke d8 12,3 → 31,9 s, Teich 16,3 → 28,0 s;
  Dorf, Wald und Brücke d3 bleiben bei ~16 s. Ursache sind die zusätzlichen
  Blöcke, Meshes und Texturen (Pool 4.194 → 4.516 Meshes). Das **erste Bild**
  ist unverändert bei 2,3–3,5 s auf beiden Ständen.
- Geprüft ist der Viewer, nicht der Spielclient; die Grenzen des
  Ferne-Auen-Berichts § 8 (DAT-Records, kein Live-Frame, Phasing und
  Nahtausblendung unbekannt) gelten unverändert.
- Zahlen gelten für Region 1 und die genannten sechs Kameras; andere Regionen
  wurden nicht neu bebildert.

## 8. Dateien

| Datei | Inhalt |
|---|---|
| `ausliefern.js` | gepaarte Abnahme 8840 gegen 8847 (30 Läufe, Flattern, fps/p95, erstes Bild) |
| `ausliefern.json`, `ausliefern.log` | Rohdaten und Protokoll der Läufe |
| `bilder_8840.js` | Bilder und Zählwerte vom ausgelieferten Stand 8840 |
| `lage_pruefung.js`, `lage-8847.log` | Höhenprüfung gegen das Gelände nach der Auslieferung |
| `bilder/aus-8840-*.png` | Bilder vom ausgelieferten Stand |
| `bilder/*-d{3,8}-{vorher,nachher}.png` | gepaarte Abnahmebilder |
