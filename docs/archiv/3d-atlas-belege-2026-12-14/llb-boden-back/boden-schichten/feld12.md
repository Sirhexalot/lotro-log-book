# Bodenumbau, Feld 12×12 um Bree — Schichtenfeld mit Post-Schritt, Gate-Bericht

14.12.2026 · Repo `lotro-log-book-weltkarte` (Branch `experiment/weltkarte`), **nichts committet**.
8840 blieb unberührt (am Ende HTTP 200); Klon `~/.cache/llb-welt-neu-schichtenfeld` (kompletter
APFS-Klon von `~/.cache/llb-welt-neu-schatten`, 5,0 GB logisch) auf Port **8856**. Der Server 8856
wurde durch die Archivierung der Sitzung beendet; Port 8856 ist frei. **Rückfall/aktueller Stand:
`~/.cache/llb-welt-neu-schatten`.**

## Ergebnis in einem Satz

**Das 12×12-Feld ist gebaut (144 Blöcke, 1656 Zeilen, 860.074 Dreiecke, 1 Draw je sichtbarem Block,
Post-Pass aus Stufe 5, keine BakedShadow-Maske, GPU-Paket 108.292.740 B), aber das Gate ist
NICHT BESTANDEN: An der Feldgrenze ist eine sichtbare Helligkeitskante von etwa 14,5 Y′ zwischen
Schichten+Post innen und Kachel+Post außen vorhanden; deshalb wurde NICHT auf 8840 umgeschaltet.
Zusätzlich fehlen die gepaarte 8840-fps-Messung und die Kanten-Fahrt (8840-Ladetimeout, Server
8856 durch Sitzungsarchivierung gestoppt).**

## 1. Feld und Export

- **Umfang:** 12×12 Blöcke, Zentrum `122_118`, `bx 116..127`, `by 112..123`; alle **144 Blöcke
  vorhanden** (0 fehlend), **1656 Zeilen** mit Dreiecken (321 Nullzeilen), **860.074 Dreiecke**,
  2.580.222 Ecken, max. 21 Zeilen je Block (5-Bit-Zeilenindex reicht).
- **Export wie Stufe 1/2, gebündelt wie Stufe 3:**
  `python3 experimente/weltkarte/3d/export_schichten2.py --mitte 122_118 --quadrat 12 --ziel ~/.cache/llb-boden5/feld12-raw`
  (57 Albedo-Texturen nach Material/DID zusammengefasst, also nicht je Block; 1518 A8-Masken;
  109.093.391 B Rohpaket) und danach
  `python3 experimente/weltkarte/3d/export_schichten3.py --quelle ~/.cache/llb-boden5/feld12-raw --ziel ~/.cache/llb-welt-neu-schichtenfeld/schichten`.
- **Gebündeltes Paket** `~/.cache/llb-welt-neu-schichtenfeld/schichten`:
  **68 Dateien, 108.810.700 B (103,77 MiB)**, `index.json` 565.260 B:
  - 5 Texturarrays (DXT1 1024² ×24, DXT1 512² ×1, DXT3 2048² ×3, DXT3 1024² ×25, DXT3 512² ×4) –
    **70.079.592 B** Albedo-GPU, nach Material/Format/Größe gruppiert, nicht je Block
  - 8 R8-Maskenarrays (6×128²-Chunks à 256/135 Lagen, 256² ×89, 512² ×14) – **32.686.080 B**
  - Geometrie: `ecken.bin` 5.160.444 B (uint16, Gitterknoten 11 Bit + Zeile 5 Bit),
    `hoehen.bin` 313.632 B (R16UI 33×33×144), Zeilen-RGBA32F-Textur 52.992 B (1656 Zeilen, 2 Texel
    je Zeile; Maskenpackung `maskLayer*16+maskKlasse`)
  - **GPU gesamt 108.292.740 B = 103,28 MiB**; keine BakedShadow-Maske, kein `schatten.bin`.
