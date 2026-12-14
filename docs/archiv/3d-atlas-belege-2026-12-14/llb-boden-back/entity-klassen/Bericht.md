# Welche Landblock-Entitäten die Objektkarte verliert

**Der Namensfilter unterschlägt nachweislich renderfähige Geometrie:** Wasser in Bree, Teile am Orthanc und Ringmauern in den umliegenden Isengard-Blöcken. **Bloße Mesh-Existenz würde aber Hilfsobjekte einblenden:** Ein vierfach platzierter Sperrkörper besitzt ein gültiges Dreiecksmesh und einen Farbshader, ist in seinem Physikrecord aber explizit mit `Render_Draw=0` abgeschaltet. Die Daten belegen eine mehrstufige Regel und eine messbare Kandidatenmenge; sie belegen keine vollständige Einteilung sämtlicher Meshes in fertige Atlasobjekte.

## 1. Was der heutige Export tatsächlich entscheidet

Alle Zeilen in diesem Abschnitt beziehen sich auf `experimente/weltkarte/3d/build_objekte.py` im Arbeitsbaum `experiment/weltkarte`.

| Stufe | Regel | Beleg |
|---|---|---|
| Archiv und Block | `client_cell_<Region>.dat`, Recordfamilie `0x80200000 \| (region << 16)`; Blockkoordinaten in den letzten zwei Bytes. Default-CLI: Region 1; `--alle-regionen`: 1–6, 14, 15. | Z. 89–90, 897–900, 974–989, 1564–1570 |
| Datensatz | Entitäten werden aus einer längenpräfixierten Blockliste gelesen. `flags & 1/2/4/8/16/128/256/512` steuert DID/Typ/IID/Physik-DID/Position + Quaternion/Property-Satz/Name/weitere DIDs; letztere werden übersprungen. Zellen (mit eigener Mesh-DID), Links und Weenies werden beim Durchlaufen des Layouts gelesen, aber nicht als Objektquellen verwendet. | Z. 226–319 |
| Auswahl vor Klassifikation | Ein gesetztes Block-`Dungeon_DID` schließt den ganzen Block aus. Ein Cell-Dungeon-Zähler löst diesen Ausschluss nicht aus. Dann gelten gleichzeitig `type == 7`, `name.endswith('.entity')` (Groß-/Kleinschreibung zählt) und Position vorhanden. | Z. 1009–1019 |
| Namensklassifikation | Tür-/Tor-Wort ohne ausgeschlossene Bauteilwörter zuerst; dann Gebäude-Wort (`PROPS` kann es zu `Requisiten` machen); dann Vegetation, weitere Baum-/Pflanzennamen; dann `Sonstiges/türteil`; `top_fang` explizit als Gebäude/Turmspitze; Rest `Sonstiges/sonstiges`. `building_name` bestimmt nur `whole`; kein Export-Ausschluss nach `whole`. | Z. 94–137, 148–198, 1043–1044 |
| Standardfilter | `Sonstiges` wird vor der Mesh-Auflösung **nur gezählt**, außer `türteil`. `--mit-sonstiges` hebt genau diese Namensschranke auf. | Z. 1015–1034, 1543–1544, 1568–1570 |
| Objektzeile | Physik `0x47` → Setup `0x1F` → Rig `0x04` → Mesh `0x06`; die Kette kann an nicht unterstützten Layouts oder fehlenden Records enden. Erst danach wird nach dem Mesh-Record im `client_mesh*.dat*` gesucht. Gibt es ihn, entsteht eine Objektzeile. | Z. 340–405, 928–935, 962–972, 1030–1048, 1169–1190 |
| Zeichnungsdaten | Die Mesh-Dekodierung ist eine spätere Prüfung. Ein Mesh-Fehler entfernt die Objektzeile nicht; die sichtbaren Stufen können leer bleiben. `split_draws` hält `art == 1` als sichtbare LOD-Stufen und trennt `art == 2` als Hilfsgruppen ab. Das ist die Behandlung des heutigen Exporters, kein Nachweis jedes GPU-Passes des Clients. | Z. 487–545, 1054–1089, 1169–1190, 1221–1229 |

