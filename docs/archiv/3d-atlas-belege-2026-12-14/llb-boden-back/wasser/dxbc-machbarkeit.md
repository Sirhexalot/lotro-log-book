# DXBC-Lesbarkeit: Machbarkeitsprüfung (13.12.2026)

Rein lesend, nichts geändert, kein Commit, kein Server, keine Ports, keine Installation,
keine Netzabfrage. Ergänzt `vertiefung.md` §3.7.

**Kurzantwort:** Ja — der Tiefen-/Ufersaum-Shader von `2B0000A8` ist als DXBC lesbar,
und die nötige Infrastruktur liegt bereits im Repo/Cache. Kein externes Werkzeug nötig.

## 1. Werkzeuge auf dieser Maschine (Befund)

Kein einziges Disassembler-/Compiler-Werkzeug installiert:

| Werkzeug | Befund |
|---|---|
| dxc / dxcompiler | fehlt |
| fxc (auch unter wine) | fehlt (wine selbst fehlt) |
| vkd3d / vkd3d-shader / vkd3d-compiler | fehlt |
| spirv-cross / spirv-dis / spirv-as | fehlt |
| glslangValidator / shaderc | fehlt |
| rga (AMD) | fehlt |
| RenderDoc / qrenderdoc / PIX | fehlt |
| Python-Pakete (dxbc/d3d/spirv/shader/dxc/vulkan) | keine (11 Pakete gesamt, alle ohne Bezug) |
| Homebrew-Formeln (dxc/fxc/spirv/dxbc/vkd3d/renderdoc/vulkan/mesa/glslang) | keine installiert |

Im Spieleordner nur Laufzeit-DLLs (`D3D10GraphicsCore.dll`, `D3D11GraphicsCore.dll`,
`d3dcompiler_47.dll`, `vk_swiftshader.dll`) — kein brauchbares Disassembler-Binary.

**Was es dagegen schon gibt (Repo/Cache, belegt):**
- `~/.cache/llb-shader-probe/probe_dxbc.py` — DXBC-Container-Parser (Sektionen, Signatur, RDEF, Version).
- `~/.cache/llb-shader-probe/probe_rdef.py` — RDEF-Constant-Buffer-Layout (Name→Offset).
- `experimente/…/poc-live/shader/probe_bree_details.py::shadow_bindings` — läuft bereits
  durch den SHDR-Token-Stream, dekodiert Opcode + Länge und liest bei `sample_c`/
  `sample_c_lz` die Textur-/Sampler-Operanden. Der harte Teil (Container + Token-Stream)
  ist damit **schon gelöst**.

## 2. Der konkrete Shader

`2B0000A8` = 91.012 B, 10 DXBC-Blöcke (5 VS + 5 PS). Die Tiefen-Permutationen sind winzig:

| Block | Typ | Sampler | SHDR |
|---|---|---|---|
| #1 | PS | Normal, FrameBuffer, Reflection, **DepthStencil** (4) | 634 Wörter (2.536 B) |
| #3 | PS | + InteractiveNormal (5) | 801 Wörter |
| #5 | PS | Normal, FrameBuffer, **DepthStencil** (3, ohne Reflection) | 601 Wörter |
| #7 | PS | + InteractiveNormal (4, ohne Reflection) | 768 Wörter |

Beide cbuffer: `ShaderGlobals` (368 B) + `MaterialShaderConstants` (160 B). Die drei
Ziel-Konstanten liegen bei Offset 144/148/152 = **`cb1[9].x/.y/.z`** — aus der
RDEF-Variablentabelle belegt (Offset vorhanden, Größe 4 B; die *Namen* stehen bereits in
der GLSL-Konstantentabelle, die RDEF-Namen in diesem Record löst der bisherige Mini-Parser
nicht auf — Stringtable-Layout weicht ab, unerheblich).

