# Fehlende Laufzeitpaare: 8840 (ausgeliefert) gegen 8843 (Klassenkandidat)

Stand 13.12.2026, Arbeitsbaum `experiment/weltkarte`. Kein Umbau, kein Build, kein
Commit, keine Umschaltung. Beide Server liefen durchgehend und wurden nicht neu
gestartet.

## 1. Auftrag und Umgebung

Gemessen wurden die **gepaarten Laufzeitwerte**, die in der Abnahme fehlten:
bisher lag nur das Paar 8842 (Namensfilter) gegen 8843 vor. Neu ist das Paar
**8840 (ausgelieferter Stand) gegen 8843 (Klassenkandidat)**, je Ort ein frischer
Browser und beide Stände hintereinander, alternierend.

| | 8840 | 8843 |
|---|---|---|
| Datenordner | `~/.cache/llb-weltkarte-3d/welt` | `~/.cache/llb-weltkarte-3d/welt-flag` |
| Prozess | `serve_welt.py` (Standard) | `serve_welt.py --port 8843 --welt …/welt-flag` |
| Poolformat | 8 | 10 |
| Klassen | Gebäude, Baum, Pflanze, Sonstiges, Türen und Tore, Requisiten | zusätzlich 6 Mauerwerk, 7 Wasser |
| Meshes im Pool | 4.001 | 4.194 (+193) |
| Texturen im Pool | 1.323 | 1.375 (+52) |

Die Angaben stammen direkt aus `/objekte/pool.json`, nicht aus einem Bericht
übernommen.

**Fremde Last:** vor dem Start `pgrep -fl chrome-headless` leer, nur die eigenen
Chromium-Instanzen des Laufs. Nach dem Lauf ebenfalls leer; beide Server antworten
mit 200. Die Lastanzeige von 2,4 / 7,9 / 8,0 stammt aus dem Messlauf selbst
(Chromium + GPU + die beiden Python-Server). Ausnahme siehe Abschnitt 6: der
**erste Walddurchgang** hatte eine langsame Ladephase und wird als Messtücke
geführt; der Wiederholungslauf ist sauber.

**Rundenbudget:** 18 Messrunden (3 Orte × 2 Stände × 3 Abstände) plus 6 Runden
Wiederholung Wald = **24 von höchstens 30 Runden**. Die 1100×700-Regel war nicht
nötig: alle 18 Paare luden vollständig (alle Warteschlangen leer, Zahlen stabil).
Dazu kam ein kurzer Seitenaufruf je Stand nur zur Blocknamens-Kontrolle, ohne
Messfenster und ohne Messrunde.

## 2. Orte und Kameras

Alle drei Kameras sind die Abnahmekameras des Klassenlaufs (`probe_regel.js`), damit
die Bilder und Zahlen mit der früheren Abnahme vergleichbar bleiben.

| Ort | Region | Weltkoordinate | Block | Hinweis |
|---|---:|---|---|---|
| Waldblock | 2 (Düsterwald, Rhovanion) | x −51,4 / z −13,9 | **119,138** (Standpunkt) | Kamera des Klassenlaufs; Bäume im Bild aus den Nachbarblöcken, u. a. 119,137 |
| Bree-Stadt | 1 (Breeland) | x −51,22 / z −30,64 | **119,117** | Häuserkontrolle der früheren Abnahme |
| Bree-Teich | 1 (Breeland) | x −50,436 / z −28,138 | **120,120** | Teich `06001394`, Pegel 389,76 |

Die Blocknummern folgen der Blockmitte des Viewers (Blockmitte = Ursprung + 0,4,
Raster 0,8), abgeglichen mit den tatsächlich geladenen Blockdateien
(`state.objekte.blocks`). Am Waldstandpunkt selbst (Block 119,138) liegt keine
Objektdatei; die Bäume im Bild stammen aus den Nachbarblöcken.

Der in der Aufgabe zuerst genannte Ordner `export-regel-Notizen` existiert nicht;
der Waldblock kommt daher aus dem **Klassenlauf** (Priorität 2 der Aufgabe), nicht
aus einem neu gewählten Region-1-Block. Ein Region-1-Ersatzkandidat (Block
136,136, Nordhöhen) wurde verworfen: dort steht die Kamera an einer Felswand, das
Bild ist kein Waldbild.

## 3. Verfahren

- **Frischer Browser je Ort und Stand** (`chromium.launch`, `--use-angle=metal`,
  1440×900, `deviceScaleFactor: 1`), Reihenfolge je Ort alternierend:
  Wald 8840→8843, Bree-Stadt **8843→8840**, Teich 8840→8843.
