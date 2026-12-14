# Objektgeometrie und Platzierung — Fix 1

Arbeitsordner `/Users/adrian/Developer/Lotro/lotro-log-book-weltkarte`, Branch `experiment/weltkarte`.
Kein Commit, kein Push, keine Veröffentlichung. Ablage dieses Berichts: `~/.cache/llb-objekte/fix1/`.

Ausgeliefert auf 8840:

| Datei | SHA-256 |
|---|---|
| `welt.js` (Body) | `f458a642a92a168191e7e867242463ce428d7e20180820d417ba0992c80b9f58` |
| `objekte/index.json` (Format 7) | `51ca952dc123df1f16f6903c5ca47a416640e251639ab86ac19a0f413990ce51` |
| Boden-Manifest (unverändert, Format 12) | `6189bb00b4243b3f6e7ac0466614ed8f8d7e096c6e825fa17861030546f12ef5` |

Sicherung des vorherigen Stands: `~/.cache/llb-objekte/fix1/backup-20261212-atlas-objekte/`
(`welt.js`, `objekte/index.json`, die sieben `pool-<n>.json`).

## 1. Hilfsgeometrie aus der sichtbaren LOD-Kette

`build_objekte.py: mesh_groups` liefert alle Draw-Gruppen; neu trennt `split_draws()` sie in
sichtbare Stufen (Art 1) und Hilfsgruppen (Art 2). `build_welt.py` schreibt nur Art 1 als
`st`-Liste, Art 2 wandert unverändert in ein eigenes Feld `aux` mit ursprünglichem Stufenindex
`l`. Nichts wurde gelöscht: die Geometrie liegt weiter im Paket und ihre `.bin`-Dateien bleiben
in `objekte/meshes/`.

| Zahl | Wert |
|---|---:|
| Meshes | 4.001 |
| sichtbare Stufen gesamt | 6.186 |
| Hilfsgruppen gesamt | 1.125 |
| davon Material `31000482` | 172 |
| davon andere Materialien | 953 (32 verschiedene) |
| Meshes mit mindestens einer Hilfsgruppe | 587 |

Die 953 Gruppen mit anderen Materialien (häufigste `310003B4` 759, `31005ADA` 51, `31005B0E` 26)
wurden **nicht** entfernt, nur gezählt und benannt; sie bleiben als `aux` im Paket.

Beispiel `06000737` (Haus in Bree):

| Kette | vorher | nachher |
|---|---|---|
| Stufe 0 | 3.776 Dreiecke, texturiert | 3.776, sichtbar |
| Stufe 1 | 2.121, texturiert | 2.121, sichtbar |
| Stufe 2 | 728, texturiert | 728, sichtbar |
| Stufe 3 | 8 Dreiecke, **untexturiert**, nur Dachband (Höhe 0,07396–0,10109) | Hilfsgruppe `l: 3`, nicht wählbar |
| Stufe 4 | 12 Dreiecke, untexturiert | Hilfsgruppe `l: 4`, nicht wählbar |

`0600083D` ebenso: drei sichtbare Stufen (8.483/4.954/1.686), vier untexturierte
Hilfsgruppen (12/8/8/8). Alle 1.125 Hilfsgruppen sind untexturiert; jede sichtbare Stufe trägt
Albedo.

Wirkung im Bild (Kamera Bree −51,22/−30,64, Abstand 16): Stufe 3 des Hauses erscheint nicht
mehr, das Haus wird bis 10 mit Stufe 2 und darunter gezeichnet; bei 16 liegt es außerhalb der
Reichweite der letzten echten Stufe.

## 2. `batch.nearest` im Frame-Reset

`objekteBatchData()` setzt jetzt je Bild `batch.nearest = Infinity` zurück. Vorher behielt ein
Mesh den kleinsten Abstand seit dem ersten Sichtbarwerden, weshalb die Stufe nach dem
Herauszoomen hängen blieb. Zusätzlich nutzt `followGround()` dieselbe Blockhöhe wie der
Nahbereich (`ensureHeight`), sonst startet der Kaltstart 0,00453 Atlas-Einheiten tiefer und
zwei weitere Instanzen liegen im Bild.

Bree, gleicher Zielpunkt, gleicher Blickwinkel (Objektpass) — alt gegen neu:

| Fahrt | Dreiecke | Draws | Instanzen | Haus `06000737` |
|---|---:|---:|---:|---|
| alt, Kaltstart 16 | 952.501 | 128 | 2.359 | Stufe 3 |
| alt, 1,5 | 1.739.896 | 138 | 1.908 | Stufe 0 |
| alt, zurück auf 16 | **2.477.583** | 128 | 2.357 | **Stufe 0** (hängt) |
| neu, Kaltstart 16 | **919.495** | 52 | 1.278 | außerhalb der Stufenreichweite |
| neu, 1,5 | 1.611.089 | 119 | 1.586 | Stufe 0 |
| neu, zurück auf 16 | **919.495** | 52 | 1.278 | identisch zum Kaltstart |

Die letzte Zeile ist am ausgelieferten Stand auf 8840 gemessen (`delivery-r1-0-16` und
`delivery-r1-2-16` in `delivery.json`): 919.495 / 52 / 1.278 in beiden Läufen, Stufenverteilung
1.120 / 72 / 86. Ohne den Frame-Reset und ohne die gemeinsame Blockhöhe in `followGround()`
blieben 2.477.583 Dreiecke und Stufe 0 stehen.

Die Rückkehr ist jetzt zahlengleich zum Kaltstart. Der Unterschied zum alten Kaltstart
(952.501 → 919.495) kommt aus der entfernten Hilfsgruppe: deren Kennwert `detail` ist grob
(0,0487 / 0,0538) und trieb die Sichtweite der letzten Stufe auf rund 47 Blöcke, sodass
Ferinstanzen mitgezeichnet wurden (2.359 → 1.278 Instanzen).

