# Client-Terrain-Shader im PoC — Herkunft, Port, Werte, Messung

Stand 12.12.2026, Zweig `experiment/weltkarte`. Nichts committet, nichts
veröffentlicht. Dieser Ordner ist die Belegstelle zum Auftrag „echten
Terrain-Shader statt der einfachen Mischung“; der Viewer selbst liegt eine
Ebene höher (`../index.html`, `../poc.js`).

Die Abschnitte unten beschreiben den ursprünglichen Port. Die später
ergänzten Sampler-Bindungen, die Rotationsbrücke und der Schattenvergleich
stehen in [DETAILS.md](DETAILS.md).

## 1. Was ausgelesen wurde

Quelle: `~/Applications/Games/Der Herr der Ringe Online/client_general.dat`,
Record-Familie `0x2B` (GLSL-Quelltext, `#version 110`, je Permutation ein Block).

| Record | Größe | GLSL-Blöcke | Rolle |
| --- | ---: | ---: | --- |
| `2B0009C7` | 1.458.366 B | 72 (36 VS + 36 PS) | der Terrain-Shader, vollständig gesichert |
| `2B0009CD` | 1.265.492 B | 72 | Schwester-Record, nur Index + Konstanten gesichert |
| `2B0009D1` | 1.268.455 B | 72 | ” |
| `2B0009D8` | 1.283.688 B | 72 | ” |
| `2B0009DD` | 1.351.671 B | 72 | ” |
| `2B000A0A` | 1.395.450 B | 72 | ” |
| `2B000A0B` | 1.410.019 B | 72 | ” |
| `2B000A1D` | 1.239.701 B | 72 | Dye-Variante (`Sampler_ColorAndDye`) |
| `2B000A96` | 1.442.309 B | 72 | ” |

`extrahiere_shader.py` schreibt je Block eine Datei `<Record>-<Nr>-<vs|ps>.glsl`
(Byte für Byte, latin-1) und je Record `-index.txt` (Blockliste mit Samplern)
sowie `-konstanten.txt` (Name, Byte-Offset, Größe). Die acht Geschwister liegen
mit `--alle` vollständig daneben; voreingestellt ist nur `2B0009C7` blockweise,
weil die Varianten des Terrain-Shaders **innerhalb** dieses Records liegen.

Der geprüfte Block:

| Block | Offset | Größe | Rolle |
| --- | ---: | ---: | --- |
| `00` VS | `0x118b63` | 2.835 B | Terrain-VS: Model→Clip, Weltposition, Normale, Nebel, Per-Vertex-Licht |
| `01` PS | `0x1197fe` | 3.830 B | Terrain-PS: zwei Materialien, Triplanar, Smoothstep-Mischung, Nebel |

Der PS liest vier Sampler: `Sampler_ColorAndGloss`, `Sampler_ColorAndGloss2`,
`Sampler_TSNormal`, `Sampler_TSNormal2`. Von den 36 PS-Blöcken des Records sind
**33** Zwei-Material-Blöcke (drei Texturprojektionen × zwei Materialien, zwei
Normalmaps); **16** davon schreiben Nebel (`ps_v1.w`), die übrigen kehren den
Nebel-Term nur weg. Block `31`/`69` sind leer, Block `33`/`71` sind der
**Normalengenerator** (`Render_LandscapeNormalGenMaterialTemplate`, ein Sampler,
gibt die kodierte Normale als Farbe aus). Einen separaten Ein-Material-Farb-PS
gibt es in diesem Record **nicht**: der Ein-Material-Fall ist derselbe Block mit
`Sampler_ColorAndGloss2 = Sampler_ColorAndGloss` und `c_SnowBlendingOpacity = 0`
— dann ist `mix(a, a, f) = a`, ohne dass eine Zeile geändert wird.

## 2. Was der Original-Shader tut (aus dem Quelltext, mit Zeilen)

Zeilenangaben beziehen sich auf `glsl/2B0009C7-01-ps.glsl` (PS) und
`glsl/2B0009C7-00-vs.glsl` (VS).

