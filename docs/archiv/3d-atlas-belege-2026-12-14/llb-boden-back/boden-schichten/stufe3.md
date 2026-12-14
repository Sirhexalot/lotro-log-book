# Bodenumbau, Stufe 3 — Bündelung und Helligkeit gegen das Spiel

14.12.2026 · Repo `lotro-log-book-weltkarte` (Branch `experiment/weltkarte`), nichts committet.
8840 blieb unberührt (HTTP 200 am Ende); eigener Klon `~/.cache/llb-boden3/welt` auf Port **8854**
(`serve_welt.py --port 8854 --welt ~/.cache/llb-boden3/welt`), Datenordner als Symlinks auf
`~/.cache/llb-welt-neu-schatten`. Export: `experimente/weltkarte/3d/export_schichten3.py` (neu,
unversioniert). Renderer-Patch: `~/.cache/llb-boden3/patch_stufe3.py`, angewendet auf die
Stufe-2-`welt.js` im Klon. Messskripte/Belege: `~/.cache/llb-boden3/` (`probe_*.js`,
`perf-*.json`, `load.json`, `helligkeit.json`, `vergleich/`, `bilder-schichten/`, `bilder-8840/`).
Der Server 8854 wurde nach den Messungen beendet.

## Ergebnis in einem Satz

**Die Bündelung ist gebaut und erreicht das Ziel: 36 Draws statt 497 (1 Draw je Block), 223.592
Dreiecke, 63,20 MB GPU (60,27 MiB, 1,48 MB weniger als Stufe 2) und 1,53 s Paketladezeit; aber das
ist noch nicht der neue Boden**, weil die Helligkeit gegen die Spielaufnahme je Material um
−22,7 % (saubere Grasfläche) bzw. −8,9 % (dokumentierte Metadaten-Box mit Chat-Überlagerung),
+1,4 % (Weg) und −10,4 % (Felsband) abweicht, ein einziger belegter Lichtfaktor dafür nicht
existiert (linear nötig: 1,392–1,735 für Gras, 0,966 für Weg, 1,290 für Fels) und die Rohdaten für
eine ganze Region ohne Streaming nicht tragfähig sind (nur Geometrie 12.850 Blöcke ≈ 507 MB).

## 1. Was gebaut ist

### Export (`export_schichten3.py`)

Aus dem Stufe-2-Paket wird ein selbstständiges Stufe-3-Paket (`~/.cache/llb-boden3/welt/schichten/`):

- **Albedo als 5 komprimierte `TEXTURE_2D_ARRAY`s**, gruppiert nach Format und Größe, mit den
  unveränderten Client-Mipketten: DXT1 1024² ×16, DXT1 512² ×1, DXT3 2048² ×3, DXT3 1024² ×16,
  DXT3 512² ×3 (= 39 Texturen, 51.554.824 B Nutzbytes).
- **A8-Masken als 4 `R8 TEXTURE_2D_ARRAY`s**, nach Größe gruppiert und in Lagenblöcken von höchstens
  256 Lagen (damit auch das WebGL2-Minimum von 256 Lagen genügt): 128² ×256 + 128² ×171 (427
  Masken), 256² ×29, 512² ×5 = 10.207.232 B (exakt die Rohgröße, ohne Mipkette/Polsterung).
- **Zeilenparameter in einer `RGBA32F`-Textur**: 2 Texel je Zeile (u/v, cos/sin, Texturarray/Lage,
  Maskenklasse/Lage, Coverage) = 497 × 32 B = 15.904 B.
- **Geometrie als 16-Bit-Eckencode**: jede Dreiecksecke trägt 11 Bit Gitterknoten (0..1088) + 5 Bit
  blocklokale Zeile (max. 21 Zeilen je Block, also < 32) in einem gemeinsamen `uint16`-VBO
  (`ecken.bin`, 670.776 Ecken = 1.341.552 B); kein Indexpuffer. Die 36 Höhengitter liegen in einer
  `R16UI TEXTURE_2D_ARRAY` 33×33×36 (`hoehen.bin`, 78.408 B); Position und Normale werden im
  Vertex-Shader aus Höhe und Nachbarn berechnet (gleiche Formel wie Stufe 2).

