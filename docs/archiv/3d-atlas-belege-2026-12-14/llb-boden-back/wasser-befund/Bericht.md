# Wasser in Bree: DAT-Befund

**Ja: Der Teich nordöstlich von Bree im Landblock `120_120` hat im Client eine eigene Wasserfläche.** Über dem braunen `Dirt_Mud_Marsh` liegt das Mesh `06001394` auf Höhe **389,7600**. Der Objekt-Exporter liest die Platzierung, sortiert sie als `Sonstiges` ein und lässt sie im Standardexport aus. In zwei vorhandenen Objektpaketen fehlt sie. Damit bleibt in der 3D-Karte an dieser Stelle der Boden bzw. dessen Radarfärbung sichtbar.

Der Teich ist auf der [Radarprobe](teich-radar.png) räumlich identifiziert: links das unveränderte Radar, rechts der Mesh-Anker und die aus Mesh-Grenzen plus Geländeprofil bestimmte Teichkontur. Das beschriebene Nutzerbild selbst lag hier nicht vor. „Bildmitte“ ist daher keine pixelgenaue Zuordnung. Der braune Westsee in `121_115`/`122_115` ist ein anderes Gewässer; siehe unten.

## 1. Was der Client tatsächlich speichert

### Der Bree-Teich ist ein platziertes Objekt

- **Platzierung:** `client_cell_1.dat`, `80217878`, Entität ab `+0x90D`, IID `011787800000003C`, Typ `7`, `sc_water_volume_130x130.entity` (Name ab `+0x99E`). Physik-DID `47000FCB` bei `+0x91D`; Weltblock-lokales `(Ost, Nord, Höhe)` ab `+0x921`: `(72,7400; 52,5000; 389,7600)`. Quaternion `(1,0,0,0)`, Render- und Physikskalierung jeweils 1.
- **Fläche:** `47000FCB` (`client_gamelogic.dat`, `+0x0C`) → Setup `1F000DEF` → Rig `04000D72` (`client_general.dat`) → Render-Mesh **`06001394`** (`client_mesh.dat`). Die Vertexdaten belegen eine horizontale **130 × 130** Client-Einheiten große Fläche mit **1.352 Dreiecken** (26 × 26 Zellen × 2), lokal `X/Y = −65…65`, `Z = 0`. Aus der Platzierung wird `X = 7,74…137,74`, `Y = −12,50…117,50` bei `Z = 389,76`. Das Mesh ist rechteckig; der sichtbare Teich folgt der Vertiefung darunter. Der Rastervergleich belegt die Übereinstimmung, ist kein Mitschnitt der GPU-Draws.
- **Wasserflags und Tiefe der Physik:** `47000FCB`, Property-Satz ab `+0x10`, enthält drei `Entity_Monitors` mit denselben horizontalen Grenzen wie das Mesh. Der Box-Vertikalbereich und die referenzierten Property-Records sind:

  | Lokales Z | Record | Gesetzte Felder |
  |---|---|---|
  | `−20…−1` | `78000073` | `PathMap_IsWater`, `Volume_IsLiquid`, `Volume_WaterDeep` |
  | `−1…−0,5` | `78000074` | `Volume_IsLiquid`, `Volume_WaterWading` |
  | `−0,5…0` | `78000075` | `Volume_IsLiquid`, `Volume_WaterSurface` |

  Das sind Volumen-Flags, getrennt von der visuellen Tiefe des Renderpasses. `47000FCB` markiert die Geometrie außerdem als `Translucent = 1`, `Render_RenderPhase = 2`.
