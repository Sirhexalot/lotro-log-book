# Auslieferung: Wasser und zweite Hausfarbe im Stand (8840)

13.12.2026. Repo `/Users/adrian/Developer/Lotro/lotro-log-book-weltkarte`, Zweig
`experiment/weltkarte`; **nichts committet, nichts gepusht, nichts veröffentlicht**.
Der einzige Schreiber an 8840 war diese Sitzung.

## Ergebnis vorab

| Punkt | Ergebnis |
|---|---|
| Neuer Stand | `~/.cache/llb-welt-neu`, **112.738 Dateien, 5,00 GB** (du 4,8 GiB) |
| Objektpool | **Format 11**, **4.194 Meshes**, 1.432 Materialien, 1.374 Albedos |
| Zweite Hausfarbe | **18 Texturdateien** für **38 Materialien** (Pool-Liste > 0) |
| Wasser | **3 untexturierte Wasser-Materialien mit Flachfarbe**; Teich `3100053C` = RGB(98,126,156) |
| Objektzahlen | in **allen** Szenen identisch zum alten Stand (kein Rückgang, kein Zuwachs) |
| Teich | **mittelblau statt weiß**: Mittel 120/136/150, **0 % Weiß** (vorher 248/248/247, 92 % Weiß) |
| Adlerflug | funktioniert, **Mindestabstand 1,507** Einheiten über Gelände bei Grenze 1,5 |
| 8840 | **umgeschaltet** auf `~/.cache/llb-welt-neu`, antwortet 200, Format 11 |
| Rückfall | `~/.cache/llb-weltkarte-3d/welt` unverändert (Hashes vor/nach gleich) |

## 1. Bauweg

```bash
# 1. Gelieferten Stand kopiert (ohne Objektpaket), neue Dateien, keine Hardlinks:
cp -Rc ~/.cache/llb-weltkarte-3d/welt ~/.cache/llb-welt-neu
rm -rf ~/.cache/llb-welt-neu/objekte

# 2. Voller Objektexport über alle sieben Regionen aus dem Repo:
python3 experimente/weltkarte/3d/build_objekte.py --alle-regionen \
  --ziel ~/.cache/llb-welt-neu-objekte        # 4 min 8 s, EXIT 0

# 3. Objektpaket in den Stand, Pool-Format 11, neues welt.js/html/css:
python3 experimente/weltkarte/3d/build_welt.py --nur-objekte \
  --objekte ~/.cache/llb-welt-neu-objekte --ziel ~/.cache/llb-welt-neu   # 4,7 s
```

`--nur-objekte` fasst den Boden nicht an. `meta.json` ist bis auf den
Objektabschnitt byte-gleich zum alten Stand (`ground` identisch geprüft), ebenso
`liveboden/`, `boden/`, Marker, Gebiete, Häuser/Bäume. Die Hardlink-Falle ist
vermieden: `cp -Rc` legt eigene Inodes an (Stichprobe `06001394-l0.bin`:
Inode 398885451 neu gegen 398190862 alt, Linkzahl 1/1), der alte Stand ist nach
dem Bau byte-gleich (`sha256` vor/nach verglichen).

## 2. Zahlen je Region (neuer Stand, `objekte/pool.json`)

| Region | Blöcke | Objekte | Blöcke alt | Objekte alt |
|---|---:|---:|---:|---:|
| 1 Eriador | 3.689 | 58.038 | 3.636 | 58.038 |
| 2 Rhovanion | 3.194 | 55.409 | 3.131 | 55.409 |
| 3 Rohan | 1.998 | 56.340 | 1.995 | 56.340 |
| 4 Mordor | 2.090 | 39.617 | 2.070 | 39.617 |
| 5 Harad | 1.445 | 20.369 | 1.437 | 20.369 |
| 6 … | 256 | 1.684 | 252 | 1.684 |
| 14 … | 438 | 4.257 | 415 | 4.257 |
| **Summe** | **13.110** | **235.714** | 12.536 | 235.714 |

