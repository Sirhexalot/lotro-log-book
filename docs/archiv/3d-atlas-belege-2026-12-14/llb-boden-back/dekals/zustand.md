# Dekals: Projektion und Renderzustand

14.12.2026 · Statische Prüfung des installierten Clients. `DID+…` bezeichnet den Offset im entpackten DAT-Record; EXE-Adressen sind virtuelle Adressen (Win32, SHA-256 `15662216fd89b19441f6d9bc2563664094002998aff0a1ece2420027ba77cb64`, `.text`-Dateioffset = VA − `0x400C00`). Die GPU-Angaben unten unterscheiden den gespeicherten Materialzustand von möglichen Überschreibungen beim Draw.

## Bindung und Zustand

- **Bindung:** `client_gamelogic.dat:47000B49+0x1A` (`DecalVolume_Material`, Property `0x1AD` ab `+0x12`) → `client_general.dat:310007B7`. Der Pass verweist bei `+0x04` auf Programmmaterial `2B000760` und bei `+0x10` auf Parameterstufe `30000DD4`; diese enthält genau einen Parameter, Schlüssel und Typ `0x0BB8` bei `+0x08/+0x0C`, Texture Group DID `40001317` bei `+0x12`. `2B000760+0x0A39` benennt `Sampler_ColorAndOpacity`; GLSL liest `ps_s0` mit Vertex-UV bei `+0x17BE` und gibt Textur-Alpha × Vertex-Alpha aus (`+0x18B4`). Das ist CPU-projizierte Empfängergeometrie mit einer Farb-/Opazitätstextur.
- **Gespeicherter Zustand:** `client_general.dat:2B000760+0x19E6` (Datei `0x13130462`): `05 06 01 07 01 02 00`. `lotroclient.exe` VA `0xC4AA12–0xC4ABC4` liest nacheinander sieben Bytes in die Materialfelder `+0x34/+0x38/+0x3C/+0x40/+0x44/+0x48/+0x4C`. Ihre Verwendung belegt: **SourceBlend = `SRCALPHA`**, **DestBlend = `INVSRCALPHA`**, **BlendOp = `ADD`** (`+0x19E6–0x19E8`, EXE `0xCF10DC–0xCF10F3`, `0xCF351F–0xCF3551`, `0xCEEA48/82/B6/F6` → D3D9-Renderzustände). Damit RGB `src·α + dst·(1−α)`. **Tiefentest an**, gespeicherter Vergleich `7 = GREATEREQUAL`, **DepthWrite = `1`** (`+0x19E9/+0x19EA`, EXE `0xC17562–0xC1756C`, `0xCF3556–0xCF35BD`, `0xCF0605/0648/0687`); der alternative Tiefenpfad übersetzt `7` in `4 = LESSEQUAL` (Sprungtabelle VA `0xCF3A7C`). Das ist der Materialzustand: Die Rendergeräte haben getrennte Override-Pfade für Blend, Tiefenschreiben und Tiefenvergleich, siehe `0xCF350F–0xCF35BD` und `0xC14700–0xC14836`.
- **Alpha-Test:** Materialflag `+0x19EC = 0` (aus), nominale Materialschwelle `+0x19F1 = 0,9` (Datei `0x1313046D`; `0xC4ABC7 → 0x869420`, Auswertung `0xC1757D`). Der Shader enthält trotzdem `c_AlphaTestThreshold` (`+0x1642`): er verwirft bei `TexelAlpha ≤ Uniform` (`+0x17F8/+0x1881`). Der Client gibt die nominale Schwelle bei Flag `0` nicht einfach weiter: VA `0xC17699–0xC176E6` setzt je nach Pfad `0` oder `−1`, solange das Flag aus bleibt; die Übergabe an das Grafikmodul steht bei `0xC148D2–0xC148E7`. Der separate Float-Parameter `0x413 = 0,8` im Shaderkopf (`+0x199`, Wert `+0x1A7`) belegt keine aktive Cutout-Schwelle für diesen Draw.
- **Rasterbias:** `client_gamelogic.dat:34000000+0x12F259` setzt `0x7F7 DecalVolume_DepthBias = 1`, `client_general.dat:23000298+0x13` nennt `1` **`SlopeScale_NegativeOne`**. Neu aufgelöst: `client_general.dat:28000002+0xB5F/+0xB6F` verknüpft `EngineDepthBiasDefs` und `GameDepthBiasDefs` mit `client_gamelogic.dat:780001F5/780001F6`. In der Engine-Definition ist `0x7F5 Render_DepthBias_SlopeScaleDepthBias = −1,0` (`780001F5+0x32`, Datei `0x18934696`) für `0x7F2 Render_DepthBias_Type = 1` (`+0x3E`). `0x7F3 AbsoluteDepthBias` und `0x7F4 MaxDepthBias` fehlen in dieser Zeile, die Game-Definition überschreibt Typ 1 nicht. Der Loader initialisiert beide Werte mit **0** und befüllt die Tabelle (`lotroclient.exe` VA `0xC05615/0xC0564B`, `0xC05778–0xC059B5`); bei VA `0xC05923–0xC05933` kehrt er abhängig vom Tiefenmodus das Vorzeichen des Slopes um. Der Dekalcode übernimmt die Typnummer in die Rendergruppe (`0xC2117C`, `0xC1DF19–0xC1DF22`). Die Grafikpfade lesen die Tabelle (`0xC0B7DF–0xC0B7FA`, `0xCF04F0–0xCF0514`); der D3D9-Code bindet Slope und absoluten Bias bei Unterstützung über `SetRenderState(0xAF/0xC3)` (`0xCF0566/0xCF05BC`).

