# Ferne Auen: Warum 4.623 Platzierungen in exportierten Blöcken fehlen

Stand 13.12.2026. **Rein lesende DAT-Untersuchung.** Kein Build, kein Export,
kein Server, kein Browser, kein Commit. Arbeitsbaum
`/Users/adrian/Developer/Lotro/lotro-log-book-weltkarte`, Zweig
`experiment/weltkarte`, HEAD `e769199`.

## 0. Zwei Pools – und welche Zahl zu welchem gehört

Die Ausgangszahl **4.911 fehlend, davon 4.623 in Blöcken mit Objektdatei**
lässt sich nur gegen den **Klassenkandidaten** reproduzieren, nicht gegen den
heute ausgelieferten Ordner `welt`.

| Pool | Ordner | Format | Meshes | Ferne-Auen-Dateien | Platzierungen | fehlend | davon in Dateiblöcken | in dateilosen Blöcken |
|---|---|---|---:|---:|---:|---:|---:|---:|
| ausgeliefert (Flag-Pool) | `~/.cache/llb-weltkarte-3d/welt` | 10 | 4.194 | 57 / 232 | 1.093 | 7.432 | **5.665** | 1.767 |
| Klassenkandidat (8843) | `~/.cache/llb-weltkarte-3d/welt-regel` | 10 | 8.900 | 108 / 232 | 3.614 | **4.911** | **4.623** | 288 |

`welt/objekte/index.json` nennt als Quelle `objekte-flag-20261213`,
`welt-regel/objekte/index.json` `objekte-regel-20261213`. Der ausgelieferte
Ordner ist damit der Flag-Pool mit Mauerwerk nur als einzeln belegte Meshes;
der Klassenlauf schaltet Mauerwerk und Gebäudeteile als Gruppe frei. **Die
Frage nach den 4.623 wird deshalb am Klassenkandidaten beantwortet**; der
ausgelieferte Stand steht in Abschnitt 8 zum Vergleich.

Gezählt wird die Spielgebiets-ID `1879442885` (Yondershire / Ferne Auen,
`geoAreas.xml:628`), Region 1, 232 Oberweltblöcke aus `landblocks.xml`
(z. B. `:6987–6998`). Nenner sind **8.525** Client-Platzierungen: Typ `7
Physics`, Name auf `.entity`, Position vorhanden, Block ohne `Dungeon_DID`.

## 1. Verfahren

1. Jeden der 232 Blöcke aus `client_cell_1.dat` lesen
   (`build_objekte.py:293–319`), Dungeon-Blöcke ausschließen.
2. Für jede Platzierung Klasse und Gruppe des vorhandenen Klassifikators
   bestimmen (`build_objekte.py:218–271,661–676`) und die Rohflags aus
   Platzierung und Physikrecord lesen (`:483–537`).
3. Die Physikkette Physik → Setup → Rig → Mesh auflösen
   (`build_objekte.py:407–482`) und für jedes Mesh den ersten `Draw 1`-Kopf,
   den Materialshader auf Farb-/Wasserpass und die Dreieckszahl lesen
   (`:538–604`).
4. Je Block die Client-IIDs gegen die IIDs der vorhandenen Blockdatei
   `objekte/r1/<by>_<bx>.json` des jeweiligen Pools vergleichen. Die Mesh-DID
   im Pool wird über den Mesh-Index der Blockzeile gegen die Client-Kette
   geprüft.
5. Jede fehlende IID genau einer Ursache zuordnen: Ausschlussflag,
   Freigabegrenze, fehlendes Mesh, Abgleichfehler.

Ergebnisdateien neben diesem Bericht:

| Datei | Inhalt |
|---|---|
| `untersuche.py` | das vollständige, nur lesende Prüfskript (ein DAT-Durchlauf) |
| `befund.json` | Maschinenbefund beider Pools mit allen 4.623 Zeilen |
| `fehlende-iids.tsv` | alle 4.623 fehlenden IIDs mit Block, Name, Flags, Mesh-DID und Grund |
| `bloecke.tsv` | je Block Fehlzahl, Flags, Farbpass und die häufigsten Namen |

