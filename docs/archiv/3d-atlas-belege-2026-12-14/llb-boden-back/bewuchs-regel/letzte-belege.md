# Bewuchs: letzte zwei Lücken — Belegkette und Befund

13.12.2026 · Rein lesende Untersuchung. `objdump` auf der Win32-`lotroclient.exe` (`5004.0071.5497.4027 lotro_live`, PE-Bildbasis `0x400000`, Datei-Offset = virtuelle Adresse − `0x400000`) und `llb.dat.archive.DatArchive` auf `client_gamelogic.dat`. Kein Build, kein Server, keine Ports, keine Repo-Änderung. Dies ergänzt [`platzierung-und-shader.md`](platzierung-und-shader.md) und dessen Umbaubericht. Adressen sind virtuelle Adressen, DAT-Offsets zählen ab Record-Anfang.

---

## Lücke 1 — Saat-Wurzel: die zwei Hash-Eingaben und `[[Block+0x14]+0x150]`

### 1.1 Belegkette der zwei int32-Eingaben des Hashes (aufgelöst)

Der Hash `0x8B4BF0` nimmt drei `int32` (`A=0x4(%esp)`, `B=0x8(%esp)`, `C=0xC(%esp)`) und wird im Platzierer `0x8B2380` (Fall `mode==0` des Sprungtableaus `[0x8B2800]`) an drei Stellen aufgerufen: `0x8B245D`, `0x8B2489`, `0x8B24B7`. Die Zuweisung der drei Eingaben ist an `0x8B2441–0x8B245D` belegt:

- `esi` (Platzierer-arg1) → Hash-`A`
- `edi` (Platzierer-arg2) → Hash-`B`
- `ebx`+Salz (Platzierer-arg4) → Hash-`C`; Salze `0x515E71`/`0xDE876C7`/`0x17E0784F` je Achse (`0x8B2450`, `0x8B247C`, `0x8B24AA`).

Der Platzierer wird von der Instanzfunktion `0x955530` an `0x955605` gerufen. Dort steht (Pushes `0x9555E8`–`0x955602`):

| Platzierer-Argument | Quelle in `0x955530` |
|---|---|
| arg1 → Hash-`A` | `0x8(%ebp)` (`push 0x8(%ebp)`, `0x955602`) |
| arg2 → Hash-`B` | `0xC(%ebp)` (`0x9555E9`→`0x955601`) |
| arg3 | `&dc` (Ausgabe, 3 Floats) |
| arg4 → Hash-`C` | `0x20(%ebp)` (`0x9555C3`→`0x9555E8`) = Saat `k` |

`0x20(%ebp)` ist die Saat: sie wird an `0x95579C` um `0x2D41BF19` je Quellenzeile weitergeschaltet (`addl $0x2d41bf19, -0x14(%ebp)`; `-0x14(%ebp)` = `0x20(%ebp)` aus `0x9555C3`/`0x9555D0`). `0x955530` reicht `0x8(%ebp)` und `0xC(%ebp)` unverändert an die Rekursion weiter (`0x9556C4`/`0x9556C7`) und erhält sie seinerseits von `0x9557F0` (`0x9559BB`/`0x9559BE`). `0x9557F0` wiederum bekommt sie von `0x9512B0` an `0x95146D`.

Die elf Pushes in `0x9512B0` vor dem `call 0x9557F0` (`0x95142D`–`0x95145B`) sind:

| Push-Nr. | Adresse | Inhalt | cdecl-Argument von `0x9557F0` |
|---|---|---|---|
| 11 (letzter) | `0x95145B` | `-0x1C(%ebp)` | **arg1 = Zell-Saat** |
| 10 | `0x951452` | `-0x2C(%ebp)` | **arg2 = 17·x+y + 0x3556F7** |
| 9 | `0x951451` | `esi` (aufgelöste Szene) | arg3 |
| 8 | `0x951450` | `&-0x58` | arg4 |
| 7 | `0x951441` | `0x15A7A50` | arg5 |
| 6 | `0x951440` | `&-0x28` | arg6 |
| 5 | `0x951434` | `0x923B1` | arg7 |
| 4 | `0x951433` | `&ebx+0x1C` | arg8 |
| 3–1 | `0x95142D`–`0x951431` | `0,0,0` | arg9–arg11 |

