# Ring-Bake v6 — Chromasäume am Wasser und Bandmaß des Material→Radar-Übergangs

Nacharbeit am ausgelieferten Boden. Nur gemessen, kodiert und ausgeliefert; kein
Repository-File geändert, nichts committet. Skripte:
`~/.cache/llb-boden-back/gebiet-werkzeuge/` (`fix_wassersaum.py`, `messe_wasser.js`,
`pruefe_saum.py`, `messe_band.js/.py`, `messe_band2.js/.py`, `default_check.js`).

## 1. Rote/blaue 1-px-Säume an den Wasserkanten

**Betroffen: 2 Ringblöcke** — `121_115` (19,62 % Wasserfläche) und `122_115` (46,76 %).
Es sind die einzigen Ringblöcke, in denen die belegte Wasserfläche (Tag `0x29`,
Höhe 376,47061) eine Kante hat; alle anderen Ringblöcke haben keine Wassermaske.

**Ursache, am Pixel gemessen:** Die v5-Dateien sind WebP q90 mit 4:2:0 (Chroma halb
aufgelöst). An der harten Kante zwischen Wasserblau und Uferschilf mittelt der
Encoder die Chroma über 2×2-Pixel. Gemessen gegen das Referenzbild vor der
Kodierung (dieselbe Pipeline, deterministisch neu gebaut):

| Block | max. Kanalfehler v5 | mittlerer Kanalfehler | Pixel mit > 6 Stufen | max. Chroma-Versatz | Beispielpixel |
| --- | ---: | ---: | ---: | ---: | --- |
| 121_115 | 11 | 0,86 | 95 | 14 | Ufer 94,90,50 → 87,90,43 (Rot −7, Blau −7) |
| 122_115 | 14 | 1,04 | 1.460 | 17 | Schilf 61,82,5 → 65,82,17 (**Blau +12**) |

Das ist genau der blaue 1-px-Saum auf der Landseite (Wasserchroma blutet ins
Schilf) und spiegelbildlich der rote Saum im Wasser. Fehlerbild im Fehlerfall:
Blau +12 bis +13 Stufen bei unverändertem Grün.

**Behebung:** beide Blöcke verlustfrei neu kodiert (WebP lossless = 4:4:4, keine
Chroma-Unterabtastung), aus derselben Pipeline inklusive Kern-Kantenangleich. Das
Ergebnis dekodiert **pixelgleich** zum Referenzbild (max. Fehler 0 in allen Kanälen).

| Block | v5 Byte | v6 Byte | SHA-256 v5 | SHA-256 v6 |
| --- | ---: | ---: | --- | --- |
| 121_115.webp | 16.538 | 130.798 | `f724b2fdc13e…` | `64438f07c7bf…` |
| 122_115.webp | 15.492 | 163.112 | `4aa22e6923ff…` | `6a15c6f068b6…` |

Ring gesamt 26.787.822 → **27.049.702 Byte** (+261.880 B = +0,25 MiB).

**Alle anderen Ringblöcke bytegleich:** SHA-256-Listen über alle 1.109 Dateien
vorher/nachher (`belege/hashes-v5.json`, `belege/hashes-v6.json`); Unterschied
genau die zwei genannten Dateien, keine fehlende oder zusätzliche.

Belege 1:1 (Referenz | v5 q90 | v6 lossless, Ausschnitt am Wasserrand):
`belege/wassersaum/121_115-1zu1.png`, `…-3x.png`, `…/122_115-1zu1.png`, `…-3x.png`;
Rohmaße `belege/wassersaum/wassersaum.json`.

Im gerenderten Bild (Kamera am Fluss, `belege/wasser/v5b` gegen `v6b`, gleiche
Kamera, Schalter an): Unterschied nur in den beiden Blöcken — ufer-bach max. 12
Stufen / mittel 0,23, ufer-sued 11 / 0,31, ufer-oben 7 / 0,08. Die Kontrollaufnahme
mit Schalter aus ist bei diesen drei Kameras pixelgleich; die vierte (`ufer-flach`)
weicht schon ohne Materialboden um 53 Stufen ab (anderer Terrain-LOD-Zustand) und
zählt deshalb nicht als Beleg.

## 2. Bandmaß Material→Radar beim Zurückweichen

Methode wie `~/.cache/llb-boden-grenze`: 1400×1000-Canvas, Aufnahme mit
Materialboden an/aus, Streifen 160 px quer, Differenzprofil. Kamera in der
Feldmitte (−51,2 / −29,6), Blick nach Norden, Neigung 0,62, horizontaler
Auge-Ziel-Abstand 3–8.

| Abstand | sichtbares Material im Bild | Band (10 %→90 % der Wirkung) | ΔRGB im Band | steilster Schritt im Band | Radar allein |
| ---: | --- | ---: | ---: | ---: | ---: |
| 3 | unteres Bild, Zeilen 371–712 | **341 px** (Auge 3,0–4,0 Einh.) | 0 → 18,5 (max. Pixel 21,2) | 11,7 Stufen/px | 16,1 Stufen/px |
| 4 | nur unterer Rand, Zeilen 644–902 | **258 px** (Auge 3,6–4,2 Einh.) | 0 → 10,5 (max. 14,7) | 10,6 Stufen/px | 11,6 Stufen/px |
| 5–8 | **kein Material mehr im Bild** | – | – | – | – |

