# Materialboden Breeland + Auenland im lokalen 3D-Atlas — Auslieferung, Viewer und Nachweis

Stand 12.12.2026. Arbeitsordner `/Users/adrian/Developer/Lotro/lotro-log-book-weltkarte`,
Branch `experiment/weltkarte`. Nichts committet, nichts veröffentlicht. Server:
`python3 experimente/weltkarte/3d/serve_welt.py` auf `http://127.0.0.1:8840/`.
Aufnahmen: Chromium/Playwright (`--use-angle=metal`, `--enable-gpu`), 1400 × 1000 px,
Bild direkt aus dem WebGL-Canvas (`toDataURL`, `preserveDrawingBuffer`).

## Ergebnis

Der gemischte Boden liegt als **Version 5** im ausgelieferten Atlas: 49 Kernblöcke
unverändert in 1024 px unter `boden/r1`, 1109 Ringblöcke in 512 px unter
`boden/r1-512`. `welt.js` lädt je Block die passende Auflösung, hält nur einen
Nahring von 160 Ring-Layern (213,33 MiB) und gibt entfernte Blöcke wieder frei.
Der Übergang zum Radar hängt von der Kameradistanz ab; die Grenze des Gesamtfeldes
ist bei 8–10 Einheiten pixelgleich zum Radar. `check_welt.js` ist vollständig grün
(90 ok, 0 FAIL, „all checks passed“).

## Auslieferung

Quelle: `~/.cache/llb-boden-back/gebiet/` (1024/r1, 512/r1, `kernbloecke.json`).
Schreibweg: `python3 experimente/weltkarte/3d/build_welt.py` (ohne Flags; der
Standard nimmt jetzt `gebiet` als Boden und `objekte-bruchtal-20261212` als
Objektpaket).

| Ablage | Inhalt | Blöcke | Auflösung | WebP |
| --- | --- | ---: | ---: | ---: |
| `welt/boden/r1/` | Kern, bytegleich zu v4 | 49 | 1024 px | 10,93 MiB |
| `welt/boden/r1-512/` | Ring | 1109 | 512 px | 25,55 MiB |
| `welt/boden/version.json` | Version 5, Quellen, Zähler | — | — | — |
| `welt/boden/r1-v4/` | Sicherung des vorherigen Stands (49 + meta + version) | 49 | 1024 px | 11 MiB |

Prüfung der Ablage: 49/49 Kernblöcke bytegleich zur Quelle und zu `r1-v4`
(SHA-256), 1109/1109 Ringblöcke bytegleich zur Quelle, keine fehlende Datei.
Der Guard `ground_guard()` ließ v5 über v4 zu; die Sicherung entstand vor dem
Überschreiben. `serve_welt.py` liefert beide Ordner statisch:

| Anfrage | Status | Bytes |
| --- | ---: | ---: |
| `/boden/r1/117_119.webp` | 200 | 96.600 |
| `/boden/r1-512/116_95.webp` | 200 | 21.042 |
| `/boden/r1-512/136_110.webp` | 200 | 46.372 |
| `/boden/r1/999_999.webp` | 404 | 460 |

Der Boden-Guard verlangt weiter Version 5; ein älterer Bake bricht ohne
`--boden-erzwingen` ab. Der neue Ordner `/boden/r1-512/` wird vom Handler
(`/boden/r<region>(-<auflösung>)?/…`) auf `boden/r1-512` abgebildet.

## Viewer

- **Zwei Auflösungen:** Kern 1024, Ring 512, je eine `TEXTURE_2D_ARRAY`.
  Eine `R16UI`-Maskentextur (33 × 67 Zellen) trägt je Block `layer+1` (Kern)
  bzw. `0x8000|layer+1` (Ring); `0` heißt Radar. Eine `R8`-Kantentextur trägt
  die Distanz zum Feldrand und blendet die äußersten ~2 Blöcke weich zum Radar.