`-0x2C(%ebp)` entsteht an `0x951313`/`0x951319` als `leal 0x3556f7(%edi)` mit `edi = 0x8(%ebp) = 17·x+y` (der lineare Rasterindex; die Zerlegung `x=edi/17`, `y=edi%17` steht an `0x95131C–0x951337`, Magie `0xF0F0F0F1`). `-0x1C(%ebp)` ist die Zell-Saat aus `0x9512E3–0x95130D` (siehe 1.2).

**Ergebnis — die drei Hash-Eingaben sind damit konkret:**

- **`A` = Zell-Saat** (siehe 1.2, ein Bool bzw. eine Byte-Summe),
- **`B` = 17·x + y + 0x3556F7** (linearer 17×17-Zellindex plus Konstante; `0x3556F7` verhindert lediglich `B=0` bei Zelle 0/0, damit der multiplikative Hash nicht kollabiert),
- **`C` = `0x9B178150 + 0x2D41BF19·k` + Achsen-Salz** (bereits belegt; `0x9B178150` = `0x923B1·0x15A7A50` mod 2³², Multiplikation `0x95580B`).

Die frühere Offenheit „Zell-x/y? Unterszenen-Index? Quellenzeile?“ ist damit beantwortet: **weder** getrennte x- und y-Werte noch Unterszenen-Index noch Quellenzeile. Die beiden Zell-Argumente sind die **Zell-Saat** und der **lineare Zellindex + 0x3556F7**; die Quellenzeile steckt allein im dritten Operanden (Saat `k`).

### 1.2 Was `[[Block+0x14]+0x150]` ist (präzisiert) und wo es geschrieben wird (offen)

An `0x9512DC` wird zuerst `0x14(%ebx)` geladen (Zeiger aus dem Zell-Objekt, dessen `ebx` der `this` ist), an `0x9512E3` daraus `movl 0x150(%eax), %eax`. Das Feld ist also **`[[Block+0x14]+0x150]`**, nicht `[Block+0x150]`. Zwei Korrekturen gegenüber dem Vorbefund:

1. **Pointerkette:** gelesen wird das Feld an `+0x150` des Objekts, auf das `[Block+0x14]` zeigt.
2. **Bool-Semantik:** `0x9512E9–0x9512F0` bildet `xor ecx,ecx; setne cl; mov [ebp-0x1C],ecx`. Es wird also **nicht „dessen Wert“** übernommen, sondern nur ein **Flag**: Feld ≠ 0 → Zell-Saat `= 1`; Feld = 0 (oder `[Block+0x14]` null, Sprung `0x9512E1`) → Byte-Summe `u8[+0x8]+u8[+0x9]+u32[+0x4]+5+u16[+0xA]` (`0x9512F7–0x95130D`). Die Zell-Saat ist damit ein Schalter zwischen `1` und der Byte-Summe.

Die Byte-Summe liest `+0x8`/`+0x9` (Geländegruppe und Variante des 17×17-Worts) und zusätzlich `u32[+0x4]` und `u16[+0xA]`; die Bedeutung von `+0x4` und `+0xA` ist im Zell-Objekt nicht weiter aufgelöst.

**Wo `[[Block+0x14]+0x150]` geschrieben wird: statisch nicht auffindbar.** Im gesamten `.text` gibt es genau **acht** nicht-Stapel-`movl`-Schreibzugriffe auf `0x150(reg)`: `0x52D520`, `0x52D5D2`, `0x52DAD3`, `0x5309AE`, `0x5336FA`, `0x534304`, `0x5360AE`, `0x53748E`. Sie gehören sämtlich zu Sammlungs-/Array-Klassen (Vtables `0x17E82FC`, `0x17EAC7C`, Vektor mit Datenzeiger `+0x150`/Zähler `+0x154`/Kapazität `+0x158` bzw. unrolled Feld-Initialisierung `+0x130…+0x178`). Keine dieser Klassen ist das Objekt hinter `[Block+0x14]`. Die Schreibstelle ist damit über die wörtliche `0x150(`-Signatur nicht auffindbar (vermutlich berechneter Offset oder Bulk-Kopie beim Blockaufbau).

