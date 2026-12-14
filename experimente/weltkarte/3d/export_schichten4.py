#!/usr/bin/env python3
"""Add the per-block 33x33 baked-shadow mask (Stufe 4) to the Stufe-3 package.

The client's landscape pass binds ``Sampler_BakedShadow`` (property 0x0BB9)
only when a global render target exists ([0x1b7fd34], generated at runtime as
"dynamic baked landscape light map" for Render.LandscapeStaticObjectShadows).
That target is not stored in the DAT files.  The terrain block record
(0x8001xxyy) does carry a length-prefixed 33x33 byte grid at +0x897
(u32 1089 at +0x893, 1089 bytes, values 127 and 255 in every sampled block)
whose 127 vertices sit on the static objects (trees/bushes).  Stufe 4 exports
that grid as a materialised per-block shadow mask, sampled in the Schichten
pass at the evidenced place (albedo x BakedShadow).

    python3 experimente/weltkarte/3d/export_schichten4.py \
        --quelle ~/.cache/llb-boden3/welt/schichten \
        --ziel ~/.cache/llb-boden4/welt/schichten
"""
from __future__ import annotations

import argparse
import json
import shutil
import struct
import sys
from pathlib import Path

SIDE = 33
MASK_OFFSET = 0x897
MASK_COUNT_OFFSET = 0x893
MASK_LEN = SIDE * SIDE


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        '--quelle', type=Path,
        default=Path.home() / '.cache' / 'llb-boden3' / 'welt' / 'schichten')
    parser.add_argument(
        '--ziel', type=Path,
        default=Path.home() / '.cache' / 'llb-boden4' / 'welt' / 'schichten')
    parser.add_argument(
        '--client', type=Path,
        default=Path.home() / 'Applications' / 'Games'
        / 'Der Herr der Ringe Online' / 'client_cell_1.dat')
    args = parser.parse_args()
    quelle = args.quelle.expanduser()
    ziel = args.ziel.expanduser()
    if quelle.resolve() != ziel.resolve():
        if ziel.exists():
            shutil.rmtree(ziel)
        shutil.copytree(quelle, ziel, symlinks=True)

    sys.path.insert(0, str(Path.home() / 'Developer' / 'Lotro' / 'lotro-dat-exporter'))
    from llb.dat.archive import DatArchive

    package = json.loads((ziel / 'index.json').read_text(encoding='utf-8'))
    blocks = package['blocks']
    schatten = bytearray()
    dunkel = 0
    gesamt = 0
    werte = set()
    with DatArchive(args.client.expanduser()) as archive:
        for block in blocks:
            bx = int(block['bx'])
            by = int(block['by'])
            did = 0x80010000 | (bx << 8) | by
            data = archive.read(did)
            if data is None:
                raise SystemExit(f'block {bx}_{by}: record {did:08X} missing')
            if len(data) < MASK_OFFSET + MASK_LEN:
                raise SystemExit(f'block {bx}_{by}: record {did:08X} too short')
            count, = struct.unpack_from('<I', data, MASK_COUNT_OFFSET)
            if count != MASK_LEN:
                raise SystemExit(
                    f'block {bx}_{by}: mask count at +0x893 is {count}, not {MASK_LEN}')
            mask = data[MASK_OFFSET:MASK_OFFSET + MASK_LEN]
            werte.update(mask)
            dunkel += sum(1 for value in mask if value != 255)
            gesamt += len(mask)
            schatten += mask
    (ziel / 'schatten.bin').write_bytes(bytes(schatten))
    package['version'] = 4
    package['schattenDatei'] = 'schatten.bin'
    package['schatten'] = {
        'breite': SIDE, 'hoehe': SIDE, 'lage': 'heightLayer',
        'quelle': 'client_cell_1.dat 0x8001xxyy +0x897 (33x33 u8)',
        'werte': sorted(werte), 'dunkel': dunkel, 'gesamt': gesamt,
        'bytes': len(schatten),
        'bakedShadowClient': (
            'Render-Target [0x1b7fd34], Render.LandscapeStaticObjectShadows, '
            'nicht in DAT; 33x33-Blockmaske als materialisierter Ersatz'),
    }
    package['stats']['gpuSchatten'] = len(schatten)
    package['stats']['gpuBytes'] = (
        package['stats']['gpuTexturen'] + package['stats']['gpuMasken']
        + package['stats']['gpuGeometrie'] + len(schatten))
    index = ziel / 'index.json'
    index.write_text(json.dumps(package, indent=1, ensure_ascii=False) + '\n',
                     encoding='utf-8')
    print(f'Stufe 4: {len(blocks)} Bloecke, Schattenmaske {len(schatten)} B '
          f'({ziel / "schatten.bin"})')
    print(f'Werte {sorted(werte)}, dunkle Knoten {dunkel}/{gesamt} '
          f'({100.0 * dunkel / gesamt:.2f}%)')
    print(f'GPU gesamt {package["stats"]["gpuBytes"]} B '
          f'(+{len(schatten)} B Schatten)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
