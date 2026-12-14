# Bree: Basisdeckung an der 28,58-Kante und schwarzes Rechteck

**Ergebnis: Das schwarze Rechteck im Deckungsbild ist ein anderer Landblock.** Es liegt auf `(bx,by)=(117,116)` / `80017574`, Paketdatei `116_117.pak.bin`. Dessen Basis fehlt tatsächlich im Paket **(a)**, und die einzige Schicht hat nur ein entartetes Dreieck. Der angefragte Block `(120,119)` / `80017877` hat dagegen seine vollständige Basismatrix. Alle 117 bereits bekannten geometrischen Lücken sind im vorhandenen `vor-deckung.png` an ihren projizierten Zellmittelpunkten weiß (255/255). Für diese Lücken ist die Annahme, dass unser Renderer sie offen lässt, damit widerlegt. Teildeckung an der Messkante ist ein eigener Befund **(b)**: Die Basis wird zellweise nach der exportierten Schichtdeckung ausgespart, obwohl die jeweiligen Schichten beim Zeichnen ausblenden.

## 1. Ausgeliefertes Paket und Index

Geprüft: `~/.cache/llb-weltkarte-3d/welt/liveboden/manifest.json`, `format=12`, `version=12`, `stand=070cf04009ac`; Eriador, Region `1`, Index `bloecke/r1/index.json`. Das Manifest führt 12.850 Blöcke, `fehlend=0`, `ohneBasis=1483`, `ohneSchichten=1481`. Das sind **Anzahlen**, die einzelnen Kennungen stehen in den beiden gleichnamigen Indexlisten (`experimente/weltkarte/3d/build_live_regionen.py:159–169, 338–351`).

- **`80017877` = Indexschlüssel `119_120`** in `by_bx`-Reihenfolge; die Zeile bestätigt `x=120,y=119`, `d=5480`, `g=0.2463`, `u=bloecke/r1/119_120.pak.bin`. Der Schlüssel steht in **keiner** der beiden Ausnahmelisten. Die Blockzeile selbst hat keine separate Basis-Flagge; das Bündel kodiert die Länge des Basisabschnitts (`build_live_regionen.py:181–200`; `build_live_boden.py:371–385`).
- Aus dem zlib-entpackten Bündel: Header `LPK1`, Version `12`, **16.440** `u16`-Schichtindizes, **19.520** Basisbytes, 10 Maskeneinträge in 3 Chunks. Der Indexpuffer referenziert 1.029 verschiedene Vertex-IDs im Bereich 0–1088. Am entpackten Offset `0x8968` beginnt der Basisabschnitt: 1.024 `u16`-Materialwerte, 1.024 Deckungsbytes, 32 `u16`-Palettenwerte und 128×128 Fernraster-Indizes (`welt.js:2340–2378`). SHA-256 des 38.123-Byte-Bündels: `a460ce629598d4c4d8568bb6d6d20c4d22537cd5a0afd8c4e2984052f0bf7249`.
- **707** Basiszellen tragen Material `2`. Darunter **558** mit `cells < 250`, **149** mit `cells = 255`. Insgesamt sind **798** Zellen für den Basis-Dreiecksaufbau zugelassen. Alle 117 im Paket anhand des Schichtindexpuffers lokalisierten freien Zellmittelpunkte liegen in zugelassenen Zellen mit Material `2`. `materialien["2"]` verweist auf Diffuse `40015178`; die KTX-Datei ist im Manifest und auf der Platte vorhanden. Der linke Kontrollblock `119_119` / `80017777` hat ebenfalls 19.520 Basisbytes, aber bei allen 1.024 Zellen `cells=255`; sein Material 2 hat 5.682 Schichtindizes.

Schichtzeilen aus `bloecke["119_120"].l`; Start und Anzahl beziehen sich auf den gemeinsamen Indexpuffer, nicht auf Bytes. Die drei Zeilen ohne Indizes sind nur in der Tabelle aufgeführt, ihre Masken fehlen erwartungsgemäß im Paket (`build_live_regionen.py:268–278`).

