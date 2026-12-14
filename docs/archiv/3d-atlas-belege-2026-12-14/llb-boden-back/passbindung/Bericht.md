# Gelände: Vorlagen, Pass-Records und Bree

## 1. Welche Kette lässt sich auflösen?

**Für alle 194 Namen ist `Vorlagenname → 0x2B-Shader-Record` direkt belegt.** Das Kopf-Tableau von `0x28000002` wurde bisher um ein 32-Bit-Wort versetzt gelesen: Der Schlüssel steht **vor** der DID. Die 194 Ziele sind andere Records als die neun mit den Triplanar-/Schneekonstanten. Für diese neun ist wiederum **`0x20-Eintrag → 0x2B-Shader + 0x30-Parameterrecord`** nachweisbar. Zwischen beiden Zuordnungen ergibt sich keine belastbare Brücke, auch kein ausgewählter Permutationsindex. Zwei vollständige Beispiele der verlangten Kette sind deshalb nicht möglich; unten stehen zwei vollständig aufgelöste Direktzuordnungen und zwei konkrete Pass-Teilketten.

Alle Offsets sind relativ zum entpackten Record; Mehrbyte-Werte sind Little Endian. Quelle ist jeweils `client_general.dat`, außer beim ausdrücklich genannten Zellrecord.

### Korrektur des Kopf-Tableaus

| Recordbereich | Befund |
|---|---|
| `28000002 +0x000F` bis vor `+0x0C27` | 387 Zeilen à 8 B `<u32 Schlüssel, u32 DID>`. Alle 387 Schlüssel passen eindeutig zur Namenstabelle. |
| `+0x0C27` bis vor `+0x0C2A` | `05 81 84`; steht zwischen den Tabellen. |
| `+0x0C2A` bis vor `+0x65FA` | 388 Namenseinträge `<u32 Schlüssel, u8 Länge, ASCII-Name>`. Der zusätzliche Name ist Schlüssel `0`, `Undef`: `00 00 00 00 05 55 6e 64 65 66`. |

Die Feldreihenfolge bestätigt ein Kontrollrecord mit anderer Bedeutung: `28000008 +0x000F` enthält `01 00 00 00 00 00 00 0f`, also Schlüssel `1` → `0F000000`; Schlüssel `1` heißt in seiner Namenstabelle `Eriador`, und `0F000000 +0x04` enthält die Regionsnummer `1`. Die ab `+0x001B` gelesenen Zeilen verbinden dagegen jede DID mit dem Schlüssel **der folgenden** Zeile. So landete `20000000` beim Overlay `000000A0`: Bei `28000002 +0x057F` steht tatsächlich `9f 00 00 00 00 00 00 20`, und `+0x2D0E` nennt für `9F` **`DungeonAppearanceTable`** (`9f 00 00 00 16`, dann der Name). Erst bei `+0x0587` steht `a0 00 00 00 e9 07 00 2b`, also `000000A0 → 2B0007E9`.

### Zwei direkte Zuordnungen mit PS-Slots

| Schritt | Basis: `Render_Mat_Terrain_XYProj_ColorTexSRT` | Overlay: `Render_Mat_Terrain_Overlay_XYProj_ColorTexSRT_OpacityAlphaTex` |
|---|---|---|
| Namensschlüssel | `28000002 +0x2BD9`: `94 00 00 00 25`, danach 37 Namensbytes | `28000002 +0x12C3`: `25 00 00 00 3d`, danach 61 Namensbytes |
| Schlüssel → DID | `+0x0537`: `94 00 00 00 32 07 00 2b` → `2B000732` | `+0x0157`: `25 00 00 00 68 07 00 2b` → `2B000768` |
| Ziel und erster gefundener `ps_2_0`-Block mit CTAB | `+0x0000`: `32 07 00 2b`; `+0x158C`: `00 02 ff ff fe ff 51 00 43 54 41 42` | `+0x0000`: `68 07 00 2b`; `+0x18EC`: `00 02 ff ff fe ff 6f 00 43 54 41 42` |
| Register aus der D3D9-Constant-Table | `+0x15C8`: `90 00 00 00 03 00 00 00 01 00 00 00` → `Sampler_Color` in `s0`, Name bei `+0x1628`. `+0x15B4` → `Sampler_BakedShadow` in `s1`. | `+0x193C`: `d8 00 00 00 03 00 01 00 01 00 00 00` → `Sampler_OpacityAlpha` in `s1`, Name bei `+0x19D0`. `+0x1928` → `Sampler_Color` in `s0`; `+0x1914` → `Sampler_BakedShadow` in `s2`. |
| `0x20`-Record und gewählter Permutationsindex | Keine direkte `0x20`-Referenz auf diese DID; Index offen. | Keine direkte `0x20`-Referenz auf diese DID; Index offen. |