**Triplanar-Gewichte — es ist |n|⁵, nicht |n|³.** PS 59–69:
`abs(n)² · abs(n)² · abs(n)` und anschließend durch die Summe geteilt. Der
Auftragstext und `docs/todos/shader-und-highres.md` nennen |n|³; der Quelltext
rechnet in drei Multiplikationen auf die zweifach quadrierte Normale, also
`|n|⁵`. Der Port übernimmt `|n|⁵`.

**Drei Projektionen je Material.** PS 42–73: die UVs entstehen aus
`(Welt − c_ContiguousWorldBlockOffset) / c_TriplanarTextureScale`, einmal je
Achsenpaar (YZ, XZ, XY). `Sampler_TSNormal(2)` liefert die Tangentennormalen
(`(t − 0.5)·2`), PS 46–58, und wird mit denselben Gewichten zur Weltnormale
zusammengesetzt.

**Smoothstep-Kanten / Schichtmischung.** PS 34–39 und 77–90:
`b = clamp(n.y / c_SnowBlendingEdgeFactor, 0, 1)`, `s = b²·(3 − 2b)`,
dann `f = smoothstep(clamp((1/edge)·pow(|mix(n.y, 1, s)|, edge·10)·opacity))·opacity`.
PS 107 mischt `mix(base, overlay, f)` für die Farbe, PS 108 die Normale für das
Licht. `c_SnowBlendingEdgeFactor` verschiebt die Schwelle, `c_SnowBlendingOpacity`
die Deckung.

**Licht.** PS 109–112: `clamp(N_up · c_MaterialDiffuseTimesHemisphericAmbientLight
+ c_MaterialDiffuseTimesAmbientLight, 0, 1) + Vertexfarbe`, dann × Albedo.
Die Vertexfarbe ist das Per-Vertex-Licht aus dem VS: Punktlichter in der Schleife
VS 59–78 (`ARRAYBASE_16/24`, quadratische Distanzdämpfung, `N·L` geklemmt), danach
VS 79–85 das Richtungslicht `N·(−c_DirLightX_WorldSpaceDirection) ·
c_DirLightX_DiffuseColorTimesMatColor`, **einmal je `i1.x`-Wiederholung**. Das ist
der „je Repeat“-Term; ein `c41` kommt in diesem Block nicht vor.

**Zwei vor dem Nebel.** PS 113–116:
`out = fogFactor·fogColor + (1 − fogFactor)·2·color`. Die 2 steht auch in der
Konstanten `ps_c8 = (−0.5, 2.0, −2.0, 3.0)`; sie ist Absicht, nicht Fehler.
`fogFactor` kommt aus dem VS (VS 53–57, 87–90) als
`clamp((|eye−vertex| − c_DistanceFogNear)/c_DistanceFogRange, 0, 1)`.

**Kein Specular in diesem Block.** Der `pow(..., gloss·10)`-Term (PS 78–90)
speist die **zweite Mischstufe** (Schnee/Overlay), nicht einen Glanz. Die
„Specular über Steilheit“-Notiz der Vorarbeit beschreibt damit dieselbe Zeile
falsch; Glanz/env-map-Varianten sind eigene Blöcke (`ps_c9+`).

**Alpha ist konstant.** PS 117: `ps_oC0.w = ps_c5.w`. Der Layer-Blend ist
Engine-State, nicht Shader — siehe Abschnitt 4.

## 3. Port nach WebGL2 / GLSL ES 3.00

Datei: `terrain-client-2B0009C7.js` (VS + FS als Template-Strings für den
Viewer). Nur mechanische Übersetzungen, jede im Code markiert:

* `attribute` → `in`, `gl_TexCoord[0/1]` → `vTex0`/`vTex1`, `gl_FrontColor` →
  `vColor`, `gl_FragColor` → `out vec4 o`, `texture2D` → `texture`.
* `gl_Position` bleibt `gl_Position` (in ES 3.00 vorhanden).
* `uniform vec4 …[]` → `layout(std140) uniform { … }` je Stufe
  (`VSConstants`: 32×vec4 + 2×ivec4, `PSConstants`: 7×vec4).
* Sampler behalten die Client-Namen.