- **Mipmaps je Block auf der CPU:** Eine Texturarray kann die Mipmap eines
  einzelnen Layers nicht neu erzeugen; `generateMipmap` über den ganzen Pool
  würde bei jedem Block ruckeln. Jede 512er/1024er-Kachel wird einmal
  heruntergerechnet (Box-Filter) und levelweise hochgeladen.
- **Nahring:** Kapazität 160 Ring-Layer (213,33 MiB) und 49 Kern-Layer
  (261,33 MiB), zusammen **474,66 MiB** mit vollständigen Mipmaps (theoretisch
  aus Format und Layerzahl; es gibt keine portable GPU-Speicherabffrage).
  Geladen wird im Radius 5,3 Einheiten, freigegeben ab 6,4; der sichtbare
  Materialboden endet bei 4,6. Der Ring läuft im Flug bis 159/160 Layer, ohne
  p95-Verlust.
- **Blenden:** `weight = 1 - smoothstep(2,2; 4,6; Abstand zum Auge)`, zusätzlich
  die Feldrand-Kante aus der R8-Textur. Beide Faktoren multiplizieren; es gibt
  keine harte Linie an der Geladengrenze, weil sie jenseits 4,6 liegt und
  freigegeben wird, wenn sie unsichtbar ist.
- **Schalter:** „Materialboden testen“ ist Standard aus (`localStorage:
  mql.welt.materialboden`). Aus gelöscht = keine Texturen, kein Request.
  Nach dem Einschalten wird die erste Required-Menge als Einheit eingeblendet
  (250 ms), danach streamt der Ring nach.
- **Nur Region 1:** Andere Regionen haben keinen Boden-Bake; der Schalter bleibt
  dort deaktiviert. Ein Regionswechsel gibt beide Texturarrays frei.

## Nachweis

`NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/check_welt.js`
gegen den lokalen Server: **90 ok, 0 FAIL, „all checks passed“**
(`~/.cache/llb-boden-back/gebiet/atlas-live/check-welt-final.log`).

Neue Prüfungen in `check_welt.js`:

- ausgeschaltet: `aria-pressed=false`, `state.ground === null`, **0** Boden-Requests;
- Kern: alle 49 Kernblöcke geladen (`core.loaded = 49/49`, `resolution [1024,512]`);
- Ring: Ringblöcke strömen in den Nahring (`ring.loaded = 85/160`);
- beide Auflösungen über HTTP (`/boden/r1/` und `/boden/r1-512/`, 134 Requests);
- Zeichnen nur im Nahring (15 Ground-Draws);
- kein WebGL-Fehler;
- Freigabe außerhalb: Kamera 24 Einheiten versetzt → `core 0`, `ring 0`,
  134 Freigaben;
- Schalter aus löscht die Texturen;
- Zustand überlebt Reload (an lädt wieder, aus lädt nichts: 0 neue Requests).

## Messungen

### Geladene Blöcke und GPU-Speicher

Allokiert: Kern 49 × 5,333 MiB = **261,33 MiB**, Ring 160 × 1,333 MiB =
**213,33 MiB**, zusammen **474,66 MiB** (plus 4,4 KB Maske und 2,2 KB Kante).

| Ansicht | Kern geladen | Ring geladen | belegt MiB |
| --- | ---: | ---: | ---: |
| Bree 1,5 (Prüfpose) | 49/49 | 85/160 | 374,7 |
| Bree 1,5 (Bildpose) | 48/49 | 78/160 | 360,0 |
| Bree 3 | 37/49 | 77/160 | 300,0 |
| Kern→Ring 3 / 4,5 / 6 | 49 / 49 / 49 | 92 / 89 / 93 | 384 / 380 / 385 |
| Hobbingen 1,5 | 0/49 | 114/160 | 152,0 |
| Feldrand 8 / 10 | 0 / 0 | 0 / 0 | 0 |

Im Flug (Zickzack, volle Ringnutzung): Kern max. 44, Ring max. **159/160**,
zusammen max. 446,7 MiB belegt. Der Kern wird also nicht blind vorgehalten,
sondern nur im Nahbereich; die Kapazität bleibt für den Sprung in den Kern
reserviert.

### Ladezeit

