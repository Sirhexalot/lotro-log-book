# Wie der LOTRO-Client Gelände streamt

14.12.2026 · Installierter Client `5004.71.5497.4027`. Statisch gelesen. `VA` = bevorzugte EXE-Adresse, `+` = Dateioffset; DAT-Offsets in entpackten Records sind ausdrücklich relativ angegeben.

**Befund:** Der untersuchte `WorldLandscape`-Pfad kombiniert ein detailliertes **3×3-Block-Nahfeld** mit einem konfigurierbaren Fernfenster aus **3×3-Block-Sektoren**. Innerhalb des Fernfensters entscheidet die Entfernung auf Blockebene über **vier Geometrie-LODs**. Die drei LOD-Grenzen sind keine Lade- oder Entladegrenzen.

| Stufe | Radius bzw. Bereich ab Bezugsblock | Geländeblöcke |
|---|---|---:|
| Detailpfad, initial | `max(|dx|,|dy|) ≤ 1` – quadratisch, 160 Welteinheiten je Blockschritt | **9** Kandidaten |
| Ferngeometrie LOD 0 | `0 ≤ d < 2` Blöcke (320 Welteinheiten) | 9 |
| Ferngeometrie LOD 1 | `2 ≤ d < 5` Blöcke (320 bis unter 800) | 60 |
| Ferngeometrie LOD 2 | `5 ≤ d < 10` Blöcke (800 bis unter 1.600) | 236 |
| Ferngeometrie LOD 3 | `d ≥ 10` Blöcke, bis zur Grenze des Fernfensters | abhängig vom Fernfenster |

`d² = dx² + dy²` auf ganzzahligen Blockindizes, ohne Höhe und ohne Versatz innerhalb eines Blocks. Die LOD-Zahlen zählen Gitterpunkte in vollständigen Ringen, vor Clipping, fehlenden Sektoren und Nahfeldüberdeckung. Sie zählen keine Innenraumzellen und keine gleichzeitig im Speicher gehaltenen Records.

**Fernfenster je Einstellung:** Die fünf Auswahlwerte 0…4 liefern intern `2 / 4 / 6 / 9 / 12`. Der Code rechnet daraus den quadratischen **Sektorradius `floor(Wert/3)+1 = 1 / 2 / 3 / 4 / 5`** um den Sektor des Bezugsblocks. Das sind **9 / 25 / 49 / 81 / 121 Sektorplätze**, entsprechend maximal **81 / 225 / 441 / 729 / 1.089 Blockplätze** bei vollständigem Fenster. Ein Sektorschritt sind drei Blöcke bzw. 480 Welteinheiten; an der Kante hängt der Abstand zum Bezugsblock von dessen Position im eigenen Sektor ab. Nur vorhandene, gültige Sektoren werden übernommen.

## Belegstellen

