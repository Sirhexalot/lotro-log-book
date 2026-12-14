# Nachmessung der Bildrate – Alt-Anórien und fünf Orte

## Verfahren

`paar.js` lädt über Playwright ausschließlich in der Testseite zwei gesicherte
Programmstände: `welt.js` (234625b8, Altstand mit harter Kante) und den zu
prüfenden Stand. Im selben WebGL2-Kontext werden die Shader und ihre Uniforms
gewechselt; dieselbe Szene bleibt geladen, einschließlich Objekten, LOD,
Tiefenpufferverfahren, Schatten und Texturen. Der Server bleibt unverändert.
Keine zweite rendernde Seite. Gemessen wird die laufende Bildrate, nicht
Startzeit, Maskenaufbau oder Nachladen. 1440 × 900, DPR 1, Chromium ANGLE
Metal. Nach jedem Wechsel 20 Frames Vorlauf, dann 120 rAF-Intervalle.
p95 = 114. sortiertes Intervall. Reihenfolge A-B, dann B-A; bei drei
Varianten A-B-C, C-B-A. `paar.py` prüft je Kamera identische Objekt- und
Bodenzähler, bildet den Median der **paarweisen** Differenzen (nicht die
Differenz der Einzelmediane) und getrennt die Mediane des Vorwärts- und des
Rückwärtsteils. Die rAF-Obergrenze des Browsers liegt bei etwa 60 fps, ein
schnellerer Stand lässt sich hier nicht abbilden.

## Erste Prüfung: alter Stand gegen Zwischenstand

[Sechs Paare](basis/werte.txt) `welt` gegen `h` (Übergangsmaske pro Fragment),
Kamera direkt nach Alt-Anórien: Δfps (h − welt) −0,52 / −1,48 / +0,02 bei
1,5 / 3 / Referenz 8, Δp95 0 / +0,1 / 0 ms. Der in den getrennten Läufen
gemeldete Einbruch von −12 / −12,6 fps erscheint nicht wieder. Die
Altversion selbst schwankt bei 3 zwischen 52,2 und 36,0 fps.

## Zerlegung des Aufwands

`isoliert`: gleicher Vorladeweg wie im ursprünglichen Bericht (Start bei 8,
dann 1,5, 3, dann 8 an der Referenz), damit genau die früheren Objektzahlen
2449/179/1978662, 2730/174/1937149 und 1989/91/1441351. Drei Varianten:
alt · nur Radar-Maske · beide Masken. [werte.txt](isoliert/werte.txt),
Bilder je Abstand im Ordner.

|Abstand|alt fps / p95|nur Radar|beide (Zwischenstand)|
|---|---|---|---|
|1,5|57,36 / 26,0|57,15 / 25,05|56,92 / 25,0|
|3|46,43 / 33,4|46,57 / 33,4|46,58 / 33,4|
|8|60,0 / 18,6|60,0 / 18,6|60,0 / 18,6|

Ohne Live-Maske ist das Bild bei 1,5 identisch und bei 3 höchstens 1/255 je
Kanal verschieden — aber an der [Referenz](isoliert/detail.png) links wieder
harte Kanten am Weg und am Schnee, rechts der weiche Stand: 155.289
abweichende Pixel. Die Live-Maske ist also nicht verzichtbar.

## Kleinster wirksamer Weg: Maske als Vertexattribut

Der Live-Pass sampelt den Abdeckungsrand sonst pro Fragment; er blendet
ohne Tiefenschreiben. Die Maske ist über einen Block konstant, also genügt
ein Wert je Vertex. Der Vertexpuffer trägt ihn als vierte Normal-Komponente
(3 → 4 Byte). Ergebnis `attribut`, acht gedrehte Paare je Kamera:

|Abstand|alt fps|Attribut fps|Δfps|Δp95|Richtung vorwärts / rückwärts|
|---|---|---|---|---|---|
|1,5|58,08|58,06|−0,22|−0,1|−0,69 / +0,31|
|3|52,31|52,18|+0,42|0,0|−0,35 / +1,06|
|8|60,0|60,0|0,0|−0,1|0 / +0,01|

