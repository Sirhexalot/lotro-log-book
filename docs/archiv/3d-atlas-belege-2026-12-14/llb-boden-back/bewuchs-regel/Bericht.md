# Bewuchs: Szenenraster und Materialausschluss

13.12.2026 · Lesung der lokalen DATs und statische Disassemblierung der Win32-`lotroclient.exe` (`5004.0071.5497.4027 lotro_live`). DAT-Offsets zählen ab Anfang des entpackten Records; EXE-Adressen sind virtuelle Adressen. Nur dieser Bericht wurde geschrieben. Kein Build, Commit, Server oder Zugriff auf 8840/8843/8844.

## Ergebnis

**Der Client hat eine Material-Sperre: `AllowProceduralContent`.** Er prüft sie pro erzeugtem Kandidaten im **32×32-Basismaterialraster**, nicht in den A8-Masken der sichtbaren Bodenschichten. Bei einer abgefragten Basiszelle mit dem Materialwert `00` verwirft er den Kandidaten (`0x94E506 → 0x94CC20`, Ablehnung `0x94CE6D–0x94CE74`). `01` passiert diese einzelne Prüfung. Das erklärt den Ausschluss auf bestimmten Felsen. Die geprüften Wege, Pflaster und `Dirt_Bree` tragen `01`; für die Wasseroberfläche ist keine allgemeine Material-Sperre belegt. Die gegenteilige Einordnung von `0x94E4E5–0x94E50D` als bloße Objekt-/Abstandsprüfung in der [Frill-Nachuntersuchung](../frills/nachuntersuchung.md) ist an dieser Stelle zu korrigieren.

Das **17×17-Raster** beantwortet die vorgelagerte Frage: Aus welcher Szene werden an dieser Stützstelle überhaupt Quellen ausgewertet? Ein belegter leerer Szenenrecord bedeutet **kein Kandidat aus dieser Stützstelle**. Eine nichtleere Szene bedeutet **Kandidaten möglich**. Ob diese am versetzten Punkt stehen bleiben, entscheiden Quellenwurf, Bodenmaterial und weitere Prüfungen. Auch bei einer leeren Stützstelle können Kandidaten anderer Stützstellen in ihrer Nähe liegen.

## 1. Das 17×17-Szenenraster

In allen drei `client_cell_1.dat`-Records: `+0xCD8 = 21 01 00 00` (`u32 289`), dann ab `+0xCDC` 289 Little-Endian-DWORDs bis ausschließlich `+0x1160`. Stützstelle `(i,j)` in Speicherreihenfolge: `+0xCDC + 4*(17*i+j)`. Die innere Schleife hat 16×16 Stützstellen; am letzten Sektor sind zusätzliche Randabrufe mit Index 16 möglich (`0xCE195A–0xCE1A01`).

- `0x94E0D9–0x94E0E2`: DWORD laden, `0F B6 D8` (`movzx ebx,al`) nimmt **Bits 0–7 als Geländegruppe**. `C1 E8 08 83 E0 7F` nimmt **Bits 8–14 als Variante**. Bit 15 und Bits 16–31 gehen **nicht in diesen Lookup** ein. Sie sind in allen 867 untersuchten Wörtern 0; ihre Bedeutung an anderer Stelle bleibt offen.
- `0x94E139–0x94E144` übergibt Variante und Gruppe sowie einen im Code gesäten Auswahlwert an `0x9F8530`; die aufgelöste Referenz wird `0x94E14C–0x94E14E` gespeichert. `0x95135A–0x95136B` liest diese **bereits aufgelöste** Referenz, nicht das DAT-Wort. `0x9F8798` sucht die Variante, `0x9F87A5` zeigt einen separaten Fallback bei fehlender Variante; den darf man offline nicht stillschweigend durch eine leere Szene ersetzen.
- DAT-Join: Gruppe/Variante → `12000000` → Szenenschlüssel → `11000000` → `02……`. Beispiel `45 05 00 00`: `12000000+0x3F3 = 45 00 00 00 05 00 00 00` (Schlüssel 0x45, Variante 5), `11000000+0x04D4` → `02000040`; dort `+0xC1 = 02 00 00 00 03 E0 00 00 02 03 A2 03 00 02`. Die zwei Typ-3-Verweise auf `020000E0` und `020003A2` werden rekursiv bearbeitet (`0x9559D0–0x955A00`).
- Bei `45/00`, `01/00` und `4B/00` steht in `12000000` an `+0x03CB`, `+0x0D23` beziehungsweise `+0x0C89` jeweils `02 00 00 00 00 00 00 00`. `11000000+0x3174 = 02 00 00 00 01 00 00 00 CA 00 00 02 00 00 80 3F 01`; `020000CA` ist exakt 22 Byte lang und hat `00 00 00 00` bei `+0x12` (keine Quellen). `00/00` dagegen hat keine explizite Variantenzeile: `Default` (`12000000+0x11` ff.) enthält im gezählten Variantenarray nur `(Schlüssel 0, Variante 1)` bei `+0x22`; Schlüssel 0 fehlt in `11000000` als explizite Zeile. Die 71 Fälle bleiben hier beim **Laufzeit-Fallback** offen.

