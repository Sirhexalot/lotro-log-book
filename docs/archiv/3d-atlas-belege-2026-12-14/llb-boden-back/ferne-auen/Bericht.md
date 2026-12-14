# Ferne Auen: die Restklasse je Mesh entschieden

Stand 14.12.2026, Arbeitsbaum `experiment/weltkarte`. **Nichts committet, nichts
gepusht.** Der ausgelieferte Stand auf 8840 und sein Datenordner
`~/.cache/llb-welt-neu-normalen` wurden **nicht angefasst**; alle Messungen liefen
auf eigenen Kopien und eigenen Ports (8845 neu, 8846/8849 Basis), beide mit
demselben Viewerstand (siehe §6).

## 0. Auftrag, Ausgangslage und die eine Abweichung in den Zahlen

Der Auftrag nennt 4.911 offene IIDs, davon 4.806 „Sonstiges“ und 85 Effekte.
Diese Zahlen gehören zum **Klassenlauf** (3.614 ausgelieferte Platzierungen).
Die Basis dieses Auftrags ist der ausgelieferte Flag-Pool mit **1.093**
Platzierungen in Ferne Auen; gegen ihn fehlen **7.432** Platzierungen. Nach
Abzug der beiden Gruppen, die der Klassenlauf schon freigibt (Mauerwerk 1.683,
Gebäudeteil 869), bleiben **4.880** übrig: 4.795 in der Restgruppe und 85
Effekte. Das ist die Menge, um die es hier geht — die 4.806 des Auftrags sind
dieselbe Menge, nur gegen den Klassenlauf gezählt und mit 31 Platzierungen
Differenz aus dessen eigener Gruppenfreigabe. Alle Zahlen unten sind aus den
Daten gerechnet, nicht aus dem Auftrag übernommen.

| Größe | Wert | Quelle |
|---|---:|---|
| Client-Platzierungen im Gebiet (Typ 7, `.entity`, Position) | 8.525 | DAT, 232 Oberweltblöcke |
| davon in der Basis ausgeliefert | 1.093 | `welt-neu-normalen/objekte/r1` |
| fehlend gegen die Basis | **7.432** | IID-Vergleich je Block |
| davon Mauerwerk / Gebäudeteil / Sonstiges / Effekt | 1.683 / 869 / 4.795 / 85 | Gruppen des Klassifikators |
| betroffene Meshes | **350** | je Mesh-DID gruppiert |
| keine Auflösung, kein fehlendes Mesh, kein Abgleichfehler | 0 | Kette Physik → Mesh geprüft |

## 1. Verfahren

1. **Inventur** (`inventur_meshes.py`, rein lesend): 232 Blöcke aus
   `client_cell_1.dat`, je Platzierung Klasse, Gruppe, Familie, Rohflags,
   Physik- und Mesh-DID, erste `Draw 1`-Gruppe, Dreiecke, Farb-/Wasser-Sampler
   und **Albedo-Textur** (Surface-Gruppe 0 plus vorhandener Texturrecord).
   Ausgabe `inventur.json`, `meshes.tsv` (350 Zeilen), `platzierungen.tsv`
   (7.432 Zeilen).
2. **Entscheidung je Mesh** nach derselben Flag-Regel wie bisher, aber mit
   Mesh-Beleg statt Gruppenfreigabe (`freigabe.json`).
3. **Export** mit `build_objekte.py --alle-regionen --freigabe freigabe.json`
   in `~/.cache/llb-rest/objekte`, Packen mit `build_welt.py --nur-objekte` in
   eine `cp -cR`-Kopie der Basis (`~/.cache/llb-rest/welt`), eigener Port 8845.
4. **Abnahme** gepaart: Basis auf 8846 (Kopie der Basis, gleicher Viewerstand)
   gegen 8845, je Ort ein frischer Browser, wechselnde Reihenfolge, je Abstand
   alle Warteschlangen leer, Zählwerte 4 s stabil, dann 5 s stehende Kamera.

## 2. Inventur: was die 4.795 „Sonstiges“ wirklich sind

Die 350 Meshes sind keine einheitliche Menge. Nach Funktion (Familie; die
Familie beschreibt, sie entscheidet nicht):

