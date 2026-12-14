# Bodenumbau, Stufe 5 — Nachgelagerter Helligkeitsschritt des Clients

14.12.2026 · Repo `lotro-log-book-weltkarte` (Branch `experiment/weltkarte`), nichts committet.
8840 blieb unberührt; eigener Klon `~/.cache/llb-boden5/welt` auf Port **8856**
(`serve_welt.py --port 8856 --welt ~/.cache/llb-boden5/welt`, Basis Stufe 3 **ohne**
BakedShadow-Maske). Für die Gegenprobe zusätzlich ein Kachel-Klon
`~/.cache/llb-boden5/kachel` (Kopie der 8840-`welt.js` nur mit demselben Post-Pass) auf Port
**8857**. Renderer-Patch: `~/.cache/llb-boden5/patch_stufe5.py` (auf beide `welt.js` angewendet).
Messdaten: `~/.cache/llb-boden5/helligkeit5.json`, `perf-8856.json`, `perf-8856b.json`,
`bilder-schichten/info.json`, `bilder-kachel/*-info.json`; Skripte `probe_images5.js`,
`probe_kachel5.js`, `probe_switch5.js`, `probe_perf5.js`, `messe5.py`; Bilder
`~/.cache/llb-boden-back/boden-schichten/stufe5-bilder/`. Die Server 8856 und 8857 wurden nach
den Messungen beendet; 8840 antwortete am Ende weiter mit HTTP 200.

## Ergebnis in einem Satz

**Der Post-Schritt ist belegt eingebaut und pixelgenau nachgerechnet, aber er schließt nur die
Gras-Lücke: Gras −22,66 % → +3,27 % Y′, Weg +1,94 % → +37,60 %, Fels −10,41 % → +18,88 %; auf
dem Kachelstand 8840 verschlechtert derselbe Schritt alle drei Flächen (Gras −5,85 % → +20,09 %,
Weg +37,92 % → +73,56 %, Fels −16,34 % → +12,95 %). Keine BakedShadow-Maske, nichts
ausgeliefert.**

## 1. Einbau: Vollbild-Post-Pass im Klon

- **Belegte Formel** (`blend-beleg.md`, VPFrameBufferGammaAdjustMaterialTemplate `2B000A19`,
  Schlüssel `0x204`): `clamp(contrast * pow(RGB, 1/gamma) + brightnessOffset, 0, 1)` auf das
  fertige Bild. Werte aus `UserPreferences.ini`: **Brightness 1,11, Contrast 1,00, Gamma 1,01**;
  der Client zieht von Brightness 1,0 ab → **Offset +0,11**. Im Klon als
  `clamp(1.00 * pow(RGB, 1/1.01) + 0.11, 0, 1)` gerendert.
- **Renderer (`welt.js` im Klon):** Der Frame wird in ein eigenes RGBA8-Ziel mit 4×-MSAA
  (RGBA8 + DEPTH_COMPONENT24, Fallback ohne MSAA) gerendert, per `blitFramebuffer` in eine
  RGBA8-Textur aufgelöst und danach mit einem Vollbild-Dreieck über den Post-Shader auf das
  Canvas gezeichnet. Alpha 0 bleibt transparent (Hintergrund wird nicht angehoben), Alpha sonst
  unverändert; keine Maske, keine weitere Textur, keine Änderung an Schichten-, Licht- oder
  Objekt-Pass. Der Puffer folgt der Canvas-Größe (1600×807 → nach Resize 900×446).
- **Schalter:** `?post=0|1`, Standard **1** (auch ohne Parameter aktiv). Zusätzlich
  `__welt.setPost(bool)` und `__welt.postStats()` für die Messung. Geprüft
  (`probe_switch5.js`, alle ohne Fehler, `lastError` 0):

  | Adresse | postStats.aktiv | Proben | Größe | Post-Draws |
  |---|---|---:|---:|---:|
  | `?schichten` (Default) | true | 4 | 1600×807 | 1 |
  | `?schichten&post=0` | false | 0 | — | 0 |
  | `?schichten&post=1` | true | 4 | 1600×807 | 1 |
  | `?post=0` | false | 0 | — | 0 |
  | `?post=1` | true | 4 | 1600×807 | 1 |