Senkrechte Kontrolle (Draufsicht, Höhe 3–8): bei 3 Einheiten liegt der Unterschied
über der ganzen sichtbaren Scheibe (Mittel 13,3, max. 26), bei 4 Einheiten nur noch
1–6, ab 5 Einheiten **exakt 0** in jedem Pixel. Der Übergang hängt an der
3D-Distanz Auge→Bodenpunkt: `smoothstep(2,2 … 4,6)`; beim Zurückweichen verliert
also der ganze Boden gleichmäßig Material, statt dass ein Ring vor der Kamera
aufreißt.

**Ergebnis: ein Band, keine Kante.** Es ist 341 px (bei 3 Einheiten) bzw. 258 px
(bei 4) breit, bis zu ~19 Stufen Farbunterschied, aber der steilste Schritt im Band
(11,7 Stufen/px) liegt *unter* dem des Radars an derselben Stelle (16,1) — die
Materialfläche ist dort weicher als der Radar, es gibt keine Linie. Ab ~4,6
Einheiten 3D-Distanz ist der Materialanteil 0 (geladen bis 5,3), sichtbar also
„nur bis 4,6“, wie beobachtet.

Bilder: `belege/band/d3-streifen.png` … `d8-streifen.png` (an | aus | Differenz),
`belege/band/d{3,4}-mit.png` / `-ohne.png`, Draufsicht `belege/band-nadir/h3…h8-*`,
Rohmaße `belege/band/band-messung.json`, `belege/band-nadir/nadir-messung.json`.

## 3. Auslieferung

- `boden/version.json` = **6** (`blocks` 1158, `core` 49, `ring` 1109), geschrieben
  über `build_welt.copy_ground_mixed` mit `version=6`, also mit dem Guard.
- **v5 gesichert:** `boden/r1-v5` (49 Kernblöcke) und `boden/r1-512-v5` (1.109
  Ringblöcke) samt `version.json`. Der Guard wurde vorher geprüft: er lehnt v4 ab
  („Boden-Bake v4 … würde den ausgelieferten v5-Boden … überschreiben“).
- Kern unverändert: `r1` 49 Dateien, keine Änderung. Ring: nur die zwei Dateien.
- `meta.json` beider Ordner neu geschrieben; `512/meta.json` nennt für die zwei
  Blöcke `"encoding": "lossless (4:4:4)"` und `bytes_total` 27.049.702.
- HTTP-Stichprobe auf `127.0.0.1:8840` (laufender Server):

| Pfad | Status | Byte | SHA-256 |
| --- | ---: | ---: | --- |
| `/boden/r1-512/121_115.webp` | 200 | 130.798 | `64438f07…` (v6) |
| `/boden/r1-512/122_115.webp` | 200 | 163.112 | `6a15c6f0…` (v6) |
| `/boden/r1-512/104_110.webp` | 200 | 31.552 | `fc0dbc5d…` (= v5-Sicherung) |
| `/boden/r1/121_116.webp` | 200 | 916.836 | `308ceab6…` (Kern unverändert) |

`/boden/version.json` antwortet 404 — der Server liefert nur Kacheln aus, die Datei
ist Deployment-Metadatum (wie `.llb-deployment.json`); der Viewer liest sie nicht.

## 4. check_welt.js und Schalter

`check_welt.js` gegen denselben Server: **90 × ok, „all checks passed.“**, Exit 0
(Log `gebiet-werkzeuge/check_welt.log`), darunter Boden-Laden, LOD-Grenzen,
Frames und Konsole ohne Fehler. Frischer Browser ohne localStorage: `groundOn`
false, `aria-pressed` false, kein gespeicherter Wert — **Schalter bleibt Standard aus**.

## Offene Punkte

- Nur die zwei Ringblöcke mit belegter Wasserkante wurden verlustfrei kodiert. Andere
  harte Kanten im Ring (Wege, Fels, Wald) tragen dieselbe 4:2:0-Unschärfe, aber ohne
  Wasserbezug; sie wurden nicht angefasst (Auftrag: nur Wasserkanten).
- Die verlustfreien Dateien sind ~8–10× größer (131/163 KB statt 16/15 KB); bei
  weiteren Wasserkanten wächst der Ring entsprechend.
- Die Kernblöcke (`r1`, 1024 px) bleiben q90 4:2:0. Ihre Wasserkanten zeigen
  dieselbe Ursache feiner; sie wurden wegen der Bytegleichheit nicht neu kodiert.
- Der Material→Radar-Übergang bleibt ein 2,4-Einheiten-Band (`GROUND_NEAR/FAR`). Er
  ist keine Linie, aber als weicher Helligkeitsverlauf messbar (bis 19 Stufen);
  eine Verkürzung wäre eine Viewer-Änderung und ist hier nicht erfolgt.