`Gebäude`, `Baum`, `Pflanze`, `Sonstiges`, `Türen und Tore` und `Requisiten` sind sechs **Atlas-Ausgabeklassen** (Z. 91–92), keine Clienttypen. Der Bezeichner `DID` aus dem Entitätsdeskriptor ist außerdem nicht die aus der Physikkette aufgelöste Mesh-DID.

## 2. Wie der Client seine Typen nennt

Companion ruft in `lotro-tools/src/main/java/delta/games/lotro/tools/extraction/geo/landblocks/LandblockInfoLoader.java:322–325` den Deskriptorleser auf. Die mitgelieferte Bibliothek `lotro-tools/tools/voicesExtractor/distrib/delta-lotro-dat-utils-11.6.jar`, `EntityDescLoader.decodeEntityDesc` (Bytecode 33–68, via `javap -c -p`), liest das Typfeld und schlägt seinen Namen in Enum-DID `587202705 = 0x23000091` nach. Der Record existiert in `client_general.dat`: `u32 DID`, `u32 0`, `tsize 27`, dann 27 Tupel `(u32 Typ, Pascal-String)`, zwei verbleibende Bytes. Damit sind Clientname und numerischer Typ unabhängig vom Namen der einzelnen Entity belegt.

Die [vollständige Typtabelle mit Rohfeldprofil, Beispielmesh und Exportstatus](Typen-und-Zahlen.md) unterscheidet **27 definierte** und **9 beobachtete** Typwerte. Beobachtet: `2 Decal`, `3 GeneratorPoint`, `6 Weenie`, `7 Physics`, `9 Light`, `16 TeleportDestination`, `19 SegmentNode`, `23 PatrolPoint` und `31 LBIOnly`. Nur `7 Physics` liefert derzeit Objektzeilen. Insbesondere gibt es im gelesenen Abschnitt **keine einzige Entität des definierten Typs `25 Particle`**. Das bedeutet nicht, dass die Welt keine Partikeleffekte hat: `fx_…` kommt im Typ `7 Physics` vor, und andere als dieser Blockabschnitt wurden nicht als Quelle für Partikelprogramme verfolgt.

## 3. Belege in den vier Landblöcken

Jede verlinkte Tabelle enthält **jede Entitätszeile** des Records, einschließlich Helfern und exportierter Platzierungen, mit Offset, Flags, Typ, Name, DID, IID, Physik-DID, Clientposition, Mesh-DID und Ausschlussgrund. Die Mesh-DIDs sind unabhängig vom heutigen Namensfilter aufgelöst. Die Ortsnamen „Isengard“ sind für beide Regionen belegt (`companion/lotro-data/lore/geoAreas.xml:326,437`; die Territorien stehen in Z. 24 und 31). Die beiden Kontrollblöcke sind wegen ihres **tatsächlich gespeicherten Ringmauerwerks** ausgewählt.

| Block | Entitäten | Befund |
|---|---:|---|
| [Orthanc, Region 2 `(71,98)`, `80224762`](Block-2-71-98.md) | 54 | 19 heutige Objektzeilen, 30 durch Namensfilter, 5 `Light` durch Typ/Endung ausgeschlossen. Kein Ringmauer- oder Ringturm-Record in genau diesem Mittelblock. Spitzengruppe und Schaft werden angenommen; Fenster, Sockelflossen, Treppe, Dachboden und Straße haben Meshes, fallen aber unter `Sonstiges`. |
| [Bree, Region 1 `(120,120)`, `80217878`](Block-1-120-120.md) | 189 | 80 Objektzeilen, 107 Namensfilter, 2 andere Typen. Der Teich gehört zu `7 Physics`: IID `011787800000003C`, Physik `47000FCB` → Setup `1F000DEF` → Rig `04000D72` → Mesh `06001394`. Clientposition `(72,74000 / 52,50000 / 389,76001)`, 1.352 Dreiecke, `Draw 1`, keine fehlende Geometrie. `6 Dirt_Mud_Marsh` ist das **Geländematerial darunter**. Das Mesh hat `3100053C` / Basisshader `2B0000A9`, der konkrete Appearance-Override `200011B3` / Key `10001134` bindet `2B0000A8`; siehe auch [Wasserbefund](../wasser-befund/Bericht.md). |
| [Ringtormauer, Region 2 `(71,96)`, `80224760`](Block-2-71-96.md) | 97 | 6 Objektzeilen, 74 Namensfilter und 17 andere Typen/Endungen. Linker/rechter **zerstörter** Bogenabschnitt `060073A5`/`060073A4` und zwei innere Stützen `06004E5A` fallen wegen ihres Namens aus. Ringturm `06004E5F` und zerstörter Torbogen `060073A2` passieren den Filter. |
| [Ringtormauer, Region 1 `(180,54)`, `8021B436`](Block-1-180-54.md) | 162 | Gegenprobe im anderen Isengard: `st_isn_ring_wall_arch_rt_segment.entity` / `…lft_segment.entity` (`06004E61` / `06004E60`) und die Stützen `06004E5A` werden ausgefiltert. `st_isn_isengard_gate_arch.entity` (`06004E5E`, Ausnahme `türteil`) und `st_isn_ring_tower.entity` (`06004E5F`) bleiben. |

