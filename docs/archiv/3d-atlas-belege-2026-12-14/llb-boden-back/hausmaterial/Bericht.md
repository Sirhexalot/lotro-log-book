# Hausmaterialien: Warum unsere Häuser anders aussehen als im Spiel

13.12.2026 · Worktree `experiment/weltkarte`, nur gelesen (Client-DATs, vorhandene Exporte, `welt.js`).
Kein Code, kein Commit, kein Server, keine Datei im Repo oder im Weltpaket geändert.
Alle Zahlen sind mit rein lesenden Proben aus `client_general.dat`, `client_highres*.dat*`,
`client_cell_1.dat` und den vorhandenen Manifesten gemessen. Der ausgelieferte Pool, auf den sich
die Speicherzahlen beziehen, ist `~/.cache/llb-weltkarte-3d/welt/objekte/pool.json`
(Format 10, 1.432 Materialien, 1.374 Texturen, 4.194 Meshes). Der Befund spricht von Pool 8;
die Zahlen unten gelten für den heute ausgelieferten Stand und verschieben sich mit dem Materialsatz.

## Kurzfassung

1. **Die drei in der Frage genannten Shader gehören nicht zu diesem Haus.** Das Bree-Fachwerkhaus
   aus dem Befund bindet `2B000771` (Fassade/Dach, flacher Stein) und `2B000700` (Sockel, Fenster).
   `2B00078E` und `2B00070E` sitzen an Elronds Haus in Bruchtal (`06000890`, 2 Platzierungen),
   `2B0006F5` an 86 Materialien (Hobbit- und Elbenhäuser, Hecken, Laternen).
2. **Die zweite Farbtextur wird multipliziert, nicht gemischt** (`ColorAndGloss2` × `ColorAndGloss`,
   danach × Vertexfarbe). Sie fehlt bei uns vollständig.
3. **Die Normalenmap hängt an derselben UV0 wie die Albedo**, braucht aber die Tangenten aus dem
   Mesh (Offset 36/48, Stride 60) und die Basisvektoren der Materialstufe. Beides wirft der Export weg.
4. **Die Auflösung ist der kleinste der drei Verluste**: die Fassade kachelt 37 × 5,4 über das Haus,
   eine Texturkachel ist auf dem Schirm nur wenige Pixel groß. Der Verlust ist Schärfe, keine Farbe.
5. **Reihenfolge nach Wirkung: zweite Farbe → Normalen → Auflösung.** Die zweite Farbe ändert
   71,5 % der Hausdreiecke um 13 % (Fassade) bzw. 23 % (Stein) in der Farbe und wirkt in jeder
   Entfernung; die Normalen ändern lokal bis ±29 % Helligkeit, aber nur im Licht und nur nah;
   die Auflösung ändert nur die Schärfe.

---

## 1. Die Materialkette des Bree-Hauses

Prüfgegenstand ist dasselbe Haus wie im Befund:
`stf_housing_hu_house_threehouse_big_wall_tudor_roof_copper.entity`,
Block (119,117) = `80217775`, IID `0117775000000352`, Physik `470011F7`, Mesh `0600083D`
(1.780.788 B, LOD 0: 9.926 Vertices, 8.483 Dreiecke, Vertex-Stage `0x30000152`, Stride 60).
Das Mesh steht im heutigen Export an **80** Platzierungen.

### 1.1 Slot-Tabelle: was der Client bindet

Alle fünf Shader wurden als Record gelesen und ihr Pixel-Pass 01 aus dem Record disassembliert
(Samplerliste, Texturlesungen, Arithmetik). „Gelesen in PS 01“ heißt: dieser Basispfad benutzt die
Textur wirklich; „im Record vorhanden“ heißt nur, dass der Sampler deklariert ist.