GPU-Zielgröße des 6×6-Pakets: **63.197.920 B = 60,27 MiB** (Stufe 2: 64.675.664 B = 61,68 MiB;
Stufe-2-Vorschlag grob ~88 MB).

| Posten | Bytes | MiB |
|---|---:|---:|
| Albedo-Arrays (5, 39 Texturen) | 51.554.824 | 49,17 |
| Masken-Arrays (4, 461 Masken) | 10.207.232 | 9,73 |
| Ecken `ecken.bin` | 1.341.552 | 1,28 |
| Höhen-Array `hoehen.bin` | 78.408 | 0,07 |
| Zeilenparameter-Textur | 15.904 | 0,02 |
| **Summe GPU** | **63.197.920** | **60,27** |

Dateigröße inkl. `index.json` (172.886 B) und KTX-Headern: 63.358.798 B in **46 Dateien/-Anfragen**
(Stufe 2: 573 Dateien: 1 Index + 39 KTX + 461 Masken + 72 Blockdateien).

### Warum dieser Weg weniger Speicher kostet als der Vorschlag

- Albedo bleibt komprimiert in den Originalformaten und -mipketten (kein Dekodieren zu RGBA8:
  ~289 MB, kein Umkodieren DXT1→DXT5). Die 5 Arrays statt eines Arrays sind nötig, weil WebGL2
  für Größe **und** Kompressionsformat je Array nur einen Wert erlaubt.
- Masken als `R8`-Array statt Atlas: exakt 10.207.232 B; ein Atlas mit 1-px-Fuge bräuchte
  ~11,7 MB, ein RGBA-Atlas 2048² ~16,8 MB.
- Geometrie als 16-Bit-Eckencode + Höhentextur statt duplizierter Knoten je Zeile (Stufe-2-Schätzung
  ~19,5 MB): 1,44 MB statt ~19,5 MB (−18 MB). Ein einziger Draw für alle 36 Blöcke wäre mit
  uint32-Code (+1,34 MB) möglich; für das Ziel „1 Draw je Block“ bleibt es bei uint16 und 36 Draws.
- Gegenüber Stufe 2 insgesamt **−1.477.744 B (−2,3 %)** bei −93 % Draws.

### Renderer im Klon (`welt.js`, `?schichten` bzw. `__welt.setSchichten(true)`)

- Haupt-Bodenshader überspringt im 6×6-Quadrat Kachel und Bake (`uSkipBox` → `uLand`), die 36
  Live-Boden-Blöcke darin werden unterdrückt; außerhalb bleibt 8840-Live-Boden unverändert.
- Eigener Pass `zeichneSchichten`: für jeden der 36 Blöcke genau ein `drawArrays(TRIANGLES, 0,
  cornerCount)` mit den Zeilen des Blocks in gespeicherter Reihenfolge (Blend-Reihenfolge wie
  Stufe 2). Albedo-Array per `textureGrad` mit der Lage aus dem Zeilendatensatz, Maske per
  `textureLod(..., 0.0)` aus dem Maskenarray, Alpha-Test `a <= 0 → discard`, Blend
  `SRC_ALPHA, ONE_MINUS_SRC_ALPHA`, `depthMask(false)`, `polygonOffset(-2,-2)`.
- **Lichtformel unverändert wie Stufe 2 / Boden-Shader:** `lit = srgbZuLinear(albedo) *
  clamp(ambient + hemi*n.y + d*sun, 0, 1)`, `col = linearZuSrgb(lit + lit)`; Sonne 0,55 × Weiß,
  Ambient 0,20 × (226,230,240) aus `1A000000` (Tag t = 0,31), Hemisphäre (0,0,0),
  Lichtrichtung `normalize([-0.568, 0.616, -0.545])`. **Kein zusätzlicher Faktor eingebaut.**
- Coverage `w` bleibt 1,0 (Materialrecord `0x19000000` hat kein lesbares Feld, siehe Stufe 2).

## 2. Zahlen: Draws, Dreiecke, GPU, Ladezeit

