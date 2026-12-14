# Objektumbau: alle Bäume und Gebäude, Instancing, LOD, Ladezeit

Arbeitsordner `/Users/adrian/Developer/Lotro/lotro-log-book-weltkarte`, Branch
`experiment/weltkarte`. Kein Commit, kein Push, keine Veröffentlichung.
Auslieferung auf dem lokalen Atlas 8840 (`~/.cache/llb-weltkarte-3d/welt`).
Ablage: `~/.cache/llb-objekte/umbau/`.

## 1. Stand und Dateien

| Datei | SHA-256 |
|---|---|
| `welt.js` (Body, ausgeliefert) | `234625b8e603b1e94487c7c4d74025f8dbe95495e0ba1492aec7671ef2f458e1` |
| `objekte/pool.json` (neu, Format 8, gemeinsam) | `ebdd2189f4162966a89561e6574150bad3a37ff22142823fbc34d56bb7028cd9` |
| `objekte/index.json` (Format 8) | `e381161f9d480bd4bc3693b89e0c8bbc79e7db9ca346d94e88d7d1f7a803dbe5` |
| `objekte/pool-1.json` (regional, weiterhin geschrieben) | `e3ced3bea32fcf717a33fb74105f2158cbe415b489b5d9403ae55a26dfd2b061` |
| `objekte/pool-14.json` | `d90b3d464efbeced1ddcf90d760d2034457150ad5c1c17f585a88c1bbdcf71ee` |
| `welt.html` (unverändert) | `e0ec43ac48892bc5b440f4361e667681859fdd9c7163f3f406ab119a11aa1477` |

Sicherung des vorherigen Stands: `welt.js.vorher`, `pool-{1,2,3,4,5,6,14}.vorher.json`
und `index.vorher.json` in diesem Ordner (Format 7, Body-Hash
`f458a642…b9f58`).

Objektpaket: 542 MB, 4.001 Meshes / 8.037 `.bin` (davon 729 erzeugte Fernkarten),
1.322 Texturen, 7 Regionsblocklisten (3.493 / 2.953 / 1.964 / 1.939 / 1.410 / 235 / 379).

Manifest `objekte/index.json` (Format 8): `meshes` 4.001, `textures` 1.322,
`meshBytes` 348.060.258, `textureBytes` 127.013.232, `farCards` 729,
Blockzahlen und Objektzahlen wie oben, `quelle`
`~/.cache/llb-weltkarte-3d/objekte-bruchtal-20261212`.

### git status

Vorher (unverändert aus der Vorsitzung, nicht angefasst): `M
docs/fachbereiche/gelaende.md`, `M docs/todos/README.md`, `M
experimente/weltkarte/README.md`, `M build_ausschnitt.py`, `M build_hybrid.py`,
`M build_mosaik.py`, `M build_prototyp.py`, `M prototyp/server.py`, `M
tests/test_gelaende.py`, `M tools/build_gelaende.py`; neu
`docs/todos/scene-calibration.md`, `docs/todos/shader-und-highres.md`,
`experimente/weltkarte/3d/`, `tests/test_boden_leser.py`.

Nachher: dieselben Änderungen plus neu `docs/todos/objekte-umbau.md`; innerhalb
des neuen Ordners `experimente/weltkarte/3d/` geändert `welt/welt.js`,
`build_welt.py`, `serve_welt.py`, neu `probe_objekte.js`,
`probe_kaltstart.js`, `umbau_ziele.py`. Keine Datei der Vorsitzung wurde
verworfen, umgeschrieben oder gestaged; kein Commit, kein Push.

## 2. Ausgangslage (nachgemessen mit demselben Prüfstand)

Bree-Kamera −51,22/−30,64, 1440×900, Live-Boden, Format 7, `welt.js`
`f458a642…`:

| Abstand | Instanzen | Draws | Dreiecke |
|---:|---:|---:|---:|
| 1,5 | 1.586 | 119 | 1.636.311 |
| 3 | 1.829 | 109 | 1.830.996 |
| 8 | 1.407 | 83 | 1.163.658 |
| 16 | 1.278 | 52 | 919.495 |

