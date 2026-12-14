# Live-Renderer für den Weltatlas — Konzept und Entscheidungsvorlage

Stand 12.12.2026. Arbeitsordner `lotro-log-book-weltkarte`, Zweig
`experiment/weltkarte`. Nichts committet, nichts veröffentlicht. Der Atlas auf
8840 und `welt.js`, `check_welt.js`, `build_welt.py`, `serve_welt.py` sind
unverändert.

> **Nachtrag 12.12.2026:** Der PoC zeichnet den Boden jetzt zusätzlich mit dem
> **echten Terrain-Shader des Clients** (Record `2B0009C7`, VS-Block 00 und
> PS-Block 01), portiert nach WebGL2. Die Aussage „Lighting is invented“
> weiter unten gilt nur noch für den Modus **Alt**. Herkunft, Port, Uniforms,
> Messung und offene Punkte stehen in [`shader/README.md`](shader/README.md).
> Bildbelege unter `~/.cache/llb-weltkarte-poc-live/shader/`.


Die Entscheidung ist gefallen: **kein Vorbacken**. Dieses Papier belegt, was der
Live-Weg heute kann, was er kostet, was ihm noch fehlt und welche drei Optionen
daraus folgen. Der Beweis läuft auf `127.0.0.1:8850`; die Bilder und Messwerte
liegen unter `~/.cache/llb-weltkarte-poc-live/`.

## 1. Was der PoC belegt

Drei Bree-Blöcke an ihrem echten Ort (Bree-Stadt 117/119, Acker 119/117, Wald
119/120), dieselbe Kamera für Live, Bake und Radar:

- **Live zeichnet den Boden aus den Client-Daten, ohne Bake.** Je Block:
  33×33-Höhen, 17-Byte-Schichten, uint16-Indexpuffer, eine A8-Maske je
  Materialschicht und das DXT3-Albedo mit der **echten Mip-Kette des Clients**
  als KTX. Die Schichten werden in `DepthIndex`-Reihenfolge mit
  `SRC_ALPHA/ONE_MINUS_SRC_ALPHA` übereinandergelegt; die Maske ist das Alpha.
- **S3TC ist im Testbrowser vorhanden** (`WEBGL_compressed_texture_s3tc`,
  ANGLE/Metal, Apple M3). Die KTX-Datei lädt ohne `generateMipmap`; die
  Client-Mips bis 4×4 sind vollständig. Der WebP-Fallback ist eingebaut, aber
  im Messlauf nicht benutzt.
- **Die UV-Formel trifft die Bake-Geometrie.** Straße, Kreuzung und Platz
  liegen im Live-Bild an derselben Stelle wie im Bake und im Radar. Die
  gemessene Formel (Planar: `U=u·(cosφ·Ost−sinφ·Nord)`,
  `V=v·(sinφ·Ost+cosφ·Nord)`; Achsen 1/2 mit der Client-Höhe) ist damit für
  die Planar-Schichten bestätigt. Achsenvorzeichen und Phase der vertikalen
  Schichten sind weiterhin offen.
- **Die Bauform ist bezahlbar.** 39 Zeichenaufrufe, 17.608 Dreiecke für die
  drei Blöcke. 60 fps bei 1,5 / 3 / 8 Einheiten Höhe (vsync); ohne
  Frame-Limiter 164–177 fps, p95 17,0–17,4 ms. Der Schattenwurf ist eine
  statische 1024²-Karte, kein per-Frame-Cascade.
- **Der Ladevorgang ist lokal kurz.** 61 Anfragen, 26,7 MB dekodiert, Paket
  nach 0,19 s bereit, erstes **vollständiges** Bild im selben Frame
  (0,18 s ab Seitenstart; beides Localhost). Über Netz kommt die
  Transferzeit dazu; progressives Laden könnte früher etwas zeigen, ist aber
  nicht implementiert.

### Vergleich Live | Bake | Radar

Die Bilder `~/.cache/llb-weltkarte-poc-live/bilder/vergleich-1-5.png`,
`vergleich-3.png`, `vergleich-8.png` zeigen dieselbe Kamera in drei Panels.
`vergleich-neutral-1-5.png` ist dieselbe Ansicht ohne Sonne: dann unterscheiden
sich Live und Bake nur noch in der Schärfe und in der Bake-Farbanpassung.