Die umliegenden Region-2-Blöcke enthalten linke und rechte Ringsegmente (`06004E62`/`06004E63`) und mehrere zerstörte Varianten `0600737F`–`06007387`. Im geprüften Fenster X `68…74`, Y `95…101` sind 36 Zeilen mit `ring_wall`, `ring_tower`, `isengard_gate_arch` oder `buttress_gateway` benannt: **24 ausgefiltert**, 12 als Objektzeile angenommen. Das Fenster und die Namen begrenzen diese Zählung; sie ist keine vollständige Konturrekonstruktion. Der Text „im Spiel geschlossen“ ist **für die konkrete Region-2-Variante nicht belegt**. Belegt sind die ausgefilterten Segmente rings um den Mittelblock und der Unterschied zwischen den zwei Torblöcken. Ein Fix nur in `(71,98)` kann die Ringmauer nicht zurückbringen. Die beiden Regionen dürfen nicht wegen des Ortsnamens zusammengeführt werden.

## 4. Regel und Gegenproben

### Belegte Unterscheidung

1. **Objektoberfläche:** Einen `Physics`-Deskriptor der Außenwelt mit gespeicherter Platzierung anhand der Physik-/Setup-/Rig-Verweise auflösen, unabhängig von Namenssuffix oder Gebäudewort. Positive geometrische Evidenz: gültige indizierte Dreiecke in einer plausiblen `Draw 1`-Gruppe und ein zugehöriger Oberflächenpass. Die Diagnose verwendet Farbsampler oder den Wasserpass als positives Signal. Die Asset-Namen dienen zum Beschreiben der Funde.
2. **Helfer oder eigener Pass:** Explizites `Render_Draw=0` oder `Render_NeverAddToScene=1` ist negative Evidenz für normale Objektzeichnung; `Render_IsDepthCarvingMask=1` bezeichnet eine Maske, keine normale sichtbare Oberfläche. `Light`, `Decal`, Pfad-/Spawnpunkt und Weenie werden nicht aufgrund eines verknüpften Meshes zu normalen statischen Oberflächen. Insbesondere können Licht und Decal im Client sichtbar wirken; das Lichtvolumen bzw. Decal-Proxy-Mesh ist keine Mauer. `Draw 2` wird neben dem Hauptmesh geführt und ist für sich kein Ersatz für die Hauptoberfläche.
3. **Wasser:** Die Wasseroberfläche ist ein normal aufgelöstes Mesh mit eigenem Durchlauf bei belegter Wasserbindung. Monitore mit `Volume_WaterSurface` und `Volume_IsLiquid` belegen die Volumenfunktion; sie allein beweisen nicht, dass jeder Draw desselben Deskriptors Wasser ist. Im Bree-Fall stimmen Meshform, Höhe, Monitorflags und gespeicherter Appearance-Shader überein. `Translucent=1` und `Render_RenderPhase=2` sind keine Ausschlusskriterien.
4. **Offen lassen:** Direkt gesetzte Render-Flags aus Platzierung und Physik separat halten; diese Untersuchung hat keine allgemeine Override-Priorität, Laufzeitaktivierung oder Content-Layer-Auswertung belegt. Ein unbekanntes Setup, fehlendes Mesh, fehlender Farbsampler oder ein nicht interpretierter Shaderpass ist keine nachgewiesene Unsichtbarkeit. `fx_`, `dummy`, `mask` im Namen sind Prüfhinweise und keine Renderentscheidung. Ein fehlender Record im geparsten Physikmesh-Pfad schließt andere Pfade (Skripte, Partikel, Zellen, Terrain-Patches) nicht aus.