- **Bodenblock:** `80017878` enthält das Gelände; sein 32×32-`u16`-Raster beginnt bei `+0xAD83`. Es enthält Material-IDs. Kein Wasserwert und kein Wasserspiegel in diesem Raster. Das unbekannte Byte `80017878+0x892` ist `0`, ebenso in den geprüften Westflussblöcken und im Stadt-Kontrollblock `80017675`. Blockflags bei `80217878+0x04` sind `1`, in `8021737A` ebenfalls `1` und in `80217475`/`80217675` `3` (siehe Strukturleser `build_objekte.py:226–301`); sie unterscheiden die Wasserfälle nicht. Die 17 Schichtzeilen des Teichblocks haben alle Layerflag `0`. Dem zugehörigen Terrain-Patch `80517878` fehlt sogar ein eigener Pegel: Anzahl `0` bei `+0xC1E8`.
- **Material des Wasserobjekts:** Der Mesh-Slot führt `3100053C` (`+0x04`: `2B0000A9`, `+0x08`: Materialslot `1000002C`, Parameter `30000A6C`). Die Platzierung verlangt per `Appearance_InstanceList` die Datei **`200011B3`**, Key **`10001134`**. Dessen Passsatz ab `+0x516` nennt bei `+0x52A` **`2B0000A8`**, daneben `30006BA7` bei `+0x52E`, und nennt wiederum Slot `1000002C`. Das ist der gespeicherte Appearance-Override für den Teich; **`2B0007FD` ist nicht seine direkte Shader-Bindung.** Der tatsächlich ausgewählte GPU-Pass wurde nicht aufgezeichnet.

### Landschaftswasser: mehrere Pegel pro 3×3-Patch

`client_cell_1.dat`, Familie `8051`, deckt jeweils 3×3 Blöcke ab. Die neun Teilraster enthalten je 1.089 `(u16 Höhe, 3 Normalenbytes)`; die Höhe stimmt in den Prüfblöcken exakt mit `8001` überein (`lotro-dat-exporter/llb/dat/terrain_surface.py:9–48`). Nach den Rastern und festen Feldern folgt bei **`+0xC1E8`** ein `u8`-Zähler, dann `n × <u8 Profil, f32 Höhe>`.

- **Westfluss und Westsee:** `80517272`, `80517275`, `80517278` führen Profil `0x29` bei **376,47061**. `80517278` enthält daneben Profil `0x01` zweimal auf verschiedenen Pegeln. Das widerlegt „genau eine Wasserhöhe pro Patch“. Region 1 bindet `0F000000 +0x52` → `16000000` (47 Wassermaterialprofile). Dessen Zeile `0x29` bei `+0x53F` → **`3100793A` → `2B0005EC`**, Parameter `30008001`. `2B0005EC` hat ebenfalls Normal-, Flow- und Noise-Sampler, ist aber ein eigener Record.
- **Evendim:** `80515D87` führt `0x16 / 337,25491`; `16000000 +0x2CC` → `31000D1C` → **`2B0000A8`**, Parameter `300015BA`.
- **Binder für `2B0007FD`:** Profil `0x25` bei `16000000 +0x4BB` → **`31004359` → `2B0007FD`**, Parameter `30007FC6`. Das benachbarte `80517875` enthält `0x25 / 407,84317`; dies ist **nicht** der Teichpegel in `120_120`.

Die `8051`-Pegelzeilen enthalten keine X/Y-Grenzen. Sie belegen Höhe und Profil für Landschaftswasser, aber weder eine Wasserzelle im 32×32-Materialraster noch das exakte Wasserpolygon oder die Laufzeit-Tessellierung. Der frühere Fluss-/See-Export gewinnt die Ausdehnung durch eine zusammenhängende Unter-Pegel-Fläche mit Radarabgleich; sie ist abgeleitet. Aus der Pegeltabelle folgt auch nicht, dass der Client überall denselben Geometriepfad wie beim platzierten Bree-Teich benutzt.

## 2. Texturen, Shader und Laufzeit

**`2B0007FD`, GLSL 00/01 und 02/03:** Die Vertexstufe verwendet Blockursprung, Welt-/Kameramatrizen, Blickvektor und `c_Time` mit `c_WaterNormal0/1/2SpeedU/V`. PS 01 mischt scrollende Normalen, liest Flow-RG und Noise, verzerrt die Brechung im Szenenbild und mischt sie blickwinkelabhängig per Fresnel mit der Reflexion. `c_WaterColor` (`c11`), `c_WaterFogAmount/Color` (`c12/13`), Spekularfarbe/-exponent und Distanznebel bestimmen die Ausgabe. Die Wassernebel-Gewichtung in PS 01 nutzt **Blickdistanz** (Zeilen 63–65 und 85–95), keine gemessene Tiefe bis zum Grund. PS 03 hat keinen Reflexionssampler. Die Blöcke 04/05 sind ein anderer Farbpass.