| Material | Maske | Start | Indizes | Dreiecke |
|---:|---|---:|---:|---:|
| 0 | — | 0 | 582 | 194 |
| 1 | `411C46B5` | 582 | 1038 | 346 |
| 2 | `4100EB35` | 0 | 0 | 0 |
| 66 | `4100EB36` | 1620 | 912 | 304 |
| 3 | `4100EB37` | 2532 | 2538 | 846 |
| 5 | `411980CE` | 0 | 0 | 0 |
| 6 | `411980CF` | 5070 | 36 | 12 |
| 57 | `411980D0` | 0 | 0 | 0 |
| 11 | `4100EB3B` | 5106 | 2010 | 670 |
| 12 | `4100EB3C` | 7116 | 1860 | 620 |
| 13 | `4100EB3D` | 8976 | 4464 | 1488 |
| 676 | `411C46AA` | 13440 | 546 | 182 |
| 677 | `411C46AB` | 13986 | 546 | 182 |
| 678 | `411C46AE` | 14532 | 1908 | 636 |

## 2. Was `experimente/weltkarte/3d/welt/welt.js` zeichnet

1. `loadLiveBlock()` übernimmt `basisData` aus dem Bündel (Zeilen 2523–2533); `liveLayerRows()` lässt Nullzeilen weg (2725–2727). `loadLiveLayers()` lädt die Basistexturen separat über `basisData.materials` (2774–2787) und baut `entry.basis` (2856). Material `2` braucht deshalb keine eigene indizierte Schicht. Beim Aufbau entstehen zwei neue Dreiecke je zugelassener Zelle aus dem vollständigen Höhenraster. Zellen mit `cells >= 250` oder ohne geladene Materialtextur werden ausgelassen (2917–2939).
2. Der Nah-/Mittelpass verlangt **vorhandene** Schichten: `entry.drawLayers = !state.liveNoLayers && entry.fade > 0.004 && entry.layers.length > 0` (3204–3205); `if (!entry.drawLayers) continue` steht **vor** dem Basis-Draw (3283–3287). Es gibt keine Bedingung „Basis nur wenn keine Schichten“. Bei vorhandener Basis und aktiviertem Basisschalter zeichnet der Pass zuerst die Basis, dann die Schichten (3287–3342). Standardmäßig ist `liveBasisOpaque=true` (173–174); die weiße Alphatextur ersetzt dann die inverse Deckungsmaske (3290–3294), aber **nur für die beim Aufbau zugelassenen Zellen**. Der Fragmentshader multipliziert weiterhin Gebiets- und Distanzblenden ein (6060–6066).
3. Die Aussparung ist ein Vergleich gegen volle **exportierte** Schichtdeckung: `build_live_boden.py:129–169` rasterisiert alle indizierten Schichten und ihre Masken ohne spätere Distanzblenden, reduziert auf 32×32 und speichert diesen Wert. Der Renderer blendet die unteren Schichten jedoch schon von 1,2 bis 2,6 Atlas-Einheiten aus (`welt.js:306–313, 3315–3338, 6060–6066`). Deshalb bedeutet `cells=255` nicht „aktuell im Bild deckend“. Für `80017877` sind so insgesamt 226 Zellen vom Basis-Draw ausgeschlossen; 224 dieser projizierten Zellmittelpunkte liegen im historischen Altbild unter 250/255. Beispiel Messkante: In der ersten Profilzeile hat die linke Randzelle Material 2 und `cells=255`, die rechte Material 2 und `cells=0`. `profile.csv` verzeichnet dort 209/255 als Minimum des Alt-Paars. Die linke Basis ist ausgespart; rechts ist sie zugelassen. Die RGB-Differenz 28,58 stammt dagegen aus dem Kandidatenbild und wurde dort bei durchgehend 255 an den Messpaaren gemessen (`deckung-fix2/Bericht.md:15–24`).
4. Standard-Fernmodus ist `radar` (183), `drawFar` ist darin aus (3210–3215, 3387–3399). Der separate Rastermodus ist daher kein Auffangpass in dieser Aufnahme. Auch der optionale Rastermodus braucht Basisdaten und gewichtet im Standard die Ausgabe mit der Schichtdeckung (2870–2883, 3387–3399, 6246–6255). Die Zeichenreihenfolge ist Radar → Basis → Schichten, mit `LEQUAL`, negativem Polygonoffset und ohne Tiefenschreibzugriff im Live-Pass (299, 3228–3238, 3283–3342, 6892–6897). Es gibt keinen Befund, dass die Basis von `80017877` an den 117 geometrischen Lücken vom Radar verdeckt wird: Die vorhandenen Bildwerte sind dort durchgehend 255.