| Größe | Stufe 3 | Stufe 2 | 8840 (Wiese-Kamera) |
|---|---:|---:|---:|
| Blöcke im Testquadrat | 36 | 36 | — |
| Draws des Schichtenpasses | **36** (1 je Block) | 497 (13,8 je Block) | — |
| Dreiecke des Schichtenpasses | **223.592** | 223.592 | — |
| Ecken im Puffer | 670.776 | — | — |
| GPU-Paket | **63.197.920 B** (60,27 MiB) | 64.675.664 B (61,68 MiB) | — |
| GPU gesamt Wiese (Live-Basis + Pass) | 199.455.188 + 63.197.920 = **262.653.108 B** | 264,1 MB | 205.795.756 B |
| Netto-GPU gegen 8840 | **+56.857.352 B (+54,2 MiB)** | +58,3 MB | — |
| Draws Szene Wiese (Objekte/Bewuchs an) | 32 Gelände + 104 Objekte + 7 Bewuchs + 114 Live + **36 Schichten = 293** | 754 | 576 |
| Draws Szene Weg | 25 + 86 + 6 + 67 + 36 = **220** | — | 391 |
| Draws Szene Fels | 26 + 108 + 4 + 150 + 36 = **324** | — | 458 |
| Boden-Dreiecke Wiese (Live + Pass) | 104.946 + 223.592 = **328.538** | 328.538 | 252.780 |
| Paketdateigröße | 63.358.798 B in 46 Dateien | 63.442.503 B in 573 Dateien | — |

Quelle: `perf-8854.json`, `perf-8840.json`, `perf-8840b.json`, `bilder-schichten/info.json`.
Die Szenen-Drawzahlen mit Objekten sind aus denselben Gruppen wie im Stufe-2-Bericht
(32+104+7+114+497 = 754 bzw. 576). Mit ausgeblendeten Objekten ist der Pass selbst 36 Draws /
223.592 Dreiecke (`schichtenStats()`).

**Pixelvergleich Stufe 3 gegen Stufe 2 (gleiche Kameras, Objekte aus):** praktisch identisch;
mittlere Abweichung 0,06–0,09/255, 88 % der Pixel exakt gleich, der Rest fast nur ±1/255
(Wiese max. 20, Weg 15, Fels 17 auf einzelnen Randpixeln) — die Bündelung ändert nur die Draw-Zahl.

## 3. Messgeist: Bildrate, Browsermessung, Ladezeit

Alle Browserläufe über `~/.cache/llb-messplatz/messplatz.sh`, ein Browser, Chromium/Playwright,
ANGLE Metal, Apple M3, WebGL 2.0 (`MAX_ARRAY_TEXTURE_LAYERS` 2048, gemessen), Ansicht 1600×1000.

**Bildrate gepaart (`--prio normal`, je 2×4 s rAF):**

| Kamera | 8840 Lauf 1 | 8840 Lauf 2 | Stufe 3 (8854) |
|---|---:|---:|---:|
| Wiese | 60,07 / 59,77 (59,92) | 59,99 / 60,03 (60,01) | 59,99 / 60,03 (**60,01**) |
| Weg | 59,99 / 60,04 (60,02) | 60,04 / 59,99 (60,02) | 60,08 / 60,00 (**60,04**) |
| Fels | 60,00 / 51,74 (55,87)* | 59,99 / 60,04 (60,02) | 60,11 / 60,04 (**60,08**) |

\* Ein einzelner Ausreißer im ersten 8840-Lauf unter Systemlast (Load Average ~4); der
Wiederholungslauf 8840 war an allen drei Kameras bei 59,99–60,04. Stufe 3 selbst war in allen
Läufen 60,0 ± 0,1 fps (rAF-gedeckelt) — **kein messbarer Bildratenverlust**.

