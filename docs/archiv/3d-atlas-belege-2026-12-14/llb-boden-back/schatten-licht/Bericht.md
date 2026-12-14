# Schatten und Licht im Welt-Viewer — Umsetzung und Abnahme (2. Durchgang)

Stand 13.12.2026, Arbeitsordner `/Users/adrian/Developer/Lotro/lotro-log-book-weltkarte`,
Zweig `experiment/weltkarte`. Ein Schreiber am laufenden Server auf **8840**
(`serve_welt.py`, Dokumentwurzel `~/.cache/llb-weltkarte-3d/welt`). Kein Commit, kein
Push, keine Veröffentlichung, kein zweiter Server.

Alle Zahlen sind gemessen bzw. aus Record-Werten gerechnet. Skripte `probe/`, Bilder
`bilder/`, Rohwerte `messung/`.

## 0. Was der erste Durchgang falsch gemacht hat

Die im ersten Durchgang gemeldete „Verbesserung" der Schatten war ein Fehler in meinem
PCF, kein Kronengewinn. **Die fünf Abgriffe lagen `Ausdehnung` Texel auseinander
statt einem**: `uShadowParams.z` ist der Welttexel (Ausdehnung/Texelzahl), der
UV-Versatz einer Tiefenkarte ist aber `1/Texelzahl`. Mit Ausdehnung 12 lagen die
Taps also 12 Texel (0,070 Welteinheiten ≈ 32 Bildpunkte) auseinander, mit 30 waren es
30 Texel (≈ 80 Bildpunkte). Fünf so weit verteilte Stichproben ergeben genau das
beobachtete periodische Streifenmuster über die ganze Wiese. Meine Deutung als
„Blattkarten-Schatten" war falsch.

Beleg (Fenster 160×100 um (831,673), Schattenbeitrag = Bild mit Schatten minus Bild
ohne Schatten, Autokorrelation in Pixel-Schritten):

| Stand | Nachbarabstand (Hochpass) | Autokorrelation 4/8/12/16/20/24 px |
|---|---:|---|
| alt (a8c83a89) | 3,69 | 237,9 / 196,5 / 145,5 / 93,4 / 45,4 / 12,8 — monoton fallend |
| verworfen (**Bug**) | **5,02** | 82,1 / 51,2 / 34,2 / 35,5 / **29,1** / 22,3 — Nebenmaximum bei 16–20 px |
| neu (korrigiert) | 4,11 | 250,1 / 209,3 / 158,5 / 104,8 / 55,0 / 21,2 — wie alt |

Der Kandidat (c) aus der Aufgabe war damit der richtige — nur nicht als „2,7-px-Texel
erzeugt ein Muster", sondern als falsch skalierter Filterschritt. Die Kandidaten (a),
(b) und (d) sind ausgeschlossen:

- **(a) Shadow-Acne:** Das Gelände ist kein Werfer (nur Objekte und alphagetestete
  Vegetation zeichnen in die Tiefenkarte), ein leeres Texel liefert `1.0` und damit
  „beleuchtet". Zusätzlich ist die Streuung der Wiese mit abgeschaltetem Schatten in
  beiden Ständen **bitgleich** (Nachbarabstand 3,25 / Standardabweichung 11,82 in
  beiden) — kein Selbstschatten.
- **(b) Randausblendung:** Sie war im verworfenen Stand eine glatte `smoothstep`-Rampe
  und kann kein periodisches Muster erzeugen; im Fleckenfenster (±1,5 Einheiten um
  das Ziel) liegt sie außerhalb. Sie ist im Endstand ohnehin nicht mehr enthalten.
- **(d) Projektion ≠ `uShadowCenter`:** Im verworfenen Stand war die Kaskade
  durchgehend 12 (Protokoll `active:0, extent:12, applied:true`); ein Wechsel mitten
  im Bild fand nicht statt. Das Muster blieb auch bei fest erzwungener Kaskade.

## 1. Schatten — Endstand

**Eine Kaskade, Ausdehnung 30, 9-Tap-PCF im Texel der Karte** — also die alte
Kaskadenwahl, wie in der Aufgabe als Rückfall erlaubt. Der Fehler ist behoben, die
Filterung ist jetzt an `1/textureSize` gebunden statt an die Zahl 2048, und
`uShadowSingle` überspringt den zweiten, im Ein-Kaskaden-Betrieb identischen
Abgriffsatz (9 statt 18 Tiefenabgriffe je Fläche, gleiches Bild).

