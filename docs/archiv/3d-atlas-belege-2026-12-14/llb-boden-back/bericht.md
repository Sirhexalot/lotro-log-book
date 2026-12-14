# Echte Bodenbilder aus den lokalen Client-Daten — Lauf 2026-12-11

Skript: `experimente/weltkarte/3d/build_boden.py` (neu, offline; `welt.js`,
`serve_welt.py`, `build_welt.py`, `check_welt.js` unverändert).
Ergebnisse: `~/.cache/llb-boden-back/` und `~/.cache/llb-boden-probe/`.
Nichts committet, nichts veröffentlicht.

```
python3 experimente/weltkarte/3d/build_boden.py uv     # UV-Messung
python3 experimente/weltkarte/3d/build_boden.py back   # 49 Blöcke backen
python3 experimente/weltkarte/3d/build_boden.py proof  # 3 Vergleichsbilder
python3 experimente/weltkarte/3d/build_boden.py all    # alles
```

## 1. UV-Maßstab unabhängig prüfen — JA (mit Einschränkung)

Gemessen wird die Wiederholungsperiode im Backbild über eine bekannte Strecke
(2D-Autokorrelation gegen das aus der Tabelle vorhergesagte Gitter). Tabelle:
`client_general.dat`, Materialtabelle `0x19000000`, Felder UScale/VScale/
Rotation/Projektionsachse.

| Material | u | rot | Messfenster | erwartet 1/u | gemessen | r | Bild |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 10 Road_Cobblestone_Scalloped | 0,15 | 300° | 9,5 × 23,4 Einheiten (Pflaster) | 6,667 | **6,647** (−0,3 %) | 0,86 (Bake) / 0,93 (Schicht) | `uv-10-117_119-back.png`, `-schicht.png` |
| 10, 4096 px/Block | 0,15 | 300° | 40 × 40 Einheiten | 6,667 | **6,667** (170,67 px) | 0,96 | `uv-10-117_119-zoom-pfeil.png`, `-zoom.png` |
| 675 Dirt_Bree | 0,20 | 0° | 29,5 × 64,7 Einheiten (5,9 Perioden) | 5,000 | **5,000** (32,00 px) | 0,92 (Bake) / 1,00 (Schicht) | `uv-675-117_119-*` |
| 191 Road_Greenway_A | 0,14 | 0° | 24,4 Einheiten | 7,143 | **7,188** (+0,6 %) | 0,97 | `uv-191-118_116-*` |
| 187 Ground_Breefields_Wild_B | 0,30 | 20° | 45,5 × 12,0 Einheiten | 3,333 | **3,311** (−0,7 %) | 0,94 | `uv-187-118_116-*` |

Alle vier Materialien treffen die Vorhersage auf ≤ 0,7 % (1-px-Auflösung der
Suche). Die Zahl „6,67 Client-Einheiten je Texturachse“ für Pflaster ist damit
bestätigt.

Einschränkung, ehrlich: Die Periode im Bild folgt aus derselben Formel, die
gemessen wird. Ein echter Gegenbeweis am Client-Renderer fehlt, weil die einzige
Client-Bodenreferenz (200-px-Radar, 1,25 px/Einheit) die Texturperiode nicht
auflöst (eine Pflasterkachel = 8,3 px, ein Stein < 1 px). Ausgeschlossen sind
aber die falschen Lesarten: „Wiederholungen pro Block“ ergäbe eine Kachel von
1.067 Einheiten, „Texel pro Einheit“ 6.827 px; beides wäre im Bild als einzelner
Stein von Hausgröße sichtbar. Falsifikation also bestanden, harte Bestätigung
der Client-Semantik offen.

## 2. Bodenbilder backen — JA

49 Blöcke (`by` 115–121 × `bx` 116–122, Region 1/Bree), je 1024 × 1024 WebP
Qualität 90: `~/.cache/llb-boden-back/r1/<by>_<bx>.webp` plus `meta.json`
(Block, Auflösung, je Block die verwendeten Materialien mit u/v/Rotation/Achse,
Textur-DID, Laufzeit, Bytes, Abdeckung).