### Verteilungen aus den Originalbytes

`gesamt / innen` = alle 289 bzw. `i,j<16`. In der ersten Fundstelle stehen je vier Bytes: das abgedruckte Paar und `00 00`. `E0/A2` sind die beiden zuvor untersuchten Graslisten, kein Vollinventar aller Grasarten.

| Block | Paar | gesamt / innen | erster DAT-Offset | Szene und Befund |
|---|---|---:|---|---|
| Wald `80017E7A` (Chetwood) | `46/01` | 23 / 15 | `0x0DE0` | `0200064F`, A2 |
| | `46/06` | 266 / 241 | `0x0CDC` | `0200003A`, A2 |
| Wiese `8001797C` (Breefields) | `01/04` | 1 / 1 | `0x0EB8` | `0200000C`, Quellen ohne E0/A2 |
| | `38/01` | 2 / 0 | `0x111C` | `02000039`, Quellen ohne E0/A2 |
| | `45/00` | 2 / 2 | `0x0CFC` | `020000CA`, leer |
| | `45/01` | 119 / 111 | `0x0CDC` | `0200003D`, E0 und zweimal A2 |
| | `45/05` | 136 / 113 | `0x0D70` | `02000040`, E0 und A2 |
| | `45/07` | 1 / 1 | `0x0FC8` | `0200003F`, E0 und A2 |
| | `45/08` | 14 / 14 | `0x0CE0` | `02000038`, zweimal A2 |
| | `45/0C` | 14 / 14 | `0x0D64` | `02000046`, A2 |
| Stadt `80017774` (Bree, Rathaus) | `00/00` | 71 / 63 | `0x0D04` | keine explizite Zuordnung; Fallback offen |
| | `01/00` | 64 / 61 | `0x0CF4` | `020000CA`, leer |
| | `01/01` | 39 / 30 | `0x0CF8` | `0200000A`, A2 |
| | `44/01` | 11 / 10 | `0x0D7C` | `02000602`, Quellen ohne E0/A2 |
| | `45/01` | 34 / 31 | `0x0DAC` | `0200003D`, E0 und zweimal A2 |
| | `45/04` | 1 / 1 | `0x0F4C` | `0200003E`, Quellen ohne E0/A2 |
| | `45/05` | 35 / 26 | `0x0EB8` | `02000040`, E0 und A2 |
| | `45/08` | 17 / 17 | `0x0DEC` | `02000038`, zweimal A2 |
| | `4B/00` | 17 / 17 | `0x0CDC` | `020000CA`, leer |

Damit explizit mit Quellen: Wald **289/256**, Wiese **287/254**, Stadt **137/115**. In der Stadt **81/78** explizit leer und **71/63** ohne belegte Fallback-Auflösung. Die 71 sind im früheren Bericht den leeren Werten zugeschlagen. Der Quellenwurf steht separat in der Quellenzeile bei `+0x31` (`0x8B17B0–0x8B17ED`, `R < p`); dazu kommt `R ≤ Render.FrillDensity` in `0x95531F–0x955345`. Keines dieser Felder ist ein Kanal im Raster.

## 2. Die Materialsperre: `00` sperrt, `01` lässt den Materialtest passieren