Zwei **PoC-Brücken** sind nötig, weil die Engine sie außerhalb des Shaders
erledigt; beide sind im Code als `POC:` kommentiert:

1. Die A8-Maske als Pass-Alpha: die lesbare PS schreibt `ps_c5.w` (konstant),
   der Engine-Blend setzt die Deckung. Der Port ersetzt **nur** die letzte Zeile
   durch `texture(Sampler_OpacityAlpha, vMaskUv).r` — unter dem Client-Namen der
   Overlay-Vorlage (`Render_Mat_Terrain_Overlay_*_OpacityAlphaTex`).
2. Die Masken-UV (`vMaskUv` aus `aGrid`), die der Client über seinen Blend-State
   führt.

Alles andere ist unverändert. `vergleiche_port.py` prüft das: es vergleicht jede
Anweisung aus `main()` des Originals mit dem Port nach den deklarierten Renames
und meldet **53/53 VS-** und **86/86 PS-Anweisungen identisch**. Eine stille
„Verbesserung“ würde den Lauf brechen.

## 4. Uniforms, Ausgangswerte und Herkunft

Slot-Namen aus den Konstantentabellen vor den GLSL-Blöcken
(`glsl/2B0009C7-konstanten.txt`). Die aktuelle Bree-Szene und die
vorläufige Zuordnung der gespeicherten Wetterwerte stehen in [SCENE.md](SCENE.md).

| Uniform | Slot | Ausgangswert | Herkunft |
| --- | --- | --- | --- |
| `c_ModelToClipMatrix` | VS c0–c3 | Kamera-MVP | Daten (Kamera) |
| `c_ModelToWorldMatrix` | VS c4–c6 | (200, 0, 0), (0, 390.62, 8.789), (0, 0, −200) | Daten: PoC-Einheit → Spielunits (0,8 Block = 160 Units; Höhe `raw·2000/65535`) |
| `c_ModelToWorldRotationMatrix` | VS c7–c9 | Identität | Daten (Normale sind schon Welt) |
| `c_WorldSpaceEyeOrigin` | VS c10 | Kameraauge in Spielunits | Daten (Kamera) |
| `c_DistanceFogNear` | VS c11.x | 300 | Profil `1A000000`, Zuordnung vorläufig |
| `c_DistanceFogRange` | VS c12.x | 2500 | Profil `1A000000`, Zuordnung vorläufig |
| `c_WorldSpaceClippingPlane0` | VS c13 | (0,0,0,1) | Daten (deaktiviert den Clipping-Test) |
| `c_DirLightX_DiffuseColorTimesMatColor` | VS c14 | (1, 1, 1)·0,55 | Profil `1A000000`, Zuordnung vorläufig |
| `c_DirLightX_WorldSpaceDirection` | VS c15 | −L, L = (−0,5; 0,72; 0,48) | Annahme: Sonne des bisherigen PoC |
| `c_PointLightX_*` | VS c16–c31 | 0; `i0 = (0,0,1)` | Daten (keine Punktlichter im PoC) |
| `i1.x` (Dir-Light-Anzahl) | VS ivec4[1].x | 1 | Daten |
| `c_TriplanarTextureScale` | PS c0.x | `200/u` je Material | halb Daten, halb Annahme (siehe unten) |
| `c_SnowBlendingEdgeFactor` | PS c1.x | 0,80 | **Annahme** (Steilheitsschwelle) |
| `c_SnowBlendingOpacity` | PS c2.x | 1,0 auf Klippen, sonst 0 | PoC-Zuordnung |
| `c_DistanceFogColor` | PS c3.xyz | (97, 118, 138) / 255 | Profil `1A000000`, RGB direkt übernommen; viertes Byte nicht zugeordnet |
| `c_ContiguousWorldBlockOffset` | PS c4.xy | Blockursprung in Spielunits | Daten |
| `c_MaterialDiffuseTimesAmbientLight` | PS c5.xyz | 0,20 · (226, 230, 240) / 255 | Profil `1A000000`, Zuordnung vorläufig |
| `c_MaterialDiffuseTimesHemisphericAmbientLight` | PS c6.xyz | (0, 0, 0) | **Annahme** |