Der Token-Stream dekodiert sauber (gleiche `opcode = token & 0x7FF`,
`länge = (token>>24) & 0x7F`-Regel wie beim Terrain-Shader, Ende ohne Fehler erreicht).
Instruktionsumfang klein und Standard-SM4. Sample-Opcodes vorhanden: 68 SAMPLE, 69
SAMPLE_B, 72 SAMPLE_D, 75 GATHER4_C; die reinen Vergleichs-Samples 70/71 (SAMPLE_C /
SAMPLE_C_LZ, im Terrain-Shader belegt) fehlen in #1/#5 — d. h. die Tiefe wird hier nicht
als Hardware-Compare gelesen; ob per SAMPLE (eine Komponente) oder GATHER4_C (4er-Vergleich),
entscheidet der Operanden-Trace (Weg b, Schritt 5).

## 3. Drei Wege (Aufwand / Risiko)

**(a) vorhandenes Werkzeug nutzen.** Heute keines installiert; erst `brew install`
(dxc über Tap, oder vkd3d/spirv-cross). Aufwand ~30–60 min (Install + SHDR-Blob
extrahieren + `dxc -dumpbin`), Ergebnis Register-Disassembly. Risiko fachlich niedrig,
aber Netzabfrage + Installation = verboten in diesem Auftrag, und eine neue externe
Abhängigkeit für eine einmalige Frage.

**(b) eigenes DXBC-Leser-Skript (empfohlen).** ~1 Tag, 5 Schritte: (1) Container+RDEF
wiederverwenden (liegt vor); (2) SM4-Operanden-Dekoder (~80–150 Zeilen: Registertyp/
-nummer/Swizzle/Selektionsmodus, erweiterte Operanden); (3) Opcode-Tabelle für die ~25
vorhandenen Opcodes (öffentlich, 5 min); (4) die zwei Tiefen-PS (#1/#5, optional #3/#7)
als lesbares ASM ausgeben; (5) den ~10–30 Instruktionen umfassenden Tiefen-Block lesen.
Risiko niedrig–mittel: die Operanden-Dekodierung ist gut dokumentiert **und** gegen
`2B0009C7` eichbar, der GLSL **und** DXBC hat.

**(c) Ersatzbeleg ohne Disassembler.** Aufwand mittel (Appearance-Skalare liegen vor,
aber Key→Name laut `vertiefung.md` §2 nicht strukturell belegt; Screenshot-Vergleich
nötig). Risiko hoch: liefert höchstens „Ufersaum erscheint bei Tiefe ≈ D“, **nicht** den
Kanal, die Linearisierung oder die exakten smoothstep-Grenzen. Beantwortet die Frage nicht.

## 4. Was Weg (b) liefert — und was nicht

Liefert:
- die exakte Sample-Instruktion auf `Sampler_DepthStencilTexture` (Opcode, Textur-/Sampler-
  Slot) und den gelesenen Kanal (bei SAMPLE eine Komponente, bei GATHER4_C das
  4er-Vergleichsergebnis) — belegt;
- die Linearisierung: die genaue Arithmetik-Kette (mul/mad/div/rcp/min/max) auf dem
  gelesenen Wert — belegt;
- die smoothstep-Grenzen als Konstanten-Referenzen `cb1[9].x/.y/.z` (= 144/148/152) —
  belegt; die Indizes sind schon heute aus der RDEF bekannt, ganz ohne Disassembler.

Liefert nicht:
- hübsches Pseudo-HLSL (ein Disassembler gibt Register-ASM; das reicht zum Ablesen, braucht
  aber manuelles Lesen);
- die Semantik dessen, was **in** die DepthStencil-Textur geschrieben wird (Tiefen-Vorpass,
  Format D24S8/D32F) — Engine-Seite, steht nicht in diesem Shader;
- die Laufzeit-Werte und die Key→Name-Bindung der Appearance-Instanz `200011B3`
  (separates Problem, siehe `vertiefung.md` §2).

## 5. Empfehlung (ein Satz)

Ja, es lohnt sich für diesen einen Shader — über Weg (b): die DXBC-Infrastruktur ist schon
im Repo, der Ziel-Block ist ~600 Wörter, und die eine fehlende Zutat (Operanden-Dekoder,
~1 Tag, am Terrain-GLSL eichbar) löst exakt die offene Kanal-/Linearisierungs-/smoothstep-
Frage und damit den stärksten sichtbaren Schritt (Tiefenverlauf + Ufersaum).
