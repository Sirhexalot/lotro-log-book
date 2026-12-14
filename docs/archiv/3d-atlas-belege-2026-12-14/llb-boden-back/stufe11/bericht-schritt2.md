# Schritt 2: Zeichenaufrufe und Schicht-LOD — Stand 12.12.2026

Kein Commit, keine Veröffentlichung, kein Bake. Paket **Version 11** (Fernstufe),
Guard in `welt.js` auf 11 (−12). Die Zahlen unten sind mit dem Endstand
(Version 12) gemessen — Schritt 3 hat nur den Transport geändert, nicht das
Zeichnen.

## 1. Was gezeichnet wird

Drei Stufen nach Abstand des Blocks vom Kameraziel:

| Stufe | Abstand | Inhalt | Aufrufe/Block |
| --- | --- | --- | ---: |
| nah | < 2,6 | alle Schichten (+ Unterlage in Lückenzellen) | 6–7 |
| mittel | 2,6 … 5,2 | Farntiefe (Höhenfeld + Materialraster) + **oberste 3 Schichten nach Tiefe** | 1 + 3 |
| fern | > 5,2 | nur Höhenfeld + Materialraster | 1 |

Zwischen mittel und fern wird über 0,9 Einheiten geblendet: die drei Schichten
verlieren Alpha, das Materialraster liegt weiter voll darunter — es gibt keinen
Moment mit Loch. Der Übergang nah/mittel ist hart; die drei zusätzlichen
Schichten der Nahstufe sind dort von oben verdeckt (Bildvergleich unten zeigt
keinen Unterschied).

Warum keine Zusammenfassung der Schichten eines Blocks in einen Aufruf: jede
Schicht braucht eigene Textur, eigenen UV-Maßstab, eigene Rotation und eigene
A8-Maske. Ohne Texturarray (gleiche Größe und Format für alle) geht das nicht;
ein Array hätte alle Kunden-Texturen auf eine Kantenlänge gebracht, also die
Nahschärfe weggeworfen. Der echte Hebel lag nicht im Bündeln der Schichten,
sondern darin, **weniger Schichten** zu zeichnen (LOD) — deshalb ist (a) hier
die Fernstufe, die einen ganzen Block in **einem** Aufruf zeichnet.

Die Fernstufe braucht je Fragment das Material der Zelle und dessen Textur:
- 32×32-Materialraster als `R16UI`-Textur je Block (2 KB),
- Texturen in **komprimierten Texture-Arrays** (DXT1/3/5 + RGBA8 für die zwei
  unkomprimierten Grundflächen), 128² je Material aus der **vorhandenen**
  Kunden-Mipkette (kein Resampling, kein BC-Decoder) — eine Datei `fern.bin`,
  2,55 MiB für 143 Texturen,
- eine Materialtabelle als `RGBA32F` (Layer*4+Formatgruppe, UV-Maßstab, cos, sin).

`generateMipmap` entfällt: die Arrays werden Ebene für Ebene aus der Kette
gefüllt (128…4), `TEXTURE_MAX_LEVEL` entsprechend gesetzt.

## 2. Der Umweg, den die Messung erzwungen hat

Die Fernstufe zeichnete zuerst die **Basismatrix des Clients**. Das Bild bei
Abstand 8 war damit falsch: große tan/oliv-farbene Flecken, weil die Basismatrix
über weite Flächen `Bottom_Layer_Grass_Farmland` (Material 0) nennt, wo die
Schichten grünes Gras, Felder und Wege zeigen. Beleg:
`lod-nachher-8-ausschnitt.png` (Flecken) gegen `lod-masken-8.png` (Endstand).

Nächster Hebel: dasselbe 32×32-Raster, aber gefüllt aus den Schichten — je Zelle
das Material der **obersten Schicht mit Alpha ≥ 128** (aus den Masken gerechnet,
kein Bake, keine neuen Texturen), Rückfall auf die Basismatrix, wo keine Schicht
deckt. Zusätzlich bleibt Wasser/Gelände ohne Schichtdeckung transparent, damit
die gemalte Radarkarte (Fluss) stehen bleibt statt schwarz zu werden.

Nebenbefund: zwei Grundflächen sind unkomprimiert (`Dirt_Mud`, eine Pflasterart)
und konnten in kein DXT-Array; sie bekamen ein viertes RGBA8-Array.

