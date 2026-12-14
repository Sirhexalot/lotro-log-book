# Bündelregel: Wann bekommt ein Block Schichtdreiecke, nur Basis oder nichts?

**Auftrag:** rein lesend belegen, ob der Datensatz eine Regel enthält, die (a) Schichtdreiecke,
(b) nur Basis oder (c) nichts entscheidet. Kein Bau, keine Annahme, kein Ausprobieren. Nichts
geschrieben außerhalb von `~/.cache/llb-boden-back/buendel-regel/`; `welt.js` und Port 8840
nicht angefasst; `git status` vor und nach der Prüfung unverändert (siehe Abschnitt 9).

## Ergebnis

**Ja, aber nicht als Flagge im Record-Kopf.** Der Record (`0x8001XXYY` in `client_cell_<region>.dat`)
entscheidet über zwei voneinander unabhängige Körpermerkmale:

1. **Schichtdreiecke**, wenn die Schichttabelle mindestens eine Zeile mit `faces > 0` und einen
   dazu passenden Indexpuffer hat (46.839 Blöcke; darunter die 2 mit ausschließlich einem
   entarteten Dreieck).
2. **Nur Basis**, wenn die Tabelle nur Zeilen mit `faces = 0` hat **und** hinter ihr die Kennung
   `84 00` sowie ein vollständiges 32×32-Materialraster (1.024 `u16`) steht. Das sind **2.412**
   der bisher als „ohne Basis" gezählten Blöcke.
3. **Nichts**, wenn weder eine Tabelle noch `84 00` noch ein Raster im Record steht. Das sind
   **3.723** Blöcke.

Die Aufteilung ist vollständig und disjunkt: 46.839 Blöcke mit Dreiecken (davon 2 nur ein
entartetes) + 2.412 nur Basis + 3.723 nichts = 52.974 Bündel. **Kein Kopf-Feld trennt die
Gruppen.** Damit ist die bisherige Zählung „6.137 ohne Basis
und ohne deckende Schicht" eine Aussage über das Bündel, nicht über den DAT-Record: bei 2.412
Blöcken liegt das Raster im DAT und wird vom vorhandenen Leser verworfen, bevor er es liest.

## 1. Datengrundlage und Verfahren

- 52.974 Bündel (Format 12), `bloecke/r<region>/index.json` als Bestandsliste; `ohneSchichten`
  und `ohneBasis` wie geliefert (6.135 bzw. 6.137 Einträge).
- Für jeden der 6.135 Blöcke wurde der **eigene DAT-Record** gelesen
  (`0x80000000 | region << 16 | bx << 8 | by`) und strukturell dekodiert. Zusätzlich 20 zufällige
  normale Blöcke mit Dreiecken (8 aus Region 1, je 2 aus 2/3/4/5/6/14), die beiden entarteten
  Records `80017574`/`80017773` und 20 Blöcke aus der Leermenge (10 aus Region 1, je 2 aus fünf
  weiteren Regionen).
- Tabelle und Raster werden **strukturell** gefunden, nicht über einen festen Offset: Zeilen
  validieren (`Material` in der Regionaltabelle, Maske `0x40000000…0x44xxxxxx`, Flag ≤ 3,
  `low + span ≤ 1089`), der Indexpuffer muss die Min/Max-Zusage jeder aktiven Zeile erfüllen,
  das Raster steht hinter dem `u16`-Sentinel `0x0084` und besteht aus 1.024 `u16`, die alle
  Materialien der Region nennen. Werkzeuge: `probe.py`, `leser.py`; Rohdaten in `samples.json`,
  `alle.json`, `nachbarn.json`, `verteilung.json`, `links.json`.
- Nur gelesen: `client_cell_*.dat`, `client_general.dat`, die Bündel und Radar-Kacheln.

## 2. Record-Kopf: Felder, Wertebereiche, Trennung

