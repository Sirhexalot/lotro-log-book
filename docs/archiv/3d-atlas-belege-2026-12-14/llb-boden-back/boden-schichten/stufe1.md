# Bodenumbau, Stufe 1 — Wiese 122_118 (`80017A76`)

14.12.2026 · Repo `lotro-log-book-weltkarte` (Branch `experiment/weltkarte`), nichts committet.
8840 blieb unberührt; eigene Kopie `~/.cache/llb-boden1/welt`, eigener Port **8852**
(`serve_welt.py --port 8852 --welt ~/.cache/llb-boden1/welt`, Datenordner als Symlinks auf
`~/.cache/llb-weltkarte-3d/welt`, App-Dateien `welt.html/css/js` kopiert und im Klon geändert).

## Ergebnis in einem Satz

**Das Bild trägt in der verlangten Beschränkung auf die drei Zeilen Material 0/1/2 nicht.**
Grasfarbe und Flächendeckung der drei Zeilen sind belegt richtig (inkl. Maskenorientierung und
Welt-UV), aber der Weg fehlt (er steckt in den Zeilen 3–13), in der Südostecke bleibt ein
41-Zellen-Loch, und die Blockkante zum Kachel-Nachbarn ist als gerade Helligkeits-/Inhaltskante
sichtbar. Eine Zusatzprobe mit allen 13 Zeilen mit Dreiecken zeigt: dann stimmt der Inhalt
(Weg, Felsband, Feld) mit der Kachel überein und das Loch ist weg; es fehlt nur das gebackene
Licht der Kachel.

## Was gebaut wurde

1. **Export** `experimente/weltkarte/3d/export_schichten.py` (neu, unversioniert im Repo):
   liest den Cell-Record `80017A76` über `build_boden.Client` und schreibt ein kleines Paket
   nach `~/.cache/llb-boden1/welt/schichten/` (3 aktive Zeilen) bzw. `…/schichten-alle/`
   (alle 13 Zeilen mit Dreiecken, nur als Zusatzprobe):
   - `index.json` — Zeilen mit Material, Albedo-DID, A8-Maske, Dreiecksbereich (`+0x09/+0x0B`),
     u/v/rotation/scale des Materials, Höhen-/Blockparametern,
   - `hoehe.bin` (33×33 u16, Client-Speicherordnung), `indizes.bin` (voller Indexpuffer u16),
   - `texturen/<DID>.ktx` (Albedo-Mipkette DXT1/3/5), `masken/<DID>.bin` (rohe A8-Deckung).
   Weder Leser noch Client-Record mussten ergänzt werden; alle Felder waren lesbar.

2. **Renderer** im Klon `~/.cache/llb-boden1/welt/welt.js` (Diff:
   `~/.cache/llb-boden1/schichten-welt.diff`, 370 Zeilen; im Modus `?schichten` bzw.
   `__welt.setSchichten(true)`, zusätzlich `setSchichtenSatz('grund'|'alle')`):
   - Der Haupt-Bodenshader überspringt für Block `(122,118)` Kachel und Radar
     (`uSkipBlock` → `uLand`), d. h. **im Block wird kein Kachelbild gezeichnet**.
   - Ein eigener Pass zeichnet genau die gespeicherten Zeilen der Reihe nach als eigene
     Dreieckssätze (Draw je Zeile, `drawElements(start*2, faces*3)`): Albedo als 2D-Textur mit
     **REPEAT über Welt-UV** (`u·(cos·east − sin·north)`, `v·(sin·east + cos·north)`, east/north in
     Client-Einheiten, 160 je Block; u=0,3 für Material 0/2, u=0,1 für Material 1), **A8-Maske als
     Deckung** (Masken-UV = Gitter-UV `i/32, j/32`, rohe Maske, das entspricht der
     Flips-Orientierung des Bakes), **Alpha-Test** `a ≤ 0 → discard` (Schwelle −1 des Client-Befunds
     aus `Bericht.md`, d. h. nur vollständig transparente Texel fallen weg),
     **Blend** `SRC_ALPHA, ONE_MINUS_SRC_ALPHA` = `dst = src·α + dst·(1−α)` (Atlas-Annahme laut
     Bericht). Höhen und Normalen kommen aus dem Record (33×33), identische Lichtformel wie der
     Kachel-Bodenshader (ambient + N·L·sun, ×2, sRGB, Nebel); Schatten wirft der Pass nicht.
   - Der Rest der Welt bleibt unverändert der Bake-Boden (Kachelbild).