**Codebeleg:** Das EXE-Label `LandscapeTerrainTypeDesc` steht bei `0x159DA0C`. Die Registrierung `0x87C822–0x87C88F` bindet dessen Feld bei Runtime-Offset **`+0xC0`** an das im Client enthaltene `AllowProceduralContent` (`0x159DB60`), Feldposition `0x15`; Konstruktor `0x87A5CB` setzt es auf `1`. Die registrierte Serialisierung `0x87B3C0–0x87B40A` liest/schreibt genau **ein Byte**, kein Bit in einer Mehrbyte-Maske. Die benachbarten Felder sind `TerrainMaskResolution` (`+0xB8`) und `PhysicsMaterial` (`+0xBC`); danach folgt `DiffuseColorScale` (`+0xC4`). In der Eriador-Tabelle **`client_general.dat:19000000`** stimmen die serialisierten Breiten mit den Zeilengrenzen überein: nach `<u32 Material-ID, u8 Namenslänge, Name>` folgt der 90-Byte-Tail, darin `u32 TerrainMaskResolution` bei dezimal `+53`, `u32 PhysicsMaterial` bei `+57`, **`u8 AllowProceduralContent` bei `+61` (`+0x3D`)**, unmittelbar vor dem Vierbyte-Farbfeld ab `+62`. Alle 1.098 Zeilen laufen exakt bis Record-Ende; **968 × `01`, 130 × `00`**. Andere Regionaltabellen (insbesondere Zeilen mit zusätzlichem 36-Byte-Abschnitt) wurden für dieses Flag nicht validiert.

**Welches Material zählt:** `0x94E4F2` prüft eine Eigenschaft der Quelle; nur bei Runtime-`source+0x5D = 0` ruft `0x94E506` die Materialprüfung auf. Dasselbe Feld wird in `0x8B3AA3–0x8B3AE3` als das sechste Byte nach den drei DWORDs bei Quellenoffset `+0x9C` gelesen, also bei **`+0xAD`**. Alle 103 Graszeilen haben dort `00`. `0x94CC3B` überspringt die Prüfung ohne belegtes/montiertes Raster. `0x94CD50` lädt die regionale Materialtabelle, `0x94CE3D–0x94CE61` liest `u16` aus `basis[32*y+x]` (`[LandBlockData+0xAC]`) und schlägt die ID numerisch in `0x87D320` nach. `0x959C52` verwendet dieselbe Tabelle mit Material-IDs aus den Schichtzeilen, dort allerdings zum Laden der Rendertextur (`+0x14`). Im Frill-Zweig prüft `0x94CE6D` dagegen `cmp byte ptr [eax+0xC0],0` (`80 B8 C0 00 00 00 00`), `0x94CE74` springt bei null zur falschen Rückgabe, und `0x94E50D` verwirft. Ein fehlgeschlagener einzelner ID-Lookup wird weitergesucht, nicht automatisch als Sperre gewertet. Weder sichtbare Layer-ID am obersten Pixel noch Alpha kommt in diesem Lookup vor.

**Wo geprüft wird:** Der Test arbeitet mit dem erzeugten Kandidaten in lokalen Blockkoordinaten, vor der späteren Z-Anpassung. `0x94CC50–0x94CC7C` rechnet XY und den übergebenen Material-/Abstandsradius in die 32er-Rastereinheiten um: `×32/160` (5 Client-Einheiten pro Zelle). Der Radius kommt über `0x8B2260` aus Runtime `+0xB0` = Quellen-`f32 +0x87` (`0x8B37FA–0x8B3806`), gegebenenfalls skaliert bzw. bei `0x94E4A8–0x94E4BE` auf null gesetzt. In den Beispielen: `CD CC CC 3D` = 0,10 bei den 75 Zeilen mit Neigungsprüfung, `CD CC 4C 3D` = 0,05 bei den 28 übrigen. Das ist **ein anderer Radius als `+0x8B`**. Auch Radius null umgeht den Materialtest nicht: Er kann weiterhin die Zelle des Punkts prüfen.