Die Objektzahlen sind **je Region gleich**; die höheren Blockzahlen sind
zusätzliche **leere** Blockdateien, die der heutige Export schreibt (Blöcke mit
nur Dekal-/Hilfszeilen). Sie ändern die Objektmenge nicht.

Export (Region, Meshes, Texturen aus dem Lauf): 4.194 Meshes, 1.374 Albedos,
853 generierte Fernkarten, 358.264.920 B Meshes, 99.527.402 B Texturen,
Zweitfarben 227.180 B. Platzierungsschlüssel: 235.714.

## 3. Abnahme am laufenden Stand

### Vergleich je Szene (1440 × 900, Abstand 3, gleiche Kamera, je ein frischer Browser)

| Szene | Stand | Instanzen | Draws | Dreiecke | Objekt-GPU MiB |
|---|---|---:|---:|---:|---:|
| Bree-Stadt | vorher 8840 | 2.802 | 287 | 1.472.682 | 339,4 |
| Bree-Stadt | nachher | 2.802 | 287 | 1.472.682 | 352,3 |
| Teich schräg | vorher 8840 | 994 | 139 | 309.778 | 323,8 |
| Teich schräg | nachher | 994 | 139 | 309.778 | 333,6 |
| Teich Draufsicht | vorher 8840 | 625 | 89 | 393.937 | 316,6 |
| Teich Draufsicht | nachher | 625 | 89 | 393.937 | 324,6 |
| Waldblock | vorher 8840 | 512 | 83 | 196.222 | 327,9 |
| Waldblock | nachher | 512 | 83 | 196.222 | 338,7 |
| Isengard 71,98 | vorher 8840 | 193 | 67 | 286.858 | 327,2 |
| Isengard 71,98 | nachher | 193 | 67 | 286.858 | 337,8 |

Klassen je Szene unverändert (Bree-Stadt 506 Gebäude / 1.550 Bäume / 718
Pflanzen / 2 Requisiten / 26 Wasser; Isengard 85 Gebäude / 93 Mauerwerk /
10 Bäume / 5 Wasser; Wald 2 / 505 / 5).

**GPU:** +8,0 bis +12,9 MiB je Szene. Der Anteil ist benennbar: **+6,3 MiB
Zweitfarben-Array** (18 Lagen à 256 px) in jeder Szene; der Rest ist
Mesh-Stufen-Reserve (`meshMiB` 11,2–33,9 → 12,9–40,5 bei **gleichen** Draws und
Dreiecken, in einem Fall sogar mit weniger geladenen Meshes: 135 → 129). Die
Albedo-Arrays bleiben bei 305,4 MiB, Terrain-GPU unverändert in der Streuung.

**Bildunterschied vorher/nachher** (Pixelanteil mit Abweichung > 24):

| Szene | abweichende Pixel | mittlere Differenz R/G/B |
|---|---:|---|
| Bree-Stadt | 5,89 % | 2,8 / 3,3 / 2,5 |
| Teich schräg | 2,12 % | 2,5 / 2,2 / 1,9 |
| Teich Draufsicht | 3,29 % | 3,7 / 3,3 / 2,9 |
| Waldblock | 0,31 % | 0,4 / 0,3 / 0,3 |
| Isengard | 0,29 % | 0,3 / 0,3 / 0,2 |

Die Abweichung sitzt in Bree-Stadt auf Fachwerk und Rahmen (zweite Farbe) und im
Teich auf der Wasserfläche; Wald und Isengard sind praktisch unverändert.

### Teich: mittelblau statt weiß

Gemessen im Framebuffer: Wasserpixel = Differenz der Bilder mit und ohne
Schalter „Wasser“.