Der Bake ist kein reines Materialbild: v3/v4 ziehen die niedrige Farbfrequenz
des Radars heran. Deshalb wirkt er grüner und heller als das Client-Albedo.
Das ist kein Fehler des Live-Bildes, sondern der Preis der Bake-Kalibrierung.
Der **Weichzeichner** ist messbar: `unit_mip` im Bake wählt je nach
Materialskalierung 16 px (u=0,3), 32 px (u=0,15) oder 64 px (u=0,1). Live
zeigt an derselben Stelle die 1024/2048-Kette.

`pflaster-vergleich.png` ist die verlangte Nahaufnahme: links die Pflastersteine
mit Fugen und Gras, in der Mitte der 1024er Bake, rechts das 200-px-Radar.
`wald-vergleich.png` zeigt den Waldblock und damit die ehrliche Grenze: 29,9 %
der Fläche haben keine Materialdeckung; der Bake füllt sie mit Radar, Live
zeigt dort den Hintergrund.

## 2. Paket und Export

### Was je Block exportiert wird

| Block | Texturen | KTX (Mips) | WebP | Masken | Geometrie | Bake | Radar |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 117_119 Bree-Stadt | 7 | 12,00 MiB | 4,26 MiB | 448 KiB | 40 KiB | 94 KiB | 14 KiB |
| 119_117 Acker | 10 | 14,67 MiB | 6,17 MiB | 400 KiB | 40 KiB | 103 KiB | 11 KiB |
| 119_120 Wald | 7 | 14,67 MiB | 5,17 MiB | 160 KiB | 36 KiB | 842 KiB | 12 KiB |

Die Summe (42,43 MiB) zählt sechs geteilte Texturen dreimal. **Eindeutig** sind
15 Texturen mit 23,33 MiB KTX (9,33 MiB WebP), 33 Masken mit 0,98 MiB und
118 KiB Geometrie. Die Geometrie ist also billig; die Texturen tragen den
Preis.

### Format

- `bloecke/<by>_<bx>.json` — Schichttabelle (`m`, `mask`, `start`, `count`,
  `dreiecke`), Material- und Höhenverweis.
- `bloecke/<by>_<bx>.hoehe.bin` — 33×33 `uint16`, Speicherordnung von `0x8001`.
- `bloecke/<by>_<bx>.index.bin` — `uint16`-Dreiecksindizes, ein Puffer je Block.
- `masken/<DID>.bin` — A8, native 128/256/512, keine Skalierung.
- `texturen/<DID>.ktx` — DXT1/3/5 mit der Client-Mip-Kette bis 4×4.
- `texturen/<DID>.webp` — Fallback ohne S3TC, Qualität 90.
- `manifest.json` — Materialtabelle, Textur-/Maskenverzeichnis, Blockliste,
  Größenbericht.

Das Paket ist bewusst **kein** neues Weltformat: Höhen, Schichten, Masken und
Texturen bleiben in der Form, in der der Client sie liefert. Ein Konverter im
Browser ist nicht nötig (KTX und WebP sind Standard; die `.bin`-Dateien liest
`fetch` + `Uint16Array`).

### Regionale Größen (aus dem heutigen Bodenstand)

- Region 1: 128.772 Splatmasken, 2,27 GiB A8 (zlib ca. 534 MB), 1.014 von
  1.015 Materialien mit Albedo, 349,6 MB Mip-Kette.
- Ein Block braucht im PoC 10–13 Masken (0,16–0,45 MiB) und 7–10 Texturen.
  Eine Region kann **nicht** vollständig resident sein; Texturen müssen
  strömen. Die Masken sind mit zlib/PNG etwa 4× kleiner als roh; das ist ein
  billiger Gewinn für den Transport.

## 3. Streaming und Speicher

Der PoC lädt alle drei Blöcke und alle 15 Texturen. Für die Region gilt:

- **Geometrie** ist unkritisch: 40 KiB je Block, 33×33 Gitter, ein
  Indexpuffer. Der heutige Blockring kann bleiben.
- **Masken** sind je Block klein, aber regionweit 2,27 GiB roh. Sie werden mit
  dem Block geladen (zlib), als R8 hochgeladen und mit dem Block verworfen.
