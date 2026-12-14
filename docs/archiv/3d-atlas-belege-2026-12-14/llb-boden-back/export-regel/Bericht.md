# Belegte Auswahlregel: Umsetzung, Pool und Abnahme

## Abschluss der dateibasierten Abnahme: Kandidat 8843

Dieser Abschnitt ist der maßgebliche Abschluss zur Fortsetzung. Die älteren
Abschnitte darunter dokumentieren auch die schmalere Fassung auf 8841 und sind
kein vollständiger Abnahmebericht des Klassenkandidaten. Bei dieser Fortsetzung
wurden **kein Build und keine Browser-/Playwright-Messung** gestartet. Alle
folgenden Laufzeitwerte stammen aus bereits vorhandenen Messungen.

### Preis der Klassenfreischaltung

Quelle: `restpaare.json`, nur vorhandene Pakete, frischer Browser je Ort und
Stand, kein Neubau. Vollständig geladen heißt: alle Lade-Warteschlangen
(Terrain, Blöcke, Meshes, Stufen, Texturen) leer, Zahlen fünf Sekunden stabil.
Die Gebäudezahlen der gepaarten Bilder stimmen in allen drei Orten überein
(Wald 2/5/7, Bree-Stadt 439/486/265, Teich 68/131/343), die Paare sind also
vergleichbar. GPU bezeichnet den vom Viewer gezählten **Objektspeicher in
MiB** (Texturen + Meshes), keine GPU-Zeit; Terrain ist nicht enthalten.

| Kamera | Abstand | Draws | Dreiecke | Objekt-GPU MiB | Faktor Dr/Tri/GPU |
|---|---:|---:|---:|---:|---|
| Wald | 1,5 | 77 → 108 | 187.830 → 376.782 | 326,5 → 549,7 | 1,40 / **2,01** / 1,68 |
| Wald | 3 | 89 → 120 | 208.206 → 396.709 | 328,4 → 553,9 | 1,35 / 1,91 / 1,69 |
| Wald | 8 | 139 → 165 | 227.900 → 294.290 | 333,1 → 562,1 | 1,19 / 1,29 / 1,69 |
| Bree-Stadt | 1,5 | 240 → 320 | 1.311.137 → 1.390.435 | 332,8 → 553,5 | 1,33 / 1,06 / 1,66 |
| Bree-Stadt | 3 | 281 → 377 | 1.353.442 → 1.449.239 | 342,3 → 566,0 | 1,34 / 1,07 / 1,65 |
| Bree-Stadt | 8 | 259 → 307 | 1.362.453 → 1.486.233 | 348,7 → 574,2 | 1,19 / 1,09 / 1,65 |
| Bree-Teich | 1,5 | 71 → 103 | 198.548 → 229.649 | 314,9 → 523,1 | 1,45 / 1,16 / 1,66 |
| Bree-Teich | 3 | 120 → 171 | 523.655 → 564.432 | 320,5 → 531,7 | 1,43 / 1,08 / 1,66 |
| Bree-Teich | 8 | 206 → 267 | 1.131.010 → 1.192.463 | 337,6 → 555,5 | 1,30 / 1,05 / 1,65 |
| Isengard | 1,5 | 25 → 92 | 116.149 → 336.818 | 329,7 → 564,2 | **3,68** / **2,90** / 1,71 |
| Isengard | 3 | 33 → 100 | 169.338 → 356.271 | 330,5 → 566,9 | 3,03 / 2,10 / 1,72 |
| Isengard | 8 | 42 → 91 | 124.360 → 210.769 | 329,5 → 575,5 | 2,17 / 1,70 / 1,75 |

Die Isengard-Zeilen stammen aus dem früheren vollständigen Lauf
(`logs/probe-klassen.log`, alle drei Abstände ohne Abbruch).

**Bewertung.** Der schlimmste Dreiecksfall ist Isengard bei 1,5 mit 2,90×,
der schlimmste GPU-Fall 1,75×, die Draws steigen bis 3,68× (Isengard 1,5,
weil der Turm dort vollständig mit Fenstern, Treppe und Sockel in viele
eigene Zeichnungen zerfällt). Die 3×/2×-Grenzen sind bei Dreiecken und GPU
nicht überschritten, bei den Draws an einer Stelle schon. In Wald und
Bree-Stadt kostet die Klassenfreigabe 1,05–2,01× Dreiecke, überwiegend
1,65–1,69× GPU.