**Ladezeit:** Im Perf-Lauf (`probe_perf.js`, weniger Systemlast) `ladezeitMs` des Schichtenpakets
**1.530 ms** (Stufe 2 im Vergleichslauf 5.524–6.164 ms), `terrainReadyMs` Stufe 3 2.614 ms gegen
8840 2.286/2.333 ms (+~0,3 s). Im 3-fachen Kaltlauf (`probe_load3.js`, frische Browser, Systemlast
~4, absolute Werte dadurch ~2× höher): Stufe 3 `terrainReadyMs` 10.783/10.839/10.595 (Median
10.783), `layersReadyMs` 10.871/10.864/10.753, `ladezeitMs` 3.127/3.048/3.044 (Median 3.048);
Stufe 2 `terrainReadyMs` 11.601/11.261/11.932, `ladezeitMs` 5.598/5.524/6.164; 8840
`terrainReadyMs` 10.624/10.036/10.313 (Median 10.313). Also **Paketladezeit etwa halbiert**
(46 statt 573 Anfragen), Seitenbereitschaft +0,3–0,5 s gegenüber 8840.

## 4. Helligkeit gegen die Spielaufnahme

Referenz sind die Spielaufnahmen unter `~/.cache/llb-spielbilder/` und die Metadaten
`~/.cache/llb-boden-back/licht-und-gras/spielbilder.json`. Gemessen wurde jeweils der Mittelwert
über definierte Rechtecke (8-Bit-RGB), Luminanz nach Rec.709 (`Y' = 0,2126 R + 0,7152 G +
0,0722 B`), lineare Luminanz `Y` aus sRGB-dekodierten Pixelwerten, Abweichung
`(Schichten − Spiel) / Spiel`; Faktor `Y_Spiel / Y_Schichten` (linear, also der Faktor, den das
Licht in der belegten Formel bräuchte).

**Unser Stufe-3-Schichtenbild (1600×1000, Objekte aus, Boxen in `bilder-schichten/{wiese,weg,fels}.png`):**

| Fläche | Kamera/Datei | Messfläche | n px | RGB | Y' | Y linear |
|---|---|---|---:|---|---:|---:|
| Gras | Wiese `wiese.png` | Rechteck (1060,600)-(1220,680) | 12.800 | 75,28 / 93,31 / 51,64 | 86,47 | 0,09656 |
| Weg | Weg `weg.png` | rotiertes Rechteck entlang (656,684)-(612,734), Halbbreite 7 px | 935 | 103,35 / 78,64 / 58,75 | 82,46 | 0,08796 |
| Felsband | Fels `fels.png` | Rechteck (1180,590)-(1300,650) | 7.200 | 104,71 / 87,10 / 57,24 | 88,69 | 0,10591 |

**Spielaufnahme (Boxen in `stufe3-bilder/messflaeche-*-spiel.png`):**

| Fläche | Aufnahme | Messfläche | n px | RGB | Y' | Y linear |
|---|---|---|---:|---|---:|---:|
| Gras (sauber, ohne Chat) | 15.43.57 Tag | Rechteck (600,700)-(900,850) | 45.000 | 110,50 / 116,82 / 66,02 | 111,81 | 0,16749 |
| Gras (Box aus `spielbilder.json`, überlagert Chat-Text) | 15.43.57 Tag | Rechteck (100,1000)-(700,1300) | 180.000 | 95,64 / 97,66 / 65,52 | 94,91 | 0,13442 |
| Weg (Box aus `spielbilder.json`) | 15.43.57 Tag | Rechteck (1200,1000)-(1900,1250) | 175.000 | 88,81 / 81,58 / 56,64 | 81,32 | 0,08497 |
| Felsband (kein Metadaten-Eintrag; eigene Box) | 15.45.33 | Rechteck (60,340)-(280,540) | 44.000 | 115,03 / 97,53 / 66,40 | 99,00 | 0,13663 |
| Steinwand (Metadaten-Box, nur Vergleich) | 15.46.13 | Rechteck (2050,750)-(2250,950) | 40.000 | 57,45 / 58,10 / 56,75 | 57,86 | 0,04635 |

**Abweichung Schichten gegen Spiel:**

| Fläche | RGB-Abweichung | Y'-Abweichung | Y-lineare Abweichung | nötiger linearer Faktor |
|---|---:|---:|---:|---:|
| **Gras (saubere Box)** | **−31,9 / −20,1 / −21,8 %** | **−22,66 %** | **−42,35 %** | **1,735** |
| Gras (dokumentierte Box mit Chat) | −21,3 / −4,5 / −21,2 % | −8,89 % | −28,17 % | 1,392 |
| **Weg** | +16,4 / −3,6 / +3,7 % | **+1,40 %** | +3,52 % | **0,966** |
| **Felsband** | −9,0 / −10,7 / −13,8 % | **−10,41 %** | −22,48 % | **1,290** |
| Steinwand (Alternative, dunkle Wand) | +82,3 / +49,9 / +0,9 % | +53,3 % | +128,5 % | 0,438 |