Reproduktion: `python3 -B untersuche.py` (schreibt nur in diesen Ordner).
`git status --short` war vorher und nachher derselbe Stand (11 geänderte,
6 unversionierte Pfade); im Repo wurde nichts angefasst.

## 2. Was die 4.623 sind: Klasse und Gruppe

**Alle 4.623 gehören nach dem vorhandenen Namensklassifikator zur Klasse
`Sonstiges`.** Kein Gebäude, kein Baum, keine Pflanze, keine Tür, keine
Requisite. Die Berichtsgruppen (`surface_group`) verteilen sie so:

| Gruppe | Anzahl |
|---|---:|
| Sonstiges | 4.512 |
| Mauerwerk (nur Namensindiz, nicht freigegeben) | 22 |
| Effekt (`fx_`) | 85 |
| Gebäudeteil (nur Namensindiz) | 4 |
| **Summe** | **4.623** |

Das ist genau die „ungeklärte Restklasse“, die der Klassenlauf bewusst
draußen lässt: `build_objekte.py:1370–1377` gibt `bestand` (alles außer
`Sonstiges`), `wasser` (Wasserbeleg) und `belegt` (die 42 Meshes in
`PROVEN_SURFACE`); der Rest wird `ungeklärt` und mit `export_class = None`
übersprungen (`:1395–1396`). Im Klassenlauf kam zusätzlich die
Gruppenfreigabe für Mauerwerk und Gebäudeteile hinzu
(`objekte-regel-20261213`); der zitierte Gate-Text ist der heutige
Repo-Stand, seine Restgrenze ist aber dieselbe. Die 4.623 sind also **keine
neue Fehlerklasse, sondern der verbliebene Rest dieser Grenze**.

## 3. Ursachenzuordnung (a–d)

Jede fehlende IID bekommt genau eine Hauptursache. Die vier vom Auftrag
genannten Kategorien werden dabei getrennt gehalten:

| Ursache | Anzahl | Beleg |
|---|---:|---|
| **(a) Ausschlussflag** | **50** | 45 × `Physik Render_Draw=0`, 5 × `Physik Render_IsDepthCarvingMask=1` |
| **(b) nicht freigegeben (Sichtungsgrenze)** | **4.573** | kein Flag; Mesh vorhanden; Klasse/Gruppe `ungeklärt` |
| **(c) Mesh/DID fehlt** | **0** | 0 Platzierungen ohne Mesh, 0 Mesh-Records fehlen im DAT |
| **(d) Abgleichfehler** | **0** | 3.614 von 3.614 Pool-Zeilen mit gleicher Mesh-DID; 0 doppelte IIDs; 0 Pool-IIDs ohne Client-Zeile |
| **Summe** | **4.623** | |

Wichtig zur Lesart von (c): **4.396 der 4.573** nicht freigegebenen
Platzierungen verwenden ein Mesh, das **gar nicht im Pool** ist. Das ist aber
kein fehlendes Asset – alle 4.623 lösen eine Mesh-DID auf, und **kein
einziger Mesh-Record fehlt** in `client_mesh*.dat*`. Das Mesh kam nur nie in
den Pool, weil seine Platzierung als `ungeklärt` galt. Die übrigen **177**
teilen ein Mesh, das an anderer Stelle sehr wohl exportiert wurde; auch sie
sind platzierungsbezogen ausgeschlossen, kein Abgleichfehler.

Gegenprobe Abgleich: für alle 3.614 Pool-Zeilen des Klassenlaufs wurde die
Client-Kette erneut aufgelöst – **3.614 / 3.614 Mesh-DIDs stimmen überein**,
**0 Duplikate** unter den Pool-IIDs, **0 Pool-IIDs ohne Client-Zeile**. Die
IID-Schreibweise (hex, Großbuchstaben) ist zwischen Client und Pool
einheitlich; ein Umrechnungs- oder LOD-Fehler ist nicht belegbar.

## 4. Verteilung über die Blöcke

**87 der 108 Blöcke mit Objektdatei** haben fehlende IIDs (21 Blöcke sind
vollständig exportiert). Die 4.623 verteilen sich nicht gleichmäßig; die
größten Blöcke:

| Block-ID | X | Y | fehlend | mit Flag | davon Farbpass | häufigste fehlende Namen |
|---|---:|---:|---:|---:|---:|---|
| `80215179` | 81 | 121 | 375 | 2 | 375 | `st_fl_spinach_row` 84, `st_fl_carrot_row` 60, `st_fl_onion_row` 45 |
| `8021507B` | 80 | 123 | 308 | 1 | 308 | `st_fl_carrot_row` 48, `st_fl_onion_row` 45, `st_fl_spinach_row` 36 |
| `80215A80` | 90 | 128 | 283 | 0 | 283 | `st_sh_frill_killer_4x12x2_end` 47, `st_fl_log_long` 34, `st_mdr_orc_barrier_barrel` 30 |
| `80215579` | 85 | 121 | 275 | 0 | 275 | `sc_dale_blueeyes_sm` 37, `st_hu_garden_bed_terraced_round_large` 24 |
| `80214883` | 72 | 131 | 225 | 0 | 225 | `st_sh_frill_killer_4x12x2_end` 81, `…_start` 31 |
| `80214F7A` | 79 | 122 | 208 | 0 | 208 | `st_fl_pumpkin_group_b` 16, `st_fl_carrot_row` 15 |
| `80215079` | 80 | 121 | 207 | 0 | 207 | `sc_dale_yellow_daffodils_sm` 19, Frill-Füller 13 |
| `80215080` | 80 | 128 | 207 | 0 | 199 | `st_fl_log_long` 27, `st_fl_tent_small` 26 |
| `80215578` | 85 | 120 | 155 | 0 | 155 | `sc_dale_blueeyes_sm` 21, Gartenbeet 18 |
| `8021517A` | 81 | 122 | 149 | 0 | 149 | Frill-Füller 18, `sc_dale_yellow_daffodils_sm` 14 |
| `80214B79` | 75 | 121 | 147 | 0 | 147 | `st_sh_frill_killer_4x12x2_end` 68 |
| `8021557A` | 85 | 122 | 144 | 4 | 144 | `sc_dale_blueeyes_sm` 26 |
| `80215782` | 87 | 130 | 134 | 0 | 134 | Frill-Füller 33, `st_dl_fur_mound_small` 17 |
| `80214F7B` | 79 | 123 | 108 | 0 | 108 | Frill-Füller 14, `st_fl_fp_highhay` 11 |
| `80215379` | 83 | 121 | 106 | 0 | 106 | Frill-Füller 14, `st_fl_pumpkin_group_a/b` je 9 |
| `80215580` | 85 | 128 | 106 | 0 | 106 | `sc_dale_blue_daffodils_sm` 17, `…_red_eyes_sm` 15 |
| `8021507E` | 80 | 126 | 86 | 1 | 86 | `sc_dale_red_daffodils_sm` 18, `fx_chimneysmoke` 11 |
| `8021507F` | 80 | 127 | 77 | 0 | 75 | `st_fl_log_long` 10, Frill-Füller 8 |
| `8021597B` | 89 | 123 | 74 | 0 | 74 | `sc_gn_rock_b` 17, Frill-Füller 17, `st_deer_corpse` 15 |
| `80215478` | 84 | 120 | 73 | 1 | 73 | Frill-Füller 8, Gartenbeet 7 |

Die vollständige Liste aller 87 Blöcke steht in `bloecke.tsv`; jede einzelne
fehlende IID mit Block, Name, Physik-DID, Mesh-DID, Dreiecken, Draw-Art,
Farb-/Wasserpass und Grund in `fehlende-iids.tsv`.

## 5. Namensfamilien in den 4.623

Die 4.623 sind keine einheitliche Menge. Nach Namen (nur beschreibend, keine
Freigabeentscheidung) verteilen sie sich so:

| Familie | Anzahl | mit Flag | Meshes | Dreiecke min–max | mit Farb-/Wasserpass | Beispiel (IID · Block · Mesh) |
|---|---:|---:|---:|---:|---:|---|
| Geländenaht-Füller (`st_sh_frill_killer_*`) | **1.467** | 0 | 14 | 20–20 | 1.467 | `011487B000000053` · 72,123 · `06007323` |
| Sonstige `st_`-Requisiten | **1.326** | 3 | 137 | 8–15.552 | 1.316 | `0114D7B00000008B` Laterne · 77,123 · `06001179` |
| Feldfrucht/Garten (`st_fl_*_row`, Beete, Kürbisse) | **994** | 0 | 29 | 132–3.268 | 994 | `0114F7A000000073` Karottenreihe · 79,122 · `0600B3FB` |
| Blumen (`sc_dale_*`) | **350** | 0 | 10 | 16–80 | 350 | `0115478000000049` · 84,120 · `0600A8F2` |
| NPC-Modelle (`npc_hobbit_*`) | **222** | 0 | 1 | 1–1 | 222 | `0114F79000000076` · 79,121 · `0600C2C1` |
| Sonstiges `sc_` (Felsen, Wasserfälle, Stromschnellen) | **130** | 0 | 19 | 1–2.375 | 130 | `0114F7D000000077` Felsen · 79,125 · `06006222` |
| Effekt (`fx_*`) | **82** | 0 | 1 | 1–1 | 82 | `0114F7D000000073` Schornsteinrauch · 79,125 · `06000027` |
| Helfer/Trigger/Volumen/Icon | **49** | 45 | 6 | 1–112 | 49 | `011557A00000013D` Sperrplattform · 85,122 · `0600131E` |
| `stf_`-Ausnahmen (Treppe, Tiefenmasken-Türen) | **3** | 2 | 2 | 18–460 | 3 | `0114D7B000000089` Treppe · 77,123 · `0600D033` |
| **Summe** | **4.623** | **50** | | | **4.613** | |

Die drei `fx_st_sh_icon_entrance_basic` zählen in der Gruppentabelle zu
`Effekt` (85), stehen in der Familientabelle aber bei den Helfern/Icon (49),
weil ihr Name mit `fx_` beginnt und sie zugleich Icon-Marker sind.

Der größte Einzelposten ist damit **kein Bauwerk, sondern
Geländenaht-Füllgeometrie**: 1.467 Platzierungen, 14 Meshes, alle 20 Dreiecke,
**keine Albedo-Surface-Gruppe**, weiße Vertexfarben. Der Name
`frill_killer` bezeichnet das Ausblenden von Geländenähten; es ist gezeichnete
Hilfsgeometrie ohne eigene Textur, kein eigenständiges Landschaftsobjekt.

## 6. Zeichnet der Client diese Entities? Sechs Beispiele

Positiv gilt hier dieselbe Evidenz wie im Bericht
`entity-klassen/Bericht.md` §4: gültige `Draw 1`-Gruppe mit Dreiecken **und**
ein Farb- oder Wasser-Sampler im Materialshader. Ausschlussflag und
Ein-Triangle-Billboard sind getrennt zu bewerten.

| Beispiel | IID · Block | Mesh | Dreiecke | Flags | Befund |
|---|---|---|---:|---|---|
| `fx_st_sh_icon_entrance_basic` (Icon/Eingang) | `011507E0000000C2` · 80,126 | `06000001` | 1 | – | **Billboard-Marker**, 1 Dreieck, kein Bauwerk |
| `sc_impassable_platform_10x2x20` | `011557A00000013D` · 85,122 | `0600131E` | 12 | `Render_Draw=0` | **unsichtbare Kollision**, nicht gezeichnet |
| `sc_wall_invisible_5x10x2` | `0115E7B00000000B` · 94,123 | `060010CD` | 12 | `Render_Draw=0` | **unsichtbare Wand**, nicht gezeichnet |
| `ls_shared_phasing_invisible` | `011487B000000051` · 72,123 | `06000909` | 112 | – | **Phasing-/Licht-Hilfe**, nutzt das Licht-Proxy-Mesh, keine Landschaft |
| `st_sh_frill_killer_4x12x2_end` | `011487B000000053` · 72,123 | `06007323` | 20 | – | **Geländenaht-Füller**, gezeichnet, aber ohne Albedo und ohne eigene Form |
| `npc_hobbit_male_nocombat` | `0114F79000000076` · 79,121 | `0600C2C1` | 1 | – | **NPC-Billboard**, 1 Dreieck, keine statische Landschaft |
| `st_fl_carrot_row` | `0114F7A000000073` · 79,122 | `0600B3FB` | 684 | – | **sichtbare Feldfrucht**, Albedo mit Alpha 0,48 |
| `sc_sh_waterfall_30m_wide_inner` | `0114D7D00000003E` · 77,125 | `060010AE` | 264 | – | **sichtbarer Wasserfall**, Albedo 256×1024 |