- Kamera gesetzt, `liveReplan()`, dann warten bis **alle** Warteschlangen leer sind
  (Terrain, Ebenen, Blöcke, Meshes, Mesh-Bedarf, Textur-Uploads, Stufen), die
  Zählwerte (Instanzen/Draws/Dreiecke/Meshes) **4 s unverändert** stehen und
  mindestens 12 s seit dem Kamerasetzen vergangen sind. Danach die Kamerahöhe auf
  das geladene Terrain nachziehen (`heightCorrection` war in allen 18 Runden 0)
  und erneut abwarten, falls sich etwas geändert hat.
- **5 s stabiles Fenster** bei stehender Kamera über `requestAnimationFrame`:
  fps, Median, p95 und Maximum der Frame-Abstände. Nach dem Fenster wird geprüft,
  dass die Warteschlangen weiterhin leer sind; sonst wird nachgesetzt und einmal
  neu gemessen (in keiner Runde nötig, `remeasured` nirgends gesetzt).
- GPU = **Objektspeicher des Viewers in MiB** (Texturen + Meshes, `textureBytes +
  meshBytes`), wie in der früheren Abnahme, plus Terrain-GPU getrennt. Das ist
  **keine GPU-Zeit**.
- Bild je Runde: `bilder/rest2-<ort>-<port>-a1-<abstand>.png`.

**Wichtig zur fps-Zahl:** Der Lauf ist vsync-gebunden. Die Frame-Abstände liegen
auf 16,7 / 33,3 / 50 ms, also 60 / 30 / 20 Hz. Eine fps-Zahl unter 60 heißt
„Frames werden verworfen“, nicht „die GPU braucht länger“. Deshalb stehen p95 und
Median daneben; fps allein ist hier das schwächste Signal.

Rohdaten: `restpaare-8840.json`, `restpaare-8840-wald2.json`,
`logs/restpaare-8840.log`, `logs/wald-wiederholung.log`.

## 4. Tabelle: 8840 gegen 8843

Faktor = 8843 / 8840. Dreiecke und GPU sind die belastbaren Größen; fps ist
vsync-quantisiert (siehe oben).

| Ort | Abstand | Draws | Instanzen | Dreiecke | Objekt-GPU MiB | Terrain-GPU MiB | fps | p95 ms | Faktor Dr / Tri / GPU / fps |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Waldblock | 1,5 | 65 → 78 | 433 → 499 | 145.662 → 188.790 | 320,1 → 326,1 | 89,9 → 89,9 | 60,0 → 60,0 | 18,6 → 18,7 | 1,20 / 1,30 / 1,02 / 1,00 |
| Waldblock | 3 | 75 → 90 | 494 → 564 | 167.601 → 209.166 | 322,1 → 328,3 | 92,4 → 92,4 | 60,0 → 60,0 | 18,6 → 18,6 | 1,20 / 1,25 / 1,02 / 1,00 |
| Waldblock | 8 | 111 → 140 | 741 → 873 | 212.870 → 229.628 | 326,0 → 333,1 | 170,0 → 170,0 | 60,0 → 60,0 | 18,6 → 18,6 | 1,26 / 1,08 / 1,02 / 1,00 |
| Bree-Stadt | 1,5 | 218 → 249 | 1.994 → 2.071 | 1.294.887 → 1.315.677 | 328,2 → 333,0 | 157,8 → 156,0 | 33,5 → 30,6 | 49,9 → 50,0 | 1,14 / 1,02 / 1,01 / 0,91 |
| Bree-Stadt | 3 | 247 → 290 | 2.898 → 3.030 | 1.276.916 → 1.357.948 | 336,5 → 342,5 | 162,5 → 160,7 | 31,9 → 30,3 | 35,4 → 48,9 | 1,17 / 1,06 / 1,02 / 0,95 |
| Bree-Stadt | 8 | 214 → 263 | 2.986 → 3.453 | 595.887 → 1.372.473 | 342,3 → 348,9 | 246,2 → 251,4 | 38,7 → 32,0 | 34,9 → 50,0 | 1,23 / **2,30** / 1,02 / 0,83 |
| Bree-Teich | 1,5 | 65 → 73 | 480 → 491 | 191.652 → 202.292 | 308,7 → 312,9 | 139,4 → 142,1 | 52,2 → 60,0 | 33,5 → 18,6 | 1,12 / 1,06 / 1,01 / 1,15 |
| Bree-Teich | 3 | 97 → 126 | 947 → 1.003 | 498.159 → 528.941 | 313,4 → 318,6 | 145,5 → 148,2 | 55,2 → 60,0 | 33,3 → 18,6 | 1,30 / 1,06 / 1,02 / 1,09 |
| Bree-Teich | 8 | 169 → 212 | 2.131 → 2.405 | 850.375 → 1.135.244 | 330,0 → 336,2 | 243,1 → 245,5 | 42,4 → 60,0 | 34,7 → 18,6 | 1,25 / 1,33 / 1,02 / 1,42 |

