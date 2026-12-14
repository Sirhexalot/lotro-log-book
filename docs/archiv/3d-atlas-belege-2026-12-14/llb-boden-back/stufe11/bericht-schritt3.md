# Schritt 3: Blockbündel — Stand 12.12.2026

Kein Commit, keine Veröffentlichung, kein Bake. Paket **Version 12**, Guard in
`welt.js` auf 11–12 (11 = Einzeldateien weiter lesbar).

## 1. Format

Je Block **eine** Datei `bloecke/<by>_<bx>.pak.bin`, ein zlib-Strom über:

```
'LPK1' | u32 version | u32 indexCount | u32 basisBytes
u16 maskCount | u16 chunkCount
Maskentabelle   maskCount × (u32 DID, u8 chunk, u8 Kanal)
Chunktabelle    chunkCount × (u16 Breite, u16 Höhe, u8 Anzahl)
Höhen 1089×u16 | Indizes indexCount×u16 | Basismatrix (2048+1024+2048 B)
Maskenchunks: je bis zu 4 A8-Masken in R, G, B, A
```

Masken liegen **vier je Farbkanalsatz** in einer RGBA-Textur; der Shader wählt den
Kanal über das Uniform `uMaskKanal` (`dot(sample, kanal)`). Zusätzlich lädt der
Client nur die Chunks, deren Masken die gezeichneten Schichten brauchen — die
Mittelschicht braucht drei Masken je Block, nicht elf.

Begründung des Containers: gzip im Transport hilft nicht, weil der Entwicklungss-
erver keine Inhaltskodierung setzt und die Datei auch hinter jedem anderen Host
unverändert komprimiert bleiben soll. zlib im Container ist selbstbeschreibend,
`DecompressionStream('deflate')` ist im Browser eingebaut, und ein einziger Strom
über alle Teile komprimiert besser als vier getrennte (Masken ~10:1, Indizes und
Höhen zusätzlich).

## 2. Abnahme

| Größe | Wert |
| --- | --- |
| Dateien je Block | **1** (vorher: 2 Höhe/Index + Basis + je Maske ≈ 10) |
| Bytes je Block, Median | **42.918 B (41,9 KiB)** |
| Bytes je Block, p95 | **86.342 B (84,3 KiB)** |
| Region 1, Bündel gesamt | **51,01 MiB** für 1.158 Blöcke |
| Region 1, Paket gesamt (gemessen) | **216,32 MiB** (Bündel 51,01 + Texturen 161,76 + Fern 2,55) |
| Anfragen je Block (Abstand 8) | **1,10** — 599 Anfragen für 547 geladene Blöcke inkl. geteilter Texturen (vorher 2.088 in v11, 4.430 in v9) |
| Kalt bis brauchbares Bild | **1.013 ms** ab Navigationsstart (30 Blöcke gezeichnet); erster Live-Rahmen 627 ms nach Streamstart; 21,5 MB Bündel für 547 Blöcke |
| Maskenpackung verlustfrei | **12.345 von 12.345 Masken byte-gleich** zur Quelle, 0 Abweichungen |

Hochrechnung der Bibliothek (nicht gemessen, sondern aus den gemessenen Werten):
45,2 KiB je Block × 50.000 Blöcke ≈ 2,2 GB Bündel; die Texturbibliothek wächst
mit den 749 Grundtexturen aller vier Materialtabellen auf ≈ 0,84 GB. Zusammen
≈ **3 GB** statt der 21 GB aus 475,79 MB / 1.158 × 50.000. (Die 21-GB-Zahl zählte
jede Maske je Block erneut, weil der Client sie je Block geladen hat.)

Prüfwerkzeug: `python3 experimente/weltkarte/3d/check_paket.py --alle` — es
entpackt jedes Paket, vergleicht jede gepackte Maske mit dem Byte-Strom aus dem
Client-DAT und meldet Bytes je Block.

Ausgabe (Auszug):
```
format 12 · bloecke 1158 · pakete 1158 · dateienJeBlock 1
bytesMedian 42918 · bytesP95 86342 · bibliothekMiB 51.01
maskenGeprueft 12345 · maskenAbweichend 0
```

## 3. Wirkung auf das Laden

| | v9 | v11 | v12 |
| --- | ---: | ---: | ---: |
| Anfragen bei Abstand 8 | 4.430 | 2.088 | **599** |
| geladene Bytes bis dahin | 196,8 MB | 111,6 MB | **82,8 MB** |
| GPU bei 8 | 199,4 MiB | 147,6 MiB | **118,6 MiB** |

## 4. Offen

- Die Bündel enthalten die Masken auch für Blöcke, die als Fernblock nur das
  Materialraster brauchen (rund 40 % der Bündelbytes bei Abstand 8). Ein zweiter
  Teilstrom nur mit Geometrie würde die Anfragen je Block verdoppeln — bewusst
  nicht gemacht, weil die Vorgabe „eine Anfrage je Block" lautet.
- Masken-Chunks sind 4er-Granular: braucht die Mittelschicht eine Maske, wird
  die ganze RGBA-Textur hochgeladen (bis 4× die A8-Bytes). Bei Nahblöcken ohnehin
  nötig, bei Mittelblöcken der Preis der Packung.