Alle acht Beispiele lösen ein Mesh mit `Draw 1` und Farbpass auf. Der
Unterschied liegt nicht im Mesh-Record, sondern in der Funktion: zwei der
Beispiele sind durch `Render_Draw=0` abgeschaltet, drei sind
Ein-Dreieck-Billboards (Icon, NPC, Rauch), eine ist eine Licht-/Phasing-Hilfe, eine ist
Geländenaht-Füllgeometrie. Nur Karottenreihe und Wasserfall sind gewöhnliche
sichtbare Landschaftsgeometrie.

## 7. Wie viele der 4.623 sind überhaupt sichtbare Geometrie?

| Stufe | Anzahl | Anteil |
|---|---:|---:|
| Client-Platzierungen in exportierten Blöcken, fehlend | **4.623** | 100 % |
| davon mit aufgelöstem Mesh und `Draw 1` + Farb-/Wasserpass | 4.613 | 99,8 % |
| davon ohne Ausschlussflag (zeichnungsfähig) | **4.573** | 98,9 % |
| davon gewöhnliche statische Landschaft (ohne Füller, NPC, Effekt, Icon, Helfer) | **2.798** | **60,5 %** |
| nicht gewöhnliche Landschaft (Helfer, Marker, Billboards, Füller, Effekte) | 1.825 | 39,5 % |

Die 2.798 gewöhnlichen statischen Kandidaten sind: 1.323 `st_`-Requisiten
(Laternen, Balken, Zelte, Fässer, Schlafsäcke, Tierkadaver, Zäune),
994 Feldfrüchte/Gartenbeete, 350 Blumen, 130 Felsen/Wasserfälle/Stromschnellen
und eine Treppe. Die 1.825 nicht-gewöhnlichen sind 1.467 Geländenaht-Füller,
222 NPC-Billboards, 82 Rauch-Effekte, 49 Helfer/Trigger/Volumen/Icons und
5 Tiefenmasken.

Damit ist die belegte Antwort auf die Ausgangsfrage:

- **Kein einziger der 4.623 scheitert an einem fehlenden Mesh oder an einem
  Abgleichfehler.** Alle lösen eine Mesh-DID auf; 0 Records fehlen; 3.614 von
  3.614 exportierten Zeilen stimmen in der Mesh-DID.
- **50 sind durch gespeicherte Flags ausgeschlossen** (Kollision, Okklusion,
  Tiefenmaske) – das ist die einzige harte Ausschlussgruppe.
- **4.573 fallen allein unter die Sichtungsgrenze** der „ungeklärten
  Restklasse“. Innerhalb dieser Gruppe sind 4.396 Mesh-DIDs nie in den Pool
  gekommen und 177 teilen ein gepooltes Mesh; in beiden Fällen entscheidet die
  Platzierung, nicht das Asset.
- **Mindestens 2.798 (60,5 %) sind gewöhnliche sichtbare
  Landschaftsgeometrie**; weitere 1.467 sind gezeichnete Geländenaht-Füller.
  NPC-, Rauch- und Icon-Billboards sowie Kollisionsvolumen gehören nicht in
  einen statischen Landschaftskatalog.

## 8. Vergleich mit dem heute ausgelieferten Stand

Gegen `welt` (Flag-Pool) fehlen in denselben Dateiblöcken **5.665** IIDs,
1.042 mehr als im Klassenlauf. Diese 1.042 sind Mauerwerk und Gebäudeteile,
die der Klassenlauf zusätzlich freigibt. Dazu kommen 1.479 IIDs in den 51
Blöcken, die nur der Klassenlauf mit einer Datei versieht (1.767 dateilose
Client-Objekte im Flag-Pool gegenüber 288 im Klassenlauf). Die
Ursachenstruktur ist dieselbe: Flag, Sichtungsgrenze, kein Asset- oder
Abgleichfehler.

