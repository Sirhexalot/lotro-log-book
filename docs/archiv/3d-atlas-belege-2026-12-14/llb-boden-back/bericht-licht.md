# Lichtmaske am Bodenbäcker — Prüfung, Lauf 2026-12-11

Skript: `experimente/weltkarte/3d/build_boden.py`, Modus `licht`
(`python3 experimente/weltkarte/3d/build_boden.py licht`).
Ergebnisse: `~/.cache/llb-boden-back/licht/`, Log `licht/lauf.log`.
`welt.js`, `serve_welt.py`, `build_welt.py`, `check_welt.js` unverändert, nichts committet.

## Kurzfassung

**Die Vermutung trifft nicht zu.** Die 128×128-Raster, die die README als
„gebackene Lichtmaske" beschreibt, sind die **Splat-Masken der Terrain-Schichten**.
Multipliziert man die Diffuse damit, wird das Bild schlechter, nicht besser.
Die README-Angabe ist ein Fehlschluss aus einem byte-verschobenen Scan (siehe 1).

Der Farbunterschied hat zwei andere Ursachen (gemessen, siehe 4):

1. **Helligkeit**: der Radar liegt auf Bodenmaterial bei 0,85–0,92 des Bakes
   (der Bake ist also *heller*, nicht dunkler);
2. **fehlende lokale Verschattung**: der Radar hat auf offenem Boden 1,8–2,3×
   mehr Dynamik (p10–p90) und 2,3–2,9× mehr Hochpassenergie. Diese Schatten
   (Sonne/Schattenwurf/AO) stecken im Kartenbild des Clients, aber in keinem
   Blockdatensatz.

## 1. Lichtmasken auslesen — Ja, aber es sind Splat-Masken

Die README-Suche (`data[20 + 1089*2:]`, 4-Byte-Schritte, erster Wert
0x41000000–0x41FFFFFF) liefert für die drei Blöcke:

| Block | gefundene DID | Größe/Format | Werte | gehört zu |
| --- | --- | --- | --- | --- |
| 117_119 | `4100E9D3` (bei +0x118a) | 128×128, 0x1C = A8 | 0 = 16 233, 255 = 1, dazwischen 150 | Maske der Schicht **3 Dirt_Plants_Patchy** (72 Dreiecke) |
| 117_120 | `4100EB20` (bei +0x118a) | 128×128, 0x1C | 0 = 7 899, 255 = 6 915, dazwischen 1 570 | Maske der Schicht **2 Ground_Grass_Green_Farmland** (1 298 Dreiecke) |
| 118_119 | `4100EA6E` (bei +0x118a) | 128×128, 0x1C | 0 = 16 182, 255 = 0, dazwischen 202 | Maske der Schicht **20 Ground_Soil_Tilled_Plants** (60 Dreiecke) |

Beweis, dass es Splat-Masken sind: mit der belegten Maskenorientierung
(FLIP_TOP_BOTTOM) liegen **98,9 % / 98,2 % / 100,0 %** des Alpha genau in den
Dreiecken der jeweiligen Schicht. Ohne Drehung sind es 37,6 / 81,5 / 0,0 %.
Eine Lichtmaske hätte keinen Grund, außerhalb genau einer Materialfläche
null zu sein.

Warum der README-Scan daneben greift: die Schichtentabelle beginnt bei 0x1164
mit 17-Byte-Einträgen; die Masken-DIDs liegen dadurch auf wechselnder
Byte-Ausrichtung. Der Scan ab 0x896 in 4-Byte-Schritten trifft nur jede vierte
Maske (0x118a, 0x11ce, 0x1212 …) — die „erste gefundene Maske" ist also ein
Artefakt der Ausrichtung, keine Lichtdaten.

Weitere Prüfungen auf echte Lichtdaten (alle negativ):

- **0x8001-Record**: außer den Schichtmasken keine 0x41-DID (die zwei Treffer
  bei 0x890 sind die letzten beiden Höhenproben).
- **289×u32-Array** (+0x0CDC) und **1089-Byte-Array** (+0x897): binär bzw.
  Flags (nur 127/255, 10 von 49 Blöcken nur 255). Korrelation mit dem
  Radar/Bake-Verhältnis: |r| ≤ 0,22.