## Die drei gezeichneten Zeilen

| Zeile | Material | Name | Tiefe | A8-Maske | Dreiecke (`+0x0B`) | Start (`+0x09`) | Albedo |
|---|---|---|---:|---|---:|---:|---|
| 0 | 0 | Bottom_Layer_Grass_Farmland | 2 | — | 1.198 | 0 | `40015178` (DXT3, 1024², 1.398.196 B) |
| 1 | 1 | Ground_Grass_Green_Yellow | 14 | `4100EE08` (128²) | 1.690 | 3.594 | `40001109` (DXT1, 1024², 699.148 B) |
| 2 | 2 | Ground_Grass_Green_Farmland | 15 | `4100EE09` (128²) | 812 | 8.664 | `40015178` (geteilt mit Zeile 0) |

Reihenfolge wie gespeichert (= aufsteigende Tiefe 2 → 14 → 15; im Record stehen die 13 Zeilen
schon tiefenaufsteigend).

## Zahlen (gemessen)

Browser: Chromium/Playwright über `~/.cache/llb-messplatz/messplatz.sh --prio normal`
(ein Browser), ANGLE Metal, Apple M3, WebGL 2.0; Ansicht 1600×1000; aufgenommene Werte in
`~/.cache/llb-boden1/abnahme.json`.

| Größe | Wert |
|---|---:|
| Draws des Schichtenpasses (Block 122_118) | **3** (eine Zeile je Draw) |
| Dreiecke des Schichtenpasses | **3.700** (1.198 + 1.690 + 812) |
| Rahmen gesamt (Objekte an, gleiche Kamera) | 43 Geländeknoten-Draws + 109 Objekt-Draws / 708.174 Objekt-Dreiecke; +3 Draws / +3.700 Dreiecke |
| Albedo-Texturen GPU | 2.097.344 B (2 KTX, 9 bzw. 8 Mips) |
| A8-Masken GPU | **2 Masken**, je 16.384 B (128×128×1 B) = **32.768 B** |
| Geometrie GPU (Position 13.068 + Normale 13.068 + Gitter 8.712 + Client-UV 8.712 + Indizes 44.124) | 87.684 B |
| **GPU-Speicher des Pakets** | **2.217.796 B (2,12 MiB)** |
| Dateigröße des Pakets (inkl. `hoehe.bin` 2.178 B, `indizes.bin` 44.124 B) | 2.264.098 B |
| Ladezeit des Pakets (Fetchen, KTX/Masken-Upload, Geometrie; kalt im Seitenaufbau) | **698 ms** |
| Bildrate, Kachelstand / Schichten 3 Zeilen / alle 13 Zeilen (3 s rAF) | 60,18 / 60,08 / 60,00 fps (rAF-gedeckelt, kein messbarer Unterschied) |
| Block-Mittelwert RGB, Draufsicht: Kachel / 3 Zeilen / 13 Zeilen | (76,6; 73,8; 40,1) / (87,5; 89,5; 48,1) / (95,5; 92,4; 54,1) |

Der Block braucht für die drei aktiven Zeilen **zwei** A8-Masken (Zeile 0 hat keine; Zeile 2
verweist auf `4100EE09`), zusammen 32.768 Byte. Der ganze Record hätte 12 Masken (196.608 B) und
13 Zeilen mit 7.354 Dreiecken (Zusatzpaket 12.169.028 B GPU, 57 ms Nachladen).

## Bilder

Ordner `~/.cache/llb-boden-back/boden-schichten/stufe1-bilder/`:

- `1-kachel.png`, `1-schichten.png`, `1-vergleich.png` — **dieselbe Wiese, dieselbe Kamera**
  (1600×1000, Block zentriert, `dist 1,9`, `pitch 0,62`, `yaw 0,35`, Gebäude/Bäume/Requisiten/
  Schatten/Marker ausgeblendet, damit die Bodenfläche beurteilbar ist), links Kachelstand
  (Bake-Boden), rechts die drei Zeilen.
