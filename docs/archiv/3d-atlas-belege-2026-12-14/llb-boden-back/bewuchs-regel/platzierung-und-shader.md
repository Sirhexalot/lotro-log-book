# Bewuchs: Kandidatenplatzierung und Shader-Permutation

13.12.2026 · Repo `lotro-log-book-weltkarte`, Branch `experiment/weltkarte`. Rein lesende Untersuchung: `objdump` auf der lokalen Win32-`lotroclient.exe` (`5004.0071.5497.4027 lotro_live`, PE-Bildbasis `0x400000`) und `llb.dat.archive.DatArchive` auf den lokalen DATs. Kein Build, kein Server, keine Ports 8840/8843/8844, keine Repo-Änderung. EXE-Adressen sind virtuelle Adressen, DAT-Offsets zählen ab Record-Anfang.

Diese Datei beantwortet genau die zwei im [Umbaubericht](../bewuchs-umbau/Bericht.md) offenen Punkte. Ergebnis vorweg:

- **Frage 1 ist im Mechanismus belegt, in der Saatwurzel nicht.** Der Client benutzt einen reinen Arithmetik-Hash (kein Zeit-, kein Sitzungszufall), einen festen Startwert und eine feste Schrittweite je Quellenzeile, und setzt **je Quellenzeile genau einen** Kandidaten in deren eigenem Rechteck. Eine geschlossene Formel „Blockkoordinate → Kandidatenpunkte“ ist trotzdem nicht rekonstruierbar, weil ein Laufzeitfeld des Blockobjekts in die Saat eingeht und die beiden Zell-Argumente des Hashes im Code nicht bis zur Quelle aufgelöst sind.
- **Frage 2 ist als Familie belegt, die Auswahl der einen Permutation nicht.** Die Frill-Materialien sind acht namentlich benannte Vorlagen (`FrillMaterial_*`) mit acht eigenen Shadern `2B000000`–`2B000007`, nicht `2B0007A6/2B0007D1`. Alpha-Test, Alpha-Quelle, Schwellenwert und Unterscheidungs-Uniforms sind je Variante belegt; welches der acht Programme der Draw Call nimmt, hängt an einer virtuellen Funktion ohne statisch auflösbaren Aufrufer (0xCE21A0).

---

## Frage 1 – Platzierung und Seed

### 1.1 Der Zufall ist ein reiner Arithmetik-Hash (belegt)

`0x8B4BF0–0x8B4C53` ist die einzige Zufallsquelle im Platzierungspfad. Sie enthält **keinen** `call`, keine Zeit, keinen Zustand; drei `int32`-Argumente hinein, ein `float` in `[0,1)` heraus:

```
t  = (A*B) & 0xFFFFFFFF
t  = (t*B) & 0xFFFFFFFF
u  = (B*0xB59AF925) & 0xFFFFFFFF
t  = (t*C) & 0xFFFFFFFF
t  = (t*C) & 0xFFFFFFFF
t  = (t*0x2BD38901) & 0xFFFFFFFF
t  = (t + 0x6B3C5F11) & 0xFFFFFFFF
t  = (t*A) & 0xFFFFFFFF
u  = (u - t) & 0xFFFFFFFF
u  = (u + C*0x62433D7D) & 0xFFFFFFFF
r  = u >> 16                       ; logisch, 16 Bit
H  = float(int32 r) * 1,52587890625e-05   ; 2^-16, Konstante .rdata 0x15A1418
```

Belege: `0x8B4BFC–0x8B4C28` (Multiplikationen/Additionen), `0x8B4C28` (`shr ecx,0x10`), `0x8B4C2B–0x8B4C53` (`fild`/`fmul qword [0x15A1418]`). Weil nur Bit 16–31 des gemischten Worts benutzt wird, liegen die Werte in 65.536 Stufen mit Auflösung 2^-16.

Die Ausgabe wird an drei Stellen im Platzierer `0x8B2380` mit **drei verschiedenen Salts** aufgerufen (`0x8B2450`, `0x8B247C`, `0x8B24AA`):