- **Texturen** sind der Engpass. 349,6 MB Mip-Kette für Region 1; ein
  Bree-Blick braucht nach der Objektmessung 25–38 Texturen. Der Cache sollte
  nach Material-DID schlüsseln, **niedrige Mips zuerst** laden (die halbe Kette
  ist ca. ein Drittel der Bytes) und eine Obergrenze haben (Vorschlag:
  128–256 MiB Desktop, 64–96 MiB mobil). Verdrängung nach LRU, Blockbesitz
  zählt mit.
- **Budget im PoC:** 25,8 MiB GPU für Live (KTX + Masken + Geometrie +
  Schattenkarte), 47,4 MiB inklusive Bake/Radar-Vergleich. Die Zahl ist aus den
  hochgeladenen Bytes berechnet; der Treiber meldet sie nicht.
- **Ohne S3TC (WebP-Fallback), gleicher Lauf:** 12,1 MB Transfer statt 26,7,
  aber **118,7 MiB** GPU statt 25,8 (RGBA mit Mips), erstes Bild 0,3–0,5 s
  statt 0,18 s, 59–60 fps. Der Fallback ist brauchbar, aber der Speicherbedarf
  ist 4,6× so hoch; für Mobilgeräte ist das die kritische Zahl.

Empfehlung: eine **Texturseite je Region** (DXT, feste Kachelgröße) statt
einzelner Texturen ist langfristig die saubere Form (Virtual Texturing). Für
den nächsten Schritt reicht ein DID-Cache mit Mip-Priorität; er ist einfacher
und misst zuerst den echten Bedarf.

## 4. Shader, Licht, Schatten

Der PoC zeichnet:

1. einen **Tiefen-Prepass** des 33×33-Gitters (damit Hügel einander verdecken),
2. je Materialschicht einen **Splat-Pass** mit Maske als Alpha,
3. Sonnenlicht als `N·L` mit Ambient 0,42,
4. optional eine **eine** 1024²-Schattenkarte der Geländehöhen (3×3-PCF,
   konstanter Tiefenversatz).

Die Schichten liegen koplanar. Ohne einen kleinen Polygon-Offset im Farbpass
gegen den Prepass entstehen Z-Fighting-Inseln; mit Offset bleibt nur an wenigen
Dreieckskanten ein Saum. Das ist ein Rendering-Detail, kein Datenfehler, und
muss in der Produktion sauber gelöst werden (z. B. Tiefenprepass mit
`gl_FragDepth`-Bias oder ein einziges Splat-Pass mit Gewichten).

**Offen:** Der Client-Shader ist nicht dekodiert. Lichtfarbe, Ambient,
Specular, Detail-/Normalmaps, Jahreszeiten und die genaue Mischung der
Schichten sind Annahmen. Die Beleuchtung rechnet im sRGB-Raum; lineares Licht
mit Gamma-Ausgabe ist ein eigener Schritt. Die Sonnenrichtung ist die im Atlas verwendete
Richtung, nicht aus dem Client gelesen. Die gebackene Lichtmaske (`0x8041`,
128×128) wird **nicht** genutzt; sie wäre ein billiger Zwischenschritt.

## 5. Wasser

Im PoC gibt es **keine Wasserfläche**. Belegt ist die Höhe der westlichen
Wasserfläche aus dem `0x8051`-Tail (376,4706116 Client-Einheiten, sechs Blöcke
im Radar). Für einen Live-Renderer heißt das:

- eine flache Wasseroberfläche auf dieser Höhe über der Geländesenke,
- eine Uferkante aus der Geländekontur,
- ein einfacher Fresnel-/Specular-Shader als erster Schritt.

Nicht belegt sind Wellen, Strömung, Spiegelung, Schaum und der Client-Wasser-
Shader. Das bleibt ein eigener Arbeitsblock; die Bree-Stadt-Blöcke zeigen kein
Wasser, deshalb fehlt es in den Vergleichsbildern.

## 6. Objekte: Bäume und Gebäude

Die Objekte werden **heute schon live** gezeichnet, nicht gebacken. Die Sorge
gilt also nicht dem Verfahren, sondern drei gemessenen Grenzen:

### 6.1 Texturdeckel

Der Atlas legt Gebäude in ein 256²-Array, Bäume/Pflanzen in ein 128²-Array.
Die Client-Albedos sind überwiegend 1024², einzelne 2048². Der Vergleich
`bilder/objekt-textur-export-vs-nativ.png` zeigt denselben Ausschnitt:

| Textur | Array heute | Client nativ | Kantenenergie (Laplacian) |
| --- | ---: | ---: | ---: |
| Haus `41133969` (Stein/Fachwerk/Schindel) | 256² | 1024×2048 | 38 → 2.639 |
| Baum `41008A48` (Blattwerk) | 128² | 1024² | 39 → 486 |

Das ist der sichtbare Unterschied: Mörtel, Holzmaserung und Blattränder sind
im 256/128-Array blockig. Im Nahbild (`beweis-uv/nah-128.png` gegen
`nah-256.png` aus dem Atlas) brachte 128→256 bereits 25,1 → 28,6
Kantenenergie. Nativ ist nochmals 4× (Haus) bzw. 8× (Blatt) feiner.

### 6.2 LOD-Ausdünnung

Regel im Atlas: eine Stufe gilt bis `d = detail · Bildhöhe / (0,8284 · 1 px)`;
ist selbst die gröbste Stufe unter einem Pixel, wird das Objekt ausgelassen.
Für die 1.675 Bree-Objekte mit Geometrie im 7×7-Feld, 1080 px:

| Abstand | sichtbar | ausgelassen | L0 | L1 | L2 | Dreiecke |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3,0 | 1.642 | 33 | 1.629 | 13 | 0 | 1,53 M |
| 6,1 | 1.354 | 321 (19 %) | 905 | 423 | 26 | 1,30 M |
| 8,0 | 1.317 | 358 (21 %) | 337 | 843 | 134 | 0,75 M |

Der Cull-Abstand der kleinsten Stufe hat den Median 10,48 Einheiten, das
10-%-Quantil 5,61. **Ab etwa 6,1 Einheiten beginnt die Ausdünnung sichtbar zu
werden** (19 % weg, L1-Anteil 31 %), ab 8 Einheiten ist nur noch ein Viertel in
L0. Das ist keine Backfrage: Es ist die 1-px-Regel plus die Mesh-Größe. Mildern
lässt es sich durch größere Texturen (nicht durch LOD), durch Impostor-Karten
für die Ferne oder durch eine bewusst lockerere Cull-Regel.

### 6.3 Fehlende Bäume

Die Namensregel zählte am 12.12.2026 **6.683 Baum-Platzierungen** in
„Sonstiges (nur gezählt)“: 1.348 `treewall`, 4.878 Arten ohne das Wort
„tree“ (maple, birch, oak …) und 457 Plural `trees`. Der Exporter hat die
erweiterte Wortliste inzwischen; das ausgelieferte Paket (04:44) stammt aber
noch aus dem Lauf davor. Ein Neubau verschiebt diese Zeilen in die Baumklasse.
Erst danach ist die Zahl der gezeichneten Bäume vollständig.

### 6.4 Was native Texturen kosten

Aus dem gebauten Paket, nur die in der Region tatsächlich referenzierten
Texturen (Summe, **wenn alle gleichzeitig resident wären** – nicht der
View-Bedarf; der steht darunter):

| Region | Meshes | Texturen | WebP heute | DXT nativ (Mips) | RGBA nativ (Mips) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 Eriador | 1.854 | 689 | 61,9 MiB | 791 MiB | 3.332 MiB |
| 2 Moria | 1.847 | 685 | 63,4 MiB | 834 MiB | 3.456 MiB |
| 3 Rhovanion | 686 | 271 | 27,2 MiB | 337 MiB | 1.340 MiB |
| 4 Mordor | 895 | 379 | 38,1 MiB | 475 MiB | 1.945 MiB |
| 5 Gondor | 720 | 359 | 33,1 MiB | 467 MiB | 1.924 MiB |
| 6 Rohan | 140 | 82 | 8,0 MiB | 111 MiB | 448 MiB |
| 14 Haradwaith | 421 | 168 | 15,1 MiB | 185 MiB | 757 MiB |