Hinweise zur Vergleichbarkeit, unkaschiert:

- Die Spielaufnahmen sind **keine gleiche Kamera**: 15.43.57/15.45.33 sind First-Person-Aufnahmen
  aus Bree mit Grasbüscheln/Blättern, eigenem Sonnenstand/Tageszeit-Look und HUD; unsere Bilder
  sind die Draufsicht des 6×6-Testquadrats mit ausgeblendeten Objekten. Tageszeit/Wetter der
  Aufnahmen sind nicht aufgezeichnet; `spielbilder.json` nennt 15.43.57 „Tag“, aber die warme
  Farbigkeit (Gras R 110,5 gegen unsere 75,3) spricht für eine wärmere Lichtfarbe als das
  neutrale Weiß aus `1A000000` t = 0,31.
- Die dokumentierte Gras-Box `[100,1000,700,1300]` überlagert Chat-Text; deshalb ist die
  saubere Gras-Box zusätzlich ausgewiesen. Je nach Box schwankt die Gras-Abweichung zwischen
  −8,9 % und −22,7 % (Y').
- **Kein einziger globaler Faktor passt auf alle drei Flächen:** Der Weg ist mit +1,4 % (Y') schon
  auf Spielniveau (Faktor 0,966), während Gras linear 1,392–1,735 und Fels 1,290 bräuchte. Ein
  globaler Faktor ~1,20 (Metadaten-Gras) bzw. ~1,29 (saubere Wiese) würde den Weg um +20 bis
  +29 % überhellen. Die Abweichung ist daher nicht als fehlende globale Belichtung belegt, sondern
  als Material-/Farb-/Schattendifferenz (fehlende Grasdetails, lokale Verschattung, wärmere
  Lichtfarbe). Die belegte Formel (Sonne 0,55, Ambient 0,20×(226,230,240) aus `1A000000`,
  `lit+lit`) bleibt unverändert; **ein Faktor wurde nicht frei erfunden**.

Zum Kontext (nicht Referenz): 8840 steht mit denselben Messflächen gegen das Spiel bei
Gras −5,85 % (Y'), Weg +37,25 %, Fels −16,34 %; die Schichten liegen beim Gras also ~17 % (Y')
unter 8840, beim Weg ~26 % darunter und beim Fels ~7 % darüber.

## 5. Abnahme: Bilder, Draws, Dreiecke, GPU, fps, Ladezeit

Ordner `~/.cache/llb-boden-back/boden-schichten/stufe3-bilder/` (1600×840 je Seite + 42-px-Titel,
Vollbilder in `~/.cache/llb-boden3/bilder-schichten/` und `bilder-8840/`):

- `1-wiese-8840-vs-schichten.png`, `1-wiese-spiel-vs-schichten.png` (Spiel 15.43.57), `schichten-wiese.png`, `8840-wiese.png`
- `2-weg-8840-vs-schichten.png`, `2-weg-spiel-vs-schichten.png` (Spiel 15.43.57), `schichten-weg.png`, `8840-weg.png`
- `3-fels-8840-vs-schichten.png`, `3-fels-spiel-vs-schichten.png` (Spiel 15.45.33), `schichten-fels.png`, `8840-fels.png`
- `4-kante-8840-vs-schichten.png` (Blockkante 124→125)
- `messflaeche-{wiese,weg,fels}-{schichten,spiel}.png` — eingezeichnete Messflächen

Gemessene Abnahmewerte (Details oben): **Draws Schichtenpass 36** (statt 497), **Dreiecke
223.592**, **GPU-Paket 63.197.920 B (60,27 MiB)**, GPU gesamt Wiese 262,65 MB vs 205,80 MB 8840
(+56,86 MB), **fps 60,01 / 60,04 / 60,08** gegen 8840 59,9–60,0 (60,01 / 60,02 / 60,02 im
Wiederholungslauf), **Ladezeit Paket 1.530 ms (Perf-Lauf) bzw. 3,04 s Median im Kaltlauf unter Last**
(Stufe 2 5,5–6,2 s), Seitenbereitschaft terrainReady +~0,3 s gegenüber 8840.

## 6. Urteil

**Bündelung: ja.** 36 Draws = 1 Draw je Block statt 497, gleiche 223.592 Dreiecke, GPU kleiner als
Stufe 2 (63,20 MB statt 64,68 MB, und deutlich kleiner als die ~88-MB-Schätzung), Ladezeit
halbiert, fps unverändert 60. Pixel praktisch identisch mit Stufe 2.

**Ist das der neue Boden? Nein, noch nicht.** Was fehlt, mit Zahl:

1. **Helligkeit/Farbe gegen das Spiel ist nicht getroffen.** Y'-Abweichung: Gras −22,7 % (saubere
   Fläche; dokumentierte Chat-Box −8,9 %), Felsband −10,4 %, Weg +1,4 %. Linear nötige Faktoren:
   Gras 1,392–1,735, Fels 1,290, Weg 0,966 — **kein gemeinsamer belegter Faktor**; ein globaler
   Faktor ~1,2–1,29 würde den Weg um ~20–29 % überhellen. Grasfarbe ist zusätzlich zu dunkel im
   Rotkanal (−31,9 % gegen Spiel; R/G 0,807 gegen 0,946). Ohne belegte Lichtfarbe/Schattenmaske
   bleibt die Formel bewusst unverändert.
2. **Gebündelte Schatten/AO fehlen weiterhin** (kein `shadowFactor`, keine gebackene Lichtmaske);
   Coverage `w = 1,0` ist nicht aus dem Materialrecord belegt.
3. **Skalierung/GPU für eine Auslieferung:** Das 6×6-Paket kostet 63,20 MB GPU für 36 Blöcke
   (davon 61,76 MB geteilte Textur-/Masken-Arrays, 1,44 MB Geometrie). Pro Block marginal nur
   ~39,4 KB Geometrie (+~0,4 KB Zeilentextur), aber für 12.850 Blöcke mit Kartenabdeckung wären
   allein ~507 MB Geometrie nötig, ohne Texturen/Masken — ein Ring-Streaming mit Obergrenze und
   gemeinsamen Textur-Arrays (Referenzzählung/Eviction) ist zwingend. Mit 8840-Live-Basis liegt
   die Wiese-Kamera bei 262,65 MB gesamt (+56,86 MB netto gegenüber 8840).
4. **Kanten/Übergang:** Die Kachel/der Live-Boden bleibt außerhalb des Rings; die Kante
   Schichten↔Live-Boden ist durch Helligkeit/fehlende Verschattung sichtbar (Bild 4). Eine
   Auslieferung auf 8840 hieße deshalb: Kacheln/Live-Boden nur noch außerhalb des Schichtenrings,
   innerhalb der Schichtenpass; das ist technisch mit dem vorhandenen `uSkipBox`/Block-Skip schon
   vorbereitet, braucht aber die Punkte 1–3 und eine harte GPU-Obergrenze (gemessen: 63,2 MB für
   6×6; ~39 KB Geometrie je weiterem Block, Texturen/Masken separat).

## 7. Grenzen

- Keine Änderung an 8840, an `~/.cache/llb-welt-neu-schatten` oder am Repo-Stand (nur die neue
  Exportdatei `experimente/weltkarte/3d/export_schichten3.py` ist unversioniert im Repo; nichts
  committet, nichts ausgeliefert).
- Lichtformel unverändert; kein Schatten, kein AO, Coverage 1,0.
- Helligkeitsvergleich gegen First-Person-Spielaufnahmen ohne identische Kamera/Tageszeit und mit
  Grasbüscheln/HUD; die Messflächen und ihre Auswahl stehen offen im Bericht.
- Sichtprüfung der Flächen mit ausgeblendeten Objekten, fps mit Standardobjekten an.
- Server 8854 und der Vergleichsserver 8853 sind beendet; 8840 läuft unverändert weiter.
