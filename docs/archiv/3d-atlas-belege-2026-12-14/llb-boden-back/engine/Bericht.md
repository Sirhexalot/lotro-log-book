# Wie der LOTRO-Client die Gelände-Render-Vorlage auswählt

13.12.2026 · Lesende Prüfung des installierten Clients. Die Funktionsadressen unten beziehen sich auf `lotroclient.exe` (Win32, `5004.0071.5497.4027 lotro_live`); `+0x…` vor einer EXE-Adresse ist ein **Dateioffset**, `VA` die statische virtuelle Adresse. DAT-Offsets sind relativ zum entpackten Record. Die Hashsuche schließt auch den Win64-Client und die installierten Grafikkerne ein.

**Durchbruch: Möglichkeit (c) ist im Win32-Geländepfad belegt.** `LandscapeMesh` setzt aus der Projektion und sieben Laufzeitmerkmalen eine Zahl zusammen. Eine im Programm aus 192 Aufrufen aufgebaute Tabelle übersetzt diese Zahl in einen numerischen Vorlagenschlüssel. **Alle 192 Werte sind exakt die Schlüssel der 192 projektionsbezogenen `Render_Mat_Terrain_*`-Vorlagen** in `0x28000002`; die zwei verbleibenden Tiefenkomplexitätsvorlagen werden im Gelände-Diagnosepfad als unmittelbare Schlüssel geladen. Die Vorlagennamen müssen dem Programm nicht bekannt sein. `0x19` speichert keinen nachgewiesenen fertigen Vorlagenindex; der Client hasht für diesen Pfad keinen Vorlagennamen.

## (c) Belegt: Merkmale → Selektor → numerischer Vorlagenschlüssel

Die Quelldatei `…/src/engine/client/render/landscape/LandscapeMesh.cpp` steht bei EXE `+0x11F8D30`; die Routine ab VA `0xC397D0` verweist mehrfach darauf. Das relevante Verzweigungsziel ist VA `0xC3A7AB` (u. a. Sprung bei `+0x839389`/VA `0xC39F89`). Es gibt einen anderen Zweig ab VA `0xC39FB4`; hier wird ausschließlich der Zweig belegt, der die benannten Vorlagen auswählt.

| EXE-Dateioffset | VA | Beleg |
|---|---|---|
| `+0x839829` | `0xC3A829` | Aufruf der Initialisierung bei VA `0xC3E660` für die Tabelle bei `[0x01B7EC54]`. |
| `+0x83DA60…+0x83EF11` | `0xC3E660…0xC3FB11` | 192 Aufrufe an `0xC41A60`: je neun gestapelte Argumente; Vorlagenschlüssel, Projektion und sieben 0/1-Werte in Push-Reihenfolge. 192 verschiedene Selektoren und ebenso viele verschiedene Vorlagenschlüssel. |
| `+0x840E60` | `0xC41A60` | Einfügen: packt Projektion und die sieben Werte in ein 16-Bit-Wort, erweitert es auf 32 Bit und speichert diesen Selektor im Knoten bei `+0`; speichert den übergebenen 32-Bit-Vorlagenschlüssel bei `+8` (`+0x840EF4`/`+0x840EFD`). Ein kurzer `push imm8` für kleine Konstanten ist nur die Kodierung der Instruktion; der Wert wird als 32-Bit-Argument übergeben. |
| `+0x83982E…+0x83987F` | `0xC3A82E…0xC3A87F` | Auswahl: liest die Projektion aus `[ebx+0xA4]`, packt die sieben lokalen Bytes per Schieben/ODER in dieselbe 16-Bit-Struktur und erweitert das Ergebnis auf 32 Bit. |
| `+0x839896` / `+0x8398B0` / `+0x8398C3` | `0xC3A896` / `0xC3A8B0` / `0xC3A8C3` | Numerisches Bucketing (`Selektor modulo Bucketzahl`), Vergleich des vollständigen Selektors mit dem Knoten, Laden des Vorlagenschlüssels aus Knoten `+8`. Die Hashtabelle verarbeitet **die gepackte Zahl**, keinen Text. |
| `+0x8398D5…+0x8398DE` | `0xC3A8D5…0xC3A8DE` | Aufruf des Ressourcenpfads `0x7E5AC0` mit den Argumenten `(Schlüssel, 0x0F, 0x51)`. Dieser reicht den Schlüssel bei VA `0x7E5AE0` virtuell weiter. Der beobachtete Provider (`vtable +0x30 → 0x7E5C20`) ruft für seine Tabelle einen **numerischen** Bucket-/Schlüsselvergleich auf (`0x7E5260`, `cmp [eax],esi` bei `0x7E5281`, Wert aus Knoten `+8` bei `0x7E52B5`). |