| Eingabe | Statischer DAT-Nachweis bzw. Laufzeit |
|---|---|
| `NormalTexture` | Default-Key `0x0BC3` in `2B0007FD+0x0C` und explizit in `30007FC6+0x32A` → **`40000087 → 4119FA96`**, **256², BGR8** (`Format 20`), `client_highres_aux_1.datx`; Mips 128²…1² `41000574`…`4100057B`. Der benannte Samplereintrag selbst trägt `0`; die Zuordnung stützt sich auf den Parametertyp, die Normalenkanäle und den durch `2B0000A8` belegten gleichartigen Override. Teich-Override `30006BA7+0x1DC` → **`40000DDD → 410079E5`**, **256², BGR8**, `client_highres.dat`. |
| `FlowTexture` | Sehr gut gestützte Zuordnung: Default `0x0C03` bei `2B0007FD+0x8B` → **`400163D3 → 4110DC03`**, **32², DXT1**, nahezu neutrales RG, B=0. In Westfluss-Patches ist am Recordende (`−8`) jeweils eine eigene **256², BGRA8**-Gruppe referenziert: `80517272 → 4001DDAC → 411C4CF1`, `80517275 → 4001DDB2 → 411C4CF7`, `80517278 → 4001DDB1 → 411C4CEB` (`client_surface_aux_1.datx`). In den dekodierten Karten variiert RG in Flussform; B/A sind 0. Das passt zum RG-Lesezugriff des Fließshaders. Die Engine-Stelle für das Einsetzen dieser Karten in den Sampler wurde nicht verfolgt. `80517878` und `80515D87` haben an dieser Position `0`. |
| `NoiseTexture` | **Direkt benannt:** `2B0007FD +0x1BEC` ff. (`NoiseTexture` Pascal-Name, unmittelbar gefolgt von `D4 63 01 40`) → **`400163D4 → 4110DC04`**, **256², BGRA8** (`Format 21`), `client_surface.dat`. Derselbe benannte Eintrag steht in `2B0005EC`. |
| `FrameBufferTexture`, `ReflectionTexture` | Die Namenssätze bei `+0x1C21`/`+0x2BC1` tragen keine statische DID, aber Kennungen `1`/`3`. Die PS lesen projizierte Bildkoordinaten. Es sind Laufzeit-Bildpuffer; konkrete Größe, Pixelformat und Aufbau des Reflexionsbildes sind nicht als `0x41`-Textur dieser Bindung belegt. |
| `FoamTexture`, `DepthStencilTexture`, `InteractiveNormalTexture` | D3D-Pixelvarianten führen diese Ressourcen. Der benannte Foam-Eintrag hat keine DID; `2B0007FD+0x10A` nennt unter `0x0C07` die weiße **`40000008 → 4119F9E5`**, **32² BGR8**, als plausiblen Fallback. Die eindeutige Bindung key → Foam für diese Permutation ist offen. Tiefen- und interaktive Normalkarte sind Laufzeitressourcen. |

