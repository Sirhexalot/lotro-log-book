#!/usr/bin/env python3
"""Bundle the Stufe-2 Schichten package into one draw per block (Stufe 3).

Input is the Stufe-2 package (index.json, KTX albedos, A8 masks, block heights and
index buffers). Output is a self-contained Stufe-3 package:

    index.json                     blocks, flattened rows, arrays, offsets
    texturen/<DID>.ktx             albedo mip chains (unchanged copies)
    masken/a8-<n>.bin              concatenated A8 masks per texture-array chunk
    ecken.bin                      16-bit corner codes (grid vertex + row)
    hoehen.bin                     33x33 uint16 height grids of all blocks

Every corner code packs the 33x33 grid vertex (11 bits, 0..1088) and the block
local row index (5 bits, max 31). The block index buffer is replaced by a
non-indexed triangle list in stored row order, so one drawArrays call renders all
rows of a block. Albedos are grouped into WebGL2 TEXTURE_2D_ARRAYs by compressed
format and size; masks are grouped into R8 TEXTURE_2D_ARRAYs by size (chunks of at
most 256 layers), which stores the masks at their exact raw byte size.

    python3 experimente/weltkarte/3d/export_schichten3.py \
        --quelle ~/.cache/llb-boden2/welt/schichten \
        --ziel ~/.cache/llb-boden3/welt/schichten
"""
from __future__ import annotations

import argparse
import json
import shutil
import struct
from pathlib import Path

MAX_MASK_LAYERS = 256
SIDE = 33
MAX_GRID = SIDE * SIDE