Die CTAB-Zuordnung verwendet je Zeile den relativen Namensoffset, Registerset `03 00` (Sampler), Registernummer und Registeranzahl. Beim Overlay beispielsweise `0x18F8 + 0xD8 = 0x19D0`, Register `01 00`, Anzahl `01 00`. Das Register gilt für **diesen** Pixelprogrammblock. Das ist kein Nachweis, welche konkrete Textur der Client bindet oder welches Programm er zur Laufzeit auswählt.

### Pass-Teilketten zu den neun anderen Shader-Records

| `0x20`-Eintrag | Direkte DID und Stage | Inhalt des zugehörigen `0x30`-Records |
|---|---|---|
| `200031DD +0x001E` | `cd 09 00 2b ae 91 00 30` → `2B0009CD` und `300091AE` | `+0x0008`: `b9 0b 00 00 b8 0b 04 00 00 00 d8 2f 00 40 00 00 00 00 00`. Schlüssel `0x0BB9`, Typ `0x0BB8`, 4-Byte-Wert `40002FD8`. |
| `200033CD +0x0046` | `c7 09 00 2b 45 9f 00 30` → `2B0009C7` und `30009F45` | `+0x0008`: `b8 0b 00 00 b8 0b 04 00 00 00 09 30 02 40 00 00 00 00 00`. Schlüssel `0x0BB8`, Typ `0x0BB8`, 4-Byte-Wert `40023009`. |

`30009F45` ist zudem bei `200033CC +0x0022` derselbe Parameterrecord neben **`2B000A0A`** (`200033CC +0x001E`: `0a 0a 00 2b 45 9f 00 30`). Ein `0x30`-Record kann also für mehrere Shader verwendet werden. Eine `0x30`-DID allein identifiziert weder Shader noch Permutation. In `2B0009CD` und `2B0009C7` liegen ab `+0x001E` ähnliche Zeilen (u. a. `00 0a 00 b8 0b 00 00 00 00 00 00 00` und ab `+0x002A` dieselbe Folge mit `01` an Byte 5); der Zähler allein verbindet keinen Pass mit einem bestimmten Programm.

Die Fenstersuche in allen **4.359** `0x20`-Records suchte auch ohne Ausrichtungsannahme nach den 194 direkt benannten Shader-DIDs und den neun anderen. Ergebnis: kein Treffer für die 194; für alle neun auflösbare Paare, jeweils `Shader-DID` direkt vor vorhandener `0x30`-DID. Beispiele und Zahl der `0x20`-Records je Shader:

| Shader | Zahl | Beispiel: Record + Shader-Offset → Stage |
|---|---:|---|
| `2B0009C7` | 3 | `200033CD +0x46 → 30009F45` |
| `2B0009CD` | 5 | `200031DD +0x1E → 300091AE` |
| `2B0009D1` | 13 | `200032EC +0x82 → 3000A66C` |
| `2B0009D8` | 1 | `2000323F +0x1E → 3000545F` |
| `2B0009DD` | 3 | `20003254 +0x1E → 300093F0` |
| `2B000A0A` | 2 | `200033CC +0x1E → 30009F45` |
| `2B000A0B` | 1 | `200032EC +0x636 → 30009CDD` |
| `2B000A1D` | 49 | `20001C28 +0x4A → 30002EB1` |
| `2B000A96` | 1 | `20003552 +0x1E → 3000A801` |