Die DAT-Auflösung ist über die **192/192 exakten Schlüssel** und die beiden Diagnoseaufrufe abgesichert: `0x28000002` enthält `<u32 Schlüssel, u32 Shader-DID>` und separat die Namen. Der Code zum Einlesen *dieses konkreten Records* in den Provider wurde nicht bis zu seinem Aufruf zurückverfolgt. Vollständige bytegenaue Zuordnung aller 192 Aufrufe: [Selektor.tsv](Selektor.tsv), reproduziert mit [probe_selector.py](probe_selector.py). Die anderen zwei Schlüssel sind `0x165` (`DepthComplexity_Blackout`, `2B00053D`) und `0x166` (`DepthComplexity`, `2B00053C`), als `push` bei `+0x83FFED` und `+0x840126` vor Aufrufen derselben Routine mit `0x0F, 0x51`.

```text
selektor = (projektion << 7) | (b6 << 6) | … | (b1 << 1) | b0
projektion: 1 = XZ, 2 = YZ, 3 = XY (je 64 Einträge)
Bits 6..0 zur Laufzeit: [ebp+2F], [ebp+1A], [ebp+1B], [ebp+07],
                       [ebp+13], [ebp+12], [ebp+37]
```

Aus dem vollständigen Join: Bit 6 entspricht in 96/96 Fällen `_EmissiveGlow`, Bit 5 in 96/96 `_BakedLightTex`, Bit 4 in 96/96 `_Overlay_` plus `_OpacityAlphaTex`; das jeweilige Token fehlt bei Bitwert null. Bit 2 steht in allen 120 Zeilen mit Normal-Slot und nur dort; Bit 3 unterscheidet dort `TSNormalAndGlossTexSRT` von `TSNormalTexSRT`. Bits 1 und 0 unterscheiden abhängig von den Normalmerkmalen die Farbslots `Color`, `ColorAndGloss` und `ColorAndOpacity`. Die Folge korreliert nicht nur mit Namen: Bit 2 wird im Code tatsächlich erst gesetzt, wenn die Ressource des Objektfelds `[ebx+0xE4]` geladen ist und die vorangehenden Bedingungen erfüllt sind (VA `0xC39988…0xC39A2A`). Bit 4 kommt aus einer Laufzeitprüfung auf vorhandenen, nicht auf den Standardwert gesetzten Eingang und verfügbare weitere Kapazität (VA `0xC397FF…0xC39818`). Bit 6 wird beim erfolgreichen Laden der Ressource aus `[ebx+0xE8]` gesetzt (VA `0xC39ADC…0xC39B3C`). Der Zweig selbst hängt ebenfalls an Laufzeitzustand (VA `0xC39F80…0xC39FAE`).

Kontrollbeispiele aus den Originalbytes:

| Merkmale im Selektor | Push im Programm | `28000002`-Kopf → Shader |
|---|---|---|
| `0x180`: XY, keine Zusatzmerkmale | `+0x83DA61`: `68 94 00 00 00` | Schlüssel `0x094` bei `+0x0537` → `2B000732`, `Render_Mat_Terrain_XYProj_ColorTexSRT` |
| `0x184`: XY, Normal-Slot | `+0x83DA96`: `68 93 00 00 00` | Schlüssel `0x093` bei `+0x052F` → `2B0006FB`, `…XYProj_ColorTexSRT_TSNormalTexSRT` |
| `0x190`: XY plus Alpha-Overlay | `+0x83DF77`: `6A 25` | Schlüssel `0x025` bei `+0x0157` → `2B000768`, `…Overlay_XYProj_ColorTexSRT_OpacityAlphaTex` |
| `0x194`: XY plus Alpha-Overlay und Normal-Slot | `+0x83DFA9`: `6A 71` | Schlüssel `0x071` bei `+0x03D7` → `2B000759`, `…Overlay_XYProj_ColorTexSRT_TSNormalTexSRT_OpacityAlphaTex` |

`0x20 → 0x2B + 0x30` bleibt ein belegter, separat beobachteter DAT-Pfad für die neun Shader mit Triplanar-/Schnee-Konstantensatz. Er erklärt **nicht** die hier gefundene Auswahl der 192 Vorlagen; die Vorarbeit fand keine der 194 Vorlagen-DIDs als direkten Verweis in den `0x20`-Records. Offen bleiben konkrete Shader-Permutationen und Textur-/Stage-Bindungen nach der Auswahl sowie die Details des alternativen Zweigs.