| Shader | PS 01 | Sampler im Record (Reihenfolge) | Gelesen in PS 01 | Was das ist |
|---|---|---|---|---|
| `2B000771` (Fassade/Dach, flacher Stein) | `0xFD9A1` | `Sampler_ColorAndGloss`, `Sampler_ColorAndGloss2`, `Sampler_TSNormal` | alle drei | Albedo + Glanz in A, **zweite Farbe**, Tangentennormale |
| `2B000700` (Sockel, Fenster) | `0xD536A` | `Sampler_ColorAndGloss`, `Sampler_TSNormal` | beide | Albedo + Glanz in A, Tangentennormale |
| `2B00078E` (Elronds Haus) | `0xDA603` | `Sampler_Color`, `Sampler_TSNormal`, `Sampler_DirLightMaskAndAmbOcc` | alle drei | Albedo ohne Alpha, Normale, Lichtmaske |
| `2B00070E` (Elronds Haus, ein Slot) | `0xE0C19` | `Sampler_ColorAndOpacity`, `Sampler_TSNormal`, `Sampler_DirLightMaskAndAmbOcc` | alle drei | Albedo mit Alpha-Ausschnitt, Normale, Lichtmaske |
| `2B0006F5` (Hobbit-/Elbenhäuser, Hecken, Laternen) | `0xD7E50` | `Sampler_ColorAndOpacity`, `Sampler_TSNormal` | beide | Albedo mit Alpha-Ausschnitt, Normale |

Damit ist die Frage nach den Slots beantwortet:

- **Albedo**: `ColorAndGloss` (771/700), `Color` (78E), `ColorAndOpacity` (70E/6F5).
  Nur die beiden `…AndOpacity`-Shader schneiden mit dem Alpha aus (Schwelle aus einer Konstante,
  `ps_c2.x`); `ColorAndGloss` und `Color` benutzen das Alpha im Basispfad **nicht**.
- **Zweite Farbe**: nur `2B000771` (`ColorAndGloss2`, Materialeigenschaft `0x0BB9`).
  Keiner der drei genannten Shader hat sie.
- **Normal**: `TSNormal` (`0x0BC3`) in allen fünf.
- **Glanz**: steckt im Alpha der `ColorAndGloss`-Textur (DXT3). Der Basispfad liest es nicht:
  `2B000771`/`2B000700` schreiben als Ausgabe-Alpha die **Vertexfarbe** (`ps_v0.w`), nicht das
  Textur-A. Spätere Pässe können es nutzen; für den Basispfad ist es ungenutzt.
- **Environment**: **kein** Environment-Sampler in einem der fünf Records.
- **BakedLight / BakedShadow**: in keinem der fünf Records.
- **DirLightMaskAndAmbOcc**: nur `2B00078E` und `2B00070E`; die Maske dämpft in PS 01 den
  Lichtterm (`clamp(N·L·Farbe + Ambient)` × Masken-A, danach + Vertexfarbe). `2B0006F5` hat
  den Sampler nicht, obwohl seine Materialstufe die Maske trägt (Beispiel unten).

Wichtig für die Einordnung: **keiner der fünf Shader bindet für dieses Haus eine gebackene
Licht-, Schatten-, AO- oder Environment-Textur.** Die Haus-Entity trägt auch keine
Lichtmaskenreferenz. Der fehlende Maskenkanal ist hier also **kein** Ursachenbefund.

### 1.2 Die drei genannten Shader und wo sie wirklich sitzen

- `2B00078E`: 5 Materialien (`3100740D`, `…0E`, `…10`, `…11`, `…12`), alle am Mesh `06000890`
  = `st_el_rivendell_house_elrond.entity` (2 Platzierungen: Block 6/38 und 179/118).
  Albedo z. B. `41007337` 1024² DXT1, Normal `41007340` 512² DXT1, Maske `410072EC` 1024² DXT3.
- `2B00070E`: 1 Material (`3100740F`), dasselbe Mesh. Albedo `410072E5` 256×1024 DXT5,
  Normal `4120875E` 256×1024 DXT1, Maske dieselbe `410072EC`.
- `2B0006F5`: 86 Materialien, u. a. `31000291` (Hobbit-Häuser), `31000470` (Hecken),
  `31000772` (Laternen). Beispiel `3100052D`: Albedo `410072E5` 256×1024 DXT5,
  Normal `4120875E` 256×1024 DXT1 — die Maske `40000D0B` steht in derselben Stufe,
  wird von `2B0006F5` aber nicht gebunden.

