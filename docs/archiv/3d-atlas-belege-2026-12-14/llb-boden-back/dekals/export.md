# Export der Dekals (Typ-2-Entities) – Stand 13.12.2026

Nur Export. Kein Renderer, kein Server, kein Umschalten von 8840, kein Commit,
kein Skill. Der Arbeitsbaum `/Users/adrian/Developer/Lotro/lotro-log-book-weltkarte`
ist bis auf die unten genannten Dateien unverändert; `experimente/weltkarte/3d/`
ist ohnehin nicht versioniert.

## Was geändert wurde

`experimente/weltkarte/3d/build_objekte.py`

| Stelle | Inhalt |
| --- | --- |
| `:92-93` | `CLASSES` bekommt `'Dekal'` **als letzte** Klasse (Index 8). Die Indizes 0–7 bleiben, damit gespeicherte Objektzeilen gültig bleiben. |
| `:95-107` | Begründung und Belegverweis; `DECAL_TYPE = 2`. Eine Typ-2-Entity wird nicht durch ihren Namen erkannt. |
| `:402-444` | `decal_texture()`: Physik-Record (0x47) → 0x31-Pass → 0x2B-Shader → 0x30-Parameterstufe → 0x40-Texturgruppe. Der Pass steht **nicht** 4-Byte-bündig (`80217475`: `47000B49+0x1A`; im Record selbst `+0x18` = `b7 07 00 31`, weil vorher ein u16 steht). Ein Kandidat gilt nur, wenn sein Record die eigene DID bei 0 wiederholt, den Shader bei 4 und die Stufe bei 16 trägt. Kein Feld der Kette wird anders gedeutet. |
| `:446-476` | `decal_rows()`: je Typ-2-Entity eine Zeile mit IID, Name, Position, Quaternion (Client-Reihenfolge w,x,y,z), `ortho` aus `DecalVolume_OrthoScale`, `vorlage` (0x47-DID), sowie `pass`, `shader`, `textur`. Fehlt ein Feld auf der Platzierung, steht `null` und der Grund in `grund`. |
| `:478-545` | `patch_dekals()`: schreibt **nur** den Schlüssel `dekals` in vorhandene Blockdateien. Die `objekte`-Zeilen und damit die Mesh-Indizes bleiben unangetastet. Ein Block ohne Dekals verliert einen alten Schlüssel; Dungeon-Blöcke werden wie im Objektexport übersprungen. |
| `:1477-1486` | Im Blocklauf werden die Dekals vor dem Typ-7-Filter gesammelt und je Region gezählt. |
| `:1706-1722` | Die Blockdatei bekommt `dekals`, wenn der Block welche hat; die Schlüsselmenge ist die Vereinigung aus Objekt- und Dekalblöcken, damit ein Block mit beidem seine `objekte` behält. Blöcke, die **nur** Dekals enthalten, werden dadurch erstmals geschrieben (`objekte: []`). |
| `:1794-1812` | `bericht.json` bekommt den Abschnitt `dekals` mit Zahlen je Region, Feldliste und den ausdrücklich **nicht** gespeicherten Feldern. |
| `:2256` | Neuer Schalter `--nur-dekals` (nur Blockdateien fortschreiben, kein Mesh-/Texturlauf). |

Neu: `tests/test_dekal_export.py` (8 Tests).

## Felder, die geschrieben werden – und die, die es nicht gibt

Geschrieben (nur was auf der Platzierung steht): `iid`, `name`, `position`,
`quaternion`, `ortho` (`DecalVolume_OrthoScale`), `vorlage`, `pass`, `shader`,
`textur`, `grund`.

Nicht gespeichert, weil **nicht auf der Platzierung** und damit nicht belegbar je
Dekal (stehen so auch in `bericht.json` unter `dekals.nichtGespeichert`):

- Empfängerflags (`StickToLandscape`/`Cells`/`WorldEntities`/`Water`) – Registry-Standard, nicht in `80217475`.
- `DecalVolume_DepthBias` – Enum-Standard, nicht auf der Platzierung.
- UV-Achsen und sechs Beschnitt-Ebenen – Laufzeitregel aus Quaternion und OrthoScale.
- Tiefenversatz `0,008 × Empfängernormale` – Renderregel, kein Platzierungsfeld.