- **Nahfeld und Einstellung:** `lotroclient.exe` VA `0xD09C66–0xD09C84` (`+0x909066`) initialisiert den Detailradius auf `1`; `0xD265A5–0xD265AF` übergibt getrennt Nah- und Fernradius, `0xD27B1E–0xD27C5D` läuft für das Nahfeld beide Achsen von `Mitte−R` über `2R+1` Kandidaten ab und sucht Landblock-Daten (`0xD28063`, Typ `0x11`). Die Beschreibung der Ferneinstellung lautet „How far out to generate landscape topology“ (`+0x11F50C4`, Registrierung VA `0xC103D5–0xC10415`); Auswahl und Sprungtabelle VA `0xCF6B90` / `0xCF6BE4` (`+0x8F5F90` / `+0x8F5FE4`), Umrechnung VA `0xD0B430` (`+0x90A830`). Fernliste: VA `0xD135CE–0xD135F1`, Prüfung und Übernahme VA `0xD23F53–0xD23F99`. Division und Multiplikation der Blockkoordinaten mit 3: VA `0xC3FF40` / `0xC3FCB0`. Blocklänge `160.0` als f64 bei `+0x1199E20`, in der Entfernungsrechnung VA `0xD25F07–0xD25F31`.
- **Echte Geometrie-LODs:** Win32 VA `0xD24818–0xD24875` (`+0x923C3F` für den ersten Vergleich), x64 VA `0x1409AACBE–0x1409AACFC` (erster Vergleich bei Datei `+0x9AA0CA`): Vergleiche mit `4`, `25`, `100` setzen die LOD-Indizes 0…3. Die Nahfeldmarkierung `0xE0` wird separat nach `max(|dx|,|dy|)` gesetzt. Win32 VA `0xD24AE1`, `0xD24B9E`, `0xD24C32–0xD24C52`, `0xD24D2B`: LOD und abweichende Nachbar-LOD werden an den Mesh-Aufbau übergeben. VA `0xC384CA–0xC3852D` wählt darüber unterschiedliche Indexdaten; die Indexerzeugung bei `0xC3C86E–0xC3C8E3` halbiert die Rasterunterteilung ausgehend von 32 je Stufe (32/16/8/4), samt Übergängen an Nachbarkanten.
- **Getrennte DAT-Daten:** `client_cell_1.dat`, Beispiel Bree: Nahblock `0x80017875` (Archivoffset `0x047B02FC`, ID im Record bei `+0x00`, Höhenanzahl 1.089 bei `+0x0C`); Fernsektor `0x80517875` (Archivoffset `0x12D67804`, ID bei Record `+0x00`). Die 6.141 Records der Familie `0x805xxxxx` in diesem Archiv liegen sämtlich auf einem Dreiergitter. EXE VA `0xD2421F` sucht den Fernsektor über Typ `0x41`; dieser Typ steht am Anfang der Registrierungsliste bei Datei `+0x11B60AC` für `0x80500000–0x805FFFFF` (VA `0xA2342C–0xA234A9`).
- **Entladen:** Bei Neuberechnung werden bisher aktive Fernsektoren als inaktiv markiert und erhalten einen Zeitstempel (VA `0xD24050–0xD24062`); weiterhin benötigte werden wieder aktiv gesetzt (`0xD241A5–0xD241AC`). Der Renderpfad hängt inaktive Sektorgeometrie aus (`0xD24E48–0xD24F20`), die Objekte bleiben zunächst im Sektorcache. Der Aufräumer entfernt nur inaktive Einträge, deren Alter **größer als 240** in der Client-Zeitbasis ist (VA `0xD18BED–0xD18C03`, Konstante f64 bei `+0x12014B0`); er wird im normalen Durchlauf nach **mehr als 20** Zeiteinheiten aufgerufen (`0xD22676–0xD226AC`, f32 bei `+0x11B25BC`). Der Wechsel in eine andere Region bzw. ein nicht kompatibler oder um mehr als einen Block pro Achse versetzter Bezugsort kann den Fernbestand direkt leeren (`0xD2631E–0xD26387`, Freigabepfad `0xD13050`). Das ist zeitliche Wiederverwendung, kein belegtes zweites Entfernungsband zum Entladen.

## Urteil für den Browser

**Aus dem Client übertragbar ist die Trennung:** 9 Detailblöcke als belegter Ausgangspunkt; dahinter ein eigener, gröberer Pfad. Die Grenzen **2/5/10** leiten die Detailstufe dieses Fernpfads ab und eignen sich nicht als Beleg für die Größe unseres Schichtenrings.

**Ein typischer residenter Zell- oder MiB-Wert ist statisch nicht ermittelt.** Die Fensterzahlen sind Kandidaten; tatsächliche Belegung hängt von Einstellung, vorhandenen Records und den zuvor besuchten Sektoren ab. Zusätzlich existiert ein separater DAT-Cache: `AsyncCache_LandblockData_MaxCount` und `…_MaxMemory` heißen ausdrücklich Zähler für Freigaben (Datei `+0x11B61F8/+0x11B72B0`). Seine Registrierung enthält `32/128/0x200000` (VA `0xA20AB1–0xA20ABF`), die der Fernsektorfamilie `64/128/0x200000` (VA `0xA23461–0xA2346F`); das sind keine gemessenen Mesh- oder Zellbudgets. **Selbst messen:** maximale gleichzeitig residente Schichtenblöcke samt Spitzenbedarf beim Ringwechsel (CPU/GPU-Bytes und Framezeit), mit Fahrt über Blockgrenzen, Umkehr und Sprüngen. Daraus eigenen Vorladeradius, Haltezeit und Speicherdeckel festlegen.
*** End Patch