| Familie | Platzierungen | Meshes | Dreiecke je Mesh | Textur | Befund |
|---|---:|---:|---|---|---|
| Geländenaht-Füller (`st_sh_frill_killer_*`) | 1.652 | 15 | 20 | **nein** | gezeichnete Hilfsgeometrie, blendet Geländenähte aus; keine Albedo, keine eigene Form |
| Sonstige `st_`-Requisiten (Zäune, Laternen, Balken, Zelte, Fässer, Mauern, Ruinenteile) | 3.767 | 264 | 8–15.552 | überwiegend ja | gewöhnliche sichtbare Requisiten, Mauerwerk und Bauteile; enthält die 27 unsichtbaren Sperrwände |
| Feldfrucht/Garten (`st_fl_*_row`, Beete, Kürbisse) | 995 | 30 | 132–3.268 | ja | sichtbare Pflanzenreihen mit Alpha-Cutout |
| Blumen (`sc_dale_*`) | 350 | 10 | 16–80 | ja | Kreuzquads mit Alpha-Cutout |
| Fels/Wasser (`sc_ro_rock*`, `sc_al_rock*`, Wasserfälle) | 290 | 20 | 1–2.375 | ja | Landschaftsgeometrie; ein Ein-Dreieck-Spritzer bleibt draußen |
| NPC-Modell (`npc_hobbit_male_nocombat`) | 222 | 1 | **1** | ja | Billboard, kein Bauwerk |
| Effekt (`fx_chimneysmoke`) | 83 | 1 | **1** | ja | Rauch-Billboard |
| Helfer/Trigger/Volumen/Icon | 72 | 8 | 8–112 | teils | `Render_Draw=0`, Tiefenmaske oder Volumen |
| Treppe (`stf_…`) | 1 | 1 | 460 | ja | sichtbare Treppe, ausgeliefert |
| **Summe** | **7.432** | **350** | | | |
| ohne belegbare Funktion (`st_fest_u5_envelope`, 8 Dreiecke) | 3 | 1 | 8 | ja | **unklar** |

Die 30 größten Meshes nach Platzierungen (nur Ferne Auen; „Textur“ = Albedo
vorhanden, „ausgeschl.“ = Platzierungen mit gespeichertem Ausschlussflag):

| Mesh | Name | Gruppe | Dreiecke | Platz. | Textur | ausgeschl. | zeichenbar |
|---|---|---|---:|---:|---|---:|---:|
| `0600732C` | st_sh_frill_killer_4x12x2_start | Sonstiges | 20 | 482 | nein | 0 | 482 |
| `06007323` | st_sh_frill_killer_4x12x2_end | Sonstiges | 20 | 424 | nein | 0 | 424 |
| `0600732D` | st_sh_frill_killer_6x12x2_dn_05 | Sonstiges | 20 | 223 | nein | 0 | 223 |
| `0600C2C1` | npc_hobbit_male_nocombat | Sonstiges | 1 | 222 | ja | 0 | 222 |
| `0600466F` | st_dl_fp_stone_wall_pillar | Mauerwerk | 1.066 | 219 | ja | 0 | 219 |
| `06004642` | st_dl_fp_stone_wall_short_flat | Mauerwerk | 271 | 214 | ja | 0 | 214 |
| `06004643` | st_dl_fp_stone_wall_short_pillar | Mauerwerk | 1.088 | 210 | ja | 0 | 210 |
| `06007337` | st_sh_frill_killer_6x12x2_up_05 | Sonstiges | 20 | 204 | nein | 0 | 204 |
| `06004A2F` | st_dl_fp_stone_wall | Mauerwerk | 1.010 | 153 | ja | 0 | 153 |
| `06000F7E` | st_hu_fl_fp_fence_wood_plank | Gebäudeteil | 384 | 146 | ja | 0 | 146 |
| `0600B3FD` | st_fl_spinach_row | Sonstiges | 720 | 141 | ja | 0 | 141 |
| `06004644` | st_dl_fp_stone_wall_short_up_05 | Mauerwerk | 906 | 128 | ja | 0 | 128 |
| `060011C1` | st_hu_garden_bed_terraced_round_large | Sonstiges | 132 | 123 | ja | 0 | 123 |
| `0600B3FB` | st_fl_carrot_row | Sonstiges | 684 | 123 | ja | 0 | 123 |
| `06007346` | st_sh_frill_killer_6x12x2_up_10 | Sonstiges | 20 | 115 | nein | 0 | 115 |
| `06006222` | sc_ro_rock_b_grey_light | Gebäudeteil | 2.110 | 114 | ja | 0 | 114 |
| `0600B401` | st_fl_onion_row | Sonstiges | 366 | 102 | ja | 0 | 102 |
| `06004645` | st_dl_fp_stone_wall_short_up_10 | Mauerwerk | 907 | 94 | ja | 0 | 94 |
| `0600B400` | st_fl_celery_row | Sonstiges | 1.224 | 91 | ja | 0 | 91 |
| `0600A8F2` | sc_dale_blueeyes_sm | Sonstiges | 16 | 89 | ja | 0 | 89 |
| `06007325` | st_sh_frill_killer_6x12x2_dn_10 | Sonstiges | 20 | 84 | nein | 0 | 84 |
| `06000027` | fx_chimneysmoke | Effekt | 1 | 83 | ja | 0 | 83 |
| `06001179` | st_fl_hb_lantern_freestanding | Sonstiges | 582 | 82 | ja | 0 | 82 |
| `060022B6` | st_ev_annuminas_pillar_large | Gebäudeteil | 196 | 82 | ja | 0 | 82 |
| `06000EC0` | st_fl_log_long | Sonstiges | 116 | 80 | ja | 0 | 80 |
| `06004639` | st_dl_fp_stone_wall_short_dn_05 | Mauerwerk | 898 | 74 | ja | 0 | 74 |
| `06004A92` | st_dl_fp_stone_wall_up_05 | Mauerwerk | 1.010 | 67 | ja | 0 | 67 |
| `0600A803` | sc_dale_blue_daffodils_sm | Sonstiges | 16 | 66 | ja | 0 | 66 |
| `060022C6` | st_ev_annuminas_wall_med_b | Mauerwerk | 196 | 61 | ja | 0 | 61 |
| `060022B1` | st_ev_annuminas_pillar_small | Gebäudeteil | 116 | 59 | ja | 0 | 59 |