- **Formel-Nachweis am Bild:** Für Stichproben in allen drei Messboxen gilt pixelweise
  `post = round(clamp(1.00 * (pre/255)^(1/1.01) + 0.11, 0, 1) * 255)` mit maximaler Abweichung
  0 (Wiese), 0 (Weg), 1/255 an einem Rundungsmittelpunkt (Fels) auf je 21.228 Kanalproben. Der
  Pass tut also genau den belegten Schritt und sonst nichts.
- **Basis unverändert:** Stufe 5 ohne Post liefert exakt die Stufe-3-Werte (Gras 86,47, Fels
  88,69; Weg 82,90 in der hier verwendeten 932-px-Box, siehe Hinweis unten). Die BakedShadow-
  Maske aus Stufe 4 ist nicht im Klon.

## 2. Helligkeit Stufe 5: vorher (ohne Post) und nachher (mit Post)

Messung wie Stufe 3/4: 8-Bit-RGB, `Y′ = 0,2126 R + 0,7152 G + 0,0722 B`, lineare Luminanz `Y`
aus sRGB-dekodierten Pixeln je Pixel gemittelt, Abweichung `(Wert − Spiel)/Spiel`. Unser Bild:
1600×1000 (Canvas 1600×807 ab y=162), Objekte/Bewuchs aus, Boxen aus `stufe4.md`:
Gras `(1060,600)-(1220,680)`, Weg rotierte Box entlang `(656,684)-(612,734)` Halbbreite 7,
Fels `(1180,590)-(1300,650)`. Spielaufnahmen: `Bildschirmfoto 2026-12-12 um 15.43.57.png`
(Gras `(600,700)-(900,850)`, Weg `(1200,1000)-(1900,1250)`) und `um 15.45.33.png`
(Fels `(60,340)-(280,540)`); die Spielwerte sind mit `spielbilder.json`/`stufe4.md` identisch.

| Fläche | Spiel RGB / Y′ / Y | Stufe 5 **ohne** Post RGB / Y′ / Y · Abw. Y′ | Stufe 5 **mit** Post RGB / Y′ / Y · Abw. Y′ |
|---|---|---|---|
| Gras (12.800 px) | 110,50 / 116,82 / 66,02 · 111,81 · 0,16749 | 75,28 / 93,31 / 51,64 · 86,47 · 0,09656 · **−22,66 %** | 104,28 / 122,31 / 80,64 · 115,47 · 0,17567 · **+3,27 %** |
| Weg (932 px) | 88,81 / 81,58 / 56,64 · 81,32 · 0,08497 | 103,79 / 79,09 / 59,15 · 82,90 · 0,08885 · **+1,94 %** | 132,79 / 108,09 / 88,15 · 111,90 · 0,16456 · **+37,60 %** |
| Fels (7.200 px) | 115,03 / 97,53 / 66,40 · 99,00 · 0,13663 | 104,71 / 87,10 / 57,24 · 88,69 · 0,10591 · **−10,41 %** | 133,71 / 116,10 / 86,24 · 117,69 · 0,18760 · **+18,88 %** |

**Wirkung des Post-Schritts allein** (mit vs. ohne): Gras **+33,54 % Y′** (linear +81,93 %),
Weg **+34,98 % Y′** (+85,21 % linear), Fels **+32,70 % Y′** (+77,13 % linear). Der Schritt hebt
also alle drei Flächen fast gleich stark um rund ein Drittel Y′ an. Für Gras vorhergesagt:
86,47 → etwa **115,45 Y′**; gemessen **115,47 Y′** (Differenz 0,02 aus 8-Bit-Rundung) — die
Grass-Lücke ist damit praktisch geschlossen, die Farbe bleibt aber leicht blauverschoben
(Gras B +22,1 % gegen Spiel, R −5,6 %, G +4,7 %).

Hinweis zur Weg-Box: Die hier nach `stufe4.md` nachgerechnete rotierte Box enthält **932**
statt der früher genannten 935 Pixel (Rundung am Rand); mit exakt derselben Box gemessen
liefert Stufe 3/5 ohne Post 82,90 Y′ (+1,94 %) statt 82,46 (+1,40 %). Der Vorher/Nachher-
Vergleich und die Post-Wirkung (+34,98 % Y′) sind davon unberührt; die älteren Stufe-3/4-Zahlen
sind um +0,4 % Y′ verschoben.

