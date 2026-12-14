# Kachelraster Teil 2 (Weg a): tragende Basisschicht — abgeschlossen, ausgeliefert (14.12.2026)

**Ergebnis: Gate bestanden, 8840 umgeschaltet.** Das blockweise Raster ist weg:
Im Live-Bereich bleiben in allen drei Prüfszenen **0 Radar-Pixel** (vorher
0,10 % / 1,68 % / 0,02 %), die Bildrate ist an keiner Stelle schlechter
(Unterschiede 0,0–0,9 fps, p95 0,1–0,6 ms, alles in der Streuung), der Kaltstart
ist gleich. 8840 dient jetzt `~/.cache/llb-welt-neu-raster2/welt` aus
(`welt.js` `9f8c078c…`); **Rückfall ist `~/.cache/llb-welt-neu-auen/welt`**
(`welt.js` `564000d3…`). Nichts committet, nichts gepusht.

## 1. Ursache und Fix

Die Unterlage (`buildLiveBasis`) entschied anhand der Deckung des **vollen**
Stapels (`cells` im Blockbündel), wo sie Basismaterial malt. Der Mittelblock
zeichnet seit Teil 1 aber nur **drei** Zeilen (Flächenwahl). Zellen, die der
volle Stapel deckt, die drei gezeichneten Zeilen aber nicht, bekamen deshalb
keine Unterlage — das Radar schien in Blockgröße durch (Bree: bis 37,7 % eines
Blocks).

Neu in `welt.js`:

- `drawnCoverage(bundle, rows)` — 32×32-Deckung aus dem **effektiv gezeichneten**
  Stapel: Dreiecks-Fußabdruck (Indexpuffer, Gitter `x = v % 33`, `y = v / 33`)
  × A8-Maske, Abtastung in der Zellmitte. Der Shader liest die Maske mit
  `vMaskUv` = Vertexgitter ohne Flip (`uMaskFlip = 0`), die Abtastung folgt dem.
- `loadLiveLayers` wählt die Deckung: voller Stapel (Nahblock) weiter
  `basisData.cells`, sonst `drawnCoverage`. `buildLiveBasis(…, coverage)` malt
  Basismaterial genau in die Lücken — **Material des Blocks** (Client-
  Basisraster), keine Fremdfarbe.
- Beim Hochwachsen Mittel → Nah werden alte Masken- und Unterlagen-Bytes jetzt
  abgezogen statt doppelt gezählt (der GPU-Zähler war nach jedem Nachladen zu
  hoch und konnte Blöcke vorzeitig freigeben).

**Nebenauftrag „nur Live-Boden“** (aus dem Stand auf 8842) ist übernommen und
bleibt: `NUR_LIVE_BODEN = true`, `setGroundMode()` landet immer auf `live`,
gespeicherte `mql.welt.bodenmodus` wird gelöscht und ignoriert, Region ohne
Live-Paket fällt nicht mehr auf Bake zurück, `#boden` und `#radar` sind aus
`welt.html` entfernt, `#liveboden` ist fest gedrückt. Bake und Radar bleiben als
Rollback im Code.

## 2. Deckung — Radaranteil im Bild

Gemessen an den Deckungsbildern (`probe_scenes3.js`: Live-Boden weiß, Radar
schwarz, Objekte und Bewuchs aus, gleiche Kamera). „Fläche“ ist der
Vereinigungsbereich, in dem **ein** Stand Live-Boden zeigt (damit zählen Himmel
und unbeleuchteter Hintergrund nicht mit); „Radar“ sind die schwarzen Pixel
darin.

| Szene | Kamera | Fläche | Radar vorher | Radar nachher | schwarz→weiß |
|---|---|---:|---:|---:|---:|
| Teich | `(−50,4363; −28,1375)`, dist 2,5 | 1.418.195 px | 1.367 px = **0,10 %** | **0 px = 0,00 %** | 1.367 px |
| Bree-Dorf | `(−51,22; −30,64)`, dist 8 | 540.211 px | 9.089 px = **1,68 %** | **0 px = 0,00 %** | 9.089 px |
| Waldrand | `(−50,42; −28,85)`, dist 3 | 1.345.017 px | 216 px = **0,02 %** | **0 px = 0,00 %** | 216 px |

