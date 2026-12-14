# Zweite Farbtextur der Häuser: Umsetzung

13.12.2026 · Worktree `experiment/weltkarte` · nichts committet, 8840 nicht angefasst.
Neuer Stand läuft auf **127.0.0.1:8860** (`~/.cache/llb-zweitefarbe/welt`), der alte zum
Vergleich read-only auf **8861** (`~/.cache/llb-weltkarte-3d/welt`).
Grundlage: `Bericht.md` im selben Ordner.

Ergebnis in drei Sätzen: Der Export nimmt die zweite Farbe als eigenen Slot samt
UV-Parametersatz mit, der Pool legt sie in ein eigenes 256-px-Array, der Objekt-Shader
multipliziert sie mit der Albedo. Draws und Dreiecke bleiben gleich (2.148 / 238 /
569.074), die GPU-Texturen wachsen um 6,33 MiB, der Download um 227 kB. Am Bild kommt
**1,0** dem Spielbild näher; **0,5** lässt das Haus praktisch unverändert, und die
Messung spricht dafür, dass der offene UV-Parameter ein **Versatz** ist, keine Skalierung.

## 1. Was jetzt im Code steht

| Schritt | Datei:Zeile | Was passiert |
|---|---|---|
| Slots der Stufe lesen | `experimente/weltkarte/3d/build_objekte.py:1158` `stage_properties` | Property-Liste der Materialstufe defensiv: `0BB8` Albedo, `0BB9` zweite Farbe, `0BC3` Normal, dazu die UV-Triples `03E8/03EB/03EC`. Ein unplausibler Kopf bricht den Durchlauf ab, statt das Material zu verlieren. |
| Surface-Gruppe → Textur | `build_objekte.py:1206` `surface_group_record` | Aus dem alten Schleifenrumpf herausgezogen, damit die zweite Farbe denselben geprüften Weg nimmt (Kopfprüfung, Mip-Kette, Record, Decode). |
| Slot zuordnen | `build_objekte.py:1306` | `0BB9` wird aus `weitere` herausgenommen und als `zweiteFarbe` geführt (Gruppe, Textur-DID, Format, Auflösung, `uvParameter`). Fehlt die Gruppe in der Stufenliste, wird sie über die Property selbst gelesen (der Fall, den der Bericht für `0BC3` bei `3100740F` nennt). |
| Bild schreiben | `build_objekte.py:1795` | `-zweitefarbe.webp`, immer RGB, Kante `SECOND_TEXTURE_EDGE = 256` (`:1155`). Der Albedo-Deckel `--textur-max 512` bleibt unberührt. |
| Bericht | `build_objekte.py:1975`, `:2190` | `zweiteFarbeDateien`, `zweiteFarbeBytes`, `materialienMitZweiterFarbe`, `groesse.zweiteFarbeWebpBytes`. |
| Pool | `build_welt.py:617`, `:642`, `:644`, `:726` | Eigene Liste `zweitefarben` (Index 0 = Weiß), je Material `z` (1-basiert) und `zr` (Kachelung), `textureSize = [256, 128, 256]`, `POOL_FORMAT = 11` (`:374`). |
| Array | `welt/welt.js:964` `createObjekteZweitArray` | Eigenes `SRGB8_ALPHA8`-Array 256², Schicht 0 weiß, Mips, REPEAT. |
| Nachladen | `welt/welt.js:1000`, `:1058` | `ensureObjekteZweitTexture`/`uploadObjekteZweitTexture`; der Upload teilt sich den Pfad mit der Albedo (`uploadObjekteArrayTexture`). |
| Vertex | `welt/welt.js:2116` | 16 float je Vertex (64 B statt 52): + `aLayer2` (48) und `aRepeat2` (52..59), Tinte bei Byte 60. |
| Shader | `welt/welt.js:6605`, `:6698` | `aLayer2/aRepeat2` rein, `flat vLayer2`; `uv2 = vUV / max(vRepeat2,1) * uZweitfarbeSkala`, `albedo = texel.rgb * zweit.rgb * vTint` (Client: `ps_r1.xyz * ps_r2.xyz`, danach × Vertexfarbe). |
| Schalter | `welt/welt.js:25`, `:105`, `:1963` | `?zweitefarbe=1.0` (Standard) `| 0.5 | 0 | 2.0`; `uZweitfarbeAn` 0 schaltet die Multiplikation ab, `setZweiteFarbe(scale, on)` macht dasselbe ohne Reload für die Prüfung. |
| Prüfskripte | `3d/probe_zweitefarbe.js`, `probe_zweitefarbe.py`, `probe_zweit_speicher.js`, `probe_zweit_varianten.js`, `probe_zweit_kamera.js` | Bilder, Wandmessung, Speicher vorher/nachher, UV-Varianten im Browser (page.route, nichts auf Platte). |