## 3. Gegenprobe: derselbe Post-Schritt auf dem Kachelstand (8840)

Verglichen wurde der unveränderte 8840-Server mit dem Kachel-Klon `~/.cache/llb-boden5/kachel`
(= Kopie der 8840-`welt.js` plus identischer Post-Pass, gleiche Kameras, Objekte aus). Der
Klon ohne Post ist in den Messboxen praktisch identisch mit 8840 (Wiese/Fels 0 abweichende
Pixel; Weg 299/932 mit ±1/255 GPU-Rundung, Mittel 112,17 vs. 112,16 Y′).

| Fläche | Kachelstand **8840** RGB / Y′ · Abw. Y′ | Kachelstand **+ Post** RGB / Y′ · Abw. Y′ | Post-Wirkung |
|---|---|---|---:|
| Gras | 91,47 / 113,63 / 63,02 · 105,27 · **−5,85 %** | 120,47 / 142,63 / 92,02 · 134,27 · **+20,09 %** | +27,55 % Y′ |
| Weg | 141,01 / 106,71 / 81,29 · 112,16 · **+37,92 %** | 169,95 / 135,70 / 110,29 · 141,14 · **+73,56 %** | +25,84 % Y′ |
| Fels | 96,95 / 81,49 / 54,43 · 82,82 · **−16,34 %** | 125,95 / 110,49 / 83,42 · 111,82 · **+12,95 %** | +35,02 % Y′ |

**Die Gegenprobe fällt negativ aus:** Auf dem Kachelstand war Gras nur −5,85 % zu dunkel, Weg
schon +37,92 % zu hell, Fels −16,34 % zu dunkel. Der globale Post-Schritt macht Wiese
(−5,85 → +20,09 %) und Weg (+37,92 → +73,56 %) deutlich schlechter; Fels kippt von zu dunkel
(−16,34 % Y′, linear −25,72 %) auf zu hell (+12,95 % Y′, linear +30,62 %) — der Y′-Betrag ist
zufällig etwas kleiner, linear und farblich schlechter, und keine Fläche landet in der Nähe
des Spiels. Ein globaler Offset kann die verschiedenen Vorzeichen und Größen der drei
Materialien nicht treffen: 8840-Gras bräuchte linear ×1,145, 8840-Weg ×0,468, 8840-Fels ×1,346;
der Post-Pass liefert stattdessen pauschal Faktor ~0,69–0,30 (linear +58 bis +76 %).

## 4. Bilder, Draws, fps

Bilder in `~/.cache/llb-boden-back/boden-schichten/stufe5-bilder/`:

- je Fläche: `stufe5-{wiese,weg,fels}-ohne.png` und `stufe5-{wiese,weg,fels}-post.png`,
  daneben `1-wiese-ohne-vs-post.png`, `2-weg-ohne-vs-post.png`, `3-fels-ohne-vs-post.png` sowie
  `1-wiese-spiel-vs-post.png`, `2-weg-spiel-vs-post.png`, `3-fels-spiel-vs-post.png` (Spiel vs.
  Stufe 5 mit Post, gleiche Skalierung)
- `4-kante-ohne-vs-post.png`, `5-wide-ohne-vs-post.png`
- `messflaeche-{gras,weg,fels}-stufe5-post.png` (Messboxen rot eingezeichnet)
- Gegenprobe: `kachel-8840-{wiese,weg,fels}.png`, `kachel-post-{wiese,weg,fels}.png`,
  `kachel-{wiese,weg,fels}-8840-vs-post.png`

**Draws** (`probe_perf5.js`, identische Szene post an/aus): Der Post-Pass ändert keine
Szenen-Draws; er ergänzt genau **einen** Vollbild-Draw je Frame plus einen MSAA-Resolve-Blit
(1600×807), keine neue Geometrie, kein Textur-Upload. `postStats().draws` ist 1 bei aktivem
Post und 0 bei `post=0`; `state.lastError` 0.