Vom Einschalten bis Required-Menge geladen und keine Requests/Uploads mehr
(inkl. Warten auf ruhiges Gelände), je Ansicht:

| Ansicht | ms |
| --- | ---: |
| Bree 1,5 | 2.189 |
| Bree 3 | 1.971 |
| Kern→Ring 3 / 4,5 / 6 | 2.273 / 2.217 / 2.232 |
| Hobbingen 1,5 | 1.977 |
| Feldrand 8 / 10 | 958 / 952 (nichts zu laden) |

Erstes Bild der Seite mit Gelände + ersten Objekten: 2.389 ms; nach einem
Regionwechsel 4.140 ms (`check-welt-final.log`).

### Bildrate im Flug

Zickzack im Feld, 4 Einheiten/s, 20 s, 1400 × 1000, gleiche Startpose:

| | p50 | p95 | max | Draws Ø / max | Ground-Draws Ø | Kern Ø / max | Ring Ø / max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ohne Schalter | 16,7 | **18,5** | 66,6 | 110 / 152 | 0 | 0 | 0 |
| mit Schalter | 16,7 | **18,5** | 66,6 | 110 / 152 | 25,6 | 13,9 / 44 | 111 / 159 |

Kein p95-Verlust bei vollem Ringbudget. Zum Vergleich der dokumentierte
Objektflug aus `check_welt.js`: 267 Draws (101 Gelände + 168 Objekte),
p95 **18,6 ms** mit Objekten gegen 18,2 ms ohne. Der frühere Stand lag bei
267 Draws / p95 18,5 ms. Ein einzelner Ausreißer von 66,6 ms liegt in beiden
Läufen (Upload/GC), nicht im Boden.

### Kantenmaß im Atlasbild

Methode wie `~/.cache/llb-boden-grenze/auswerten.py`: 200 px quer × 240 px
entlang, Mittel |ΔRGB| des Schalterpaars. Zusätzlich an der Kern→Ring-Naht,
wo beide Seiten Boden sind, der lokale Stufensprung (6/18/30 px quer) und eine
Kontrolle 120 px entlang der Naht.

| Ansicht | 200-px-Streifen Mittel | p95 | max | innen | außen |
| --- | ---: | ---: | ---: | ---: | ---: |
| Feldrand 8 (horizontal) | **0,000** | 0,000 | 0,000 | 0,000 | 0,000 |
| Feldrand 10 | **0,000** | 0,000 | 0,000 | 0,000 | 0,000 |

Die Bilder `feldrand-8-mit`/`-ohne` und `feldrand-10-mit`/`-ohne` sind
**pixelgleich** (PIL-Differenz ohne Bounding-Box). Die Grenze des Gesamtfeldes
erscheint bei 8–10 Einheiten nicht.

Kern→Ring-Naht (Schalter an, beide Seiten Boden): Stufensprung bei 3 Einheiten
**5,90** (6 px), 12,76 (18 px), 24,61 (30 px); Kontrolle 11,84. Bei 4,5:
5,93 / 30,59 / 46,51, Kontrolle 14,97. Bei 6: 10,38 / 35,75 / 33,77,
Kontrolle 20,42. Der Sprung direkt an der Naht ist der kleinste der Reihe; die
Naht hebt sich nicht heraus (der Anstieg mit dem Abstand ist Geländerelief).
Die Datenmessung der Ablage nennt Kern↔Ring 0,53 Median / 2,11 Maximum gegen
Radar 1,31 / 8,11; das ist die belastbare Zahl für den Tonanschluss.

Der Schalter-Streifen bei Kern→Ring 3 ist 15,77 (Material gegen Radar im
Streifen, keine Naht); bei 4,5 nur noch 0,76 (innen 1,52, außen 0,004), bei 6
0,000 im Streifen. Das ist der Abstandsfade, kein Band.

## Bilder

Alle unter `~/.cache/llb-boden-back/gebiet/atlas-live/`, je `-mit` (Schalter an)
und `-ohne` (Radar); Gebäude, Bäume, Requisiten und Schatten aus, Canvas ohne
DOM-Overlay.