Die Maske `410072EC` (1024² DXT3) ist also **eine gemeinsame Textur** für alle fünf 78E-Materialien
und das eine 70E-Material, nicht objektweise verschieden.

### 1.3 Records des Hauses, mit Auflösung und Format

| Slot | Material | Stufe | Eigenschaft → Record → Surface | Auflösung / Format | Archiv |
|---|---|---|---|---|---|
| Fassade/Dach (5.928 Dreiecke, 69,9 %) | `31005ADA` | `3000637A` | `0BB8` `4001824F` → `41133969` | 1024×2048 DXT3 (2 MiB) | `client_highres.dat` |
|  |  |  | `0BB9` `4001824E` → `41133962` | 256×1024 DXT1 (128 KiB) | `client_highres.dat` |
|  |  |  | `0BC3` `40018250` → `41133973` | 512×1024 DXT1 (256 KiB) | `client_highres.dat` |
| Flacher Stein (133, 1,6 %) | `31005AD9` | `30006379` | `0BB8` `40018251` → `4113395A` | 512² DXT3 (256 KiB) | `client_highres.dat` |
|  |  |  | `0BB9` `40018274` → `41133C14` | 512² DXT1 (128 KiB) | `client_highres.dat` |
|  |  |  | `0BC3` `40018275` → `41133C00` | 512² DXT1 (128 KiB) | `client_highres.dat` |
| Sockelstein (414, 4,9 %) | `31005B04` | `300063A7` | `0BB8` `4001826B` → `41133C06` | 512² DXT3 (256 KiB) | `client_highres.dat` |
|  |  |  | `0BC3` `40018270` → `41133BDD` | 512² DXT1 (128 KiB) | `client_highres.dat` |
| Fenster (2.008, 23,7 %) | `31005B07` | `300063AA` | `0BB8` `4001836C` → `411347E6` | 512² DXT3 (256 KiB) | `client_highres.dat` |
|  |  |  | `0BC3` `40018271` → `41133BFB` | 512² DXT1 (128 KiB) | `client_highres.dat` |
|  |  |  | `0BCA`/`0BC5` `4001826C` → `41133BBF` | 512² DXT3 (256 KiB) | `client_highres.dat` |

Die Fenster-Zusatztextur `41133BBF` steht in der Stufe, wird von PS 01 aber nicht gelesen;
ihre Rolle in anderen Pässen ist offen (schon im Befund so vermerkt). Die Materialselektoren sind
`10000021`, `10000044`, `10000053`, `10000029`; alle vier Stufen haben genau eine Materialstufe
und keinen weiteren Shader.

**Glanzkanal:** Die Albedos sind DXT3, ihr Alpha ist bei diesem Haus eine Glanz-/Rauheitsmaske,
kein Ausschnitt. Der aktuelle Export hat das bereits erkannt: alle vier tragen
`alphaMode = opaque`; das Fenster liegt als `411347E6-opaque.webp` ohne Alpha vor.
Der frühere Ausschnitt-Fehler ist damit behoben und nicht mehr Teil der Erklärung.

### 1.4 Ein Detail, das für den Nachbau zählt: die UV-Parameter der Stufe

Jede Stufe trägt neben den Texturen drei Eigenschaften `0x03E8`, `0x03EB`, `0x03EC` (Art `0x3E8`,
je ein 12-Byte-Eintrag). Beim Tudor-Haus:

| Stufe | `03E8` | `03EB` | `03EC` |
|---|---|---|---|
| `3000637A` (Fassade/Dach) | 1,0 | 1,0 | **0,5** |
| `30006379` (flacher Stein) | 1,0 | 1,0 | 1,0 |
| `300009E7` (Elronds Haus) | 30,0 | — | — |

Die drei Werte sind die Parameter der UV-Transformation, die der Vertex-Shader auf `TexCoord[0]`
anwendet (`2B000771` VS 00 bei `0xFCAC1`: `c10`/`c11` für Albedo und Normal, `c12`/`c13` für die
zweite Farbe). Beim Tudor-Haus ist der Wert für die zweite Farbe **0,5**, und genau dort ist das
Seitenverhältnis der zweiten Textur doppelt so hoch wie das der Albedo (256×1024 gegen 1024×2048).
Die Deutung „Skalierung“ ist damit naheliegend, aber nicht bis zum Feldnamen belegt; belegt ist:
**die zweite Farbe hat einen anderen UV-Parametersatz als die Albedo, und unser Export liest
diese Eigenschaften gar nicht.**

