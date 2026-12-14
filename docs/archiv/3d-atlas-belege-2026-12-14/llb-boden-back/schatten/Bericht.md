# Dynamische Sonnenschatten im LOTRO-Client

**Der Client zeichnet mehrere Tiefen-Splits und vergleicht die Tiefen im Sampler.** Die Einstellungen dafür stehen im Programm; die Shader und die Vorlagenbindung stehen im DAT. Im Atlas erklären die einzelne, sehr breite Schattenkarte und neun gleich gewichtete NEAREST-Vergleiche das regelmäßige Klötzchenraster am besten: Die Vergleiche mitteln über Nachbartexel, das Ergebnis bewegt sich zwischen Texelgrenzen aber nicht mit. Der Schalter belegt den Schattenpfad; allein unterscheidet er Texelgrenzen nicht von den früher beobachteten Rechtecken der Baumkarten.

`DAT:DID+…` bezeichnet einen Byteoffset im Record. `EXE+…` bezeichnet den **Dateioffset** in `lotroclient.exe` (Win32, SHA-256 `15662216fd89b19441f6d9bc2563664094002998aff0a1ece2420027ba77cb64`); EXE-Werte haben keine DID. Der D3D-Vergleich ist separat aus dem DXBC im DAT belegt. Es wurde kein Client gestartet und kein Screenshot vermessen.

## Profile und Auflösung

`client_general.dat:28000001+0x1F/+0xA18` bindet `GraphicsQualityLevel` an `2300039D`. Die Stufennamen kommen aus diesem Enum; die Werte für `Render.ShadowMapQuality` stammen aus dem Programm (`EXE+0x14C9C14`, Registrierung `+0x80ED05`, Preset-Sprungtabelle `+0x815570`). Beim separaten Schattenregler ist `0` „aus“ (`EXE+0x11F4F00`).

| Allgemeine Grafikstufe (`client_general.dat:2300039D`) | `Render.ShadowMapQuality` im Preset | Quelle |
|---|---:|---|
| VeryLow `+0x15` | 0 | `EXE+0x814609` |
| Low `+0x21` | 0 | `EXE+0x8148F6` |
| Medium `+0x29` | 0 | `EXE+0x814A20` |
| High `+0x34` | 1 | `EXE+0x814CEA` |
| VeryHigh `+0x3D` | 2 | `EXE+0x814FB4` |
| UltraHigh `+0x4A` | 3 | `EXE+0x815295` |

Für gerichtetes Licht: Die Zeile `ShadowMapQuality × 0x20` liefert Anzahl `+0x00`, Kantenlänge `+0x04`, Fade-Paar `+0x08/+0x0C` und die Liste der Split-Intervalle `+0x14`. Das Programm liest diese Zeile bei `EXE+0x8B0EF5–0x8B0F49`, fordert den Tiefenatlas als `(Anzahl × Kantenlänge) × Kantenlänge` an (`+0x8B0F0E`, `+0x8B10F5–0x8B10FE`) und baut die Projektion aus den Intervallen (`+0x8C5DEF–0x8C5E0B`). Das Fade-Paar geht an `+0x8CB0A0`; der Empfängershader nennt die Uniform `c_ShadowMapFadeParameters` (`client_general.dat:2B0009C7+0x36186`).

| Schattenstufe | Splits × Pixel pro Split | Split-Grenzen nah → fern, Spielkoordinaten | Fade-Paar | Quelle |
|---|---:|---|---|---|
| 0 | aus | – | – | `EXE+0x8A9423–0x8A9440` |
| 1 | 4 × 1024² | 0 / 5 / 15 / 40 / 90 | 30 / 90 | `EXE+0x8A944C–0x8A9468`, `+0x8A94AF–0x8A94ED` |
| 2 | 4 × 1024² | 0 / 7 / 22 / 51 / 110 | 35 / 110 | `EXE+0x8A94F9–0x8A9515`, `+0x8A955C–0x8A959A` |
| 3 | 5 × 2048² oder 5 × 1024² | 0 / 7 / 22 / 51 / 110 / 280 | 200 / 280 | `EXE+0x8A95A3–0x8A95DB`, `+0x8A9617–0x8A9671` |

Bei Stufe 3 entscheidet der Rückgabewert der Geräteabfrage bei `EXE+0x8A95AA`: `> 2` ergibt 2048, sonst 1024. Die konkrete Geräteklasse hinter diesem Rückgabewert ist hier nicht aufgelöst. Die separat im Programm gefundenen 512/1024 (`EXE+0x8B0B17–0x8B0B2E`) gehören zum anderen Allokationspfad; die Werte sind keine Nah-/Fernauflösungen dieser Tabelle. `Render.ShadowMapHardwareAcceleration` ist ein eigener Schalter (`EXE+0x14CA1F4`, Registrierung `+0x8106E0–0x8106EC`). `Render.StencilShadows` (`EXE+0x14C9B94`) und dessen Distanzbeschreibung (`+0x11F4F2C`) gehören zu einem anderen Verfahren.

## Schattenpass und Filter