**Kurzcharakteristik.** Die Restklasse besteht zu einem Drittel aus
Geländenaht-Füllern (Hilfsgeometrie ohne Textur), zu einem weiteren Drittel aus
gewöhnlichen Requisiten und Gartenbau, und zu knapp einem Drittel aus
Steinmauerwerk und Bauteilen. Pflanzentuffs, Zäune, Bodenplatten und
Effekt-Quads sind je einzeln belegt: Gartenreihen und Blumen sind
Pflanzengeometrie mit Alpha-Cutout, Zäune und Balken sind Requisiten,
Gartenbeete sind Bodenplatten, Rauch und NPC sind Ein-Dreieck-Billboards. Als
**unklar** steht genau ein Mesh: `st_fest_u5_envelope` (8 Dreiecke, 3
Platzierungen); seine Funktion ist aus den Daten nicht belegbar, es bleibt
draußen.

## 3. Entscheidung je Mesh

Die Regel ist dieselbe wie bisher, nur eine Ebene tiefer: **ein Mesh wird
ausgeliefert, wenn sein eigener Record gewöhnliche gezeichnete Landschaft
belegt** — lesbare `Draw 1`-Gruppe, Dreiecke > 0, aufgelöste Albedo-Textur und
auf keiner Platzierung ein gespeichertes Ausschlussflag. Effekte, NPC- und
Icon-Billboards, Füllgeometrie ohne Albedo und Helfer-/Kollisionsvolumen bleiben
draußen. Ein Mesh mit 0 Dreiecken fällt raus (kommt in dieser Menge nicht vor).

| Platzierungsgruppe | entschieden | draußen | Exportklasse der Entscheidung |
|---|---:|---:|---|
| Mauerwerk | 1.656 | 27 (unsichtbare Sperrwände `sc_wall_invisible_*`) | Mauerwerk |
| Gebäudeteil | 865 | 4 (`sc_impassable_platform`, Tiefenmasken) | Requisiten |
| Sonstiges (Requisiten, Garten, Fels, Wasser) | 2.852 | 1.943 (Füller 1.652, NPC 222, Billboard 27, Helfer 39, unklar 3) | Requisiten 1.508 / Pflanze 1.344 |
| Effekt | 0 | 85 | – |
| **Summe** | **5.373 von 7.432 (72,3 %)** | **2.059 (27,7 %)** | |
| Meshes | 323 von 350 | 27 | |