Bilder: `n3-<szene>-deckung.png` (nachher) gegen `v3-<szene>-deckung.png`
(vorher), `…-normal.png` (Farbe ohne Objekte), `…-szene.png` (Vollbild mit
Objekten und Bewuchs), `…-bloecke.png` (Blockgitter), `…-geometry.json`.
Die stärksten sichtbaren Deckungssprünge zwischen Nachbarblöcken sinken in Bree
von 0,339 / 0,339 / 0,332 auf 0,292 / 0,272 / 0,238; die Restwerte sind
Abtastartefakte an flachen Blickwinkeln (Punkte eines Blocks liegen hinter
Hügeln), im Pixel verschwindet das Radar vollständig. Im Wald bleiben die
Blocksprünge bei 0,110 / 0,105 / 0,099 (dieselbe Abtastschwäche, dort liegen nur
216 Radar-Pixel im Bild, die nachher weg sind).

**Blockweise am Teich** (Teil-1-Verfahren, 27×27 Punkte je Block, nur dort
belastbar, weil die Kamera flach und unverdeckt schaut): Mittel 0,987 → 0,987,
4 Blöcke unter 0,95 (0,858 / 0,88 / 0,93 / 0,95) — dieselben vier wie vorher,
alle am Bildrand und ohne sichtbares Radar; größter Nachbarschritt 0,127 →
0,126.

## 3. Deckung — aus den Bündeln gerechnet (belastbar, ohne Browser)

`analyse_deckung.py` rechnet die 32×32-Deckung je Block aus Manifest und Bündeln
und beantwortet, was der Tier zeichnet. Validierung: der volle Stapel ergibt die
im Bündel gespeicherte `cells` (Abweichung nur an weichen Rändern). „Radaranteil“
= Restdeckung `(255 − Deckung)/255` über Zellen ohne Unterlage (Unterlage ist
deckend).

| Kamera | Gruppe | Blöcke | Radar vorher | Radar nachher | Unterlagenzellen |
|---|---|---:|---:|---:|---:|
| Teich, Radius 6 | nah | 34 | 0,0000 | 0,0000 | 798 → 722 |
| | mittel | 99 | **0,0605** (max 0,369) | **0,0000** (max 0,0005) | 6.998 → 14.401 |
| Bree, Radius 9,6 | nah | 33 | 0,0000 | 0,0000 | 798 → 798 |
| | mittel | 100 | **0,0786** (max 0,377) | **0,0000** (max 0,0003) | 4.977 → 15.881 |
| Wald, Radius 5,8 | nah | 37 | 0,0000 | 0,0000 | 798 → 722 |
| | mittel | 100 | **0,0673** (max 0,369) | **0,0000** (max 0,0005) | 4.995 → 13.938 |

Damit ist die Gate-Größe „Radaranteil 0“ auf beiden Wegen belegt: am Pixel
(0 px in drei Szenen) und in den Daten (0,0000 je Mittelblock).

## 4. Kantensprung an den Messkanten

Teich-Kamera, Gras-Pixel, gleiche Punkte in beiden Ständen
(`messung3.py kanten/hochpass`):

| Messkante | Farbkante vorher | nachher | Hochpass vorher | nachher | Sprung vorher | nachher |
|---|---:|---:|---:|---:|---:|---:|
| Teil-1-Kante `x=−52,8, z=−26,8` | – | – | 10,94 | 11,20 | 3,3 | 3,3 |
| Blockkante `x=−51,20, z=−29,20` | – | – | 11,62 | **11,62** | 28,7 | **28,7** |
| Blockkante `x=−52,00, z=−26,80` | 32,33 | **32,33** | 8,43 | **8,43** | 39,0 | **39,0** |
| Blockkante `x=−50,00, z=−28,80` | – | – | 17,85 | **17,85** | 62,3 | **62,3** |

Drei der vier Kanten sind **pixelgleich** (der Nahbereich ist unberührt). An der
Teil-1-Kante steigt der Hochpass um 2 % (10,94 → 11,20): dort ersetzt die
Unterlage die letzten ~2 % Radar durch Basismaterial, der Sprung bleibt 3,3. Die
großen Farbkanten (28–62 Stufen) sind Material- und Höhenübergänge, kein Raster —
Teil 1 hat das mit dem Deckungsprofil belegt. Das Deckungsprofil quer zur
Teil-1-Kante ist in beiden Ständen auf beiden Seiten 1,00 (einzelne Punkte
0,82–0,88 sind halbtransparente Maskenränder, kein Radar).

## 5. Kosten