**Korrektur der früheren Teilmessung:** Der erste Lauf hatte am Teich bei
1,5 und 3 nur 55 bzw. 81 Gebäude im Bild und deshalb zu **niedrige**
Dreieckszahlen (117.600 / 293.234). Diese Werte waren eine Messtücke und sind
durch die vollständigen Paare oben ersetzt.

**Absturz:** Der erste Mehrkamera-Lauf endete nach Bree-Teich mit
`page.evaluate: Target crashed`. Ein einzelner belegter Renderer-Absturz,
**kein Beweis für GPU-Speichermangel als Ursache**. Im Wiederholungslauf
(frischer Browser je Ort, Ergebnisse je Distanz gesichert) liefen alle
18 Paare ohne Absturz durch; ein kleinerer Wiederholungsversuch war nicht
nötig. Die Klassenfreigabe ist damit technisch messbar, bleibt aber wegen
der Draw- und GPU-Kosten ein Kandidat, keine Auslieferung.

### Ferne Auen: Ergebnis des Klassenkandidaten

Quelle: `ferne-auen.json`, Gebiets-ID 1879442885, 232 Oberweltblöcke.
**51 der 103 vormals objektlosen Blöcke haben jetzt eine Datei; 52 nicht.**
Insgesamt steigt die Zahl der Blockdateien von 57 auf 108.
Enthalten sind **3.614 von 8.525 Client-Platzierungen (42,4 %)**,
vorher 1.094. 4.911 Client-IIDs bleiben außerhalb des Kandidaten.

| Exportklasse | Vorher | Kandidat 8843 |
|---|---:|---:|
| Gebäude | 190 | 190 |
| Baum | 133 | 133 |
| Pflanze | 526 | 526 |
| Türen und Tore | 82 | 82 |
| Requisiten | 131 | 131 |
| Sonstiges | 32 | 29 |
| Mauerwerk | 0 | 1.656 |
| Gebäudeteil | 0 | 865 |
| Wasser | 0 | 2 |
| **Gesamt** | **1.094** | **3.614** |

Der Client-Nenner enthält auch Helfer, gesperrte Platzierungen und ungeklärte
Objekte. Die 4.911 fehlenden IIDs sind daher nicht pauschal sichtbare,
fehlende Bausubstanz. Insbesondere sind die früher darunter genannten
„4.806 Restklasse und 85 Effekte“ **keine korrekte Aufschlüsselung der
fehlenden IIDs**, sondern Client-Gruppensummen.

**Sperrkörper:** Von 71 Client-Platzierungen mit Ausschlussflag in den
Fernen Auen ist keine im Klassenpool. Die vier dokumentierten
Orthanc-Sperrkörper fehlen dort ebenfalls. Damit können diese Platzierungen
nicht vom normalen Objektpfad gezeichnet werden.

**Bree-Stadt unverändert:** Die 27 Gebäude der fünf geprüften Stadtblöcke
haben in Kontrolle und Klassenpool dieselben IIDs, Mesh-DIDs, Positionen,
Quaternionen und Skalierungen. SHA256 des normalisierten Bestands in beiden:
`2a09730ca472dd5e505bbcc641f5fe2546598427ac3145c32bf4420be15aff60`.
Das belegt den unveränderten Gebäude-Export, keine pixelidentische Ansicht.

Bildbeleg des Klassenkandidaten:
`bilder/ferne-auen-klassen-4.png`. Vorhandene Messung dazu:
599 Instanzen, 110 Draws, 222.335 Dreiecke, 541,8 MiB Objekt-GPU;
davon 80 Mauerwerk- und 149 Gebäudeteil-Instanzen.

### Inventur und Zuordnung der Stände