Nach Exportklasse, wie der Pool sie zählt: **Mauerwerk 1.656, Requisiten 2.373,
Pflanze 1.344**, zusammen 5.373.

Die Exportklasse ist nicht die Berichtsgruppe: das Paketformat kennt keine
Klasse „Gebäudeteil“ oder „Bauwerk“, und Klasse 3 („Sonstiges“) hat im Viewer
**keine Sichtbarkeitsebene**. Bauteile, Requisiten und Fels gehen deshalb als
**Requisiten**, Vegetation als **Pflanze**, Mauerwerk als **Mauerwerk** in den
Pool. Die Berichtsgruppen bleiben im Zensus erhalten
(`belegt|Mauerwerk`, `belegt|Gebäudeteil`, `belegt|Sonstiges`,
`belegt|Vegetation`).

Belegstellen: `freigabe.json` (je Mesh Klasse, Gruppe, Grund, Platzierungen in
Ferne Auen und global, Dreiecke), `inventur.json`, `meshes.tsv`. Der Code trägt
die Liste als `REST_FREIGABE` über `--freigabe` (leer ohne Datei, der Bau bleibt
ohne sie reproduzierbar).

## 4. Der neue Pool

Quelle `bericht.json` beider Pakete; „gezeichnet“ heißt freigegeben, nicht
Kandidat. Die Basis ist der ausgelieferte Flag-Pool, nicht der Klassenlauf.

| Kennzahl | Basis | neu | Faktor |
|---|---:|---:|---:|
| Platzierungen | 235.714 | **372.271** | 1,58 |
| Meshes | 4.194 | **4.516** | 1,08 |
| Texturen (Albedo-WebP) | 1.374 | **1.462** | 1,06 |
| Textur-WebP | 94,9 MiB | 100,6 MiB | 1,06 |
| Mesh-Binaries | 388 MiB | 400 MiB | 1,03 |
| Dreiecke (ganzes Gebiet, Nahstufe) | 231.688.777 | **385.675.956** | **1,66** |

Damit liegt die Freigabe **unter** beiden Grenzen des Auftrags
(>3× Dreiecke, >2× GPU). Der Zuwachs nach Exportklasse:

| Exportklasse | Platzierungen | Dreiecke |
|---|---:|---:|
| Requisiten (Bauwerk + Gebäudeteil + Sonstiges) | 34.989 → 142.395 | 147,3 Mio → 279,2 Mio |
| Pflanze (Vegetation) | 79.684 → 86.544 | 82,6 Mio → 87,0 Mio |
| Mauerwerk | 1.411 → 23.702 | 1,2 Mio → 18,9 Mio |
| Gebäude, Baum, Türen, Wasser, Sonstiges (Klasse 3) | unverändert | unverändert |

Nach Region (Platzierungen, gezeichnet):

| Region | Basis | neu | Gebäude | Baum | Pflanze | Requisiten | Mauerwerk | Wasser |
|---|---:|---:|---|---|---|---|---|---|
| 1 Eriador | 58.038 | 95.916 | 10.272 = | 16.113 = | 20.738 → 25.475 | 3.825 → 29.216 | 1.228 → 8.978 | 417 = |
| 2 Rhovanion | 55.409 | 93.764 | 9.944 = | 10.524 = | 22.644 → 23.490 | 5.815 → 35.624 | 178 → 7.878 | 883 = |
| 3 Rohan | 56.340 | 82.324 | 12.360 = | 6.342 = | 17.834 → 17.875 | 15.605 → 40.222 | 3 → 1.329 | 801 = |
| 4 Mordor | 39.617 | 60.020 | 8.906 = | 4.877 = | 13.094 → 13.742 | 8.142 → 24.868 | 2 → 3.031 | 519 = |
| 5 | 20.369 | 31.016 | 5.349 = | 5.364 = | 4.038 → 4.401 | 645 → 8.857 | 0 → 2.072 | 678 = |
| 6 | 1.684 | 2.385 | 644 = | 433 = | 251 → 355 | 152 → 733 | 0 → 16 | 100 = |
| 14 | 4.257 | 6.846 | 876 = | 1.216 = | 1.085 → 1.206 | 805 → 2.875 | 0 → 398 | 70 = |
| **Summe** | **235.714** | **372.271** | | | | | | |

Gebäude, Bäume, Türen und Wasser sind **unverändert** — die Entscheidung
berührt nur die Restklasse. Für Ferne Auen selbst:

| Ferne Auen | Basis | neu | Zuwachs |
|---|---:|---:|---:|
| Platzierungen | 1.093 | **6.466** | +5.373 |
| Gebäude / Baum / Türen / Wasser | 190 / 133 / 82 / 2 | gleich | 0 |
| Pflanze | 526 | 1.870 | +1.344 |
| Requisiten | 131 | 2.504 | +2.373 |
| Mauerwerk | 0 | 1.656 | +1.656 |

Das sind **5.373 von 8.525** Client-Platzierungen (63 %), vorher 1.093 (13 %).
Der Klassenlauf kam auf 3.614; der Unterschied ist die Vegetation und die
Requisiten, die er als Rest draußen ließ.

## 5. Abnahme an sechs Kameras

Gepaart, gleicher Viewerstand auf beiden Seiten, je Ort ein frischer Browser,
Reihenfolge je Ort wechselnd, 30 Runden ohne Abbruch und ohne unvollständige
Runde. „vorher“ = Basis, „nachher“ = neuer Pool; GPU = Objektspeicher des
Viewers (Texturen + Meshes), keine GPU-Zeit.

| Kamera | Abstand | Draws | Dreiecke | Objekt-GPU MiB | fps | p50 ms | p95 ms | Faktor Dr / Tri / GPU |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Ferne Auen · Dorf/Feld | 1,5 | 54 → 100 | 134.403 → 204.590 | 325,5 → 362,4 | 60 → 60 | 16,7 → 16,7 | 17,8 → 18,0 | 1,85 / 1,52 / 1,11 |
| Ferne Auen · Dorf/Feld | 3 | 60 → 92 | 116.187 → 162.012 | 331,1 → 366,6 | 60 → 60 | 16,7 → 16,7 | 17,9 → 17,7 | 1,53 / 1,39 / 1,11 |
| Ferne Auen · Dorf/Feld | 8 | 70 → 93 | 45.591 → 97.143 | 336,1 → 381,4 | 60 → 60 | 16,7 → 16,7 | 17,8 → 18,2 | 1,33 / 2,13 / 1,13 |
| Ferne Auen · Brücke | 1,5 | 231 → 272 | 401.972 → 489.677 | 359,1 → 398,7 | 60 → 54,2 | 16,7 → 16,7 | 17,7 → 33,3 | 1,18 / 1,22 / 1,11 |
| Ferne Auen · Brücke | 3 | 215 → 241 | 217.349 → 272.735 | 357,8 → 398,1 | 60 → 57,2 | 16,7 → 16,7 | 18,0 → 18,6 | 1,12 / 1,25 / 1,11 |
| Ferne Auen · Brücke | 8 | 219 → 258 | 166.350 → 259.315 | 362,4 → 407,0 | 60 → 47,6 | 16,7 → 16,7 | 17,8 → 34,6 | 1,18 / 1,56 / 1,12 |
| Ferne Auen · Lager/Ruine | 1,5 | 96 → 154 | 166.237 → 429.532 | 341,9 → 390,6 | 60 → 60 | 16,7 → 16,7 | 17,5 → 18,1 | 1,60 / 2,58 / 1,14 |
| Ferne Auen · Lager/Ruine | 3 | 99 → 147 | 143.944 → 317.802 | 342,6 → 391,4 | 60 → 60 | 16,7 → 16,7 | 18,1 → 17,7 | 1,48 / 2,21 / 1,14 |
| Ferne Auen · Lager/Ruine | 8 | 148 → 183 | 273.812 → 377.892 | 347,1 → 395,7 | 60 → 59,0 | 16,7 → 16,7 | 17,6 → 18,3 | 1,24 / 1,38 / 1,14 |
| Bree-Stadt | 1,5 | 250 → 283 | 1.337.817 → 1.686.464 | 342,3 → 378,3 | 50,0 → 42,5 | 16,7 → 16,8 | 33,4 → 33,7 | 1,13 / 1,26 / 1,11 |
| Bree-Stadt | 3 | 300 → 337 | 1.316.520 → 1.648.582 | 354,1 → 390,7 | 46,2 → 39,5 | 16,7 → 31,9 | 33,4 → 33,4 | 1,12 / 1,25 / 1,10 |
| Wald (Düsterwald) | 1,5 | 77 → 84 | 189.565 → 192.790 | 332,9 → 367,4 | 60 → 60 | 16,7 → 16,7 | 17,9 → 18,2 | 1,09 / 1,02 / 1,10 |
| Wald (Düsterwald) | 3 | 89 → 92 | 208.748 → 210.827 | 335,6 → 370,9 | 60 → 60 | 16,7 → 16,7 | 18,0 → 17,4 | 1,03 / 1,01 / 1,11 |
| Bree-Teich | 1,5 | 75 → 87 | 206.340 → 379.236 | 315,3 → 345,3 | 60 → 60 | 16,7 → 16,7 | 18,2 → 18,1 | 1,16 / 1,84 / 1,10 |
| Bree-Teich | 3 | 124 → 142 | 534.086 → 883.330 | 322,4 → 354,4 | 60 → 60 | 16,7 → 16,7 | 18,0 → 18,0 | 1,15 / 1,65 / 1,10 |