def ktx_payload_bytes(data: bytes) -> int:
    levels = struct.unpack_from('<I', data, 56)[0]
    key_bytes = struct.unpack_from('<I', data, 60)[0]
    offset = 64 + key_bytes
    total = 0
    for _ in range(levels):
        size = struct.unpack_from('<I', data, offset)[0]
        offset += 4 + size
        total += size
    return total


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        '--quelle', type=Path,
        default=Path.home() / '.cache' / 'llb-boden2' / 'welt' / 'schichten')
    parser.add_argument(
        '--ziel', type=Path,
        default=Path.home() / '.cache' / 'llb-boden3' / 'welt' / 'schichten')
    args = parser.parse_args()
    quelle = args.quelle.expanduser()
    ziel = args.ziel.expanduser()
    source = json.loads((quelle / 'index.json').read_text(encoding='utf-8'))

    (ziel / 'texturen').mkdir(parents=True, exist_ok=True)
    (ziel / 'masken').mkdir(parents=True, exist_ok=True)

    # --- albedo texture arrays: group by compressed format and size -------------
    groups: dict[tuple[str, int, int], list[str]] = {}
    for did, info in source['texturen'].items():
        groups.setdefault((info['f'], int(info['w']), int(info['h'])), []).append(did)
    order = sorted(groups.keys(), key=lambda key: (key[0], -key[1], key[1]))
    texture_arrays = []
    texturen = {}
    gpu_texturen = 0
    for array_id, key in enumerate(order):
        fmt, width, height = key
        dids = sorted(groups[key])
        mips = None
        for layer, did in enumerate(dids):
            info = source['texturen'][did]
            src = quelle / info['file']
            dst = ziel / info['file']
            shutil.copyfile(src, dst)
            data = src.read_bytes()
            m = int(info['m'])
            if mips is None:
                mips = m
            elif mips != m:
                raise SystemExit(f'mip count differs in array {key}: {did} {m} vs {mips}')
            texturen[did] = {
                'array': array_id, 'layer': layer,
                'file': info['file'], 'w': width, 'h': height, 'f': fmt,
                'm': m, 'bytes': info['bytes'],
            }
            gpu_texturen += ktx_payload_bytes(data)
        texture_arrays.append({
            'id': array_id, 'f': fmt, 'w': width, 'h': height,
            'layers': len(dids), 'dids': dids, 'm': mips,
        })

    # --- mask arrays: R8 texture arrays per size, chunks of <= 256 layers -------
    by_size: dict[tuple[int, int], list[str]] = {}
    for did, info in source['masken'].items():
        by_size.setdefault((int(info['w']), int(info['h'])), []).append(did)
    mask_arrays = []
    masken = {}
    gpu_masken = 0
    for (width, height) in sorted(by_size.keys()):
        dids = sorted(by_size[(width, height)])
        for start in range(0, len(dids), MAX_MASK_LAYERS):
            chunk = dids[start:start + MAX_MASK_LAYERS]
            klasse = len(mask_arrays) + 1
            blob = bytearray()
            for layer, did in enumerate(chunk):
                raw = (quelle / source['masken'][did]['file']).read_bytes()
                if len(raw) != width * height:
                    raise SystemExit(f'mask {did}: {len(raw)} bytes for {width}x{height}')
                blob += raw
                masken[did] = {'klasse': klasse, 'layer': layer}
            name = f'masken/a8-{width}-{start // MAX_MASK_LAYERS}.bin'
            (ziel / name).write_bytes(bytes(blob))
            gpu_masken += len(blob)
            mask_arrays.append({
                'klasse': klasse, 'w': width, 'h': height,
                'layers': len(chunk), 'file': name, 'bytes': len(blob),
            })

    # --- corners, rows and height grids ----------------------------------------
    ecken = bytearray()
    hoehen = bytearray()
    zeilen = []
    blocks = []
    gpu_ecken = 0
    for height_layer, block in enumerate(source['blocks']):
        indices = struct.unpack(
            '<%dH' % ((quelle / block['indizes']).stat().st_size // 2),
            (quelle / block['indizes']).read_bytes())
        height_bytes = (quelle / block['hoehe']).read_bytes()
        if len(height_bytes) != SIDE * SIDE * 2:
            raise SystemExit(f"block {block['bx']}_{block['by']}: height size")
        hoehen += height_bytes
        row_base = len(zeilen)
        corner_offset = len(ecken)
        corner_count = 0
        for local_row, row in enumerate(block['rows']):
            if local_row >= 32:
                raise SystemExit(f"block {block['bx']}_{block['by']}: more than 32 rows")
            cell = {
                'diffuse': row['diffuse'],
                'texArray': texturen[row['diffuse']]['array'],
                'texLayer': texturen[row['diffuse']]['layer'],
                'u': row['u'],
                'v': row['v'],
                'rotation': row['rotation'],
                'coverage': row.get('coverage', 1.0),
            }
            scale = row.get('scale_offset') or [1, 0, 1, 0]
            su = scale[0] or 1
            sv = scale[2] or 1
            cell['uEff'] = row['u'] * su
            cell['vEff'] = row['v'] * sv
            mask = row.get('mask')
            if mask:
                if mask not in masken:
                    raise SystemExit(f'mask {mask} missing')
                cell['maskKlasse'] = masken[mask]['klasse']
                cell['maskLayer'] = masken[mask]['layer']
            else:
                cell['maskKlasse'] = 0
                cell['maskLayer'] = 0
            zeilen.append(cell)
            first = row['start']
            count = row['faces'] * 3
            if first + count > len(indices):
                raise SystemExit(
                    f"block {block['bx']}_{block['by']} row {local_row}: "
                    f'{first}+{count} > {len(indices)}')
            for index in indices[first:first + count]:
                if index >= MAX_GRID:
                    raise SystemExit(
                        f"block {block['bx']}_{block['by']}: grid index {index}")
                ecken += struct.pack('<H', index | (local_row << 11))
            corner_count += count
        gpu_ecken += corner_count * 2
        blocks.append({
            'bx': block['bx'], 'by': block['by'], 'did': block['did'],
            'heightLayer': height_layer,
            'rowBase': row_base, 'zeilen': len(block['rows']),
            'cornerOffset': corner_offset, 'cornerCount': corner_count,
        })
    (ziel / 'ecken.bin').write_bytes(bytes(ecken))
    (ziel / 'hoehen.bin').write_bytes(bytes(hoehen))

    # row data texture: 2 RGBA32F texels per row = 32 B per row
    gpu_zeilen = len(zeilen) * 2 * 16
    gpu_geometrie = gpu_ecken + len(hoehen) + gpu_zeilen
    gpu_texturen_gerundet = gpu_texturen
    package = {
        'art': 'llb-schichten-quadrat',
        'version': 3,
        'bundelung': 'texturarrays+maskenarrays+eckenindex',
        'region': source['region'],
        'quadrat': source['quadrat'],
        'origin': source['origin'],
        'blockSize': source['blockSize'],
        'gameUnits': source['gameUnits'],
        'height': source['height'],
        'storedOrder': True,
        'coverageQuelle': source.get('coverageQuelle'),
        'texturArrays': texture_arrays,
        'texturen': texturen,
        'maskArrays': mask_arrays,
        'masken': masken,
        'zeilen': zeilen,
        'blocks': blocks,
        'eckenDatei': 'ecken.bin',
        'hoehenDatei': 'hoehen.bin',
        'stats': {
            'bloecke': len(blocks),
            'zeilen': len(zeilen),
            'dreiecke': len(ecken) // 6,
            'ecken': len(ecken) // 2,
            'draws': len(blocks),
            'gpuTexturen': gpu_texturen_gerundet,
            'gpuMasken': gpu_masken,
            'gpuGeometrie': gpu_geometrie,
            'gpuBytes': gpu_texturen_gerundet + gpu_masken + gpu_geometrie,
            'gpuEcken': gpu_ecken,
            'gpuHoehen': len(hoehen),
            'gpuZeilen': gpu_zeilen,
        },
    }
    index = ziel / 'index.json'
    index.write_text(json.dumps(package, indent=1, ensure_ascii=False) + '\n',
                     encoding='utf-8')
    file_bytes = (index.stat().st_size + sum(t['bytes'] for t in source['texturen'].values())
                  + gpu_masken + len(ecken) + len(hoehen))
    print(f"Stufe 3: {len(blocks)} Bloecke, {len(zeilen)} Zeilen, "
          f"{len(ecken) // 6} Dreiecke, {len(ecken) // 2} Ecken")
    print(f"Textur-Arrays {len(texture_arrays)} "
          f"({', '.join('%s %dx%d x%d' % (a['f'], a['w'], a['h'], a['layers']) for a in texture_arrays)}), "
          f"GPU {gpu_texturen} B")
    print(f"Masken-Arrays {len(mask_arrays)} "
          f"({', '.join('%dx%d x%d' % (a['w'], a['h'], a['layers']) for a in mask_arrays)}), "
          f"GPU {gpu_masken} B")
    print(f"Geometrie GPU {gpu_geometrie} B (Ecken {gpu_ecken}, Hoehen {len(hoehen)}, "
          f"Zeilen {gpu_zeilen}); Paket {file_bytes} B")
    print(f"GPU gesamt {package['stats']['gpuBytes']} B in {ziel}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
