# Bewuchs: Kandidatenexport und Renderer

14.12.2026 · Repo `lotro-log-book-weltkarte`, Branch `experiment/weltkarte`. Gebaut wurde ausschließlich in der eigenen Kopie
`~/.cache/llb-bewuchs/welt` (APFS-Klon von `~/.cache/llb-welt-neu-raster`, Basis `welt.js` `079bff80…`). Port **8840 wurde nicht angefasst**; Vorschau auf **8870**, die Saat-Vergleichskopie auf **8871**. Nichts committet oder gepusht.

## Ergebnis in drei Sätzen

Die Kandidaten je Block sind nach den belegten Regeln (17×17-Szenenraster, ein Kandidat je Quellenzeile, Hash `0x8B4BF0`, zwei Tore, `AllowProceduralContent`, 40°/10°-Flächentest) berechnet und als eigenes Datenfeld (20-Byte-Sätze) an die Blockpakete angehängt: **1.369.212 Kandidaten in 167 von 169 Blöcken** des Bree-Ausschnitts (Region 1), 27,4 MB.
Der Renderer zeichnet zwei gekreuzte Quads je Kandidat mit Alpha-Test aus dem Atlas-Alpha (Schwelle 0,60), Fuß auf der gezeichneten Geländehöhe und derselben Beleuchtung wie der Boden; die Distanzleiter endet bei **0,4 Atlas-Einheiten (8 Sektoren = 80 Client-Einheiten)**, weil 0,5 bereits 326.712 Dreiecke bei Abstand 1,5 einreicht.
Die Abnahme ist bestanden: gleiche Kamera vorher/nachher in Wiese, Wald und Teich, Fahrt 1,5→8 mit unveränderten 255.860 eingereichten Dreiecken, Fußabweichung ≤ 0,000004 Einheiten im Radius, und Bree-Stadt/Wald/Teich ohne Rückfall gegen 8840 (60 fps, gleiche Gelände- und Objekt-Draws).

## Voraussetzungen (vor dem Bau geprüft)

| Voraussetzung | Befund |
|---|---|
| Atlas lesbar | `4100985A`, `4112C911`, `4112C921`, `4112C91A`, `4112C8FA`, `41009852`, `41004FBA`, `411A0B0E`, `411A0BEA`, `4112C23A`, `41004FB1`, `4100975A` aus `client_highres*.dat`, DXT3, Alpha 0…255; `probe_terrain_surfaces.decode_surface` liefert RGBA. |
| Zellwort im Datenstand | Das 17×17-Raster steht in `client_cell_1.dat` bei `+0xCD8`/`+0xCDC`; `Client.block()` liest den Record. Alle 289 Wörter je Block vorhanden. |
| Raster je Block | `block.basis` (32×32 `uint16`) ist für alle geprüften Blöcke belegt (z. B. 119_119, 120_120, 122_126). |
| Szene je Zelle | `0x11000000` (Region 1) löst 745 Szenenschlüssel auf `0x0200xxxx` auf; `0x45` → `02000040`, dessen Unterszenen `020000E0` (78 Zeilen) und `020003A2` (25 Zeilen). |
| Materialflags | `19000000`: 1.098 Zeilen, 968× `01`, 130× `00` am Tail-Byte +61 — deckt sich mit dem Beleg. |

## 1. Export

Datei: `experimente/weltkarte/3d/build_bewuchs.py`.