| | Teich 2,5 | Teich 4 | Teich 8 | Bree 8 | Wald 3 |
|---|---:|---:|---:|---:|---:|
| Schicht-Draws vorher = nachher | 336 | 472 | 804 | 857 | 472 |
| Bodendreiecke der Schichten | 210.606 | 328.674 | 544.432 | 571.136 | 274.670 |
| Unterlagen-Draws vorher | 11 | 22 | 26 | 24 | 15 |
| Unterlagen-Draws **nachher** | 31 | 75 | 190 | **317** | 32 |
| Unterlagen-Zellen (Summe geladener Blöcke) | 8.818 → 16.603 | – | – | 31.428 → 70.398 | – |

Die Unterlage kostet **+16 bis +293 Draws** und je Block bis zu 1.024 Zellen
(2.048 Dreiecke); die Schicht-Draws und -Dreiecke bleiben gleich. GPU: die
Unterlage belegt 1.024 B Maske + Indexpuffer je Block (`gpuBasis` 367 KB im
Bree-Bild), der Kaltstart lädt **kein einziges Byte** mehr (identische
`bytes`/`requests`). Wenn die Draws je stören, ist die billigere Variante **ein
Material je Block** (häufigstes Basismaterial der Lückenzellen, 1 Draw statt 2–3):
eine Gruppierung in `buildLiveBasis`. Nötig war sie nicht.

## 6. Bildrate (gepaart, 8840 = A, 8848/neu = B)

**Ohne Drosselung** (`messplatz.sh --prio normal`, ein Chromium, zwei Tabs,
5 Wiederholungen à 4 s, erste 800 ms Warmlauf verworfen, Median und Streuung):

| Szene | A fps (Streuung) | B fps (Streuung) | A p95 | B p95 |
|---|---|---|---|---|
| Teich 2,5 | 25,0 (1,9) | **25,9** (2,4) | 50,7 ms (0,5) | 50,2 ms (0,6) |
| Teich 4 | 19,2 (1,8) | **19,2** (2,5) | 66,8 ms (0,9) | 66,7 ms (16,9) |
| Teich 8 | **14,1** (0,4) | 13,9 (1,6) | 82,7 ms (15,8) | 83,3 ms (17,5) |
| Bree 8 | 13,6 (0,7) | 13,6 (1,3) | 83,3 ms (16,1) | 83,1 ms (1,7) |
| Wald 3 | 19,3 (2,4) | **19,7** (1,5) | 67,1 ms (32,8) | 66,7 ms (1,1) |

Kein Rückfall: fps-Differenz −0,2 bis +0,9 (Streuung 0,4–2,5), p95-Differenz
−0,6 bis +0,6 ms. Bree fährt dabei 317 statt 24 Unterlagen-Draws. Die absoluten
Zahlen liegen unter Teil 1 (dort 40–60 fps), weil der Rechner während der
Messung anderweitig beschäftigt war — für den Vergleich zählt das Paar, nicht
der Absolutwert.

**Mit Drosselung** (normaler Messplatz, `taskpolicy -c background`, `nice 19`):
Teich 2,5 10,2/10,1 fps, Teich 4 11,0/10,3, Teich 8 8,1/8,0, Bree 8 8,9/8,4,
Wald 3 6,3/6,4, p95 bis 1.704 ms Streuung. **Diese Zahlen sind ein Messartefakt
der Drosselung, kein Renderer-Rückfall** — die gepaarte Richtung bleibt aber auch
dort neutral.

## 7. Kaltstart (frischer Tab, Region 1, Standardkamera, `--prio normal`)

| | B (neu, 8848) | A (alt, 8840) |
|---|---|---|
| `meta.json` bis Zustand | 231 ms | 1.210 ms (erster Aufruf, Server-Cache leer) |
| erstes Live-Bild | 1.147 ms | 1.219 ms |
| Live-Bestand fertig | 48,1 s | 47,6 s |
| Blöcke / Draws | 431 / 716 | 430 / 716 |
| Bytes / Requests | 134.551.739 / 532 | 134.551.739 / 532 |
| GPU | 226,4 MiB | 225,5 MiB |

Gleich; die Unterlage kommt aus den schon geladenen Bündeln und kostet keinen
einzigen zusätzlichen Request.

## 8. Bilder — kein Rückfall an den übrigen Stellen

Pixelunterschied vorher ↔ nachher (gleiche Kamera, gleicher Stand-Aufbau):