## 2. Export: was er jetzt mitnimmt

Voller Lauf über alle Regionen (`build_objekte.py --alle-regionen`, 223 s Scan):

- 1.432 Materialien, **38 mit zweiter Farbe**, **18 verschiedene Texturen**, zusammen
  **227.180 B** WebP (0,2 MB).
- Der Materialsatz ist derselbe wie im ausgelieferten Pool (1.432 / 1.374) — die
  Zahlen des Berichts (18 Texturen, 46 Referenzen) treffen die 18 Texturen genau,
  die Referenzzahl liegt hier bei 38 Materialien.

Die vier Hausmaterialien:

| Material | zweite Farbe | Original → Export | `03EC` |
|---|---|---|---|
| `31005ADA` Fassade/Dach | `41133962` | 256×1024 DXT1 → 64×256, 2.044 B | 0,5 |
| `31005AD9` flacher Stein | `41133C14` | 512² DXT1 → 256², 15.442 B | 0,5 |
| `31005B04` Sockel | — | — | — (`03E8` = 0) |
| `31005B07` Fenster | — | — | — (`03E8` = 0) |

**Korrektur zum Bericht, mit Rohbytes belegt:** die Stufe `30006379` (flacher Stein) trägt
`03EB` = 0,5 und `03EC` = 0,5, nicht 1,0/1,0/1,0. Payload von `03EB`:
`01 00000000 0000003f 00000000` (`~/.cache`-Probe `probe_uv.py`), `03E8` derselben Stufe
ist `0000803f` = 1,0. Für die Umsetzung ist das nur Metadatum, weil der Renderer die
Werte nicht anwendet.

Verteilung von `03EC` über die 38 Materialien: 0,5 (3), 0,38 (5), 0,8 (2), 3,0 (1),
5,0 (2), 10,0 (4), 30,0 (1), 100,0 (2), kein `03EC` (18). Die Spanne zeigt, dass der
Wert kaum eine reine „Skalierung der Textur“ sein kann.

## 3. Pool und GPU

| | vorher (Format 10) | nachher (Format 11) |
|---|---|---|
| Textur-Arrays | 763 + 613 Schichten | 763 + 613, dazu **19** zweite Farbe |
| GPU Texturen | 320.252.586,7 B (305,4 MiB) | 326.893.568,0 B (311,7 MiB) |
| davon zweite Farbe | — | **6.640.981,3 B (6,33 MiB)** |
| Vertexpuffer (Kamera, s. u.) | 36.205.292 B (Stride 52) | 43.206.560 B (Stride 64) |
| Download Texturen | 99.527.402 B | + 227.180 B |

19 Schichten × 256² × 4 B × 4/3 = 6.640.981 B — genau der erwartete Posten des Berichts
(„+6,3 MB“). Der Vertexpuffer wächst um 7.001.268 B (+19,3 %) für die geladenen Stufen
dieser Ansicht; das ist der Preis für `aLayer2`+`aRepeat2` je Vertex (52 → 64 B), nicht
für Dreiecke.

Gemessen mit `probe_zweit_speicher.js` gegen beide Server, gleiche Kamera:
`textureBytes`/`meshBytes` wie oben, `drawn` 2.148, `draws` 238, `triangles` 569.074 in
**beiden** Ständen identisch (`bilder/speicher.json`, `bilder-vorher/speicher.json`).

**Zwei Gegenproben, dass nur die zweite Farbe dazukommt:**

1. `bilder-vorher/haus-aus.png` (alter Stand, Format 10) und `bilder/haus-aus.png`
   (neuer Stand, `?zweitefarbe=0`) sind **pixelgleich** — Differenz 0 in allen drei
   Kanälen, 1440×1000. Die Änderung lässt den Albedo-Pfad unberührt.
