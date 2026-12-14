#!/usr/bin/env python3
"""Pick one camera spot per region for the object-overhaul checks.

For every region the object package is served from, find a landblock that holds
at least one building (kind 0) and one tree (kind 1) and carries as many trees
as possible, so the same spot has something near and something far. The block
must also exist in the live ground index of that region, otherwise the camera
would sit on an empty stage. Writes ``ziele.json`` next to the report with the
atlas centre of that block.

    python3 experimente/weltkarte/3d/umbau_ziele.py
"""
from __future__ import annotations

import json
from pathlib import Path

WELT = Path.home() / '.cache' / 'llb-weltkarte-3d' / 'welt'
OBJEKTE = WELT / 'objekte'
BODEN = WELT / 'liveboden'
OUT = Path.home() / '.cache' / 'llb-objekte' / 'umbau' / 'ziele.json'

# Atlas frame as in build_welt.py.
ORIGIN = (-146.8, -124.4)
BLOCK = 0.8


def main() -> int:
    index = json.loads((OBJEKTE / 'index.json').read_text(encoding='utf-8'))
    ziele = {}
    for region in sorted(index['regionen'], key=int):
        folder = OBJEKTE / ('r' + region)
        ground = set()
        ground_file = BODEN / 'bloecke' / ('r' + region) / 'index.json'
        if ground_file.is_file():
            ground = set(json.loads(ground_file.read_text(encoding='utf-8'))['bloecke'])
        best = None
        trees_only = None
        houses_only = None
        for path in sorted(folder.glob('*.json')):
            if ground and path.stem not in ground:
                continue
            try:
                data = json.loads(path.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                continue
            rows = data.get('objekte') or []
            houses = sum(1 for row in rows if row[0] == 0)
            trees = sum(1 for row in rows if row[0] == 1)
            spot = {
                'block': path.stem,
                'by': int(path.stem.split('_')[0]),
                'bx': int(path.stem.split('_')[1]),
                'house': houses, 'tree': trees, 'objects': len(rows),
            }
            spot['x'] = round(ORIGIN[0] + (spot['bx'] + 0.5) * BLOCK, 4)
            spot['z'] = round(ORIGIN[1] + (spot['by'] + 0.5) * BLOCK, 4)
            if houses and trees and (best is None or (trees, houses) > (best['tree'], best['house'])):
                best = spot
            if trees and (trees_only is None or trees > trees_only['tree']):
                trees_only = spot
            if houses and (houses_only is None or houses > houses_only['house']):
                houses_only = spot
        spots = [spot for spot in (best, houses_only, trees_only)
                 if spot and spot not in (None,)]
        unique = []
        for spot in spots:
            if spot['block'] not in {entry['block'] for entry in unique}:
                unique.append(spot)
        if not unique:
            ziele[region] = None
            continue
        ziele[region] = {'spots': unique}
        for spot in unique:
            print('r%s %s: %d Bäume, %d Gebäude, %d Objekte, x=%.2f z=%.2f'
                  % (region, spot['block'], spot['tree'], spot['house'],
                     spot['objects'], spot['x'], spot['z']))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(ziele, ensure_ascii=False, indent=1), encoding='utf-8')
    print('geschrieben:', OUT)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