| Szene | ohne Objekte (Mittel / Anteil >25) | Vollbild (Mittel / Anteil >25) |
|---|---|---|
| Teich | 0,07 / 0,13 % | 1,03 / 2,66 % (Objekte luden zu anderen Zeitpunkten) |
| Bree | 0,66 / 1,18 % (genau die Radarstellen) | 0,61 / 1,07 % |
| Wald | 0,14 / 0,22 % | 0,05 / 0,10 % |

Bewuchs, Bäume, Häuser und die fernen Auen sind unverändert; die Änderung liegt
ausschließlich dort, wo vorher Radar durchschien (`n3-bree-szene.png` gegen
`v3-bree-szene.png`, `n3-wald-szene.png` gegen `v3-wald-szene.png`).

## 9. Auslieferung auf 8840

| | Wert |
|---|---|
| neuer Stand | `~/.cache/llb-welt-neu-raster2/welt` (APFS-Klon des alten Standes, 5,0 GB) |
| `welt.js` | `9f8c078c…` = Repo-Quelle `experimente/weltkarte/3d/welt/welt.js` |
| `welt.html` | `786d01b0…` (Knöpfe entfernt, `welt.js?v=7`) |
| Daten | unverändert, `liveboden/manifest.json` `d86d3cf8…` in beiden Ständen |
| alter Stand / **Rückfall** | `~/.cache/llb-welt-neu-auen/welt`, `welt.js` `564000d3…` |
| 8840 | neu gestartet mit dem neuen Ordner; `/`, `/welt.js`, `/welt.html`, `/meta.json`, `/gebiete.json`, `/liveboden/manifest.json`, Blockindex und ein Bündel alle **200** |
| Hash der Auslieferung | `curl /welt.js` = `9f8c078c…`, `curl /welt.html` = `786d01b0…` |
| Zustand | `terrainReady: true`, keine Konsolenfehler, `boden:absent`, `radar:absent`, `liveboden:true` |
| Bilder auf 8840 nachgezogen | `g3-*` gegen `n3-*`: Deckungsbilder **pixelgleich** (Mittel 0,000), Farbbilder 0,02–0,04 Mittel |

Der Messserver auf **8848** ist beendet, die Messkopie
`~/.cache/llb-raster2/welt` bleibt für Nachmessungen liegen. 8841/8842/8843/
8844/8845/8846/8847/8850/8851/8853/8876 wurden nicht angefasst.

## 10. Grenzen

- Der belastbare Deckungswert ist der **Pixel** (0 Radar-Pixel im Live-Bereich)
  und die Rechnung aus den Bündeln (0,0000 je Mittelblock). Die blockweise
  Pixeldeckung ist nur an der Teich-Kamera sinnvoll (flach, unverdeckt); in
  Bree und am Waldrand projiziert sie Punkte hinter Hügel und ist dort zu
  niedrig — deshalb die Flächenmessung statt der Blockmittel.
- Die Absolutwerte der Bildrate sind niedriger als in Teil 1 (Rechnerlast), die
  Aussage ist der gepaarte Vergleich.
- Die Zahl der Unterlagen-Draws hängt von den Materialien in den Lückenzellen ab
  (1–3 je Block); sie ist gemessen (`basisDraws`), nicht geschätzt.
- Der Ferngrund (dist > 5,2) bleibt das gemalte Radar-Bild — so gewollt,
  fortlaufend und kein Blockrechteck.
- Der Repo-Dokumentationseintrag `docs/todos/boden-diagnose-2026-12-13.md` wurde
  nicht angefasst (eine andere Sitzung hat ihn offen); nichts committet.

## 11. Dateien

Bilder (nachher `n3-*`, vorher `v3-*`, auf 8840 nachgezogen `g3-*`) je Szene
`teich`/`bree`/`wald`: `-deckung.png` (weiß = Live, schwarz = Radar),
`-bloecke.png` (Blockgitter), `-normal.png` (Farbe ohne Objekte), `-szene.png`
(Vollbild), `-geometry.json`. Rechnungen: `analyse.json` (Teich),
`analyse-bree.json`. Werkzeuge: `messung3.py` (Deckung je Block, Kanten,
Hochpass, Fläche/Lücken), `analyse_deckung.py` (Deckung aus den Bündeln),
`probe_deckung_node.js` (JS-Funktion gegen Python, ohne Browser). Sonden im
Repo: `probe_scenes3.js`, `probe_perf3.js`, `probe_kaltstart3.js`,
`probe_state2.js`. `vorfix/` enthält die ungültigen Bilder des ersten Laufs
(`bundle.raw` als `ArrayBuffer` statt `Uint8Array` gelesen → Deckung 0; behoben).