19.195 Dateizeilen bedeuten **19.194 DIDs plus Kopfzeile**.
Die bisherige `export-regel/inventur.tsv` gehörte zur schmalen Fassung
(4.194 aufgenommene DIDs), nicht zum Klassenkandidaten mit 8.900 Meshes.
Der bereits gebaute Klassenlauf besitzt eine eigene `inventur.tsv`.
Sie wird ohne Neubau als aktuelle Inventur übernommen; die schmale
Inventur bleibt als `inventur-schmal.tsv` erhalten.
Bei gemischten Platzierungen einer DID bedeutet „ja“, dass mindestens eine
Platzierung aufgenommen ist, nicht dass sämtliche Platzierungen gezeichnet
werden. „Dreiecke“ bezeichnet die Mesh-Nahstufe pro Instanz.

**Abnahmestatus:** Die dateibasierten Punkte sind abgeschlossen.
Der Klassenkandidat bleibt ein nicht freigegebener Kandidat auf 8843.
Keine Umschaltung auf 8840. Für die fehlenden Laufzeitpaare ist das
ausdrückliche Browser-Startsignal erforderlich.

### Ansatzpunkt: die 52 weiterhin objektlosen Blöcke

Gesichert als `ferne-auen-luecke.tsv`: 52 Datenzeilen plus Kopfzeile,
je Block die DAT-ID, Region, X/Y, Viewer-Schreibweise und Client-Zahl je
Namensklasse. Die zusätzlichen `Gruppe:`-Spalten sind eine alternative
Aufschlüsselung derselben Zeilen und dürfen nicht zu den `Klasse:`-Spalten
addiert werden. Gezählt sind wie beim Nenner 8.525 platzierte Physics-Zeilen
mit `.entity`-Name, keine Generatorpunkte oder Lichter.

Die 52 Blöcke enthalten zusammen **288 Client-Platzierungen**,
alle in der Namensklasse Sonstiges; die beschreibenden Gruppen ergeben
5 Mauerwerk und 283 Sonstiges. **21 der 288** tragen ein Ausschlussflag.
Die übrigen sind damit nicht automatisch als sichtbar belegt.

Wichtig für die nächste Untersuchung: Von den insgesamt 4.911 fehlenden
Client-IIDs liegen nur 288 in diesen vollständig objektlosen Blöcken.
**Die anderen 4.623 fehlen innerhalb von Blöcken, die bereits eine
Objektdatei haben.** Die 52-Block-Liste allein erfasst also nur einen kleinen
Teil der verbleibenden Lücke.

Reproduktion ohne Build/Browser: `python3 -B sichere_ferne_auen_luecke.py`.
SHA256 der TSV:
`0f1af44b831c08ac90fd46588568967cc1428c6e7637f82a73597a7035b95d5f`.

---

Stand 13.12.2026, Arbeitsbaum `experiment/weltkarte`, HEAD `e769199`.
Nichts committet, nichts gepusht. Port 8840 blieb unverändert und läuft weiter.

Die Regel ist übernommen (`../entity-klassen/Bericht.md`): **Die gespeicherten
Render-Flags entscheiden, nicht der Name.** Der Namensfilter ist ersetzt; die
Klassen dokumentieren nur noch.

## 1. Was geändert wurde

| Datei | Änderung |
|---|---|
| `experimente/weltkarte/3d/build_objekte.py` | Namensfilter entfernt. Ausschluss über `Render_Draw=0`, `Render_NeverAddToScene=1`, `Render_IsDepthCarvingMask=1` aus Physik- und Platzierungssatz. Freigabe-Grenze: Wasserbeweis und im Bericht einzeln belegte Meshes. Zensus je Region/Klasse, Inventur je Mesh-DID, `inventur.tsv`. |
| `experimente/weltkarte/3d/welt/welt.js` | Klassen 6 `Mauerwerk` und 7 `Wasser` mit eigenen Schaltern (Standard an), Paketformat 9 → 10, Zählarray 6 → 8. |
| `experimente/weltkarte/3d/welt/welt.html` | zwei Schalter „Mauerwerk“ und „Wasser“. |
| `experimente/weltkarte/3d/build_welt.py` | Mauerwerk zieht die 256-px-Textursätze; `--nur-objekte` kopiert den Viewer mit; Boden-Wächter erst im Vollpfad (Objektpfad schreibt keinen Boden). |
| `experimente/weltkarte/3d/README.md` | Abschnitt Objektpipeline auf die neue Regel umgestellt. |