Für `cx=X/5, cy=Y/5, r=Radius/5` nimmt die EXE die Kandidatenindizes pro Achse von `max(0,trunc(c−r))` bis `min(31,trunc(c+r+1))` (nach der Vorprüfung auf Blockgrenzen). Gegen jede Zellenmitte `(x+0,5,y+0,5)` bildet sie `dx=abs(cx−x−0,5)`, `dy=abs(cy−y−0,5)`. Die ID wird geprüft, wenn `dx≤0,5 && dy≤0,5`, sonst nur wenn `(dx−0,5)² + (dy−0,5)² ≤ r²` (`0x94CD7D–0x94CE35`; im zweiten Term werden beide Differenzen quadriert, kein separat angenommener Clamp auf null). Trifft die Schleife auch nur eine abgefragte und auflösbare Zelle mit `00`, liefert sie sofort falsch. Die 32×32-Matrix ist deshalb weder eine 17er-Stützstellenmaske noch eine A8-Sichtbarkeitsmaske.

### Materialwerte in Wald, Wiese und Stadt

Die drei Schichttabellen beginnen bei `+0x1160`; ihre 17-Byte-Zeilen tragen die ID als `u32` und das **andere** Flag bei Zeile `+8`. Das 32×32-Basisraster liegt jeweils hinter den indizierten Schichten, nach `84 00`. Die letzten fünf Rohbytes unten sind `PhysicsMaterial` (vier Bytes) und `AllowProceduralContent` (ein Byte); der angegebene Offset zeigt auf das Flag selbst.

| Block / Material-ID | Name | Schichtoffset / Flag dort | Flagoffset in `19000000` | 5 Rohbytes |
|---|---|---|---|---|
| Wald 0 | `Bottom_Layer_Grass_Farmland` | `0x1164 / 01` | `0x0065` | `70 00 00 78 01` |
| Wald 1 | `Ground_Grass_Green_Yellow` | `0x1175 / 00` | `0x0154` | `70 00 00 78 01` |
| Wald 11 / 12 / 13 | `Cliff_Farmland_EW / NS / Top` | `0x11B9 / 0x11CA / 0x11DB`, jeweils `00` | `0x0B16 / 0x0C0B / 0x0CFA` | jeweils `26 00 00 78 00` |
| Wiese 187 | `Ground_Breefields_Wild_B` | `0x1175 / 00` | `0xAE4D` | `70 00 00 78 01` |
| Wiese 296 | `Ground_Breefields_Wild_Path` | `0x1186 / 00` | `0x114CF` | `70 00 00 78 01` |
| Wiese 8 | `Road_Dirt_Light` | `0x11A8 / 00` | `0x083A` | `2A 00 00 78 01` |
| Stadt 2 | `Ground_Grass_Green_Farmland` | `0x1175 / 00` | `0x0246` | `70 00 00 78 01` |
| Stadt 66 | `Outcropping_Stone_A` | `0x1186 / 00` | `0x3EA0` | `26 00 00 78 00` |
| Stadt 6 | `Dirt_Mud_Marsh` | `0x11CA / 00` | `0x067B` | `B7 00 00 78 01` |
| Stadt 675 | `Dirt_Bree` | `0x11FD / 00` | `0x1D8B5` | `2A 00 00 78 01` |
| Stadt 57 | `Road_Mud_Dark` | `0x120E / 00` | `0x364E` | `B7 00 00 78 01` |
| Stadt 10 / 674 | `Road_Cobblestone_Scalloped / _Broken` | `0x121F / 0x1230`, jeweils `00` | `0x0A26 / 0x1D84D` | jeweils `32 00 00 78 01` |
| Stadt 678 | `Cliff_Bree_Top` | `0x1263 / 00` | `0x1D9FA` | `26 00 00 78 01` |

| Block | Basisraster ab | ID → Zahl der Basiszellen | Sperre `00` / durchlässig `01` |
|---|---|---|---:|
| Wald | `0x1F64` | 0:987, 1:3, 3:4, 13:30 | 30 / 994 |
| Wiese | `0x948A` | 5:104, 8:8, 13:1, 187:573, 296:338 | 1 / 1.023 |
| Stadt | `0xA4A0` | 2:189, 5:2, 6:2, 10:268, 57:8, 674:8, 675:545, 678:2 | 0 / 1.024 |