## (a) Ausgeschlossen als direkter Spalten-Lookup für diesen Auswahlpfad

[probe_dat.py](probe_dat.py) liest die fünf `0x19`-Tabellen und validiert die Zeilengrenzen. Untersucht: **4.843 Zeilen** (`1098/1236/620/1422/467`), davon 165 mit 126 statt 90 Byte nach dem Namen. Getestet wurden Little-Endian-`u8`, `u16` und `u32` an jedem möglichen Tail-Offset und die **exakte** Schlüsselmenge (194 Werte, `0x005…0x2C5`, keine zusammenhängende Spanne). Alle Offsetangaben hier sind dezimal relativ zum Ende des Materialnamens.

- `+40`, `+45`, `+66`, `+86`: **kein einziger 32-Bit-Schlüsseltreffer**. In Eriador ist `+40` ein Bündel kleiner Bytes, `+45` liefert viele Float-Muster (z. B. `0x3DCCCCCD` = 0,1), `+66` ist die Normaltextur-DID oder null, `+86` liefert u. a. `0x41000000` = 8,0. Kurze Überschneidungen sind bei Ausschnitten dieser Werte zu erwarten.
- Über alle Offsets ist `+0` die stärkste scheinbare Übereinstimmung, in Eriador `128/1098` u32-Treffer. Das ist das schon bekannte aufsteigende Feld für Schichttiefe/-reihenfolge: jeder der 128 Treffer kommt einmal vor. Die übrigen Eriador-u32-Felder treffen höchstens zwei verschiedene Vorlagenschlüssel pro Offset. Beispiel `+53`: `1052/1098` Zeilen treffen nur **zwei** Schlüssel; bei Bree trifft derselbe Ausschnitt `0x80` bei flachem Gras wie bei Klippen, was beide zu einem bestimmten YZ-Overlay mit Opazität und Normal-Slot erklären würde. Der Code liest den Vorlagenschlüssel tatsächlich aus der Programmtabelle.
- Rohstatistik und kontrollierbare Beispielpositionsangaben: [Materialfelder.tsv](Materialfelder.tsv), [DAT-Auswertung.txt](DAT-Auswertung.txt), [Bree-Materialien.tsv](Bree-Materialien.tsv). Kurze Feldwerte können zu den Auswahlmerkmalen beitragen; daraus wird kein direkter Vorlagenindex.

## (b) Kein Namenshash-Lookup: Rohbyte-Suche und positiver Gegenbeleg

[probe_pe.py](probe_pe.py) berechnet FNV-1a-32, CRC32 und DJB2 (Start 5381, Addition) für sämtliche 194 ASCII-Namen, unverändert sowie mit Groß- und Kleinschreibung, ohne NUL-Terminator. Suche mit beiden Byteordnungen, auch an nicht ausgerichteten Offsets, in beiden EXEs, sieben Grafikkernen und `Lotro.gdf.dll`. Alle Werte in [Hashes.tsv](Hashes.tsv), alle Treffer und Offsets in [PE-Treffer.tsv](PE-Treffer.tsv).

- Originalnamen: **0 FNV-1a-, 0 DJB2-Treffer**; CRC32 nur drei Fundstellen für zwei Namen. Win32 `+0x3BDDB9` und `+0x517821`: zweimal `8B 11 8D 44` (`0x448D118B`, Bytes einer Instruktionsfolge). Win64 `+0x198010D`: `15 0F 98 01` (`0x01980F15`), ungerade Adresse in `.rdata`. Keine Treffer in den Grafikkernen. Sieben weitere Einzelstellen stammen aus Case-/Endian-Varianten. Keine Reihe oder Vergleichslogik mit Namenhashes. Die nachgewiesene 192er-Tabelle benutzt stattdessen die unveränderten DAT-Schlüssel.
- Scheinbarer Shader-DID-Treffer: Win32 `+0xAC52C8` überlappt `68 07 00 2B 01`, die Instruktion ist `push 0x012B0007` (VA `0xEC5EC8`), **keine** Konstante `0x2B000768`. Analog `+0xAC52EA` (`push 0x012B000A`). Das erklärt, warum Rohbyte-Treffer allein kein Nachweis sind. Die gesondert gesuchten Reihen aufeinanderfolgender kleiner Schlüssel sind nicht der Selektor; dessen Einträge stehen als Argumente ungerollter Funktionsaufrufe in `.text`.

## Konsequenz für Bree (`80017A76`, bx 122/by 118)

