# Bodenfehler: Diagonale und Texturmaßstab — Stand 12.12.2026

Kein Commit, keine Veröffentlichung, kein Bake, keine Bake-Neuerzeugung.
PoC-Galerie 8852 unverändert; neue Gegenprobe-Seite auf 8853.
Atlas läuft auf 8840 mit Live-Boden-Paket **Version 9** (Format-Guard in
`welt.js` auf 9). v8 gesichert unter `~/.cache/llb-boden-back/v8-lebendig`
und `~/.cache/llb-weltkarte-3d/welt/liveboden-v8`.

## 1. Diagonale (a–d)

PoC, Tiefen-Prepass jetzt (a,b,d)/(a,d,c) wie die Client-Schichten
(0,1,34)/(0,33,34). Magenta-Zähler bei gleicher Kamera:

| Block | Höhe | vorher | nachher |
| --- | ---: | ---: | ---: |
| Stadt 118_119 (531/532/565) | 20 | 29.386 | 0 |
| Stadt 118_119 | 42 | 3.496 | 0 |
| Farm 119_117 (189/222/223) | 20 | 9.195 | 0 |
| Farm 119_117 | 42 | 702 | 0 |

Atlas: `buildNodeMesh` in `welt.js` teilte jede Zelle über b–c; jetzt a–d,
gleiche Diagonale wie das Live-Mesh (Paket-Indizes, geprüft: 118_119
919/1024 a–d, 119_117 1024/1024). Bake-Rasterung (`build_boden.py`) nutzt
schon die Client-Dreiecke; das Paket selbst war richtig. Kein zweiter
Bake-Pass nötig.

## 2. Texturmaßstab

Erwartung: `1/u` Spieleinheiten, Atlas `1/(200u)`.
Pflaster u=0,15 → 6,6667 Spieleinheiten = 0,033333 Atlas;
Gras u=0,30 → 3,3333 = 0,016667; Erde 0,20 → 5,000 = 0,025000;
Weg 0,10 → 10,000 = 0,050000. (Die Vorgabe 0,03335/0,01668 rundet 6,67/200;
exakt sind 0,033333/0,016667.)

PoC vorher `tile = 200/u` (Pflaster 1333,33; Gras 666,67), jetzt `1/u`.
Messung im gerenderten UV-Sägezahn an den Kontrolldreiecken:

| Block | Höhe | erwartet | gemessen X | gemessen Y |
| --- | ---: | ---: | ---: | ---: |
| Stadt | 20 | 6,667 | 6,704 (+0,6 %) | 6,567 (−1,5 %) |
| Stadt | 42 | 6,667 | 6,723 (+0,8 %) | 7,738 (+16 %, Ansicht gestaucht) |
| Farm | 20 | 3,333 | 3,352 (+0,6 %) | 3,318 (−0,5 %) |
| Farm | 42 | 3,333 | 3,344 (+0,3 %) | 3,296 (−1,1 %) |

Atlas: `layer.scale` war bereits `1/(200u)` (ausgelesen: Gras 0,0166667,
Pflaster 0,0333333). Am gelieferten Paket gemessen (eigene Schicht, ohne
Maskenmischung): Gras **0,016808** statt 0,016667 (+0,85 %), Pflaster
**0,033723** statt 0,033333 (+1,17 %). Ein Test in Scheibenmitte:
`check_welt.js` misst jetzt bei Abstand 0,5 (vorher 6: Gras 2,5 px pro
Wiederholung, aliaste zu einem 5-px-Muster) und zählt beide Richtungen.

Mipwahl bleibt automatisch (kein Mip 0; das flimmert beim Gras 27×).

## 3. Atlas Version 9

`build_live_boden.py` VERSION 9, Guard `manifest.format !== 9`.
Paket neu gebaut: 1158 Blöcke (vorher 1157; 104_111 kam hinzu), 144
Texturen (byte-identisch), 12.345 Masken, 475,79 MiB, 24,2 s.
HTTP-Stichprobe: `manifest.json` 200 (1.868.222 B), Index 118_119 200
(47.244 B). Zwei Indexdateien unterscheiden sich (115_119, 116_117) —
Parserstand, kein Diagonaleingriff.

## 4. Kosten (Atlas, Live, 1440×900, M3)

| Abstand | Blöcke | Draws | GPU | fps | p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1,5 | 143 | 679 | 108,8 MiB | 46,9 | 35,3 ms |
| 3 | 158 | 1.009 | 113,5 MiB | 46,5 | 33,4 ms |
| 8 | 384 | 2.649 | 199,4 MiB | 9,0 | 133,3 ms |

`check_welt.js` (eigener Flug, 195 Blöcke, 148,5 MiB): p95 49,9 / 35,3 /
68,6 ms — die 19-ms-Abnahme schlägt fehl. Radar-/Objektflug 16,8–18,6 ms,
Schatten +0,0 ms, Kante Live/Radar ohne harte Linie (p95 37,2, Median 5,4).
Außerdem schlug in diesem Lauf „20 right-button turns …" fehl (Steuerung,
nicht diese Änderung). Beides steht im Bericht, blockiert Version 9 nicht.

## 5. Bilder

- PoC vorher/nachher: `~/.cache/llb-weltkarte-poc-live/gegenprobe2/`
  (`vorher-*`, `nachher-*`, `messung-*.json`), Seite http://127.0.0.1:8853/
- Atlas: `~/.cache/llb-boden-back/stufe9/` (`bree-1-5`, `bree-3`, `bree-8`,
  `pflaster-nah`, `weg`, `gras`, `farm`, `gebietsrand-live/radar/bake`)

## 6. Offen

Basismatrix-Unterlage, Objekte, Wasser, Bruchtal-Start; tote Terrassen
(`houseBounds` bleibt null, `terraceHeight` ist nirgends definiert) nicht
repariert, nur benannt.