Die Zahlen bei 16 stimmen mit dem Abgabestand aus Fix 1 überein
(`delivery.json`: 919.495 / 52 / 1.278). Die Sicht grenzte am Detailwert der
letzten Stufe ab; die LOD-Stufe galt je Mesh (nächste Instanz im Blickfeld
entschied für alle).

## 3. Was geändert wurde

### 3.1 LOD je Instanz (Schritt 1)

`renderObjekte` sammelt die Instanzen jetzt je (Mesh, Stufe). Die Stufe folgt
dem Abstand der **einzelnen** Instanz; die Hysterese (8 %, `OBJ_MERGE_MARGIN`)
liegt auf der Zeile (`row.stage`) und wandert mit ihr über die Frames. Ein
nahes Haus zwingt entfernte Häuser desselben Meshes nicht mehr auf die
Nahstufe. Gezeichnet wird ein Instanzzug je (Mesh, Stufe).

Nebenbefund und behoben: `o.batches` behielt nach einer Mesh-Freigabe (LRU) den
alten Mesh-Verweis; die neu geladene Geometrie hing an einem anderen Objekt.
Die Instanzen wurden dann gezählt, aber nicht gezeichnet (im Prüfstand
`drawn` < `batchSum`, z. B. 1.123 statt 1.994). Der Batch wird jetzt auf den
aktuellen Mesh umgehängt, wenn er nicht mehr passt. Der Effekt wäre im Betrieb
als „Haus verschwindet nach dem Nachladen“ aufgetreten.

### 3.2 Sichtbarkeit von der LOD-Stufe getrennt (Schritt 2)

`mesh.visibility` ist eine eigene Grenze: die **weiteste** Stufe des Meshes
(nicht die letzte — bei nicht monotonen Detailwerten war das die Ursache des
plötzlichen Ausblendens), mal `OBJ_VIS_TAIL = 1,15`, gedeckelt auf
`OBJ_FAR + BLOCK`. Bei 1,15 ist ein Dreieck 0,87 px groß, wenn das Mesh
verschwindet; die Hysterese je Zeile (`row.vis`, `OBJ_VIS_MARGIN = 1,04`)
verhindert Flackern an der Grenze. Das alte Kriterium
(`distance − r > ranges[last]`) ist ersetzt.

### 3.3 Baum-Fernformen (Schritt 3)

Gelesen: Von 836 Baum-Meshes haben 429 nur eine Stufe; 729 Meshes enden mit
ihrer letzten texturierten Stufe vor dem Nebel (gemessen bei 900 px Höhe und
1,5 px Objektfehler). Die Client-Kette enthält bei den Mallorn-Bäumen (Region 2
und 14, 965 Platzierungen) eine **Art-2-Ferngruppe** (12 Dreiecke, Material
`31000482`) — eine untexturierte Stummelform, wie Fix 1 sie schon als
Hilfsgruppe abgetrennt hat. Sie ist als Kronenform nicht brauchbar und bleibt
unangetastet.

Entscheidung: Wo die Client-Kette vor dem Nebel endet, schreibt `build_welt.py`
**eine erzeugte Fernkarte** (zwei gekreuzte Flächen, 4 Dreiecke) mit dem
**eigenen Kronenmaterial** des Meshes und der **mittleren Vertices-Tinte** der
gröbsten Stufe. Die Karte übernimmt genau am Pixelmäß der letzten echten Stufe
(`detail × 1,2`) und ist die letzte Stufe, also bis zum Nebel sichtbar
(`OBJ_VIS_TAIL`). Sie erfindet keine Textur: UV-Rechteck und Tinte kommen aus
den Vertexdaten der gröbsten Client-Stufe, die Form aus deren Bounds.