Kein `--mit-sonstiges` mehr: die Namensschranke existiert nicht mehr.

## 2. Der neue Pool

`~/.cache/llb-weltkarte-3d/objekte-flag-20261213`, ausgeliefert als
`~/.cache/llb-weltkarte-3d/welt-flag` (Port **8841**).

| Kennzahl | heute (8840) | neu (8841) | Delta |
|---|---:|---:|---:|
| Platzierungen | 224.353 | 235.714 | +11.361 (+5,1 %) |
| Meshes | 4.001 | 4.194 | +193 |
| Texturen | 1.322 | 1.374 | +52 |
| Dreiecke, Nahstufe, ganzes Gebiet | 220.899.184 | 231.688.777 | +10.789.593 (+4,9 %) |
| davon durch die neue Regel | – | +1.522.205 | +0,69 % |
| Mauerwerk | – | 1.411 | +1.411 |
| Wasser | – | 3.468 | +3.468 |

Die übrigen +9,3 Mio. Dreiecke sind **nicht** die Regel, sondern der
Klassifikationsstand, der schon vorher im Repo lag (neue Baum-Namensstämme,
u. a. `treewall`) und der in 8840 noch fehlt. Gegenprobe mit dem **alten Code,
nur Namensfilter** (`~/.cache/llb-weltkarte-3d/objekte-namen-kontrolle-20261213`,
Port **8842**):

| Klasse | Kontrolle (Namensfilter, heutiger Code) | neue Regel | Delta |
|---|---:|---:|---:|
| Gebäude | 49.130 | 48.351 | −779 |
| Baum | 44.872 | 44.869 | −3 |
| Pflanze | 79.684 | 79.684 | 0 |
| Requisiten | 34.989 | 34.989 | 0 |
| Türen und Tore | 14.003 | 13.946 | −57 |
| Sonstiges | 10.524 | 8.996 | −1.528 |
| Mauerwerk | – | 1.411 | +1.411 |
| Wasser | – | 3.468 | +3.468 |
| **Summe** | **233.202** | **235.714** | **+2.512 (+1,1 %)** |

Die Regel nimmt also auch **2.367** Platzierungen weg, die der Namensfilter
durchgelassen hatte — Häuser, Türen und Sonstiges, die der Client selbst mit
`Render_Draw=0` abschaltet. Das ist gewollt.

### Je Region (neue Regel, Platzierungen mit Geometrie)

| Region | Gebäude | Baum | Pflanze | Mauerwerk | Wasser | Sonstiges | Summe |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 10.272 | 16.113 | 20.738 | 1.228 | 417 | 1.843 | 58.038 |
| 2 | 9.944 | 10.524 | 22.644 | 178 | 883 | 2.493 | 55.409 |
| 3 | 12.360 | 6.342 | 17.834 | 3 | 801 | 1.232 | 56.340 |
| 4 | 8.906 | 4.877 | 13.094 | 2 | 519 | 1.737 | 39.617 |
| 5 | 5.349 | 5.364 | 4.038 | 0 | 678 | 1.563 | 20.369 |
| 6 | 644 | 433 | 251 | 0 | 100 | 62 | 1.684 |
| 14 | 876 | 1.216 | 1.085 | 0 | 70 | 66 | 4.257 |

Dreiecke je Region und Klasse stehen in `bericht.md` des Builds.

## 3. Die Grenze der belegten Regel

Von 1.527.340 Kandidaten nach der Flag-Regel bleiben **1.291.626 als
„ungeklärt“ draußen** (960.494 nach Abzug der Türen/Freigaben im Klassenlauf,
1,1 Mrd. Dreiecke der ersten Draw-1-Gruppe). Aufgeschlüsselt:

| Gruppe | Platzierungen | Dreiecke | Meshes |
|---|---:|---:|---:|
| Effekt (`fx_`) | 26.364 | 1.177.064 | 87 |
| Gebäudeteil | 211.910 | 134.640.029 | 3.169 |
| Mauerwerk | 119.222 | 129.944.661 | 1.562 |
| Sonstiges | 934.130 | 1.114.271.237 | 10.053 |

