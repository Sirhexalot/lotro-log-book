# Bruchtal-Boden: Befund 12.12.2026

Rein lesende Diagnose. Repo, ausgeliefertes Paket und Server 8840 unverändert.
Eigene Kopie des Weltordners unter `~/.cache/llb-bruchtal-ab/welt` (APFS-Klon),
eigener Server 8847, eine Zeile in der Kopie gepatcht:

    gl.uniform1f(loc.maskFlip, location.search.includes('flipmaske') ? 1 : 0);

Skripte: `masken-ab.js`, `draufsicht-ab.js`. Bilder: dieser Ordner.

## Kurzfassung

Das Orange ist **Client-Material**, keine Fehlfunktion der Kette:

* Schicht `Cover_Trollshaws_Leaves`, Material-ID **171**, DepthIndex **1353**
  (oberste Schicht), Diffus `40001107` = Laubtextur (Herbstlaub).
* Dieselbe Textur trägt `Ground_Trollshaws_Leaves` (ID 173, Depth 259).
* Die A8-Maske des Clients legt das Laub genau dorthin, wo auch die
  Client-Radarkarte warm/braun malt (44,1 % warm auf Maskenweiß gegen 7,2 % auf
  Maskenschwarz, 35 Blöcke).
* Bake und Live-Bild zeigen dieselbe Fläche: Anteil „Laub ist oberste Schicht“
  und Anteil Orange im Bake stimmen je Block auf 0,1–0,6 Punkte überein.

## 1. Ist die Farbe im Client so?

| Prüfung | Ergebnis |
| --- | --- |
| Materialname | `Cover_Trollshaws_Leaves` (171), `Ground_Trollshaws_Leaves` (173), beide Diffus `40001107` |
| Textur | 1024² DXT3, erster Mip `4100A243`; geliefertes `texturen/40001107.ktx` ist bytegleich mit dem Quell-Mip (sha256 `f51ede96…`) |
| Ausgelieferter Bake (atlas-bruchtal, 1024) | 118_178 zeigt dieselben Laubflecken wie der eigene Bake |
| Eigener Bake aus dem DAT | 118_178 22,1 % orange, 119_177 40,5 %, 118_177 74,0 % |
| Radar | auf Maskenweiß warm (r−b>40): 118_177 57 %, 119_177 43 %, 118_178 51 %, 119_178 57 %, 120_177 89 %; auf Maskenschwarz 5–31 % |
| Region | 171 in 180 Region-1-Blöcken; Region 1 kennt 13 `*_Leaves`-Materialien (Chetwood, Yondershire, Trollshaws, Ettenmoors) |

Der Bake kommt ohne Fernstufe/Radar aus und ist trotzdem orange → die Farbe
steckt in den Schichten, nicht in der Fernstufe.

## 2. Maskenkanäle (Format 12)

Geprüft: 118_178, 119_177, 120_176 (Bruchtal), 117_119, 118_118 (Bree).

| Block | Masken | Chunks | Kanäle | bytegleich mit DAT | Kollisionen |
| --- | ---: | ---: | --- | ---: | ---: |
| 118_178 | 27 | 7 | 0:8, 1:7, 2:6, 3:6 | 27/27 | 0 |
| 119_177 | 13 | – | 0:4, 1:3, 2:3, 3:3 | 13/13 | 0 |
| 120_176 | 16 | – | 0:4, 1:4, 2:4, 3:4 | 16/16 | 0 |
| 117_119 | 10 | – | 0:4, 1:2, 2:2, 3:2 | 10/10 | 0 |
| 118_118 | 12 | – | 0:5, 1:3, 2:2, 3:2 | 12/12 | 0 |

Schicht → Maske → Kanal (Beispiele): 118_178: 171→Chunk 3/Kanal 2,
173→0/2, 184→1/0, 727→4/3, 196→3/0. 119_177: 171→2/2, 184→0/2, 727→3/0.
120_176: 171→3/3, 184→0/3, 727→3/2. Bree: 117_119 Straße 10→2/0,
118_118 Straße 10→3/1. Kein Kanal doppelt belegt.

Maskenorientierung: Die A8-Maske liegt **südoben**; der Bake dreht sie mit
FLIP_TOP_BOTTOM nach Nordoben, das Live-Mesh hat `aGrid.y = 0` im Süden, also
ist `uMaskFlip = 0` richtig. Gegenprobe: mit Flip=1 entstehen blockweise
Rechteckkanten und Löcher (Grundraster scheint durch), mit Flip=0 ist der Boden
nahtlos – siehe `bruchtal-drauf-flip0/-flip1.png`, `bree-drauf-*.png`.

