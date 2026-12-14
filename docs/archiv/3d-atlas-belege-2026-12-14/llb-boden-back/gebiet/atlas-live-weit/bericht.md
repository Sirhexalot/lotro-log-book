# Materialboden aus Flughöhe – lokaler 3D-Atlas

## Übernommener Stand

`git status --short experimente/weltkarte/3d/` zeigte den gesamten Ordner als
unversioniert. Die Dateizeiten vor dem Eingriff waren `welt/welt.js` 04:34:22,
`check_welt.js` 04:11:01, `build_welt.py` 04:14:38, `serve_welt.py` 03:45:42
und `boden/version.json` 05:08:52, jeweils am 12.12.2026. Das ausgelieferte
`welt.js` entsprach bytegenau dem vorhandenen Quellstand und verwendete
4,6 Einheiten Sichtweite, 5,3 Ladeweite und zwei Auflösungen. Es gab noch
keinen 256er-Ordner. Die ausgelieferte Version war v6; eine eigene v6-Sicherung
lag an dieser Stelle noch nicht vor. Die älteren Dateien und die existierenden
Änderungen an `experimente/weltkarte/README.md` wurden nicht zurückgesetzt.

## Reichweite und Feld

`meta.json` nennt für Region 1 die Zellgrenzen `bx 72…138` und `by 104…136`.
Blockkante 0,8, Ursprung `(-146,8 | -124,4)`. Die Rasterhülle hat damit
67 × 33 Zellen und die Weltgrenzen `x −89,2…−35,6`, `z −41,2…−14,8`.
Die Hüllenmitte ist `(105,5 | 120,5)` im Raster bzw. `(−62,4 | −28,0)`.

- **Lückenloser Radius um diese Mitte:** Die nächste unbelegte Zelle ist
  `(103 | 125)`. Ihre nächste Ecke `(104 | 125)` liegt
  `√(1,5² + 4,5²) = 4,743` Blockkanten bzw. **3,795 Einheiten** entfernt.
- **Größte Reichweite in einer Richtung ab Feldmitte:** Die Ecke
  `(72 | 134)` der Zelle `(72 | 133)` liegt
  `√(33,5² + 13,5²) = 36,118` Blockkanten bzw. **28,894 Einheiten** entfernt.
  Diese Ausdehnung enthält Lücken und gilt nicht für jede Blickrichtung.
- **Flächenvergleich:** `√(1.158 / π) = 19,199` Blockkanten bzw.
  **15,359 Einheiten** wären der Radius eines flächengleichen Kreises.
  Das Feld selbst ist kein Kreis. Von der Mitte des Bree-Kerns ist der
  lückenlose Radius **5,215 Einheiten**; westwärts ist entlang der
  Messreihe deutlich mehr Feld vorhanden.

Die neue Laufzeit blendet 256er bis **16,0 Einheiten** Sichtabstand ein
(ab 13,6 zurück zum Radar; 16,65 horizontale Ladeweite). Der Schalter
bleibt standardmäßig aus und speichert die Wahl lokal. Außerhalb des
Bake-Felds, in Lücken und jenseits der Sichtweite bleibt Radar. Wo der
ursprüngliche Bake Radar oder Wasser bereits mitführt, enthält auch der
Fernboden diese Pixel. Der Feldrand und Wechsel zwischen Detailstufen
nutzen jeweils die vorhandene gröbere Ansicht als Übergang.

## Daten und lokale Bereitstellung

| Stufe | Blöcke | WebP-Dateien in Byte |
|---|---:|---:|
| 1024² | 49 | 11.462.066 |
| 512² | 1.109 | 27.049.702 |
| 256² | 1.158 | 69.373.922 |

Der Offline-Schritt filtert die ausgelieferten 1024er-/512er-Bakes per
Flächenmittelung (BOX) und speichert das Ergebnis verlustfrei. Kern und
Ring einschließlich `meta.json` sind laut `sha-v6-vorher.txt` und
`sha-v7-nachher.txt` bytegleich. Die Auslieferung ging über `build_welt.py
--nur-boden`, mit v6-Sicherungen unter `boden/r1-v6/` und `boden/r1-512-v6/`.
Der Guard prüft zusätzlich die SHA-256-Herkunft der 256er vor der Übernahme.
HTTP-Stichproben: `r1/120_122.webp` (132.824 B), `r1-512/118_125.webp`
(21.048 B) und `r1-256/118_125.webp` (65.466 B), jeweils 200, image/webp
und bytegleich mit der lokalen Datei. Der Prozess auf 8840 (PID 2875)
blieb in Betrieb. Kein Commit und keine Veröffentlichung.

## Browser-Messung am selben Standort

Playwright/Chromium mit ANGLE/Metal, 1.440 × 835 Pixel WebGL-Bild. Für die
Abstandsreihe war der Boden ohne Gebäude, Bäume, Requisiten und Schatten
sichtbar. Innerhalb des 200 × 240 Pixel großen Streifens um den projizierten
Messpunkt wurde pro Pixel der mittlere absolute Unterschied der drei
RGB-Kanäle bestimmt, wie bei `~/.cache/llb-boden-grenze/`. Der Messwert
ist auf der Skala 0–255. Eine zweite Radaraufnahme kontrolliert, ob die
Ansicht nach dem Umschalten noch sichtbar nachlädt.