**Klassenlauf als Gegenprobe (nicht ausgeliefert):**
`~/.cache/llb-weltkarte-3d/objekte-regel-20261213` → `welt-regel` (Port 8843).
Er schaltet Mauerwerk und Gebäudeteile als Klasse frei: 566.846 Platzierungen,
496,3 Mio. Dreiecke, 8.900 Meshes, 547 MB Meshes + 130 MB Texturen.
Gemessen: Textur-Arrays 514 MiB statt 305 MiB (+68 %), Orthanc bei 1,5 Einheiten
2,9× Dreiecke, Bree-Stadt +7 % Dreiecke, und **ein Renderer-Absturz** an einer
Bree-Kamera im Messlauf. Deshalb bleibt die ausgelieferte Grenze beim einzelnen
belegten Mesh; der Klassenlauf ist als Messbeleg abgelegt.

## 4. Abnahme an vier Stellen (Bild und Zahlen, gepaart)

Kameras in `probe_regel.js`, Bilder in `bilder/`. „heute“ = 8840,
„Kontrolle“ = 8842 (Namensfilter, gleicher Code), „neu“ = 8841.

### Isengard, Region 2, Block 71,98 (Orthanc)

| Abstand | heute Inst/Draws/Dreiecke | Kontrolle | neu | neu vs Kontrolle |
|---|---|---|---|---|
| 1,5 | 54 / 21 / 114.837 | 58 / 25 / 116.149 | 161 / 52 / 216.305 | 1,86× Dreiecke |
| 3 | 92 / 29 / 168.026 | 96 / 33 / 169.338 | 172 / 67 / 269.256 | 1,59× |
| 8 | 123 / 37 / 112.782 | 130 / 42 / 124.360 | 201 / 75 / 192.501 | 1,55× |

- **Orthanc-Teile da?** Ja. Block 71,98: 15 → 42 Zeilen. Fenster a–e, Treppe,
  Dachboden, Sockelfinnen a–d, Mittelteil, Oberteil, Balkon und die vier
  Spitzen stehen als eigene Zeilen im Paket (IID-Prüfung in
  `vergleich-pools.json`, alle `true`).
- **Ringmauer-Platzierungen sichtbar?** Ja. Fenster X 68–74, Y 95–101:
  10 → 37 Platzierungen; die Meshes `06004E5A`, `06004E62/63`, `0600737F–87`,
  `060073A4/A5` sind dabei (genau die 24, die der Namensfilter warf).
- **Sperrkörper nicht sichtbar?** Richtig. Alle vier `sc_impassable_platform`
  (IID …0002/0003/0008/000E) sind wegen `Physik Render_Draw=0` nicht im Pool;
  Prüfung `sperrkoerper_ausgeschlossen` = alle `true`.
- Bild: `bilder/nachher-isengard-3.png` gegen `vorher-isengard-3.png` — der
  Turm ist vollständig, die Ringmauer steht; die frühere „zersplitterte“
  Textur der Ringtürme ist der Cutout-Reparatur geschuldet, die schon im Repo
  lag.

### Bree, Region 1, Block 120,120 (Teich 06001394, Pegel 389,76)

| Abstand | heute | Kontrolle | neu |
|---|---|---|---|
| 1,5 | 480 / 65 / 191.652 | 488 / 71 / 198.548 | 491 / 73 / 202.292 |
| 3 | 947 / 97 / 498.159 | 987 / 120 / 523.655 | 1.003 / 126 / 528.941 |
| 8 | 2.131 / 169 / 850.375 | 2.390 / 206 / 1.131.010 | 2.405 / 212 / 1.135.244 |

Die Fläche ist da: `bilder/nachher-bree-teich-1.5.png` zeigt sie als
ebene Fläche auf dem Teichgrund, Klasse „Wasser“, 1.352 Dreiecke, 154
Platzierungen im Gebiet. **Sie ist weiß**, weil das Basismaterial
`3100053C` kein Albedo hat und der Wasser-Shader (Appearance `200011B3` →
`2B0000A8`) bewusst nicht angewandt wird — „nur die Fläche mit ihrer
Materialfarbe“ ist dieser Schritt; Wasser-Look, Wellen und Farbe bleiben der
eigene nächste Schritt. Vorher war die Fläche im Paket, aber als Klasse 3
ohne sichtbare Schicht — deshalb nie gezeichnet.