- 637 Schichtaufträge (Mittel 13 je Block), 64 verschiedene Materialien,
  **keine fehlende Textur und keine fehlende Maske** in diesen 49 Blöcken.
- Mischung: je Schicht A8-Maske × Dreiecksabdeckung, in aufsteigender
  `DepthIndex`-Reihenfolge, `dst = src·α + dst·(1−α)`.
- Maskenorientierung im Nord-oben-Bild: **FLIP_TOP_BOTTOM** (Alpha außerhalb der
  Schichtdreiecke 0,721 gegen 2,324 bei „identity“, 8 Lagen geprüft).
- Texturen werden auf ein Mip vorgefiltert (ca. 1 Texel je Ausgabepixel), sonst
  würde die 24–48-fache Verkleinerung (1024-px-Kachel auf 21–43 px) nur
  Aliasrauschen liefern. Mit dem alten Nearest-Bild (`probe_ground.py`) ist die
  beste mittlere Abweichung 28,1/255 (8 Orientierungen), jetzt 18,5/255 bei
  Block 117/119.
- Ergebnis gesamt: 6,38 MB, 73–193 KB je Block, Mittel 133 KB.
- Übersicht: `mosaik.png` (7 × 7 Blöcke).
- **Ein Block ohne vollständige Dreiecke:** 119_120 hat 29,9 % Fläche ohne
  Materialdreiecke (die übrigen 48 Blöcke 0,0 %). Diese Fläche steht grau
  (128,128,128) im Bild. Vermutlich Wasser/ausgespartes Gebiet; nicht erfunden.

## 3. Beweis gegen den Radar — JA, mit benannten Abweichungen

Radar = das Client-Kartenbild des Blocks (200 × 200, `0x410EA6E0`-Familie,
byte-identisch mit den Kacheln des Terrain-Cache, r = 0,9966 geprüft).

| Block | MAE 200 px | r (200 px) | r geglättet 2 px | r geglättet 6 px | Farbversatz RGB (Back−Radar) | Pflasteranteil | MAE / r auf Pflaster |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 117_119 | 18,52/255 | 0,405 | 0,553 | 0,720 | +10,3 / +9,1 / +5,1 | 76 % | 16,54 / 0,436 |
| 118_119 | 25,58/255 | 0,531 | 0,675 | 0,786 | +4,6 / +5,2 / +2,7 | 31 % | 18,61 / 0,355 |
| 117_120 | 28,46/255 | 0,175 | 0,228 | 0,335 | +20,2 / +23,6 / +12,1 | 20 % | 24,69 / 0,002 |

Bilder: `vergleich-117_119.png`, `vergleich-118_119.png`, `vergleich-117_120.png`
(Radar | gebacken | Differenz). Orientierung: „identity“ gewinnt in allen drei
Blöcken deutlich (117_119: 0,405 gegen 0,229 für TRANSVERSE; 118_119: 0,531
gegen 0,430) — die Geometrie liegt also richtig.

Auffällige Unterschiede, unkaschiert:

1. **Objekte fehlen.** Der Radar enthält Dächer, Bäume, die Fontäne und
   Schattenwürfe; das Backbild zeigt nur den Boden. Block 117_120 ist fast
   vollständig überbaut — deshalb fällt dort r auf 0,18 und der Farbversatz ist
   am größten. Die Fontäne im Plaza-Zentrum erscheint im Backbild grün, weil
   darunter Gras liegt.
2. **Ton/Helligkeit.** Das Backbild ist systematisch heller (bis +24 in Grün);
   dem Client-Radar fehlen Beleuchtung/Schatten, die unser Bake nicht hat.
3. **Blockkanten.** Kantensprünge gibt es schon in den Quelldaten: Radar
   20,4 mittlere Grauwertdifferenz an der Blockkante gegen 7,8 im Blockinneren
   (68 Paare). Unser Backbild: 11,2 gegen 3,3. Ursache sind die blockweisen
   Splat-Masken, nicht die UV-Rechnung; für eine nahtlose Karte müssten die
   Masken über Blockgrenzen verschmolzen werden.
4. **Texturperiode.** Im Radar nicht vergleichbar (siehe Punkt 1); die Periode
   ist im Backbild gemessen, nicht am Radar.