---

## 2. Unser Ist-Stand

### 2.1 Was der Export liest

| Schritt | Datei:Zeile | Was passiert |
|---|---|---|
| Vertex lesen | `build_objekte.py:74–88` (`VERTEX_LAYOUTS`), `:857–920` (`mesh_slots`) | Position, **eine** UV-Paarung (Offset 28), RGBA8-Tinte (Offset 24). Normal bei 12, Tangente bei 36, Bitangente bei 48 werden **nicht** gelesen. |
| Vertex schreiben | `build_objekte.py:1041–1060` (`write_level_binary`) | Position, UV0, RGBA8, Indizes. Keine Normale, keine Tangente, kein zweites UV. |
| Materialkette | `build_objekte.py:1069–1102` (`surface_groups`) | Die geordneten Surface-Gruppen der Stufe; Gruppe 0 gilt als Albedo. |
| Texturen erfassen | `build_objekte.py:1156–1219` (`material_texture`) | Gruppe 0 → `albedo` mit Shader und Alpha-Statistik (`:1199–1216`), alle weiteren → `weitere` mit Auflösung, Format, Alpha-Statistik (`:1218`). **Keine Bilddatei für `weitere`.** |
| Textur schreiben | `build_objekte.py:1645–1690` | Nur `entry['albedo']`: dekodieren, Alpha entfernen wo opak, auf `--textur-max` verkleinern (`:1676`), als WebP speichern (`:1682`). |
| Auflösungsdeckel | `build_objekte.py:2251` | `--textur-max` Standard **512** (längste Kante). Aus 1024×2048 wird 256×512. |
| Pool packen | `build_welt.py:598–623` | Nur `albedo`: Textursatz, Layer, `texture_repeat`, Größe, Alpha (`:622`). Kein Feld für zweite Farbe, Normal oder Maske. |
| Array-Größe | `build_welt.py:360–361`, `:403–412` | Gebäude 256², Pflanzen 128²; `texture_repeat` legt das Bild in die quadratische Schicht und kachelt den Rest. |
| GPU-Upload | `welt.js:863–908` | `SRGB8_ALPHA8`, Mips, `textureBytes += layers * size * size * 4 * (4/3)`. |
| Objekt-Shader | `welt.js:6424–6512` | Liest **nur** `uAlbedo`/`uAlbedoPlant` (`:6494`), multipliziert Tinte, rechnet mit der geometrischen Normale. Kein zweiter Sampler, keine Normalenmap. |
| Normale im Renderer | `welt.js:1231–1300` | Aus den Dreiecken flächengewichtet neu berechnet (`:1286`). Die Client-Normale und die Tangenten kommen im 52-Byte-Interleave nicht vor. |

Nebenbefund: Der **Boden**-Shader hat die Normalenmap bereits (`welt.js:5810`, Sampler
`Sampler_TSNormal2` in `:5967–5971`); der **Objekt**-Shader hat sie nicht. Die Maschinerie ist also
im Haus vorhanden, nur nicht für Objekte verdrahtet.

### 2.2 Was er verwirft

Für das Tudor-Haus steht im heutigen Manifest (`objekte-regel-20261213/manifest-texturen.json`):

| Material | Albedo geschrieben | `weitere` erfasst, **nicht** geschrieben |
|---|---|---|
| `31005ADA` | `41133969` 1024×2048 → `41133969.webp` 256×512, 46.390 B | `41133962` (zweite Farbe), `41133973` (Normal) |
| `31005AD9` | `4113395A` 512² → `4113395A.webp`, 75.786 B | `41133C14` (zweite Farbe), `41133C00` (Normal) |
| `31005B04` | `41133C06` 512² → `41133C06.webp`, 73.232 B | `41133BDD` (Normal) |
| `31005B07` | `411347E6` 512² → `411347E6-opaque.webp`, 59.682 B | `41133BFB` (Normal) |