### Wald/Vegetation (Region 2, Düsterwald-Kamera)

| Abstand | heute | Kontrolle | neu |
|---|---|---|---|
| 1,5 | 433 / 65 / 145.662 | 494 / 77 / 187.830 | 499 / 78 / 188.790 |
| 3 | 494 / 75 / 167.601 | 559 / 89 / 208.206 | 564 / 90 / 209.166 |
| 8 | 741 / 111 / 212.870 | 864 / 139 / 227.900 | 873 / 140 / 229.628 |

Keine Flut: +0,5–0,8 % Dreiecke gegen die Kontrolle; die Zunahme gegen „heute“
ist der Baum-Klassifikation geschuldet, nicht der Regel. Bild:
`bilder/nachher-wald-3.png`.

### Bree-Stadt (Kontrolle der Häuser)

| Abstand | heute | Kontrolle | neu |
|---|---|---|---|
| 1,5 | 1.951 / 211 / 1.248.773 | 2.007 / 231 / 1.262.621 | 2.027 / 239 / 1.267.111 |
| 3 | 2.872 / 248 / 1.261.390 | 2.982 / 282 / 1.337.220 | 3.004 / 291 / 1.341.726 |
| 8 | 2.986 / 214 / 595.887 | 3.441 / 259 / 1.362.453 | 3.453 / 263 / 1.372.473 |

**Häuser unverändert:** die 27 Gebäude-IIDs der fünf Stadtblöcke sind in
beiden Paketen identisch (`bree_haeuser_gleich=true`, `vergleich-pools.json`);
Zuwachs nur Wasser (2 kleine Flächen) und Bäume. Die Verdopplung bei Abstand 8
gegen „heute“ kommt aus den Baum-Namensstämmen (Kontrolle zeigt denselben
Wert), nicht aus dieser Änderung. Bild: `bilder/nachher-bree-stadt-3.png` gegen
`vorher-bree-stadt-3.png`.

GPU (Objektspeicher Texturen + Meshes, gleiche Kamera): Bree-Stadt 3 → 340,9 MiB
(Kontrolle) / 344,5 MiB (neu); Isengard 8 → 329,5 / 334,0 MiB. Der Zuwachs ist
der kleinere Textursatz, nicht die Geometrie.

## 5. Fünfter Prüfpunkt: Ferne Auen (areaId 1879442885)

Auswertung `ferne_auen.py` gegen die Client-Records derselben 232 Oberweltblöcke
(`ferne-auen.json`):

| Kennzahl | vorher (Kontrolle) | neu (8841) | Client |
|---|---:|---:|---:|
| Blöcke mit Objektdatei (von 232) | 57 | 108 | – |
| Blöcke mit Client-Objekten ohne Datei | **103** | **52** | 160 |
| Platzierungen im Gebiet | 1.094 | 3.614 | 8.525 |
| fehlende Client-IIDs | 7.431 | 4.911 | – |
| Mauerwerk | 0 | 1.656 | 1.683 |
| Gebäudeteile | 0 | 865 | 889 |
| Wasser | 0 | 2 | 2 |
| Gebäude / Baum / Pflanze / Türen / Requisiten | 190/133/526/82/131 | gleich | 190/133/526/82/131 |
| Sonstiges | 32 | 29 | 4.806 |

- **(1) Die 103 Blöcke:** 51 davon haben jetzt eine Objektdatei (103 → 52 ohne
  Datei). Die übrigen 52 enthalten nur noch ungeklärte Restobjekte.
- **(2) Platzierungen:** 3.614 von 8.525; offen bleiben 4.911, davon 4.806
  Restklasse und 85 Effekte.
- **(3) Sperrkörper:** 71 Client-Zeilen im Gebiet tragen ein Ausschlussflag
  (`sc_wall_invisible_30x20x10`, `sc_occlude_40x30x2` — unsichtbare
  Kollisionswände). **0 von 71** sind im Paket.
- Bild: `bilder/ferne-auen-klassen-4.png` (Klassenlauf) und
  `bilder/ferne-auen-neu-4.png` (ausgelieferter Stand), Kamera Bâr Faroth.

