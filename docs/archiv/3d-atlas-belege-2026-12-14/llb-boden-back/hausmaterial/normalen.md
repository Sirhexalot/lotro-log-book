# Normalen der Hausmaterialien: Umsetzung

14.12.2026 · Worktree `experiment/weltkarte` · nichts committet, nichts veröffentlicht,
**8840 nicht angefasst**. Eigene Kopie und eigener Port: neuer Stand auf
**127.0.0.1:8862** (`~/.cache/llb-normalen/welt`), alter Stand zum Vergleich
read-only auf **8840** (`~/.cache/llb-welt-neu-bewuchs`, `welt.js` a0c9b3bc).
Grundlage: `Bericht.md` im selben Ordner.

Ergebnis in drei Sätzen: Der Export nimmt die Normalentextur als eigenen Slot
(Property `0BC3`) samt Auflösung, Format, UV-Parameter und Bild mit, dazu den
Tangentenrahmen der Vertices aus dem Mesh selbst (Normale Offset 12, zwei
Tangenten bei 36/48). Der Pool legt die Normalen in ein eigenes **lineares**
256-px-Array (Format 12): 975 Schichten, **340,79 MB = 325,0 MiB** GPU-Zuwachs.
Der Objekt-Shader baut daraus ein TBN und beleuchtet mit der Texturnormale;
Draws und Dreiecke bleiben gleich, am Bild ändern sich **44,2 % der
Fassadenpixel** um bis zu 36/255 (14 %), am Dach und Sockel entsprechend.

## 1. Was jetzt im Code steht

| Schritt | Datei:Zeile | Was passiert |
|---|---|---|
| Tangenten im Mesh lesen | `experimente/weltkarte/3d/build_objekte.py:105` (`NORMAL_VERTEX_OFFSET`, `TANGENT_AFTER_UV`, `BITANGENT_AFTER_UV`), `:922` (`mesh_slots`) | Normale bei 12, Tangente bei UV+8, Bitangente bei UV+20; gelesen nur, wenn der Stride die beiden Vektoren zulässt (UV+32). Stufen ohne Platz bekommen keinen Rahmen. |
| Rahmen je Vertex | `build_objekte.py:1051` `frame_vector` | Client-Achsen (Ost, Nord, Oben) → Atlas-Achsen (Ost, Oben, Nord) ist eine Spiegelung (det −1); die Händigkeit wird deshalb **nach** dem Tausch gegen den gespeicherten zweiten Vektor gemessen: `sign(dot(cross(N,T),B))`. Degenerierte Vertices werden (0,0,0,0). |
| Rahmen in die Stufe | `build_objekte.py:1075` `mesh_levels`, `:1138` `write_level_binary` | Binärformat **Version 3**: nach Position, UV, RGBA8 vier Byte je Vertex (Tangente als 3×int8 ×127, Händigkeit als int8). |
| Normal-Slot je Stufe | `build_objekte.py:1444` (`material_texture`), `:1275` (`NORMAL_TEXTURE_EDGE = 256`) | Property `0BC3` wird aus `weitere` herausgenommen (oder über die Property selbst gelesen, wenn sie nur dort hängt) und als `normal` geführt: Textur-DID, Originalformat/-auflösung, `uvParameter` (`03EB`). |
| Bild schreiben | `build_objekte.py:2016–2045` | `-normal.webp`, immer RGB, längste Kante 256, Qualität **90** statt 82: der Fehler landet direkt im Lichtterm, und die Quelle ist schon eine DXT1-Blocktextur. |
| Bericht | `build_objekte.py:1577` `normal_ohne_tangenten`, `:2206`, `:2429` | `normalDateien`, `normalBytes`, `materialienMitNormal`, Tangenten-Zensus, „Normale ohne Tangenten“. |
| Pool | `build_welt.py:371`, `:379`, `:628`, `:668` | Eigene Liste `normalen` (Index 0 = flache Schicht), je Material `n` (1-basiert) und `nr` (Kachelung), `textureSize = [256, 128, 256, 256]`, `POOL_FORMAT = 12`. |
| Array | `welt/welt.js:1140`, `:1148` `createObjekteNormalArray` | Eigenes **RGBA8**-Array 256², Schicht 0 = (128,128,255) = flache Normale, Mips, REPEAT. Bewusst **nicht** `SRGB8_ALPHA8`. |
| Nachladen | `welt.js:1188`, `:1197`, `:1211`, `:2027` | `ensureObjekteNormalTexture` / `pumpObjekteNormalTextures`; der Upload teilt den Pfad mit Albedo und zweiter Farbe. |
| Vertex | `welt.js:2451` | 18 float je Vertex (72 B statt 64): + aTangent (4×int8 bei 64) und aNormalSlot (4×uint8 bei 68: Schicht als uint16, Kachelung als 2×uint8). |
| Binär lesen | `welt.js:1675` | Version 3 = mit Tangentenblock; Version 2 (generierte Fernkarten) bleibt ohne Rahmen und fällt auf den geometrischen Rahmen zurück. |
| Shader | `welt.js:6959`, `:6977`, `:7004`, `:7053–7080` | `uNormale` (Sampler 3), `uNormalAn`, `uNormalFlip`; TBN je Fragment, `2*(n−0,5)`, danach `N·L` und Schatten wie vorher. |
| Schalter | `welt.js:46–57` `normalenWahl`, `:656` | `?normalen=0` schaltet die Texturnormale ab (exakt das alte Bild), `?normalflip=1` dreht die grüne Achse; `__welt.setNormalen/setNormalflip` machen dasselbe ohne Reload für die Prüfung. |