Keiner der neun Werte kommt überhaupt als zusammenhängende DID in `28000002` vor. Ein konkreter Treffer auf einen der neun liegt dagegen in der benannten `DungeonAppearanceTable`, `20000000 +0x056B`: `c7 09 00 2b b7 8e 00 30` → `2B0009C7 + 30008EB7`. Ein Treffer in `0x20` belegt daher auch keine Nutzung für eine offene Landschaft. Ausgeschlossen sind die alte versetzte Tabellenzuordnung, eine direkte DID-Kette über `0x20` für die 194 sowie die Deutung einer Stage-DID als eindeutiger Shader-/Permutationsschlüssel. Ein weiterer indirekter Verweis oder eine Auswahl in der Engine bleibt möglich.

## 2. Opazitäts-Overlay oder Neigung?

Die vollständige [Zuordnungstabelle](Vorlagen.tsv) nennt alle 194 Vorlagen mit Namensschlüssel, beiden Tabellenoffsets, Rohbytes, Shader-DID und `_OpacityAlphaTex`-Kennzeichen. **96** tragen sowohl `_Overlay_` als auch `_OpacityAlphaTex`, und alle 96 zugeordneten Shader enthalten `Sampler_OpacityAlpha` bereits in ihrem ersten oder letzten 16-KiB-Fenster. Die anderen **98** haben keinen der beiden Namensteile; in denselben Suchfenstern findet sich bei ihnen auch kein solcher Samplername. Davon sind 96 projektionsbezogene Vorlagen und zwei `DepthComplexity`-Vorlagen. Damit sind die 96 Alpha-Overlay-*Vorlagen* identifiziert; die Tabelle klassifiziert keine tatsächlich ausgeführten `0x20`-Pässe.

- **Texturgetriebener Fall:** Im GLSL von `2B000768`, PS ab `+0x1A500`, wird der Opazitätssampler ausgelesen (`+0x1A778`: `ps_r2 = texture2D(ps_s1, ps_r2.xy);`); `+0x1A7B2` vergleicht `ps_r2.w` mit der Schwelle, `+0x1A83B` verwirft das Fragment entsprechend. Bei `+0x1A892` fließt der gesampelte Alpha-Kanal skaliert in die Ausgabe ein. Die Samplerliste vor diesem GLSL-Block (`Sampler_OpacityAlpha` bei `+0x1A4D4`) und die oben gezeigte D3D9-CTAB stützen die Zuordnung. Das belegt Textursteuerung in diesem Programm; ein konkreter Hardware-Blendstate ist daraus nicht ableitbar.
- **Neigungsgetriebener Fall:** Die Vorarbeit zum separat identifizierten `2B0009C7` (GLSL-PS `+0x1197FE`) belegt `mix` mit einem aus der aufwärts gerichteten Normalkomponente und `c_SnowBlending*` berechneten Faktor. Das ist ein anderer nachweisbarer Mischpfad; er lässt sich keiner der 194 Namen über die untersuchten Records zuweisen. Aus dem Namen ohne `_OpacityAlphaTex` folgt nicht „mischt nach Neigung“.

## 3. Welche Vorlagen verwendet Bree/Breeland?

**Keine konkrete der 194 Vorlagen ist für Bree/Breeland nachgewiesen.** Belegbar ist die Kette von der Weltregion und dem Gelände zu **Schichtmaterial und Maske**:

| Stelle | Bytes und Auflösung |
|---|---|
| Eriador `0F000000 +0x006A` | `01 00 01 00 00 00 00 19` → Regions-Materialtabelle `19000000`. Diese Weltregion umfasst Bree, ist aber keine Breeland-spezifische Auswahl. |
| `19000000 +0x00F9` | `01 00 00 00 19`, dann `Ground_Grass_Green_Yellow` (Material-ID 1); Diffuse-DID bei `+0x011B`: `09 11 00 40` → `40001109`. |
| `client_cell_1.dat`, Gelände `80017A76` (bx 122/by 118), `+0x1175` | `01 00 00 00 08 ee 00 41 00 0a 0e 9a 06 00 00 41 04`: Schichtmaterial `1`, Maske `4100EE08`, Flags `0`, Dreiecksstart 3.594, 1.690 Dreiecke, Vertexbereich 0–1.088. Die Vorarbeit identifiziert die Maske als A8. |