| Achse | Salt |
|---|---|
| x | `+0x00515E71` |
| y | `+0x0DE876C7` |
| z | `+0x17E0784F` |

Je Achse wird danach zwischen den beiden Eckpunkten der Quellenzeile interpoliert (`0x8B2462–0x8B24D6`: `min + (max−min)·H`, anschließend Multiplikation mit der übergebenen Skalierung). Der Platzierer ist der Fall `mode == 0` des Sprungtableaus `[0x8B2800]`; `mode 7/8` (`0x8B2423–0x8B242B`) setzen dagegen nur die Achsen aus den gespeicherten Werten, `mode 1–6` sind weitere Streumuster.

### 1.2 Die Saat: feste Konstante plus feste Schrittweite (belegt)

Kette: `0x9514D0` (Einstieg, Zelle) → `0x9512B0` (Saat der Zelle) → `0x9557F0` (Szenen-/Quellenabarbeitung) → `0x955530` (Instanz) → `0x94E460` (Prüfungen). Belegte Bausteine:

1. **Zell-Saat** in `0x9512B0`: `[ebp-0x1C] =` bei gesetztem `[Block+0x150]` dessen Wert (`0x9512E3–0x9512F0`), sonst Byte-Summe `u8[+0x8] + u8[+0x9] + u32[+0x4]` plus `0x5` plus `u16[+0xA]` (`0x9512F7–0x95130D`). Die Einträge `+0x8`/`+0x9` sind Geländegruppe und Variante des 17×17-Worts.
2. **Fester Startwert** in `0x9557F0`: `0x923B1 · 0x15A7A50`. Beide Zahlen kommen als Immediate aus `0x951434` und `0x951441`; die Multiplikation steht in `0x95580B`. Ergebnis modulo 2^32: **`0x9B178150`**. Der Wert liegt in `0x95131C`/`0x9513E0` bereits als „Zell-Faktor“ vor.
3. **Schrittweite je Quellenzeile**: `add dword ptr [ebp-0x14], 0x2D41BF19` in `0x95579C`; derselbe Schritt für jede rekursiv aufgerufene Unterszene in `0x955A4D`. `0x2D41BF19` = 759.283.481 (als `float` gelesen 1,1e-11, also **keine** Konstante in Fließkomma-Bedeutung, sondern nur ein Streuschritt).
4. Der Zähler, mit dem die Dichte verglichen wird, ist `x·0x10 + y + x` (`0x955270`), also `17·x + y` über das 17er-Raster.

Damit gilt für die Saat einer Quellenzeile `k` derselben Szenenauswertung:

```
salt(k) = 0x9B178150 + 0x2D41BF19·k   (mod 2^32),  k = laufender Index über alle Quellzeilen
                                                   inkl. der rekursiv aufgerufenen Unterszenen
```

Zell-Saat aus 1.2.1 tritt als eigener Operand hinzu (sie wird als vierter Wert mitgegeben), die drei Achsen-Hashes übernehmen sie zusammen mit `salt(k)` und zwei Zell-Ganzzahlen.

### 1.3 Verteilung und Kandidatenzahl je Zelle (belegt)

- **Genau ein Kandidat je Quellenzeile.** `0x9557F0` läuft über die Quellenliste (`cmp ebx,[esi+0xD8]`, `0x9557A7`); es gibt **keine** Kandidatenschleife, keinen Zähler „n Kandidaten je Zelle“. Jede Quellenzeile erzeugt höchstens eine Instanz, ihr Punkt ist dreiachsig uniform im eigenen Rechteck der Zeile (`+0x01…+0x18`, im Breefields-Gras `(−5,−5,0)–(5,5,0)`, bei `020003A2` 25 Zeilen à 2×2).
- **Zwei unabhängige Tore:** (a) je Zeile `R < p`, `p` bei Zeilenoffset `+0x31` (`0x9555D6` → `0x8B17B0`, Vergleich in `0x8B17DA`); (b) je Instanz `R ≤ Render.FrillDensity` (`0x95531F–0x955345`).
- **Obergrenze je Zelle** = Zahl der Quellenzeilen der aufgelösten Szene samt Unterszenen. Für Breefields `45/05` (`02000040` → `020000E0` 78 Zeilen + `020003A2` 25 Zeilen) sind das **maximal 103** Kandidaten, erwartet `0,75 · (54,6 + 17,5) = 54,075` bei `D = 0,75`. Kein Poisson, kein festes Raster, keine feste Liste.
- Die drei Achsen sind **nicht** unabhängig vom Zellraster, weil die beiden Zell-Ganzzahlen mit in den Hash gehen; sie sind aber unabhängig voneinander gesalzen, also kein gemeinsamer Jitter je Zelle.