```js
cascades: [ { extent: 30, refresh: 4.5 } ], active: 0, count: 1
```

### 1.1 Warum nicht die Nahkaskade (gemessen, nicht vermutet)

Mit korrigiertem PCF wurde die Nahkaskade (12 Einheiten, 0,0059 Welteinheiten je
Texel, Hysterese 3,4/4,2) erneut gerendert — `bilder/vergleich-kaskade.png`, gleiche
Kamera, Spalten alt / Kaskade 30 / Kaskade 12:

- **Kein Streifenmuster mehr** (Autokorrelation wie alt), die Wiese zwischen den
  Bäumen ist sauber.
- Aber: die Krone besteht aus wenigen großen alphagetesteten Karten. Bei 2,7 px je
  Texel wird jede Karte einzeln sichtbar; ihre Schatten liegen als **abgelöste
  Rechtecke** über der Wiese (Beitragsbild `bilder/_schattenanteil-neu.png`), weil die
  Karten 2–6 Einheiten hoch stehen und die Sonne flach einfällt (Versatz ≈ 1,6 × Höhe).
  Das ist keine begrenzte Kronenschattierung mehr, sondern „Schatten ohne Baum".
- Bei 30 Einheiten (6,6 px je Texel) verschmelzen die Karten zur geschlossenen,
  begrenzten dunklen Fläche — das Bild, das abgenommen ist.

Nahkaskade also zurückgenommen; die Alternative wäre ein Kronen-Proxy als Werfer
(eigenes Mesh, nicht Teil dieses Auftrags).

### 1.2 Beleg, dass der Schatten unverändert ist

- Schattenkanten an den drei Flecken (Anzahl starker Gradienten im 160×100-Fenster):

| Flecken | alt | neu |
|---|---:|---:|
| (943,335) | 10.114 | 10.435 |
| (831,673) | 5.516 | 5.730 |
| (425,362) | 7.213 | 7.163 |

- Pixel-Differenz alt↔neu im Fleckenfenster (831,673): Mittel |Δ| **1,25**, p95 10,
  Max 24 — und das ist die Lichtänderung auf Belaubung und Radar fläche, nicht der
  Schatten: mit abgeschaltetem Schatten sind die beiden Wiesenflächen **bitgleich**
  (3,25 / 11,82 in beiden Ständen).
- `bilder/_diff-final.png`: die Differenz liegt auf Bäumen, Häusern und Requisiten
  (Lichtformel), der Boden ist schwarz.

## 2. Licht (unverändert aus dem ersten Durchgang, abgenommen)

Himmelsprofil `1A000000` (BreelandDefault), Zeit-Schlüssel t = 0,31:

| Feld | Wert |
|---|---|
| Ambient-Skalar / -Farbe | 0,20 · (226,230,240)/255 |
| Richtungslicht Intensität / Farbe | 0,55 · Weiß |
| Hemisphärische Farbe | (226,230,240), Ober- = Unterseite → Differenz (0,0,0) |
| Nebelfarbe | (97,118,138) |

`lit = albedo · (ambient + hemi·n.y + N·L·sun)`, `color = lit + lit`, Nebel danach;
das gebackene Radar-Gelände wird dafür nach sRGB dekodiert und wieder kodiert
(Zeile 5656). Sonnenwinkel (Record 15/150) und Nebelreichweite (300/2500) bleiben
wie gehabt die kalibrierten Atlaswerte — im Bericht des ersten Durchgangs begründet.

## 3. Abnahme

### 3.1 Kameras (gleich für vorher und nachher)

| Punkt | x | z | Höhe | Abstand | pitch | yaw |
|---|---:|---:|---:|---:|---:|---:|
| bree-1.5 | −51,22 | −30,64 | 1,1 | 1,5 | 0,42 | 0,35 |
| bree-3 | −51,22 | −30,64 | 1,1 | 3 | 0,42 | 0,35 |
| bree-8 | −51,22 | −30,64 | 1,1 | 8 | 0,42 | 0,35 |
| bree-pruef (RGB) | −49 | −29,65 | 1,1 | 2,4 | 0,62 | 0 |
| flecken (Vergleich) | −49 | −29,65 | 1,1 | 2,4 | 1,36 | 0 |
| altano-1.5 (Region 3) | −12,8 | −73,6 | 1,1 | 1,5 | 0,42 | 0,35 |

