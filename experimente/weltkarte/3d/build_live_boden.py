#!/usr/bin/env python3
"""Export the live ground package for the atlas area around Bree (version 10).

Reads every landblock that the delivered material bake covers (core, ring and
far: 1.158 blocks), the ``0x19000000`` material table, the A8 splat masks and
the client DXT mip chains. Writes a browser-ready package:

    liveboden/manifest.json                 version 10, blocks, materials, textures
    liveboden/bloecke/<by>_<bx>.hoehe.bin   33x33 uint16, 0x8001 storage order
    liveboden/bloecke/<by>_<bx>.index.bin   uint16 triangle indices
    liveboden/bloecke/<by>_<bx>.basis.bin   zlib: 1024 uint16 base materials +
                                            1024 uint8 layer coverage per cell
    liveboden/masken/<DID>.bin              A8, native 128/256/512
    liveboden/texturen/<DID>.ktx            DXT1/3/5 with the client mip chain

Textures and masks are written once and shared across blocks. The package is
served from ``~/.cache/llb-weltkarte-3d/welt/liveboden``; the bake stays under
``boden/`` as the fallback.

Version 10 adds the block's base material grid (``Block.basis``), the 32x32
material grid that sits behind the layer triangles in the client record, plus
the per-cell share of layer alpha. The base grid is the client's own underlay:
it fills the cells where the layer stack has no triangles or no alpha, which
today show the radar image through the forest block 119_120.

    python3 experimente/weltkarte/3d/build_live_boden.py
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import time
import zlib
from collections import Counter
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(Path.home() / 'Developer' / 'Lotro' / 'lotro-dat-exporter'))

import build_boden  # noqa: E402
from build_boden import Client, ORIENTATIONS  # noqa: E402

WELT = Path.home() / '.cache/llb-weltkarte-3d/welt'
ZIEL = WELT / 'liveboden'
META = WELT / 'meta.json'
VERSION = 11
KTX_ID = b'\xabKTX 11\xbb\r\n\x1a\n'
GL_RGB = 0x1907
GL_RGBA = 0x1908
GL_RGB8 = 0x8051
GL_RGBA8 = 0x8058
GL_UNSIGNED_BYTE = 0x1401
KTX_FORMAT = {b'DXT1': 0x83F0, b'DXT3': 0x83F2, b'DXT5': 0x83F3}
RAW_FORMAT = {20: (3, GL_RGB, GL_RGB8), 21: (4, GL_RGBA, GL_RGBA8)}


def surface(data: bytes):
    did, flags, w, h, fmt, size = struct.unpack_from('<6I', data, 0)
    fourcc = struct.pack('<I', fmt)
    if fourcc not in KTX_FORMAT and fmt not in RAW_FORMAT:
        raise ValueError(f'surface {did:08X}: {w}x{h} {fourcc!r} {size}')
    if len(data) != 24 + size:
        raise ValueError(f'surface {did:08X}: {w}x{h} {fourcc!r} {size}')
    return w, h, fourcc, data[24:]


def write_ktx(path: Path, levels):
    width, height, fourcc, _ = levels[0]
    raw = fourcc not in KTX_FORMAT
    if raw:
        channels, gl_format, internal = RAW_FORMAT[int.from_bytes(fourcc, 'little')]
        base = gl_format
        type_, size = GL_UNSIGNED_BYTE, 1
    else:
        internal = KTX_FORMAT[fourcc]
        base = GL_RGB if fourcc == b'DXT1' else GL_RGBA
        gl_format = 0
        type_, size = 0, 1
    head = bytearray(KTX_ID)
    head += struct.pack('<13I', 0x04030201, type_, size, gl_format if raw else 0,
                        internal, base, width, height, 0, 0, 1, len(levels), 0)
    body = bytearray()
    for i, (w, h, fmt, payload) in enumerate(levels):
        if w != max(1, width >> i) or h != max(1, height >> i) or fmt != fourcc:
            raise ValueError(f'mip {i}: {w}x{h} {fmt!r}')
        if raw:
            # Client raw surfaces are BGR/BGRA; KTX carries RGB/RGBA.
            data = bytearray(len(payload))
            if channels == 4:
                data[0::4] = payload[2::4]
                data[1::4] = payload[1::4]
                data[2::4] = payload[0::4]
                data[3::4] = payload[3::4]
            else:
                data[0::3] = payload[2::3]
                data[1::3] = payload[1::3]
                data[2::3] = payload[0::3]
            payload = bytes(data)
        body += struct.pack('<I', len(payload)) + payload
    path.write_bytes(bytes(head + body))
    return len(head) + len(body)


def mip_levels(client, material):
    data = client.general.read(material.diffuse)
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
        levels.append((w, h, fourcc, body))
    levels.sort(key=lambda row: row[0], reverse=True)
    return levels


def coverage_image(client, block, size=64):
    """Share of the block without any layer alpha, as the bake sees it.

    Returns the 64x64 coverage image (0 = no layer alpha). Image x follows the
    client x index, image y is flipped: y = (32 - j) * scale, so that the PIL
    polygon fill and the flipped client mask share one orientation.
    """
    covered = Image.new('L', (size, size), 0)
    scale = size / 32.0
    for mid, mask, flags, start, faces, low, span in block.layers:
        if not faces:
            continue
        shape = Image.new('L', (size, size), 0)
        draw = ImageDraw.Draw(shape)
        indices = block.indices[start:start + 3 * faces]
        for tri in zip(indices[::3], indices[1::3], indices[2::3]):
            draw.polygon([((v % 33) * scale, (32 - v // 33) * scale) for v in tri], fill=255)
        if mask:
            image = client.mask(mask)
            if image is not None:
                alpha = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM).resize(
                    (size, size), Image.Resampling.BILINEAR)
                shape = ImageChops.multiply(shape, alpha)
        covered = ImageChops.lighter(covered, shape)
    return covered


def coverage_gap(covered, size=64):
    values = list(covered.get_flattened_data())
    return round(1.0 - sum(1 for v in values if v >= 8) / len(values), 4)


def coverage_cells(covered):
    """Mean layer alpha of every 32x32 base cell (1024 bytes, client x/z order).

    The blocks already hold the base grid; this is the alpha the layer stack
    reaches in the same cell, so the base underlay can fade in exactly where
    the layers leave room instead of replacing them.
    """
    flipped = covered.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    return flipped.resize((32, 32), Image.Resampling.BOX).tobytes()


def layer_cells(client, block, size=32):
    """Per layer: the 32x32 alpha of its triangles times its mask, in cell order.

    Row j of the result follows the client z index (south to north), so it lines
    up with the base grid and the mask uv exactly.
    """
    out = []
    scale = size / 32.0
    for mid, mask, flags, start, faces, low, span in block.layers:
        if not faces:
            continue
        shape = Image.new('L', (size, size), 0)
        draw = ImageDraw.Draw(shape)
        indices = block.indices[start:start + 3 * faces]
        for tri in zip(indices[::3], indices[1::3], indices[2::3]):
            draw.polygon([((v % 33) * scale, (32 - v // 33) * scale) for v in tri], fill=255)
        if mask:
            image = client.mask(mask)
            if image is not None:
                alpha = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM).resize(
                    (size, size), Image.Resampling.BILINEAR)
                shape = ImageChops.multiply(shape, alpha)
        rows = shape.get_flattened_data()
        cells = [rows[(size - 1 - j) * size + i] for j in range(size) for i in range(size)]
        out.append((mid, cells))
    return out


def far_grid(client, block, basis, size=128):
    """The far tier's material per base cell: the topmost layer that covers it.

    The client's base grid is a coarse bottom-layer hint and names grass where
    the layer stack shows roads, fields and cliff tops; at three to nine units
    that reads as colour patches. This grid keeps the client's own material
    table and the same 32x32 cells, but takes the material whose layer is drawn
    last at that cell, so roads and field edges survive the far tier. Where no
    layer covers a cell (water, gaps) the base grid stays.
    """
    cells = [None] * (size * size)
    depth = [-1] * (size * size)
    for mid, values in layer_cells(client, block, size):
        weight = client.materials[mid].as_json().get('depth', 0)
        for cell, alpha in enumerate(values):
            if alpha >= 128 and weight > depth[cell]:
                depth[cell] = weight
                cells[cell] = mid
    # Cells without a layer fall back to the client base grid (32x32, nearest).
    step = size // 32
    fallback = basis or [0] * 1024
    out = []
    for cell in range(size * size):
        if cells[cell] is not None:
            out.append(cells[cell])
        else:
            j, i = divmod(cell, size)
            out.append(fallback[(j // step) * 32 + (i // step)])
    return out


def block_basis(client, block):
    """The base material grid of a block, validated against the material table.

    ``Block.basis`` assumes one fixed offset behind the index buffer. That holds
    for the outdoor records but not for the two interior records 115_119 and
    116_117, where every value lands in foreign data. A grid is only accepted
    when all 1024 cells name a material of the table, so a wrong offset can
    never paint invented materials.
    """
    def valid(values):
        return values is not None and all(v in client.materials for v in values)

    if valid(block.basis):
        return block.basis
    data = client.cell.read(block.did)
    if not data or block.index_base is None:
        return None
    start = block.index_base + len(block.indices) * 2
    for gap in range(1, 10):
        end = start + gap + 1024 * 2
        if end > len(data):
            break
        values = list(struct.unpack_from('<1024H', data, start + gap))
        if valid(values):
            return values
    return None


def raw_image(level):
    """One uncompressed client surface level as an RGBA image.

    The client stores raw surfaces in BGR/BGRA order (``write_ktx`` swaps them
    for KTX); this is the same swap into a PIL image.
    """
    w, h, fourcc, body = level
    channels = RAW_FORMAT[int.from_bytes(fourcc, 'little')][0]
    data = bytearray(len(body))
    if channels == 4:
        data[0::4] = body[2::4]
        data[1::4] = body[1::4]
        data[2::4] = body[0::4]
        data[3::4] = body[3::4]
    else:
        data[0::3] = body[2::3]
        data[1::3] = body[1::3]
        data[2::3] = body[0::3]
    image = Image.frombytes('RGBA' if channels == 4 else 'RGB', (w, h), bytes(data))
    return image.convert('RGBA')


def write_fern(target, daten, roh):
    """The 128^2 mip of every ground texture as one file for the far tier.

    The far tier needs one texture per fragment-selected material, which only a
    texture array can serve in one draw call. A compressed array cannot mix
    DXT1/3/5, so every format gets its own array; the client's own mip levels
    down to 4x4 are copied byte for byte, so nothing is resampled and no BC
    decoder is needed. The two uncompressed ground surfaces of region 1 join a
    fourth, RGBA array instead (decoded here, 128^2).
    """
    gruppen = [b'DXT1', b'DXT3', b'DXT5', b'RAW']
    kante = 128
    schichten = [0, 0, 0, 0]
    groessen = [[], [], [], []]
    rows = {}
    blob = bytearray()
    for index, name in enumerate(gruppen[:3]):
        dids = sorted(d for d, (fourcc, levels) in daten.items() if fourcc == name)
        for did in dids:
            fourcc, levels = daten[did]
            used = [(w, h, body) for w, h, fmt, body in levels if w <= kante]
            if not used or used[0][0] != kante or len(used) < 2:
                continue
            sizes = [len(body) for w, h, body in used]
            if not groessen[index]:
                groessen[index] = sizes
            elif sizes != groessen[index]:
                continue
            rows[did] = [index, schichten[index]]
            schichten[index] += 1
            for w, h, body in used:
                blob += body
    # Uncompressed surfaces: one RGBA array, the client's own edge sizes.
    dids = sorted(roh)
    if dids:
        level = kante
        while level >= 4:
            groessen[3].append(level * level * 4)
            level //= 2
        for did in dids:
            rows[did] = [3, schichten[3]]
            schichten[3] += 1
            for level, size in enumerate(groessen[3]):
                edge = max(4, kante >> level)
                blob += roh[did].resize((edge, edge), Image.Resampling.LANCZOS).tobytes()
    for index in range(4):
        if not groessen[index]:
            groessen[index] = [0] * 2
    (target / 'fern.bin').write_bytes(bytes(blob))
    return {'d': 'fern.bin', 'kante': kante,
            'gruppen': [name.decode('ascii') for name in gruppen],
            'schichten': schichten, 'groessen': groessen,
            'texturen': rows, 'bytes': len(blob)}


def mask_chunks(masks):
    """Group a block's masks into RGBA chunks, four masks per texture.

    Masks of one block share their edge size; each chunk holds up to four of
    them in R, G, B and A, unused channels stay opaque. The shader picks its
    channel with a uniform selector, so packing costs no precision — the A8
    value lands byte for byte in its channel.
    """
    by_size = {}
    for did, (w, h, data) in masks.items():
        by_size.setdefault((w, h), []).append(did)
    table = {}
    chunks = []
    for (w, h), dids in sorted(by_size.items()):
        for start in range(0, len(dids), 4):
            group = sorted(dids)[start:start + 4]
            pixels = bytearray(w * h * 4)
            for channel, did in enumerate(group):
                pixels[channel::4] = masks[did][2]
                table[did] = (len(chunks), channel)
            for channel in range(len(group), 4):
                pixels[channel::4] = b'\xff' * (w * h)
            chunks.append((w, h, len(group), bytes(pixels)))
    return table, chunks


def block_bundle(version, indices, heights, basis, masks):
    """One compressed file per block: heights, mesh indices, base grid, masks.

    Until version 10 a block cost two requests (heights, indices), its basis a
    third and every mask file another one; a mask shared by two blocks was
    downloaded and uploaded twice. The bundle carries all of it in one zlib
    stream, which also compresses the A8 masks by roughly 10:1.
    """
    table, chunks = mask_chunks(masks)
    index_count = len(indices)
    basis_bytes = len(basis) if basis else 0
    head = bytearray(b'LPK1')
    head += struct.pack('<IIIHH', version, index_count, basis_bytes, len(table), len(chunks))
    for did in sorted(table):
        chunk, channel = table[did]
        head += struct.pack('<IBBH', int(did, 16), chunk, channel, 0)
    for w, h, count, pixels in chunks:
        head += struct.pack('<HHBB', w, h, count, 0)
    body = bytearray(head)
    body += struct.pack('<1089H', *heights)
    body += struct.pack(f'<{index_count}H', *indices)
    if basis:
        body += basis
    for w, h, count, pixels in chunks:
        body += pixels
    return zlib.compress(bytes(body), 9)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ziel', type=Path, default=ZIEL)
    parser.add_argument('--limit', type=int, default=0, help='test with the first n blocks')
    parser.add_argument('--no-gap', action='store_true', help='skip the coverage measurement')
    parser.add_argument('--einzeln', action='store_true',
                        help='heights, indices, basis and masks as separate files (version 11)')
    args = parser.parse_args(argv)
    args.buendel = not args.einzeln
    target = args.ziel.expanduser()
    for sub in ('bloecke', 'masken', 'texturen'):
        (target / sub).mkdir(parents=True, exist_ok=True)
    if args.buendel:
        # A stale per-part layout would inflate the measured package size.
        for old in (target / 'bloecke').glob('*.hoehe.bin'):
            old.unlink()
        for old in (target / 'bloecke').glob('*.index.bin'):
            old.unlink()
        for old in (target / 'bloecke').glob('*.basis.bin'):
            old.unlink()
        for old in (target / 'masken').glob('*.bin'):
            old.unlink()
    global VERSION
    VERSION = 12 if args.buendel else 11
    meta = json.loads(META.read_text(encoding='utf-8'))
    area = meta['ground']['1']
    blocks = area['far']['blocks']
    if args.limit:
        blocks = blocks[:args.limit]

    client = Client()
    started = time.time()
    try:
        materials, textures, masks = {}, {}, {}
        maskdaten = {}
        bundle_sizes = []
        ferndaten = {}
        rohdaten = {}
        rows = {}
        missing = []
        ohne_basis = []
        total_faces = 0
        for number, (bx, by) in enumerate(blocks):
            key = f'{by}_{bx}'
            try:
                block = client.block(bx, by)
            except Exception:
                missing.append(key)
                continue
            layers = []
            used = set()
            block_masks = {}
            for mid, mask, flags, start, faces, low, span in block.layers:
                layers.append({'m': mid, 'k': f'{mask:08X}' if mask else None,
                               's': start, 'c': faces * 3, 'f': faces})
                if faces:
                    used.add(mid)
                    total_faces += faces
                    if mask:
                        did = f'{mask:08X}'
                        if did not in maskdaten:
                            _, data = client.source(mask)
                            w, h, fmt, size = struct.unpack_from('<4I', data, 8)
                            maskdaten[did] = (w, h, data[24:])
                            if not args.buendel:
                                masks[did] = {'d': f'masken/{did}.bin', 'w': w,
                                              'h': h, 'b': size}
                        block_masks[did] = maskdaten[did]
                        if not args.buendel and did not in masks:
                            masks[did] = {'d': f'masken/{did}.bin', 'w': maskdaten[did][0],
                                          'h': maskdaten[did][1], 'b': len(maskdaten[did][2])}
            if not args.buendel:
                for did in block_masks:
                    (target / 'masken' / f'{did}.bin').write_bytes(maskdaten[did][2])
            basis = block_basis(client, block)
            cells = None
            gap = None
            if basis:
                # Every base material is exported with its texture: the underlay
                # and the far tier both draw from the same table as the layers.
                used.update(basis)
            else:
                ohne_basis.append(key)
            far_cells = None
            if not args.no_gap:
                covered = coverage_image(client, block)
                gap = coverage_gap(covered)
                cells = coverage_cells(covered)
                far_cells = far_grid(client, block, basis)
            for mid in used:
                material = client.materials[mid]
                materials[mid] = material.as_json()
                did = f'{material.diffuse:08X}'
                if did not in textures:
                    levels = mip_levels(client, material)
                    if not levels:
                        textures[did] = None
                        continue
                    size = write_ktx(target / 'texturen' / f'{did}.ktx', levels)
                    textures[did] = {'d': f'texturen/{did}.ktx', 'w': levels[0][0],
                                     'h': levels[0][1], 'b': size, 'm': len(levels),
                                     'f': levels[0][2].decode('ascii')}
                    ferndaten[did] = (levels[0][2], levels)
                    if levels[0][2] not in (b'DXT1', b'DXT3', b'DXT5'):
                        rohdaten[did] = raw_image(levels[0])
            height = struct.pack('<1089H', *block.heights.values)
            row = {'x': bx, 'y': by, 'l': layers, 'm': sorted(used), 'g': gap}
            if basis and cells:
                # Base grid (32x32), layer coverage (32x32) and the far grid at
                # 128x128 as palette indices: at distance 8 one cell is below a
                # pixel, so the material field has no visible block edges.
                palette, index = [], {}
                for mid in far_cells:
                    if mid not in index:
                        if len(palette) >= 32:
                            index[mid] = 0
                            continue
                        index[mid] = len(palette)
                        palette.append(mid)
                row_basis = (struct.pack('<1024H', *basis) + cells
                             + struct.pack('<32H', *(palette + [0] * (32 - len(palette))))
                             + bytes(index[mid] for mid in far_cells))
            else:
                row_basis = None
            if args.buendel:
                packed = block_bundle(VERSION, block.indices, block.heights.values,
                                      row_basis, block_masks)
                (target / 'bloecke' / f'{key}.pak.bin').write_bytes(packed)
                row['u'] = f'bloecke/{key}.pak.bin'
                row['bn'] = len(packed)
                bundle_sizes.append(len(packed))
            else:
                (target / 'bloecke' / f'{key}.hoehe.bin').write_bytes(height)
                (target / 'bloecke' / f'{key}.index.bin').write_bytes(
                    struct.pack(f'<{len(block.indices)}H', *block.indices))
                row['h'] = f'bloecke/{key}.hoehe.bin'
                row['i'] = f'bloecke/{key}.index.bin'
                if row_basis:
                    packed = zlib.compress(row_basis, 9)
                    (target / 'bloecke' / f'{key}.basis.bin').write_bytes(packed)
                    row['b'] = f'bloecke/{key}.basis.bin'
                    row['bn'] = len(packed)
            rows[key] = row
            if number % 100 == 0:
                print(f'{number}/{len(blocks)} blocks, {len(materials)} materials, '
                      f'{len(textures)} textures, {len(masks)} masks, '
                      f'{time.time() - started:.1f}s', flush=True)
    finally:
        client.close()

    ktx_bytes = sum(v['b'] for v in textures.values() if v)
    mask_bytes = sum(v['b'] for v in masks.values())
    fern = write_fern(target, ferndaten, rohdaten)
    index_bytes = sum((target / v['i']).stat().st_size for v in rows.values() if 'i' in v)
    height_bytes = sum((target / v['h']).stat().st_size for v in rows.values() if 'h' in v)
    basis_bytes = sum(v.get('bn', 0) for v in rows.values() if not args.buendel)
    bundle_bytes = sum(bundle_sizes)
    bundle_sorted = sorted(bundle_sizes)
    manifest = {
        'format': VERSION,
        'art': 'llb-live-boden',
        'version': VERSION,
        'region': 1,
        'gebiet': 'Bree und Auenland-Rand (Bake-Fläche)',
        'stand': json.loads((WELT / 'boden' / 'version.json').read_text()).get('source', ''),
        'origin': meta['origin'],
        'block': meta['block'],
        'height': meta['height'],
        'vertical': meta['scales'].get('1', meta['height']['vertical']),
        'bloecke': rows,
        'materialien': materials,
        'texturen': textures,
        'masken': masks,
        'fern': fern,
        'fehlend': missing,
        'ohneBasis': ohne_basis,
        'groesse': {
            'bloecke': len(rows), 'masken': len(masks), 'texturen': len(textures),
            'materialien': len(materials), 'dreiecke': total_faces,
            'ktxBytes': ktx_bytes, 'maskenBytes': mask_bytes,
            'indizesBytes': index_bytes, 'hoehenBytes': height_bytes,
            'basisBytes': basis_bytes, 'bundleBytes': bundle_bytes,
            'bundleMedian': bundle_sorted[len(bundle_sorted) // 2] if bundle_sorted else 0,
            'bundleP95': bundle_sorted[int(len(bundle_sorted) * 0.95)] if bundle_sorted else 0,
            'fernBytes': fern['bytes'],
            'paketBytes': (ktx_bytes + mask_bytes + index_bytes + height_bytes
                           + basis_bytes + bundle_bytes + fern['bytes']),
        },
    }
    (target / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False,
                                                    separators=(',', ':')))
    size = sum(p.stat().st_size for p in target.rglob('*') if p.is_file())
    print(json.dumps({'ziel': str(target), 'bloecke': len(rows), 'fehlend': missing,
                      'ohneBasis': ohne_basis,
                      'texturen': len(textures), 'masken': len(masks),
                      'ktxMiB': round(ktx_bytes / 1048576, 2),
                      'maskenMiB': round(mask_bytes / 1048576, 2),
                      'indizesMiB': round(index_bytes / 1048576, 2),
                      'basisMiB': round(basis_bytes / 1048576, 2),
                      'buendelMiB': round(bundle_bytes / 1048576, 2),
                      'buendelMedian': bundle_sorted[len(bundle_sorted) // 2] if bundle_sorted else 0,
                      'buendelP95': bundle_sorted[int(len(bundle_sorted) * 0.95)] if bundle_sorted else 0,
                      'basisBytesMedian': sorted(v.get('bn', 0) for v in rows.values())[len(rows) // 2],
                      'gesamtMiB': round(size / 1048576, 2),
                      'sekunden': round(time.time() - started, 1)}, indent=1))


if __name__ == '__main__':
    main()