**Rohfelder im Registry-Record `client_gamelogic.dat:34000000`:** `Render_Draw` `0x244`, `Render_NeverAddToScene` `0x1B2`, `Render_IsDepthCarvingMask` `0x1AF`, `Entity_Monitors` `0x2A`, `Volume_WaterSurface` `0x8F`, `Volume_IsLiquid` `0x1D4`, `Render_RenderPhase` `0x68E`. Die Property-Sätze der nachstehenden Physik-Beispiele wurden ab Record-Offset `+0x10` gelesen. Für die Vollstichprobe sind Vertexgrenzen, Indexbereiche und Draw-Gruppen tatsächlich dekodiert (`build_objekte.py:429–545`, Rohresultat [mesh-belege.json](mesh-belege.json)).

### Positive Belege: gespeicherte Hauptoberfläche

| Beispiel | Block (Region) | Mesh | Dreiecke in der ersten `Draw 1`-Gruppe | Standard |
|---|---|---|---:|---|
| Orthanc, Spitze A | 71,98 (2) | `06004F68` | 328 | Objektzeile |
| Orthanc, Spitze B | 71,98 (2) | `06004F60` | 328 | Objektzeile |
| Orthanc, Spitze C | 71,98 (2) | `06004F5E` | 328 | Objektzeile |
| Orthanc, Spitze D | 71,98 (2) | `06004F6B` | 328 | Objektzeile |
| Orthanc, Schaft | 71,98 (2) | `06004F61` | 414 | Objektzeile |
| Orthanc, Treppe | 71,98 (2) | `06004F64` | 832 | Namensfilter |
| Orthanc, Dachboden | 71,98 (2) | `06004F6C` | 1.390 | Namensfilter |
| Orthanc, Fenster A | 71,98 (2) | `06004F6E` | 2.364 | Namensfilter |
| Wegstück | 71,98 (2) | `06004E8A` | 320 | Namensfilter |
| Linker Ringmauerabschnitt (Torbogen) | 180,54 (1) | `06004E60` | 1.426 | Namensfilter |
| Rechter Ringmauerabschnitt (Torbogen) | 180,54 (1) | `06004E61` | 1.413 | Namensfilter |
| Stütze, Innenseite des Tors | 180,54 (1) | `06004E5A` | 1.838 | Namensfilter |
| Ringturm | 180,54 (1) | `06004E5F` | 1.928 | Objektzeile |
| Wandplattform | 70,98 (2) | `06004F3D` | 1.526 (zusätzlich `Draw 2` mit 12) | Namensfilter |
| Bree-Teich | 120,120 (1) | `06001394` | 1.352; Wasser-Override | Namensfilter |

### Negative Belege: kein gewöhnlicher Farboberflächen-Draw

Für die fünf Lights und die vier Sperrkörper sind die IID-Suffixe im selben Block `80224762` eindeutig. Auch bei vorhandenen gültigen Draws behandelt die Regel diese Platzeinträge wegen ihrer Rohfelder anders.