`ortho` fehlt bei 703 der 7.272 Zeilen (9,7 %), vor allem Licht- und
Flecken-Dekals (`dec_ls_*`, `dec_st_shared_soot_stains`, `blood_splatter_*`).
Dort ist die Größe nicht auf der Platzierung gespeichert; sie bleibt `null`
statt aus einer Vorlage oder einem Standard geschätzt zu werden.

## Korrektur an der Belegnotiz

`regeln.md` nennt für `80217475` **eine** Platzierung. Der Block hält **zwei**
`dec_st_shared_road_mud.entity`:

| IID | Position | OrthoScale |
| --- | --- | --- |
| `0117475000000022` (die belegte) | 14,693298 / 48,090057 / 383,773651 | 8,400014³ |
| `0117475000000023` (zusätzlich) | 38,503605 / 38,830421 / 383,934723 | 6,650007³ |

Beide nutzen dieselbe Kette `47000B49 → 310007B7 → 2B000760` mit Textur
`40001317`. Der Test pinnt die zweite Zeile ausdrücklich, statt sie in die erste
zu falten.

## Zahlen je Region (Exportstand `~/.cache/llb-weltkarte-3d/objekte`)

| Region | Dekals geschrieben | Blockdateien mit Dekals | davon neu (nur Dekals) | im Client außerhalb Dungeons (Blöcke) | in Dungeon-Blöcken (übersprungen) |
| --- | --- | --- | --- | --- | --- |
| 1 | 2.890 | 310 | 56 | 2.890 (310) | 3.235 (163) |
| 2 | 4.262 | 291 | 74 | 4.262 (291) | 2.715 (163) |
| 3 | nicht exportiert | – | – | 294 (38) | 867 (18) |
| 4 | nicht exportiert | – | – | 206 (53) | 1.027 (32) |
| 5 | nicht exportiert | – | – | 157 (23) | 738 (11) |
| 6 | nicht exportiert | – | – | 31 (10) | 77 (7) |
| 14 | 120 | 46 | 41 | 120 (46) | 0 |
| 15 | – | – | – | 0 | 0 |

Gesamt im Export: **7.272 Dekals in 647 Blockdateien** (6.959 Blockdateien
gesamt), 0 ohne Textur, keine doppelte IID.

Die Spalte „geschrieben“ entspricht in Region 1, 2 und 14 exakt dem
Nicht-Dungeon-Anteil: der Objektexport überspringt Dungeon-Blöcke vor der
Entity-Schleife (`:1470 if block.dungeon: … continue`), und `patch_dekals`
hält sich an dieselbe Grenze (`:520`). Es geht keine Zeile durch einen
Lesefehler verloren
(6.125 = 2.890 + 3.235 in Region 1, 6.977 = 4.262 + 2.715 in Region 2,
120 = 120 in Region 14). Regionen 3–6 haben in diesem Export keinen
Blockordner, deshalb dort nur die Client-Zahl; ein Lauf dort würde die Ordner
mit `objekte: []` neu anlegen.

## Fünf Beispiele mit Werten

1. Wegschlamm, Block `80217475`, IID `0117475000000022`:
   Position `14,693298 / 48,090057 / 383,773651`, Quaternion
   `-0,410972 / 0,374107 / -0,559634 / 0,614781`, OrthoScale `8,400014³`,
   `47000B49 → 310007B7 → 2B000760`, Textur `40001317`.
2. Wegschlamm, Block `80217475`, IID `0117475000000023`:
   Position `38,503605 / 38,830421 / 383,934723`, Quaternion
   `-0,652278 / 0,694907 / 0,237951 / -0,187127`, OrthoScale `6,650007³`,
   gleiche Kette/Textur.
3. Spur, Region 1, Block `245-251`, IID `011F5FB000000114`
   (`dec_st_rf_ang_track_straight.entity`): Position `22,451891 / 65,575722 /
   -30,797562`, Quaternion `0,707107 / -0,707107 / 0 / 0`, OrthoScale
   `6,650010 / 4,650001 / 6,650010`, `4700261B → 3100298E → 2B000760`,
   Textur `400025EE`.