Ein Bree-Blick (7×7) braucht bei 3 / 6,1 / 8 Einheiten **46 / 36 / 33 MiB**
DXT für 38 / 28 / 25 Texturen. Das ist mit DXT und Streaming bezahlbar; als
RGBA wäre es 3–4× so viel und für eine Region (3,3 GiB) unmöglich. Native
Texturen ohne Streaming sind keine Option.

**Bildgewinn:** im Nahbereich deutlich (Mörtel, Holz, Blattkanten), auf
normaler Distanz gering, weil 256² den Bildschirmfuß schon abdeckt. Die
Empfehlung ist deshalb: **DXT nativ + Mip-Streaming + 128–256 MiB Budget**,
nicht „alles nativ im Speicher“.

## 7. Was aus dem Heutigen bleibt

- **Höhen und Geländeform:** unverändert; die 33×33-Gitter sind die Geometrie.
- **Kamera, Bedienung, Marker, Gebietsnavigation:** bleiben; der PoC nutzt
  dieselbe Orbit-/Fluglogik und dieselben Weltkoordinaten.
- **Kollision:** der Atlas hat heute keine echte Kollision; die Höhenabfrage
  (`height_at`) bleibt die Grundlage. Ein Live-Renderer ändert daran nichts.
- **Karten, Quest-/Taten-Daten, Suche, Import:** unberührt.
- **Bake und Radar:** Radar bleibt der Vergleichs-/Fallback-Layer für
  Datenlücken; der Bake wird nicht mehr als Haupttextur gebraucht.

## 8. Risiken und offene Punkte

1. **Texturbandbreite.** 23,3 MiB für drei Blöcke; eine Region hat 349,6 MB
   Mip-Kette. Ohne Streaming und Budget ist der erste Blick zu langsam.
2. **Rechte.** Client-Texturen und -Geometrie zu veröffentlichen ist eine
   andere Frage als die heutige, bereits zurückgehaltene Geländekarte. Der PoC
   bleibt lokal.
3. **Client-Shader unbekannt.** Ohne ihn bleibt ein Rest visueller Abweichung
   (Licht, Mischung, Detailmaps). Entweder Shader dekodieren oder gegen
   Client-Screenshots kalibrieren.
4. **Datenlücken.** Waldblock 119/120: 29,9 % der Fläche ohne Materialdeckung;
   der Bake füllt sie mit Radar. Live zeigt dort Hintergrund. Eine definierte
   Regel (Basismaterial, neutraler Boden oder Radar-Fallback) ist nötig.
5. **UV-Achsen.** Planar bestätigt; vertikale Schichten (Cliffs) sind nicht
   gegen den Client geprüft. Vorzeichen/Phase können dort kippen.
6. **Wasser ist angebunden, aber nicht vollständig.** `?wasser=fluss|see` zeichnet
   die belegte Wasserfläche mit dem Client-Programm 2B0007FD (Blöcke 00/01), der
   Schalter **Glanz** legt den Specular-Pass (2B0009C7, Blöcke 28/29) additiv
   darüber. Es fehlen die vier Wasser-Texturen, die Wellen-Compute-Simulation,
   der Uferbereich, das Wassernetz und die Material→Pass-Tabelle; portiert,
   belegt und angenommen ist in `shader/WATER.md` getrennt.
7. **Mobile/GPU.** Nur Apple M3/Chromium gemessen; S3TC ist nicht überall
   vorhanden, der WebP-Fallback kostet 4× GPU-Speicher.
8. **Datenversion.** Client-Patches ändern DIDs und Materialien; das Paket
   braucht eine Version und einen Neu-Export.

## 9. Entscheidungsvorlage

### Option A — Voll live (empfohlen)

Boden **und** Objekte live, DXT-Texturen nativ mit Mip-Streaming, definierter
Fallback für Datenlücken, danach Licht/Wasser nachziehen. Kein Bake als
Hauptpfad.
**Kosten:** 4–6 Wochen für eine Entwickler:in (Schätzung, nicht gemessen):
Paket/Export 3 Tage, Streaming/Cache 5–8 Tage, Shader/Licht/Schatten 5–8,
Objekte nativ + Baumfix 3–5, Wasser 3–5, Tests/Perf/Rechte 5.
**Risiko:** Bandbreite und Rechte; visuelle Restabweichung ohne Client-Shader.
**Gewinn:** löst Bäume und Gebäude an der Wurzel, keine 100-KB-Bakes je Block,
Nahdetail wie im Client.