- `2-oben-vergleich.png` — Draufsicht (`pitch 1,45`, `dist 2,0`), gleiche Gegenüberstellung.
- `3-kante-vergleich.png` — **Nahaufnahme der Kante zum Nachbarblock** (Ostkante 122_118 →
  123_118, `dist 0,85`, `pitch 0,42`, Blick nach Osten), links Kachelstand, rechts Schichten.
- `4-kante-alle-vergleich.png` — Zusatzprobe derselben Kante mit **allen 13 Zeilen**.
- `5-offline-drei-zeilen.png` — unabhängige Offline-Rechenprobe (PIL, `build_boden.bake_block`
  nur mit Zeilen 0/1/2, ohne Licht) als Kontrolle der Masken-/Texturorientierung.

(Rohaufnahmen unter `~/.cache/llb-boden1/bilder/`.)

## Urteil

| Kriterium | Befund |
|---|---|
| **Grasfarbe** | ja — grüne Basis (Zeile 0) mit gelb-grünem Feld (Zeile 1/2) an der richtigen Stelle; Form deckt sich mit der Offline-Rechenprobe der drei Zeilen. Die Fläche ist heller als die Kachel (Blockmittel 87,5/89,5/48,1 gegen 76,6/73,8/40,1), weil der Kachel-Bake gebackenes Licht/Schatten enthält, der Schichtenpass nicht. |
| **Weg** | **nein** — die Wege/Schlamm-/Felsflächen liegen in den Zeilen 3–13 (u. a. `Dirt_Plants_Patchy` 864 Dreiecke, `Dirt_Evendim_Lakebed_Mud` 334, `Dirt_Mud_Dark` 246, `Cliff_Farmland_EW/NS/Top` 1.764); Material 0/1/2 sind reine Graszeilen. |
| **Keine Kachelkante im Block** | ja — der Block zeichnet kein Kachelbild (auch kein Radar); unter den Schichten liegt nur die flache Landesfarbe. |
| **Keine Doppeldeckung** | ja — jede Zeile genau einmal in gespeicherter Reihenfolge über der flachen Unterlage; keine Kachel darunter, kein doppelter Pass; Deckung nur aus der jeweiligen A8-Maske (Zeile 0 deckend), Überlagerung wie im Client (Blend nach Befund). |
| **Keine Naht** | **nein** — (a) 41 der 1.024 Zellen (4,0 %, Südostecke) haben in den Zeilen 0–2 **kein Dreieck** (Basistabelle dort Material 7 `Dirt_Mud_Dark`), es bleibt ein treppenförmiges Loch mit flacher Landesfarbe; (b) die Blockkante zum Kachel-Nachbarn ist als gerade Helligkeits-/Inhaltskante sichtbar (fehlender Weg + fehlendes gebackenes Licht). |

**Gesamturteil: trägt nicht** — in der verlangten dreizeiligen Fassung. Die Technik selbst ist
belegt: mit allen 13 Zeilen des Records verschwindet das Loch, Weg und Felsband stehen an der
richtigen Stelle, die Kante zeigt nur noch den Helligkeitsunterschied aus dem fehlenden
gebackenen Licht (die Kachel hat ähnliche Blockkanten durch ihre Lichtmasken). Für einen
tragfähigen Einzelblock braucht es also die Detailzeilen (oder mindestens die Zeilen mit
Dreiecken) und für die Kantengleichheit eine Lichtquelle bzw. die gebackene Lichtmaske.

## Grenzen

- Blend-Formel `dst = src·α + dst·(1−α)` ist die im Atlas implementierte Annahme aus
  `Bericht.md`, kein zusätzlicher Client-Befund; Alpha-Test-Schwelle −1 (nur `a = 0` fällt weg).
- Der Schichtenpass beleuchtet mit derselben Formel wie der Kachel-Bodenshader, wirft aber
  keine Schatten und liest keine gebackene Lichtmaske.
- Die Sichtprüfung der Fläche wurde mit ausgeblendeten Objekten (Gebäude, Bäume, Requisiten)
  gemacht, damit die Bodenfläche nicht von Baumkronen verdeckt ist; mit Objekten ist der Block
  baumbestanden und die Fläche kaum beurteilbar.
- 8840 und `~/.cache/llb-weltkarte-3d/welt` wurden nicht verändert; der Server auf 8852 läuft
  nur aus der Kopie.