## 2. Export: was er jetzt mitnimmt

Voller Lauf über alle Regionen (`build_objekte.py --alle-regionen`,
Scan 224,9 s):

- **1.432 Materialien**, davon **1.087 mit Normal-Slot `0BC3`**,
- **974 verschiedene Normalentexturen**, zusammen **18.297.122 B (18,3 MB)**
  WebP — 974 Dateien `*-normal.webp`.
- **Tangentenrahmen:** 13.332 Vertex-Stufen mit Tangenten, 1.088 ohne;
  über **12.269.985 Vertices** gemessen: 131.057 (1,07 %) ohne gültigen
  Rahmen, Händigkeit +6.567.641 / −5.571.287. **185 Slots (4.768 Vertices,
  0,04 %) haben eine Normale, aber keine Tangenten** — dort greift der
  Rückfallrahmen im Shader.

Die vier Hausmaterialien des Befunds:

| Material | Normal-DID | Original → Export | Datei | Kachelung | Schicht |
|---|---|---|---|---|---|
| `31005ADA` Fassade/Dach | `41133973` | 512×1024 DXT1 → 128×256 | 15.800 B | 2×1 | 502 |
| `31005AD9` flacher Stein | `41133C00` | 512² DXT1 → 256² | 29.104 B | 1×1 | 501 |
| `31005B04` Sockel | `41133BDD` | 512² DXT1 → 256² | 32.024 B | 1×1 | 503 |
| `31005B07` Fenster | `41133BFB` | 512² DXT1 → 256² | 26.890 B | 1×1 | 504 |

Die **Auflösung** ist der Verlust, den der Deckel macht: die Fassadennormale
hat nativ 512×1024, im Export 128×256 (1/16 der Texel). Gemessen an den
exportierten Bildern: Median-Abweichung von der Flächennormale 13,4°
(Fassade), 16,0° (flacher Stein), 16,3° (Sockel), 16,4° (Fenster); p90
29,9°/36,8°/32,3°/44,0°. Der Bericht nennt für die原生 Client-Textur 27,1°
Median auf der Fassade — der Unterschied ist die Verkleinerung (Mittelung
benachbarter Normalen), nicht ein anderer Inhalt.

**Die neun Ausgaben des Exports** (`~/.cache/llb-normalen/objekte`, 610 MB):

| Datei | Bytes | Inhalt |
|---|---:|---|
| `bericht.json` | 66.411 | Zählungen (u. a. `texturen.normalDateien = 974`, `meshes.tangenten`) |
| `bericht.md` | 9.414 | derselbe Bericht als Text, mit der neuen Normalen- und Tangentenzeile |
| `inventur.tsv` | 1.491.442 | eine Zeile je Mesh-DID |
| `manifest.json` | 10.563.849 | Blöcke, Namen, Materialien, Texturen, Bericht |
| `manifest-meshes.json` | 8.295.336 | Meshes mit Stufen, Slots und Bericht |
| `manifest-texturen.json` | 1.054.592 | Material → `albedo` / `zweiteFarbe` / **`normal`** / `weitere` |
| `meshes/` | 424.726.528 | 7.620 Binärstufen, **Version 3** (mit Tangentenblock) |
| `texturen/` | 122.908.672 | 2.366 Bilder: 1.374 Albedo, 18 zweite Farbe, **974 Normalen** |
| `region-*/` | 71.247.872 | 13.110 Blockdateien + Index je Region |