**Ausgeschlossene Herkünfte des Felds (mit Grund):**
- *Blockkoordinate, Zellindex, Framezähler als Zahlenwert*: ausgeschlossen, weil das Feld nur als **Bool** wirkt (`setne`), also kein Koordinaten-/Zählerwert übernommen wird.
- *Landschaftsrecord* (`client_cell_1.dat`): bereits ausgeschlossen (steht nicht im Record; Vorbefund bestätigt).
- *Zeit/Sitzung*: nicht belegbar — es gibt in diesem Pfad keinen `call` und keinen Zeitbezug; es lässt sich aber auch nicht positiv ausschließen, weil die Schreibstelle unbekannt ist.

**Entscheidende Beobachtung** (die den Rest klären würde): der tatsächliche Schreibzugriff auf das Feld `+0x150` des Objekts hinter `[Block+0x14]` (nur zur Laufzeit sichtbar; statisch nicht belegt).

### 1.3 Satz: Ist ein Bau jetzt exakt möglich?

**Nein.** Die drei Hash-Eingaben sind zwar nun vollständig benannt (`A`=Zell-Saat, `B`=17·x+y+0x3556F7, `C`=Saat+Salz), aber `A` hängt an dem nicht auflösbaren Bool-Flag `[[Block+0x14]+0x150]` und an der Byte-Summe, deren `u32[+0x4]`/`u16[+0xA]` ebenfalls unbelegt sind; ohne dieses Flag ist der konkrete Punkt eines Blocks weiterhin nicht reproduzierbar.

---

## Lücke 2 — Shader-Wahl: Vtable, Objekttyp, Alpha-Bit

### 2.1 Vtable und Objekttyp (Vtable gefunden, Einsetzstelle offen)

`0xCE21A0` steht als Slot in der Vtable bei `.rdata`-Adresse **`0x16010D0`** (einzige Fundstelle der Zeigerbytes `A0 21 CE 00` im gesamten Abbild). Die Vtable hat neun Einträge, `0xCE21A0` ist **Slot 6** (Offset `0x18`):

| Slot | Adresse | Funktion |
|---|---|---|
| 0 | `0x16010D0` | `0x7AE070` |
| 1 | `0x16010D4` | `0x7AE060` |
| 2 | `0x16010D8` | `0x7AE090` |
| 3 | `0x16010DC` | `0xCE2430` (FrillDistance-Aktualisierung, Sektorleiter 0/8/10/12/14/16, `0xCE2410`) |
| 4 | `0x16010E0` | `0x7FE350` |
| 5 | `0x16010E4` | `0xCE28C0` (Refcount-Dekrement) |
| **6** | **`0x16010E8`** | **`0xCE21A0` (Deskriptor-Aufbau)** |
| 7 | `0x16010EC` | `0xCDF740` |
| 8 | `0x16010F0` | `0x4582C0` |

Unmittelbar hinter der Vtable liegt an `0x16010F8` der Debug-Text *„A frill source entity [%s] has an appearance change applied to it but the frill was created as a SHARED entity. …“* — das belegt den **Objekttyp: der Frill-Renderer** (eine COM-ähnliche Schnittstelle mit AddRef/Release/QueryInterface und den Frill-Methoden).

**Einsetzstelle offen:** die Vtable `0x16010D0` ist im gesamten Abbild **unreferenziert** (kein `mov [obj], 0x16010D0`, keine Relocation, kein weiterer Zeiger auf die Vtable oder ihre Slots). Der Konstruktor, der ein Objekt auf diese Vtable setzt, ist statisch nicht auffindbar; damit ist auch der indirekte Aufruf `call *0x18(%reg)` (Slot 6) nicht einer konkreten Stelle zuzuordnen. Die Auswahl der Vorlage hinter `0xCE21A0` ist deshalb über die Vtable **nicht** bis zum Draw Call auflösbar.