### 1.4 Was nicht rekonstruierbar ist (nicht belegbar)

| Fehlendes Stück | Warum es fehlt |
|---|---|
| Wert/Herleitung von `[Block+0x150]` | Laufzeitfeld des Blockobjekts; in den Landschaftsrecords steht es nicht. Ist es gesetzt, ersetzt es die Byte-Summe vollständig (`0x9512F0`). |
| Die beiden Zell-Ganzzahlen des Hashes | Sie werden in `0x9512B0` aus dem Rasterindex abgeleitet und über `0x8B2AA0`/`0x955530` weitergereicht; die Argumentzuordnung im Platzierer (`0x8B2441`: `esi`/`edi`/`ebx`) ist im Disassembly nicht bis zur Quelle eindeutig, weil zwei Stapelrahmen dazwischenliegen. |
| Zahl der Szenenauswertungen je Zelle | Unterszenen können mehrfach aufgerufen werden (belegt: `0200003D` enthält `E0, A2, A2`). Der Index `k` läuft über alle Aufrufe, nicht über die Zeilen der Szene. |

**Ausgeschlossene Kandidaten für die Saat** (jeweils mit Grund):

- *Zeit / Frame / Sitzung*: der Hashpfad enthält keinen `call`; `_time64` ist nur importiert, nicht in diesem Pfad benutzt.
- *Globaler Zufallsgenerator*: `0x8AE9A0`/`0x8AE930` mit den Globals `0x18D1B58`, `0x18D1B5C` und dem 32-Slot-Ring `0x1B74C70` sind ein anderes System (Effekte/Streuung); im Frill-Pfad kommt kein Aufruf dorthin vor.
- *Gleichverteilung je Zelle (ein Jitter pro Zelle)*: widerlegt, drei getrennte Salts je Achse.
- *Poisson / fester Kandidatenvorrat*: widerlegt, ein Kandidat je Zeile, zwei Bernoulli-Tore.
- *Seed = 17·x+y allein*: widerlegt, `17·x+y` ist nur der Rasterindex der Zelle; die Saat entsteht aus Blockfeld/Byte-Summe plus `0x9B178150 + 0x2D41BF19·k`.

Ein Offline-Nachbau kann also **denselben Verteilungstyp** (ein Punkt je Zeile, Rechteck-interpoliert, zwei Bernoulli-Tore) exakt nachbilden, aber **nicht** die konkreten Punkte eines gegebenen Blocks, solange `[Block+0x150]` unbekannt ist. Das ist die eine fehlende Voraussetzung aus Frage 1.

---

## Frage 2 – Shader- und Alpha-Bindung

### 2.1 Die Permutationsfamilie (belegt)

Die Frill-Vorlagen stehen in `client_general.dat:28000002`. Die DID-Tabelle liegt ab `+0x0F` (387 Zeilen à `<u32 Schlüssel, u32 DID>` bis `+0xC27`), die Namenstabelle ab `+0x0C2A` (388 Zeilen `<u32 Schlüssel, u8 Länge, Name>`). Der Namensoffset unten zeigt auf das Schlüsselwort, der Name beginnt 5 Byte später. Acht Namen bilden die Frill-Familie, jeder mit eigenem Shader:

| Schlüssel | Name | Tabellenzeile | Namensoffset | Shader |
|---|---|---|---|---|
| `0x1A` | `FrillMaterial_Opaque_DepthScale_PreLit_Anim` | `+0x0107` | `+0x1105` | `2B000007` |
| `0x2C` | `FrillMaterial_DepthFade_PreLit_Anim` | `+0x0187` | `+0x13BA` | `2B000005` |
| `0x44` | `FrillMaterial_Opaque_DepthScale_PreLit_NoAnim` | `+0x0237` | `+0x173E` | `2B000006` |
| `0x45` | `FrillMaterial_Opaque_DepthScale_PreLit_NoAnim_Alpha` | `+0x0247` | `+0x1792` | `2B000002` |
| `0x73` | `FrillMaterial_DepthFade_PreLit_NoAnim` | `+0x03EF` | `+0x21C4` | `2B000004` |
| `0x74` | `FrillMaterial_Opaque_DepthScale_PreLit_Anim_Alpha` | `+0x03FF` | `+0x2247` | `2B000003` |
| `0x7C` | `FrillMaterial_DepthFade_PreLit_Anim_Alpha` | `+0x0477` | `+0x2685` | `2B000001` |
| `0x8C` | `FrillMaterial_DepthFade_PreLit_NoAnim_Alpha` | `+0x04FF` | `+0x2A84` | `2B000000` |

Die Permutationsfrage ist damit **nicht** „`2B000001` oder `2B0007A6/2B0007D1`“, sondern „Opaque/DepthFade × Alpha/Vertex-Alpha × Anim/NoAnim“. `2B0007A6` und `2B0007D1` sind die **Materialien der Quellmeshes** (`310006BD`, `31005475`): sie enthalten **kein** `c_OpacityFogProperties` (0 Treffer) und **kein** `c_ReactiveFrillConfig`, dafür 244 Treffer `c_AlphaTestThreshold` mit gespeichertem Standard **0,9** (Float bei `Länge−28`, `66 66 66 3F`). Sie zeichnen die Quelle, nicht den Frill-Pass. Die frühere Formulierung „die Quellshader sind 2B0007A6/7D1“ bleibt richtig; die Aussage „der Frill-Pass zeichnet mit ihnen“ ist widerlegt.

### 2.2 Unterscheidende Uniforms und Alpha-Test je Variante (belegt)

Zählung der Namen im jeweiligen Record (Anzahl der Treffer im entpackten Record) und gespeicherter Schwellenwert bei `Länge−28`:

| Shader | `c_AlphaTestThreshold` | `c_Time` | `c_ReactiveFrillConfig` | `c_OpacityFogProperties` | `c_DistanceFog*` | Schwellenwert |
|---|---:|---:|---:|---:|---:|---:|
| `2B000000` DepthFade/NoAnim/Alpha | 16 | 0 | 0 | 18 | 54 | **0,10** |
| `2B000001` DepthFade/Anim/Alpha | 16 | 18 | 18 | 18 | 54 | **0,10** |
| `2B000002` Opaque/NoAnim/Alpha | 16 | 0 | 0 | 18 | 54 | **0,60** |
| `2B000003` Opaque/Anim/Alpha | 16 | 18 | 18 | 18 | 54 | **0,60** |
| `2B000004` DepthFade/NoAnim | 0 | 0 | 0 | 17 | 51 | (0,10, unbenutzt) |
| `2B000005` DepthFade/Anim | 0 | 17 | 17 | 17 | 51 | (0,10, unbenutzt) |
| `2B000006` Opaque/NoAnim | 0 | 0 | 0 | 17 | 51 | (0,90, unbenutzt) |
| `2B000007` Opaque/Anim | 0 | 17 | 17 | 17 | 51 | (0,90, unbenutzt) |

Die Unterscheidung ist damit sauber: **`_Alpha`-Varianten** prüfen Textur-Alpha gegen `c_AlphaTestThreshold` (Name in `.rdata` `0x15F53FC`, Uniform-Name im Record ab `+0x1BAC`/`+0x2652`/`+0x37C2`/`+0x4C45`), **Varianten ohne `_Alpha`** prüfen Vertex-Alpha vor dem Textursample, **`_Anim`** bindet `c_Time` (`.rdata` `0x15F4788`) und `c_ReactiveFrillConfig` (`.rdata` `0x15F5864`), **`DepthFade`** zusätzlich `c_OpacityFogProperties` und die Distanznebel-Uniforms.