**Format:** die Quelle ist DXT1/DXT3/DXT5 oder RGB8; BC3/BC5 wird nicht
erzeugt, weil der Auslieferungsweg WebP → `ImageBitmap` → RGBA8-Upload ist und
WebGL2 auf dem Zielrechner kein BC-Format garantiert. Die native DXT1-Kette
wäre kompakter (256² BC1 mit Mips = 43,7 KB je Schicht gegen 349,5 KB RGBA8),
verlangt aber einen KTX-Pfad mit eigenen Mip-Stufen; das ist ein eigener Posten
(§7).

## 3. Pool und GPU

| | vorher (Format 11) | nachher (Format 12) |
|---|---|---|
| Textur-Arrays | 763 (256²) + 613 (128²) Schichten | dieselben, dazu **975** Normalschichten (256², RGBA8) |
| GPU Texturen gesamt | 326.893.568 B (311,7 MiB) | **667.680.768 B (636,7 MiB)** |
| davon Normalen | — | **340.787.200 B = 340,79 MB (325,0 MiB)** |
| Download Texturen | 99.754.582 B | + 18.297.122 B (Normalen) |
| Pool-JSON | 1,0 MB | 1,1 MB (`normalen`-Liste, `n`/`nr` je Material) |

Die Rechnung: 975 Schichten × 256² × 4 B × 4/3 (Mips) = 975 × 349.525,3 B =
340.787.200 B. **Der Zuwachs liegt mit 325,0 MiB unter der Freigabe von etwa
500 MB und unter der Abbruchschwelle von 600 MB.** Die *Summe* aller
Objekttexturen liegt danach bei 636,7 MiB — das ist keine neue Ausgabe,
sondern der alte Bestand (311,7 MiB, davon 6,3 MiB zweite Farbe) plus dieser
Posten; sie steht hier, weil sie die 600 MB überschreitet.

Der Bericht hatte 1.439 Normalentexturen gerechnet; das gilt für den
Materialdatensatz der *Regel*-Auswahl (2.026 Materialien). Der ausgelieferte
Satz ist der Flag-Regelsatz mit 1.432 Materialien, davon 1.087 mit Normale und
974 verschiedenen Texten. Die GPU-Zahl skaliert damit, nicht mit 1.439.

**Vertexpuffer.** Der Rahmen kostet 8 B je Vertex (64 → 72 B, +12,5 %).

| | vorher | nachher |
|---|---|---|
| geladene Stufen, Befundkamera | 92.724.764 B | 102.701.052 B (+9.976.288 B, +10,8 %) |
| alle 12.269.985 Vertices, falls resident | 748,9 MiB | 842,5 MiB (+93,6 MiB) |

Die zweite Zeile ist eine Obergrenze: geladen wird stufenweise (LRU, 2.200
Meshes), wie die erste Zeile zeigt.

Der Pool unterscheidet sich sonst **nicht**: `texturen`, `meshes` und
`regionen` sind elementgleich zum ausgelieferten Stand (1.374 / 4.194 / 7
Regionen), von den 1.432 Materialien tragen genau die 1.087 mit Normale die
neuen Felder `n`/`nr`, alle anderen bleiben byte-gleich.

## 4. Renderer: der Tangentenrahmen

Je Fragment:

```
N = normalize(vNormal)                       ← geometrische Normale wie bisher
T = normalize(vTangent − N·dot(N,vTangent))  ← Kliententangente, orthogonalisiert
B = cross(N,T) · vHand (Händigkeit aus dem zweiten Mesh-Vektor)
n = normalize(T·map.x + B·map.y + N·map.z)   ← linear gesampled, 2*(c−0,5)
```

Der Weg über den **geometrischen** Basis-N ist Absicht: `?normalen=0` ist
damit pixelgleich zum alten Stand (geprüft, §5), und die Beleuchtung ändert
sich ausschließlich durch die Texturnormale. Die Client-Normale bei Offset 12
wird weiterhin nicht benutzt — das bleibt der separate Posten des Berichts
(§5.3 dort), kein Teil dieser Arbeit.