2. Gegen den ausgelieferten Pool (`~/.cache/llb-weltkarte-3d/welt/objekte/pool.json`):
   `texturen`, `meshes` und `materialien` (ohne die neuen Felder `z`/`zr`) sind
   elementgleich (1.432 Einträge). Unterschied sind allein **171 zusätzliche
   Dekal-Blöcke** (Klasse `Dekal`) — die stammen aus dem Dekal-Export, der in dieser
   Arbeitskopie bereits vor meiner Änderung stand, nicht aus dieser Arbeit.

## 4. Abnahme am Bild

**Kamera.** Der Befund nennt keine Kamera, und die „bodennah“-Kamera aus
`probe_objektfarbe.js`/`_beweis.js` steht *neben* dem Haus und blickt davon weg (deshalb
zeigen ihre Bilder den Marktplatz). Hier ist das Haus selbst das Orbit-Ziel:
`0600083D` an `-51.50655/-30.12819` (nächstgelegene Platzierung zur Befundkoordinate
`-51.507/-30.128`), `yaw 0`, `pitch 0.02`, `dist 0.45`, `lift 0.04`, 1440×1000,
Kopfzeile/Werkzeuge/Minikarte ausgeblendet.

Bilder in `~/.cache/llb-boden-back/hausmaterial/bilder/`:

| Datei | Was es zeigt |
|---|---|
| `haus-aus.png` | zweite Farbe aus (Referenz „ohne“) |
| `haus-skala-1.0.png` | gleiche UV0, Faktor 1,0 (Seitenstandard) |
| `haus-skala-0.5.png` | Faktor 0,5 (der im Client gespeicherte Wert) |
| `haus-skala-2.0.png` | Kontrolle: die umgekehrte Lesart (UV ÷ 0,5) |
| `wand-strip.png` | die vier Wandausschnitte nebeneinander |
| `referenz-wand.png` | Spielbild-Ausschnitt (Fachwerk/Wand) aus `bree-client-vergleich/overview.jpg` |
| `maske-versatz-0-022-030-050-070.png` | Albedo × Maske bei Versatz 0 / 0,22 / 0,30 / 0,50 / 0,70 |
| `bilder-vorher/haus-aus.png` | derselbe Blick auf dem alten Stand (Format 10, ohne Slot) |

**Wandausschnitt** `(350, 530, 940, 700)` in allen vier Bildern, Mittelwert RGB,
Kontrast (Luma 10 %…90 %), Anteil geänderter Pixel gegen „aus“:

| Variante | Mittel RGB | Kontrast | geändert | Δ Mittel |
|---|---|---|---|---|
| aus | 85,0 / 81,5 / 60,4 | 109 | — | — |
| 0,5 | 85,0 / 81,5 / 60,4 | 109 | **0,0 %** | 0,0 / 0,0 / 0,0 |
| 1,0 | 79,1 / 74,3 / 55,9 | 109 | **39,8 %** | 5,9 / 7,2 / 4,6 |
| 2,0 | 73,8 / 68,0 / 49,7 | 80 | 40,8 % | 11,2 / 13,4 / 10,7 |
| Spielbild (Ausschnitt) | 92,6 / 88,6 / 75,2 | 73 | — | — |

Dazu die Dachfläche (eigener Ausschnitt, für den Farbton): Blau/Rot-Verhältnis
**Spiel 0,98**, aus 0,92, **1,0 → 0,99**, 2,0 → 0,86.

**Was die Werte sagen**

- **0,5 ist wirkungslos.** Beim Faktor 0,5 wird nur das weiße Feld der Maske abgetastet;
  im Wandausschnitt ändert sich kein einziges Pixel (0,0 %). Das Haus sähe aus wie ohne
  zweite Farbe — genau der Zustand, den der Bericht als Verlust beschreibt.
- **1,0 dunkelt das Fachwerk ab und neutralisiert das Dach.** 39,8 % der Wandpixel
  ändern sich, das Mittel fällt um 6,9 %, das Blau/Rot-Verhältnis des Dachs wandert von
  0,92 auf 0,99 und trifft damit das Spielbild (0,98). Der Nachteil: das Dach bekommt
  einen bläulichen Stich, den das Spielbild so nicht zeigt.