Die `weitere`-Einträge tragen kein `datei`-Feld. Sie sind reine Metadaten; keine Datei, kein Layer,
kein Sampler. Zusätzlich unvollständig: Bei `3100740F`/`3100052D` (Bruchtal/Hobbit) ist die Normale
`4120875E` **gar nicht** in `weitere`, weil sie nur als Eigenschaft `0BC3` hängt und nicht als
Surface-Gruppe der Stufe auftaucht. Der Export verliert also nicht nur Bilder, sondern je nach
Material auch die Kenntnis, dass es eine Normale gibt.

### 2.3 Was im Pool und auf der GPU ankommt

Für die vier Hausmaterialien im ausgelieferten Pool:

| Material | Layer | Satz | Größe | Kachelung | Alpha |
|---|---|---|---|---|---|
| `31005ADA` | 765 | Gebäude | 256 | 2×1 | 0,0 |
| `31005AD9` | 764 | Gebäude | 256 | 1×1 | 0,0 |
| `31005B04` | 766 | Gebäude | 256 | 1×1 | 0,0 |
| `31005B07` | 767 | Gebäude | 256 | 1×1 | 0,0 |

Die Fassade liegt also als 128×256 je Kachel in einer 256²-Schicht (zwei Kacheln nebeneinander),
gegen 1024×2048 nativ: **1/64 der Texel**. Stein und Fenster liegen als 512² → 256²: **1/4**.

---

## 3. Nachbau: was fehlt und was es kostet

### 3.1 Zweite Farbe als eigener Slot

**Wie der Client mischt (belegt):** `2B000771` PS 01 liest
`ps_s0 = ColorAndGloss` mit `ps_t0.xy`, `ps_s1 = ColorAndGloss2` mit `ps_t0.zw`, `ps_s2 = TSNormal`
mit `ps_t1.xy`; dann `ps_r1.xyz = ps_r1.xyz * ps_r2.xyz` (Albedo × zweite Farbe) und danach
`ps_r0.xyz = ps_r0.xyz * ps_v0.xyz` (× Vertexfarbe). Kein Lerp, kein Add — eine reine Multiplikation.
Der Vertex-Shader erzeugt `ps_t0.zw` aus **derselben** UV0 (`vs_v3.xyx`) über `c12`/`c13`; es gibt
also kein zweites UV-Attribut, nur einen zweiten Parametersatz.

**Was fehlt:** Eigenschaft `0BB9` lesen, Bild schreiben, Poolfeld (Layer + Kachelung + eigener
UV-Parametersatz aus `03EC`), ein zweiter Sampler und eine Multiplikation im Objekt-Shader.

**Kosten:** 18 verschiedene Texturen im heutigen Export (46 Referenzen), zusammen 19 Schichten.
Als eigener Array bei 256²: **6,6 MB**; in den bestehenden Gebäude-Array gelegt: **+6,3 MB**.
Der Download wächst um wenige hundert Kilobyte (WebP, 18 Bilder).
**Aufwand: klein** — rund ein halber bis ein Tag, inklusive der Entscheidung, wie `03E8–03EC`
abgebildet wird (offener Punkt 5.1).

**Wirkung (gemessen):** Fassade Mittelwert 222,5/217,4/221,5 (0,87/0,85/0,87), Streuung 38–42;
flacher Stein 194,5/196,7/198,1 (0,76/0,77/0,78), Streuung 16–17. Das ist ein **13 % (Fassade)
bzw. 23 % (Stein) dunklerer Grundton** plus Muster — auf 71,5 % der Hausdreiecke.

### 3.2 Normalenmap

**Wie der Client sie liest (belegt):** `ps_s2 = TSNormal` mit `ps_t1.xy`. `TexCoord[1].xy` wird im
Vertex-Shader aus **derselben** UV0 über `c10`/`c11` gebildet — Albedo und Normale teilen sich also
die UV-Transformation. Die Normale wird entpackt (`2·(n−0,5)`), über die vier Materialvektoren
`c0–c3` und die Vertex-Tangentenbasis `ps_t2` (aus `vs_v4`, `vs_v5`, `vs_v1`) gedreht und dann
als `N·L` benutzt. Die Tangenten stehen im Mesh bei Offset 36 und 48 (Stride 60) und werden von
`build_objekte.py` nicht gelesen.