Der Fragmenttest im GLSL (identisch in `2B000001` ab `+0x39BF` und `2B000003` ab `+0x39DB`):

```
ps_r0 = texture2D(ps_s0, ps_t0.xy);
ps_r1.w = ps_r0.w + -ps_c0.x;          ; c_AlphaTestThreshold
ps_r1   = ps_r1.wwww + ps_c1.xxxx;     ; + 0,001
if (any(lessThan(ps_r1.xyz, vec3(0.0)))) discard;
```

also `verwerfe, wenn TexturAlpha − Schwelle − 0,001 < 0`. Alpha-Quelle ist **der Alpha-Kanal des Atlas selbst** (`ps_s0` = Diffuse-Atlas, `Sampler_DiffuseTexture` bei `+0x37E4`/`+0x24DE`), und die fünf Top-Mips sind DXT3 mit Farbe und Alpha im selben Record. Eine zweite Alpha-Textur oder ein separater Kanal ist **widerlegt**: `Sampler_OpacityAlpha` kommt in keinem der acht Frill-Records vor.

### 2.3 Welche Permutation für `4100985A`/`4112C911`? (teilweise belegt, Auswahl nicht belegt)

Belegt ist der Eingang der Auswahl. Der Frill-Deskriptor wird in `0xCE21A0` angelegt und liest drei Eigenschaften je Quell-Entity:

| Eigenschaft | Property-ID | Lesestelle | Vorgabe vor dem Lesen |
|---|---|---|---|
| `Render_Frill_IsOpaque` | `0x4C0` | `0xCE2242–0xCE224A` | `1` (`0xCE223E`) |
| `Render_Frill_AllowDistanceReduction` | `0xAA4` | `0xCE222E–0xCE223A` | `1` (`0xCE222A`) |
| `Render_Frill_AnimationIntensity` | `0x6DA` | `0xCE2259–0xCE2261` | `0` (`0xCE2252`), danach auf `[0,1]` geklemmt (`0xCE2266–0xCE2288`) |

Die beiden Gras-Entities `47000828` und `47006200` überschreiben in `client_gamelogic.dat` nur zwei Eigenschaften; `47000828+0x1B` = `DA 06 00 00 DA 06 00 00 CD CC 4C 3E` (Animationsintensität **0,20**), `+0x27` = `7E 04 00 00 7E 04 00 00 05 00 00 00` (Property `0x47E` = 5). **Kein** `0x4C0`, **kein** `0xAA4` → es gelten die Vorgaben `IsOpaque = 1`, `AllowDistanceReduction = 1`. Damit ist die Auswahl auf die zwei **`Opaque_DepthScale_PreLit_Anim`**-Kandidaten eingeengt (`2B000007` ohne, `2B000003` mit Alpha-Test, Schwellen 0,9 bzw. 0,6).

**Nicht belegt ist die letzte Stufe:** die Funktion, die aus den drei Flags und dem Texturformat den Vorlagennamen wählt, liegt hinter der virtuellen Methode `0xCE21A0`; sie hat **keinen direkten Aufrufer** (kein `e8`-Ziel im `.text`, nur Vtable-Aufrufe). Die Vorlagennamen existieren ausschließlich im DAT-Record `28000002`; im EXE steht weder `FrillMaterial` noch `Opaque_DepthScale` noch `DepthFade_PreLit` als Literal. Ohne Vtable-Auflösung oder eine Aufzeichnung des Draw Calls bleibt offen, ob `_Alpha` gesetzt wird, also `2B000003` (Schwelle 0,6) oder `2B000007` (Vertex-Alpha). Das ist die **eine** fehlende Voraussetzung aus Frage 2.

### 2.4 Distanz: Ausdünnung ist CPU-seitig, kein Alpha-Fade im Shader (belegt/offen)