Rückfall: hat eine Stufe keinen Rahmen (Fernkarten, 1,07 % der Vertices), ist
`vTangent` null; dann wird `T = cross(N, Up-Ersatz)` gebaut. Weil solche
Materialien in aller Regel keine Normale binden (nur 185 Slots / 4.768
Vertices haben beides), landet dort die flache Schicht und es ändert sich
nichts.

**Beleuchtung unverändert:** derselbe Ambient-/Sonnen-/Schattenterm, dieselbe
`N·L`-Formel, keine neue Specular-Kurve, kein neues Licht. Nur `N` kommt jetzt
aus der Textur.

## 5. Abnahme am Bild

**Kamera** (wie `umsetzung.md` §4): `0600083D` an `-51.50655/-30.12819`,
`yaw 0`, `pitch 0.02`, `dist 0.45` (= `MIN_DIST` 1,2), `lift 0.04`,
1440×1000, Kopfzeile/Werkzeuge/Minikarte ausgeblendet; dazu dieselbe Kamera in
2880×2000 für die Ausschnitte und eine Fernsicht (`dist 3.2`).

Bilder in `~/.cache/llb-boden-back/hausmaterial/normale/`:

| Datei | Was sie zeigt |
|---|---|
| `vorher-haus-nah.png`, `nachher-haus-nah.png` | die Befundkamera, ganzer Blick |
| `vergleich-fassade.png` | Fachwerk/Fenster, 2×-Ausschnitt, oben vorher, unten nachher |
| `vergleich-dach.png` | Schindelreihen und Gauben, 2×-Ausschnitt |
| `vergleich-sockel.png` | Sockelstein unten an der Wand, 2×-Ausschnitt |
| `orientierung-wand.png` | vorher / nachher / `normalflip` nebeneinander |
| `orientierung-flip.png` | Fassade bei `normalflip` 0 und 1, 2× |
| `szene-waldblock.png`, `szene-teich.png` | Waldblock und Teich, vorher/nachher |

**Messung** an drei Flächen der Befundkamera (Kästen im 1440×1000-Bild):
`fassade (350,530)–(940,700)`, `dach (430,300)–(950,470)`,
`sockel (330,770)–(1120,980)`; „geändert“ = Pixel mit Abweichung > 2/255 in
mindestens einem Kanal.

| Fläche | Mittel vorher (RGB) | Mittel nachher | Δ Luma | geändert | Δ max |
|---|---|---|---|---:|---:|---:|
| Fassade | 79,1 / 74,3 / 55,9 | 78,2 / 73,4 / 55,1 | −1,2 % | **44,2 %** | 36 / 37 / 33 |
| Dach | 52,6 / 52,2 / 44,2 | 51,8 / 51,5 / 43,5 | −1,4 % | **17,4 %** | 33 / 36 / 34 |
| Sockel | 63,3 / 58,4 / 44,0 | 63,0 / 58,1 / 43,8 | −0,5 % | **29,1 %** | 44 / 40 / 35 |

Was das Bild zeigt: die **Schindelreihen** bekommen ihre Rundung zurück (die
Reihenkanten fangen Licht, die Fugen fallen ab), der **Sockelstein** zeigt
Fugen und Buckel, die **Fassade** eine unruhigere Putzfläche und plastische
Sprossen im Bleiglas. Die mittlere Helligkeit sinkt leicht, weil die Normale
im Mittel etwas von der Sonne wegkippt; der Kontrast der Fläche bleibt
(Fassade 110 → 110).

**Gegenprobe, dass nur die Normale wirkt:** derselbe neue Stand mit
`?normalen=0` ist gegen 8840 **pixelgleich** (0 geänderte Pixel in allen
fünf Ansichten, Ausnahme Dach 1 Pixel mit Δ 4). Die Normale ist damit der
einzige Unterschied zwischen den Ständen.

**Szenen ohne Rückschritt** (dieselbe Kamera auf beiden Ständen):

| Szene | geänderte Pixel | Δ Mittel | Δ max |
|---|---:|---:|---:|
| Bree-Stadt | 0,20 % | 0,05 | 104 |
| Waldblock | 0,47 % | 0,07 | 23 |
| Teich schräg | 0,07 % | 0,02 | 18 |

Die Änderungen sitzen ausschließlich auf Bauwerken (Dächer, Mauern, Stege);
Terrain, Wasser und Bewuchs bleiben unverändert. Der Spitzenwert 104 in
Bree-Stadt ist eine Dachfläche, deren `N·L` durch die Schindelneigung über die
Null läuft — genau der lokale Sprung, den der Bericht mit ±29 % beschreibt.