Die Werte sind im Viewer unter **„Shader-Werte“** als Schieber justierbar
(Sonne, Ambient, Hemisphäre, Nebelstart/Nebelstrecke, Schwellwert) und über
`window.__poc.parameter({...})` setzbar.

**`c_TriplanarTextureScale`:** der Shader teilt durch diesen Wert, also ist er
„Spielunits je Texturwiederholung“. Die Materialtabelle liefert `u`, aber in
welcher Einheit die Engine ihn zur Laufzeit übergibt, steht nicht in den DATs
(die Vorarbeit nennt genau diese Lücke). Der PoC setzt `200/u`, also die
bisherige Tiling-Frequenz von Alt-PoC und Bake-Makrolage; mit `1/u` läge die
Textur 200× feiner und würde bei dieser Kameradistanz im niedrigsten Mip zu
einer Fläche verschwimmen. Das ist ausdrücklich eine **Annahme**, keine
Client-Belegstelle.

**Zweites Material:** Die lesbare PS mischt zwei Materialien über die Steilheit.
Der PoC setzt auf den **vertikalen Klippenschichten** (`axis 1/2`) als Overlay
das Gras des jeweiligen Blocks, sonst dasselbe Material (`opacity = 0`). Damit
verschwindet Fels auf flachem Grund ins Gras, wie es die Zwei-Material-These
beschreibt, während Straßen und Gras ihre A8-Masken behalten. **Welche** Schicht
welches zweite Material bekommt, ist nicht entschlüsselt (Name→Pass-Tabelle);
das ist die Zuordnung des PoC, nicht des Clients.

## 5. Bildbelege und Messung

Historische Messung vor der Bree-Szene, erzeugt von `../check_shader.js`
gegen `127.0.0.1:8850`, Chromium/ANGLE-Metal,
1440×900, M3. Ablage: `~/.cache/llb-weltkarte-poc-live/shader/`.
Der aktuelle Lauf schreibt nach `~/.cache/llb-weltkarte-poc-live/szene/`
und zeigt Live mit Bree-Szene | Alt | Bake (siehe [SCENE.md](SCENE.md)).

* `vergleich-1-5.png`, `vergleich-3.png`, `vergleich-8.png` — Alt-PoC | Client-Shader | Bake
* `pflaster-vergleich.png` — dieselbe Nahansicht (Pflaster), drei Panels
* `smoothstep-aus.png` / `smoothstep-diagnose.png` — dasselbe Bild mit dem
  zweiten Material nur auf Klippen bzw. auf allen Schichten (Diagnose-Kästchen
  „zweites Material überall“); zeigt, wie die Steilheits-Mischung flachen Grund
  ins Gras zieht und steilen Fels stehen lässt
* `alt-*.png`, `client-*.png` — die Einzelbilder
* `messung.json` — Ladezeit, fps, GPU-Zeit, Szenenwerte

Messwerte (vsync aus, damit die Kosten sichtbar werden):

| | Alt-PoC | Client-Shader |
| --- | ---: | ---: |
| fps @1,5 (ohne Limit) | 229 | 246 |
| fps @8 (ohne Limit) | 241 | 248 |
| GPU-Zeit/Frame @1,5 (Minimum aus 3 Läufen) | 2,40 ms (mit Schatten), 2,10 ms (ohne) | 2,32 ms |
| Ladezeit bis bereit | ~0,2 s | gleich (dasselbe Paket) |
| Paket | 26.736.846 B, 61 Anfragen | gleich |
| GPU-Speicher | 47.372.064 B | +8 B (zwei 1×1-Texturen, zwei UBOs) |
| Zeichenaufrufe / Dreiecke | 39 / 17.608 (Einzelansicht) | 39 / 17.608 |

Der echte Shader ist damit **nicht teurer**: die rund elf statt einer
Texturabfrage je Fragment kosten gegenüber dem Alt-Shader ohne Schatten rund
+0,2 ms/Frame (2,32 gegen 2,10 ms) und liegen gegenüber dem Alt-Shader mit
9-Tap-Schatten gleichauf (2,32 gegen 2,40 ms). Beide bleiben weit unter 16,7 ms.
Die Absolutzahlen schwanken mit der Systemlast (ein Lauf unter Last zeigte
6,7/9,1 ms); die Ordnung blieb gleich, die Einordnung stützt sich auf das
Minimum aus drei Läufen.

