# Materialboden v7: Lastdiagnose und Abnahme

## Messaufbau

Der Nutzer-Tab wurde durch die Messung weder geschlossen noch umgeschaltet.
Der Test lief getrennt in Playwright/Chromium mit ANGLE/Metal auf Port 8840.
v6 bekam die gesicherten `welt.js` und `meta.json` nur über Playwright-Routing;
der lokale Server blieb auf v7. Jeder Block benutzte dieselbe Fünf-Sekunden-Strecke
über Bree, dieselbe Kamera, Objekte und Schatten sowie eingeschalteten
Materialboden. Je Version zwei Vorläufe, danach drei Messflüge.

`hostlast.py` protokolliert epochensekundengenau und mit UTC-Zeitstempel
je rund 0,8–0,9 Sekunden: die Gesamt-CPU aus Mach-CPU-Ticks, Prozess-CPU aus
CPU-Zeit-Differenzen, Spotlight und Chrome getrennt, sowie den
GPU-Gerätewert aus `IOAccelerator/PerformanceStatistics`. Die Host-CPU
ist über alle Kerne normiert. Die Prozess-CPU ist je Kern normiert
(100 % = ein voll genutzter Kern). GPU ist der Gerätegesamtwert; eine
GPU-Aufteilung pro Tab liefert der Messweg nicht. Die Chrome-Renderer
enthalten alle Renderer des Nutzer-Chrome; vor dem Test trug Prozess
3167 fast den ganzen Renderer-Anteil. Eine eindeutige PID-Zuordnung
zum Evendim-Tab ist aus der Prozessliste allein nicht möglich.

`fluglast-auswertung.py` ordnet die Host-Zeilen anhand der Zeitstempel den
tatsächlichen Flugfenstern zu. Streuung ist die Stichproben-
Standardabweichung der drei Flug-p95-Werte, nicht die Streuung von
Einzelframes.

## Lastreihe A

Vor dem Start des Testbrowsers lag mit offenem Nutzer-Chrome im Median
**58,35 % CPU / 61 % GPU** an. Chrome-Renderer belegten **29,1 % eines
Kerns**, Chrome-GPU-Prozess **13,75 %**, Spotlight **0 %** im Median.
Mit noch laufendem Nutzer-Chrome hatten die zwei v6-Vorläufe
**163,8 bzw. 133,6 ms p95** bei **80,8 bzw. 68,5 % Host-CPU** und
**74 bzw. 70 % GPU**. Der Nutzer schloss Chrome vor dem ersten für
die Dreierserie zählenden Flug. Deshalb existiert keine vollständige
v7/v6-Dreierserie mit offenem Nutzertab.

Nach dem Schließen des Nutzer-Chrome waren andere Prozesse noch aktiv.
Die drei v7-Flüge brauchten **32,3 / 17,6 / 17,6 ms p95** bei
**65,3 / 57,0 / 48,4 % Host-CPU** und **77 / 76 / 75 % GPU**
(Mediane je Flug). Andere Prozesse als Testbrowser, Nutzer-Chrome
und Spotlight belegten dabei **269,7 / 206,2 / 218,8 % eines Kerns**
im Median. Der 32,3-ms-Flug hatte 19 Frames über 25 ms; nur vier davon
hatten zu diesem Zeitpunkt offene Boden-Uploads. Die 17,6-ms-Flüge
enthielten ebenfalls Boden-Nachladen (66 / 58 Frames mit offener Arbeit).
Der starke Ausschlag fällt damit eher mit zusätzlicher CPU-Last
zusammen als mit einem höheren GPU-Gerätewert oder erst einsetzendem
Boden-Nachladen. Der frühere 35,3-ms-Flug hatte noch kein Lastprotokoll;
eine rückwirkende einzelne Zuordnung ist nicht möglich.

Die drei v6-Flüge derselben Reihe lagen nach dem Schließen des Nutzertabs
bei **104,3 / 83,0 / 48,4 ms p95**. Die beiden Fassungen liefen
nacheinander, daher sind diese Lastwerte kein fairer direkter
Versionsvergleich. Spotlight erreichte in einzelnen Phasen nach dem
Schließen bis **35,4 % eines Kerns**; den größten CPU-Anteil stellten
jedoch andere Python-/Exportprozesse.

## Reihe B: ohne Nutzer-Chrome

Vor dem Start des Testbrowsers lagen im Median **34,65 % Host-CPU**
und **2 % GPU** an (Spanne GPU 0–3 %). Nutzer-Chrome Renderer und
GPU-Prozess: **0**. Spotlight: Median **0**, Maximalwert **3,6 % eines
Kerns**. Andere CPU-Prozesse liefen weiterhin, unten in den
Host-Werten pro Flug sichtbar. Die Ausgangslast war damit wesentlich
niedriger, aber nicht null.

| Version | Drei Flug-p95 (ms) | Median | Standardabweichung | Größter Flug-p95 | Längster Einzelframe |
|---|---|---:|---:|---:|---:|
| v6, Reihe A | 104,3 / 83,0 / 48,4 | 83,0 | 28,21 | 104,3 | 232,4 |
| v7, Reihe A | 32,3 / 17,6 / 17,6 | 17,6 | 8,49 | 32,3 | 83,4 |
| v6, Reihe B | 17,7 / 17,7 / 17,7 | 17,7 | 0,00 | 17,7 | 83,3 |
| v7, Reihe B | 17,5 / 17,6 / 17,6 | 17,6 | 0,06 | 17,6 | 33,3 |