Kopf aller Records: `u32 id | u32 Verweis | u32 0 | u32 1089`, danach 1.089 `u16` Höhen
(33×33). Gemessen an 20 normalen, 20 leeren und 2 entarteten Records:

| Offset | Breite | Bedeutung (belegt) | normale Blöcke (20) | leere Blöcke (20) | entartet (2) | trennt? |
|---|---:|---|---|---|---|---|
| `0x0` | 4 | Record-ID `0x8001XXYY` | `8001A18B`… (8× Region 1, 2× je 2/3/4/5/6/14) | `80012F62`… `800E06C8` | `80017574`, `80017773` | nein (nur Koordinaten) |
| `0x4` | 4 | Verweis auf `0x8021…` (Landblock-Info) oder 0 | 12 gesetzt, 8× 0 | 1 gesetzt, 19× 0 | 2 gesetzt | nein (beide Werte in beiden Gruppen) |
| `0x8` | 4 | immer 0 | 20× 0 | 20× 0 | 2× 0 | nein |
| `0xC` | 4 | immer 1089 | 20× 1089 | 20× 1089 | 2× 1089 | nein |
| `0x10` | 2.178 | 1.089 Höhen `u16` | min 2.620, max 35.306 | min 0, max 45.873 | 12.466…13.040 | nein (Bereiche überlappen) |
| `0x892` | 1 | 0 oder 1 (Bedeutung offen) | 20× 0 | 18× 0, 2× 1 | 2× 0 | nein |

Über alle 6.135 Leerblöcke: `0x4` gesetzt bei 846, 0 bei 5.289; `0x892` = 0 bei 5.294, = 1 bei
841. Beide Werte kommen in **beiden** Klassen vor (`nichts`: 156 gesetzt / 3.567 ohne,
`nur_basis`: 690 gesetzt / 1.722 ohne). Auch die Höhen entscheiden nicht: 601 der „nichts"-Records
tragen `0x892 = 1` und echte Höhen, aber keine Tabelle.

**Ergebnis Abschnitt 2: kein Kopf-Feld trennt die Gruppen.** Alle Trennung liegt im Record-Körper.

## 3. Die Felder, die tatsächlich trennen

| Merkmal im Körper | Dreiecke (20) | nur Basis (2.412) | nichts (3.723) |
|---|---|---|---|
| Schichttabelle vorhanden | 20× 1 (bei den 2 entarteten 2) | 2.412× 1 | **0** |
| Tabellenzeilen | 2…55 | 2…26 (Median 2) | 0 |
| `faces` je Zeile | 2.036…11.676 gesamt | **alle 0** (2.412 von 2.412) | – |
| Sentinel `84 00` hinter der Tabelle | 20× vorhanden | 2.412× vorhanden | **0** |
| 32×32-Raster (1.024 `u16` Material) | 20× vorhanden | **2.412× vorhanden** | **0** |
| Record-Länge | 19.959…92.304 | 6.539…47.694 (Median 18.956) | 4.456…159.902 (Median 4.456) |

Die Zeilen selbst tragen das Signal: In der Leermenge hat **jede** Tabellenzeile `faces = 0`.
In den 2.412 Rasternennungen steht in 2.213 Blöcken eine Zeile mit `flag = 1`, und ihr Material
ist **immer** das häufigste Material des Rasters (2.213 von 2.213); 199 Blöcke haben keine
solche Zeile, ihr Raster ist trotzdem vollständig. 2.174 Raster sind einfarbig, 238 gemischt
(1…6 Materialien); ein gemischtes Raster zeigt eine echte Flächenaufteilung, keine Nullfüllung
(Beispiel `80019231` / `49_146`, Raster bei `0x1aba`: 537/654/578 in zusammenhängenden Feldern).

### Byte-Belege

**Nur Basis** – `80019028` (`40_144`), 6.539 Byte:

```
0x1160: 02 00 00 00                        Tabellenzeile 1: 17 Nullbytes
0x1175: 19 02 00 00 00 00 00 00 01 00 00 00 00 00 00 00 00
        -> mid 537, mask 0, flag 1, start 0, faces 0, low 0, span 0
0x1186: 00 | 0x1187: 84 00                 ein Füllbyte, dann Sentinel
0x1189: 19 02 × 1024                       Raster = 537 in allen 1.024 Zellen
0x1989: 00 00                              2 Restbytes, Recordende 0x198B
```

**Nur Basis, andere Farbe** – `80015D89` (`137_93`): gleiche Form, Raster `6d 01` = 365;
`80035742` (`66_87`, Region 3): Zeile `(292, flag 1, faces 0)`, Raster 292 × 1.024;
`8004D36C` (Region 4): Zeilen `(0), (51), (423, flag 1)`, Raster 423.

**Dreiecke mit Material aus dem Raster** – `80017877` (`119_120`), 14 Zeilen: Zeile 2
`mid 2, mask 4100EB35, flag 1, faces 0`; der Record trägt dahinter ein vollständiges Raster mit
**707 Zellen Material 2**. Dieselbe Form wie die 2.213 „nur Basis"-Blöcke, nur mit zusätzlichen
Dreiecken in anderen Zeilen.

**Nichts** – `80012F62` (`47_98`), 4.456 Byte: `0x1160: 00 00 00 00` (Tabelle mit 0 Zeilen),
danach nur Nullbytes bis zum Recordende; kein `84 00`, kein Raster. `80021B5E` (Region 2,
6.645 Byte): kein Tabellenzähler, kein Sentinel, kein Raster.

## 4. Verteilung der 6.135 und vollständige Zerlegung

| Region | Bündel | ohne Schicht/Basis | **nichts** | **nur Basis** | entartet |
|---|---:|---:|---:|---:|---:|
| 1 | 12.850 | 1.483 | 1.021 | 460 | 2 |
| 2 | 13.753 | 1.909 | 1.340 | 569 | 0 |
| 3 | 6.514 | 577 | 221 | 356 | 0 |
| 4 | 9.460 | 1.037 | 706 | 331 | 0 |
| 5 | 8.134 | 962 | 299 | 663 | 0 |
| 6 | 1.893 | 96 | 80 | 16 | 0 |
| 14 | 370 | 73 | 56 | 17 | 0 |
| **Summe** | **52.974** | **6.137** | **3.723** | **2.412** | **2** |

Die Regionssummen der bisherigen Zählung (1.483/1.909/577/1.037/962/96/73) bleiben unverändert;
sie verteilen sich nur anders auf die drei Körperklassen.

## 5. Die beiden „entarteten" Records

`80017574` (117_116) und `80017773` (119_115) sind **nicht leer**, sondern Innenraum-Records mit
**zwei** Tabellen:

| Record | Länge | Tabelle 1 | Tabelle 2 | Raster | Rest |
|---|---:|---|---|---|---|
| `80017574` | 52.880 | `0x10d5`, 1 Zeile, `mid 0`, **1 entartetes Dreieck**, Indexpuffer `0x10eb` | `0x1160`, 15 Zeilen, **5.166 Dreiecke**, Indexpuffer `0x1265` | Sentinel `0x8b79`, Raster ab `0x8b7b` (40/675/7/2/678/126) | 15.125 Byte |
| `80017773` | 59.376 | `0x105d`, 1 Zeile, `mid 0`, **1 entartetes Dreieck**, Indexpuffer `0x1072` | `0x1160`, 15 Zeilen, **6.192 Dreiecke**, Indexpuffer `0x1267` | Sentinel `0xa387`, Raster ab `0xa389` (675/2/40/7/10/678) | 15.463 Byte |

Der Leser nimmt die **erste** Tabelle als Boden (`parse_record`: `primary = tables[0]`,
`build_boden.py:285`) und sucht das Raster hinter deren Indexpuffer (`base_matrix`,
`build_boden.py:286`); dort stehen fremde Bytes, `block_basis` verwirft sie. Die zweite Tabelle
und ihr vollständiges Raster werden nie betrachtet. Damit ist „keine Basis" auch für diese zwei
eine Leserfolge, nicht der DAT-Inhalt. Wie die beiden Oberflächen (Boden/Decke) im Client
gezeichnet werden, ist aus den Bytes nicht ablesbar.