- **0x8041-Kartenrecord**: das zweite 128×128-Bild (`0x4113A9B3`) ist eine
  binäre Content-/Fog-Ebene (Mittel 106,8, Streuung 108,3), kein Licht.
- **0x8051-Patch**: die 9 Surface-DIDs sind für alle 6 141 Patches identisch
  (u. a. `4100001D` = 128×128 Rauschen, Mittel 128,1, Streuung 8,0) — geteilte
  Detailtexturen, kein Blocklicht.
- **Landblock-Properties** (0x8021): bei den drei Blöcken leer. Stichprobe
  486 Landblöcke: 32 mit Properties, davon `InteriorAmbientLight` (22),
  `Dungeon_DID` (20), `InteriorFog*` — `Landblock_LightMap` (Schema-ID 0x7e3)
  kommt draußen nicht vor.

## 2. Bake mit Licht

Die README-Formel `0,72 + 0,28 × norm(maske)` ergibt einen **fast konstanten
Faktor**: Mittel 0,914 / 0,917 / 0,915 mit Streuung 0,007 / 0,049 / 0,009.
Sie ist damit ein Helligkeitsregler, keine Lichtmaske.

| Block | ohne Licht MAE / r2 / r6 | README-Licht | Maske roh | Materiefarbe (RGBA-Feld) |
| --- | --- | --- | --- | --- |
| 117_119 | 18,52 / 0,553 / 0,720 | 17,52 / 0,553 / 0,721 | 48,51 / 0,081 / 0,179 | 17,80 / 0,572 / 0,747 |
| 117_120 | 28,48 / 0,229 / 0,336 | 25,59 / 0,290 / 0,410 | 37,72 / 0,295 / 0,391 | 26,57 / 0,257 / 0,374 |
| 118_119 | 25,59 / 0,675 / 0,786 | 25,62 / 0,674 / 0,785 | 71,11 / 0,003 / 0,053 | 24,85 / 0,709 / 0,813 |

(MAE gegen den 200-px-Radar, r2/r6 = Korrelation nach Gauß 2 px / 6 px)

Lesart:

- **117_119**: die Maske ist fast leer, der Faktor konstant 0,914 → MAE sinkt
  um 1,0, die Korrelation bleibt *exakt* gleich (0,553 / 0,720). Ein konstanter
  Faktor ändert die Korrelation nicht.
- **118_119**: Maske fast leer → praktisch keine Änderung.
- **117_120**: die „Verbesserung" (r6 0,336 → 0,410) kommt daher, dass die
  Grass-Splat-Maske offene Flächen markiert und der Radar dort heller ist als
  auf Dächern — ein Objekt-Signal, kein Licht.
- **Maske roh multipliziert** zerstört das Bild (MAE bis 71,1).
- **Materiefarbe** (RGBA-Feld bei +62 im Materialdatensatz) verbessert
  durchweg leicht (MAE −0,7 bis −1,9). Sie erklärt aber die Farbkanäle nicht:
  teilt man die gemessenen optimalen Faktoren durch dieses Feld, bleibt die
  Streuung zwischen den Kanälen gleich (Median 1,074 vorher, 1,090 nachher,
  166 Stichproben). Es ist damit eher die Specular-Farbe als die Diffuse-Skala
  — als Korrektur nicht belegt, nur als Test mitgeliefert.

## 3. Vergleichsbilder

Je Block drei Fassungen (Radar | Bake | Differenz), 1024 px Panels:

- `~/.cache/llb-boden-back/licht/117_119-ohne.png` / `-readme.png` / `-farbe.png`
- `~/.cache/llb-boden-back/licht/117_120-…` und `118_119-…` ebenso
- `~/.cache/llb-boden-back/licht/<by>_<bx>-maske.png` (die gefundene Maske)
- WebP-Fassungen derselben Bakes: `-ohne.webp`, `-readme.webp`, `-farbe.webp`
- Zahlen: `~/.cache/llb-boden-back/licht/licht.json`

## 4. Was wirklich fehlt — gemessen

Auf offenem Boden (Masken der Bodenmaterialien, 200-px-Ebene):

