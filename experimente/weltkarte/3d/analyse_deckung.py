#!/usr/bin/env python3
"""Coverage per block from the delivered ground bundles, without a browser.

Reads the format-12 manifest and the block bundles of a world stand, rebuilds
the 32x32 alpha of every layer (triangle footprint times its A8 mask) and answers
what the tier actually draws:

  * near  (distance <= NEAR_AB): every row with faces,
  * middle (distance <= FERN_AB): the three rows with the largest area,
  * base: the cells the drawn set leaves below 250 of 255.

The numbers describe the data, not the rendered pixel; the browser probe
(probe_deckung.js) stays the visual proof.

    python3 experimente/weltkarte/3d/analyse_deckung.py \
        --welt ~/.cache/llb-welt-neu-auen/welt --x -50.4363 --z -28.1375 \
        --radius 6 --out ~/.cache/llb-raster2/kachelraster2/analyse.json
"""
from __future__ import annotations

import argparse
import json
import struct
import zlib
from pathlib import Path

NEAR_AB = 2.6
FERN_AB = 5.2
MITTEL = 3


def parse_pak(raw: bytes):
    body = zlib.decompress(raw)
    if body[:4] != b'LPK1':
        raise ValueError('not a bundle')
    version, index_count, basis_bytes, table_len, chunk_len = struct.unpack_from('<IIIHH', body, 4)
    at = 4 + 4 + 4 + 4 + 2 + 2
    table = {}
    for _ in range(table_len):
        did, chunk, channel, _pad = struct.unpack_from('<IBBH', body, at)
        at += 8
        table['%08X' % did] = (chunk, channel)
    chunks = []
    for _ in range(chunk_len):
        w, h, _pad = struct.unpack_from('<HHH', body, at)
        at += 6
        chunks.append({'w': w, 'h': h, 'at': 0, 'len': w * h * 4})
    heights = struct.unpack_from('<1089H', body, at)
    at += 1089 * 2
    indices = struct.unpack_from('<%dH' % index_count, body, at) if index_count else ()
    at += index_count * 2
    basis = cells = palette = far = None
    if basis_bytes:
        basis = struct.unpack_from('<1024H', body, at)
        at += 1024 * 2
        cells = body[at:at + 1024]
        at += 1024
        palette = struct.unpack_from('<32H', body, at)
        at += 64
        far = body[at:at + 128 * 128]
        at += 128 * 128
    for chunk in chunks:
        chunk['at'] = at
        at += chunk['len']
    masks = {}
    for did, (chunk, channel) in table.items():
        c = chunks[chunk]
        masks[did] = (c, channel)
    return {'version': version, 'indices': indices, 'heights': heights,
            'basis': basis, 'cells': cells, 'palette': palette, 'far': far,
            'masks': masks, 'raw': body}