- **Renderer im Klon:** `~/.cache/llb-welt-neu-schichtenfeld/welt.js` (Patch
  `~/.cache/llb-welt-neu-schichtenfeld/patch_feld12.py`, danach Stufe-5-Patch
  `~/.cache/llb-boden5/patch_stufe5.py`). Der Schichten-Pass zeichnet nur die 144 Feldblöcke
  (1 `drawArrays` je sichtbarem Block, AABB-Frustumculling, 16-Bit-Eckencode, Textur- und
  Maskenarrays, Alpha-Test/Blend wie Stufe 3, Lichtformel unverändert). Live-Boden und Kachel
  werden **nur innerhalb** `bx 116..127 / by 112..123` unterdrückt (`uSkipBox`, `renderLive`-Skip);
  außerhalb bleibt alles Kachel wie in 8840. Feld ist standardmäßig an (`?schichten=0` schaltet es
  aus), Post-Pass standardmäßig an (`?post=0|1`, 4×-MSAA-Zwischenziel + Vollbild-Pass,
  `clamp(1.00*pow(RGB,1/1.01)+0.11, 0, 1)`), `lastError` 0, keine Konsolen-/Seitenfehler.
  Bewuchs-, Objekt- und Schattencode sind unverändert.

## 2. Gate: Kante sichtbar — NICHT umgeschaltet

**Befund:** Die Feldgrenze ist als Helligkeitskante sichtbar. Im Kante-Bild (`kante`, Kamera
x=-44,6 westlich der Ostgrenze x=-44,4, Blick nach Osten) projiziert sich die Grenze auf
**y ≈ 533** quer durchs Bild (innen unten, außen oben). Zeilenmittel über x=200..1400
(`kante-messung.json`, Boden-Modus, beide mit Post):

| Zeile y | Feld12 innen/außen Y′ | Kachel+Post Y′ | Differenz |
|---:|---:|---:|---:|
| 518 (außen, Kachel) | 108,1 | 108,1 | 0,0 |
| 524 | 103,6 | 105,5 | −1,9 |
| 528 | 99,7 | 106,1 | −6,5 |
| 532 | 98,1 | 107,5 | −9,5 |
| **534 (innen, Schichten)** | **94,3** | **108,8** | **−14,5** |
| 538 | 93,9 | 108,0 | −14,1 |
| 544 | 93,6 | 108,0 | −14,4 |

Ab y=534 bleibt die Kante stehen: die Schichtenfläche mit Post ist ~14–15 Y′ dunkler als die
Kachel mit Post; maximale Kanaldifferenz 33–46/255. Im 2×-Zoom
(`feld12-bilder/kante-zoom-feldgrenze.png`, rote Linie = Grenze) und im Band
`kante-band-feld12.png` ist die horizontale Kante auf offenem Boden sichtbar; im Vollbild mit
Bäumen/Ruinen verdeckt sie der Bewuchs teilweise, auf freier Fläche bleibt sie sichtbar.
Ursache ist derselbe Punkt wie in Stufe 5: Der globale Post-Schritt hebt beide Seiten an, aber
die Schichtenfläche startet deutlich dunkler (Gras 86 → 115) als die Kachel (105 → 134), und
Weg/Fels liegen nach Post mit +37,6 % / +18,9 % Y′ über dem Spiel. Damit ist das Bild an der
Feldkante und in den Farben schlechter als die Kachel → **Gate nicht bestanden, 8840 nicht
umgeschaltet**.

Weitere Gate-Punkte:

- **Keine Artefakte im Feldinneren:** alle 144 Blöcke geladen, `glFehler` 0, `lastError` 0,
  keine Seiten-/Konsolenfehler, alle fünf Kamerabilder vollständig gerendert.
- **Bewuchs/Objekte/Schatten unverändert:** im Vollbild Wiese identisch
  **Objekte 97 Draws / 401.338 Dreiecke**, **Bewuchs 9 Draws / 279.784 Dreiecke / 69.946
  Instanzen** wie 8840 (gleiche Zahlen im `b8840-voll-info.json`); Schattencode/Konfiguration
  nicht angefasst. Ein einmaliges dunkles Schattenartefakt im 8840-Referenzbild (`b8840-voll-wiese`)
  ist Laufzeit-/Aufnahmezeitpunkt, nicht Codeänderung; im Feld-Klon nicht reproduziert.
- **GPU/Netz:** Paket **108.292.740 B (103,28 MiB)** zusätzlich; Live-GPU im Feld 194.566.012 B
  (Vollbild) bis 199.042.240 B (Boden), 8840-Referenz 207.118.020 B an derselben Kamera →
  netto **etwa +95,7 bis +100,2 MB GPU**, gesamt ca. **303–315 MB GPU**; Paket auf Platte/Netz
  68 Dateien / 108.810.700 B (103,77 MiB). JS-Heap wurde nicht separat erfasst.