Die Fleckenkamera ist die der Vorlage (`bree-flecken/live.json`). Alt-Anórien ist
Block 63_167 (Pelennor).

### 3.2 Bilder

- `bilder/vergleich-bree-1.5.png`, `-bree-3.png`, `-bree-8.png`,
  `-bree-pruef.png`, `-flecken.png`, `-altano-1.5.png` (je vorher über nachher)
- `bilder/vergleich-flecken-punkte.png` — die drei Flecken 4×, oben vorher, unten
  nachher
- `bilder/vergleich-kaskade.png` — alt / Kaskade 30 / Kaskade 12 an den drei Flecken
- `bilder/_diff-final.png`, `bilder/_schattenanteil-neu.png`,
  `bilder/_schattenanteil-alt.png` — Belege zur Ursache
- `bilder/vergleich-bree-pruef-ohne.png`, `-flecken-ohne.png` — Schatten aus

### 3.3 Wiese und Kronen (hartes Kriterium)

Fenster (760,650)–(900,700) um (831,673), Graustufen:

| Stand | Nachbarabstand | Standardabweichung |
|---|---:|---:|
| alt, Schatten an | 3,69 | 19,79 |
| **neu, Schatten an** | **4,11** | **20,55** |
| alt, Schatten aus | 3,25 | 11,82 |
| **neu, Schatten aus** | **3,25** | **11,82** |
| verworfen (Streifen) | 5,02 | 16,03 |

Heißt: mit Schatten kostet die Wiese 0,86 (neu) gegen 0,44 (alt) Hochpass — der
Unterschied ist eine Objekt-LOD-Stufe zwischen zwei Läufen (derselbe alte Stand
lieferte in zwei Läufen 57 bzw. 58 Objekt-Draws und 411.684 bzw. 411.418 Dreiecke);
die Autokorrelation ist in beiden Ständen monoton fallend, ohne Nebenmaximum. Das
periodische Muster ist weg, die Wiese liegt auf dem Niveau des alten Stands.

Bilder bei (831,673) und (943,335): `vergleich-flecken-punkte.png` — Rauten wie im
alten Stand, dazwischen freie Wiese, keine Schraffur.

### 3.4 Bildrate

Die Maschine war während der Messreihen stark belastet (Load Average 9,1,
WindowServer 40 %), deshalb zuerst der saubere Lauf (`probe/gpu.js`, beide Fassungen
nacheinander, dieselbe Sitzung, 3 s je Kamera):

| Punkt | p50 alt → neu | p95 alt → neu | Bilder/3 s alt → neu |
|---|---|---|---|
| bree-1.5 | 16,7 → 16,7 | 17,6 → 17,7 | 178 → 180 |
| bree-3 | 16,7 → 16,7 | 33,4 → 33,4 | 160 → 161 |
| bree-8 | 16,7 → 16,7 | 17,6 → 17,6 | 181 → 180 |
| bree-pruef | 16,7 → 16,7 | 17,5 → 17,6 | 180 → 180 |
| flecken | 16,7 → 16,7 | 17,6 → 17,6 | 181 → 180 |
| altano-1.5 | 16,7 → 16,7 | 17,6 → 17,7 | 181 → 176 |

p50 identisch (16,7 ms), p95 Δ ≤ 0,1 ms, **p95 ≤ 18,6 ms** überall außer `bree-3`,
wo **beide** Stände bei 33,4 ms liegen (der 30-Hz-Raster, nicht die Änderung).
|Δfps| ≤ 0,7 (eine Bildlücke im 3-s-Fenster, Auflösungsgrenze bei 60 Hz).

Drei weitere gepaarte Runden (`probe/accept.js paar`, `messung/paar.json`) fielen
unter Last zwischen 20 und 60 fps und zeigen keine Richtung (Runde 1: neu langsamer,
Runde 3: neu schneller, jeweils bis Faktor 2) — sie belegen die Last, nicht den Code.
Sachlich ist der Endstand ohnehin der billigere: gleiche Szene, gleiches Kernelfenster,
9 statt 18 Schattenabgriffe je Fläche; teurer ist nur die sRGB-Umrechnung des
gebackenen Geländes (2 `pow` je Fragment).

### 3.5 Draws, Instanzen, Dreiecke