### 2.2 Der Deskriptor-Aufbau `0xCE21A0` liest vier Eigenschaften (belegt)

`0xCE21A0` füllt den Deskriptor (`edi`) aus der Quell-Entity (`[edi+0x14]`):

| Eigenschaft | ID | Lesestelle | Zielfeld | Vorgabe |
|---|---|---|---|---|
| `Render_Frill_IsOpaque` | `0x4C0` | `0xCE2242–0xCE224A` | `+0x20` | `1` (`0xCE223E`) |
| `Render_Frill_AllowDistanceReduction` | `0xAA4` | `0xCE222E–0xCE223A` | `+0x21` | `1` (`0xCE222A`) |
| `Render_Frill_AnimationIntensity` | `0x6DA` | `0xCE2259–0xCE2288` (geklemmt `[0,1]`) | `+0x24` | `0` |
| `Render_Frill_TerrainColorIntensity` | `0xB37` | `0xCE22B2–0xCE22C1` | `+0x28` | `1,0` (`0xCE22BB`) |

Für `47000828`/`47006200` ergibt das **Opaque + Anim** (IsOpaque bleibt Vorgabe 1, Animationsintensität 0,20 bzw. 0,15 > 0). **Ein „Alpha“-Bit ist unter diesen vier Feldern nicht vorhanden.**

### 2.3 Das Alpha-Bit folgt nicht aus den Entity-Overrides (belegt ausgeschlossen)

`0x47E` ist in der Namens­tabelle `client_gamelogic.dat:34000000` die Eigenschaft **`Entity_CreationType`** (Wert 5 für beide Quellen; Format `<u32 id><u8 len><name>`). Das ist die Unterscheidung geteilt/einmalig („SHARED entity“) — es steuert den Warmhinweis aus 2.1, **nicht** Alpha-Test gegen Vertex-Alpha. `0x6DA` bestimmt nur Anim/NoAnim. Damit liefern die Entity-Overrides (`0x6DA`, `0x47E`) das Alpha-Bit **nicht**.

Das Alpha-Bit (Alpha-Test auf Atlas-Alpha vs. Vertex-Alpha) muss aus dem **Textur-/Vertexformat der Quelle** stammen, nicht aus einer Entity-Eigenschaft.

### 2.4 Kandidaten mit Wahrscheinlichkeit und entscheidendem Beleg

- **`2B000003`** (`FrillMaterial_Opaque_DepthScale_PreLit_Anim_Alpha`, Alpha-Test, Schwelle 0,60): **wahrscheinlich**, weil die Atlanten `4100985A`/`4112C911` DXT3 sind (Alpha-Kanal vorhanden) und die Quellshader `2B0007A6`/`2B0007D1` bereits Alpha-Test (`c_AlphaTestThreshold`, gespeichert 0,9) verwenden — der Frill-Pass würde für Gras-Ausschnitte ebenfalls Alpha-Test auf den Atlas legen.
- **`2B000007`** (`…_Anim`, Vertex-Alpha): nur, falls das Frill-Mesh tatsächlich Vertex-Alpha trägt; dafür gibt es keinen Beleg.

**Entscheidender Beleg** (der zwischen beiden entscheidet): das Vertexformat des Frill-Quellmeshes (trägt es Vertex-Alpha?) bzw. die tatsächliche Laufzeitauswahl hinter der unreferenzierten Vtable. Beides ist statisch nicht belegt; die Zuordnung zu `2B000003` bleibt eine Wahrscheinlichkeitsaussage, keine belegte Bindung.

### 2.5 Satz: Ist ein Bau jetzt exakt möglich?

**Nein.** Die Vorlagenfamilie, die drei Auswahl-Flags (Opaque, Anim, Distanzreduktion) und der Ausschluss von `0x47E` sind belegt, aber das entscheidende Alpha-Bit (Alpha-Test 2B000003 vs. Vertex-Alpha 2B000007) ist weder über die unreferenzierte Vtable noch über die Entity-Overrides auflösbar; die Wahl des einen Shaders am Draw Call bleibt offen.