## 3. Schichten und Tiefe

| Block | Schichten | Laub oben (Fläche) | Bake orange |
| --- | ---: | ---: | ---: |
| 118_178 | 32 | 22,4 % | 22,1 % |
| 119_177 | 20 | 41,0 % | 40,5 % |
| 118_177 | 26 | 74,5 % | 74,0 % |
| 119_178 | 22 | 53,3 % | 53,6 % |
| 120_176 | 18 | 12,3 % | 12,2 % |
| Bree 117_119 | 14 | – | 0,0 % |
| Bree 118_118 | 16 | – | 0,0 % |

Gezeichnet wird in aufsteigender Depth (Bake und `welt.js` gleich), keine
Alpha-Schwelle. Oberste Schicht an konkreten Stellen:

* 118_177, Welt −4,906/−29,372: `Cover_Trollshaws_Leaves`, Depth 1353
* 118_177, Welt −4,603/−29,772: `Cover_Trollshaws_Leaves`, Depth 1353
* 118_178, Welt −3,781/−29,250: `Cover_Trollshaws_Leaves`, Depth 1353
* Bree 117_119 (128,128): `Road_Cobblestone_Scalloped`, Depth 670
* Bree 117_119: Dirt_Bree 55,8 %, Gras 19,4 %, Straße 17,6 % der Fläche oben

Bruchtal hat also mehr Schichten (18–32 gegen 14–16), aber die Auswahl ist
korrekt: die Laubschicht ist die höchste Depth und gewinnt nur, wo ihre Maske
Alpha hat.

## 4. Texturzuordnung und UV

* Material 171 → Diffus `40001107` → erster Mip `4100A243` (1024² DXT3) =
  Laubtextur; zweite Textur im Materialsatz `40001164` (512², DXT1, Normalmap).
* u = v = 0,3 → eine Texturwiederholung = 1/0,3 = 3,33 Client-Einheiten.
  Bei 1024 px je 160-Einheiten-Block sind das 21,3 px; im gelieferten Bake
  gemessen: 21–22 px (Autokorrelation, Zeilen 40/70). Das „Raster“ ist also die
  eigene Kachelung der Laubtextur, kein UV-Fehler.

## Was es nicht ist

1. Nicht die Fernstufe/Radar (Bake ohne Fernstufe ist genauso orange).
2. Nicht die Maskenpackung oder ein vertauschter Kanal (78 Masken bytegleich,
   keine Doppelbelegung).
3. Nicht die Maskenorientierung (`uMaskFlip = 0` ist richtig; Flip=1 erzeugt
   Blockkanten und Löcher).
4. Nicht die Schichtreihenfolge/Tiefe (aufsteigende Depth, Laub 1353 oben).
5. Nicht die Texturzuordnung (Diffuskette und gelieferte KTX bytegleich).
6. Nicht der UV-Maßstab (gemessen 21–22 px gegen 21,3 px erwartet).
7. Nicht die Textur-Alpha (das Alpha der Diffus ist Glanz, nicht Deckung; die
   Deckung kommt aus der A8-Maske).
8. Nicht ein Tint (Bake ohne Tint, Live `uTint = 1`).

## Offene Punkte

* Die 50 unbelegten Bytes im Materialsatz (ab +40) sind nicht entschlüsselt;
  bei `Cover_*` steht +40 = 1, bei 727 und 196 zusätzlich ein Float (0,1 / 0,25)
  bei +45. Feldbedeutung unbekannt, nicht als Alpha lesbar (171 hätte 0,0).
* Der Schalter „Bake-Boden“ hat für Bruchtal **keine** Bake-Dateien im
  ausgelieferten Paket (`/boden/r1/118_178.webp` → 404, nur Bree liegt vor).
  Die Bake-Bilder unter `~/.cache/llb-boden-back/atlas-bruchtal-20261212/` sind
  vollständig und wurden hier verglichen.
* Ob der Client `Cover_*` als Overlay mit neigungsabhängigem Mix zeichnet, ist
  nicht entschlüsselt (Name→Pass-Tabelle fehlt). Ein solcher Mix würde das Laub
  auf flachem Boden eher verstärken, nicht entfernen.

## Kleinster Fix

Keiner nötig – die Kette gibt die Client-Daten korrekt wieder. Wenn die
Laubfläche im Nahbild unerwünscht ist, wäre das eine Produktentscheidung
(Materialnamen-Filter `Cover_*_Leaves` mit gedämpftem Alpha oder Ausblenden ab
einer Distanz), keine Fehlerbehebung.