Belegt:

- `Render.FrillDistance` ist ein Index 0–5. Sprungtableau `[4·index + 0xCE2168]` → Sektorradien **0, 8, 10, 12, 14, 16** (`0xCE2023–0xCE204F`).
- Bei gesetztem Halbierungsflag `[0x18DF138]` wird der Radius halbiert (`0xCE205E–0xCE206E`, `shr ecx,1`).
- Unter Qualitätsstufe 2 (`[0x1B7DC20]+0x80 < 2`) ist der Radius **0** (`0xCE2078–0xCE207F`).
- Der Radius wird als Float in `[Block+0x5C]` abgelegt und löst bei Änderung eine Neuerzeugung aus (`0xCE208C–0xCE2098`); er geht als Argument in die Generatoren `0x9514D0`/`0x9512B0` (`0xCE1936`, `0xCE1976`, `0xCE19B7`, `0xCE19FC`).
- 10 Client-Einheiten je Sektor: Blockbreite 160 (`0xCE3419`, `0x43200000`) auf 16 Sektoren → Vollradien **80–160** Einheiten, halbiert **40–80**.
- Ein eigener Satz Engine-Einstellungen ist separat registriert: `FrillEngine.UseDepthTransitions` (`0x1602834`, Registrierung `0xCDE8FC`), `FrillEngine.EnableReduction` (`0x16028D8`, `0xCDEB41`), `FrillEngine.ReductionDistance` (`0x1602934`, `0xCDEC61`), `FrillEngine.DepthFadeDistance` (`0x16029A0`, `0xCDED81`) – alle in Sektoren, Werte stehen in den Preferences, nicht in den DATs.

Nicht belegt: die **Formel** des Ausdünnens innerhalb des Radius. Die Shader enthalten kein distanzabhängiges Alpha; `DepthFade` heißt Tiefenübergang (`c_OpacityFogProperties`), nicht Distanz-Fade, und die Distanznebel-Uniforms (`c_DistanceFogNear/Range/Color`, 51–54 Treffer) sind normaler Nebel. Der Radius wirkt als harte Erzeugungsgrenze; ob innerhalb davon zusätzlich die Dichte je Sektor abnimmt, ist im Code nicht bis zu einem Vergleich aufgelöst.

---

## Ergebnis in einer Zeile je Frage

**Frage 1: im Mechanismus belegt, im Zahlenwert nicht.** Zufall = `H(A,B,C)` aus `0x8B4BF0`, Salt je Achse `0x515E71/0xDE876C7/0x17E0784F`, Saat `0x9B178150 + 0x2D41BF19·k` plus Zell-Saat, ein Kandidat je Quellenzeile im Zeilenrechteck, Tore `R<p` und `R≤FrillDensity`. Nicht rekonstruierbar: der Laufzeitwert `[Block+0x150]` und die beiden Zell-Ganzzahlen des Hashes; Zeit, globaler RNG, Poisson und feste Kandidatenlisten sind ausgeschlossen.

**Frage 2: als Familie und in den Uniforms belegt, in der Auswahl nicht.** Acht Vorlagen `FrillMaterial_*` → `2B000000`–`2B000007` mit belegten Unterscheidungen (Alpha-Test gegen `c_AlphaTestThreshold` 0,10 bzw. 0,60 auf Atlas-Alpha; Vertex-Alpha ohne `_Alpha`; `c_Time`/`c_ReactiveFrillConfig` nur mit `_Anim`; `c_OpacityFogProperties` nur mit `DepthFade`). Beide Gras-Entities setzen nur `0x6DA` (0,20/0,15) und `0x47E`; `IsOpaque` und `AllowDistanceReduction` bleiben auf Vorgabe 1 → Kandidaten `2B000003`/`2B000007`, endgültige Wahl hinter der Vtable-Methode `0xCE21A0` offen. Distanz: Sektorleiter 0/8/10/12/14/16, halbiert, unter Qualität 2 null, 10 Einheiten je Sektor; Fadekurve im Radius offen.