| Ursache | `welt` (ausgeliefert) | `welt-regel` (Klassenlauf) |
|---|---:|---:|
| (a) Ausschlussflag | 41 | 50 |
| (b) Sichtungsgrenze | 5.509 + 115 = 5.624 | 4.396 + 177 = 4.573 |
| (c) Mesh/DID fehlt | 0 | 0 |
| (d) Abgleichfehler | 0 | 0 |
| fehlend in Dateiblöcken | 5.665 | 4.623 |

Die 115 im ausgelieferten Stand sind dieselbe Gruppe wie die 177 des
Klassenlaufs: Platzierungen, deren Mesh an anderer Stelle im Pool steht, die
aber selbst nicht freigegeben wurden.

Der Unterschied zwischen beiden Pools ist die Freigabe von Mauerwerk und
Gebäudeteilen, nicht die Datenlage.

## 9. Nächster belegbarer Schritt

Kein Fix, kein Export – nur der Vorschlag, was als Nächstes beweisbar wäre:

1. **Pro Mesh statt pro Name entscheiden.** Für die 4.396 nicht gepoolten
   Meshes eine Positivliste bauen: `Draw 1`-Gruppe tatsächlich dekodieren
   (nicht nur den Kopf), Farb-/Wasser-Sampler, Albedo- oder Vertexfarben,
   Dreieckszahl. Die 2.798 gewöhnlichen Kandidaten davon trennen.
2. **Nicht-Landschaft ausschließen, aber begründet:** Ein-Dreieck-Billboards
   (`0600C2C1` NPC, `06000027` Rauch, `06000001` Icon), Licht-Proxy
   (`06000909`), Geländenaht-Füller ohne Albedo (`06007323`-Familie) und die
   flag-belegten Kollisions-/Tiefenmasken bleiben draußen. Das ist keine
   Namensregel, sondern eine Mesh-Eigenschaft.
3. **Last messen, bevor geschaltet wird.** Der Klassenlauf kostet bereits
   514 MiB Textur-Arrays und 2,9× Dreiecke an Orthanc; die 2.798 zusätzlichen
   Objekte sind überwiegend klein (Median 582 Dreiecke bei `st_`, 16 bei
   Blumen), aber die Textursätze sind der Engpass. Messung an denselben vier
   Abnahmekameras.
4. **Feldfrüchte und Blumen als Vegetation prüfen.** Sie sind heute nur
   deshalb `Sonstiges`, weil der Namensklassifikator ihre Stämme nicht kennt;
   über Mesh und Albedo sind sie sichtbare Pflanzen. Das wäre eine
   Klassenentscheidung, keine Datenkorrektur.

## 10. Grenzen

- Die Prüfung liest DAT-Records; sie belegt gespeicherte Geometrie und einen
  gespeicherten `Draw 1`-Kopf mit Farbpass, **keinen Live-Frame**. „Sichtbar“
  heißt hier: auflösbares Mesh, Dreiecke > 0, Farb-/Wasser-Sampler, kein
  gespeichertes Ausschlussflag – dieselbe Grenze wie im Bericht
  `entity-klassen/Bericht.md` §5.
- „Gewöhnliche statische Landschaft“ ist eine Abgrenzung nach Mesh-Eigenschaft
  und Funktion (Billboard, Licht-Proxy, Füller), keine Client-Klasse.
- Die 288 Platzierungen der 52 weiterhin dateilosen Blöcke sind nicht Teil
  dieser 4.623; sie stehen in `export-regel/ferne-auen-luecke.tsv` (21 mit
  Ausschlussflag).
- Der Auftrag nannte als Vergleichsort `welt`; die Zahl 4.623 gehört aber zum
  Klassenkandidaten `welt-regel`. Beide wurden gerechnet und in Abschnitt 8
  gegenübergestellt. Es wurde nichts umgeschaltet.