**Ufersaum ist im DAT vorhanden.** Die GLSL-Port-Stufen verwenden ihn nicht. Dagegen führen die DXBC-Pixelprogramme von `2B0007FD` bei **`+0x8240`, `+0xC40A`, `+0x102A4`, `+0x1482F`** `Texture_DepthStencilTexture` und `Texture_FoamTexture`; RDEF markiert u. a. `c_WaterShorelineMaxDepth` (+144), `c_WaterShorelineColor` (+160), `c_WaterFogMinDepth` (+176), `c_WaterFogDepthFactor` (+180), Foam-UVs (+184…196) und `c_DepthBasedOpacityOffset` (+212) als verwendet im Materialpuffer. Die interaktiven Paare lesen `c_InteractiveWaterStart/Extent` und `Texture_InteractiveNormalTexture`. Der **Teich-Override `2B0000A8`** hat seinerseits Tiefenprogramme (z. B. PS `+0x201E`, `+0x4CA8`) mit `WaterShorelineMaxDepth`, `WaterFogMinDepth` und `WaterFogDepthFactor` und Wellenparametern `WaterWaveAmplitude/Frequency/Speed` in der VS (`+0xC02`). Er führt keinen Flow-/Foam-Sampler in diesen Varianten. Die DXBC-Auswahl am konkreten Teich wurde nicht beobachtet.

**Was gespeichert ist:** Code, Sampler-/Uniformnamen, Material-Defaults und abweichende numerische Sätze. Beispielsweise speichert `30006BA7` die Texture DID sowie die Farbvektoren unter `0x07D9` (+`0x1EF`: `0,784314/0,792157/0,811765/0,941799`) und `0x07DA` (+`0x225`: `0,137255/0,149020/0,149020/1`). Die RDEF-Offsets und die numerische Parametertabelle sind getrennt; die komplette Zahlenschlüssel-zu-Uniform-Tabelle ist noch nicht belegt. Zeit, Kamera, Szenenlicht und Renderpuffer entstehen zur Laufzeit.

**Interaktion:** `2D000001`, DXBC ab `+8`, liest `g_PrevPosVelo`, schreibt `g_NewPosVelo` und `g_ResultNormalMap`; `cbWaterSim` hat Positionsversatz, Federkonstante, Zeitschritt, Dämpfung, Level- und Normalenfaktor. `2D000002` schreibt `g_PosVelo` mit Interaktionsposition, Radiusinverse, Tiefe und Startversatz. Die Namen stehen in `28000002`. Dispatch, Puffergröße und Anbindung des Ausgabe-Puffers an den interaktiven Sampler wurden nicht zur Laufzeit überprüft. `c_WaterWaveAmplitude` im Teichshader und diese Interaktionssimulation sind getrennte Mechanismen.

## 3. Was am braunen Fleck zu sehen ist

Die Radar-Saat am Anker liegt in `120_120` bei Pixel `(90,134)` (200×200, Nord oben), Radar-RGB `(24,27,24)`. Die Bodenhöhe dort ist **387,8611**, also rund **1,90** unter dem Mesh. Die am Anker zusammenhängende Unter-Pegel-Fläche innerhalb des Mesh-Rechtecks ergibt **5.299** Radar-Pixel, Kasten `(59,97)…(156,191)`. Das entspricht in lokalen 5-Einheiten-Zellen **X 9…25, Y 1…16** (Y nach Norden, nullbasiert). Die exakte Grenze in diesen Zellen ist aus dem Geländeprofil rekonstruiert.

- **161 von 166 betroffenen Basiszellen:** ID **6 `Dirt_Mud_Marsh`**, Albedo **`40000E0F`**, Layermaske **`4100EB45`**. Seine 974 Bodendreiecke überdecken geometrisch alle 5.299 Messpixel vor A8-Gewichtung.
- **5 Basiszellen:** ID **2 `Ground_Grass_Green_Farmland`**, Albedo `40015178`, Maske `4100EB3F`. Gras- und ID-5-`Dirt_Brown_A`-Dreiecke reichen in den Rand hinein; ID 5 nutzt ebenfalls `40000E0F`, Maske `4100EB44`.
- ID **123 `Dirt_Riverbed_Silty`** steht zwar in `80017878`, aber mit **0 Dreiecken**. Es erklärt den Fleck nicht. Der Schlammboden und die darüber platzierte Wasserfläche sind beide gespeichert.

## 4. Was in unserer 3D-Karte fehlt

