#!/usr/bin/env python3
"""Export a small live-renderer package for three Bree blocks.

Reads the local client (heights, layer table, triangle index buffer, A8
coverage masks and native albedo/normal mip chains) and writes a package a browser can
load without a converter:

    paket/manifest.json
    paket/bloecke/<by>_<bx>.json       layer table, heights, index buffer
    paket/bloecke/<by>_<bx>.hoehe.bin  33x33 uint16, storage order of 0x8001
    paket/bloecke/<by>_<bx>.index.bin  uint16 triangle indices
    paket/masken/<did>.bin             A8 coverage mask, native resolution
    paket/texturen/<did>.ktx           DXT1/3/5 or RGB8 with the client's own mip chain
    paket/texturen/<did>.webp          fallback for browsers without S3TC

The three sample blocks are the ones named in the task (by/bx):
117/119 Bree town, 119/117 farmland, 119/120 forest.

    python3 experimente/weltkarte/3d/poc-live/export_paket.py
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from build_boden import Client
from build_live_boden import surface, write_ktx
from PIL import Image

BLOCKS = [(117, 119, 'Bree-Stadt'), (119, 117, 'Acker'), (119, 120, 'Wald')]
WASSER_BLOCKS = {
    'fluss': [(121, 116), (121, 115), (122, 115), (122, 116)],
    'see': [(138, 100), (138, 101), (139, 100), (139, 101)],
}
BAKE = Path.home() / '.cache/llb-boden-back/v4/r1'
ATLAS_BAKE = Path.home() / '.cache/llb-weltkarte-3d/welt/boden'
WATER_SHARD = Path.home() / '.cache/llb-water-areas-rebuild/catalogue/water-areas.json'
TERRAIN = Path.home() / '.cache/llb-terrain/public'
ZIEL = Path.home() / '.cache/llb-weltkarte-poc-live/paket'

def normal_references(data):
    """Secondary texture DID at +66 in each 90-byte Eriador material tail."""
    table, count = struct.unpack_from('<2I', data)
    assert table == 0x19000000
    result, offset = {}, 8
    for _ in range(count):
        mid, length = struct.unpack_from('<IB', data, offset)
        tail = offset + 5 + length
        result[mid], = struct.unpack_from('<I', data, tail + 66)
        offset = tail + 90
    assert offset == len(data)
    return result


def mip_levels(client, did):
    """Native mip chain, largest first, down to 4×4 (aligned KTX rows)."""
    data = client.general.read(did)
    if not data:
        return []
    _, kind, count = struct.unpack_from('<IBI', data, 0)
    if kind != 2:
        return []
    levels = []
    for mip in struct.unpack_from(f'<{count}I', data, 9):
        _, payload = client.source(mip)
        if payload is None:
            continue
        w, h, fourcc, body = surface(payload)
        if w < 4 or h < 4:
            continue
        levels.append((w, h, fourcc, body, mip))
    levels.sort(key=lambda row: row[0], reverse=True)
    return levels


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ziel', type=Path, default=ZIEL)
    parser.add_argument('--szene', choices=WASSER_BLOCKS)
    parser.add_argument('--wasser-shard', type=Path, default=WATER_SHARD)
    parser.add_argument('--webp', type=int, default=90, help='fallback WebP quality')
    parser.add_argument('--bloecke', help='by,bx pairs separated by ";", e.g. '
                        '"118,117;118,118" (overrides the three default blocks)')
    parser.add_argument('--ohne-vergleich', action='store_true',
                        help='skip the bake/radar panels (blocks without them)')
    args = parser.parse_args(argv)
    target = args.ziel.expanduser()
    selected = BLOCKS
    if args.bloecke:
        selected = []
        for pair in args.bloecke.split(';'):
            by, bx = (int(part) for part in pair.split(','))
            selected.append((by, bx, f'Block {by}/{bx}'))
    if args.szene:
        from export_wasser import export_water
        target /= args.szene
        selected = [(by, bx, args.szene) for by, bx in WASSER_BLOCKS[args.szene]]
    for sub in ('bloecke', 'masken', 'texturen'):
        (target / sub).mkdir(parents=True, exist_ok=True)

    man = json.loads((TERRAIN / 'manifest.json').read_text())
    stand = man['version']

    client = Client()
    try:
        blocks = {}
        materials = {}
        textures = {}
        normal_refs = normal_references(client.general.read(0x19000000))
        mask_files = {}
        bericht = {'bloecke': {}, 'texturenGesamt': 0, 'maskenGesamt': 0}

        def export_mask(mask_id):
            key = f'{mask_id:08X}'
            if not mask_id or key in mask_files:
                return
            _, data = client.source(mask_id)
            if data is None:
                mask_files[key] = None
                return
            width, height, fmt, size = struct.unpack_from('<4I', data, 8)
            if fmt != 0x1C or 24 + size != len(data):
                raise ValueError(f'mask {mask_id:08X}: format {fmt:#x}')
            name = f'{key}.bin'
            (target / 'masken' / name).write_bytes(data[24:])
            mask_files[key] = {'datei': f'masken/{name}', 'breite': width,
                               'hoehe': height, 'bytes': size}

        def export_texture(did, normal=False):
            key = f'{did:08X}'
            if key in textures:
                return
            levels = mip_levels(client, did)
            if not levels:
                if normal:
                    raise ValueError(f'normal texture {did:08X}: no mip levels')
                textures[key] = None
                return
            name = f'{did:08X}'
            ktx_bytes = write_ktx(target / 'texturen' / f'{name}.ktx',
                                  [level[:4] for level in levels])
            # Decode level 0 through the same path the bake uses.
            image = client.decoded(levels[0][4])
            if image is None:
                textures[key] = {'ktx': f'texturen/{name}.ktx', 'ktxBytes': ktx_bytes,
                                 'webp': None, 'webpBytes': 0,
                                 'breite': levels[0][0], 'hoehe': levels[0][1],
                                 'format': levels[0][2].decode('ascii'),
                                 'stufen': len(levels)}
                return
            # Colour/gloss uses the decoded alpha too, including the WebP path.
            if not normal:
                from build_boden import decode_surface
                _, payload = client.source(levels[0][4])
                image, _ = decode_surface(payload)
            image = image.convert('RGB' if normal else 'RGBA')
            webp = target / 'texturen' / f'{name}.webp'
            image.save(webp, 'WEBP', quality=args.webp, method=4, lossless=normal)
            textures[key] = {'ktx': f'texturen/{name}.ktx', 'ktxBytes': ktx_bytes,
                             'webp': f'texturen/{name}.webp',
                             'webpBytes': webp.stat().st_size,
                             'breite': levels[0][0], 'hoehe': levels[0][1],
                             'format': ('RGB8' if levels[0][2] == b'\x14\0\0\0'
                                        else levels[0][2].decode('ascii')),
                             'stufen': len(levels), 'webpVerlustfrei': normal}

        bake_info = {}
        for by, bx, label in selected:
            block = client.block(bx, by)
            layers = []
            used_materials = []
            used_masks = set()
            for mid, mask, flags, start, faces, low, span in block.layers:
                material = client.materials[mid]
                if faces:
                    used_materials.append(mid)
                    if mask:
                        used_masks.add(mask)
                layers.append({'m': mid, 'mask': f'{mask:08X}' if mask else None,
                               'start': start, 'count': faces * 3,
                               'dreiecke': faces, 'low': low, 'span': span})
            for mid in used_materials:
                material = client.materials[mid]
                materials[mid] = material.as_json()
                export_texture(material.diffuse)
                normal = normal_refs[mid]
                if normal:
                    materials[mid]['normal'] = f'{normal:08X}'
                    export_texture(normal, normal=True)
            for mask in used_masks:
                export_mask(mask)

            heights = block.heights.values
            if len(heights) != 33 * 33:
                raise ValueError(f'block {by}/{bx}: {len(heights)} height samples')
            height_path = target / 'bloecke' / f'{by}_{bx}.hoehe.bin'
            height_path.write_bytes(struct.pack('<1089H', *heights))
            index_path = target / 'bloecke' / f'{by}_{bx}.index.bin'
            index_path.write_bytes(struct.pack(f'<{len(block.indices)}H', *block.indices))
            block_json = {
                'bx': bx, 'by': by, 'name': label, 'did': f'{block.did:08X}',
                'hoehe': f'bloecke/{by}_{bx}.hoehe.bin',
                'indizes': f'bloecke/{by}_{bx}.index.bin',
                'indizesAnzahl': len(block.indices),
                'schichten': layers,
                'materialien': used_materials,
            }
            block_path = target / 'bloecke' / f'{by}_{bx}.json'
            block_path.write_text(json.dumps(block_json, ensure_ascii=False, indent=1))
            blocks[f'{by}_{bx}'] = block_json

            # Compare images from the same block: latest 1024 bake and 200 px radar.
            tile = f'{by}_{bx}.webp'
            bake = BAKE / tile
            if args.szene == 'fluss':
                bake = next((ATLAS_BAKE / folder / tile for folder in ('r1-v6', 'r1-512-v6')
                             if (ATLAS_BAKE / folder / tile).exists()), bake)
            radar = TERRAIN / stand / 'r1' / '0' / f'{by}_{bx}.webp'
            bake_out = target / 'bake' / f'{by}_{bx}.webp'
            radar_out = target / 'radar' / f'{by}_{bx}.webp'
            (target / 'bake').mkdir(exist_ok=True)
            (target / 'radar').mkdir(exist_ok=True)
            if bake.exists():
                bake_out.write_bytes(bake.read_bytes())
                with Image.open(bake) as image:
                    bake_info[f'{by}_{bx}'] = {'datei': f'bake/{tile}', 'breite': image.width}
            elif not args.szene and not args.ohne_vergleich:
                raise SystemExit(f'missing bake {bake}')
            if radar.exists():
                radar_out.write_bytes(radar.read_bytes())
            elif not args.ohne_vergleich:
                raise SystemExit(f'missing radar {radar}')

            block_textures = sorted({materials[mid][key] for mid in used_materials
                                     for key in ('diffuse', 'normal') if key in materials[mid]})
            texture_bytes = sum((textures[did] or {}).get('ktxBytes', 0) or 0
                                for did in block_textures)
            texture_webp = sum((textures[did] or {}).get('webpBytes', 0) or 0
                               for did in block_textures)
            mask_bytes = sum((mask_files[f'{m:08X}'] or {}).get('bytes', 0)
                             for m in sorted(used_masks))
            geometry_bytes = (block_path.stat().st_size + height_path.stat().st_size
                              + index_path.stat().st_size)
            bericht['bloecke'][f'{by}_{bx}'] = {
                'name': label, 'geometrieBytes': geometry_bytes,
                'maskenBytes': mask_bytes, 'masken': len(used_masks),
                'texturenBytesKtx': texture_bytes,
                'texturenBytesWebp': texture_webp,
                'texturen': len(block_textures),
                'bakeBytes': bake_out.stat().st_size if f'{by}_{bx}' in bake_info else 0,
                'radarBytes': radar_out.stat().st_size if radar_out.exists() else 0,
                'gesamtBytesKtx': geometry_bytes + mask_bytes + texture_bytes,
                'gesamtBytesWebp': geometry_bytes + mask_bytes + texture_webp,
            }

        manifest = {
            'format': 1,
            'quelle': 'client_cell_1.dat, client_general.dat, client_surface*.dat',
            'stand': stand,
            'blockGroesse': 0.8,
            'blockEinheiten': 160.0,
            'hoehenSkala': {'divisor': 32.0, 'offset': -9.0, 'vertikal': 0.0025},
            'bloecke': blocks,
            'materialien': materials,
            'texturen': textures,
            'masken': {key: value for key, value in mask_files.items() if value},
            'bake': bake_info,
            'radar': {f'{by}_{bx}': {'datei': f'radar/{by}_{bx}.webp', 'breite': 200}
                      for by, bx, _ in selected},
            'bericht': bericht,
        }
        if args.szene:
            manifest['wasser'] = export_water(client, target, args.wasser_shard, args.szene, blocks)
        (target / 'manifest.json').write_text(
            json.dumps(manifest, ensure_ascii=False, indent=1))
    finally:
        client.close()

    lines = ['# Live-Paket Bree (3 Bloecke)', '',
             '| Block | Texturen | KTX | WebP | Masken | Geometrie | Bake | Radar |',
             '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for key, row in bericht['bloecke'].items():
        kb = lambda n: f'{n / 1024:.0f} KiB' if n < 1024 * 1024 else f'{n / 1024 / 1024:.2f} MiB'
        lines.append(f"| {key} {row['name']} | {row['texturen']} | "
                     f"{kb(row['texturenBytesKtx'])} | {kb(row['texturenBytesWebp'])} | "
                     f"{kb(row['maskenBytes'])} | {kb(row['geometrieBytes'])} | "
                     f"{kb(row['bakeBytes'])} | {kb(row['radarBytes'])} |")
    total = sum(row['gesamtBytesKtx'] for row in bericht['bloecke'].values())
    total_webp = sum(row['gesamtBytesWebp'] for row in bericht['bloecke'].values())
    lines += ['', f'Summe drei Bloecke: {total / 1024 / 1024:.2f} MiB (KTX), '
                  f'{total_webp / 1024 / 1024:.2f} MiB (WebP-Fallback).']
    (target / 'bericht.md').write_text('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    print('Paket:', target)


if __name__ == '__main__':
    main()