Auswahl der Krone: nur ein echtes Cutout-Material (Alphaanteil 0,15–0,95);
Rinde ist opak (0) oder als volltransparent markiert (1,0) und wurde in einem
ersten Lauf zu braunen Rechtecken — dieser Lauf wurde verworfen. Bäume ohne
Laubmaterial (59, z. B. Totholz) bekommen keine Karte und behalten ihre
Client-Stufen. Ebenso verworfen: eine Karte mit UV 0..1 auf einem Atlasblatt
(Rinde + Baum): das UV-Rechteck wird jetzt aus dem Slot gezogen, notfalls aus
den um 1 gefalteten UVs, sonst ganzes Blatt.

Ergebnis: **729 Fernkarten** (Baum), 59 Bäume ohne Karte, 0 Karten für
Pflanzen (siehe Grenzen).

### 3.4 Laden priorisiert (Schritt 4)

`loadObjekteMesh` legt die Mesh-Hülle an und lädt **nur Stufe 0**; weitere
Stufen fordert `ensureObjekteStage` erst an, wenn eine sichtbare Instanz sie
braucht (`pumpObjekteStages`, 4 parallel). Texturen werden je Stufe
nachgefordert, nicht mehr für alle Stufen beim Mesh-Start.

Fällt die gewählte Stufe noch, zeichnet `loadedObjekteStage` die nächstliegende
geladene (erst darunter, sonst darüber) — es entsteht **kein Loch**. Geprüft mit
künstlich um 4 s verzögerten `-l1.bin`-Antworten: in 25 Proben über 15 s war
`drawn` immer gleich der gesammelten Instanzzahl (keine einzige Lücke).

### 3.5 Gemeinsamer Pool (Schritt 5)

Die sieben `pool-<n>.json` sind bis auf `region` und `bloecke` **bytegleich**
(Texturen, Materialien, Meshes, Klassennamen, Tür-/Depthmask-Namen; geprüft per
Hash über alle Schlüssel). Deshalb schreibt `build_welt.py` jetzt **ein**
`objekte/pool.json` mit `regionen: {1: [Blöcke], …}` (Format 8) und behält die
regionalen Dateien nur als Kopie bei. Der Viewer lädt den Pool einmal
(`poolLoads`, `poolBytes`), hält Meshes und Texturarrays über den Regionswechsel
(`clearObjekteRegion` statt `clearObjekte`) und wechselt nur die Blockliste.

Zähler über 1 → 2 → 3 → 4 → 5 → 6 → 14 → zurück 1 (eine Sitzung):

| Wechsel | poolLoads | Mesh-Anfragen | Stufen-Anfragen | Textur-Anfragen | Meshes | GPU (Mesh+Textur) |
|---|---:|---:|---:|---:|---:|---:|
| nach 1 | 1 | 72 | 89 | 58 | 72 | 314,3 MiB |
| nach 2 | 1 | 562 | 752 | 250 | 562 | 353,8 |
| nach 3 | 1 | 655 | 870 | 284 | 655 | 372,4 |
| nach 4 | 1 | 728 | 967 | 317 | 728 | 384,8 |
| nach 5 | 1 | 917 | 1.255 | 413 | 917 | 422,0 |
| nach 6 | 1 | 930 | 1.280 | 428 | 930 | 427,9 |
| nach 14 | 1 | 979 | 1.341 | 438 | 979 | 438,5 |
| zurück 1 | 1 | **979 (+0)** | **1.341 (+0)** | **438 (+0)** | 979 | 438,5 |

Kein doppeltes Laden: der Rückweg fordert keine einzige Datei erneut an. Die
1.081.198 B Pool werden einmal geholt. `?region=<n>` holte den Pool vorher
**zweimal** (Start lädt Region 1, dann kommt die gewählte Region dazwischen);
mit einem gemeinsamen laufenden Versprechen (`poolWait`) ist es einer.

Nebenbefund: das Objektpaket wird mit Format 8 neu ausgeliefert, damit kein
Browser Pool/Meshes/Texturen aus Format 7 mischt (`?v=8` an allen Pfaden).

## 4. Messungen

### 4.1 Meilenstein Schritt 1+2 — Bree, gleiche Kamera