| Stelle | Gelesen und exportiert | Fehlender Wasserteil |
|---|---|---|
| `experimente/weltkarte/3d/build_boden.py:329–351,399–407,637–685` | `8001`: Bodenhöhen, Schichtzeilen, Indizes, Basisraster und Albedo/A8 nach `DepthIndex` | Kein Lesen von Pegeltabelle `8051`, Flow-Verweis am Patchende oder Objektmesh `06001394`. `DepthIndex` ist die Reihenfolge der Bodenschichten, keine Wassertiefe. |
| `experimente/weltkarte/3d/build_live_boden.py:200–228,362–387,432–478` | Bodenschichten und Basis-Fallback; `LPK1` bündelt Höhen, Bodenindizes, Basis und Masken | „water, gaps“ im Kommentar ist ein Deckungsfall. Es gibt im Paket keine Wasserfläche, Wasserhöhe oder Volumenflags. Das Literal `GL_RGB8 = 0x8051` ist ein GL-Format, kein DAT-Leser. |
| `experimente/weltkarte/3d/build_objekte.py:276–301,193–198,1015–1034,1541–1542` | Liest die Entität, klassifiziert sie als `Sonstiges`; standardmäßig Filter vor der Mesh-Auflösung | IID `011787800000003C` und Mesh `06001394` fehlen nach Stichprobe sowohl in `objekte/` als auch in `objekte-fix3-20261213/` (`region-1/bloecke/120-120.json`, `manifest-meshes.json`). Auch der optionale allgemeine Objektpfad liest die Wassermonitore und den Appearance-Wasserpass nicht als Wasserfunktion; `:708–774` untersucht das Basis-Material für Albedo/Cutout. |
| `experimente/weltkarte/3d/welt/welt.js:6229–6266,6893–6908` | Radar-/Bake-Boden, Live-Boden, Objektpässe. Ohne Live-Deckung bleibt Radar sichtbar. | Kein eigener transparenter Wasserdurchlauf: kein Teichmesh, keine Wassertexturen, Brechung/Spiegelung, Tiefen-/Uferterme oder Wellen. |
| Separater PoC: `poc-live/export_wasser.py:11,39–79`; `poc-live/wasserszene.js:108–134,180–209` (beide unter `experimente/weltkarte/3d/`) | Nur Westfluss und Evendim aus den geprüften Flächen; ein Viereck pro Block, GLSL 00/01, generierte Normal-/Flow-/Noise-/Reflexions-Eingaben und Laufzeit-Szenenkopie | Keine Teichentität, keine gespeicherten `0x41`-Texturen, keine DXBC-Ufer-/Foam-Tiefe oder Compute-Interaktion; `2B0007FD` ist für beide Szenen fest gewählt, trotz der ermittelten anderen Materialbindungen. Der separate Terrain-Glanzpass `2B0009C7` 28/29 ist Bodenlicht und erklärt keine Wasserfläche. |

Offen bleiben das exakte Geometrie-/Uferformat für **allgemeines Landschaftswasser**, die vollständige Engine-Slot-/Override-Tabelle und welche DXBC-Qualitätsvariante im konkreten Clientbild tatsächlich lief. Für den geprüften Teich sind Geometrie, Pegel, Physikvolumina, Untergrund und die gespeicherte Shaderkette bestimmt.

## Reproduktion und Arbeitsgrenzen

[Teich-Probe](probe_teich.py) · [Teich-DAT-Ausgabe](teich.txt) · [Radarvergleich](teich-radar.png) · [Radarübersicht mit Blocknamen](radar.jpg) · [Shader-/Texturprobe](probe_shader.py) · [DAT-/RDEF-Ausgabe](shader.txt) · [Texturstichprobe](texturen.jpg).

Werkbaum `experiment/weltkarte` bei `e769199`, DAT-Exporter bei `4b05df1`. `git status --short` vor und nach der Untersuchung identisch (bereits vorhandene Änderungen und unversionierte Dateien). Keine Builds, kein Server, kein Zugriff auf Port 8840 und keine Schreiboperation unter `~/.cache/llb-weltkarte-3d`. Nur das vorliegende Befundverzeichnis enthält neue Dateien.
*** End Patch