- **2,0 ist sichtbar falsch.** Das Blau der Maske legt sich als Band quer über die Wand,
  der Kontrast bricht von 109 auf 80 ein.

**Ergebnis: 1,0 kommt dem Spielbild näher, 0,5 nicht.** Der Standard bleibt deshalb 1,0.
Der Schalter `?zweitefarbe=0.5` bleibt erhalten, damit die Entscheidung am Bild
nachvollziehbar bleibt.

## 5. Der offene UV-Punkt: Versatz, nicht Skalierung

Die Maske trägt dieselbe Hausgliederung wie die Albedo (Dach / Fachwerk / Balken /
Schindeln), aber in anderer Höhenlage. Ich habe die Silhouette der Maske gegen das
goldene Fachwerk der Albedo korreliert (Kreuzkorrelation über den Streifen, Maximum über
einen vertikalen Versatz):

| Skalierung | bester Versatz | Korrelation |
|---|---|---|
| **1,0** | **+0,30** | **0,693** |
| −1,0 (Spiegel) | +0,20 | 0,690 |
| 1,5 | 0,00 | 0,609 |
| 0,5 | +0,65 | 0,596 |
| 0,25 | +0,83 | 0,546 |
| 2,0 | +0,60 | 0,179 |
| 4,0 | +0,30 | 0,147 |

Die Maske sitzt also bei **Skalierung 1 mit einem Höhenversatz von etwa +0,3** richtig:
Dach bleibt weiß, Fachwerk wird abgedunkelt, Balken bekommt den warmen Ton. Bei 1,0 ohne
Versatz (unser Standard) landet das blaue Band auf dem Dach — der einzige sichtbare
Fehler der Variante 1,0. Getestet im Browser ohne Dateiänderung
(`probe_zweit_varianten.js`: `a-uv`, `b-vflip`, `c-vflip2`, `d-vshift`, Bilder in
`~/.cache/llb-boden-heimlich/`): weder Spiegeln noch 2,0 noch ein Versatz von 0,22
treffen beides gleichzeitig.

**Damit ist der offene Punkt des Berichts (§5.1) enger, aber nicht geschlossen:** 0,5 ist
als Multiplikator ausgeschlossen, ein Versatz von ~0,3 passt. Was noch fehlt, ist der
Blick in den Vertex-Shader `2B000771` VS 00 auf die Register `c12`/`c13`: ob dort ein
Offset (zweite Konstante des Triples) steht, entscheidet die Sache. Bis dahin bleibt der
Renderer bei „gleiche UV0, Faktor 1,0“.

## 6. Grenzen und was nicht angefasst wurde

- Normalenmap und Auflösung: unverändert (Bericht §3.2/§3.3), eigener Posten.
- Albedo-Deckel (`--textur-max 512`), Alpha-Entscheidung und `weitere`-Metadaten: nicht
  verändert; die Normale bleibt in `weitere`.
- Doku: `experimente/weltkarte/README.md` beschreibt das Poolformat noch ohne
  `zweitefarben`/`z`/`zr` und `textureSize[2]` — dort arbeitet eine andere Sitzung, ich
  habe die Datei nicht angefasst. Das gehört beim nächsten Doku-Lauf nachgetragen.
- Kein Commit, keine Veröffentlichung, kein Schalter an 8840. Der alte Stand wurde nur
  lesend über einen eigenen Server (8861) verglichen.
- Der Exportdatensatz ist der heute gültige Regel-Stand (1.432 Materialien); die
  Weltkopie liegt unter `~/.cache/llb-zweitefarbe/welt`, nicht im Repo.

## Belege wiederlesen

- Export: `~/.cache/llb-zweitefarbe/objekte/manifest-texturen.json` (`31005ADA`,
  `31005AD9`), `bericht.json` (`texturen.zweiteFarbeDateien = 18`).
- Pool: `~/.cache/llb-zweitefarbe/welt/objekte/pool.json` (`format 11`, `zweitefarben`
  19 Einträge, `materialien[...].z/zr`).
- Bilder und Messung: `~/.cache/llb-boden-back/hausmaterial/bilder/` (`messung-haus.json`,
  `speicher.json`), alter Stand `bilder-vorher/speicher.json`.
- Rohbytes der UV-Triples: Probe `probe_uv.py` (Stufe `3000637A` und `30006379`).