def layer_cells(indices, start, faces, mask_alpha, size=32):
    """32x32 layer alpha like build_live_boden.layer_cells, from the bundle."""
    scale = size / 32.0
    # triangle footprint by scan over the cells a triangle touches
    shape = bytearray(size * size)
    for t in range(faces):
        i0 = indices[start + t * 3]
        i1 = indices[start + t * 3 + 1]
        i2 = indices[start + t * 3 + 2]
        # the shader maps vertex v to (v %% 33, v // 33) / 32 in block UV
        pts = [((v % 33) * scale, (v // 33) * scale) for v in (i0, i1, i2)]
        x0 = max(0, int(min(p[0] for p in pts)))
        x1 = min(size - 1, int(max(p[0] for p in pts)) + 1)
        y0 = max(0, int(min(p[1] for p in pts)))
        y1 = min(size - 1, int(max(p[1] for p in pts)) + 1)
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                # sample the cell centre; a triangle covers it if the centre is
                # inside or on the triangle (barycentric, tolerant of edges)
                cx, cy = x + 0.5, y + 0.5
                d = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
                if abs(d) < 1e-9:
                    continue
                a = ((ys[1] - ys[2]) * (cx - xs[2]) + (xs[2] - xs[1]) * (cy - ys[2])) / d
                b = ((ys[2] - ys[0]) * (cx - xs[2]) + (xs[0] - xs[2]) * (cy - ys[2])) / d
                c = 1 - a - b
                if a >= -0.02 and b >= -0.02 and c >= -0.02:
                    shape[y * size + x] = 255
    if mask_alpha:
        for k in range(size * size):
            shape[k] = shape[k] * mask_alpha[k] // 255
    return shape


def mask_alpha_cells(pak, did, size=32):
    """The mask as 32x32 alpha in cell order (client x/z)."""

    def bilinear(v, n_out, n_in):
        # n_in -> n_out box/bilinear downscale, clamp like CLAMP_TO_EDGE
        pos = (v + 0.5) * n_in / n_out - 0.5
        i0 = int(pos)
        frac = pos - i0
        a = min(max(i0, 0), n_in - 1)
        b = min(max(i0 + 1, 0), n_in - 1)
        return a, b, frac

    if did not in pak['masks']:
        return None
    chunk, channel = pak['masks'][did]
    w, h = chunk['w'], chunk['h']
    if not w or not h:
        return None
    at = chunk['at']
    count = 4
    alpha = [0] * 1024
    for j in range(size):
        # vMaskUv is the vertex grid unchanged (welt.js sets uMaskFlip = 0), so a
        # base cell (i, j) samples the mask at ((i + .5)/32, (j + .5)/32).
        ay0, ay1, fy = bilinear(j, size, h)
        row0, row1 = ay0, ay1
        for i in range(size):
            ax0, ax1, fx = bilinear(i, size, w)
            total = 0.0
            for row, wy in ((row0, 1 - fy), (row1, fy)):
                if wy <= 0:
                    continue
                for col, wx in ((ax0, 1 - fx), (ax1, fx)):
                    if wx <= 0:
                        continue
                    off = at + (row * w + col) * count + channel
                    total += pak['raw'][off] * wx * wy
            alpha[j * size + i] = int(total + 0.5)
    return alpha


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--region', type=int, default=1)
    ap.add_argument('--welt', type=Path, default=Path.home() / '.cache/llb-welt-neu-auen/welt')
    ap.add_argument('--x', type=float, default=-50.4363)
    ap.add_argument('--z', type=float, default=-28.1375)
    ap.add_argument('--radius', type=float, default=6.0)
    ap.add_argument('--out', type=Path)
    ap.add_argument('--detail', action='store_true', help='per block rows in the JSON')
    args = ap.parse_args(argv)
    welt = args.welt.expanduser()
    manifest = json.loads((welt / 'liveboden/manifest.json').read_text())
    origin = manifest['origin']
    block = manifest['block']
    info = manifest['regionen'][str(args.region)]
    index = json.loads((welt / 'liveboden' / info['index']).read_text())
    materialien = index['materialien']
    rows = index['bloecke']
    result = {'kamera': {'x': args.x, 'z': args.z, 'radius': args.radius},
              'bloecke': {}, 'summe': {}}
    geo = 0
    for key, row in rows.items():
        x = origin[0] + (row['x'] + 0.5) * block
        z = origin[1] + (row['y'] + 0.5) * block
        dist = ((x - args.x) ** 2 + (z - args.z) ** 2) ** 0.5
        if dist > args.radius:
            continue
        geo += 1
        layers = [l for l in (row.get('l') or []) if l[4] and l[3] > 0]
        layers = [l for l in layers if str(l[0]) in materialien]
        layers.sort(key=lambda l: materialien[str(l[0])]['depth'])
        near = dist <= NEAR_AB
        if near:
            drawn = layers
            tier = 'nah'
        elif dist <= FERN_AB:
            drawn = sorted(sorted(layers, key=lambda l: -l[3])[:MITTEL],
                           key=lambda l: materialien[str(l[0])]['depth'])
            tier = 'mittel'
        else:
            drawn = []
            tier = 'fern'
        pak = None
        if row.get('u'):
            pak = parse_pak((welt / 'liveboden' / row['u']).read_bytes())
        cov = bytearray(1024)
        for l in drawn:
            alpha = mask_alpha_cells(pak, l[1]) if (pak and l[1]) else None
            cells = layer_cells(pak['indices'], l[2], l[4],
                                alpha if alpha is not None else None)
            for k in range(1024):
                if cells[k] > cov[k]:
                    cov[k] = cells[k]
        basis = (pak or {}).get('basis')
        full = (pak or {}).get('cells')
        def gapcells(alpha_cov, limit=250):
            return sum(1 for k in range(1024) if (alpha_cov[k] if alpha_cov else 0) < limit)
        base_now = gapcells(full) if full else 0
        base_new = gapcells(cov)
        # The base is opaque, so a base cell is fully covered. What stays radar
        # is the layer alpha that the base is not drawn under.
        radar_now = 0.0
        radar_new = 0.0
        for k in range(1024):
            gap = (255 - cov[k]) / 255
            if not gap:
                continue
            if not full or full[k] >= 250:
                radar_now += gap
            if cov[k] >= 250:
                radar_new += gap
        covered = 1024 - base_new
        entry = {'x': row['x'], 'y': row['y'], 'dist': round(dist, 3), 'tier': tier,
                 'rows': len(layers), 'drawn': [[l[0], l[2], l[3], l[4]] for l in drawn],
                 'basis': bool(basis), 'gap_manifest': row.get('g'),
                 'base_cells_now': base_now, 'base_cells_new': base_new,
                 'radar_now': round(radar_now / 1024, 4),
                 'radar_new': round(radar_new / 1024, 4),
                 'covered_cells': covered, 'share': round(covered / 1024, 4),
                 'pak': row.get('u')}
        result['bloecke'][key] = entry
    near = [e for e in result['bloecke'].values() if e['tier'] == 'nah']
    mid = [e for e in result['bloecke'].values() if e['tier'] == 'mittel']
    far = [e for e in result['bloecke'].values() if e['tier'] == 'fern']
    def stats(group):
        if not group:
            return {}
        return {'n': len(group),
                'mean_share': round(sum(e['share'] for e in group) / len(group), 4),
                'min_share': min(e['share'] for e in group),
                'under_098': sum(1 for e in group if e['share'] < 0.98),
                'base_now': sum(e['base_cells_now'] for e in group),
                'base_new': sum(e['base_cells_new'] for e in group),
                'radar_now': round(sum(e['radar_now'] for e in group) / len(group), 4),
                'radar_new': round(sum(e['radar_new'] for e in group) / len(group), 4),
                'radar_now_max': max(e['radar_now'] for e in group),
                'radar_new_max': max(e['radar_new'] for e in group)}
    result['summe'] = {'bloecke': geo, 'nah': stats(near), 'mittel': stats(mid), 'fern': len(far)}
    text = json.dumps(result, indent=1)
    if args.out:
        args.out.expanduser().parent.mkdir(parents=True, exist_ok=True)
        args.out.expanduser().write_text(text)
    print(json.dumps(result['summe'], indent=1))
    for key, e in sorted(result['bloecke'].items(), key=lambda kv: kv[1]['dist']):
        print(f"{key:10s} {e['tier']:6s} d={e['dist']:5.2f} rows={e['rows']:2d} "
              f"basis={int(e['basis'])} radar={e['radar_now']:.3f}->{e['radar_new']:.3f} "
              f"base_now={e['base_cells_now']:4d} base_new={e['base_cells_new']:4d}")


if __name__ == '__main__':
    main()