**Bewertung.** Kein Ort verliert Objekte: in Bree stehen 442 Gebäude und 1.144
Bäume vorher wie nachher, Pflanze +95/+114 und Requisiten +242/+258 — das sind
die neuen Felsen, Zäune und Props, die der Client in Bree ohnehin platziert.
Die Dreieckslast wächst je Kamera um 1,01× (Wald) bis 2,58× (Lager/Ruine 1,5);
der Objektspeicher um 1,10–1,14×. Beides bleibt unter den Grenzen (3×
Dreiecke, 2× GPU), die der Auftrag für den Pool setzt, und der Pool selbst liegt
mit 1,66× Dreiecken deutlich darunter. Bree-Stadt ist mit 39,5–50 fps schon
vorher der schwerste Ort und verliert rund 15 % fps bei +25 % Dreiecken; der
Wald bleibt unverändert.

**Zum Nachlesen: zwei Messtücke.** Der erste Paarlauf zeigte an der Brücke bei
8 einen Einbruch auf 47,6 fps und bei 1,5 auf 54,2. Eine Wiederholung mit 30 s
Beruhigungszeit statt 12 s (Paarung erneut vorher/nachher, gleiche Kamera)
ergab: Abstand 8 — **60 → 60**, p95 18,0/17,9; Abstand 1,5 — vorher **46,4**,
nachher **54,4**, p95 beide 33,4. Die Kamera liegt an der 60-Hz-Kante und
schwankt zwischen 30- und 60-Hz-Takt; der Einbruch war die Ladephase, kein
Rückschritt. Datei `abnahme-wdh.json`.

**Bewuchs.** Die Bodendecker-Schicht ist vom Objektpool unabhängig. Gemessen auf
beiden Ständen: Bree 6 Draws, 117.956 Dreiecke, 29.489 Instanzen — **identisch**;
in Ferne Auen 0 Draws auf beiden Seiten (für dieses Gebiet liegen keine
Bewuchsblöcke). Kein Einfluss, keine Regression.


### Bilder

| Ort | vorher | nachher |
|---|---|---|
| Dorf/Feld (79,122) | `bilder/fa-dorf-vorher-3.png` | `bilder/fa-dorf-nachher-3.png` |
| Brücke (85,122) | `bilder/fa-bruecke-vorher-3.png` | `bilder/fa-bruecke-nachher-3.png` |
| Lager/Ruine (90,128) | `bilder/fa-lager-vorher-3.png` | `bilder/fa-lager-nachher-3.png` |
| Bree-Stadt | `bilder/bree-stadt-vorher-3.png` | `bilder/bree-stadt-nachher-3.png` |
| Wald (Düsterwald) | `bilder/wald-vorher-3.png` | `bilder/wald-nachher-3.png` |
| Bree-Teich | `bilder/bree-teich-vorher-3.png` | `bilder/bree-teich-nachher-3.png` |

Nahsichten zur Lage- und Maßprüfung: `bilder/nah-spinat.png`,
`bilder/nah-spinat2.png`, `bilder/nah-bruecke.png`, `bilder/nah-bruecke2.png`,
`bilder/nah-lager.png`, `bilder/nah-mauer.png`.

### Lage und Maß

Stichprobe im Browser (`lage_pruefung.js`): für jede geladene Zeile im Gebiet
die Höhendifferenz zwischen Platzierung und `groundAt` derselben Stelle.
6.954 Zeilen:

| Klasse | n | Median | 10 %-Quantil | 90 %-Quantil | max |
|---|---:|---:|---:|---:|---:|
| Requisiten | 2.665 | −0,005 | −0,045 | +0,001 | +0,097 |
| Mauerwerk | 1.480 | −0,004 | −0,014 | −0,001 | +0,104 |
| Pflanze | 2.130 | −0,001 | −0,007 | 0,000 | +0,044 |
| Gebäude (Bestand) | 259 | −0,011 | −0,051 | +0,020 | +0,099 |
| Baum (Bestand) | 312 | −0,003 | −0,012 | +0,002 | +0,058 |

Die neuen Klassen liegen im selben Band wie der Bestand (Gebäude −0,425…
+0,099, Bäume −0,957…+0,058). Der Rest ist die Auflösung des Höhenfeldes
(5 Client-Einheiten Raster gegen die echte Oberfläche), kein schwebendes Objekt.
In den Bildern steht kein Objekt frei über dem Boden oder im falschen Maßstab;
Brücke, Mauern, Zäune, Felder und Ruinenteile sitzen auf dem Untergrund.

## 6. Voraussetzung im Viewer: der Blockring

Der neue Pool hat je Region mehr Blöcke mit Inhalt (Region 1: 3.689 → 4.954).
Damit liegen **2.208 Blöcke** im Objektradius von 44 Blöcken — über der alten
Grenze `OBJ_KEEP = 2200`. An dieser Grenze hat `pruneObjekte()` die Liste
**absteigend** nach Abstand sortiert und dann `slice(OBJ_KEEP)` entfernt; das
traf die **nächsten** Blöcke. Ergebnis auf 8845 vor dem Fix: der eigene Stadtblock
wurde jeden Frame verworfen und neu geladen, Bree-Stadt zeichnete 172 statt 442
Gebäude, die Blockliste stand dauerhaft bei 8 laufenden Anfragen. Mit der
Basis (1.665 Blöcke in Reichweite) trat die Grenze nie in Kraft, deshalb fiel es
bisher nicht auf.

Zwei Zeilen im Viewer (`welt/welt.js`), beide in dieser Kopie umgesetzt und in
**beiden** Messständen identisch:

1. `pruneObjekte()`: aufsteigend sortieren, damit `slice(OBJ_KEEP)` die
   entferntesten Blöcke behält (Kommentar an der Stelle, Messwert im Code).
2. `OBJ_KEEP` 2.200 → **3.200**, damit der Ring (2.208) ohne Grenzflattern passt.

**Ohne diesen Fix ist der neue Pool nicht abnehmbar** — der gelieferte Stand
8840 müsste ihn vor einer Auslieferung bekommen. Beide Messstände (8846 Basis,
8845 neu; für die Bewuchsprüfung 8849 Basis) laufen mit demselben gefixten
Viewer, damit die Paare nur den Pool unterscheiden. Die Basis ist dafür eine
`cp -cR`-Kopie von `~/.cache/llb-welt-neu-normalen`.

## 7. Was bewusst draußen bleibt

| Menge | Platzierungen | Grund |
|---|---:|---|
| Geländenaht-Füller (`st_sh_frill_killer_*`, 15 Meshes) | 1.652 | keine Albedo, keine eigene Form; sie blenden Geländenähte aus und sind ohne die Client-Nahtregel nicht als Objekt deutbar |
| NPC-Billboard (`npc_hobbit_male_nocombat`) | 222 | 1 Dreieck, keine statische Landschaft |
| Effekt `fx_chimneysmoke` | 83 | 1 Dreieck, Rauch-Billboard |
| Helfer/Sperre/Volumen/Tiefenmaske | 72 | gespeichertes Ausschlussflag oder reine Hilfsgeometrie (u. a. `sc_wall_invisible_*`, `sc_occlude_*`, `sc_impassable_platform`, Tiefenmasken) |
| Ein-Dreieck-Wasserspritzer (`sc_sh_waterfall_30m_wide_base_splash_a`) | 27 | 1 Dreieck, Billboard-Quad |
| `st_fest_u5_envelope` | 3 | **unklar**, Funktion nicht belegbar |

Der Anteil der Client-IIDs, die nach dieser Entscheidung **nicht** zuzuordnen
waren, liegt bei 27,7 % (2.059 von 7.432) und damit weit unter der Hälfte; die
Mehrheit ist belegt zugeordnet. Die Abbruchbedingung des Auftrags greift nicht.

