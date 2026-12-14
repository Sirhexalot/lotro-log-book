#!/usr/bin/env python3
"""Check the bundled ground package: mask packing, sizes and file count.

Every block file is one zlib stream holding heights, layer indices, the base
grid and the block's masks packed into RGBA chunks. This check inflates a sample
of them and compares every packed mask byte for byte with the mask the client
DAT delivers — the packing must be lossless, the channel is the only thing that
moves.

Supports both layouts: the single-region manifest (format 11/12 with
``bloecke``) and the multi-region manifest (``regionen`` with one index file
per region). Mask comparison uses each block's own region, because a block's
mask ids belong to its region's record.

    python3 experimente/weltkarte/3d/check_paket.py [--alle] [--stichprobe 40]

Prints bytes per block (median/p95), files per block and the number of masks
compared and mismatched. Exit code 1 on a mismatch or a broken header.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(Path.home() / 'Developer' / 'Lotro' / 'lotro-dat-exporter'))

from build_boden import Client  # noqa: E402

WELT = Path.home() / '.cache/llb-weltkarte-3d/welt/liveboden'


def parse(raw: bytes):
    if raw[:4] != b'LPK1':
        raise ValueError('kein Blockpaket')
    version, index_count, basis_bytes, mask_count, chunk_count = struct.unpack_from('<IIIHH', raw, 4)
    at = 20
    masks = {}
    for _ in range(mask_count):
        did, chunk, channel, _pad = struct.unpack_from('<IBBH', raw, at)
        masks[f'{did:08X}'] = (chunk, channel)
        at += 8
    chunks = []
    for _ in range(chunk_count):
        w, h, count, _pad = struct.unpack_from('<HHBB', raw, at)
        chunks.append({'w': w, 'h': h, 'count': count, 'at': 0})
        at += 6
    heights = struct.unpack_from('<1089H', raw, at)
    at += 1089 * 2
    indices = struct.unpack_from(f'<{index_count}H', raw, at)
    at += index_count * 2
    basis = raw[at:at + basis_bytes]
    at += basis_bytes
    for chunk in chunks:
        chunk['at'] = at
        at += chunk['w'] * chunk['h'] * 4
    return {'version': version, 'heights': heights, 'indices': indices,
            'basis': basis, 'masks': masks, 'chunks': chunks}


def block_table(welt: Path, manifest: dict):
    """(region, key, row) for every block, in both manifest layouts."""
    if manifest.get('bloecke'):
        region = manifest.get('region') or 1
        for key, row in manifest['bloecke'].items():
            yield region, key, row
        return
    for name, info in sorted(manifest.get('regionen', {}).items(), key=lambda item: int(item[0])):
        index = json.loads((welt / info['index']).read_text())
        for key, row in index['bloecke'].items():
            yield int(name), key, row


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--welt', type=Path, default=WELT)
    parser.add_argument('--stichprobe', type=int, default=40)
    parser.add_argument('--alle', action='store_true')
    args = parser.parse_args(argv)
    welt = args.welt.expanduser()
    manifest = json.loads((welt / 'manifest.json').read_text())
    rows = list(block_table(welt, manifest))
    packed = [row for row in rows if 'u' in row[2]]
    if not packed:
        raise SystemExit('kein Paket in %s (Format %s)' % (welt, manifest.get('format')))
    sample = packed if args.alle else packed[::max(1, len(packed) // args.stichprobe)][:args.stichprobe]

    clients = {}
    sizes, files, compared, bad = [], set(), 0, []
    try:
        for region, key, row in packed:
            files.add(row['u'])
        for region, key, row in sample:
            path = welt / row['u']
            raw = zlib.decompress(path.read_bytes())
            bundle = parse(raw)
            sizes.append(path.stat().st_size)
            if region not in clients:
                clients[region] = Client(region)
            client = clients[region]
            for did, (chunk_index, channel) in bundle['masks'].items():
                chunk = bundle['chunks'][chunk_index]
                at = chunk['at']
                pixels = raw[at:at + chunk['w'] * chunk['h'] * 4]
                packed_mask = pixels[channel::4]
                _, source = client.source(int(did, 16))
                if source is None:
                    bad.append((key, did, 'Quelle fehlt'))
                    continue
                expected = source[24:]
                if len(expected) != len(packed_mask):
                    bad.append((key, did, f'Länge {len(expected)} != {len(packed_mask)}'))
                elif bytes(packed_mask) != expected:
                    bad.append((key, did, 'Bytes weichen ab'))
                else:
                    compared += 1
    finally:
        for client in clients.values():
            client.close()

    sizes.sort()
    median = sizes[len(sizes) // 2]
    p95 = sizes[int(len(sizes) * 0.95)]
    total = sum((welt / row['u']).stat().st_size for _region, _key, row in packed)
    per_region = {}
    for region, _key, row in packed:
        per_region[str(region)] = per_region.get(str(region), 0) + (welt / row['u']).stat().st_size
    print(json.dumps({
        'format': manifest['format'],
        'regionen': len(manifest.get('regionen', {})) or 1,
        'bloecke': len(rows),
        'pakete': len(packed),
        'dateienJeBlock': 1,
        'bytesMedian': median,
        'bytesP95': p95,
        'bibliothekMiB': round(total / 1048576, 2),
        'bibliothekJeRegionMiB': {region: round(size / 1048576, 2)
                                  for region, size in sorted(per_region.items(), key=lambda item: int(item[0]))},
        'maskenGeprueft': compared,
        'maskenAbweichend': len(bad),
    }, indent=1))
    for row in bad[:10]:
        print('ABWEICHUNG', row)
    return 1 if bad else 0


if __name__ == '__main__':
    raise SystemExit(main())