## 6. Draws, Dreiecke, fps

Draws und Dreiecke sind in **allen** Ansichten identisch (gleiche Kamera,
gleicher Ladezustand):

| Ansicht | Instanzen | Draws | Dreiecke (vorher = nachher) |
|---|---:|---:|---:|
| Haus nah | 2.783 | 295 | 1.452.527 |
| Haus nah, 2× | 3.818 | 324 | 2.021.543 |
| Teich | 636 | 84 | 321.355 |
| Bree-Stadt | 2.359 | 225 | 1.070.952 |
| Waldblock | 1.112 | 128 | 878.673 |

fps/p95 gepaart (beide Stände gleichzeitig offen, gleiche Kamera, fünf
Messfenster abwechselnd, Median):

| Kamera | A (8840) fps / p95 | B (8862) fps / p95 | Δ fps |
|---|---|---|---|
| Haus nah | 45,6 / 33,9 | 44,8 / 33,7 | −1,8 % |
| Bree-Stadt | siehe `~/.cache/llb-normalen/perf-paar.json` | | |

## 7. Die vier Basisvektoren: was belegt ist und was fehlt

Die Aufgabe nennt „Tangenten und vier Basisvektoren je Stufe (Offset 36/48)“.
Der Befund ist enger und wurde hier zu Ende gelesen
(`~/.cache/llb-normalen/shader/2B000771-00-vs.glsl`, `-01-ps.glsl`,
`-konstanten.txt`, gedumpt mit `dump_771.py`):

1. **Drei Vektoren je Vertex sind im Mesh und belegt.** Vertex-Shader `771`
   Zeilen 6–8 projizieren den Oben-Vektor auf die Attribute:
   `vs_oT2.x = dot(vs_c45, vs_v4)`, `.y = dot(vs_c45, −vs_v5)`,
   `.z = dot(vs_c45, vs_v1)` — `v4` = erste Tangente (Offset 36), `v5` = zweite
   Tangente (Offset 48, hier **negiert** benutzt), `v1` = Normale (Offset 12).
   Gegenprobe über 5928 Dreiecke des Hauses: `|cos(T, ∂P/∂u)|` Median 1,000,
   Vorzeichen positiv in 99,3 %; `|cos(B, cross(N, ∂P/∂u))|` Median 0,996.
   Das ist ein vollständiger Rahmen.
2. **Die vier „Basisvektoren" sind keine Stufendaten.** Der Pixel-Shader
   (`01-ps.glsl`) dreht die Texturnormale über `ps_c0…ps_c3`, und zwar als
   **shader-Konstanten**: die drei Zeilen × vier Komponenten belegen genau die
   48 B von `c_ModelToWorldRotationMatrix` (Konstantentabelle, `2B000771`), die
   vierte Komponente wird nirgends gelesen. Die Materialstufe trägt davon
   nichts — sie trägt nur die UV-Triples `03E8/03EB/03EC`. Damit fehlt der
   *vierte* Vektor nicht als Datenfeld, er **existiert nicht als Stufeneigenschaft**;
   der Client speist die Drehung aus der Modellrotation.
3. Deshalb kein Abbruch nach §5, sondern der belegte Weg: Der Rahmen kommt aus
   den drei Mesh-Vektoren, die Händigkeit aus dem Vorzeichen gegen `v5`.

**Der eine offene Bit:** ob die **grüne Achse** der Normalentextur nach `+B`
oder `−B` zeigt. Der Client beantwortet das nicht, weil er für die Textur gar
nicht den Vertexrahmen benutzt, sondern die Modellrotation; unsere Messung
(Vorzeichen von `cross(N, ∂P/∂u)` gegen `B` in 46 % positiv / 54 % negativ bei
`|cos|` 0,99) zeigt gespiegelte UV-Inseln und damit eine *echte* Händigkeit je
Vertex — sie sagt aber nichts über die Konvention des Kanals. Beide Varianten
wurden gerendert: `orientierung-flip.png`; der Unterschied ist sichtbar
(49.465 Pixel der Fassade, Δ bis 45/255). Der Standard bleibt die
Standard-TBN-Lesart (`map.x → T`, `map.y → +B`), `?normalflip=1` steht für die
Gegenprobe. **Was das entscheiden würde:** ein pixelgenau gleicher
Client-Render derselben Wand (andere Kamera, anderes Licht und andere Auflösung
reichen nicht).