## 6. Geprüfte Kandidaten, die **nicht** trennen

| Kandidat | Befund |
|---|---|
| Leer-/Unbenutzt-Flagge | Kein Feld im Kopf; `0x8` ist immer 0, `0xC` immer 1089. Leere Records sind an fehlender Tabelle und fehlendem Sentinel erkennbar, nicht an einem Flag. |
| „Nur Basis"-Flagge | Kein Flag. Die Klasse entsteht aus `faces = 0` in allen Zeilen **und** vorhandenem Raster. `flag = 1` kommt auch in 3 von 222 normalen Zeilen vor (u. a. `80017877`, Gras) und in 199 Rasterblöcken gar nicht. |
| Wasser/Innenraum | Kein Record-Typ, kein Feld. Wasser ist ein Material, kein Recordmerkmal. Höhen und `0x892` überlappen zwischen allen Gruppen. |
| Innenraumkennung (dungeon) | Steckt laut Exporter-Doku im `0x8021`-Record (Zellen/`Dungeon_DID`), nicht im `0x8001`-Kopf. Der `0x8021`-Verweis ist bei 8 von 20 normalen Blöcken **nicht** gesetzt und bei 156 „nichts"-Blöcken schon. |
| Verweis auf Ersatz-/Fernmesh | Im `0x8001`-Kopf existiert nur der `0x8021`-Verweis. Er ist weder notwendig (8/20 normale ohne) noch hinreichend (156 nichts-Blöcke mit, 690 nur-Basis mit). Ein Mesh-Verweis im Record selbst wurde nicht gefunden. |
| Blocktyp | Kein Typfeld im Kopf; die ID trägt nur Region und Koordinaten. |
| Höhen | „nichts"-Records tragen echte Höhen (bis 45.873 im Sample), normale ab 2.620 – die Bereiche überlappen, keine Trennung. |

## 7. Hypothese „benachbarte Blöcke überlappen"

**Geometrisch ausgeschlossen.** Jeder Indexpuffer referenziert Vertex-IDs `0…1088`; das ist das
33×33-Stichprobenraster, also genau 32×32 Zellen des eigenen Blocks. Ein Dreieck kann die
Blockgrenze nicht überschreiten; ein 34. Gitterrand oder 33 Zellen kommen nicht vor. Die
Min/Max-Zusage des Indexpuffers wird beim Lesen für jede aktive Zeile geprüft (`low + span ≤ 1089`).

**Empirisch an 84 Leerblöcken (12 je Region), je 4 Seiten = 336 Seiten:**

| Nachbarseite | Anzahl |
|---|---:|
| kein Nachbar mit Dreiecken (fehlt oder `d = 0`) | 266 |
| Nachbar mit Dreiecken, aber 0 von 32 Randzellmitten berührt | 23 |
| teilweise berührt (1…31) | 13 |
| volle Randlinie berührt (32/32) | 34 |

„Voll" heißt: die Dreiecke des Nachbarn enden **auf** der gemeinsamen Linie; die Fläche des leeren
Blocks bleibt ungedeckt. Eine Überlappung, die das Loch füllen könnte, gibt es nicht.

## 8. Verteilung nach Umgebung und Radar

- Nachbarschaft (alle 6.135, aus dem Regionsindex): „nichts"-Blöcke haben im Mittel **0,37**
  Nachbarn mit Dreiecken, 2.720 von 3.723 (73 %) gar keinen; „nur Basis" im Mittel **1,57**.
  Die leeren Blöcke liegen also überwiegend am Rand der bespielten Fläche, die Rasterblöcke
  mitten darin.