Ein Bree-Block hat **mehrere** Materialschichten mit eigenen Eingängen. Bei `+0x1160` stehen 13 Schichtzeilen; Material `0` (`Bottom_Layer_Grass_Farmland`) hat keine eigene A8-Maske, Material `1` (`Ground_Grass_Green_Yellow`, 1.690 Dreiecke) hat `4100EE08`. Letzteres hat in `19000000` Diffuse `40001109` und keinen Normal-DID bei Tail `+66`. Die nachgewiesene Rechenregel erlaubt eine exakte **bedingte** Aussage: Wenn der Win32-Client für diese Schicht den nachgewiesenen Zweig mit XY-Projektion, aktivem Overlay und ohne weitere Selektormerkmale nimmt, ist der Selektor `0x190`, also `0x025 → 2B000768`. Ein XY-Grundpass ohne Zusatzmerkmale ergibt `0x180 → 0x094 → 2B000732`. Das sind nachvollziehbare Vorlagenkandidaten, keine beobachteten Draws. Eine A8-Schichtmaske im Block allein setzt das Overlay-Bit noch nicht nachweislich; auch die anderen Laufzeitbedingungen und die Wahl des Zweigs sind nicht bloß die Block-ID. **Offline ist jetzt die Stufe „bekannte Merkmale → genaue Vorlage/DID“ vollständig gelöst.** Für „genau diese Vorlage beim aktuellen Bree-Draw“ fehlen die tatsächlichen Merkmalswerte und der aktive Zweig der jeweiligen Grafik-/Pass-Konfiguration; für Win64 wurde der Selektor hier nicht separat disassembliert.

## Engine- und Versionsbelege

Die eingebetteten Versionsressourcen bezeichnen die Grafikkerne ausdrücklich als **Turbine Engine**; der Client enthält den eigenen `src/engine/client/render/landscape/`-Pfad. **G3** ist die Bezeichnung aus dem Vorbefund; die hier ausgelesenen Ressourcen weisen keine separate „G3“-Versionsnummer aus. Die Windows-Spieldefinition, Projektkennung und Backend-Versionen sind drei verschiedene Angaben.

- `ProjectVersion`: ASCII `120` bei `+0x0`, ohne Zeilenende.
- `Lotro.gdf.dll`: `Game Definition File`, `The Lord of the Rings Online™`, Datei/Produkt `2.0.0.0` (`VS_FIXEDFILEINFO` bei `+0x14B3C0`), `Turbine, Inc.` im Signaturbereich bei `+0x14EDF1`.
- `lotroclient.exe`: `5004.0071.5497.4027 lotro_live`, Win32, Standing Stone Games, LLC., Versionsstruktur `+0x179CF64`.
- `x64/lotroclient64.exe`: `5004.0071.5497.4027 lotro_live`, Win64, Standing Stone Games, LLC., `+0x1F80D64`.
- `D3D10GraphicsCore.dll`: `1.1.12 lotro_dev`, Win32, Turbine Engine D3D10 Graphics Core, `+0x2E8C8`.
- `D3D11GraphicsCore.dll`: `1.1.12 lotro_dev`, Win32, Turbine Engine D3D11 Graphics Core, `+0x2B6C8`.
- `OpenGLGraphicsCore.dll`: `1.1.12 lotro_dev`, Win32, Turbine Engine OpenGL Graphics Core, `+0x2ACC8`.
- `NullGraphicsCore.dll`: `1.2.17 lotro_dev`, Win32, Turbine Engine NULL Graphics Core, `+0x1ACC8`.
- `x64/D3D10GraphicsCore.dll`: `1.1.12 lotro_dev`, Win64, Turbine Engine D3D10 Graphics Core, `+0x482C8`.
- `x64/D3D11GraphicsCore.dll`: `1.1.12 lotro_dev`, Win64, Turbine Engine D3D11 Graphics Core, `+0x44CC8`.
- `x64/OpenGLGraphicsCore.dll`: `1.1.12 lotro_dev`, Win64, Turbine Engine OpenGL Graphics Core, `+0x43CC8`.

Originalfelder: [PE-Auswertung.txt](PE-Auswertung.txt). Gezielt disassemblierte Stellen: [Selektor.txt](Selektor.txt), [Selektor-Initialisierung.txt](Selektor-Initialisierung.txt), [Selektor-Einfuegen.txt](Selektor-Einfuegen.txt), [Lookup-Aufrufe.txt](Lookup-Aufrufe.txt), [Provider.txt](Provider.txt). Alle Skripte und Ausgaben liegen im Cache. [Git-Status vorher](git-vorher.txt) und [nachher](git-nachher.txt) sind identisch. Kein Commit, keine Schreibzugriffe im Spielordner und kein Zugriff auf Port 8840.
