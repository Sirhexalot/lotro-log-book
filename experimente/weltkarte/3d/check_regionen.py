#!/usr/bin/env python3
"""Completeness of the seven-region ground export, against the radar tiles.

For every region: radar level-0 tiles, blocks in the index, blocks missing from
the index (named), blocks without a layer table (heightfield only, named count)
and the bundle size. Also checks that the delivered region-1 bundles are
byte-identical to the package that was live before this export, and that the
example block 119_176 (Bruchtal) is present.

    python3 experimente/weltkarte/3d/check_regionen.py \
        --welt "$HOME/.cache/llb-weltkarte-3d/welt/liveboden-regionen" \
        --alt "$HOME/.cache/llb-weltkarte-3d/welt/liveboden"
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(Path.home() / 'Developer' / 'Lotro' / 'lotro-dat-exporter'))

import build_boden  # noqa: E402
import build_live_regionen as regionen  # noqa: E402

WELT = Path.home() / '.cache/llb-weltkarte-3d/welt/liveboden-regionen'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--welt', type=Path, default=WELT)
    parser.add_argument('--alt', type=Path,
                        default=Path.home() / '.cache/llb-weltkarte-3d/welt/liveboden',
                        help='the package that was live before; its region-1 bundles must match')
    parser.add_argument('--hash-stichprobe', type=int, default=0,
                        help='hash only the first n delivered blocks (0 = all)')
    args = parser.parse_args(argv)
    welt = args.welt.expanduser()
    manifest = json.loads((welt / 'manifest.json').read_text())
    report = {'format': manifest['format'], 'regionen': {}, 'gesamt': {}}
    tiles_total = blocks_total = missing_total = layerless_total = 0
    bundle_total = 0
    for name, info in sorted(manifest['regionen'].items(), key=lambda item: int(item[0])):
        region = int(name)
        tiles = regionen.radar_blocks(region)
        index = json.loads((welt / info['index']).read_text())
        have = set(index['bloecke'])
        expected = {f'{by}_{bx}' for by, bx in tiles}
        missing = sorted(expected - have)
        layerless = index.get('ohneSchichten', [])
        sizes = [(welt / row['u']).stat().st_size for row in index['bloecke'].values()]
        sizes.sort()
        tiles_total += len(tiles)
        blocks_total += len(have)
        missing_total += len(missing)
        layerless_total += len(layerless)
        bundle_total += sum(sizes)
        report['regionen'][name] = {
            'gebiet': info['gebiet'],
            'radarkacheln': len(tiles),
            'bloecke': len(have),
            'fehlend': len(missing),
            'fehlendListe': missing[:20],
            'ohneSchichten': len(layerless),
            'ohneSchichtenListe': layerless[:20],
            'ohneBasis': info.get('ohneBasis', 0),
            'buendelMiB': round(sum(sizes) / 1048576, 2),
            'buendelMedian': sizes[len(sizes) // 2] if sizes else 0,
            'buendelP95': sizes[int(len(sizes) * 0.95)] if sizes else 0,
            'indexMiB': round((welt / info['index']).stat().st_size / 1048576, 2),
        }
        print(f'r{region} {info["gebiet"]}: {len(have)}/{len(tiles)} Blöcke, '
              f'{len(missing)} fehlend, {len(layerless)} ohne Schichten, '
              f'{sum(sizes) / 1048576:.1f} MiB', flush=True)

    report['gesamt'] = {
        'regionen': len(manifest['regionen']),
        'radarkacheln': tiles_total,
        'bloecke': blocks_total,
        'fehlend': missing_total,
        'ohneSchichten': layerless_total,
        'buendelMiB': round(bundle_total / 1048576, 2),
        'bibliothekMiB': round(sum(p.stat().st_size for p in welt.rglob('*') if p.is_file()) / 1048576, 2),
    }
    report['bruchtal119_176'] = '119_176' in json.loads(
        (welt / manifest['regionen']['1']['index']).read_text())['bloecke']

    # Region 1 must stay byte-identical to the package that was live before.
    old = args.alt.expanduser()
    if (old / 'manifest.json').is_file():
        before = json.loads((old / 'manifest.json').read_text())
        old_rows = before.get('bloecke', {})
        same = differ = 0
        differ_keys = []
        keys = sorted(old_rows)
        if args.hash_stichprobe:
            keys = keys[:args.hash_stichprobe]
        new_rows = json.loads((welt / manifest['regionen']['1']['index']).read_text())['bloecke']
        for key in keys:
            a = hashlib.sha256((old / old_rows[key]['u']).read_bytes()).hexdigest()
            row = new_rows.get(key)
            b = hashlib.sha256((welt / row['u']).read_bytes()).hexdigest() if row else None
            if a == b:
                same += 1
            else:
                differ += 1
                differ_keys.append(key)
        report['region1Bytegleich'] = {'geprueft': same + differ, 'gleich': same,
                                       'abweichend': differ, 'abweichendListe': differ_keys[:20]}

    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0 if missing_total == 0 else 1


if __name__ == '__main__':
    raise SystemExit(main())