Bild gegen die Fragmentvariante: Mittel je Kanal ≤ 0,007/255, also nicht
sichtbar; der Übergang bleibt [erhalten](attribut/detail.png). Zusatzkosten:
ein Byte je Live-Vertex, rund 1,5 MB mehr Geometrie, kein zusätzlicher Draw.

## Abnahme an fünf Orten, final gegen Altstand

`ALL=1`: 15 Kamerastände (Referenzstadt, Alt-Anórien, Bree, Bruchtal,
Haradwaith bei 1,5 / 3 / 8), je acht gedrehte Paare.
[Gesamtwerte](fuenf/werte.txt).

|Ort / Abstand|Δfps Median final − alt|Δfps vorwärts / rückwärts|Δp95 Median|
|---|---|---|---|
|Referenz 1,5|−0,0|+0,59 / −0,36|0,0|
|Referenz 3|0,0|+0,05 / 0,0|−0,0|
|Referenz 8|−0,01|−0,01 / +0,02|+0,1|
|Alt-Anórien 1,5|−0,04|+0,92 / −0,76|0,0|
|Alt-Anórien 3|−0,3|−0,95 / +0,46|+0,05|
|Alt-Anórien 8|−0,02|−0,05 / 0,0|+0,1|
|Bree 1,5|+0,18|+0,51 / −0,18|−0,05|
|Bree 3|+0,13|+0,09 / +0,16|−0,05|
|Bree 8|+0,41|+0,28 / +0,41|−0,3|
|Bruchtal 1,5|+0,29|−1,23 / +3,35|−0,4|
|Bruchtal 3|−0,06|−0,13 / −0,06|+0,35|
|Bruchtal 8|+1,2|+2,97 / −1,32|−0,05|
|Haradwaith 1,5|+0,02|+0,02 / −0,0|+0,05|
|Haradwaith 3|0,0|−0,0 / +0,02|−0,15|
|Haradwaith 8|0,0|−0,02 / 0,0|0,0|

Alle 15 Stände haben in jedem Fenster identische Objektzahlen und
Gesamtdraws (Zusicherung im Auswerter). 14 von 15 Medianen liegen innerhalb
von ±0,5 fps; der einzige Ausreißer, Bruchtal bei 8 (+1,2), dreht mit der
Reihenfolge das Vorzeichen (+2,97 / −1,32). **Keine reproduzierbare
Verschlechterung.** Der frühere Nachteil in Alt-Anórien (−12 / −12,6 fps)
ist nicht nachweisbar.

## Absolute Schwelle, gesondert

Während der Läufe schwankte die Maschine stark (Lastdurchschnitt 5,3 durch
den laufenden Nutzer-Chrome). In derselben Sitzung lieferten
**identische** Szenen 22,9 und 59,4 fps. Deshalb sind die absoluten Werte
nur in ruhigen Abschnitten aussagekräftig und der Altstand verfehlt die
Schwelle genauso:

- Referenz 8 (ruhig): final 60,0 fps / p95 18,4 ms, Altstand 60,0 / 18,6.
- Haradwaith 1,5/3/8 (ruhig): final 60,0 / 18,5–18,6, Altstand 60,0 / 18,4–18,6.
- Alt-Anórien 1,5 und 3 (Last): 51,4 und 47,7 fps, Altstand 52,0 und 47,1.
- Bree (Last): 1,5/3/8 = 22,9 / 21,5 / 28,0 fps, Altstand 23,0 / 21,7 / 28,5.
- Bruchtal (Last): 40,0 / 28,7 / 32,0 fps, Altstand 39,6 / 28,4 / 33,1.

Die p95-Werte folgen der Last: 18,4–18,6 ms in ruhigen, 33–67 ms in
belasteten Abschnitten. Die absolute Abnahme „≥59 fps und p95 ≤18,4 ms an
allen 20 Ständen“ ist mit dieser Maschinenlast nicht erreichbar und wird
auch vom unveränderten Altstand verfehlt.
