# Stadt-Abgleich Bree: gemalte Karte (Radar) gegen 3D-Objekte

Stand 11.12.2026. Daten: `~/.cache/llb-weltkarte-3d/welt/objekte/` (das Paket, das der
Viewer tatsächlich lädt), Radar `~/.cache/llb-terrain/public/070cf04009ac/r1/0/`,
Kartenrahmen Bree 268437716. Gemessen im Stadtkern
x −52,5 … −49,9 / z −32,1 … −29,4 (2,6 × 2,7 Welt-Einheiten = 650 × 675 Client-Einheiten).

Der Viewer läuft auf `http://127.0.0.1:8840/`; die Blicke wurden bei Abstand 8, 3 und
1,2 mit und ohne Objektlayer aufgenommen. `welt.js` wurde **nicht** geändert.

## 1. Abdeckung: gemaltes Dach → Objekt darüber

- Im Stadtkern liegen 378 Objekte der Klasse „Gebäude“, davon 325 Häuser und 53
  Requisiten/Ruinen (siehe Punkt 5). Die Hausfootprints bedecken **30,6 %** der Kernfläche.
- 12 × 12 Raster über den Kern (144 Punkte, 0,217 Einheiten Abstand): 72 Punkte liegen
  außerhalb jedes Hausfootprints (mit 8 px Rand). 40 davon im 5×-Ausschnitt geprüft:
  **0 von 40** sind ein gemaltes Hausdach; alle sind Straße, Platz, Gras, Fels oder
  Vegetation. Zusätzlich zwei 0,8 × 0,8-Felder bei 6× visuell geprüft: jedes gemalte
  Hausdach liegt in einem grünen Footprint.
- Ergebnis: **kein gemaltes Hausdach ohne Objekt** in der Stichprobe (0/40 außerhalb,
  alle Dächer in den zwei Feldern abgedeckt). Die Abdeckung der gemalten Häuser ist
  damit praktisch 100 %; die Objekte decken eher zu viel als zu wenig ab.

## 2. Größe: Objektgrundriss gegen gemaltes Dach

Gemessen an 10 Häusern im Kern (250 px/Einheit, 0,02-Einheiten-Raster, 10×-Ausschnitte).
Drei Häuser mit frei sichtbarem Dach:

| Haus | Objekt (Mesh-Projektion) | gemaltes Dach | Verhältnis Objekt : gemalt |
| --- | --- | --- | --- |
| `0600083D` (−50,41/−30,56) | 58 × 57 px | ca. 53 × 45 px | 1,09 : 1,27 |
| `0600083D` (−51,43/−31,58) | 56 × 52 px | ca. 50 × 45 px | 1,12 : 1,16 |
| `06001536` (−48,89/−28,88) | 42 × 34 px | ca. 35 × 28 px | 1,20 : 1,20 |

- Der **Mesh-Grundriss** ist also **1,1–1,3×** so groß wie das gemalte Dach. Das ist kein
  Skalierungsfehler: der Mesh enthält Wände, Vordächer, Türme und Anbauten, die die
  Karte nur als Schatten andeutet.
- Die **Dachfläche selbst** (oberste 15 % der Mesh-Höhe) liegt bei 43–55 px gegen
  45–53 px gemalt, also **0,9–1,05×** (Median ≈ 1,0). Kleiner sind die Objekte nie.
- Kein systematischer Faktor 2, weder kleiner noch größer. Die gemalten Dächer sind
  eine stilisierte, etwas schmalere Darstellung desselben Grundrisses.

## 3. Höhe und Verankerung

Zwei Häuser, Base = tiefster Mesh-Punkt, Gelände aus den Client-Höhenkacheln
(`raw/32 − 9`, × 0,0025):

| Haus | Base | Gelände Mitte | Gelände im Footprint | Base − tiefstes Gelände | Base − Mitte | Höhe | davon im Hang vergraben |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `0600083D` (−51,16/−30,62) | 0,9710 | 0,9886 | 0,9754 … 0,9947 | −0,0044 | −0,0176 | 0,1059 | 16,6 % |
| `06000737` (−50,95/−30,99) | 0,9721 | 0,9952 | 0,9767 … 0,9952 | −0,0046 | −0,0231 | 0,0985 | 23,5 % |

- Die Verankerung stimmt: `OBJ_ORIGIN_Y = 0,5` halbiert den Client-Ursprung genau auf
  die Geländehöhe (0,0025 pro Client-Einheit); ohne Halbierung stünde das Haus 0,84
  Einheiten zu hoch.
- Auf flachem Boden steht das Haus vollständig über dem Gelände; die Base liegt
  0,0044–0,0046 Einheiten unter dem tiefsten Gelände (Fundament, ca. 0,9–1,8
  Client-Höheneinheiten).
- Auf Hanglagen versinkt die Bergseite: bis **0,023 Einheiten = 17–23 % der Haushöhe**
  stecken im Gelände. Der gestreamte Objektlayer kerbt das Höhenfeld nicht ein
  (der alte `haeuser`-Layer benutzte `terraceHeight`, der Objektlayer nicht).
- Maßstab: der Mesh ist mit 0,005 pro Client-Einheit **isotrop** (1 Client-Einheit
  horizontal = 1/200 = 0,005); das Gelände zeichnet mit 0,0025, also halber Höhe.
  Ein 21,2-Client-Einheiten hohes Haus ist 0,106 Einheiten hoch; im Geländemaßstab
  wären es 0,053. Die Häuser sind damit **2× so hoch wie das Relief**, in sich aber
  korrekt proportioniert. Das ist eine Darstellungsentscheidung des Geländes, kein
  Objektfehler.