Gleich in allen sechs Punkten, z. B. bree-1.5 205 / 2359 / 895.072 (Objekte) und
354 / 152.667 (Live-Gelände), bree-8 212 / 2973 / 577.853 und 679 / 302.088,
flecken 58 / 693 / 411.418 und 258 / 121.996, altano-1.5 185 / 2921 / 818.220 und
345 / 225.912, bree-pruef 91 / 1326 / 568.433 und 484 / 222.568.

### 3.6 Grasfarbe (RGB, Schatten aus, gleiche Rechtecke wie `licht-und-gras`)

| Fläche | vorher | nachher | Δ |
|---|---|---|---|
| vorn_links 0 | 81,2 91,6 53,2 | 76,3 87,9 40,5 | −4,9 −3,7 −12,7 |
| vorn_links 1 | 88,4 81,5 51,8 | 87,8 81,0 50,9 | −0,6 −0,5 −0,9 |
| vorn_mitte 0 | 87,9 93,6 65,7 | 84,8 91,4 57,8 | −3,1 −2,2 −7,9 |
| vorn_mitte 1 | 81,8 90,3 54,8 | 74,0 83,7 37,6 | −7,8 −6,6 −17,2 |
| vorn_rechts 0 | 80,4 80,4 53,7 | 76,0 76,5 45,0 | −4,4 −3,9 −8,7 |
| vorn_rechts 1 | 94,2 101,5 61,6 | 94,6 102,0 61,5 | +0,4 +0,5 −0,1 |
| mitte 0 | 87,8 101,5 60,5 | 87,0 101,3 57,1 | −0,8 −0,2 −3,4 |
| mitte 1 | 87,0 96,5 56,0 | 86,2 96,1 52,4 | −0,8 −0,4 −3,6 |

Farbton Δ ≤ 1,6° (Abnahme des Lichtteils, unverändert). Auf reiner Bodenfläche
(`vorn_rechts 1`) ist das Bild gleich; die übrigen Rechtecke enthalten Bäume und
Häuser, wo der Objektpass jetzt die Client-Formel ohne den erfundenen Zusatz
(0,015;0,015;0,02) rechnet.

## 4. Stand, Rücknahme, Zeilen

- Geändert: nur `experimente/weltkarte/3d/welt/welt.js` (nicht versioniert) und die
  ausgelieferte Kopie `~/.cache/llb-weltkarte-3d/welt/welt.js`.
- Alter Stand gesichert: `welt-vorher-a8c83a89.js`, `welt-ausgeliefert-vorher.js`
  (`a8c83a8983d0406948b18ee093ae3f0547caad020b20b06324ffd43d82d53543`).
- Neuer Stand: `1acd2e95c84e09b0c51836932a8eee02206383b393d0acd61bfaefe7a2282b96`
  (Repo und ausgelieferte Kopie gleich).
- Zwischenstände zur Nachvollziehbarkeit: `57c65990` (Rückfall ohne UV-Korrektur),
  `e4d1f1c3` (Nahkaskade mit korrigiertem PCF, verworfen).
- `git status --short` vor und nach der Arbeit gleich; `experimente/weltkarte/3d/` ist
  als Ganzes nicht versioniert.

| Stelle | Zeile |
|---|---:|
| `state.shadow` (eine Kaskade, 30) | 106–130 |
| `SKY`, `AMBIENT`, `SUN` | 257–274 |
| Radar-Gelände: Lichtterm, `srgbZuLinear`/`linearZuSrgb` | 5522–5662 |
| `shadowTap` Gelände / Live / Objekte | 5599 / 5920 / 6377 |
| `vec2 step = 1/textureSize` | 5607 / 5927 / 6385 |
| Objektpass: Client-Lichtformel | 6421–6430 |
| `updateShadow`, `bindShadowUniforms` | 6702, 6746 |

Prüfskripte: `probe/accept.js` (Bilder, RGB, fps), `probe/gpu.js` (sauberer
p50/p95-Lauf), `probe/diag.js`, `probe/diag2.js` (Kaskadenvergleich),
`probe/kennzahlen.py`, `probe/bogen.py`.

## 5. Offen

- Sonnenwinkel (15/150) und Nebelreichweite (300/2500) weiter nicht übernommen.
- Kein Profilwechsel je Region/Zeit.
- Kronen bleiben aus Karten; eine feinere Kaskade braucht einen Kronen-Proxy als
  Werfer, sonst zerfallen die Schatten in abgelöste Rechtecke (§ 1.1).
