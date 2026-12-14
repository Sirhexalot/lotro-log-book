# Wasser-Aussehen: Beleg und Bau (13.12.2026)

**Ergebnis vorab:** Der Bree-Teich ist als platziertes Wassermesh `06001394` im
Datenstand; der 3D-Atlas zeichnete ihn mit der „kein-Albedo“-Grundfarbe und
**weiß**. Die belegte Wasseroberflächenfarbe ist das Material-eigene
Wasser-Vec4 **`0x07d5` = (0,384314 / 0,494118 / 0,611765, α 1,0) = RGB(98, 126,
156)**. Der Atlas zeichnet die untexturierten Wassermaterialien jetzt mit dieser
Farbe (ohne das 2×-Overbright), der Teich ist mittelblau statt weiß. Tiefenverlauf,
Ufersaum, Wellen, Brechung/Spiegelung und Fresnel bleiben **weggelassen**, weil
ihre Formeln aus dem Datenstand nicht belegt sind (Liste unten).

Nichts committet, nichts veröffentlicht; eigene Kopie unter
`~/.cache/llb-wasser/welt`, eigener Server auf Port 8870. Die Ports
8840/8843/8844/8860/8861 wurden nicht berührt.

## 1. Ist-Zustand am Bild

Gestartet aus den Repo-Quellen (`welt/welt.js` `b86a94da…`, Pool-Format 11, zweite
Hausfarbe) auf Port 8870. Kamera von oben/schräg auf den Teich.

- **[vorher-teich-schraeg.png](vorher-teich-schraeg.png)** — schräg, Teich weiß
  (Weißanteil im Bildzentrum 0,19, Mittelpunktsvektor des Teichs reinweiß).
- **[vorher-teich-draufsicht.png](vorher-teich-draufsicht.png)** — von oben: das
  Teichrechteck ist **reinweiß** (RGB 255/255/255, 52 % des Zentrums weiß).

**Befund:** Ja, die Fläche ist sichtbar und **weiß**. Das Wasserobjekt (Klasse 7
„Wasser“, Schalter „wasser“ an) wird gezeichnet; sein Material `3100053C` hat
kein Albedo-Textur-Slot, fällt im Objekt-Shader auf Schicht 0 zurück („flaches
weißes Material“), und das 2×-Overbright des Objektpasses bläst Weiß vollends auf
255. Das ist die „Grundfarbe“, die der Auftrag benennt.

## 2. Welche Records das Aussehen bestimmen (Beleg)

### 2.1 Der zuvor gesichtete Shader `2B0007FD` ist NICHT der Teich

`2B0007FD` ist ein **Landschaftswasser**-Shader, kein Objekt-Shader. Er ist über
die Regionstabelle gebunden: `client_general.dat` `0F000000 +0x52` → `16000000`
(47 Wasserprofile), Zeile Profil `0x25` bei `16000000 +0x4BB` → `31004359` →
**`2B0007FD`**, Parameter `30007FC6`. Profil `0x25` liegt im benachbarten Patch
`80517875` auf **407,84317**, nicht auf dem Teichpegel **389,76**. Das ist
ausdrücklich **nicht** der Teich in `120_120`. Der Teich ist ein **platziertes
Objekt**, kein `8051`-Pegel.

Auch die „frühere Sichtung“ (Shader `2B0007FD` + Erscheinungsprofil `2B0000A8`)
ist damit in ihrem ersten Glied falsch. **Widerspruch benannt**: der Teich bindet
`2B0000A8` nur über den Appearance-Override (siehe 2.2); sein Basismaterial ist
`2B0000A9`, und `2B0007FD` ist ein anderer Mechanismus (Landschaftswasser).

### 2.2 Die tatsächlich gebundene Kette des Teichs

Entität `011787800000003C` (`sc_water_volume_130x130.entity`, Typ 7) in
`client_cell_1.dat` `80217878`, Position `(72,74 / 52,50 / 389,76)`, Rotation 1.