- **Szenen:** `SceneBook` (`build_bewuchs.py:118`) liest das Szenenverzeichnis (Region 1 `11000000`, Region 2 `11000001`, … nach demselben Versatz wie die Materialtabelle, `:404`) und die Zeilenlisten. Eigene Zeilen stehen bei `+0x12` (197-Byte-Zeilen), Unterszenen bei `+0xC0` (`u8 2`, `u32 n`, `n × (u8 3, u32 DID)`), die zweite direkte Liste wird über die Zeilenvalidierung gesucht (`+0xBD` = Entity-DID `0x47……`, `+0x31` = p in [0,1]).
- **Hash:** `rand()` (`:97`) ist `0x8B4BF0` exakt: `t=(A·B)·B; u=B·0xB59AF925; t=(t·C)·C·0x2BD38901; t+=0x6B3C5F11; t·=A; u-=t; u+=C·0x62433D7D; R=u>>16`, geteilt durch 65536. Achsen-Salze `0x515E71/0x0DE876C7/0x17E0784F`; Saat `C = 0x9B178150 + 0x2D41BF19·k + Salz`; `B = 17·x+y+0x3556F7`; `A` = Zellsaat `2·Gruppe + 257·Variante + 5` (Schalter `--saat one` setzt 1).
- **Platzierung:** ein Kandidat je Quellenzeile im Rechteck `+0x01…+0x18`, Zelle = Stützpunkt `(i,j)` · 10 + 5 Client-Einheiten. Die beiden Tore: `R < p` (`+0x31`) und `R ≤ 0,75`. Die beiden Tor-Salze (`0x6A2E5B`, `0x31C9D7`) sind im Disassembly nicht aufgelöst; sie ändern nur die konkrete Ziehung, nicht die Verteilung (im Bericht als offen benannt).
- **Material:** `material_flags()` (`:196`) liest das `AllowProceduralContent`-Byte jeder `19000000`-Zeile; geprüft wird die 32×32-Basiszelle(n) um den Kandidaten im Radius `+0x88` (0,10 bzw. 0,05); ein `00` verwirft (`:487`).
- **Neigung:** `surface_normals()` (`:300`) bildet die beiden Geländedreiecke der Zelle aus dem 33×33-Höhengitter (Diagonale a–d wie der Boden) und verlangt bei positivem Radius `+0x8C` Normalen-Z ≥ `+0x94` und Skalarprodukt ≥ `+0x98` (40°/10°); die 28 Zeilen mit Radius 0 überspringen den Test.
- **Karte:** Breite/Höhe kommen aus dem Mesh der Quellenzeile (Entity → Mesh → Material → Surface-Gruppe → erster Atlas, `Visuals` `:234`); die Höhe folgt dem Atlasband (`(v1−v0)/(u1−u0)`), damit die Textur nicht verzerrt wird. Das Rechteck der Zeile ist das Streufeld, nicht die Kartengröße.
- **Datenfeld:** `pack_record()` (`:306`) schreibt 20 Byte je Kandidat: `x,y` (0,1 Client-Einheiten), `yaw`, `w,h` (0,01 Client-Einheiten), `u0,v0,u1,v1` (1/65535), Atlas-Layer, Pad. `add_frill_section()` (`:360`) hängt `u32 Anzahl` + Sätze an das entpackte `LPK1`-Paket und setzt Version 13; der Parser in `welt.js` liest den Abschnitt nach den Maskenchunks (`parseLivePak`, Cache-`welt.js:2722-2746`).

**Mengen (Region 1, Blöcke x 116…128 / y 114…126 = 169):**

| Größe | Zahl |
|---|---:|
| Kandidaten | 1.369.212 |
| Blöcke mit Kandidaten | 167 / 169 |
| Ø je Block | 8.199 |
| Datensatz | 27.384.240 Byte |

| Block | Kandidaten | Quellenwurf | Dichte | Material | Neigung | kein Gras |
|---|---:|---:|---:|---:|---:|---:|
| 120_120 (Teich/Breefeld) | 6.767 | 8.509 | 4.300 | 1.483 | 4.695 | 6.125 |
| 121_124 (Wiese 8001797C) | 10.354 | 8.892 | 5.181 | 18 | 5.263 | 5.734 |
| 122_126 (Wald 80017E7A) | 10.476 | 5.806 | 3.507 | 0 | 60 | 1.167 |
| 119_116 (Bree-Stadt 80017774) | 4.707 | 3.245 | 1.849 | 0 | 860 | 2.623 |

Summen der Verwerfungen über alle 169 Blöcke: Quellenwurf 1.127.116, Dichte 599.959, Neigung 355.777, Material 62.224, Szenen ohne Eintrag 2.699, Zeilen ohne Gras-Atlas 804.654 (Bäume, Blumen und Nicht-Frill-Szenen; keine Grasablehnung). Rohdaten: `~/.cache/llb-boden-back/bewuchs-bau/export.json`.

**Grenze des Baus:** Nur Region 1 ist gebaut. Die Stichprobe in Region 2 (Blöcke 28_147…28_149) hat 289×0 Wörter, also Default-Szene ohne Quellen; die Tabellen `11000007`/`1100000A` lassen sich mit dem 17-Byte-Satz nicht validieren. Weitere Regionen brauchen ihre eigene Szenentabelle, bevor Zahlen belastbar sind — deshalb stehen sie hier offen statt geschätzt.

## 2. Renderer

Datei: `~/.cache/llb-bewuchs/welt/welt.js` (Kopie der Vorschau), Diff zur Basis: `experimente/weltkarte/3d/welt-bewuchs.patch` (504 Zeilen).