| Ansicht | Wasserpixel | vorher Mittel | vorher Weißanteil | nachher Mittel | nachher Weißanteil |
|---|---:|---|---:|---|---:|
| schräg | 23.805 | 248/248/247 | 92,2 % | **120/136/150** | **0 %** |
| Draufsicht | 35.609 | 244/244/244 | 88,0 % | **118/134/147** | **0 %** |

Belegte Flachfarbe des Materials `3100053C`: `0x07d5` = (0,384314 / 0,494118 /
0,611765) = RGB(98,126,156); gezeichnet ohne das 2×-Overbright des Objektpasses.
Die beiden anderen Wasser-Materialien (`31006748`, `310099AF`) tragen im
Client-Record selbst **Weiß** und bleiben deshalb weiß — der Export erfindet
keine Farbe.

### Adlerflug

Über dem steilsten geladenen Hang (Region 1, Block 152/149, Relief 0,97):
Einstieg über den Knopf `Fliegen`, dann 900 Schritte Vorwärtsflug.

| Wert | vorher 8840 | nachher |
|---|---:|---:|
| Mindestabstand Kamera–Gelände | 1,507 | **1,507** |
| kleinste Reserve über der Grenze 1,5 | 0,007 | **0,007** |
| Strecke | 179,35 | 179,35 |
| Gleitflug 800 Schritte, Mindestabstand | 3,57 | 3,57 |
| Austritt: Kamera über Grund | Differenz 0,000 | 0,000 |

Die Kamera **dringt nicht in den Boden**: `abstand` bleibt an der Grenze 1,5
stehen (Kontakt statt Durchstoßen), Reserve nie negativ. Beide Stände liefern
dieselben Zahlen. 19 Konsolenmeldungen je Lauf sind Höhenanfragen über den
Regionrand (`/hoehe/1/248/255` …) — in beiden Ständen gleich, kein Fehler des
neuen Standes; in den Szenenläufen 0 Fehler, 0 404.

## 4. Bilder

Alle unter `~/.cache/llb-boden-back/ausliefern/bilder/`, gleiche Kamera je Paar:

| Szene | vorher (8840 alt) | nachher (neuer Stand) | Gegenprobe 8840 nach Umschalten |
|---|---|---|---|
| Bree-Stadt | [vorher-bree-stadt.png](bilder/vorher-bree-stadt.png) | [nachher-bree-stadt.png](bilder/nachher-bree-stadt.png) | [8840neu-bree-stadt.png](bilder/8840neu-bree-stadt.png) |
| Teich schräg | [vorher-bree-teich-schraeg.png](bilder/vorher-bree-teich-schraeg.png) | [nachher-bree-teich-schraeg.png](bilder/nachher-bree-teich-schraeg.png) | [8840neu-bree-teich-schraeg.png](bilder/8840neu-bree-teich-schraeg.png) |
| Teich Draufsicht | [vorher-bree-teich-drauf.png](bilder/vorher-bree-teich-drauf.png) | [nachher-bree-teich-drauf.png](bilder/nachher-bree-teich-drauf.png) | [8840neu-bree-teich-drauf.png](bilder/8840neu-bree-teich-drauf.png) |
| Waldblock | [vorher-wald.png](bilder/vorher-wald.png) | [nachher-wald.png](bilder/nachher-wald.png) | – |
| Isengard 71,98 | [vorher-isengard.png](bilder/vorher-isengard.png) | [nachher-isengard.png](bilder/nachher-isengard.png) | – |
| Flug Start/Hang/Ende/Glitt | [vorher-flug-*.png](bilder/vorher-flug-start.png) | [nachher-flug-*.png](bilder/nachher-flug-start.png) | – |

## 5. Umschaltung 8840