| Kamera | Gelände | Objekte | Bewuchs | Live | Schichten | Summe ohne Post | + Post-Draw |
|---|---:|---:|---:|---:|---:|---:|---:|
| Wiese | 32 | 104 | 7 | 114 | 36 | 293 | **294** |
| Weg | 25 | 86 | 6 | 67 | 36 | 220 | **221** |
| Fels | 26 | 108 | 4 | 150 | 36 | 324 | **325** |

**Bildrate** (`messplatz.sh --prio normal`, Chromium/ANGLE Metal, 1600×1000, je 2×4 s rAF,
post an/aus abwechselnd in derselben Sitzung; Fremdlast 3,9 bzw. 7,9):

| Lauf | Wiese an / aus (Mittel) | Weg an / aus (Mittel) | Fels an / aus (Mittel) |
|---|---|---|---|
| 1 (Last ~3,9) | 38,73 / 37,43 · 35,72 / 34,37 → **38,08 / 35,05** | 46,44 / 49,09 · 53,12 / 51,90 → **47,77 / 52,51** | 43,61 / 46,34 · 48,98 / 49,71 → **44,98 / 49,35** |
| 2 (Last ~7,9) | 46,40 / 46,90 · 45,13 / 49,18 → **46,65 / 47,16** | 58,54 / 59,24 · 60,07 / 60,06 → **58,89 / 60,07** | 50,59 / 48,81 · 54,46 / 53,38 → **49,70 / 53,92** |
| Mittel beider Läufe | **42,37 / 41,10** (+3,1 %) | **53,33 / 56,29** (−5,3 %) | **47,34 / 51,63** (−8,3 %) |

Unter wechselnder Fremdlast schwanken die fps stark; ein einzelner Lauf zeigt bei Wiese mit
Post sogar höhere Werte, im Mittel liegt der Post-Pass 3–8 % niedriger (Resolve + Vollbild-
Draw). Die Szenen-Draws bleiben unverändert (nur +1 Vollbild-Draw), und ein messbarer
Draw-Zuwachs entsteht nicht; ein sauberer 60-fps-Nachweis bei niedriger Last steht wie in
Stufe 4 aus. Ladezeit/Netzwerk ändern sich nicht (keine neue Datei, kein Request).

## 5. Urteil

**Der Post-Schritt trifft in unserem Schichten-Bild nur Gras, nicht Weg und Fels.**

- **Gras:** Die belegte Lücke von −22,66 % Y′ wird auf +3,27 % geschlossen (86,47 → 115,47 Y′,
  vorhergesagt 115,45) — der Schritt hat die richtige Größe genau für diese Fläche.
- **Weg:** war ohne Post mit +1,94 % Y′ bereits auf Spielniveau und wird durch den globalen
  Offset auf +37,60 % überhellt (linear +93,67 %).
- **Fels:** war mit −10,41 % Y′ moderat zu dunkel und kippt auf +18,88 % (linear +37,31 %) zu
  hell.
- **Gegenprobe Kachelstand 8840:** derselbe Schritt verschlechtert das Ergebnis (Gras +20,09 %
  statt −5,85 %, Weg +73,56 % statt +37,92 %, Fels +12,95 % statt −16,34 %). Der Schritt
  schließt die Lücke also nicht generell, sondern nur zufällig dort, wo der Ausgangsstand
  ähnlich weit unter dem Ziel lag.
- **Schlussfolgerung:** Der Post-Pass ist korrekt nach Client-Beleg eingebaut und mit
  `?post=0|1` (Standard 1) prüfbar, aber als globaler Schritt auf alle Materialien **nicht
  ausliefern**. Die Beobachtung stützt die Einordnung aus `pixelprobe.md`/`blend-beleg.md`:
  Die materialspezifische Restlücke (Gras braucht deutlich mehr Licht/Albedo, Weg und Fels
  passen ohne den Offset) lässt sich nicht durch einen globalen Helligkeitsoffset lösen; dafür
  müsste geklärt werden, ob der Client-Zweig mit Brightness 1,11 in der Aufnahme überhaupt
  aktiv war bzw. warum unser Schichten-Gras so viel dunkler als der Kachelstand ist. Nichts
  committet, nichts veröffentlicht, 8840 unberührt.