| Stufe | Record | Beleg |
|---|---|---|
| Physik | `47000FCB` | `Translucent=1`, `Render_RenderPhase=2`; drei `Entity_Monitors` (`78000073`–`78000075`) mit `Volume_WaterSurface`/`Volume_IsLiquid`/`PathMap_IsWater`/`Volume_WaterDeep`/`Volume_WaterWading` |
| Setup → Rig → Mesh | `1F000DEF` → `04000D72` → **`06001394`** | 1.352 Dreiecke, 26×26 Zellen, lokale Spanne 130×130 bei Z=0 |
| Basis-Material | `3100053C` | Shader `2B0000A9` (+0x04), Slot `1000002C` (+0x08), Parameter `30000A6C` (+0x10) |
| **Appearance-Override** | Platzierung `Appearance_InstanceList` → Datei `200011B3`, Key `10001134` | Passsatz: Shader **`2B0000A8`** (+0x14 im Satz), Parameter **`30006BA7`** (+0x18), Slot `1000002C` |

Zwei Wasser-Shader sind also beteiligt:

- **`2B0000A9` (Basis, 29.425 B)** — *einfaches* Wasser: `Sampler` Normal +
  FrameBuffer (nur Brechung); drei Wasser-Vec4s `0x07d4`/`0x07d5`/`0x07d6`,
  kein Reflexions-, Tiefen- oder Ufer-Sampler.
- **`2B0000A8` (Override, 91.012 B)** — *volles* Wasser: zusätzlich `Reflection`,
  `DepthStencil`; Materialkonstanten `c_WaterColor` (Offset 96), `c_WaterFogColor`
  (128), `c_WaterSpecularColor` (48), `c_WaterShorelineMaxDepth` (144),
  `c_WaterFogMinDepth` (148), `c_WaterFogDepthFactor` (152), Wellenparameter
  `c_WaterNormal*Speed/Scale`, `c_WaterWaveAmplitude/Frequency/Speed`.

### 2.3 Die konkreten Zahlenwerte (Material 6-Boden / Mesh 06001394)

**Untergrund (Boden-Material-ID 6):** `Dirt_Mud_Marsh`, Albedo `40000E0F`, Maske
`4100EB45`. Das ist der Schlammboden *unter* dem Mesh, kein Wasserwert.

**Basis-Materialparameter `30000A6C` (Shader `2B0000A9`)**, gelesen mit
[probe_farbe.py](probe_farbe.py):

| Key | Datei:Offset (`30000A6C`) | Wert (RGBA linear) | RGB 8-bit |
|---|---|---|---|
| `0x07d4` | `+0xb1` | (0,141176 / 0,266667 / 0,349020 / 1) | 36 / 68 / 89 |
| **`0x07d5`** | **`+0xd0`** | **(0,384314 / 0,494118 / 0,611765 / 1)** | **98 / 126 / 156** |
| `0x07d6` | `+0xef` | (1,0 / 1,0 / 1,0 / 1) | 255 / 255 / 255 |

**Appearance-Parameter `30006BA7` (der tatsächlich gebundene Shader `2B0000A8`):**

| Key | Datei:Offset (`30006BA7`) | Wert | Anmerkung |
|---|---|---|---|
| `0x07d6` | `+0x161` | (0,294118 / 0,329412 / 0,368627 / 1) | Specular-Kandidat |
| `0x07d9` | `+0x1ef` | (0,784314 / 0,792157 / 0,811765 / **0,941799**) | `c_WaterColor`-Kandidat, α 0,94 |
| `0x07da` | `+0x225` | (0,137255 / 0,149020 / 0,149020 / 1) | `c_WaterFogColor`-Kandidat (dunkel) |
| `0x07db` | `+0x244` | (0,752941 / 0,772549 / 0,803922 / 1) | diffuser Kandidat |

Der Shader `2B0000A8` multipliziert die Brechungs-/Spiegelungmischung mit
`c_WaterColor` (PS dritter Block, `ps_r0.xyz = ps_r1.xyz * ps_c10.xyz`), mischt
dazu `c_WaterFogColor`·Specular, und rundet mit Tiefen-/Ufer-/Fresneltermen ab.
Seine `c_WaterColor` ist also ein **Brechungs-Tint** (nahe neutral), keine
Flachfarbe. Das *einfache* Wasser `2B0000A9` trägt die Farbe dagegen direkt in
seinem Wasser-Vec4.

### 2.4 Begründung der gewählten Farbe