## 3. Wo das schwarze Rechteck wirklich liegt

Verwendet wurden ausschließlich vorhandene Bild- und Geometriedaten aus `~/.cache/llb-boden-back/deckung-fix2/`. Die Auslieferungsdatei `~/.cache/llb-weltkarte-3d/welt/welt.js`, die Arbeitsbaumdatei und das archivierte `welt-vorher.js` sind SHA-256-gleich (`1acd2e95c84e09b0c51836932a8eee02206383b393d0acd61bfaefe7a2282b96`). Die archivierte Messung setzt Radar auf Schwarz, Live-Boden auf Weiß und lässt die Objekte für diese Aufnahmen aus (`probe.cjs:18–30, 154–172`). Projektion der Höhenpunkte mit der archivierten Kamera-/MVP-Matrix wie in `auswertung.py:22–37`, Pixelkoordinaten bezogen auf die Originalbilder mit 1440×735 px:

| Block | Vier projizierte Ecken | Mittelpunkt | RGB vor / nach |
|---|---|---|---|
| `80017877` / `119_120` | `(543,376)`, `(383,433)`, `(379,358)`, `(520,323)` | `(456,366)` | 255 / 255 |
| **`80017574` / `116_117`** | **`(1292,630)`, `(1123,692)`, `(993,536)`, `(1142,497)`** | **`(1134,583)`** | **0 / 0** |

Die vier Ecken des zweiten Blocks treffen die sichtbaren Ecken des schwarzen Vierecks rechts unten vor und nach dem Kandidaten. Der archivierte Geometrie-Datensatz zeigt für den ersten Block `basisCells=798` im Altstand und `gap:true` beim Kandidaten; für den zweiten `basisCells=0` und `gap:false`. Die 1.089 Höhenwerte des ersten Blocks stimmen mit dem heutigen Bündel exakt überein. Seine 117 freien Zellmittelpunkte projizieren auf 117 voll weiße Stichproben im Altbild und im Kandidatenbild.

**Paketbeleg für das Rechteck:** `bloecke["116_117"]` steht in `ohneBasis`, nicht in `ohneSchichten`. `bloecke/r1/116_117.pak.bin` hat `basisBytes=0`, keine Masken und genau die drei Indizes `[256, 0, 256]`. Die einzige Schichtzeile `[0, null, 0, 3, 1]` lässt den Block formal als Schichtblock durch, aber das Dreieck mit zweimal derselben Vertex-ID rasterisiert keine Fläche. `parseLivePak()` erhält für ihn `basisData=null` und `buildLiveBasis()` liefert `null` (`welt.js:2366–2388, 2917–2919`). Auch der archivierte Kandidat setzt für diesen Block keine Unterlage ein (`welt-kandidat.diff:165–169, 189–191, 233–235`). Damit bleibt die Radarkarte sichtbar. Die Ursache liegt bereits im Paket; ein Tiefentest kann hier keine fehlenden Basisdreiecke erklären.

## Arbeitsstand

`git status --short --branch` vor und nach der Prüfung identisch: `experiment/weltkarte` mit denselben neun geänderten und sechs unversionierten Pfaden. Keine Repo-Änderung, kein Commit, kein Server gestartet und Port 8840 nicht angesprochen. Die DAT-Quellen wurden nicht erneut gelesen; geprüft wurden das ausgelieferte Paket, der Renderer und die archivierten Aufnahmen.