**Was fehlt:** Tangenten (und Bitangenten) im Vertex-Binary, die vier Basisvektoren je Materialstufe,
ein linearer (nicht sRGB-)Textur-Array, ein Sampler und die Entpackung im Shader.

**Kosten:** 1.439 verschiedene Normalentexturen im heutigen Export (1.605 Referenzen).

| Variante | Schichten | GPU |
|---|---:|---:|
| 128² RGBA8 + Mips | 1.440 | 125,8 MB |
| 256² RGBA8 + Mips | 1.440 | 503,3 MB |
| 256² BC3/S3TC + Mips | 1.440 | 125,8 MB |
| 512² RGBA8 + Mips | 1.440 | 2.013,3 MB |

Dazu die Tangenten: +24 B je Vertex (52 → 76 B, +46 %). Über den heutigen Export (19,5 Mio. Vertices
in 12.821 Stufen) wären das **+468 MB** Vertexspeicher, wenn alles gleichzeitig resident wäre;
geladen wird stufenweise, die Zahl ist also eine Obergrenze, kein Dauerzustand.
Alternative ohne Vertexwachstum: Tangentenbasis im Fragment aus den UV-Ableitungen rechnen —
billiger, aber nicht die Client-Tangenten.
**Aufwand: groß** — rund zwei bis vier Tage, plus Datenprüfung (1.439 Bilder, lineare Farbraumkette).

**Wirkung (gemessen):** Fassadennormale Median **27,1°** Abweichung von der Flächennormale,
86,3 % der Texel über 10°, 44,0 % über 30°; flacher Stein Median 19,6°, Fenster 20,1°.
Bei Ambient 0,20 und Sonne 0,55 (`welt.js:306–322`) verschiebt eine 27°-Neigung den Lichtterm
lokal um bis zu ±0,25, also rund ±29 % Helligkeit — aber nur, wo die Sonne hinkommt, und nur nah.

### 3.3 Auflösung

**Was fehlt:** Der Deckel steht an zwei Stellen — `--textur-max 512` im Export
(`build_objekte.py:2251`) und `TEXTURE_SIZE = 256` im Pool (`build_welt.py:360`).
Für eine 512²-Schicht muss beides steigen (`--textur-max 1024`), sonst liefert der Export weiter
256×512 und die größere Schicht bringt nichts.

**Kosten:**

| Variante | Gebäude-Schichten | je Schicht | GPU Gebäude | Delta |
|---|---:|---:|---:|---:|
| heute 256² | 763 | 341,3 KiB | 266,7 MB (254 MiB) | — |
| 512² | 763 | 1,33 MiB | 1.066,8 MB (1.017 MiB) | **+800,1 MB** |

Pflanzen bleiben bei 128² (613 Schichten, 53,6 MB). Gesamt heute 320,3 MB (305 MiB), mit 512²
rund 1,12 GB. Download heute 99,5 MB Texturen (46,9 MB Gebäude); bei 512² wachsen die Gebäudebilder
auf das Vierfache der Pixel, grob **+140 MB** (Schätzung, WebP komprimiert nicht linear).
**Aufwand: klein** — rund ein halber Tag plus Messung der Ladezeit.

**Wirkung (gemessen):** Die Fassade kachelt 37,0 × 5,4 über das Haus, der flache Stein 21,1 × 49,0,
der Sockel 9,8 × 1,1, das Fenster 2,7 × 5,6. Eine Texturkachel ist damit selbst im Straßenbild nur
wenige Pixel groß; die 256²-Schicht liefert je Kachel 128×256 Texel. Der Verlust ist Schärfe auf
großen ruhigen Flächen (Dach), keine Farb- oder Helligkeitsänderung. Deshalb der kleinste Posten.

---

## 4. Reihenfolge nach Wirkung