Weitere Abstände, neu gegen alt: 3 → 1.789.700 gegen 2.116.701; 8 → 1.139.680 gegen
2.289.894 (−50,2 %), 83 gegen 137 Draws; Bruchtal bei 8 → 249.827 / 59 / 597.
Düsterwald bei 8: 476.221 beim direkten Sprung von der Startansicht, 510.397 nach Annäherung
über 0,45/1,5/3 (die 8-%-Hysterese hält die Stufe), gegen 636.080 alt.

## Bilder am ausgelieferten Stand

| Datei | Inhalt |
|---|---|
| `delivery-r1-0-16.png` | Bree, Kaltstart 16 |
| `delivery-r1-1-1.5.png` | Bree, 1,5 |
| `delivery-r1-2-16.png` | Bree, zurück auf 16 (muss dem Kaltstart gleichen) |
| `delivery-r1-3-8.png` | Bree, Fernbild 8 |
| `delivery-r2-0-8.png` | zweite Region (2), 8 |
| `delivery-r1-Bruchtal-0-8.png` | Bruchtal, 8 |
| `gate-before-*.png` / `gate-after-*.png` | Torbogen vor/nach der depthmask-Trennung, 0,09/0,12/0,16 |
| `gate.png` | beide Fassungen bei 0,12 nebeneinander |
| `regional-r{2,3,4,5,6,14}-0-0.36.png` | Platzierungshöhe je Region |

## 3. depthmask-Entities aus dem Farbpass

15 Materialien hängen ausschließlich an depthmask-Entities (belegt aus den Platzierungsnamen):
`31000827, 31000879, 310008E5, 31000941, 31000946, 31000A19, 31000A6C, 31000B2D, 31000C8B,
31000C95, 31000CB9, 31000CF4, 310029D5, 31002FA1, 31002FEE`. Betroffen sind 17 Meshes / 48
Entity-Namen. Ausgeschlossen wird nur eine Platzierung, deren Mesh **ausschließlich** diese
Materialien trägt **und** deren Name `depthmask` enthält. `31000482` und alle anderen
Materialien bleiben im Farbpass; texturlose Geometrie allein ist kein Kriterium.

Bildvergleich (Torbogen Nordbree, `060021C6`, Abstand 0,09/0,12/0,16):
`gate-before-*` gegen `gate-after-*`. Sichtbar verschwinden zwei weiße, untexturierte Flächen
im Tordurchgang; der Bogen, die Mauer und alle Nachbarobjekte bleiben. Der Bildunterschied
liegt ausschließlich in diesem Bereich. Kosten: −40 Dreiecke, −1 Draw, −4 Instanzen bei 0,09.

## 4. Objektursprung regionsabhängig

Vorher `pauschal × 0,5`; jetzt `vertical() / 0,005` (Exportfaktor aus `build_objekte.py`).
Gemessen je Region an einem platzierten Gebäude, Bodenhöhe aus dem ausgelieferten
Bodenpaket (Format 12, 52.974 Blöcke) und gegengeprüft gegen `client_cell_<n>.dat`; alle
sieben Höhen stimmen überein.

| Region | Gebäude | Paketblock | vorher Fuß−Boden | nachher |
|---|---|---|---:|---:|
| 1 | `stf_housing_hu_house_schoolhouse_ranch` | 101\_141 | −0,00806 | −0,00806 |
| 2 | `st_rh_house_framed_c` | 100\_111 | **+0,47644** | −0,01911 |
| 3 | `st_rh_house_twostory_d_hardroof` | 104\_123 | **+0,17328** | −0,01370 |
| 4 | `st_os_building_masabaroof_new` | 109\_172 | **+0,30287** | −0,01014 |
| 5 | `st_shagana_buildings_hamati_crofters_house_a` | 100\_101 | **+0,37946** | −0,00138 |
| 6 | `st_draug_khashkhilar_buildings_yurt_hall` | 83\_107 | **+0,51135** | +0,00043 |
| 14 | `st_mom_building_a` | 234\_14 | +0,01504 | +0,01504 |

Alle sieben liegen nach der Änderung unter 0,05 Atlas-Einheiten; der größte Rest ist ein
Sinken von 0,0191 (R2). R14 behält den Wert, weil dort `vertical() = 0,0025` dem halben
Exportfaktor entspricht. Der globale Bodenfaktor 0,005 ist **nicht** Teil dieser Änderung.
Browser-Gegenprobe mit `__welt.cam` an denselben Platzierungen ergab dieselben Ursprünge
(`regional-*.json`).

## Messungen am ausgelieferten Stand

p95 17,7–18,5 ms bei 60 fps in allen Abständen (1,5/3/8/16), Draws 52–119, Objekt-GPU
370,5 MiB in Bree. Davon sind 301,6 MiB die beiden Texturarrays (255,0 MiB Gebäude bei
256 px, 46,6 MiB Bäume bei 128 px) — der offene Punkt Textur-LOD, hier nicht angefasst.

## Offene Punkte

- **Regiongrenze r3/r4:** nicht von meinen Kameras überquert; die Abweichung aus der
  Bodenmessung (Median 0, p95 1.062 Rohwerteinheiten) bleibt offen.
- **Textur `400011A6`:** fehlt nur im Bodenpaket. Sie ist in keiner Objektmaterial-Liste und
  nicht im Objektmanifest; die 1.322 Objekttexturen sind vollständig vorhanden.
- **Textur-LOD / GPU:** 301,6 MiB Texturarrays, eigener Schritt.
- **Region 6 Kaltstart 2,97 s / 105,7 MB** (Bodenmessung) nur benannt.