- **Nahbereich:** `renderBewuchs()` (`welt.js:7636`) zeichnet je Block ein `drawElementsInstanced` über 12 Indizes (zwei gekreuzte Quads, 4 Dreiecke je Kandidat). Instanzdaten (Ort, Gier, Größe, UV-Rechteck, Atlas-Layer) werden einmal je Block gebaut (`ensureBewuchsBlock`, `:7566`).
- **Alpha-Test:** `setupBewuchsShader()` (`:7436`): `discard`, wenn `TexturAlpha − uThreshold − 0,001 < 0` — das ist `2B000003` (Atlas-Alpha, Schwelle 0,60). Der Schalter `?alpha=vertex` bildet `2B000007` nach (nur Vertex-Alpha, hier 1 → volle Rechtecke).
- **Distanz:** Leiter 0/8/10/12/14/16 Sektoren à 10 Client-Einheiten; gewählt **8 Sektoren = 80 Client-Einheiten = 0,4 Atlas-Einheiten** (`FRILL_SECTORS`, `:24`). Ausblendung zwischen 0,72·R und R im Fragment (Alpha, kein hartes Ende), Blöcke werden erst bei R+1,6 freigegeben — kein Aufploppen am Rand.
- **Beleuchtung:** dieselbe Formel wie Boden und Objekte (`uAmbient + uHemi·n.y + |N·L|·uSun`, ×2 vor sRGB, gleicher Nebel) — kein eigenes Lichtmodell.
- **Fuß auf dem Boden:** Höhe aus `drawnHeight()` (dieselbe Node-Höhe und Diagonale wie das gezeichnete Gelände), Rückfall auf das 33×33-Blockgitter nur wenn der Node fehlt. Wechselt der Gelände-LOD eines Blocks, wird sein Instanzpuffer neu gebaut (`:7660`). Messung `bewuchsCheck()`: größte Abweichung im Radius **0,000004 Einheiten** (Wiese/Wald/Teich), außerhalb des Radius (voll ausgeblendet) ≤ 0,019.
- **Atlas:** 12 Layer à 1024² als `sampler2DArray` (48 MB VRAM), WebP lossless aus den DATs (`export_atlases`, `build_bewuchs.py:340`); `41009852` (512²) wird auf 1024² skaliert, damit ein Array eine Größe hat.

## 3. Budget und Radius

Eingereichte Dreiecke bei **Abstand 1,5** (Kamera 1,5 über Grund), je Radiusstufe:

| Radius | Sektoren | Wiese | Wald | Teich | Stadt |
|---|---:|---:|---:|---:|---:|
| 0,4 | 8 | **255.860** | **244.616** | **224.168** | **96.408** |
| 0,5 | 10 | 326.712 | 290.732 | 273.928 | 103.620 |
| 0,6 | 12 | 388.984 | 394.384 | 273.928 | 124.740 |
| 0,7 | 14 | 430.888 | 442.632 | 315.520 | 132.796 |
| 0,8 | 16 | 482.960 | 481.812 | 323.576 | 142.364 |

Die Wiese überschreitet ab 0,5 das Budget von 300.000; **0,4 ist die größte Leiterstufe darunter** und bleibt unverändert in der Dichte. Am Boden (Kamera 0,12 über Grund) sind es 306.556 Dreiecke in 8 Blöcken — die Budgetregel gilt dem Abstand 1,5, dort sind es 255.860 in 7 Blöcken.

## 4. Abnahme

Bilder und Messwerte: `~/.cache/llb-boden-back/bewuchs-bau/bilder/`, Zahlen in `abnahme.json`, `vergleich-8840.json`, `fahrt.json`.

**Gleiche Kamera, vorher/nachher (Bewuchs aus/an), 1440×1000:**

| Bild | Kamera | Dreiecke | Draws | fps vorher → nachher | p95 vorher → nachher |
|---|---|---:|---:|---|---|
| `wiese-vorher/nachher.png` | Wiese 121_124 | 0 → 306.556 | 0 → 8 | 58 → 60 | 21,9 → 19,1 ms |
| `wald-vorher/nachher.png` | Wald 122_126 | 0 → 283.796 | 0 → 8 | 60 → 60 | 18,7 → 19,2 ms |
| `teich-vorher/nachher.png` | Teichufer 120_120 | 0 → 133.424 | 0 → 7 | 60 → 60 | 18,2 → 18,3 ms |
| `stadt-vorher/nachher.png` | Bree-Stadt 119_116 | 0 → 102.052 | 0 → 7 | 60 → 60 | 18,3 → 18,7 ms |

Vorher steht in allen vier Fällen nackter Boden; nachher liegt Gras mit Blüten/Farn auf demselben Gelände, ohne Verschiebung von Gelände, Objekten oder Kamera.

**Fahrt 1,5 → 8** (Wiese, dieselbe Blickrichtung): `flug-1_5/3/5/8.png` und `fahrt-1_5-0…2` / `fahrt-8-0…2.png`. Die eingereichten Dreiecke bleiben über alle Höhen **255.860 in 7 Blöcken**, fps 60, p95 18,4–19,0 ms. Neue Blöcke kommen ausschließlich am Radiusrand hinzu, wo die Alpha-Ausblendung bereits 0 ist; innerhalb des Radius liegt jeder Fuß auf der gezeichneten Höhe (Messung oben) — kein Aufploppen, keine schwebenden Karten.