- **Draws/Dreiecke je Kamera (8856, Messlauf mit 60 fps):**

  | Kamera | Gelände | Objekte | Bewuchs | Live | Schichten (sichtbare Blöcke) | Schichten-Dreiecke | Post-Draw | Summe |
  |---|---:|---:|---:|---:|---:|---:|---:|---:|
  | Wiese | 32 | 104 | 7 | 0 | **49** | 281.282 | 1 | 193 |
  | Weg | 25 | 86 | 6 | 0 | **26** | 149.832 | 1 | 144 |
  | Fels | 26 | 108 | 4 | 0 | **30** | 173.328 | 1 | 169 |
  | Weitblick | 41 | 206 | 5 | 18 | **90** | 522.260 | 1 | 361 |

  Paketweit: 144 Blöcke / 1656 Zeilen / 860.074 Dreiecke, höchstens 144 Schichten-Draws (je
  Block einer, sichtbare per Frustumculling). Am Kante-Bild (Vollbild-Info): Gelände 45, Live 307
  (8840: 488), Objekte 97, Bewuchs 9, Schichten 19, Post 1 = **478 Draws** gegenüber **639** bei
  8840 an derselben Stelle.
- **Ladezeit:** `terrainReady` 12,1–13,9 s (zwei Rauchproben), Paketladen `ladezeitMs`
  3,7–4,4 s im Normallauf (3.706 / 3.810 / 3.936 / 4.339 / 4.400 ms; ein Bodenlauf 9.503 ms
  unter Fremdlast), 68 Dateien / 108.810.700 B.
- **Bildrate (8856 allein, `--prio normal`, Last ~1,7, je 2×4 s rAF):** Wiese 59,52 / 59,99
  (59,76), Weg 60,07 / 59,99 (60,03), Fels 60,05 / 60,00 (60,03), Weitblick 60,00 / 60,05
  (60,03). **Die gepaarte 8840-Messung im selben Lauf schlug fehl:** die 8840-Seite wartete 240 s
  vergeblich auf `terrainReady` (8840 blieb per HTTP erreichbar), danach stoppte die
  Sitzungsarchivierung den Server 8856. Daher keine belastbare 8840-Paarung und keine
  Kanten-Fahrt-Bildrate in diesem Lauf. Für die Gate-Entscheidung ist das nicht ausschlaggebend,
  weil das Bild-Gate an der sichtbaren Kante bereits scheitert.

## 3. Bilder

Ordner `~/.cache/llb-boden-back/boden-schichten/feld12-bilder/` (Gesamtkopie; Originale in
`~/.cache/llb-welt-neu-schichtenfeld/bilder/`):

- Vollbild (Standard, Objekte/Bewuchs/Schatten an): `feld12-voll-{wiese,weg,fels,weitblick,kante}.png`
- Boden-only (Objekte/Bewuchs aus, für Kantenvergleich): `feld12-boden-{wiese,weg,fels,weitblick,kante}.png`
- Vergleichspaare: `panel-voll-*.png` (Feld12+Post vs. 8840), `panel-boden-*.png`
  (Feld12 Schichten+Post vs. Kachel+Post)
- Kantenbeleg: `kante-zoom-feldgrenze.png`, `kante-messung.json`; 8840-Referenzen
  `b8840-voll-*.png`, `kachelpost-boden-*.png`

## 4. Urteil und Stand

**Nicht ausliefern, 8840 bleibt auf `~/.cache/llb-welt-neu-schatten`.** Das 12×12-Paket, der
Klon `~/.cache/llb-welt-neu-schichtenfeld` (mit Post-Pass, `?post=0|1`, Feld default an) und
alle Messskripte (`smoke_feld12.js`, `probe_feld12_images.js`, `probe_feld12_perf.js`,
`patch_feld12.py`) bleiben prüfbar liegen. Für einen erneuten Gate-Lauf müssen (a) die
Helligkeitskante an der Feldgrenze beseitigt werden (z. B. kein globaler Post auf Kacheln außen
oder Angleich der Schichten-/Kachelhelligkeit) und (b) die ausgefallene gepaarte 8840-fps- und
Kanten-Fahrt-Messung nachgeholt werden. Nichts committet, nichts veröffentlicht, 8840 unberührt.