## 8. Grenzen

- Geprüft sind DAT-Records und ein gespeicherter `Draw 1`-Kopf mit Albedo,
  **kein Live-Frame des Spielclients**. „Gezeichnet“ heißt: auflösbares Mesh,
  Dreiecke > 0, Albedo-Textur, kein Ausschlussflag — dieselbe Grenze wie in
  `entity-klassen/Bericht.md` §5.
- Die Zuordnung von Fels und Bauteilen zu „Requisiten“ ist eine
  Paketformat-Entscheidung (es gibt keine Klasse Fels/Bauwerk und Klasse 3 ist
  unsichtbar), keine Aussage über die Spielklasse.
- Ob eine Platzierung im Spiel sichtbar ist, entscheiden zusätzlich
  Client-Regeln (Phasing, Nahtausblendung, Sichtweite). Der Viewer kennt sie
  nicht; die Geländenaht-Füller bleiben genau deshalb draußen.
- Die fps-Zahlen sind durch Vertikal-Synchronisation bei 60 Hz gedeckelt und
  taugen nicht als Regressionsmaß; die Last zeigen Draws, Dreiecke, GPU und
  p95.
- Zahlen sind aus den gebauten Daten gerechnet (`bericht.json`,
  `inventur.json`, `abnahme.json`), nicht aus früheren Berichten übernommen.

## 9. Dateien, Ordner, Ports

| Pfad | Inhalt |
|---|---|
| `~/.cache/llb-rest/objekte` | Bauausgabe des neuen Pools (Format 12, 4.516 Meshes) |
| `~/.cache/llb-rest/welt` | ausgelieferter Weltordner mit neuem Pool, Port **8845** |
| `~/.cache/llb-rest/welt-vorher` | `cp -cR`-Kopie der Basis mit demselben Viewer, Port **8849** |
| `~/.cache/llb-boden-back/ferne-auen/` | dieser Bericht und alle Werkzeuge/Bilder |

Nachbau:

```bash
python3 experimente/weltkarte/3d/build_objekte.py --alle-regionen \
  --freigabe ~/.cache/llb-boden-back/ferne-auen/freigabe.json \
  --ziel ~/.cache/llb-rest/objekte
cp -cR ~/.cache/llb-welt-neu-normalen ~/.cache/llb-rest/welt
python3 experimente/weltkarte/3d/build_welt.py --nur-objekte \
  --objekte ~/.cache/llb-rest/objekte --ziel ~/.cache/llb-rest/welt
python3 experimente/weltkarte/3d/serve_welt.py --port 8845 \
  --welt ~/.cache/llb-rest/welt
```

Im Repo sind genau zwei Änderungen von mir: `build_objekte.py`
(`REST_FREIGABE` und `--freigabe`) und `welt/welt.js` (`pruneObjekte`-Sortierung,
`OBJ_KEEP`). Beide liegen im ohnehin unversionierten `experimente/weltkarte/3d/`.
Weitere Änderungen an `welt.js` (Live-Boden) stammen aus einer anderen Sitzung
und sind unberührt.

| Datei | Inhalt |
|---|---|
| `inventur_meshes.py` | lesende Inventur (ein DAT-Durchlauf), schreibt `inventur.json`, `meshes.tsv`, `platzierungen.tsv` |
| `freigabe.json` | Entscheidung je Mesh: Klasse, Gruppe, Grund, Platzierungen, Dreiecke |
| `abnahme.js`, `abnahme-sites.json`, `abnahme.json` | gepaarte Abnahme (30 Runden) |
| `abnahme_wdh.js`, `abnahme-wdh.json` | Wiederholung Brücke mit 30 s Beruhigungszeit |
| `abnahme-vor-fix.log` | erster Paarlauf **vor** dem Viewer-Fix (Beleg für §6) |
| `bericht_abnahme.py` | Tabellen aus `abnahme.json` |
| `lage_pruefung.js`, `lage.log` | Höhenprüfung gegen das Gelände |
| `nahsicht.js`, `kamera_sichten.js` | Nah- und Rahmungsbilder |
| `bewuchs_abnahme.js` | Bewuchsvergleich (117.956 Dreiecke auf beiden Ständen) |
| `vergleiche_pools.py` | Poolvergleich Basis gegen neu |
| `bilder/` | alle Bilder dieses Berichts |