Für eine **flache** Wasserfläche (der Auftrag verbietet den Umbau des Bodens und
eine neue Engine) ist das einfache Wasser `2B0000A9` das passende Modell: es hat
keine Reflexion/Brechung/Tiefe, nur die Flachfarbe. Seine Farbe `0x07d5` =
`RGB(98, 126, 156)` entspricht zugleich der früher festgelegten Rückfallpalette
„Wasser blau“ (69/135/161) und ist eindeutig **nicht** weiß. Die Zahlen sind
nicht erfunden: alle drei Vec4s stehen im Record `30000A6C`; `0x07d5` ist die
(mittlere) „Oberflächenfarbe“. Die „light“-Werte des Appearance-Overrides
(`0x07d9` = `RGB(200, 202, 207)`) gehören zum Reflexions-/Brechungspass und sind
als zweite Lesart im Bericht benannt, nicht als Flachfarbe verwendet.

Die Schlüssel→Uniform-Namenzuordnung (z. B. „ist `0x07d5` exakt `c_WaterColor`“)
ist über die vier Wasser-Shader per Wertsemantik gestützt, aber **nicht**
vollständig belegt; das ist hier offen benannt, nicht verschwiegen. Der Bau
verwendet deshalb nur die drei im Material-Record gespeicherten Floats, keinen
umgedeuteten Namen.

## 3. Bau (nur Belegtes)

Drei Stellen, alle im Arbeitsbaum `experiment/weltkarte`:

- `experimente/weltkarte/3d/build_objekte.py` (`material_parameter`, `water_farbe`
  ab Z. 773; `wasser_materialien` Z. 1775; Schreibstelle Z. 1792–1801): liest für
  jedes **untexturierte** Material einer als „Wasser“ klassifizierten Mesh (Klasse 7
  der belegten Exportregel) das Wasser-Vec4 `0x07d5` (Fallback `0x07d9`) aus dem
  Material-Parameter-Record (+0x10 der Materialzeile) und legt
  `wasser = {farbe, alpha, shader, parameter}` an.
- `experimente/weltkarte/3d/build_welt.py` (`copy_objekte` Z. 636–641): schreibt
  `w = [r, g, b, a]` in den Material-Satz des Pools (Format 11).
- `experimente/weltkarte/3d/welt/welt.js` (`meshWasser` Z. 1291; Uniforms
  `uWater`/`uWaterOn` Z. 6665; Farbübernahme Z. 6725; Aufrufquelle Z. 1996–1998):
  zeichnet Wasser-Batches mit der Materialfarbe, **ohne** das 2×-Overbright des
  Objektpasses (`lit = lit * (vec3(2.0) − vec3(uWaterOn))`), Tiefentest gegen das
  Gelände unverändert.

**Transparenz:** belegt sind `Translucent=1` + `Render_RenderPhase=2` (Physik
`47000FCB`) und das Appearance-α 0,94. Die hier verwendete Flachfarbe (`0x07d5`)
ist **deckend** (α 1,0); das einfache Wasser schreibt auch kein Transparenz-α in
seinen GLSL-Ausgang. Der flache Teich wird daher **deckend** gezeichnet. Die
deckende Fläche und das belegte 0,94-α/Tiefen-Opacity des Reflexionspasses sind
getrennte Mechanismen; siehe „bewusst weggelassen“.

## 4. Abnahme

**Bilder gleiche Kamera** (Kamera steht in den Bild-Dateinamen; vorher/nachher
jeweils identisch):

| Szene | vorher | nachher |
|---|---|---|
| Teich schräg | [vorher-teich-schraeg.png](vorher-teich-schraeg.png) (weiß, Weißanteil 0,19) | [nachher-teich-schraeg.png](nachher-teich-schraeg.png) (Weißanteil 0,0) |
| Teich von oben | [vorher-teich-draufsicht.png](vorher-teich-draufsicht.png) (Zentrum 52 % weiß) | [nachher-teich-draufsicht.png](nachher-teich-draufsicht.png) (Zentrummittel 101/111/106) |
| Bree-Stadt | — (unverändert, kein Wasser in der Szene) | [nachher-bree-stadt.png](nachher-bree-stadt.png) |
| Waldblock | — (unverändert) | [nachher-waldblock.png](nachher-waldblock.png) |

**Draws / Dreiecke / GPU (Teich, gleiche Kamera, gleicher Bildausschnitt):**
vorher `drawn 378 / draws 63 / triangles 184.859`, nachher `drawn 379 / draws 64 /
triangles 185.035`. Die Differenz ist ein LOD-Stufenwechsel im Nahblick (dieselbe
Kamera zieht eine Nachbarstufe), **keine** zusätzliche Wasserlast; das Wasser
selbst ist unverändert ein Draw je Mesh-Stufe. `drawnByKind[7]` (Wasser) bleibt
bei beiden 4. GPU-Speicher der Objektschicht unverändert (`textureBytes` gleich,
`meshBytes` von 19,9 auf 16,1 MiB gesunken — LOD-Auswahl, nicht Wasser).