| Wert | Beleg und Grenze |
|---|---|
| Split-Auswahl ist ein eigener Farbpass | `client_general.dat:28000002+0x306E` bindet `Render_ShadowSplitMapMaterial`, Schlüssel `0xB9`, über `+0x60F` an `2B000459`; EXE lädt denselben Schlüssel bei `+0x8B0C81`. Der GLSL-PS gibt den Uniformwert `c_ShadowMapSplitTargetOutput` als Farbe aus (`2B000459+0x323/+0x350`). Der gespeicherte Block `+0x9B7` (`02 01 01 08 00 02 00`) enthält Tiefenvergleich `ALWAYS` und kein Tiefenschreiben. Das ist der Split-Auswahlpass, nicht der Werfer-Tiefenpass. |
| Hardware-Tiefenvergleich am Gelände, dann gewichtete Mittelung | `client_general.dat:2B0009C7+0x35D1F` benennt den Vergleichssampler `s4` für Tiefe `t4`. Der Split-Index kommt über einen regulären `sample` von `t5/s5` (`+0x35D3F/+0x37343`). Danach liest `sample_c_lz` `t4/s4`; kein Gather in diesem Shaderzweig. `c_ShadowMapQuality` (`+0x36173`, `cb1[7].x`) wird bei `+0x3738B` auf `1` geprüft. Bei 1: ein Vergleich in der Mitte (`+0x373B7`). Sonst: fünf Vergleiche als Kreuz, Mitte **0,36**, vier direkte Achsennachbarn je **0,16**, Abstand **1 Texel** (`+0x373E7–0x37583`, Gewichte als f32 `0x3EB851EC`/`0x3E23D70A`). Das belegt Vergleichsmodus und Kernel, aber kein universelles Min-/Mag-Filter-Flag für alle Grafikpfade. |
| Effektiver Tiefentest, absoluter Bias, Slope-Bias und Cullface des Werferpasses | **Nicht belegbar** mit der aufgelösten Bindung. `client_general.dat:28000002+0xB5F/+0xB6F` führt zwar zu `client_gamelogic.dat:780001F5/780001F6` mit Bias-Presets. Z. B. ist `−1` Slope in `780001F5+0x32` für Typ 1 gespeichert (`+0x3E`, Enum `client_general.dat:23000298+0x13`), aber für den Schattenwerfer ist die Auswahl dieses oder eines anderen Presets nicht nachgewiesen. Die Split-Farbpasswerte dürfen dafür nicht eingesetzt werden. |

Die gezielte Suche in den Konfigurations-/Enum- und Shaderfamilien von `client_general.dat`, den Property-/Preset-Familien von `client_gamelogic.dat` und den Konfigurations-/UI-Familien von `client_local_English.dat` ergab kein DAT-Profil mit den numerischen Split- und Auflösungswerten. Es gibt lokal kein ungesuffixtes `client_local.dat`. Unabhängig davon ist die numerische Quelle positiv belegt: Die EXE schreibt die Tabellenwerte als unmittelbare Konstanten.

## Texelgröße und Einbau

**Atlas heute:** `30 WE / 2048 = 0,0146484375 WE/Texel`, entsprechend **2,9296875 Spielmetern/Texel** im Kartenmaßstab `160 / 0,8 = 200` Client-Einheiten pro WE (`experimente/weltkarte/3d/welt/welt.js:224–231,397–399,7403–7429`). Das ist die Schrittweite in der Schattenkartenebene; der Abdruck auf gekipptem Gelände kann größer sein. Die Tiefentextur steht auf NEAREST (`:7360–7364`), das Gelände empfängt neun gleich gewichtete manuelle Vergleiche (`:6351–6367`).

**Client:** `(Lichtgrenze max − Lichtgrenze min) / Auflösung je Split`, separat für beide Achsen (`EXE+0x8A8230–0x8A82AD`, nach dem kameraabhängigen Schnitt `+0x8A81CF`). Die angegebenen Split-Grenzen sind **Kameratiefen**, keine orthografischen Breiten. Eine universelle Meter/Texel-Zahl je Split gibt es daher nicht. Bei einer **Beispielbreite** von 100 Spielmetern ergeben die belegten 1024/2048 je Split **0,09765625 / 0,048828125 m/Texel**. Bei gleicher Breite von 6000 m hätte der Client mit 1024 **5,859375 m/Texel**, mit 2048 exakt denselben Wert wie der Atlas. Ausschlaggebend ist die kleinere projizierte Breite der Nah-Splits, nicht allein die nominelle Auflösung.

**Einbauliste, mit den exakt belegten Werten:**

1. **Schattenstufe 2 als vollständiges Profil:** vier Splits mit je **1024²**, Grenzen **0 / 7 / 22 / 51 / 110** in Client-Einheiten, Fade-Paar **35 / 110**. Die Grenzen im Kameraraum verwenden und den Lichtausschnitt je Split aus dem Frustum bestimmen, statt die Grenzen als Kartenbreiten einzusetzen. Beim Zuschneiden dürfen Werfer nicht entfallen, deren Schatten den Split trifft.
2. **Gewichteter Tiefenvergleich aus dem Gelände-Shader:** Vergleichssampler, Mitte **0,36**, vier Nachbarn in Achsrichtung je **0,16** bei **±1 Texel**. Falls der Atlas den Vergleich selbst umsetzt: erst Tiefen vergleichen, dann die Vergleichsergebnisse filtern. Die Tiefenwerte selbst vor dem Vergleich linear zu mischen ist nicht dasselbe. Lineare Interpolation der Vergleichsergebnisse ist für das Atlas-Raster sinnvoll; der exakte Backend-Min-/Mag-Zustand bleibt offen.
3. **Keinen Client-Bias und kein Cullface raten.** Die Bree-Richtung kann unverändert bleiben: `client_general.dat:1A000000+0x24/+0x28` (Datei `0x0BC8CA5C/0x0BC8CA60`) liefert **15°/150° Rohwerte**, im Atlas interpretiert als **15° Azimut / 60° Höhe**. Das ist getrennt von der Schattenprofilwahl.
*** End Patch