Kontrollfall: In der Wiese kommt das Wegmaterial 296 im Basisraster 338-mal vor. `8001797C+0x0D40 = 45 01 00 00` wählt eine Gras-Szene; beim Rasterpaar der gespeicherten Indizes `(1,8)` steht an der entsprechenden Basisraster-Ecke `8001797C+0x952A = 28 01` (ID 296). Im Wald steht bei `(4,15)` `80017E7A+0x0E28 = 46 06 00 00` (A2-Kandidaten); an der Basisraster-Ecke `+0x21A0 = 0D 00` (ID 13, Sperre). Das sind Datenpaare, keine Aussagen über die konkrete Streuposition eines Meshes.

Die Namen taugen nicht als Sperrliste: In `19000000` tragen **8/99** `Road_`-Zeilen und **83/361** `Cliff_`-Zeilen `00`, die übrigen `01`. In der Stadt ist ID 66 zwar gesperrt, aber ausschließlich als sichtbare Schicht vorhanden, nicht im Basisraster; alle 1.024 dortigen Basiszellen erlauben das Materialtor. Es gibt im Stadt-Objektrecord `80217774` zusätzlich **146** Namensvorkommen `frill_killer…entity`; z. B. Physik-Entität bei `+0xD0D5`, DID `47007AF2` (`F2 7A 00 47` bei `+0xD0E5`), Name `st_sh_frill_killer_4x12x2_start.entity` bei `+0xD130`. `0x94E700–0x94E79B` zeigt gesonderte geometrische Ausschlussabfragen; welche konkrete dieser Entitäten welche Abfrage speist und ihre exakte Kollisionsform wurden nicht nachgewiesen. Im Belegblock mit Teich `80017878` ist die Wasseroberfläche bzw. das Volumen separat von der Bodenmatrix (`80217878+0x90D`, `sc_water_volume_130x130.entity`; [Wasserbefund](../wasser-befund/Bericht.md)). Das im Teichbereich belegte Basismaterial 6 steht auf `01`. Damit ist „Wasser sperrt“ keine Folgerung aus dem Terrain-Materialbyte; eine gesonderte Wasserabfrage im Frill-Pfad ist offen.

## 3. Höhe und Neigung

- Die drei Blockköpfe tragen bei `+0x0C = 41 04 00 00` (`1089`). Die `33×33 u16` Höhenwerte liegen ab `+0x10`, Abstand 5. Für die Stützstellenhöhe liest `0x95137A–0x9513C4` die Stichprobe an `(2*i,2*j)` und multipliziert mit `2000/65535` (Konstanten `0x15A8890` und `0x15A8860`). Das ist der Ausgangspunkt, nicht die endgültige Neigung aus einer Höhendifferenz der 17er-Stützstellen.
- Für den versetzten Kandidaten wird mit `0x94E566–0x94E58D` ein Geländedreieck beschafft, `0x8810E0` lädt dessen drei `u16`-Vertexindizes und die XYZ-Vertices. `0x94E627 → 0x8B1E90 → 0x8B3FF0` projiziert die Kandidatenhöhe auf die Fläche. Wenn der Flächenradius positiv ist, sammelt `0x94E69E → 0x951870` die relevanten Geländeflächen über das 32×32-Zellenraster um den Kandidaten; `0x951EAA–0x951F47` holt die beiden Dreiecke anhand benachbarter Indizes und `0x8B1A8B–0x8B1AB1` vergleicht ihre Normalen-Z. Die Neigung kommt damit aus den **Geländedreiecken des Höhenrasters**; für eine exakte Wiederholung muss man dieselben Dreiecke und deren Auswahl verwenden, keine Sobel-/Mittelwert-Neigung und keine frei gewählte Zellendiagonale.
- `0x94E634–0x94E643` vergleicht Runtime `+0xB4` gegen die Floatkonstante `00 00 00 00` bei `0x1594A3C`; `jbe` springt direkt zu `0x94E6D9`, wenn der Radius nicht positiv ist. Die Quellzeile speichert ihn bei `+0x8B`. Bei positivem Radius prüft der Client Normalen-Z gegen die beiden Grenzen (`Runtime +0xBC/+0xB8`, in DAT `+0x94/+0x90`) und bei aktivem Paargrenzwert das Skalarprodukt (`Runtime +0xC0`, in DAT `+0x98`; Vergleich `0x8B1C13–0x8B1C17`). Die späteren Prüfungen bleiben beim Überspringen erreichbar. Insbesondere lag das Materialtor *vor* der Radiusverzweigung.

