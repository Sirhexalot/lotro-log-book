# Weltgrenze — der Adler fliegt ins Nichts

Read-only-Untersuchung, Branch `experiment/weltkarte`, Ordner `experimente/weltkarte/3d`.
Kein Browser-Lauf. Alle Zahlen aus den Daten unter `~/.cache` und dem lokalen Client.

## 1. Was ist die Grenze — in Daten?

**Gemeinsamer Koordinatenraum, nicht pro Region getrennt.** Alle sieben Regionen
liegen im selben Atlas-Raster (`meta.json`):
`ORIGIN = [-146.8, -124.4]`, `BLOCK = 0.8` Atlas-Einheiten (= 160 Spiel-Einheiten
je Block, `GAME_UNITS_PER_UNIT = 200`). Block-Index `bx` = Ost, `by` = Nord, je
`0..255`. Weltkoordinaten: `x = -146.8 + bx·0.8`, `z = -124.4 + by·0.8`. Die
Regionen überlappen sich im Koordinatenraum (z. B. Region 1 reicht bis x 37,2,
Region 2 beginnt bei x -146,8; Region 14 liegt z 35..72 mitten im Bereich der
anderen). „Grenze je Region“ ist also **keine** disjunkte Kachelwand, sondern eine
unregelmäßige, verzahnte Form.

**Zwei Datenquellen, zwei verschiedene „Welten“:**

1. **Höhenkarten (`client_cell_<region>.dat`, DID `0x80000000 | region<<16 | bx<<8 | by`).**
   Fast der komplette 255×255-Raum ist belegt (Region 1: 94.779 DIDs, bx/by je
   0..254; jede Region ~87.000–99.000). **Aber außerhalb der Radarfläche sind diese
   Blöcke leer:** Länge 4.456 Bytes, alle 1.089 Höhen = 0, keine Layer-Tabelle.
   Stichprobe Region 1: (5,5), (1,1), (0,0), (2,2), (250,250), (254,254) → min=max=0.
   Sie sind Platzhalter, keine begehbare Welt. (Einzelne Abweichler wie (100,250),
   (200,30) haben echte Höhen, aber keine Radar-Kachel — See-/Flussgründe, Übergänge.)

2. **Radar-Kacheln (`~/.cache/llb-terrain/public/<stand>/r<region>/0/<by>_<bx>.webp`).**
   Das ist die **gezeichnete, begehbare Fläche**, die der Atlas tatsächlich zeigt.
   Insgesamt **52.974** Kacheln (Level 0). Bereiche je Region:

   | Region | Gebiet | Kacheln | bx (Ost) | by (Nord) | x | z |
   |---|---:|---:|---|---|---|---|
   | 1 | Eriador | 12.850 | 43..229 | 36..250 | -112,4 .. 37,2 | -95,6 .. 76,4 |
   | 2 | Rhovanion u. Moria | 13.753 | 0..181 | 28..247 | -146,8 .. -1,2 | -102,0 .. 74,0 |
   | 3 | Gondor | 6.514 | 21..209 | 35..237 | -130,0 .. 21,2 | -96,4 .. 66,0 |
   | 4 | Mordor u. Ostgondor | 9.460 | 16..233 | 23..239 | -134,0 .. 40,4 | -106,0 .. 67,6 |
   | 5 | Haradwaith | 8.134 | 1..155 | 1..166 | -146,0 .. -22,0 | -123,6 .. 9,2 |
   | 6 | Draugardh | 1.893 | 48..115 | 77..114 | -108,4 .. -54,0 | -62,8 .. -32,4 |
   | 14 | Alte Geschichten | 370 | 4..22 | 200..245 | -143,6 .. -128,4 | 35,6 .. 72,4 |

   Diese Bounding-Boxen sind nur die äußersten Ecken — die Füllung ist gering
   (Region 1: 32 % des umschließenden Rechtecks, Region 2/3/4: 34/17/20 %).

**Die abgedeckte Fläche ist löchrig und zerfällt in Komponenten** (4-er-Nachbarschaft):