## 8. Grenzen

- Die Normale gilt nur für Materialien mit Property `0BC3` — 1.087 der 1.432.
- 185 Slots (4.768 Vertices) binden eine Normale, deren Stufe keinen
  Tangentenrahmen trägt; sie beleuchten mit dem Rückfallrahmen.
- Die Fassadennormale hat im Export 1/16 der Texel der Quelle; der Bericht
  ordnet die Auflösung als drittstärksten Posten ein, hier bleibt sie
  unangetastet (`--textur-max 512` gilt weiter nur für die Albedo).
- Der Mip-Baum entsteht per `generateMipmap` (RGBA8). Während des Nachladens
  werden die Arrays alle 400 ms neu gemipmappt; das kostet jetzt auch für die
  975 Normalschichten Zeit. Messbar war kein Einbruch (§6), aber der
  Ladevorgang ist etwas länger.
- Das Poolformat steht auf 12, das Mesh-Binärformat auf 3; alte Pools werden
  vom Viewer abgewiesen, Mesh-Dateien ohne Tangentenblock (Version 2) weiter
  gelesen.
- `experimente/weltkarte/3d/README.md` beschreibt das Poolformat noch als 9
  (ohne zweite Farbe und ohne Normalen). Die Datei gehört einer anderen
  Sitzung, sie wurde nicht angefasst; der Nachtrag gehört in den nächsten
  Doku-Lauf.
- Kein Commit, keine Veröffentlichung, kein Schalter an 8840.

## 9. Lohnt es sich?

**Ja, aber es bleibt der zweite Posten nach der zweiten Farbe.** Die
Reihenfolge des Berichts bestätigt sich am Bild: die zweite Farbe änderte den
Grundton auf 71,5 % der Hausdreiecke in jeder Entfernung; die Normale ändert
44 % der Fassadenpixel, aber nur im Licht und nur nah — am Dach ist sie
deutlich zu sehen (Schindelrundung), am Putz eine Verbesserung, in der Ferne
verschwindet sie im Mip.

Der Preis ist mit **325,0 MiB** GPU im freigegebenen Rahmen und mit **+8 B je
Vertex** (+10,8 % des geladenen Vertexpuffers) überschaubar; Draws, Dreiecke
und die Bildrate ändern sich nicht messbar. Wer den Speicher enger halten will,
bekommt mit 128²-Normalenschichten **81,25 MiB** statt 325 — eine Zeile in
`build_welt.py` (`TEXTURE_SIZE['Normal'] = 128`) plus Exportdeckel 128; der
sichtbare Verlust wäre Schärfe auf den Schindeln, nicht Farbe.

## Belege wiederlesen

- Export: `~/.cache/llb-normalen/objekte/bericht.json`
  (`texturen.normalDateien = 974`, `meshes.tangenten`),
  `manifest-texturen.json` (`31005ADA`, `31005AD9`, `31005B04`, `31005B07`).
- Pool: `~/.cache/llb-normalen/welt/objekte/pool.json` (`format 12`,
  `normalen` 975 Einträge, `materialien[…].n/nr`, `textureSize[3] = 256`).
- Client-Shader: `~/.cache/llb-normalen/shader/2B000771-00-vs.glsl`,
  `-01-ps.glsl`, `-konstanten.txt` (`dump_771.py`).
- Messungen und Bilder: `~/.cache/llb-normalen/bilder/` (`messung.json`,
  `messung-2x.json`, `normaltextur-41133C00.json`, `perf-paar.json`),
  `~/.cache/llb-boden-back/hausmaterial/normale/`.
- Proben: `~/.cache/llb-normalen/scripts/` (`probe_tangenten.py`,
  `probe_uv_tangente.py`, `probe_mesh_detail.py`, `dump_771.py`,
  `abnahme.js`, `messung.py`, `pruefe-normaltextur.js`, `flip-vergleich.js`,
  `perf-paar.js`).

## Servieren

Beide Server bleiben getrennt; 8840 lief weiter und wurde nicht angefasst.
Neu starten:

```
python3 experimente/weltkarte/3d/serve_welt.py --port 8862 --welt ~/.cache/llb-normalen/welt
```

`?normalen=0` (alt), `?normalen=1` (Standard), `?normalflip=1` (grüne Achse
gedreht), Kamera wie in §5.