5. **Wasser fehlt.** Der Client zeichnet Wasser als eigene Fläche; im Bake steht
   dort Grund (oder die graue Lücke bei 119_120).
6. **Kein Licht/AO**: Schatten und Umgebungsverdunkelung sind nicht nachgebildet.

Die Differenz der 200-px-Radarkachel gegen das 1024er Bake (MAE 1024) liegt
nur 0,3–0,8 über dem 200-px-Wert; das Backbild ist also nicht durch
Auflösungssprünge verzerrt.

## 4. Leistung — Zahlen

- 49 Blöcke in **22,0 s** gesamt: je Block min 0,11 s, max 0,99 s,
  **Median 0,40 s**, Mittel 0,45 s (ein Prozess, Texturen im Speicher-Cache).
- Erster Block mit neuen Texturen (11 Stück): **2,7–3,0 s** inkl. DXT-Dekodierung.
- Speicher: **133 KB je Block** (WebP q90, 1024²), 6,38 MB für 49 Blöcke.
- Hochrechnung Eriador (Region 1): **12.850 Blöcke mit Kachel-Abdeckung** im
  lokalen Stand → 1,4 h (Median) bzw. 1,6 h (Mittel) Rechenzeit,
  **≈ 1,63 GB** WebP.
- Obergrenze volles 255 × 255-Raster von Region 1 (65.025 Blöcke, viele leer):
  8,1 h, 8,3 GB.

## 5. Offene Punkte

- **Shaderformel** des Clients nicht dekodiert. Verwendet wird
  `X = (cos·s − sin·t)·u`, `Y = (sin·s + cos·t)·v` mit s/t = projizierter
  Position (Achse 1 = Nord, 2 = Ost, 3 = horizontal), plus die
  Scale/Offset-Felder (hier stets 1/0). Die Messung bestätigt die Umsetzung,
  nicht die Client-Formel.
- **Rotation/Vorzeichen der Achsen** nicht gegen den Renderer geprüft; eine
  gespiegelte v-Achse oder ein Rotationsvorzeichen wäre im Bild kaum zu
  unterscheiden (Texturen sind kachelbar).
- **Phase/Bezugspunkt** der Texturkoordinaten: die Tabelle liefert Offset 0;
  verwendet werden absolute Weltkoordinaten, damit benachbarte Blöcke
  aneinander anschließen. Ob der Client blocklokal oder weltweit adressiert,
  ist nicht belegt.
- **Maskennaht**: blockweise Masken erzeugen sichtbare Kanten (siehe 3.3).
- **Fehlende Dreiecke** in 119_120 (29,9 %); Ursache nicht geklärt (Wasser?).
- **Wasser, Objekte, Schatten, Licht** nicht Teil des Bakes.
- **Indexpuffer-Variante**: 16 der 49 Datensätze haben 2 statt 4 Bytes vor dem
  Indexpuffer; die Lage wird über die Vertex-Bereiche aller Schichten geprüft,
  nicht über ein Zählfeld. Der Rest des Datensatzes nach dem Indexpuffer bleibt
  ungenutzt/unbekannt.
- **Materialien ohne Textur** sind in diesem Gebiet keine; für ganz Eriador
  ungeprüft.
- Höhere Auflösung (z. B. 2048²) ist möglich, kostet aber 4× Rechenzeit und
  Speicher; die Mip-Wahl müsste dann mitwandern.

## Ausgaben

```
~/.cache/llb-boden-back/r1/<by>_<bx>.webp   49 Bodenbilder, 1024², WebP q90
~/.cache/llb-boden-back/meta.json           Blöcke, Auflösung, Materialien, Zeiten
~/.cache/llb-boden-back/mosaik.png          7 × 7 Blöcke, 1792²
~/.cache/llb-boden-back/vergleich-*.png     Radar | Bake | Differenz (3 Blöcke)
~/.cache/llb-boden-back/vergleich.json      Zahlen dazu
~/.cache/llb-boden-back/fuge-*.png          zwei Blöcke nebeneinander
~/.cache/llb-boden-probe/uv-*               UV-Messung, Ausschnitte, Beweistafeln
~/.cache/llb-boden-probe/uv-messung.json    Messwerte
```