| Bild | Was es zeigt |
| --- | --- |
| `bree-1p5-mit/-ohne` | Bree bodennah, Kern 1024; im Vordergrund Material, hinten Radar |
| `bree-3-mit/-ohne` | Bree bei 3 Einheiten; gleicher Übergang |
| `uebergang-3-mit/-ohne` | Kern→Ring bei 3 Einheiten Auge–Naht, Blick nach Osten |
| `uebergang-4p5-mit/-ohne` | dasselbe bei 4,5; Material fast am Rand des Sichtbands |
| `uebergang-6-mit/-ohne` | dasselbe bei 6; Naht im Radar, Material nur unten am Bildrand |
| `hobbingen-1p5-mit/-ohne` | Hobbingen/Auenland, nur Ring 512 |
| `feldrand-8-mit/-ohne` | Feldrand 8 Einheiten horizontal außerhalb; pixelgleich |
| `feldrand-10-mit/-ohne` | Feldrand 10 Einheiten; pixelgleich |
| `feldrand-1p5-mit/-ohne` | Zusatz: 1,5 Einheiten außerhalb, ein Feldblock geladen; Differenzbild breit und ohne Linie oder Quadrat (Randfade der R8-Textur) |

Zahlen: `bilder.json`, `messung-atlas.json`, `flug-zickzack.json`,
`flug-zickzack-ohne.json`, `flug-mit.json`. Skripte: `atlas_bilder.js`,
`auswerten_atlas.py`, `messe_flug3.js`, `messe_flug4.js`, `messe_flug2.js`.

## Offene Punkte

- **Sichtbarer Materialradius 4,6 Einheiten.** Ab 6 Einheiten Abstand zum
  betrachteten Punkt ist dort kein Material mehr sichtbar; nur der bodennahe
  Streifen unter der Kamera kann noch Material zeigen. Am Feldrand sind die
  Schalterbilder bei 8 und 10 Einheiten paarweise pixelgleich. Das folgt aus dem
  Ringbudget: 160 Layer × 1,333 MiB = 213,33 MiB. Wer den Materialboden weiter
  sehen will, muss die Kapazität erhöhen: 16 Layer ≈ 21,3 MiB ≈ 0,35 Einheiten
  mehr Radius bei gleicher Dichte. 300 Layer wären ~400 MiB nur für den Ring.
- **Chroma-Ränder im 512er Ring an harten Wasserflächen.** Am Fluss bei
  Hobbingen und am See östlich von Bree zeigen die ausgelieferten 512er-WebP
  rote/blaue 1-px-Säume (WebP 4:2:0 an der Wassermaske). Das steckt in den
  gelieferten Daten, nicht im Viewer; die 1024er-Kernblöcke zeigen es weniger.
  Bei Bedarf Wasserflächen mit höherer Qualität oder ohne Chroma-Subsampling
  neu backen.
- **Objektpaket.** Der Standard von `build_welt.py` nimmt jetzt
  `~/.cache/llb-weltkarte-3d/objekte-bruchtal-20261212` (6 Klassen inkl.
  Requisiten/Türen und die `-opaque`-Farbvarianten). Das ältere `objekte` hat
  nur 4 Klassen; mit ihm scheitern die Objektprüfungen (Requisiten/Türen) und
  die Bruchtal-Farbprüfung. Der Pfad ist ein datierter Cache-Ordner; ein
  späterer Aufräumschritt muss ihn erhalten oder den Standard mitziehen.
- **Ein Lauf mit toter Serversitzung.** Ein Checklauf direkt vor dem finalen
  lief in den 3.600-s-Timeout des Servers und meldete p95 33,3 ms; nach
  Serverneustart war der Lauf grün (p95 18,6 ms). Die Zahl ist kein
  Bodenbefund, sondern die Folge der abgerissenen Verbindung.
- **Nur ein Bodenbake für Region 1.** Andere Regionen bleiben Radar; der
  Schalter ist dort deaktiviert. Eine Ausweitung braucht neue Bakes und eine
  Kapazitäts-/Radiusentscheidung je Region.