4. Licht, Region 1, Block `122-114`, IID `0117A7200000003C`
   (`dec_ls_shared_light_leaves.entity`): Position `157,734589 / 99,649918 /
   388,702179`, Quaternion `-0,684262 / 0,653031 / -0,237006 / 0,221729`,
   `ortho: null` (nicht gespeichert), `470012D7 → 31000961 → 2B000718`,
   Textur `400016A6`.
5. Licht, Region 14, Block `17-6`, IID `01E1106000000282`
   (`dec_ls_shared_light_leaves.entity`): Position `79,718765 / 80,009613 /
   210,589828`, Quaternion `0,683013 / -0,683013 / 0,183013 / -0,183013`,
   OrthoScale `10,0 / 2,650001 / 10,0`, `470012D7 → 31000961 → 2B000718`,
   Textur `400016A6`.

Verteilung im Export: 113 Namen, 107 Vorlagen, 14 Shader, 104 Texturen.
Häufigste Textur `40003202` (1.885, Schneedecke), häufigster Shader `2B000760`
(4.593).

## Wie es gebaut wurde

```bash
python3 experimente/weltkarte/3d/build_objekte.py --nur-dekals --region 1
python3 experimente/weltkarte/3d/build_objekte.py --nur-dekals --region 2 --region 14
```

Ausgabe je Region oben; Laufzeit 21 s bzw. 26 s. Ein vollständiger Regionalbau
schreibt dieselben Zeilen (Gegenprobe: `--region 1 --bereich 116,116,117,117
--ziel <temporär>` ergab für `116-117.json` exakt dieselben zwei Dekalzeilen).
Nachprüfen lässt sich der Bestand ohne Schreiben mit
`--region 1 --bereich … --nur-messung`: `bericht.dekals` nennt dann dieselben
Zahlen.

## Test

`python3 -m unittest tests.test_dekal_export -v` → **8 Tests, OK**
(14 s, inklusive eines echten Ein-Block-Baus in ein temporäres Ziel).
Geprüft: `Dekal` ist Klasse 8 ohne Verschiebung der alten Indizes; Blockdatei
`region-1/bloecke/116-117.json` enthält genau die belegte Wegschlamm-Zeile mit
allen Werten; sie enthält zusätzlich die zweite Wegschlamm-IID; `objekte` bleibt
unberührt (keine Klassenindex ≥ 8); jede Dekalzeile trägt nur die benannten
Felder, und eine fehlende Textur hätte einen Grund; Leser und Blockdatei stimmen
Zeile für Zeile überein; ein echter `build()`-Lauf auf Block `116-117` schreibt
**beides** – die Objektzeile und die zwei Dekalzeilen. Der letzte Test ist die
Regression zu einem Fehler, den die erste Fassung hatte: die Schlüsselvereinigung
hatte die Objektzeilen eines Blocks mit `[]` überschrieben; behoben in
`:1706-1708`.

## Grenzen

- Der Export beschreibt Platzierungen, keine projizierte Fläche. Empfänger,
  Beschnitt, UV und Tiefe bleiben Renderregeln und wurden nicht angefasst.
- Blöcke in Dungeons sind wie im Objektexport ausgenommen; ihre Dekals stehen
  nur in der Client-Zahl, nicht in den Dateien.
- Regionen 3–6 haben hier keinen Objektbestand; ein Lauf dort würde die
  Blockordner mit `objekte: []` neu anlegen.
- Geschrieben wurden `~/.cache/llb-weltkarte-3d/objekte/region-<n>/bloecke/`.
  Der Atlas auf 8840 liest dagegen die Kopie `objekte/r<region>/<by>_<bx>.json`,
  die `build_welt.py` aus `manifest.json` erzeugt; sie wurde nicht neu gebaut und
  kennt den Schlüssel `dekals` nicht. 8840 ist damit unberührt.
- 8840 wurde nicht abgefragt oder umgeschaltet, kein Server gestartet, nichts
  committet.
