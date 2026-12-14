# Boden und Kartenrand – Diagnose

**Stand: lokal umgesetzt, Bildvergleich bestanden, Leistungsziel offen.**
[20 Ansichten](abnahme.jpg) · [Vergleich bei Abstand 8 und weitere Abstände](paar-h-alt.jpg)
· [Messwerte, Objektzahlen und SHA-256](Messung.md).
Im Bildraster von oben: Referenzstadt, normales Alt-Anórien, Bree, Bruchtal,
Haradwaith. Keine harte rechteckige Kante oder einfarbig grüne Ersatzebene
mehr. Die Insel bleibt bei 16 als Stadt im Dunst erkennbar, mit einzelnen
äußeren Objekten. Der Dunst ersetzt keine fehlende Kartografie.

Alle 20 Kameras: gleiche Objektinstanzen, Objektdraws, Objektdreiecke und
Gesamtdraws wie die Kontrolle, WebGL-Fehler 0. Die Referenz bei 8 erreicht
60,0 fps / p95 18,3 ms, 579 Draws, 58.720.026 geladene Byte. 16/20 Kameras
erreichen ≥59 fps, **nur 7/20** zusätzlich p95 ≤18,4 ms (auf 0,1 ms
gerundet; Kontrolle 11/20, Erstlauf 13/20). In zehn Fällen liegt p95
bei 18,5…18,7 ms. Bree bei 1,5 und 3 bleibt bei 58,3 und 56,6 fps.
Schwächster Ort: normales Alt-Anórien, 1,5 und 3 mit 46,2 und 43,5 fps /
33,4 ms gegenüber 58,3 und 56,1 fps in der Kontrolle. Der alte Stand selbst
schwankte dort zwischen 47,6 und 58,3 fps; die Messungen belegen keine
durchgehend unveränderte Leistung. Keine Reduktion der Objektqualität.

Nur `experimente/weltkarte/3d/welt/welt.js` und dessen lokale Kopie
`~/.cache/llb-weltkarte-3d/welt/welt.js` ersetzt, ausgelieferter HTTP-Body
8840 entspricht `h.js` (`1620c71b…`), `node --check` erfolgreich.
Sicherungen `quelle.js`, `welt.js` (alt), `manifest.json`, `pool.json`.
Manifest und Pool nachher hashgleich, keine Blockdateien verändert.
`experiment/weltkarte`: `vorher.status` und `nachher.status` bytegleich;
das Verzeichnis `3d/` war schon unversioniert. Kein Commit, Push oder Upload.

Referenz: `welt-alt-8.png`, 1440 × 900, Ziel (17,6; 60), Yaw 0,35, Pitch 0,42.
Der Titel stammt von der ersten Gebietsauswahl, nicht vom danach gesetzten Ziel.
Laut `gebiete.json` liegt das Ziel in **Minas Tirith belagert** (12,676…21,778;
55,787…62,613), außerhalb des normalen Alt-Anórien. Die Stadt ist eine
abgesonderte 8 × 9-Blöcke-Insel, Spalten 202…209, Zeilen 225…233.
Die Level-0-Bildmaske stimmt in allen sieben Regionen blockgenau mit dem
Live-Index überein (52.974/52.974). Auf dieser Insel sind bei allen Abständen
sämtliche 72 Blöcke geladen. Auch bei abgeschalteten Schichten inkl. Basis
bleibt die Kante (`welt-alt-8-ohne.png`).

Nordprofil ab Ziel, 1 Block = 0,8 Atlas-Einheiten. Bildende bei +2,8
(3,5 Blöcke), z=62,8. Gemessen 0,01 davor/dahinter auf dem gezeichneten
Radar-Quadtree (`surfaceAt`, inklusive Stitching):

|Abstand|Live-Radius Blöcke / Atlas|Radar-Mesh davor → danach|Höhen davor → danach|Ausschnitt|
|---|---|---|---|---|
|1,5|6,875 / 5,5|L0 33² → L1 65²|0,348375 → 0,351056|[Bild](schnitt-welt-alt-1.5.png)|
|3|7,1875 / 5,75|L1 65² → L1 65²|0,348375 → 0,351056|[Bild](schnitt-welt-alt-3.png)|
|8|11,875 / 9,5|L2 33² → L2 33²|0,348797 → 0,350011|[Bild](schnitt-welt-alt-8.png)|
|16|11,875 / 9,5|L2 33² → L2 33²|0,348797 → 0,350011|[Bild](schnitt-welt-alt-16.png)|

`planLive()` prüft Blockmitten, Freigabe mit +1,6 Hysterese; die Schichten
enden bei 5,2 (6,5 Blöcke), die obersten drei ab 2,6 (3,25 Blöcke).
Im Standardmodus `radar` zeichnet `renderLiveFar()` kein eigenes Fernmesh.
Die 32²-Basismatrix füllt Materiallücken unter Schichten, ist keine Höhenquelle.
Das durchgehende Radar-Mesh liest 33²-DAT-Höhen bzw. jeden vierten Messpunkt,
auch jenseits der Bildgrenze. `nodeTexture()` findet dort teils transparente
Elternkacheln (`t3.png`), andernfalls `state.land`. Beide ergeben RGB 92/96/62
vor Beleuchtung. Bei +4 noch Höhe 0,2925, bei +5,5 noch 0,38855. Ab Zeile 239
(+6,8) beginnt im Nordprofil tatsächlich Rohhöhe 0, also (0/32−9)×0,0015 =
−0,0135, auch bei +8, +12 und +16. Der Quadtree lädt Wurzelknoten bis
46 (57,5 Blöcke) um das Ziel, begrenzt durch das Regionsraster; Nebel
24…40 (30…50 Blöcke) ab Auge. **Vorratsgrenze, nicht Sichtweite.**