| Rang | Punkt | Beleg für die Einordnung |
|---|---|---|
| **1** | **Zweite Farbe** | 71,5 % der Hausdreiecke (5.928 + 133 von 8.483); gemessene Multiplikation 0,87 (Fassade) / 0,77 (Stein), Streuung 0,15/0,07; ändert den **Grundton** und wirkt in jeder Entfernung; billigste der drei Varianten (6,3 MB). |
| **2** | **Normalen** | 100 % der Dreiecke, Median 27,1°, 44 % über 30°; bei Ambient 0,20 + Sonne 0,55 lokal bis ±29 % Helligkeit — aber nur im gerichteten Licht und nur in der Nähe sichtbar; teuerste Variante (mind. 126 MB GPU plus Tangenten). |
| **3** | **Auflösung** | 100 % der Pixel, aber nur Schärfe; Fassade 1/64 Texel, dabei 37 × 5,4 Kacheln über das Haus, also je Kachel wenige Schirmpixel; keine Farbänderung. |

Diese Reihenfolge deckt sich mit der Ordnung im Befund (dort 2., 3., 4. nach dem bereits behobenen
Fenster-Alpha). Der Fenster-Ausschnitt war der stärkste Einzelverlust und ist behoben; unter den
verbleibenden drei ist die zweite Farbe der stärkste.

**Empfohlene Umsetzungsreihenfolge** (nicht identisch mit der Wirkungsreihenfolge):
1. zweite Farbe (klein, größte Wirkung),
2. Auflösung (klein, halber Tag, macht die teureren Normalen erst sinnvoll),
3. Normalen (groß, braucht Tangenten und Basisvektoren).

## 5. Offene Punkte

1. **Bedeutung von `03E8`/`03EB`/`03EC`** ist nicht bis zum Feldnamen belegt. Belegt ist nur: die
   zweite Farbe hat beim Tudor-Haus den Wert 0,5, Albedo und Normal 1,0; bei Elronds Haus steht 30,0.
   Vor dem Einbau einer zweiten Farbe muss eine Probe (eine Fassade mit 0,5 gegen eine mit 1,0)
   klären, ob das eine Skalierung, ein Offset oder eine Rotation ist.
2. **Tangenten**: Die Client-Tangenten bei Offset 36/48 sind gelesen (PoC: Kosinus 0,960 zur
   U-Ableitung), aber nicht im Export. Ob die im Fragment gerechnete Basis reicht, ist eine
   Messung, keine Annahme.
3. **Maske**: Für das Bree-Haus gibt es keine. Für `2B00078E`/`2B00070E` (Elronds Haus) wäre
   `410072EC` eine gemeinsame 1024²-Maske; das ist ein eigener, kleiner Posten und nicht Teil
   der drei hier bewerteten Punkte.
4. **Zahlen verschieben sich mit dem Materialsatz.** Die Speicherzahlen gelten für den heute
   ausgelieferten Pool (Format 10, 1.432 Materialien). Der Normalen-Zähler (1.439) stammt aus dem
   heutigen Export `objekte-regel-20261213` (2.026 Materialien); der ausgelieferte Pool führt
   weniger Materialien, die Zahl skaliert mit.

## Belege wiederlesen

- Shader, Sampler, Texturen, Auflösungen, Alpha-Statistiken: `~/.cache/llb-boden-back/objekte-befund/materialien.txt`
  (dort auch die Zeilen zu `2B000771`, `2B000700`, `2B00078E`, `2B00070E`, `2B0006F5`).
- Basispfad, Multiplikation, Tangenten, Mittelwerte: `experimente/weltkarte/3d/poc-live/shader/OBJECTS.md:56–115`.
- Export-Ist-Stand: `~/.cache/llb-weltkarte-3d/objekte-regel-20261213/manifest-texturen.json`
  (Einträge `31005ADA`, `31005AD9`, `31005B04`, `31005B07`) und `manifest-meshes.json` (`0600083D`).
- Ausgelieferter Pool: `~/.cache/llb-weltkarte-3d/welt/objekte/pool.json` (Format 10, 1.432 Materialien).
- Codezeilen wie oben angegeben in `experimente/weltkarte/3d/build_objekte.py`, `build_welt.py`,
  `welt/welt.js` (Worktree `experiment/weltkarte`).