## 3. Abnahme (gleiche Kamera wie der v9-Bericht: −51,22 / −30,64, yaw 0,35, pitch 0,42)

Gemessen mit `probe_lod.js` — 2,5 s Drehung, p95 der Frame-Abstände, Host unter
26 % CPU. „Vorher" ist das v9-Paket auf eigenem Server (Port 8841) in derselben
Stunde:

| Abstand | Blöcke | Aufrufe vorher → nachher | fps | p95 | GPU |
| ---: | ---: | --- | --- | --- | --- |
| 1,5 | 221 | 884 → **371** | 40,8 → **56,4** | 35,0 → **32,8 ms** | 164,1 → **116,0 MiB** |
| 3 | 221 | 1.184 → **544** | 40,8 → **56,4** | 33,4 → **33,3 ms** | 164,1 → **116,0 MiB** |
| 8 | 384 | **2.648 → 773** | 24,0 → **58,8** | 50,1 → **17,5 ms** | 199,4 → **118,6 MiB** |

Ziele: Aufrufe bei 8 ≤ 800 → **773**; p95 ≤ 25 ms → **17,5**; ≥ 45 fps → **58,8**;
GPU ≤ 120 MiB → **118,6**. Bei 1,5 und 3 ist nichts schlechter (Aufrufe −58 %,
fps +38 %, p95 praktisch gleich).

Die p95 von ~33 ms bei 1,5/3 ist der Zwei-Bild-Takt: die Nahstufe zeichnet 6–7
Schichten über die ganze Bildfläche (je Fragment 4 Texturtipps + 9 Schattentipps),
das ist der Preis der Nahansicht und war vorher nicht anders (35,0 / 33,4).

Was den GPU-Verbrauch gesenkt hat (Zwischenschritte, alle gemessen):
157,4 MiB nur mit den Stufen → 150,6 nach Vertexpackung (Normalen int8, Zell-
koordinate uint16, unbenutzte ClientZ-Attribut entfernt) → 147,6 nach
Ferngeometrie (fern Blöcke laden nur 17×17-Gitter + keinen Schichtindex; ein
Block, der näher kommt, wächst aus den bereits geladenen Höhen) → 112,1 nach
Masken-LOD (nur die Masken der gezeichneten Schichten; Nahblöcke laden alle nach)
→ 118,6 nach dem Paket (Masken zu vier in RGBA-Texturen, dadurch je Block bis zu
4× größere Textur bei gleichem Inhalt; korrigierte Zählung).

## 4. Übergang und Bilder

`~/.cache/llb-boden-back/stufe11/`:
- `lod-vorher-{1.5,3,8}.png` (v9) und `lod-ruhig-{1.5,3,8}.png` (Endstand),
- `lod-nachher-8-ausschnitt.png` (Basismatrix-Versuch, falsch),
- `lod-masken-8.png` (Endstand),
- `lod-masken-3-ausschnitt.png` gegen `lod-vorher-3-ausschnitt.png`: Nah-/Mittel-
  Grenze ohne sichtbaren Unterschied,
- `lod-masken-blende-{fern,nah,flach}.png`: Mittel-/Ferngrenze bei 4,9 / 5,2 /
  5,5; keine harte Linie.

Zwei Fassungen der Mittelschicht wurden verglichen: „oberste drei nach Tiefe"
(Vorgabe, Endstand) und „drei mit der größten Fläche" (`?mitte=flaeche`). Die
Flächenwahl zeigt mehr Details, kostet aber 578k statt 351k Dreiecke und drückt
p95 bei 8 auf 33 ms — die Vorgabe ist auch die günstigere und bleibt.

## 5. Was offen bleibt

- Die Senkrechte der Fernstufe nutzt keine Schattenkarte (bei Abstand > 5,2
  außerhalb der Kaskade ohnehin ohne Wirkung) — bei einem Zwischenstand mit
  Fernschatten prüfen.
- Fernstufe und Mittelschicht blenden nur dort, wo die Schichten auslaufen; ein
  Sprung beim *Hineinfliegen* (mitte → nah, +Schichten) ist im Bildvergleich
  nicht zu sehen, aber nicht über eine Blende abgesichert.
