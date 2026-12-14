#!/usr/bin/env python3
"""Prove that the WebGL port keeps the client's statements verbatim.

Reads the extracted GLSL (glsl/2B0009C7-00-vs.glsl, -01-ps.glsl) and the JS
port (terrain-client-2B0009C7.js), applies only the mechanical renames the port
declares (attribute -> in, gl_TexCoord -> varyings, texture2D -> texture,
gl_FragColor -> out, gl_Position kept), and compares every statement of the
original main() with the port's main(). Lines the port adds (marked PORT/POC)
must be listed here explicitly, so a silent change fails the run.

    python3 vergleiche_port.py

Exit code 0 when the ported bodies match statement for statement.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent
GLSL = HIER / 'glsl'
PORT = HIER / 'terrain-client-2B0009C7.js'

# Statements the port adds on top of the client text, with their reason.
ZUSATZ_VS = [
    'vec4 vs_v0 = vec4(aPos, 1.0);',
    'vec4 vs_v1 = vec4(aNormal, 0.0);',
    'vs_oD0.w = 1.0; // PORT: the original never writes .w and the PS does not read it',
    'vMaskUv = vec2(aGrid.x, mix(aGrid.y, 1.0 - aGrid.y, uMaskFlip));',
    'vShadow = (uShadowVP * vec4(aPos, 1.0)).xyz * 0.5 + 0.5;',
]
ZUSATZ_PS = [
    'ps_oC0.w = texture(Sampler_OpacityAlpha, vMaskUv).r;',
]

RENAMES = [
    ('texture2D(', 'texture('),
    ('gl_FragColor', 'ps_oC0'),
]


def js_quelle(name: str) -> str:
    text = PORT.read_text()
    m = re.search(rf'const {name} = `(.*?)`;\n', text, re.S)
    if not m:
        raise SystemExit(f'{name} not found in {PORT}')
    return m.group(1)


def gebundene_ps() -> dict[str, str]:
    """Read the actual runtime variants and undo only their named adapters."""
    variations = {}
    for variant in ('fs', 'fsWithoutOverlay', 'fsFlatDaylight'):
        source = subprocess.check_output(
            ['node', '-e',
             'global.window = {}; require(process.argv[1]); '
             'process.stdout.write(window.MQL_TERRAIN_CLIENT[process.argv[2]]);',
             str(PORT), variant], text=True)
        assert '#define ps_v2 pocVertexLight()' in source
        opacity = 'ps_uniforms_vec4[2]' if variant == 'fs' else 'vec4(0.0)'
        assert f'#define ps_c2 {opacity}\n' in source
        hemisphere = 'vec4(0.0)' if variant == 'fsFlatDaylight' else 'ps_uniforms_vec4[6]'
        assert f'#define ps_c6 {hemisphere}\n' in source
        for slot, rotation, count in ((0, 'uMaterialRotation', 3), (1, 'uOverlayRotation', 3),
                                      (2, 'uMaterialRotation', 3), (3, 'uOverlayRotation', 2)):
            if slot < 2:
                pattern = rf'texture\(ps_s{slot}, {rotation} \* (ps_r\d+\.\w+)\)'
            else:
                pattern = rf'pocNormal\(ps_s{slot}, {rotation}, (ps_r\d+\.\w+)\)'
            source, actual = re.subn(pattern, rf'texture(ps_s{slot}, \1)', source)
            assert actual == count, (variant, slot, actual)
        variations[variant] = source
    return variations


def main_koerper(quelle: str) -> list[str]:
    """Statements of the last main() block, one per line, trimmed."""
    start = quelle.rfind('void main()')
    if start < 0:
        raise SystemExit('no void main()')
    body = quelle[start:]
    body = body[body.index('{') + 1: body.rindex('}')]
    zeilen = []
    for roh in body.splitlines():
        z = roh.strip()
        if not z or z.startswith('//'):
            continue
        for alt, neu in RENAMES:
            z = z.replace(alt, neu)
        zeilen.append(z)
    return zeilen


def main() -> int:
    ok = True
    varianten = {'VS': js_quelle('VS'), 'FS': js_quelle('FS'), **gebundene_ps()}
    for art, datei, zusatz, konst in (
        ('VS', '2B0009C7-00-vs.glsl', ZUSATZ_VS, 'VS'),
        ('PS', '2B0009C7-01-ps.glsl', ZUSATZ_PS, 'FS'),
        ('PS (bound)', '2B0009C7-01-ps.glsl', ZUSATZ_PS, 'fs'),
        ('PS (bound, zero overlay)', '2B0009C7-01-ps.glsl', ZUSATZ_PS, 'fsWithoutOverlay'),
        ('PS (bound, flat daylight)', '2B0009C7-01-ps.glsl', ZUSATZ_PS, 'fsFlatDaylight'),
    ):
        original = main_koerper((GLSL / datei).read_text())
        portiert = main_koerper(varianten[konst])
        # Drop the declared additions and the port-only #define targets.
        portiert = [z for z in portiert if not any(z == a for a in zusatz)]
        # The last statement in the PS port is our alpha bridge; keep it listed.
        # Compare order and text.
        if original == portiert:
            print(f'{art}: {len(original)} Anweisungen identisch')
            continue
        ok = False
        print(f'{art}: ABWEICHUNG')
        import difflib
        for zeile in difflib.unified_diff(original, portiert, 'client', 'port', lineterm=''):
            print('  ' + zeile)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