- Radar-Kacheln (je 20 pro Region, 140/140 vorhanden): „nichts" Median-Helligkeit **57,1**
  (p10 27,5 / p90 109,0), 40 von 140 Kacheln mit Standardabweichung < 1 (einfarbig);
  normale Blöcke Median **64,0** (p10 33,5 / p90 100,5), nur 4 von 140 einfarbig.
  Das ist eine Korrelation mit der Kartenlage, keine Regel im Record.
- Regionen: siehe Tabelle in Abschnitt 4; keine Region besteht nur aus einer Klasse.

## 9. Ergebnis und Grenzen

**Belegte Regel (strukturell, an allen 6.135 + 20 Kontrollblöcken + 2 Sonderfällen geprüft):**

```
Tabelle mit ≥1 Zeile faces > 0 und gültigem Indexpuffer   -> Schichtdreiecke
sonst: Sentinel 84 00 + 1.024 u16 Raster hinter der Tabelle -> nur Basis
sonst                                                      -> nichts
```

Das ist **keine Flaggenregel**: kein Kopf-Feld und kein einzelnes Bit entscheidet; die Klasse
folgt aus zwei unabhängigen Körpermerkmalen (Dreiecksanzahl, vorhandenes Raster). Die Semantik
„flag = 1 heißt: Material kommt aus dem Raster" ist durch `80017877` (Material 2, 0 Dreiecke,
707 Rasterzellen Material 2) und durch 2.213 von 2.213 Übereinstimmungen in der Rasterklasse
gestützt, aber der Zeichenweg des Clients ist nicht beobachtet und bleibt offen.

**Nicht aus den Daten entschieden:**

- Ob der Client das 32×32-Raster tatsächlich als Unterlage zeichnet (die Bytes belegen nur, dass
  es vorhanden ist und dieselbe Kennung `84 00` wie in normalen Blöcken trägt).
- Ob für die 3.723 „nichts"-Blöcke eine andere Record-Familie (z. B. Zellen/Meshes über den
  `0x8021`-Record, den 156 davon besitzen) Geometrie liefert. Im `0x8001`-Record steht nichts.

**Folge für die bisherige Zählung:** „6.137 ohne Basis und ohne deckende Schicht" gilt für das
Bündel. Im DAT sind davon 3.723 ohne jede Bodenangabe, 2.412 mit vollständigem Raster und 2 mit
einer zweiten vollen Tabelle plus Raster. Die 2.412 entstehen im Leser an drei Stellen: `layer_tables`
überspringt Tabellen, deren Zeilen alle `faces = 0` haben (`build_boden.py:246`), `parse_record`
wirft danach „no plausible layer table" (`:284`), `read_block` führt den Block als höhenfeldlos
(`build_live_regionen.py:148–160`), und `block_basis` gibt ohne `index_base` sofort `None` zurück
(`build_live_boden.py:246`). Ein Fix ist hier nicht Gegenstand und nicht abgeleitet.

## 10. Arbeitsstand

`git status --short --branch` vor und nach der Prüfung identisch: `experiment/weltkarte` mit
denselben neun geänderten und sechs unversionierten Pfaden. Kein Commit, kein Push, kein Build,
kein Server, Port 8840 nicht angesprochen. Alle Belege liegen in diesem Ordner:

| Datei | Inhalt |
|---|---|
| `probe.py` | Messprogramm (nur lesend, Ausgabe in diesen Ordner) |
| `leser.py` | erster Strukturleser (verworfen, weil ohne Sentinel Anker fehlten) |
| `samples.json` | 20 normale, 20 leere, 2 entartete Records mit allen Feldern |
| `alle.json` | Zerlegung aller 6.135, Diagnose je Klasse |
| `nachbarn.json` | 84 Blöcke × 4 Seiten mit Randdeckung |
| `verteilung.json` | Radar-Helligkeit je 20 Blöcken pro Region und Gruppe |
| `links.json` | `0x8021`-Verweis je Klasse, Zielköpfe |
