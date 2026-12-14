# Fernstufe: Blockfliesen — Ursache, Fix, Abnahme (12.12.2026)

Kein Commit, keine Veröffentlichung, kein Bake. Paket **Version 12**, Guard 11–12.
v9-Vergleichsserver auf 8841 (`~/.cache/llb-weltkarte-3d/welt-v9`), v12 auf 8840.

## 1. Ursache (belegt, nicht geraten)

Drei Bilder mit Schaltern, gleiche Kamera (−51,22 / −30,64, yaw 0,35, pitch 0,42,
Abstand 8, 1440×900):

1. **Stufen-Tönung** (`ab-stufen.png`): Rot = Nahstufe (alle Schichten), Grün =
   Mittelstufe, Blau = Fernstufe. Die Blockkanten der Fliesen liegen genau auf
   den Stufengrenzen: ein rotes Blockfeld in der Bildmitte, darum grün und blau.
   Damit war klar: die Fliesen sind **Stufengrenzen**, nicht Texturfehler.
2. **Fernstufe abgeschaltet** (`ende-8-raster.png` gegen `ende-8-radar.png`):
   `farDraws` 288 gegen 0 — die Bilder sind **pixelgleich** (Differenz 0,0). Die
   Fernstufe wurde an dieser Kamera also gar nicht sichtbar; sie wird vom
   Tiefentest gegen die Radarkarte verworfen (Polygon-Offset reicht bei der
   flachen Ferne nicht). Der Materialraster-Versuch war damit für das Bild
   wirkungslos — die Fliesen stammten aus den *Schichtblöcken* gegen die
   Radarfläche.
3. **Materialraster ohne Deckungsblende** (`fein-ohne-deckung.png`): mit voller
   Deckung wird die harte Zellkante des 32×32-Rasters sichtbar (Mosaik aus
   Gras/Erde/Stein). Das Raster taugt für die Ferne nicht, auch wenn es sichtbar
   wäre: eine Materialkante pro Zelle ist im Gegensatz zur weichen Maske des
   Clients eine harte Kante.

Nebenbefund: ein `uTint`-Uniform (für die Stufentönung) war im Normalbetrieb nie
gesetzt und damit schwarz — das erzeugte schwarze Blöcke in zwei Zwischenständen.
Behoben (neutral 1,1,1 beim Programmaufbau) und in `nachtint` gegengeprüft.

## 2. Fix

- **Stufenblende je Fragment statt je Block**: die Schichtdeckung wird mit
  `1 − smoothstep(uLayerFade.x, uLayerFade.y, distanz(vPosDisplay.xz, uLiveCenter))`
  multipliziert; die Grenzen kommen je Schicht nach Tiefenrang: die obersten drei
  blenden bis `FERN_AB` (5,2) aus, die darunter bis `NEAR_AB` (2,6). Vorher war
  die Blende ein Skalar je Block — genau das erzeugte Blockkanten.
- **Blendband breiter als ein Block**: `FERN_BLENDE` 0,9 → 2,4, `NEAR_BLENDE` 1,4.
  Bei 0,9 Einheiten lagen nur ein bis zwei Blöcke im Band, benachbarte Blöcke
  hatten deutlich verschiedene Deckung.
- **Fernstufe zeichnet nichts mehr**: die Ferne ist die gemalte Radarkarte (vom
  Gelände-Durchgang ohnehin gezeichnet), die über Blockgrenzen hinweg
  zusammenhängt (`fein-8-radarmodus.png` zeigt sie ohne jede Fliese). Das
  Materialraster samt 128²-Atlas bleibt als Vergleich verfügbar
  (`?fern=raster`), wird aber nicht geladen und kostet im Normalbetrieb nichts.

## 3. Abnahme (gleiche Kamera, gleicher Harness wie v9)

| Abstand | Aufrufe v9 → v12 | fps | p95 | GPU |
| ---: | --- | --- | --- | --- |
| 1,5 | 884 → **365** | 40,8 → **55,2** | 35,0 → **33,3 ms** | 164,1 → **115,4 MiB** |
| 3 | 1.184 → **538** | 40,8 → **56,4** | 33,4 → **31,9 ms** | 164,1 → **115,4 MiB** |
| 8 | 2.648 → **767** | 24,0 → **59,2** | 50,1 → **17,1 ms** | 199,4 → **118,1 MiB** |

Ziele bei 8: Aufrufe ≤ 800 (**767**), p95 ≤ 25 (**17,1**), ≥ 45 fps (**59,2**),
GPU ≤ 120 (**118,1**). Bei 1,5 und 3 nichts schlechter. Kalt bis brauchbares Bild
**1,02 s**; 600 Anfragen für 547 Blöcke (1,10 je Block); Bündel-Median 41,0 KB.

Fliesenmaß (Blockinnenmittel je Block, Objekte aus, Abstand 3–9, 204 Blöcke;
Median der Farbdifferenz zum Ostnachbarn):

| | Kantenschritt Kante/Innen | Fliesenmedian | Fliesen-p90 |
| --- | --- | ---: | ---: |
| v9 (Referenz) | 26,50 / 25,36 = **1,045** | **25,22** | 64,26 |
| v12 vor dem Fix (Raster) | 14,62 / 15,85 = 0,92 | 16,63 | 71,45 |
| v12 nach dem Fix | 13,72 / 16,11 = **0,85** | **15,80** | 65,47 |

Der Kantenschritt an Blockgrenzen liegt jetzt *unter* dem im Blockinneren (0,85
gegen 1,045 bei v9), und die Block-zu-Block-Helligkeit liegt 37 % unter v9
(Median), im p90 gleichauf (65,5 gegen 64,3).

## 4. Was bleibt

- Die Ferne zeigt die **gemalte Radarkarte**, nicht die Client-Schichten. Das ist
  weicher als v9 (weniger Texturdetails in der Ferne), aber flächenlos und
  fließend. Wer v9-Detail auch in der Ferne will, braucht die
  Schichtbündelung (Texturarray + Maskenarray, ein Aufruf je Material) — nicht
  Teil dieses Schritts.
- GPU 118,1 von 120 MiB: die Texturen der Nah-/Mittelblöcke (56,8) und die
  Masken (37,8) sind der Rest; ein Textur-LOD je Stufe wäre der nächste Hebel.
- Die Fernstufe `raster` (Materialraster) startet nur mit `?fern=raster` und
  wird vom Tiefentest weiter verworfen; sie ist als Vergleich, nicht als
  Betriebsart gedacht.

## 5. Bilder (`~/.cache/llb-boden-back/stufe12/`)

- `ab-stufen.png` — Stufentönung, zeigt die Blockkanten an den Stufengrenzen.
- `ab-raster.png` / `ab-radar.png`, `ende-8-raster.png` / `ende-8-radar.png` —
  Fernstufe an/aus, pixelgleich (Tiefentest).
- `fein-ohne-deckung.png` — hartes Zellmosaik des Materialrasters.
- `radarfern-8.png`, `ende-8-radar.png`, `ende-radar-crop.png`,
  `ende-breit-crop.png` — Endstand bei 8 (ganz und Ausschnitt).
- `~/.cache/llb-boden-back/stufe11/lod-vorher-8.png` — v9 bei derselben Kamera.