Die Wald-fps stammen aus dem Wiederholungslauf (Abschnitt 6); Objektzahlen,
GPU und Terrain aus dem Hauptlauf. Beide Läufe zeigen dort **exakt dieselben**
Instanz-, Draw- und Dreieckszahlen.

**Gegenprobe zur früheren Abnahme:** Die Objektzahlen stimmen mit den dortigen
Zeilen für „heute“ (8840) und „neu“ (8841, derselbe Pool wie `welt-flag`) **exakt**
überein – Wald 433/65/145.662 gegen 499/78/188.790, Bree-Stadt 2.986/214/595.887
gegen 3.453/263/1.372.473, Teich 480/65/191.652 gegen 491/73/202.292. Die Paare
sind also dieselben Stände wie damals, und 8843 liefert heute den Flag-Pool, nicht
den vollen Klassenpool.

**Objektspeicher plus Terrain** (nicht in der Tabelle, gleiche Aussage):

| Ort | 8840 1,5 / 3 / 8 | 8843 1,5 / 3 / 8 | Faktor |
|---|---|---|---|
| Waldblock | 410,0 / 414,5 / 496,0 MiB | 416,0 / 420,7 / 503,1 MiB | 1,01–1,02 |
| Bree-Stadt | 486,0 / 499,0 / 588,5 MiB | 489,0 / 503,2 / 600,3 MiB | 1,01–1,02 |
| Bree-Teich | 448,1 / 458,9 / 573,1 MiB | 455,0 / 466,8 / 581,7 MiB | 1,01–1,03 |

## 5. Was die beiden Stände je Ort unterscheiden

**Bree-Teich 120,120 – Wasserfläche.** Auf 8843 wird die Fläche gezeichnet:
3 / 16 / 15 Wasser-Meshes je Abstand, auf 8840 **0**. Bild
`bilder/rest2-bree-teich-8843-a1-3.png` zeigt die Fläche als weiße, ebene Fläche
auf dem Teichgrund (kein Albedo, Wasser-Shader bewusst nicht angewandt), Bild
`…-8840-a1-3.png` denselben Blick ohne Fläche, der Teich liegt dort nur als
Terrain-Textur. Die Szene ist sonst deckungsgleich (Gebäude 68/131/343 in beiden
Ständen identisch).

**Waldblock 119,138.** Gleiche Kamera, gleiche Szene; 8843 zeichnet mehr Bäume
(389/489/674 → 450/554/797) und zusätzlich 5/5/9 Wasser-Meshes. Das ist der
**Klassifikationsstand** des Baumsatzes (in 8840 noch nicht enthalten), nicht die
Klassenfreigabe.

**Bree-Stadt.** Gebäudezahlen in allen drei Abständen identisch (439/486/265),
Wasser 21/23/13 Meshes nur auf 8843, Bäume 1031/1756/2424 → 1087/1865/2878.

**Mauerwerk:** an allen drei Kameras **0** Meshes auf 8843 – dort steht kein
Mauerwerk der Klasse 6. Der Zuwachs an diesen Orten ist Wasser plus Baumstand,
nicht Mauerwerk.

## 6. Wiederholung Wald (Messtücke im ersten Durchgang)

Der erste Walddurchgang auf 8843 zeigte fps 56,8 / 44,2 / 35,4 bei p95 bis
49,9 ms, während 8840 mit 60,0 / 60,0 / 59,6 lief. Die Objektzahlen waren dabei
dieselben wie im Wiederholungslauf, nur die Ladephase war langsamer (32,9 s statt
17,1 s beim Abstand 8) und der Terrain-Speicher lag um 11,7 MiB höher
(89,9 statt 78,2 MiB bei 1,5). Dieser Durchgang ist damit **kein stabiler
Klassenpreis**, sondern eine Last-/Zustandsphase und wird als Messtücke geführt.

Der Wiederholungslauf in umgekehrter Reihenfolge (8843 zuerst, dann 8840, gleiche
Kamera, 1440×900, Schatten- und Terrainzähler mitprotokolliert) ergab:

| Abstand | 8840 fps / p95 | 8843 fps / p95 | Instanzen | Dreiecke |
|---|---:|---:|---:|---:|
| 1,5 | 60,0 / 18,6 | 60,0 / 18,7 | 433 → 499 | 145.662 → 188.790 |
| 3 | 60,0 / 18,6 | 60,0 / 18,6 | 494 → 564 | 167.601 → 209.166 |
| 8 | 60,0 / 18,6 | 60,0 / 18,6 | 741 → 873 | 212.870 → 229.628 |

Also **kein fps-Nachteil** der Klassenfreigabe am Waldblock; beide Stände liegen
im 60-Hz-Takt. Schattenzähler waren in beiden Ständen 0 (Schatten im Messfenster
nicht neu gezeichnet), Terrain-Draws identisch (71 / 89 / 77).

## 7. Bilanz: was kostet die Klassenfreischaltung

1. **Speicher:** +193 Meshes und +52 Texturen im Pool, im Bild aber nur
   **+1–2 %** Objektspeicher (6–7 MiB je Blick) und mit Terrain **+1–3 %**. Der
   frühere Sprung auf 514 MiB Texturen gehört zum vollen Klassenlauf
   (`welt-regel`, 8.900 Meshes) – **der läuft auf 8843 nicht**. Der Kandidat auf
   8843 ist der Flag-Pool `welt-flag` und damit speicherseitig unauffällig.
2. **Draws: +12–30 %** (Faktor 1,12–1,30, im Mittel ~1,20). Der größte Teil
   kommt aus den zusätzlichen Baum-Meshes je Block, dazu die Wasserflächen.
3. **Dreiecke: +2–33 %**, mit einer Ausnahme: Bree-Stadt bei 8 mit **2,30×**
   (595.887 → 1.372.473). Diese Verdopplung ist **nicht** die Klassenfreigabe,
   sondern der Baum-Klassifikationsstand: die frühere Kontrolle (8842, gleicher
   Code wie 8840) zeigt dort ebenfalls 1.362.453 Dreiecke. 8840 zeichnet an
   dieser Kamera schlicht weniger Bäume.
4. **fps:** kein Nachweis eines Klassenpreises, aber auch keine Bestätigung von
   „gleich schnell“. Bree-Stadt bleibt beidseitig in der 30-Hz-Stufe
   (33,5 → 30,6; 31,9 → 30,3; 38,7 → 32,0); der einzige Rückgang (Abstand 8)
   fällt mit der Dreiecksverdopplung aus dem Klassifikationsstand zusammen. Am
   Teich liegt 8843 mit 60 fps über 8840 (42–55), am Waldblock liegen beide bei
   60. Wegen der 60/30-Hz-Quantisierung ist das kein Belastbarkeits-, sondern nur
   ein „kein Ausreißer“-Befund.
5. **Wasserfläche:** technisch sauber und vollständig geladen, je Blick 3–23
   Meshes. Der sichtbare Zustand ist die weiße Fläche ohne Wasser-Look – wie in
   der früheren Abnahme beschrieben, kein Messfehler.

**Kurz:** An den drei geprüften Orten kostet die Klassenfreischaltung
**1,12–1,30× Draws, 1,02–1,33× Dreiecke und 1–2 % Objektspeicher**; die fps
bleiben in derselben Vsync-Stufe, mit einem Rückgang an Bree-Stadt 8, der zur
Dreiecksverdopplung aus dem Klassifikationsstand gehört. Der sichtbare Zugewinn
an diesen Stellen ist die Wasserfläche;
Mauerwerk kommt dort nicht vor. Der große Dreieckssprung bei Bree-Stadt 8 gehört
zum Klassifikationsstand, nicht zur Freigabe. Ein Urteil über Mauerwerk-Kosten
(z. B. Isengard) ist mit diesem Lauf **nicht** verbunden – dafür wäre der volle
Klassenpool nötig, der auf 8843 nicht läuft.

## 8. Grenzen dieser Messung

- GPU ist Objektspeicher (MiB), **keine GPU-Zeit**; eine Aussage über Frame-Kosten
  der GPU stützt sich hier allein auf fps/p95 und ist vsync-quantisiert.
- Drei Orte, neun Blicke je Stand. Keine Aussage über Isengard, Ferne Auen oder
  Regionen außerhalb dieser Kameras.
- Der erste Walddurchgang bleibt als Messtücke in `restpaare-8840.json` stehen
  (Werte unverändert dokumentiert); die Tabelle nutzt für Wald die Wiederholung.
- Kein Neubau, keine Umschaltung: 8840 und 8843 laufen unverändert weiter.