**Antwort auf die Frage dahinter:** Ja, der Export liefert grundsätzlich zu
wenig — aber die Ursache ist die Freigabe-Grenze, nicht der Namensfilter allein.
Der Klassenlauf schließt die Lücke fast vollständig (1.656/1.683 Mauerwerk,
865/889 Gebäudeteile, 51 der 103 Blöcke) und ist an der GPU gescheitert
(514 MiB Texturen, Renderer-Absturz). Die ausgelieferte Fassung holt in Ferne
Auen nur die einzeln belegten Meshes und das Wasser. **Um die Klassen zu
liefern, braucht es zuerst einen Last-/LOD-Schritt (Texturbudget, Blockgröße,
Mesh-Streaming); die Filterfrage ist beantwortet.**

## 6. Inventur (`inventur.tsv`)

19.194 Mesh-DIDs, Spalten `DID · Name · Klasse · Aufgenommen · Grund ·
Platzierungen · Dreiecke`, erzeugt vom Build selbst (Nebenbericht). Summen:
4.194 aufgenommen, 249 nur auf gesperrten Platzierungen (Grund `Flag`),
82 Effekt, 14.672 unbekannt.

Gegenprobe zur Entity-Untersuchung:

| Zählung | Platzierungen | Mesh-DIDs |
|---|---:|---:|
| Untersuchung, zusätzliche Kandidaten | 1.283.531 | 14.940 |
| davon heute gezeichnet | 224.353 | 4.001 |
| dieser Bau, Kandidaten der Flag-Regel | 1.527.340 | 18.945 |
| davon zusätzlich (nicht im Namensbestand) | 1.296.505 | – |
| davon zusätzlich mit Farb-/Wasserpass | 1.257.875 | – |
| dieser Bau, gezeichnet | 235.714 | 4.194 |

Die Abweichung zur Untersuchung liegt unter 2 % und kommt aus deren engerer
Bedingung (geprüfter `Draw 1`-Header an 203 dekodierten Meshes).

## 7. Sicherung, Hashes, Rücknahme

Gesichert unter `vorher/`: `build_objekte.py`, `manifest.json` des
Auslieferungspools, `pool-index.json`, `welt-meta.json`, sieben Blockdateien
der Abnahmestellen.

```
b87a1986375b89337864ec0691ba4734e44887f1dfa229a72d44a24b334d9539  vorher/build_objekte.py
434c1a9473995866d41825747420a915f015f57b9a259b3bdaf940e7edea8909  build_objekte.py (neu)
78d329971d4dca77a0c00666e35c7ab00673e3827d9e829608e88c3f5f1dda2c  build_welt.py
2ce7e66171d99271b05fb913637852441c031c13d22b485c52ffdd5106baf61a  welt/welt.js
34bb9f6ab4565f818f288023ef42d0df7dde28ec64098e9b03734383a7d2118f  welt/welt.html
ebdd2189f4162966a89561e6574150bad3a37ff22142823fbc34d56bb7028cd9  heute pool.json
36dfa25015e9ae71d0f68b50fef03e794b479a6401312e4d76fdc96e2b436b94  neu pool.json
014c8a55dd713590b70b9d779d3c059f42b3b925844f1b4c094e2ab0b32afdb8  neu index.json
```

Rücknahme: `welt-flag` löschen (Port 8841 beenden) und in `welt` bleibt alles,
wie es war — 8840 wurde nie angefasst. `build_objekte.py` aus `vorher/`
zurückkopieren, `welt.js`/`welt.html`/`build_welt.py` auf HEAD-Stand; die drei
Änderungen sind oben vollständig beschrieben.

## 8. Grenzen

- Gemessen an vier Kameras und 202 Sekunden Standzeit; die Zahlen sind
  Standbilder eines streamenden Viewers, kein Dauerlastprofil.
- Der Klassenlauf ist ein Messbeleg, keine Auslieferung.
- Die Wasserfläche erscheint weiß; ein Wasser-Look ist ein eigener Schritt.
- Ferne Auen bleibt bei 4.911 fehlenden Client-IIDs; die Ursache ist benannt.