Die drei v7-Flüge der Reihe B hatten **49,4 / 46,8 / 45,4 % Host-CPU**
und **73,5 / 75,0 / 76,0 % Geräte-GPU** (Mediane je Flug). v6:
**52,9 / 49,9 / 62,7 % CPU**, **74 / 74 / 78 % GPU**. Je Flug
zeichneten beide Fassungen in der Spitze **254** Gelände-/Objekt-Draws,
davon waren **33 (v6) bzw. 62 (v7)** Geländeflächen mit Materialboden.
v7 hatte je 51–57 Frames mit offenem Boden-Nachladen und 102
Freigaben pro Flug, v6 86–103 Frames mit offenen Anforderungen und
49 Freigaben. Der v7-Mehraufwand bei Freigaben war messbar, aber kein
Anzeichen für eine bleibende p95-Regression: alle sechs Flüge blieben
unter 19 ms. Bei noch kalten Objekt-/Boden-Caches lagen bereits die
ersten Vorläufe beider Fassungen darüber (v6 65,8 ms, v7 66,7 ms).

## Einordnung von Albedo und Schatten

Referenz: `../atlas-live/check-welt-final.log` (letzter vollständig grüner
Lauf vor der neuen Sichtweite). Die dort und in der Wiederholung geprüften
Viewer-Funktionen zum Laden der Albedos (`ensureObjekteTexture`,
`pumpObjekteTextures`, `uploadObjekteTexture`, `renderObjekte`) und zum
Schattenpass (`renderShadowCascade`, `updateShadow`, `bindShadowUniforms`)
stimmen in v6 und v7 bytegenau überein. Die Prüfungen laufen bei
ausgeschaltetem Materialboden.

- **Albedo:** Soll laut Prüfname: alle referenzierten Ebenen außer der
  neutralen Ebene 0 sind hochgeladen. Die alte Prüfung wartete pauschal
  fünf Sekunden und akzeptierte danach bis zu eine fehlende Ebene.
  Referenz: 111 verwendet, 112 insgesamt bereit, **0 fehlend**.
  Auffälliger Lauf: 106 verwendet, 105 bereit, **2 fehlend**.
  Die beiden Zähler sind unterschiedliche Mengen; relevant ist der direkte
  Status jeder referenzierten Ebene. Die Prüfung wartet jetzt bis zu
  30 Sekunden auf **null fehlende Ebenen** und nennt am Timeout deren
  Ebenennummer und Ladezustand. Ein fehlgeschlagener Upload besteht damit
  den Test nicht.
- **Schatten:** Soll: **≤19 ms p95** mit Schatten und **≤2 ms Aufschlag**
  gegenüber ausgeschalteten Schatten. Referenz: **17,9 ms mit /
  18,1 ms ohne**. Auffälliger Lauf: **46,1 ms mit / 83,9 ms ohne**.
  Verletzt war die absolute Grenze, nicht der Aufschlag. Beide Varianten
  waren dabei deutlich langsamer als die Referenz. Grenzwert und
  Schatten-Code bleiben unverändert.

Die nachfolgende instrumentierte Vollrunde bestätigte Albedo bei beiden:
v7 **111 verwendet / 112 bereit / 0 fehlend**, v6 **104 / 105 / 0**.
Beim Schattenflug waren v7 **34,3 ms mit / 49,0 ms ohne** und v6
**47,5 ms mit / 115,5 ms ohne**. Dabei lag die Host-CPU bei v7 im
Median bei **64,2 % mit / 69,9 % ohne**, bei v6 bei **61,9 % mit /
58,9 % ohne**; der Nutzer-Chrome war geschlossen. Der System-GPU-Wert
lag in diesen Laufsegmenten bei 70,5–76 %. Die Budgetfehler traten
somit auch mit dem unveränderten v6-Viewer und unabhängig vom
Materialboden auf.

Die Bildaufnahme im ersten v6-Kontrolllauf fiel außerdem in eine andere
Testvorbereitung: 31 Draws und 394 Instanzen im ersten Schattenpass.
Das Bildpaar bodennah war dort ohne sichtbaren Schattenunterschied.
v7 zeigte im selben Testausschnitt **53.760 um mindestens drei
Helligkeitsstufen dunklere Pixel** (gegenüber 5.342 helleren); beim
Abstand 8 waren es **65.375** dunklere und 207 hellere Pixel.
Gemessen in `regression-last-v7/bree-schatten-{bodennah,abstand8}-{mit,ohne}.png`
unterhalb der Kopfzeile. Für die Abnahmerunde startet auch der
v6-Kontrolllauf vor dem Schattentest neu, mit denselben Objekt-Schaltern.
Das Schattenbild wartet auf nahes Radar, sichtbare Objekte und einen
nach Kamerawechsel wirklich ausgeführten Tiefenpass. Flugbudgets
werden mit drei ausgewiesenen Läufen und deren Median geprüft;
die Grenzwerte bleiben **19 ms / 2 ms**.
*** End Patch