| Quellenzeilen | `+0x8B` | `+0x90 / +0x94 / +0x98` | Wirkung |
|---|---|---|---|
| `020000E0` 0–49 (erste bei `+0x0016`), `020003A2` 0–24 (erste bei `+0x0016`): **75** | `00 00 00 3F` (0,50) | `00 00 80 3F / 7D 1B 44 3F / 5C 1C 7C 3F` | `0,76604444 ≤ normal.z ≤ 1` (40°); `dot(n_i,n_j) ≥ 0,98480773` (10°) |
| `020000E0` 50–77 (erste bei `+0x2690`): **28** | `00 00 00 00` | `00 00 80 3F / 32 31 8D 24 / 00 00 80 BF` | Diese Flächenprüfung wird übersprungen; Materialtor, Höhen-/Platzierungspfad, Zufall und die übrigen Ausschlüsse bleiben davon unberührt. |

Bei allen 103 Zeilen: `+0x7F/+0x83 = FF FF 7F FF / FF FF 7F 7F` (`−FLT_MAX/+FLT_MAX`, praktisch kein absolutes Höhenlimit in `0x8B153D–0x8B1558`). `+0x55` enthält auch bei den 28 Zeilen cos 40°; dieses identische Bytefeld ist kein Nachweis einer zweiten allgemeinen 40°-Sperre. Überprüft ist der konkrete 40°/10°-Zweig für 75 der **hier untersuchten** 103 Zeilen, keine globale Eigenschaft aller Pflanzen.

## 4. Maschinenregel und Grenzen

```text
word = LE_u32(block, 0xCDC + 4*(17*i+j))
scene = resolve(region, word & 0xFF, (word >> 8) & 0x7F)
wenn Szene belegt leer: NEIN – keine Quelle dieser Stützstelle
wenn Zuordnung/Fallback nicht aufgelöst: OFFEN
sonst für jede rekursive Quelle:
    wenn Quellenwurf scheitert: NEIN für diese Quelle
    Kandidat = gesäte Platzierung der Quelle um die Stützstelle
    wenn Quellenbyte +0xAD gleich 0:
        wenn eine vom Materialtest geprüfte 32×32-Zelle
             eine aufgelöste Material-ID mit AllowProceduralContent == 0 hat:
            NEIN für diesen Kandidaten
    wenn Quellenradius +0x8B > 0 und ihre Flächenprüfung scheitert:
        NEIN für diesen Kandidaten
    sonst: mögliche Instanz, vorbehaltlich der übrigen Client-Prüfungen
```

Diese Regel erlaubt die reproduzierbare Auswahl der belegten Szenen, die echte **Material-Ablehnung pro Kandidat** und die belegte Flächen-Ablehnung. Sie erlaubt keine pauschale Sperre nach Namen oder Bildfarbe. Offen für eine vollständige Offline-Reproduktion sind insbesondere das genaue Ergebnis des Defaults `00/00`, die vollständige geometrische Prüfung der Ausschlussobjekte, die Rolle separater Wasservolumen und die exakte Wiederholung aller Kandidatentransformationen, Dreieckslisten und Laufzeitprüfungen. Material `01` ist nie ein garantiertes Ja. Ein engerer Weg über einer durchlässigen Basiszelle darf ohne weiteren Nachweis auch nicht allein anhand der A8-Deckung aussortiert werden.

Reproduktion der Stichprobe: DATs mit `llb.dat.archive.DatArchive` nur lesen. Für die Schichttabelle und das Basisraster wurden die Lesefunktionen `layer_tables`, `base_grid`, `material_row_tail` aus `experimente/weltkarte/3d/build_boden.py` mit Originalrecords verwendet; Szenen und Quellen wurden anhand der genannten Offsets gezählt. Die SHA-256 der drei entpackten Landschaftsrecords in Reihenfolge Wald / Wiese / Stadt sind `1c6e2460b1b75ddd5732c8ca6a517afd37c625ace4f775a32310c04935ded0d3`, `6b8d1ab8e7b1a50fbdea24f3523de4b2a132a583cea71d43acdc0ac1994ad34b`, `f408b476af8a5c396ac533ef402044706bc50d41b61da945a9abc8040c3344ce`.
*** End Patch