| Schritt | Beleg |
|---|---|
| Alter Server (PID 23456, `serve_welt.py` ohne `--welt`, also alter Ordner) beendet | Port 8840 danach frei |
| Neuer Server: `python3 experimente/weltkarte/3d/serve_welt.py --port 8840 --welt ~/.cache/llb-welt-neu` | PID 7378, Protokoll `~/.cache/llb-welt-neu-serve-8840.log` |
| HTTP | `/`, `/welt.js`, `/objekte/index.json`, `/objekte/pool.json`, `/liveboden/manifest.json` alle **200**, 0 404 |
| Was ausgeliefert wird | `welt.js` **c5eaa68d806218d87405757fd77920385ba3d7212a8770a0e8d46ff7e32bfdeb**, Pool **Format 11**, 4.194 Meshes, 18 Zweitfarben, 3 Wasser-Materialien |
| Gegenprobe am Bild | Teich schräg und Draufsicht **byte-identisch** zum Lauf auf 8871 (gleiche SHA256); Bree-Stadt **0,00 % abweichende Pixel**; Zahlen identisch (2.802/287/1.472.682 usw.) |

**Server 8871 wurde danach gestoppt**, der Port ist frei.

### Rückfall

Der alte Ordner ist unberührt und dient als Rückfall:
`~/.cache/llb-weltkarte-3d/welt` (112.546 Dateien, 4,8 GB, Pool Format 10,
`welt.js` e869253b72d5bb0872cdf5ed57071176f803cd946aac6ed4b3511f78d4d8f747).
Hashes vor und nach dem Bau gleich (`meta.json` f406e4a7…, `objekte/index.json`
014c8a55…, `objekte/pool.json` 36dfa250…, Mesh 06001394-l0 f962c1b7…).

Zurück:

```bash
kill <PID von 8840>
cd /Users/adrian/Developer/Lotro/lotro-log-book-weltkarte
python3 experimente/weltkarte/3d/serve_welt.py --port 8840     # ohne --welt = alter Ordner
```

## 6. Aufgeräumt

- Gelöscht: **nur** der eigene Zwischenstand `~/.cache/llb-welt-neu-objekte`
  (544 MB Objektexport). Freier Platz wieder 21 GB.
- **Nicht** gelöscht: `~/.cache/llb-zweitefarbe` und `~/.cache/llb-wasser`
  (Entscheidung liegt beim Auftraggeber), ebenso die Protokolle und Skripte hier.
- Der neue Stand liegt als `~/.cache/llb-welt-neu` (4,8 GiB, 112.738 Dateien).
  Er enthält die historischen Sicherungen `liveboden-v8`, `liveboden-v9` und
  `liveboden-vor-regionen-20261212` unverändert aus dem alten Ordner; benutzt
  wird nur `liveboden/` (Manifest Version 12, Stand `070cf04009ac`).

## 7. Grenzen

- Abnahme an fünf Kameras und einem Abstand, Standbilder eines streamenden
  Viewers; keine Dauerlast- oder Bildratenmessung.
- Objekt-GPU steigt um 8–13 MiB; das ist das Zweitfarben-Array (6,3 MiB) plus
  Mesh-Stufen-Reserve. Draws und Dreiecke bleiben gleich.
- Zwei der drei Wasser-Materialien bleiben weiß, weil ihr Client-Record Weiß
  speichert. Der Teich ist der belegte Fall mit mittelblauem Wert.
- Der Pool führt die Klasse **Dekal** (Index 8), aber kein Mesh trägt sie; sie
  wird nicht gezeichnet und hat keinen Schalter. Die 556 zusätzlichen leeren
  Blockdateien kosten nur Anfragen, keine Objekte.
- Der Boden (`liveboden/`, `boden/`) wurde nicht neu gebacken, sondern
  unverändert übernommen — so verlangt.

## 8. Rohdaten

`vergleich-vorher.json`, `vergleich-nachher.json`, `vergleich-8840neu.json`,
`flug-vorher.json`, `flug-nachher.json`, `vergleich-bilder.json`, `check.py`,
`abnahme.js`, `flug.js`, `bilanz.py`, Protokolle `abnahme-lauf.log`,
`gegenprobe-8840.log`.