| Region | Komponenten | größte deckt |
|---|---:|---:|
| 1 | 9 | 96,2 % (12.361 v. 12.850) |
| 2 | 22 | 77,1 % (10.605 v. 13.753) |
| 3 | 8 | 88,9 % |
| 4 | 7 | 87,9 % |
| 5 | 4 | 96,6 % |
| 6 | 1 | 100 % (zusammenhängend) |
| 14 | 2 | 71,9 % |

Die Grenze der Spielwelt ist also **keine geschlossene Kontur**, sondern eine
verzweigte, löchrige Fläche (fließende Übergänge, Binnenseen, getrennte Karten-
Inseln). Der Viewer kennt diese Fläche bereits: `abdeckung.json` trägt eine
512×512-Bitmap je Region (`state.coverage`, `coverageText()`, `tileCovered()`),
gebaut aus genau diesen Radar-Kacheln. Es gibt also **bereits eine Abdeckungs-
Bitmap im Browser** — nur wird sie nicht als Bewegungsgrenze benutzt.

## 2. Wie begrenzt der Client selbst?

- **Nicht belegbar:** In den hier gelesenen Daten (Zellen-Höhenkarten, Material-/
  Masken-/Radar-Archive) gibt es **keine** „unsichtbare Wand“, keinen Bounds-Wert
  und keinen „You cannot go that way“-Auslöser. Bewegungs-/Kollisionslogik steckt
  nicht in diesen DAT-Datensätzen; der Export liest Geometrie, keine Spiellogik.
  Ein Beleg dafür wäre nur über die Spiel-Laufzeit (nicht untersucht) zu führen.
- **Belegbar ist:** Was der Client *zeichnet*, ist die Radar-Kachel-Fläche; die
  cell-Höhenkarten sind außerhalb davon leer (Höhe 0). Der Client „begeht“ also
  nur die Radar-Fläche — als Implikation, nicht als kodierte Wand.
- **Zusammenhang Gebiete (geoAreas/landblocks):** Diese Quellen liegen im Haupt-
  Checkout (`tools/zonen.py`, `../MagicQuestLog/tools/game_maps.py`), nicht im
  Weltkarten-Experiment; sie liefern Gebiets-/Regionenzuordnung, keine begehbare
  Polygonfläche je Region. Für eine „Grenze aus Gebietsflächen“ fehlt die
  geschlossene Flächengeometrie.

## 3. Was passiert heute im Viewer?

Code-Stelle: `welt/welt.js`.

- **Keine horizontale Klausel.** Weder `flugSchritt()` (Flugmodus, ~Z. 8896)
  noch `moveCamera()` (Orbit-WASD, ~Z. 8777) begrenzt x/z. Die Position wird
  unbegrenzt fortgeschrieben (`flug.pos[0] += …`, `cam.x += …`). Es gibt keinen
  Radius-, Wand- oder Regions-Check um die Kamera.
- **Einzige Klauseln sind vertikal:** `flug.pos[1]` wird gegen
  `terrainY(x,z)+FLUG.abstand` (1,5) gehalten (Bodenkontakt, ~Z. 8955 ff.);
  im Orbit-Modus `cam.lift = clamp(…, -3, 4)`.
- **Außerhalb geladener Blöcke liefert `terrainY` den Wert 0** (Z. 6050
  `if (!found) return 0;`), weil `nodeAtBlock()` bei bx/by außerhalb 0..255
  `null` liefert (Z. 6068) und keine Höhenkachel vorhanden ist. Der Adler sinkt
  also im Flug auf „Höhe 0 + 1,5“ und gleitet über eine ebene Null-Ebene weiter —
  er fliegt unbegrenzt ins Leere, aber nicht ins mathematisch-Unendliche.