Die Bytefolgensuche in den fünf `0x19`-Tabellen fand weder eine der 203 Shader-DIDs noch die damit gefundenen Stage-DIDs. Der einzige scheinbare `0x20`-Treffer war `20000000` (3/13/7/7/31 Vorkommen): jeweils die letzten drei Bytes der kleinen Material-ID plus das Längenbyte `0x20` des Namens. Beispiel `19000000 +0x3F35`: `43 00 00 00 20 52 6f 61 64 …` (Material-ID 67, Länge 32, `Road…`); der scheinbare Treffer beginnt bei `+0x3F36`. Das ist keine Referenz. Ein kurzer Vorlagenschlüssel ohne Typmarker wäre ein anderes Format und ist dadurch nicht ausgeschlossen.

Wenn eine **globale regionale** Auswahl im DAT gespeichert ist, müsste sie im Regionsrecord `0F000000` oder in einer von ihm referenzierten Tabelle liegen; `19000000` ist der naheliegende, aber für direkte DIDs ausgeschlossene Kandidat. Für eine **pro Schicht oder Landblock** gespeicherte Auswahl müsste sie im Zellrecord `0x8001xxyy` (für das Beispiel `80017A76`) bzw. einem von dort erreichten Record liegen. Die bekannte Schichtzeile trägt keinen ausgewiesenen Vorlagenschlüssel. Falls die Engine die Vorlage aus Schichtdaten, Features und Grafikpfad erzeugt, gibt es unter Umständen keinen DAT-Record mit dieser Zuordnung. Ohne einen statisch belegten Selektor oder eine Aufzeichnung der Bindung pro Draw ist die Auswahl nicht entscheidbar. Die Verbindung „Bree-A8-Maske → `Sampler_OpacityAlpha`“ liegt nahe, ist jedoch nicht nachgewiesen.

### Belegt / plausibel / offen

- **Belegt:** 194 direkte Namens-/Shader-Zuordnungen; 96 davon mit Opazitätssampler im zugeordneten Shader; konkreter Register- und Textursteuerungsnachweis am XY-Overlay. Die neun anderen Shader stehen in `0x20`-Einträgen neben `0x30`-Records. Bree hat Schichtmaterialien und A8-Masken.
- **Plausibel:** Die Engine kann A8-Schichtmasken in die Alpha-Overlay-Vorlagen binden. Eine Schicht-/Renderpfad-Auswahl im Clientcode würde erklären, warum keine der 194 DIDs direkt in `0x20` steht. Die Daten reichen nicht, um diese Erklärung zu bestätigen.
- **Offen:** Ob eine indirekte Vorlage–Pass-Brücke zu den neun Records existiert; tatsächlicher Permutationsindex, Stage-/Texturbindung pro Draw und konkrete Vorlagen in Bree/Breeland.

[Prüfskript](probe_passbindung.py): `python3 ~/.cache/llb-boden-back/passbindung/probe_passbindung.py --table`. Es liest die DATs in Recordfenstern, verwendet keine Laufzeitdaten und schreibt die TSV neben das Skript. Die Breeland-Schicht- und Neigungsbefunde stützen sich ergänzend auf `../licht-masken/Bericht.md`, `../licht-und-gras/Bericht.md` und die Shader-Dokumentation im Worktree unter `experimente/weltkarte/3d/poc-live/shader/README.md`.

`git status --short --branch` vor und nach der Prüfung identisch: `experiment/weltkarte`, dieselben zehn bereits geänderten und fünf nicht versionierten Einträge. Bericht, Skript und TSV liegen außerhalb des Worktrees.
