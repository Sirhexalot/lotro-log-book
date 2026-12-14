#!/usr/bin/env python3
"""Export one land block's ground layer rows for the Schichten stage (Stufe 1).

Reads the cell record, its layer rows (material, A8 mask, triangle range) and
writes a small browser package that lets the viewer draw the rows as their own
triangle sets: albedo with world UV, A8 mask as coverage, stored order.

    python3 experimente/weltkarte/3d/export_schichten.py --block 122_118
    python3 experimente/weltkarte/3d/export_schichten.py --block 122_118 --alle

``--block`` is ``<bx>_<by>``; the record id is 0x80000000 | region<<16 | bx<<8 | by.
Default writes the three active base rows (material ids 0, 1, 2 of the Wiese
record, the shallowest depths); ``--alle`` writes every row with triangles.

Output (default ``~/.cache/llb-boden1/welt/schichten``):

    index.json                 rows, material scales, file and byte table
    hoehe.bin                  33x33 uint16, client storage order
    indizes.bin                the block's index buffer, uint16
    texturen/<DID>.ktx         albedo mip chain (DXT1/3/5 or raw)
    masken/<DID>.bin           A8 mask, raw bytes
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import build_boden  # noqa: E402
import build_live_boden  # noqa: E402

ZIEL = Path.home() / '.cache' / 'llb-boden1' / 'welt' / 'schichten'
BASE_ROWS = (0, 1, 2)


def material_row(client, mid):
    material = client.materials[mid]
    return {
        'mid': mid,
        'name': material.name,
        'diffuse': f'{material.diffuse:08X}',
        'depth': material.depth,
        'u': material.u,
        'v': material.v,
        'rotation': material.rot,
        'axis': material.axis,
        'scale_offset': [material.scale_u, material.offset_u,
                         material.scale_v, material.offset_v],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--block', default='122_118',
                        help='bx_by, default 122_118 (Wiese, 80017A76)')
    parser.add_argument('--region', type=int, default=1)
    parser.add_argument('--alle', action='store_true',
                        help='every row with triangles, not only materials 0/1/2')
    parser.add_argument('--ziel', type=Path, default=ZIEL)
    args = parser.parse_args()
    try:
        bx, by = (int(value) for value in args.block.split('_'))
    except ValueError:
        raise SystemExit('--block needs bx_by, e.g. 122_118')

    client = build_boden.Client(args.region)
    block = client.block(bx, by)
    if args.alle:
        rows = [row for row in block.layers if row[4]]
    else:
        rows = [row for row in block.layers if row[0] in BASE_ROWS and row[4]]
    if not rows:
        raise SystemExit('no layer rows with triangles in %s' % args.block)

    ziel = args.ziel.expanduser()
    (ziel / 'texturen').mkdir(parents=True, exist_ok=True)
    (ziel / 'masken').mkdir(parents=True, exist_ok=True)

    heights = block.heights.values
    (ziel / 'hoehe.bin').write_bytes(struct.pack(f'<{len(heights)}H', *heights))
    (ziel / 'indizes.bin').write_bytes(struct.pack(f'<{len(block.indices)}H',
                                                   *block.indices))

    texturen = {}
    masks = {}
    rows_out = []
    for mid, mask, flags, start, faces, low, span in rows:
        entry = material_row(client, mid)
        entry.update({'mask': f'{mask:08X}' if mask else None,
                      'start': start, 'faces': faces, 'low': low, 'span': span})
        rows_out.append(entry)
        did = entry['diffuse']
        if did not in texturen:
            levels = build_live_boden.mip_levels(client, client.materials[mid])
            if not levels:
                raise SystemExit('albedo %s (material %d) has no readable mip'
                                 % (did, mid))
            file = ziel / 'texturen' / f'{did}.ktx'
            size = build_live_boden.write_ktx(file, levels)
            texturen[did] = {'file': f'texturen/{did}.ktx', 'bytes': size,
                             'w': levels[0][0], 'h': levels[0][1],
                             'm': len(levels),
                             'f': levels[0][2].decode('latin-1').strip('\x00')}
        if mask:
            key = f'{mask:08X}'
            if key not in masks:
                image = client.mask(mask)
                if image is None:
                    raise SystemExit('A8 %s is not readable' % key)
                file = ziel / 'masken' / f'{key}.bin'
                file.write_bytes(image.tobytes())
                masks[key] = {'file': f'masken/{key}.bin', 'bytes': file.stat().st_size,
                              'w': image.width, 'h': image.height}

    meta = json.loads((Path.home() / '.cache' / 'llb-weltkarte-3d' / 'welt'
                       / 'meta.json').read_text(encoding='utf-8'))
    package = {
        'art': 'llb-schichten',
        'version': 1,
        'region': args.region,
        'block': {'bx': bx, 'by': by, 'did': f'{block.did:08X}'},
        'origin': meta['origin'],
        'blockSize': meta['block'],
        'gameUnits': build_boden.BLOCK_UNITS,
        'height': {'divisor': meta['height']['divisor'],
                   'offset': meta['height']['offset'],
                   'vertical': (meta.get('scales') or {}).get(
                       str(args.region), meta['height']['vertical'])},
        'storedOrder': True,
        'rows': rows_out,
        'texturen': texturen,
        'masken': masks,
        'files': {'hoehe': 'hoehe.bin', 'indizes': 'indizes.bin'},
    }
    index = ziel / 'index.json'
    index.write_text(json.dumps(package, indent=1, ensure_ascii=False) + '\n',
                     encoding='utf-8')

    hoebe = sum(t['bytes'] for t in texturen.values())
    mask_bytes = sum(m['bytes'] for m in masks.values())
    tri = sum(row['faces'] for row in rows_out)
    total = (index.stat().st_size + (ziel / 'hoehe.bin').stat().st_size
             + (ziel / 'indizes.bin').stat().st_size + hoebe + mask_bytes)
    print(f'{block.did:08X} ({bx},{by}): {len(rows_out)} Zeilen, {tri} Dreiecke, '
          f'{len(texturen)} Texturen {hoebe} B, {len(masks)} Masken {mask_bytes} B')
    for row in rows_out:
        print(f"  Material {row['mid']:3d} {row['name']:34s} depth {row['depth']:4d} "
              f"mask {row['mask'] or '-':>8s} start {row['start']:6d} "
              f"faces {row['faces']:5d}")
    print(f'  Paket {total} B in {ziel}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