## Vergleich und Wahl

- [A: weiter laden](paar-a-alt.jpg) – Live 42 statt 5,5…9,5, Quadtree 60 statt
  46, Nebelende 52 statt 40. 165 statt 72 Liveblöcke. Der Ring schließt
  weitere Inseln ein, verschiebt aber keine einzige Kachelgrenze der Stadt.
  Mehr Daten, gleiche Kante. Verworfen.
- [B: Live gegen Radar](paar-b2-alt.jpg) – per Fragment von 1 bis 3,5
  ausblenden, Schichten bis 3,8 laden. Ab 1 die Live-Vertices an die
  gezeichnete Radar-Oberfläche angleichen, ab 2,4 ganz darauf; Radar bleibt
  der durchgehende Tiefenpass, Live schreibt keine Tiefe. `b.js` isoliert
  die Alpha-Änderung, `b2.js` umfasst auch die Angleichung. Das löst den
  Übergang *zwischen* den Pässen, nicht das abrupte Ende beider Bilder.
  Verworfen. Standbilder prüfen statisches Flackern, nicht jede Kamerafahrt.
- [C: Höhenunterlage](paar-c-alt.jpg) – das Radar hat das richtige Relief
  schon. Die fehlenden Farben an der Abdeckungsgrenze werden auf genau diesem
  Mesh ausgeblendet. Im ersten Versuch zu wolkig und am Rand der Nullhöhe
  noch eine Wand. [Zweiter Versuch](paar-d-alt.jpg) vermeidet die Wand, aber
  außen stehende Objekte wirken vor dem Himmel freigestellt. Beide verworfen.
- [Gewählt: verfeinertes C](paar-h-alt.jpg) – der Vordergrund bleibt auch
  unter solchen Objekten sichtbar. Eine gemeinsame Maske aus der tatsächlichen
  Radar-Abdeckung steuert Live einschließlich Basis und Radar. Innen bleibt
  die Karte, am Rand geht sie in beleuchtetes DAT-Relief über, außerhalb in
  atmosphärischen Dunst. Die Farbvariation ist deterministisch in Weltkoordinaten;
  die Technik erzeugt weder neue Höhen noch neue Kartendetails. Die Maske wird
  beim Regionswechsel berechnet, nicht beim Laden einzelner Kacheln. RG8
  513² = 526.338 Byte zusätzlich, wiederverwendet, keine weitere Datei,
  kein weiterer Draw. Die Abtastung erfolgt pro Radarfragment und pro
  Live-Vertex. Der [Versuch mit reiner Vertex-Abtastung](paar-f-alt.jpg)
  hatte im eigenen Lauf schwächere Bildraten. [Reine Fragment-Abtastung
  mit frühem Discard](paar-g-alt.jpg) verlor im direkten Vergleich in
  Bruchtal bei 3 deutlich (38,2 statt 60 fps); zurückgenommen. Regionengrenzen
  und Datenvorrat bleiben gleich; Region 6 wurde nicht neu vermessen.

## Messverfahren

`mess.js`, Chromium/ANGLE Metal, 1440 × 900 DPR 1, eigener Browserkontext
pro Ort und Variante, Server 8840 (bereits laufend, Hash der Antwort geprüft).
`page.route` liefert die jeweilige gesicherte JS-Variante mit zusätzlichen
Diagnosezugriffen aus. Gleiche Position, Neigung und Blickrichtung pro Ort.
Der Titel im Bild folgt der ersten Gebietsauswahl, maßgeblich sind die
Koordinaten. Zusätzlich zur Referenz liegt (−17,6; −66,4) laut `gebiete.json`
in Alt-Anórien, Minas Tirith/Pelennor. Reihenfolge **8 → 1,5 → 3 → 16**,
also Kaltstart nur bei 8. `settled` ist der Beginn eines mindestens 800 ms
stabilen Fensters ab Navigation bei leeren Ladequeues, nicht der erste Pixel.
Browser kalt, Dateisystem und Server nicht zwischen Läufen geleert; Einzelwerte,
keine belastbare Rangfolge kleiner Zeitunterschiede. Bytes sind kumulierte
Resource-Timing-`encodedBodySize` inklusive Startregion und abweichender
Vorladungen. Gesamt-Draws = Median aller instrumentierten WebGL-Draws je
Frame, Objektspalte = Instanzen/Draws/Dreiecke des Objektpasses, fps und p95
aus 100 rAF-Intervallen. Die Rohdateien enthalten auch die getrennten Live-
und Radarwerte und die Höhenprofile. In den Bildpaaren stehen die Abstände
1,5 / 3 / 8 / 16 untereinander.

Für den direkten Leistungsabgleich wurde im vorletzten Lauf pro Ort abwechselnd
`g` und der alte Stand (`kontrolle` = `welt.js`) neu geöffnet. Die
Vorher-Spalten der Ortsmessungen stammen aus dieser Kontrolle, die
Vorher-Bilder aus der ursprünglichen Diagnose (`welt`), die Nachher-Spalten
aus dem folgenden Lauf `h`. Die erste
Messreihe und alle Zwischenstände bleiben als separate Rohdaten erhalten.
*** End Patch