| Beispiel | Rohkennung | Mesh | Evidenz |
|---|---|---|---|
| Sperrkörper 1 | IID `…0002` | `0600131E` | `Physics 7`, `Render_Draw=0`, trotzdem 12 Dreiecke / Draw 1 |
| Sperrkörper 2 | IID `…0003` | `0600131E` | dieselbe explizite Physik-Property |
| Sperrkörper 3 | IID `…0008` | `0600131E` | dieselbe explizite Physik-Property |
| Sperrkörper 4 | IID `…000E` | `0600131E` | dieselbe explizite Physik-Property |
| Licht Nord | IID `…0004` | `06000909` | Typ `9 Light`, `LightDiffuse`, `LightRange`, 112 Dreiecke im gleichen kleinen Proxy |
| Licht Ost | IID `…0011` | `06000909` | dieselbe Lichtklasse und Lichtfelder |
| Licht oben | IID `…0017` | `06000909` | dieselbe Lichtklasse und Lichtfelder |
| Licht Mitte | IID `…0019` | `06000909` | dieselbe Lichtklasse und Lichtfelder |
| Weiteres Licht | IID `…0038` | `06000909` | dieselbe Lichtklasse plus `Script_LightSource_Enable` |
| Einsatz Tiefenmaske, Block `80224662` | IID `012466200000006C` | `06005046` | `Render_IsDepthCarvingMask=1`, 18 Dreiecke / Draw 1 |
| `PatrolPoint_start` | Physik `47000A6F` | `06000EAA` | Typ `23`, `Render_Draw=0`, `Render_NeverAddToScene=1` |
| `pm_generic_base.entity` | Physik `470038A5` | `06000FCB` | Typ `3 GeneratorPoint`, `Render_Draw=0`, `Render_NeverAddToScene=1`; Spawnpunkt |
| `SegmentNode.entity` | Physik `47000A98` | `06000ED5` | Typ `19`, `Physics_NoPhysics`, `Render_Draw=0`, `Render_NeverAddToScene=1` |
| `LBIOnly.entity` | Physik `47002743` | `0600251E` | Typ `31`, `Render_Draw=0`, `Render_NeverAddToScene=1` |

**Bewusst offen:** `st_isn_orthanc_physicsdummy.entity` (`06004F76`) hat einen 12-Dreiecke-Quader mit lokaler X/Y-Spanne rund 0,57 und Höhe 0,88, einen gewöhnlichen Shader `2B0006EB` und in den zwei untersuchten Platzierungen keine direkt belegte Zeichenunterdrückung. Name und Form sind ein deutlicher Hinweis, aber kein Gegenbeweis gegen seinen gespeicherten Standard-Draw. Ebenfalls nicht aus Namen entschieden: Isengard-Rauch, sehr kleine Markergeometrien, Glas-/Glühteile, `Draw 2` bei texturierten Gruppen und aktivierbare Varianten. Typ `2 Decal` hat z. B. `DecalVolume_OrthoScale` und ein verknüpftes Mesh `06000F2A`; es wäre falsch, dies ohne Kenntnis der Projektion wie ein gewöhnliches Gebäude zu zeichnen. Typ `6 Weenie` kann `.wc`-Referenzen tragen (`70044502`); der untersuchte `0x47`-Pfad liefert dazu kein statisches Mesh, was keinen Ausschluss von Sichtbarkeit im Spiel beweist.

## 5. Reichweite der Messung

Gelesen wurden alle `0x802r`-Landblockrecords der acht installierten Cell-Archive (51.021 Records, 3.344.205 Entitätszeilen, keine Lesefehler; Region 15 hat keine der gesuchten Records). 233.202 heutige Objektzeilen, 1.385.493 am Namensfilter, 801.599 an Typ/Endung/Position, 923.909 am Block-Dungeon und 2 weitere am Kettenfilter. 107.638 separate Zellen mit von null verschiedener Mesh-DID sind **keine** dieser Entitätszeilen. Mehrere Platzierungen können dieselbe Mesh-DID verwenden. Die Rechnung vermischt auch keine Terrain-Wasserflächen aus `0x8051` mit Objektplatzierungen.

Die [Regionalsummen und Mesh-Gruppen](Typen-und-Zahlen.md) unterscheiden zwei Rechnungen:

- **Gegenprobe ohne echte Objektregel:** gültiger erscheinender erster Draw-Header plus Basis-Farb-/Wassershader für jede platzierte Entität im Außenblock. Das ist absichtlich zu breit; insbesondere treten Light, Decal, Spawn-/Pfadmarker und `Render_Draw=0` darin auf.
- **Zusätzliche Oberflächenkandidaten nach der belegten Strukturprüfung:** **1.283.531 Platzierungen, 14.940 verschiedene Mesh-DIDs.** Bedingungen: Position und Typ `7 Physics` im Außenblock, erster `Draw 1`-Header mit Farb- oder Wassersignatur, keine direkt gelesene ausschließende Render-Property. In der Außenwelt griff mindestens eine der drei direkt gelesenen Eigenschaften bei 93.548 positionierten `Physics`-Zeilen (einschließlich Zeilen, die schon aus anderen Gründen keine Kandidaten wären). Die Messung validiert im Weltlauf Slotlängen, Indexpuffergrenzen und den ersten Draw-Header; die vollständige Dreiecksprüfung gilt nur für die 203 untersuchten Mesh-DIDs. Namensgruppen Mauerwerk (115.936), Vegetation (344) und `fx_` (26.171) sind **Auswertungsgruppen**, keine Client-Klassen. `Wasser (Shader)` (2.270) basiert auf Wasserparametern im Basisshader und ist keine vollständige Wasserzählung. 1.138.810 bleiben „Andere/unbestimmt“. Effekte verbleiben in der Kandidatenstatistik gesondert; sie sind keine Zusage, sie als feste Geometrie hinzuzunehmen.

| Region | Zusätzliche platzierte Meshes mit positivem Wasseroberflächen-Monitor und erstem `Draw 1` |
|---|---:|
| 1 | 398 |
| 2 | 656 |
| 3 | 409 |
| 4 | 333 |
| 5 | 69 |
| 6 | 16 |
| 14 | 50 |
| 15 | 0 |
| **Gesamt** | **1.931 Platzierungen, 30 verschiedene Mesh-DIDs** |

Diese zweite Wassermessung aus [wasser-monitore.json](wasser-monitore.json) nutzt die Property-Referenzen. Sie findet den Bree-Typ mit Basisshader `2B0000A9`, der ohne Appearance-Auswertung nicht als Wasser erkannt wird. Sie enthält aber auch Meshes mit gewöhnlichem Material neben einem Wassermonitor: **Überlappende Evidenzmengen, nicht addieren.** Eine definitive Zahl neu zu zeichnender Objekte einschließlich aller Wasser-, Effekt-, Varianten- und unverständlichen Meshfälle lässt sich aus dieser Lesung nicht ableiten. Die Kandidatenzählung ist exakt für die genannten Messbedingungen.

## Reproduktion

Aus dem Atlas-Arbeitsbaum, jeweils mit `python3 -B`: [`inventar.py`](inventar.py) für Weltzählung und lokale Rohstichprobe, `inventar.py 1 180 54` für den zusätzlichen Region-1-Torblock, [`belege.py`](belege.py) mit `1:120,120 2:71,98 2:71,96 2:70,98 1:180,54` für die volle Mesh-Stichprobe, [`wasser-zaehlen.py`](wasser-zaehlen.py) für den unabhängigen Wasser-Monitorlauf und [`tabellen.py`](tabellen.py) mit `1:120,120 2:71,98 2:71,96 1:180,54` für die Tabellen. Die Prüfskripte importieren Leser und Klassifikation, rufen keinen Build auf und schreiben ausschließlich Diagnoseergebnisse neben den Bericht.

`git status --short` vor und nach der Untersuchung zeigte dieselben 11 geänderten und 6 unversionierten Pfade. Kein Serverlauf und kein Zugriff auf die genannten Ports.

## Grenzen des Verfahrens

Die Stichprobe ist eine DAT-Auswertung. Ein validierter Mesh-Draw belegt gespeicherte Geometrie, keine konkrete Aufnahme eines Live-Draws und keine Freigabe sämtlicher Entity-Arten für die Weltkarte. Bei Varianten, Ersetzungslisten, inspizierten Hilfs-/Effektpfaden und Innenräumen gilt jeweils die nachweisbare Aussage für den konkreten Record. Fehlgeschlagene Dekodierung allein beweist weder unsichtbar noch hilfsweise.
*** End Patch