| Abstand Auge–Messpunkt | v6 ΔRGB im Streifen | v7 ΔRGB im Streifen |
|---:|---:|---:|
| 1,5 | 20,66 | 20,54 |
| 3 | 12,72 | 17,97 |
| 4,6 | 0,29 | 16,81 |
| 6 | 0,11 | 15,87 |
| 8 | 0,00 | 14,53 |
| 10 | 0,00 | 13,22 |
| 14 | 0,00 | 8,36 |
| 15 | 0,00 | 4,87 |
| 16 | 0,00 | 1,94 |
| 17 | 0,00 | 0,33 |

Der breite Streifen enthält näher liegenden Vordergrund. In seinen mittleren
fünf Spalten sinkt v7 von **10,51** bei 14 auf **4,03** bei 15 und **0,004**
bei 16 Einheiten; bei 17 ist dort kein Unterschied mehr messbar.
In v6 waren die vollständigen Bilder bei 8 und 10 pixelgleich; der geringe
Wert bei 6 lag bei einem Radar-Rauschmaximum von 1 ΔRGB außerhalb der Mitte.
Die Adlerflug-Ansicht über Bree mit Objekten und Schatten ergibt **6,95 ΔRGB**
im Streifen und **5,33** über das ganze Bild.

### Übergänge, Speicher und Flug

- Die größte zusätzliche Änderung zwischen zwei benachbarten Spalten direkt
  am Übergang betrug **0,011 ΔRGB** an 1024→512, **0,000** an 1024→256,
  **0,006** an 512→256 und **0,000** am Feldrand. Referenz war an den
  Stufengrenzen derselbe Fernboden ohne Detailstufe, am Feldrand Radar.
  Diese Messung beschreibt die vier geprüften Ausschnitte.
- Der Viewer reservierte **591,35 MiB** einschließlich aller Mips, Masken
  und leeren Platzhalter. Beim ersten vollständigen Bodenbild waren **425,35
  MiB** mit Texturen belegt; der höchste Stichprobenwert der Abstandsreihe
  war **438,02 MiB**. Beim Rückzug sank die Belegung von **394,35 auf 54,69
  MiB** (898 → 164 geladene Texturen). Außerhalb des gesamten Felds wurden
  die drei Arrays gelöscht. Auch Ausschalten gibt sie frei.
- Erstes vollständiges Bodenbild nach Einschalten: **v6 3,05 bis 5,45 s**,
  **v7 9,29 bis 19,59 s** in den gemessenen Läufen. Für v7 waren dabei 847
  Texturen vollständig geladen und eingeblendet. Das ist die Ladezeit an der
  ersten Messposition, keine Gesamtdownloadzeit aller Bakes.
- Fünf-Sekunden-Flug mit Objekten und Schatten, nach zwei Aufwärmflügen:
  **v7 18,9 ms p95** im ersten vollständigen Vergleich, **35,3 ms** in der
  Wiederholung; **v6 18,6 bzw. 33,3 ms**. Beide Versionen erreichten in der
  Spitze 154 Objekt- und 254 kombinierte Gelände-/Objekt-Draws.
  Der Ausgangsauftrag nannte 18,5 ms und 267 Draws aus einer älteren
  Messung. Die Zahl der Geländeflächen mit Materialboden stieg von 33 auf 62
  (Teilmenge der Gelände-Draws, keine zusätzlichen Draws).
- **Das 19-ms-Ziel ist nicht reproduzierbar erfüllt.** Auch mit gefüllten
  Caches lagen beide Fassungen in der Wiederholung darüber, und beim
  Nachladen lagen die beiden v7-Aufwärmflüge bei **64,8 / 36,8 ms p95** bzw.
  **116,7 / 33,7 ms**. Der vollständige Atlas-Test war ebenfalls nicht
  durchgängig grün: Ein Lauf scheiterte am Objektflug ohne Materialboden
  (50,1 ms); in der Wiederholung lag dieser Flug bei 18,7 ms, dafür scheiterten
  der Schattenflug ohne Materialboden (46,1 ms) und die Albedo-Prüfung
  (zwei noch nicht geladene Ebenen bei der Stichprobe). Die Bodenprüfungen
  außer der Framezeit waren in beiden fokussierten v7-Läufen grün.
- Der v7-Browserlauf meldete keine WebGL- oder unerwarteten Konsolenfehler.
  Der Schalter blieb über Reloads an bzw. aus; ausgeschaltet wurden keine
  neuen Bodenbilder angefordert.
- `verification-256.txt`: Offline wurden alle **1.158/1.158** WebPs
  dekodiert und pixelgenau gegen den flächengefilterten, per SHA-256
  verifizierten ursprünglichen Bake verglichen.

## Bilder und Rohdaten

Verzeichnis `~/.cache/llb-boden-back/gebiet/atlas-live-weit/`:

- `abstand-{1.5,3,6,10,14}-{mit,ohne}.png`, dazu dieselben v6-Ansichten
  mit dem Präfix `v6-`.
- `bree-adlerflug-{mit,ohne}.png`.
- `naht-{1024-512,1024-256,512-256,feldrand}-{mit,referenz}.png`.
- `messung-v6.json`, `messung-v7.json`, `check-v6-final.log`,
  `check-v7-final.log` und `check-regression-final.log`. Der erste
  bestandene v7-Flug steht in `check-v7.log`.
*** End Patch