| Abstand | vorher Instanzen/Draws/Dreiecke | nachher | Dreiecke |
|---|---:|---:|---:|
| 1,5 | 1.586 / 119 / 1.636.311 | 1.994 / 218 / 1.294.887 | −21 % |
| 3 | 1.829 / 109 / 1.830.996 | 2.898 / 247 / 1.276.916 | −30 % |
| 8 | 1.407 / 83 / 1.163.658 | **2.986 / 214 / 595.887** | **−49 %** |
| 16 | 1.278 / 52 / 919.495 | **4.142 / 209 / 487.829** | **−47 %** |

Frische Seite, ohne vorherige Stichprobenpunkte. Sichtbar sind 2,1- bis 3,2-mal
so viele Instanzen wie vorher (Bäume bis zum Nebel), bei rund der Hälfte der
Dreiecke. Der Regionslauf in 4.3 liegt bei 8/16 rund 2 % darunter, weil er erst
nach den Stichprobenpunkten fliegt. Bilder: `vergleich-r1-8.png`,
`vergleich-r1-16.png` (links vorher, rechts nachher, gleiche Kamera; der
Kopfbereich ist ausgeschnitten, weil der Einstiegspunkt der Seite vorher ein
anderer war).

Der Objekt-Pixelfehler steht auf **1,5 px** (Terrain bleibt 1 px). Das ist eine
bewusste Entscheidung, keine Messung am Client: mit 1,0 px und demselben
Instanz-LOD kosten die Bilder 8 → 937k / 16 → 875k Dreiecke (−19 % / −5 %),
also fast nichts gespart; bei 1,35 px wären es 8 → 700k / 16 → 625k
(−40 %/−32 %) und die Dächer eine Spur schärfer als bei 1,5. Der Wert ist eine
Konstante (`OBJ_PIXEL_ERROR`); die Messreihen in diesem Bericht gehören zu 1,5.

### 4.2 Fahrt und Rückfahrt (kein Auf-/Abploppen)

Fahrt 0 → 16 in 14 Halten (900 ms), Rückfahrt 16 → 0,5. Die Dreiecke steigen
bis etwa Abstand 2 (die Stadt füllt das Bild) und fallen danach stetig; die
Instanzzahl wächst von 584 auf 1.882, mit kleinen Rückschritten, wo Häuser an
ihre Sichtgrenze kommen und Bäume dazutreten — keine Sprünge. Die Rückfahrt
endet zahlengleich zum Hinweg:

| Abstand | 0,5 | 1,5 | 3 | 8 | 16 |
|---|---:|---:|---:|---:|---:|
| Dreiecke hin | 734.425 | 1.269.065 | 1.263.992 | 562.302 | 487.829 |
| Dreiecke zurück | 734.145 | 1.219.636 | 1.097.804 | 456.219 | 487.829 (Start) |

Bildfolge in sechs Halten: `fahrt-r1-halten.png` (0,5 / 1,5 / 3 / 5 / 8 / 16).
Kein Objekt erscheint oder verschwindet abrupt; die Stufenwechsel liegen bei
0,87 px Dreiecksgröße. Die Rückfahrt ist in allen sieben Regionen geprüft
(`zurueck` in den JSON-Dateien): 0,5 endet jeweils auf dem Hinweg-Wert
(Abweichung < 1 %, aus dem 900-ms-Raster, keine hängende Stufe).

### 4.3 Je Region (Schritt 6)

Kamera auf dem Block aus `umbau_ziele.py` (ein Haus und möglichst viele Bäume,
Block in beiden Paketen vorhanden), 1440×900. Kaltstart = frische Seite mit
`?region=<n>`.

