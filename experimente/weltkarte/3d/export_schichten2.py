#!/usr/bin/env python3
"""Export a 6x6 test square around block 122_118 for the Schichten stage (Stufe 2).

Reads every block in the square (default bx 119..124, by 115..120), ALL layer
rows with triangles, and writes one shared package:

    index.json                         blocks, rows, shared textures/masks
    bloecke/<by>_<bx>.hoehe.bin        33x33 uint16, client storage order
    bloecke/<by>_<bx>.indizes.bin      block index buffer, uint16
    texturen/<DID>.ktx                 albedo mip chain, written once per DID
    masken/<DID>.bin                   A8 mask, written once per DID

Each row carries ``coverage`` = c_MaterialDiffuseTimesAmbientLight.w. The
material record 0x19000000 has no readable float opacity/coverage field (its
90-byte tail ends in f32 8.0 and has only integer flags); so the factor stays
1.0 and is stated as such.

    python3 experimente/weltkarte/3d/export_schichten2.py \
        --ziel ~/.cache/llb-boden2/welt/schichten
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

ZIEL = Path.home() / '.cache' / 'llb-boden2' / 'welt' / 'schichten'
WELT = Path.home() / '.cache' / 'llb-welt-neu-schatten'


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
        # Material record 0x19000000 tail (90 bytes) has no readable coverage
        # factor; c_MaterialDiffuseTimesAmbientLight.w stays 1.0.
        'coverage': 1.0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--mitte', default='122_118', help='bx_by centre block')
    parser.add_argument('--quadrat', type=int, default=6, help='square side in blocks')
    parser.add_argument('--region', type=int, default=1)
    parser.add_argument('--ziel', type=Path, default=ZIEL)
    args = parser.parse_args()
    mx, my = (int(value) for value in args.mitte.split('_'))
    lo = -(args.quadrat // 2)
    bx_list = range(mx + lo, mx + lo + args.quadrat)
    by_list = range(my + lo, my + lo + args.quadrat)

    client = build_boden.Client(args.region)
    ziel = args.ziel.expanduser()
    (ziel / 'bloecke').mkdir(parents=True, exist_ok=True)
    (ziel / 'texturen').mkdir(parents=True, exist_ok=True)
    (ziel / 'masken').mkdir(parents=True, exist_ok=True)

    meta = json.loads((WELT / 'meta.json').read_text(encoding='utf-8'))
    height = {
        'divisor': meta['height']['divisor'],
        'offset': meta['height']['offset'],
        'vertical': (meta.get('scales') or {}).get(
            str(args.region), meta['height']['vertical']),
    }

    texturen = {}
    masken = {}
    blocks = []
    total_rows = total_zero = total_faces = 0
    for bx in bx_list:
        for by in by_list:
            block = client.block(bx, by)
            rows = []
            zero = 0
            for mid, mask, flags, start, faces, low, span in block.layers:
                if not faces:
                    zero += 1
                    continue
                entry = material_row(client, mid)
                entry.update({
                    'mask': f'{mask:08X}' if mask else None,
                    'start': start, 'faces': faces, 'low': low, 'span': span,
                })
                rows.append(entry)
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
                                     'm': len(levels), 'f': levels[0][2].decode('latin-1').strip('\x00')}
                if mask:
                    key = f'{mask:08X}'
                    if key not in masken:
                        image = client.mask(mask)
                        if image is None:
                            raise SystemExit('A8 %s is not readable' % key)
                        file = ziel / 'masken' / f'{key}.bin'
                        file.write_bytes(image.tobytes())
                        masken[key] = {'file': f'masken/{key}.bin',
                                       'bytes': file.stat().st_size,
                                       'w': image.width, 'h': image.height}
            heights = block.heights.values
            hname = f'bloecke/{by}_{bx}.hoehe.bin'
            iname = f'bloecke/{by}_{bx}.indizes.bin'
            (ziel / hname).write_bytes(struct.pack(f'<{len(heights)}H', *heights))
            (ziel / iname).write_bytes(struct.pack(f'<{len(block.indices)}H',
                                                   *block.indices))
            blocks.append({
                'bx': bx, 'by': by, 'did': f'{block.did:08X}',
                'rows': rows, 'zeroRows': zero,
                'hoehe': hname, 'indizes': iname,
            })
            total_rows += len(rows)
            total_zero += zero
            total_faces += sum(row['faces'] for row in rows)

    package = {
        'art': 'llb-schichten-quadrat',
        'version': 2,
        'region': args.region,
        'quadrat': {'mitte': [mx, my], 'groesse': args.quadrat,
                    'bx': [bx_list[0], bx_list[-1]],
                    'by': [by_list[0], by_list[-1]]},
        'origin': meta['origin'],
        'blockSize': meta['block'],
        'gameUnits': build_boden.BLOCK_UNITS,
        'height': height,
        'storedOrder': True,
        'coverageQuelle': ('Materialrecord 0x19000000 enthaelt kein lesbares '
                           'Deckungsfeld; c_MaterialDiffuseTimesAmbientLight.w = 1.0'),
        'blocks': blocks,
        'texturen': texturen,
        'masken': masken,
    }
    index = ziel / 'index.json'
    index.write_text(json.dumps(package, indent=1, ensure_ascii=False) + '\n',
                     encoding='utf-8')
    tex_bytes = sum(t['bytes'] for t in texturen.values())
    mask_bytes = sum(m['bytes'] for m in masken.values())
    geo_bytes = sum((ziel / b['hoehe']).stat().st_size
                    + (ziel / b['indizes']).stat().st_size for b in blocks)
    print(f'Quadrat {bx_list[0]}..{bx_list[-1]} x {by_list[0]}..{by_list[-1]}: '
          f'{len(blocks)} Bloecke, {total_rows} Zeilen mit Dreiecken '
          f'({total_zero} Nullzeilen), {total_faces} Dreiecke')
    print(f'Texturen {len(texturen)} ({tex_bytes} B), Masken {len(masken)} '
          f'({mask_bytes} B), Geometrie {geo_bytes} B, index.json '
          f'{index.stat().st_size} B')
    print(f'Paket {index.stat().st_size + tex_bytes + mask_bytes + geo_bytes} B in {ziel}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