**Kein Rückfall gegen 8840** (identische Kamera, 8840 ohne Bewuchs, 8870 mit):

| Ansicht | 8840 fps / p95 | 8870 fps / p95 | Gelände-Draws/-Dreiecke | Objekt-Draws/-Dreiecke | Bewuchs |
|---|---|---|---|---|---|
| Wald | 59 / 26,2 ms | 58 / 26,3 ms | 133 / 125.374 | 207 / 563.894 | 8 Draws / 283.796 |
| Teich | 60 / 18,8 ms | 60 / 18,3 ms | 134 / 135.408 | 154 / 124.394 | 7 / 133.424 |
| Stadt | 60 / 18,1 ms | 60 / 18,8 ms | 285 / 165.062 | 228 / 854.444 | 7 / 102.052 |

Gelände- und Objektpfad sind in beiden Builds identisch; der Unterschied ist genau der zusätzliche Bewuchs-Pass.

## 5. Entscheidung der beiden Schalter (mit Bildbeleg für beide Werte)

**Shader (Alpha):** `2B000003` (Atlas-Alpha, Schwelle **0,60**) ist gewählt.
- `alpha-060.png` (Schwelle 0,60) und `alpha-010.png` (0,10): beide zeigen Gras, 0,60 schneidet die Halme sauberer aus, 0,10 behält mehr Fransen. Die Schwelle 0,10 gehört ohnehin zur `DepthFade`-Familie (`2B000000/1/4/5`), die für diese Quellen nicht gilt.
- `alpha-vertex.png` (`2B000007`, Vertex-Alpha): die Quads erscheinen als **schwarze Rechtecke**, weil das Vertex-Alpha 1 ist und die Textur nicht mehr schneidet — gegen die Spielaufnahmen in `~/.cache/llb-spielbilder` (freistehende Halme, kein Rechteck) eindeutig falsch. Damit ist `2B000003` am Bild entschieden.

**Saat A:** Byte-Summe (`--saat sum`, der Pfad bei nicht gesetztem `[[Block+0x14]+0x150]`) ist gewählt.
- `saat-summe.png` (306.556 Dreiecke, 76.639 Kandidaten im Bild) und `saat-eins.png` (307.412 / 76.853): beide Streuungen sind uniform und im Bild nicht unterscheidbar; die Spielaufnahmen geben keine blockgenaue Punktliste her. Da das Flag nicht im Record steht und die Byte-Summe der dokumentierte Weg bei ungesetztem Flag ist, bleibt sie die Vorgabe. (Die Vergleichskopie läuft auf 8871, `~/.cache/llb-bewuchs/welt-saat1`.)

## 6. Was offen bleibt

- **Andere Regionen:** nicht gebaut (siehe Grenze des Baus). Region 1 ist die belegte Region; die Szenentabellen 11000007/1100000A sind mit dem 17-Byte-Satz nicht validiert.
- **Tor-Salze:** die beiden Bernoulli-Ziehungen (`R<p`, `R≤0,75`) nutzen nicht belegte Salze; die Verteilung ist exakt, die konkreten Punkte können vom Client abweichen. Zusammen mit dem unbekannten Blockflag ist die Punktlage je Block nur bis auf diese Offenheit reproduziert — wie in `bewuchs-regel/letzte-belege.md` beschrieben.
- **Kartengröße:** aus dem Mesh der Quellenzeile und ihrem Atlasband, nicht aus dem Streurechteck; das Rechteck streut nur den Kandidaten.
- **Szenen ohne Gras-Atlas** (Bäume, reine Blumen-Szenen, Wasser) liefern keine Kandidaten; ihre Zeilen zählen unter „kein Gras“.
- **8840** blieb unberührt; die Vorschau läuft auf 8870, die Saat-Vergleichskopie auf 8871.

## Dateien

- Export: `experimente/weltkarte/3d/build_bewuchs.py` · Test: `tests/test_bewuchs.py` (9 Tests, grün)
- Renderer: `~/.cache/llb-bewuchs/welt/welt.js` (SHA-256 `581bfa19648feccde04d26936062645f0a4e80cff547f95ec6ab70378bf1774e`), Diff `experimente/weltkarte/3d/welt-bewuchs.patch`
- Abnahme: `experimente/weltkarte/3d/probe_bewuchs.js`, `probe_bewuchs_abnahme.js`
- Bilder und Zahlen: `~/.cache/llb-boden-back/bewuchs-bau/bilder/`, `export.json`, `abnahme.json`, `vergleich-8840.json`, `fahrt.json`, `regionen-stichprobe.json`