| Region | Gebiet | 1,5 Inst/Draws/Dreiecke | 8 | 16 | Kaltstart 1. Bild / fertig | Bytes |
|---|---|---|---:|---:|---:|---:|---:|
| 1 | Angmar | 1.994/218/1.294.887 | 2.983/214/595.626 | 4.139/205/475.711 | 1,5 s / 6,2 s | 16,0 MB |
| 2 | Ältestental | 1.042/104/535.004 | 2.739/217/375.587 | 2.066/113/31.925 | 1,8 s / 9,6 s | 47,0 MB |
| 3 | Alt-Anórien | 1.686/87/1.226.163 | 1.989/91/1.441.351 | 918/44/222.076 | 2,2 s / 6,1 s | 18,2 MB |
| 4 | Minas Tirith | 1.218/122/1.143.372 | 1.832/153/1.471.374 | 1.424/127/388.277 | 1,9 s / 8,0 s | 30,6 MB |
| 5 | Die Schildinseln | 1.163/158/927.229 | 1.627/119/580.962 | 1.338/109/334.409 | 1,5 s / 7,4 s | 34,2 MB |
| 6 | Draugardh | 50/14/241.951 | 69/16/40.798 | 248/35/230.223 | 2,3 s / 5,9 s | 8,9 MB |
| 14 | Azanulbizar | 202/16/433.907 | 328/28/237.385 | 110/24/7.633 | 1,6 s / 4,9 s | 8,9 MB |

Dazu je Region 3 (Dreiecke): r1 1.276.916, r2 478.597, r3 1.836.958,
r4 1.873.636, r5 819.760, r6 117.623, r14 447.867.

GPU (JS-Buchführung Mesh+Textur, nicht Treiber): 316,6–386,7 MiB je Region;
davon **301,6 MiB Texturarrays** (konstant, nicht angefasst), Mesh-Anteil
15–137 MiB (wächst mit der Zahl geladener Meshes, LRU gibt nach 12 s frei).

Region 6 als eigener Fall: 2,3 s bis zum ersten Objektbild, 5,9 s bis fertig,
8,9 MB (4,25 MB Meshes, 3,39 MB Texturen, 0,19 MB Blöcke, 1,08 MB Pool). Der
Vorher-Wert der Bodensicht war 2,97 s / 105,7 MB; das ist der Boden, nicht der
Objektpass, und deshalb nicht vergleichbar.

### 4.4 Bodenanschluss (Fuß minus Boden, je Region)

Gemessen an den Platzierungen ±1,4 Einheiten um den Regionspunkt, Bodenhöhe aus
dem gezeichneten Gelände (`surfaceAt`), Fuß = Platzierung + `b[1] · sy`.

| Region | Häuser mit Δ<0,05 | bester Fall | Bäume mit Δ<0,05 | bester Fall |
|---|---:|---|---:|---|
| 1 | 145/303 | 0600109A, 060010F6: 0 | 238/268 | 06002A15: 0 |
| 2 | 77/244 | 060056A5: 0 | 646/650 | 06005A58: −0,0001 |
| 3 | 371/768 | 060078F6, 06007405: 0 | 136/441 | 0600179B: +0,0005 |
| 4 | 360/442 | 060078F6, 06007407: 0 | 259/332 | 06001799, 06006D73: 0 |
| 5 | 168/529 | 0600F67A, 0600F4BD: 0 | 38/604 | 0600805C: −0,0003 |
| 6 | 38/72 | 06012372: 0 | 23/34 | 06012483: +0,0012 |
| 14 | 30/135 | 06002FA3: 0 | 1/44 | 06006360: −0,0219 |

Die Abnahme „mindestens ein Haus und ein Baum je Region unter 0,05“ ist in
allen sieben Regionen erfüllt. Die *Streuung* ist ein bestehendes Platzierungs-
thema, nicht Teil dieses Umbaus: in dichten Terrassenlagen (r5 74_71, r14 202_7,
r2 75_71, r1 246_143) liegt der Fuß am Platzierungsmittelpunkt 0,1–0,6 über dem
gezeichneten Boden; das sind Hang-/Terrassenkanten und aufgeständerte Bauten,
keine Änderung an Ursprung oder Höhe (Fix 1, `vertical()/0,005`, unverändert).
Als offener Punkt benannt.

## 5. Bilder (`bilder/`)