## 4. Fernbereich bei Abstand 8

Ausschnitt Stadtkern, Objektpixel über dem Layer-aus-Bild (27.312 px bei 1440 × 1000):

| Variante | Mittel sRGB | Median-Luminanz | Sättigung |
| --- | --- | --- | --- |
| normal, Abstand 8 | 84, 88, 79 | 86 | 8/255 |
| ohne Mipmap, Abstand 8 | 82, 86, 76 | 84 | 10/255 |
| Albedo weiß (nur Tint + Licht) | 178, 183, 176 | 196 | 8/255 |
| normal, Abstand 3 | 81, 85, 77 | 85 | 9/255 |
| Gelände daneben | 72, 74, 40 | 72 | 117/255 |

- **Die Mipmap-Kette ist nicht die Ursache.** Ohne Mipmaps ändert sich das Bild nur um
  RMS 3,2/255; Mittel und Sättigung bleiben gleich. Abstand 3 und 8 sind farblich
  identisch (81,85,77 gegen 84,88,79) – es gibt keine entfernungabhängige Grauverschiebung.
- **Die Textur ist der Hauptanteil:** Albedo-Mittel der Stadt-Meshes (dreiecksgewichtet)
  83, 81, 69 sRGB, Sättigung 17 %. Mit weißer Albedo wird der Layer 178, 183, 176,
  also fast neutralweiß; die Textur nimmt linear etwa Faktor 0,2 weg.
- **Vertex-Tint:** Mittel 173, 180, 173, Sättigung 4 %. Er entsättigt weiter und hellt
  leicht auf (Faktor ≈ 0,68).
- **Beleuchtung:** neutral, 0,55 + 0,6·d; auf Dächern d = 0,72 → Faktor 0,98. Sie
  bringt keine Farbe.
- Ergebnis: 84, 88, 79 mit 8/255 Sättigung gegen 46 % Sättigung des Grünlands. Das
  „Grau“ ist also die **entsättigte Schiefer-/Stein-Albedo plus neutraler Tint**, nicht
  die Mipmap-Kette. Die gemalten Dächer sind im Mittel 52, 49, 32 (warm, dunkler);
  der 3D-Schiefer ist heller und neutraler.

## 5. Auswahl und Ergebnis

- Von 568 Objekten der Klasse „Gebäude“ im untersuchten 9 × 11-Block-Fenster sind 402
  Häuser und **166 (29 %) keine Gebäude**: 29 Bänke, 20 Türen, 28 Neeker-Nester,
  ca. 35 Arnor-Ruinen/Säulen/Steine, 6 Schmieden, Fässer/Stühle/Tische u. a. Im
  Stadtkern: 378 Objekte, 325 Häuser, 53 Requisiten. Sie werden als Gebäude gezeichnet
  (kind 0 wird nicht gefiltert) und erzeugen die roten Footprints auf Platz und Feld.
- Die gemalten Häuser sind vollständig vorhanden; die Objekte sitzen auf ihnen, sind
  aber im Grundriss 1,1–1,3× größer (Dach 0,9–1,05×) und auf Hängen bis 23 % der Wand
  im Gelände.

**Antwort:** Die Objekte liegen **richtig** – Position, Dachgröße, Höhe und Auswahl der
Häuser stimmen mit der gemalten Stadt überein. Die Stadt ist **nicht grundsätzlich
falsch aufgebaut**. Der Eindruck „grauer Haufen“ bei Abstand 8 kommt aus der
Materialfarbe (neutrales Schiefergrau, Sättigung 8/255), dem neutralen Vertex-Tint und
dem Kontrast zum gesättigten Grünland – nicht aus falscher Position, Größe oder Höhe
und nicht aus den Mipmaps. Bei Abstand 8 ist die Stadt nur ca. 330 px breit, ein Haus
20–30 px; die gemalte Karte ist dort selbst unscharf.

## Bilder

- `stadtabgleich-1-radar.png` – gemaltes Bree im Kern (500 px/Einheit).
- `stadtabgleich-2-objekte.png` – derselbe Ausschnitt als echter 3D-Render (Draufsicht).
- `stadtabgleich-2b-grundriss-flach.png` – flacher Grundriss (Albedo-Mittel) zur Formprüfung.
- `stadtabgleich-3-differenz.png` – Radar mit Hausfootprints (grün) und Requisiten/Ruinen (rot).
- `fern-8-mit-objekten-geladen.png`, `fern-8-ohne-objekte.png` – Abstand 8 mit/ohne Layer.
- `fern-8-normal.png`, `fern-8-ohne-mipmap.png`, `fern-8-objekte-weiss.png` – Mipmap- und
  Albedo-Test (weiß = nur Tint + Licht).
- `varianten/top-1-mit.png`, `varianten/top-1-ohne.png` – Nahvergleich Dach/Radar.

## Offene Punkte (belegt, aber kein kleiner welt.js-Fix)

1. Die Klasse „Gebäude“ enthält 29 % Requisiten/Ruinen; das gehört in die
   Klassifikation von `build_objekte.py`, nicht in den Viewer.
2. Der gestreamte Objektlayer kerbt das Gelände nicht ein; auf Hängen versinken bis
   23 % der Wand. Der alte Haus-Layer hatte `terraceHeight`; der Objektlayer müsste
   dieselbe Terrassenhöhe je Block mitführen.
3. Für die Ferne wäre eine Darstellungsentscheidung nötig (Objektlayer mit Abstand
   ausblenden oder farblich an die Karte annähern). Das ist Geschmack, kein Fehler.

Kein `welt.js`-Fehler in Position, Größe, Anker oder Texturpfad nachgewiesen; deshalb
keine Änderung am Viewer.