**Andere Dekals:** In den 14 Shadern der 7.272 exportierten Platzierungen sind die gespeicherten Tiefen- und Alpha-Test-Flags gleich; die Blendfaktoren variieren. `2B000718+0x10AE` (Licht) hat beispielsweise `09 02 01` = `DESTCOLOR, ONE, ADD` und keinen `c_AlphaTestThreshold`. Den Schlamm-Pass daher nicht als globalen Blendmodus verwenden.

## Projektionsformel

`A` ist der Anker, `X,Y,Z` sind die mit der gespeicherten Quaternion rotierten lokalen Einheitsachsen, `(sx,sy,sz)` sind die **vollen** `DecalVolume_OrthoScale`-Kantenlängen (`client_cell_1.dat:80217475+0x11EB`, beim Beispiel je 8,400014). Entlang lokaler **+Y** projizieren; Mittelpunkt `C = A + Y·sy/2`; die drei lokalen Koordinaten um `C` liegen nach dem Beschnitt jeweils im Intervall `[-s/2,+s/2]`. Für den beschnittenen Empfängerpunkt `P` vor dem Versatz:

```
x = dot(P−C, X), z = dot(P−C, Z)
u = 0,5 + x/sx
v = 1 − (0,5 − z/sz) = 0,5 + z/sz
P_draw = P + 0,008 · N
```

`N` ist die Empfängernormale am Punkt (an Schnittpunkten interpoliert). Belege: Quaternionbasis VA `0x131CA70–0x131CB89`, Mittelpunkt `0xC21215–0xC212A3`, reziproke X/Z-Skalierung `0xC1CA42–0xC1CA5D`, UV-Schreibzugriff `0xC1CDC4–0xC1CE4B`, Normalenversatz erst danach `0xC1CFD2–0xC1D009` (`0,008` bei EXE-Dateioffset `0x11F6F90`); Shader `2B000760+0x15E4` reicht die UV unverändert weiter.

**Fazit:** Belegt sind Projektion und Versatz, der gespeicherte Tiefen-/Blendzustand des jeweiligen Materials und die Zahlenwerte des Rasterbias-Presets. Offen bleiben als Schalter beim Bau nur die tatsächlich für den Dekal-Draw wirksamen Pass-/Backend-Überschreibungen (Schreibmaske, Blend, wirksamer Alpha-Grenzwert und Tiefenmodus samt Bias-Vorzeichen); die Materialvorgaben allein belegen deren Auswahl nicht.
*** End Patch