| Datei | Inhalt |
|---|---|
| `vergleich-r1-8.png` / `vergleich-r1-16.png` | Bree, links Fix-1-Stand, rechts neu, gleiche Kamera |
| `fahrt-r1-halten.png` | Fahrt 0,5/1,5/3/5/8/16 in sechs Bildern |
| `obj-umbau-r1-16.png`, `-8.png`, `-1.5.png`, `-3.png` | Bree je Abstand |
| `obj-umbau-r1-fahrt-*.png` | Halte der Fahrt |
| `obj-umbau-r<r>-<block>-1.5.png` / `-8.png` | je Region ein Haus- und ein Baumblock |
| `kalt-umbau-r<r>.png` | Kaltstart je Region am Regionspunkt |
| `probe-objekte-umbau-r<r>.json` | alle Zahlen je Region (Abstände, Fahrt, Rückfahrt, Kontakt) |
| `probe-kaltstart-umbau.json` | Kaltstart je Region mit Bytes |
| `contact.json` | Bodenanschluss je Region |

## 6. Grenzen und offene Punkte

- **Textur-LOD nicht angefasst.** Die 301,6 MiB Texturarrays bleiben der
  größte GPU-Posten; für die Ziele dieses Umbaus war es nicht nötig. Ein
  Textur-LOD (128/64 px in der Ferne) würde die Arrays nicht verkleinern, nur
  die Upload-Menge; die Arrays selbst müssten kleiner gebaut werden (eigener
  Schritt, in `docs/todos/shader-und-highres.md` beschrieben).
- **Pflanzen haben keine Fernkarte.** 607 Pflanzen-Meshes, davon 73 mit weiter
  Sicht (bis 24 Einheiten, meist Grasfelder/Hegen). Sie kosten bei 16 den
  größten Einzelposten (Region 1: 630 Instanzen, 428k Dreiecke). Eine
  *vertikale* Karte wäre für ein von oben gesehenes Feld falsch; eine flache
  Bodenkarte wäre eine Erfindung. Deshalb bewusst nicht gemacht, benannt.
- **59 Bäume ohne Laubmaterial** (Totholz/Rinde) behalten ihre Client-Stufen
  und verschwinden an ihrem Pixelmäß; sie bekommen keine braune Karte.
- **Bodenanschluss-Streuung** in Terrassenlagen (4.4) ist ein Platzierungsthema.
- **Region 14**: Objektpaket (379 Blöcke, by 86–167) und Live-Boden (370 Blöcke,
  by 200–245) überschneiden sich nur in 93 Blöcken. Ein gemeinsamer Prüfpunkt
  mit Haus und Baum existiert dort nicht; die Abnahme nutzt je einen Haus- und
  einen Baumblock (`202_7`, `235_21`). Das ist ein Datenstand, kein Fehler
  dieses Umbaus.
- **Schatten**: der Schattenpass gruppiert jetzt ebenfalls je (Mesh, Stufe) und
  nutzt die Stufe der Zeile; ohne geladene Stufe die nächstliegende. Sichtbar
  unverändert (Nahbilder), nicht separat gemessen.
- Der Pixelfehler 1,5 px ist die einzige Bildentscheidung; 1,35 px ist
  gemessen (4.1) und einen Handgriff entfernt.

## 7. Kurzfassung

- LOD je Instanz, Sichtbarkeit separat mit Hysterese → **−49 % / −48 %**
  Dreiecke bei 8/16, dabei 2–3× so viele sichtbare Objekte.
- 729 erzeugte Baum-Fernkarten aus Client-Geometrie und -Textur; Wälder bei 8
  und 16 nicht mehr leer, Karten kosten 4 Dreiecke.
- Laden: Stufe 0 zuerst, weitere auf Bedarf; kein Loch beim Nachladen
  (4-s-Verzögerungstest), Kaltstart je Region 1,5–2,3 s bis zum ersten Bild,
  4,9–9,6 s bis fertig, 8,9–47 MB.
- Ein gemeinsamer Pool (Format 8), Regionswechsel ohne eine einzige erneute
  Datei; `?region=` holt den Pool nur noch einmal.
- Alle sieben Regionen gemessen, mindestens ein Haus und ein Baum je Region mit
  Fuß−Boden unter 0,05.