## 6. Was fehlt (ehrlich benannt)

* **Szenenwerte.** Der Pfad über `0x18` und `0x15` zum lokalen Bree-Himmel
  `0x1A000000` ist belegt. Zur Laufzeit fehlt die genaue Übersetzung von
  Sonnenwinkeln, gepackten Farben und Nebel; [SCENE.md](SCENE.md) trennt
  die Bytes von der Zuordnung zu den Uniforms.
* **Material→Pass-Tabelle.** Welcher Layer welche Vorlage
  (`Render_Mat_Terrain_*`) und welches zweite Material bekommt, ist nicht
  entschlüsselt. Deshalb die ausdrückliche PoC-Zuordnung in Abschnitt 4.
* **A8-Maske im Shader.** Die lesbare PS tastet sie nicht ab; der Blend-State
  ist Engine-Code. Der Port setzt sie als Pass-Alpha (Bridge) unter dem
  Client-Sampler-Namen `Sampler_OpacityAlpha`. Die 9
  `Render_Mat_Terrain_Overlay_*_OpacityAlphaTex`-Vorlagen sind der belegte Ort
  dafür, ihr Shader liegt aber nicht unter den neun Landschafts-Records.
* **Rotation/SRT der Materialien.** Die PS kennt nur einen Skalar
  (`c_TriplanarTextureScale`) und einen Blockoffset — **keine** Rotation. Die
  Materialtabelle führt aber `rotation` (z. B. Straße 300°). Der Port dreht
  daher nicht; Folge: Straßen-/Erdtexturen liegen achsenparallel statt gedreht.
  Entweder dreht die Engine die Geometrie/den Pass, oder die Rotation gehört zu
  einer anderen Vorlage. Nicht stillschweigend „nachgebessert“.
* **Normalmaps.** Im Paket liegen nur Albedo-DXTs; die PS erwartet
  `TSNormal`/`TSNormal2`. Gebunden ist eine 1×1-Fläche `(0,0,1)`, die die
  geometrische Normale unverändert lässt. Welche Textur der Client in diese
  Slots legt, ist nicht exportiert.
* **Schatten.** Dieser Block tastet keine Schattenkarte ab (`c_LandscapeShadowColor`
  gehört zu einer anderen Variante). Der Client-Shader zeigt deshalb keinen
  Schatten; der Alt-PoC behält seinen statischen 1024²-Schatten.
* **Gamma/Post.** Die 2× vor dem Nebel bleiben. Die separate, standardmäßig
  ausgeschaltete Farbkorrektur übernimmt die Gleichung aus `2B000A19`
  mit als Annahme markierten Werten. Für Bloom fehlt die Eingangstextur.
* **Objekte.** Dieselbe Methode ist auf Objekt-Shader übertragbar: `2B00078E`
  (Farbe), `2B00070E` (Farbe+Opacity), `2B0006F5`; deren Sampler nennen
  `Sampler_BakedLight`, `Sampler_BakedShadow`, `Sampler_DirLightMaskAndAmbOcc`,
  `Sampler_TSNormal`, `Sampler_Environment`. Die baked light/shadow-Masken sind
  genau das, was dem PoC fehlt, damit Objekte im selben Licht sitzen. Der Weg
  ist derselbe (GLSL lesen, Renames, UBO, Sampler-Namen); die Masken müssen
  allerdings erst exportiert werden.

## 7. Ausführen

```bash
# GLSL erneut auslesen (braucht Client + lotro-dat-exporter)
python3 extrahiere_shader.py          # nur 2B0009C7 blockweise
python3 extrahiere_shader.py --alle   # zusätzlich die acht Geschwister

# beweisen, dass der Port nichts verändert hat
python3 vergleiche_port.py

# Viewer
python3 ../serve_poc.py               # 127.0.0.1:8850
NODE_PATH=/opt/homebrew/lib/node_modules node ../check_shader.js
```