- **Was man am Rand sieht:** kein hartes schwarzes Nichts. `updateRadarBoundary()`
  baut aus `abdeckung.json` ein Distanzfeld und verblendet die Radar-Ränder weich
  in eine Grundfarbe (`makeGrayTexture` 70/66/54, `makeLandTexture` 92/96/62) und
  in den Nebel (`SKY.nebelFarbe` 97/118/138). Der Shader mischt Kacheln ohne Pixel
  zur flachen Bodenfarbe. Der Rand erscheint also als **neblig verblasste Fläche/**
  „Nichts“, nicht als Wand und nicht als Kante.
- Kein `state.coverage`-Abfrage-Schutz in der Bewegung: die vorhandene Abdeckungs-
  Bitmap wird nur zum Fade benutzt.

## 4. Optionen

| Opt. | Ansatz | Aufwand | Risiko | Trägt die Daten? |
|---|---|---|---|---|
| **a** | Harte Koordinatenklammer am Rand der abgedeckten Blöcke je Region | klein–mittel: `abdeckung.json` liegt schon im Browser; statt Fade eine Prüfung „`tileCovered(0,bx,by)` im Vorausschau“ in `flugSchritt`/`moveCamera`, sonst Position zurück/festsetzen | Form ist löchrig/mehrteilig → einfacher Bounding-Box-Rand sperrt die Binnenseen und Karten-Inseln nicht; Rand-Klammer muss auf die **tatsächlichen** Kacheln (oder die größte Komponente) statt auf die Ecken | **Ja** — vollständig; die Bitmap ist die gezeichnete Fläche selbst |
| **b** | Grenze aus Gebietsflächen (Polygon) | hoch: Polygone je Gebiet/Region existieren nicht als geschlossene Fläche; müsste erst aus geoAreas/landblocks extrahiert oder gezeichnet werden | Polygon-Bau an den verzahnten Regionen aufwendig, unscharf an Übergängen | **Nein** — Flächengeometrie fehlt; nur Zuordnung, keine Umrisse |
| **c** | Kugel-/Rechteckgrenze um den Startpunkt | klein | verletzt die echte Form deutlich (Regionen sind länglich, verzahnt, löchrig; Füllung 17–42 % der Box) | **Nein** als echte Grenze — wäre geraten |
| **d** | Unsichtbare Wand mit Hinweistext | klein–mittel (Kollision + UI-Hinweis) | „Wand“ an löchriger Grenze wirkt willkürlich; Text nötig, sonst Unsichtbarkeit verwirrend | **Teilweise** — Wand braucht dieselbe Kontur wie (a); bietet nur mehr UX |
| **e** | Nichts tun, Rand sichtbar lassen | null | Adler fliegt weiterhin ins Nichts | entfällt |

**Empfehlung:** **Opt. a**, gestützt von den vorhandenen Daten. Die Abdeckungs-
Bitmap (`abdeckung.json`) beschreibt die Fläche exakt und liegt schon im Browser;
es fehlt nur die Klammer in der Bewegung. Der feine Punkt ist **wo** man klemmt:
nicht an den äußersten Kasten-Ecken, sondern an den tatsächlich abgedeckten
Kacheln (pro Region die vorhandene Bitmap; sinnvollerweise auf die größte
4-er-Komponente oder mit einer „Lücke = Stopp“-Regel), damit Binnenseen und
Karten-Inseln korrekt mitgesperrt werden. Eine weiche Bremse (Geschwindigkeit
gegen die abgedeckte Fläche) statt eines harten Anschlags würde den Fog-Fade sauber
weiterführen. Opt. b und c würden die Weltform erraten und sind nicht durch Daten
gedeckt.

## 5. Urteil

**Ja, wir bekommen es hin** — die Grenze existiert bereits als Bitmap im Browser
(`abdeckung.json` aus den 52.974 Radar-Kacheln); es fehlt nur eine Bewegungs-
klammer in `flugSchritt`/`moveCamera`, keine neue Datenquelle. **Was fehlt, ist
eine Entscheidung über die Form der Klammer:** hart vs. weich, und ob Binnenseen/
kleine Karten-Inseln (Region 2: 22 Komponenten) mitgesperrt werden — dafür sind
die Komponenten-Lücken je Region bereits gemessen (oben, Abschnitt 1).