**Fahrt über den Teich 1,5 → 8 Einheiten** ([fahrt.json](fahrt.json)): das
Wassermesh `06001394` bleibt bei **jedem** Abstand gezeichnet (2 Platzierungen,
konstant), keine Fläche ploppt auf. Die Wasserhöhen bleiben konstant
(`wetY` 0,9744 und 1,0075 = zweites Wasservolumen in `121_122`, Pegel 403), die
Fläche schwebt nicht über dem Boden (Geländehöhe am Anker 0,9693, also Wasser
korrekt ≈ 0,005 über dem Teichgrund = 1,9 Client-Einheiten Tiefe).

**Keine Verschlechterung:** Bree-Stadt und Waldblock zeigen dieselben
Objektzahlen wie vor der Änderung (kein Fehler, kein zusätzlicher Draw außerhalb
des Wassers). Gegen Port 8840 (nicht berührt) nicht live abgeglichen, weil dort
kein Server lief; der Vergleichsstand ist die eigene Kopie aus denselben
Repo-Quellen.

## 5. Bewusst weggelassen (kein Beleg, kein Ersatzwert)

- **Tiefenverlauf** (`c_WaterFogMinDepth`/`c_WaterFogDepthFactor`,
  `c_WaterFogAmount`): setzt die Laufzeit-Distanz zum Grund voraus (Tiefenpuffer);
  keine Formel für eine Flachfläche belegt.
- **Ufersaum/Foam** (`c_WaterShorelineMaxDepth`/`c_WaterShorelineColor`, Foam-Sampler):
  Tiefen-/Foamlöschung, DXBC-seitig vorhanden, aber die konkrete
  Sampler-/Pixelauswahl der Teich-Permutation ist nicht beobachtet; keine
  Flach-Formel.
- **Normalen/Wellen** (`c_WaterNormal*Speed/Scale`, `c_WaterWave*`, Compute
  `2D000001/2D000002`): das Teichmesh ist lokal eben (Z=0); eine Wellenverschiebung
  ist aus dem Datenstand nicht belegt.
- **Brechung/Spiegelung** (`FrameBufferTexture`/`ReflectionTexture`): Laufzeit-
  Szenenkopien, kein statischer Wert; gehört nicht in einen Flach-Pass.
- **Fresnel** (`c_WaterFresnelExponent/Bias`): Laufzeitsichtwinkel; für die
  Farbfläche nicht anwendbar.
- **Transparenz-Blending**: belegt als `Translucent=1`/`Render_RenderPhase=2`
  und Appearance-α 0,94; die verwendete Flachfarbe ist deckend, das einfache Wasser
  schreibt kein α. Als getrennten Mechanismus offen benannt, nicht improvisiert.

## Reproduktion

```bash
# Welt bauen (eigene Kopie, eigener Port):
cd /Users/adrian/Developer/Lotro/lotro-log-book-weltkarte/experimente/weltkarte/3d
PYTHONPATH=$HOME/Developer/Lotro/lotro-dat-exporter python3 -B build_objekte.py \
  --region 1 --bereich 116,122,115,121 --ziel ~/.cache/llb-wasser/objekte-bree
PYTHONPATH=$HOME/Developer/Lotro/lotro-dat-exporter python3 -B build_welt.py \
  --nur-objekte --objekte ~/.cache/llb-wasser/objekte-bree --ziel ~/.cache/llb-wasser/welt
PYTHONPATH=$HOME/Developer/Lotro/lotro-dat-exporter python3 -B serve_welt.py \
  --port 8870 --welt ~/.cache/llb-wasser/welt
# Bilder/Messung:
NODE_PATH=/opt/homebrew/lib/node_modules node probe_teich_kamera.js
NODE_PATH=/opt/homebrew/lib/node_modules node probe_szenen.js
NODE_PATH=/opt/homebrew/lib/node_modules node probe_fahrt.js
```

`git status --short` wurde nicht verändert (die drei Quellen sind unversionierte
Arbeitsbaum-Dateien bzw. Bestandteile des unversionierten Ordners
`experimente/weltkarte/3d`); nichts committet, nichts veröffentlicht.