| Block / Material | Radar RGB | Bake RGB | Verhältnis | Radar L p10/p50/p90 | Bake L p10/p50/p90 | Hochpass Radar / Bake |
| --- | --- | --- | --- | --- | --- | --- |
| 117_119 m2 Gras | 59,8 / 56,5 / 34,7 | 70,2 / 66,5 / 40,0 | 0,85 | 21 / 55 / 87 | 46 / 64 / 83 | 12,0 / 4,2 |
| 118_119 m2 Gras | 77,4 / 72,9 / 43,8 | 84,1 / 80,7 / 48,0 | 0,92 | 28 / 64 / 132 | 50 / 80 / 103 | 13,9 / 6,1 |
| 120_117 m187 Feld | 75,8 / 86,8 / 36,8 | 92,5 / 103,6 / 42,1 | 0,83 | 36 / 84 / 106 | 82 / 90 / 112 | 6,5 / 2,8 |

Das heißt:

- **Farbton und Sättigung stimmen**: Gras H 50,5° gegen 53,5°, S 42 % gegen
  43 %. Der Bake ist nicht „brauner", nur anders verteilt.
- **Helligkeit**: der Radar ist 0,85–0,92 des Bakes — der Bake ist *heller*.
  Der Blockradar ist im Ganzen ebenfalls heller als der Bake
  (Farbversatz Bake−Radar +10,3/+9,1/+5,1 bzw. +4,6/+5,2/+2,7 in 117_119 bzw.
  118_119). Die Beobachtung „Bake dunkler" lässt sich mit den Zahlen nicht
  bestätigen; was auffällt, ist die *flachere* Verteilung des Bakes.
- **Dynamik**: der Radar hat auf demselben Boden 1,8–2,3× mehr p10–p90-Spanne
  und 2,3–2,9× mehr Hochpassenergie. Das ist die fehlende lokale Verschattung
  (Sonne, Schattenwurf von Bäumen/Gebäuden, AO) aus dem Kartenbild des Clients.
- **Kein Relief-Schatten**: die Korrelation des Radar/Bake-Verhältnisses mit
  N·L aus dem Höhenraster ist ≤ 0,17 (beste Sonnenrichtungen widersprüchlich
  zwischen den Blöcken). Es ist also kein einfaches Sonnenlicht auf dem
  Höhenfeld.
- **Premultiplizierte Texturen**: die Diffuse speichert RGB mit der Alpha
  multipliziert (Korrelation Alpha/Luminanz 0,854; Gras-Mittel 74,5/92,0/49,6,
  aber 151,9/179,7/113,4 bei Alpha ≥ 64). Das erklärt das dunkle Oliv der
  Bodenfarbe — der Radar bestätigt den dunklen (premultiplizierten) Wert, nicht
  den hellen.

**Welcher Faktor fehlt:** eine per Pixel gebackene Beleuchtung/Schattenmaske
des Kartenrenders. Wie man sie belegen könnte:

1. Vergleich mit einem Spiel-Screenshot zur bekannten Tageszeit und Wetterlage
   auf demselben Block (Pixelvergleich wie hier) — damit ließe sich Sonnenstand
   und Schattenanteil trennen.
2. Suche nach den Sky-/Sonnen-Einstellungen (Registry hat `Environment_LocalSky`,
   `Light_DrivenByDayCycle`, `ForceSunlight`); im Landblock liegen sie nicht.
3. Shader-ASM: prüfen, ob der Client die Textur-Alpha vor der Beleuchtung
   entfernt (Unpremultiply) — der Radar spricht dagegen.

## Offene Punkte

- Die README-Sektion „Baked light masks" ist inhaltlich falsch (Splat-Masken
  statt Licht). Nicht geändert, weil derselbe Ordner parallel bearbeitet wird.
- Ob das RGBA-Feld im Materialdatensatz Diffuse- oder Specularfarbe ist, ist
  nicht belegt (Kanal-Streuung wird nicht kleiner).
- Die fehlende Verschattung ist nicht aus den Blockdaten rekonstruierbar.
- Ein konstanter Helligkeitsfaktor (gemessen ~0,86) würde die MAE senken, ist
  aber kein belegter Client-Wert und wurde deshalb nicht eingebaut.
