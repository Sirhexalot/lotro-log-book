# Bree – Gegenprobe am Wiesenweg

**Der breite Saum ist im DAT vorhanden und kommt im Atlas an.** In der Kurve (A) hat der Weg eine unregelmäßige, breite Ausläuferzone; im Vordergrund (B) ist die Maske selbst schmaler. Weder der Export noch die anschließende Überlagerung schneidet den Saum an diesen beiden Stellen ab. Die dunkle, fast deckende Mitte ist in beiden Fällen sehr schmal.

![Schatten aus, Mischanteile und Wegmaske](weg-vergleich.png)

## Gleiche Ansicht

`weide.json` und `probe.json`: x −52,55, z −29,23, y 0,989828125, Abstand 0,245, pitch 0,34, yaw 3,04, lift 0. Die Schatten sind in `probe.json` aus. Dieselbe Kamera und derselbe Ausschnitt wie im Atlasbild von `01-weide.png`; horizontal gespiegelt für den Vergleich mit `Bildschirmfoto 2026-12-12 um 15.43.57.png`. Keine neue Clientaufnahme. `weide-ohne.png` zeigt die ungespiegelte Gesamtansicht mit Schalter. `weg-farbe.png`, `weg-overlay.png`, `maske-weg.png`, `maske-gras.png`, `maske-erde.png`, `maske-fels.png` haben dieselbe Projektion. Die Diagnose zeichnet den Boden vor den Objekten, deshalb sieht man in der Maske auch den Boden unter Häusern. Die Falschfarben bilden sechs Materialien ab, nicht das vollständige Inventar der Ferne.

## Messung

Zwei horizontale West–Ost-Schnitte in der Welt, keine Bildschirmbreiten und keine Distanz entlang der Hangfläche. Bezugspunkt: Südwestecke von Block (bx 117, by 118). A bei 147, B bei 176 Spieleinheiten nach Norden. Ein Block misst 160 Spieleinheiten. Die Linien in der Abbildung folgen der Projektion des Geländes. Breite = Summe der Strecken, auf denen der Weganteil mindestens die genannte Schwelle erreicht. Werte **DAT → Atlas nach Mischung**, in Spieleinheiten:

| Schnitt | ≥ 10 % inklusive Saum | ≥ 50 % | ≥ 90 % Kern |
|---|---:|---:|---:|
| A · Kurve | 27,54 → 27,56 | 9,92 → 9,95 | 2,31 → 2,31 |
| B · Vordergrund | 12,08 → 12,07 | 7,64 → 7,65 | 1,62 → 1,62 |

Bei A setzt sich die 50-%-Breite aus vier Teilstücken zusammen, das größte misst 7,60 Einheiten im DAT. 10 % und 90 % sind Messschwellen, keine behaupteten Spielparameter. Die Hundertstel zeigen die Übereinstimmung der Interpolation, nicht die Auflösung der Quelle: 256 × 256 bei Material 58, also 0,625 Einheiten pro Texel.

## Belegkette

1. `dat_check.py` liest die Landblöcke `80017576` und `80017577` mit dem Projektleser direkt aus dem installierten Client. Abgleich der Material-, Masken- und Indexzuordnung sowie der entpackten A8-Kanäle: alle 15 + 13 referenzierten Masken mit Dreiecken stimmen bytegenau mit den beiden Atlaspaketen überein (`dat-check.json`, SHA-256). `Road_Dirt_Brown_A` (58) ist `4100E71E` / `4100E775`, `Ground_Grass_Green_Farmland` (2) `4100E716` / `4100E76D`, `Dirt_Bree` (675) `41134A3A` / `41134A3D`, jeweils `client_surface.dat`.
2. `mask.cjs` instrumentiert nur die Browserantwort des isolierten `bree-flecken`-Stands. Messung im selben WebGL-Programm: unverändertes Farbbild, UV-Koordinaten des tatsächlichen Fragments in zwei 8-Bit-Teilen, einzelne Alpha-Ausgaben sowie Farbcodes je Material mit unverändertem Alpha, Tiefentest und originaler Blend-Reihenfolge. `probe-3.png` kodiert Weg/Gras/Erde als R/G/B, `probe-4.png` Fels/Schlamm/Pflaster. `probe-158.png` ist die isolierte Wegmaske. Die Messung erfolgt direkt nach den Bodenschichten vor der Nachschärfung. Kein Schreiben an Projekt, Spiel oder laufendem Server.
3. `measure.py` liest die DAT-Raster bilinear und interpoliert die GPU-Werte auf den jeweiligen Schnitt. Mittlere absolute Abweichung DAT zu GPU-Maske A 0,16, B 0,11 von 255; Maxima 1,51 und 0,51. Zwischen isolierter GPU-Wegmaske und resultierendem Weganteil beträgt die Abweichung an allen 635 + 780 Punkten **null**. A besteht aus Weg und Gras. Bei B erreicht die zusätzliche Erde 675 höchstens 9,3 %; kein messbarer Fels-, Schlamm- oder Pflasteranteil auf den Messlinien. `profil-A.csv`, `profil-B.csv` enthalten Koordinaten und Werte von 0 bis 255; `breiten.json` die Schwellenintervalle.
4. Auch die Farbausgabe reagiert: An Schnitt A beträgt das mittlere RGB bei unter 10 % Weganteil 88/109/59, zwischen 10 und 50 % 83/92/52 und ab 90 % 71/60/36. Die Randzone bleibt dadurch im Farbbild erheblich grüner als der Kern.

**Restbefund:** In der vorhandenen Spielaufnahme erscheint die Wiese am Weg gelblicher und unregelmäßiger, der sichtbare Wegsaum heller und weniger klar vom Bewuchs getrennt. Das Bild enthält sichtbaren Bewuchs und eine andere Blickhöhe. Die Aufnahme liefert keine getrennten Boden- und Vegetationsanteile und keine metrisch kalibrierte Wegbreite. Ein anderer aktiver Client-Pass, fehlende Masken oder ein bestimmter Beleuchtungsfehler lassen sich daraus nicht ableiten.
*** End Patch