### Option B — Live-Boden, Objekte bleiben 256/128

Boden live, Objekt-Arrays unverändert. Geringere Bandbreite, aber die
Baum-/Gebäudesorge bleibt: 128²-Blätter und 256²-Wände, 19 % Ausdünnung ab
6,1 Einheiten, 6.683 Bäume erst nach dem Neubau.
**Kosten:** 2–3 Wochen. **Empfehlung:** nur als Zwischenstufe, nicht als Ziel.

### Option C — Hybrid: live nah, Bake fern

Live innerhalb weniger Einheiten, Bake/Radar für die Ferne. Widerspricht der
Entscheidung und löst das Nahbild nicht vollständig; als **Notfall-Fallback**
für Mobilgeräte oder sehr kleine Budgets denkbar, nicht als Hauptweg.

**Empfehlung: A, gestaffelt.** Zuerst den Boden im Atlas hinter einem Schalter
(2–3 Tage), dann Streaming/Budget, dann Objekte nativ und Baumfix, dann
Licht/Wasser. Nach jeder Stufe dieselben Messungen: Ladebytes, Anfragen, GPU,
Zeit bis Bild, fps bei 1,5/3/8, Bildvergleich.

## 10. Abnahmekriterien für die nächste Stufe

- Bree-Blick: erstes vollständiges Bild < 2 s im lokalen Netz, < 61 Anfragen für drei Blöcke.
- GPU < 150 MiB Desktop, 60 fps bei 1,5/3/8 (vsync), p95 < 20 ms.
- Kein schwarzes Loch außer den belegten Datenlücken; Lückenregel dokumentiert.
- Straße/Kreuzung/Masken deckungsgleich mit Bake und Radar; Cliffs stichproben-
  weise gegen den Client geprüft.
- Objekte: 6.683 Bäume im Paket, native DXT für Gebäude und Bäume, LOD-Zahlen
  vorher/nachher; kein Rückgang der sichtbaren Objekte bei 6,1 Einheiten.
- Keine Änderung an Import, Charakterstand, Quest-/Taten-Daten oder Suche.

## 11. Ehrliche Grenzen des PoC

- Kein Client-Shader, keine Client-Lichtwerte, keine Gewissheit über die
  Schichtmischung. Die Planar-UV ist bestätigt, die vertikalen Achsen nicht.
- Keine Wasserfläche, keine Wellen, keine Spiegelung.
- Keine gebackene Lichtmaske (`0x8041`), kein Ambient Occlusion.
- Nur drei Blöcke; regionsweites Streaming, Eviction und Mobilbudget sind
  **nicht** getestet.
- Der Waldblock hat 29,9 % Datenlücke; Live zeigt sie als Hintergrund.
- Der „8-Einheiten“-Blick zeigt die drei Inseln, nicht eine geschlossene
  Region; das ist der bewusste Ausschnitt, kein Streaming-Beweis.
- Die Objektkosten sind aus dem gebauten Paket gerechnet, nicht in einer
  native-Textur-Szene gerendert; der Bildgewinn ist über Texturausschnitte und
  die vorhandenen 128/256-Belege gemessen.
- Alle Zahlen sind eine Momentaufnahme vom 12.12.2026 auf Apple M3/Chromium.
  Andere GPUs, Browser und Netze können abweichen.

## 12. Dateien

- PoC: `experimente/weltkarte/3d/poc-live/` (`export_paket.py`,
  `serve_poc.py`, `poc.js`, `check_poc.js`, `objekt_kosten.py`,
  `objekt_bild.py`).
- Paket und Messungen: `~/.cache/llb-weltkarte-poc-live/paket`,
  `messung.json`, `objekt-kosten.json`, `objekt-kosten.md`.
- Bilder: `~/.cache/llb-weltkarte-poc-live/bilder/` (Vergleich 1,5/3/8,
  neutral, Pflaster, Wald, Objekttextur-Vergleich).
