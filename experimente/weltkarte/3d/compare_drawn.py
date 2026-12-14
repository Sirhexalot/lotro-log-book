#!/usr/bin/env python3
"""Blend the georeferenced Bree-land drawn map with the relief image.

The Bree-land map (268437653) has a client frame, so it can be cropped to the
prototype frame and overlaid. Roads, rivers and settlements must sit on top of
each other; this is the visual check for the marker projection.

    python3 experimente/weltkarte/3d/compare_drawn.py
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image

CACHE = Path.home() / '.cache' / 'llb-weltkarte-3d'
DATA = Path.home() / 'Developer' / 'Lotro' / 'lotro-log-book' / 'daten'
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--ziel', type=Path, default=CACHE)
    parser.add_argument('--daten', type=Path, default=DATA)
    parser.add_argument('--karte', default='268437653')
    args = parser.parse_args()
    target = args.ziel.expanduser()
    data = args.daten.expanduser()
    meta = json.loads((target / 'meta.json').read_text(encoding='utf-8'))
    definitions = json.loads((data / 'karten.json').read_text(encoding='utf-8'))
    area = next((a for a in definitions if str(a.get('idx')) == str(args.karte)), None)
    if area is None:
        raise SystemExit('Map %s not found in %s/karten.json' % (args.karte, data))
    frame = meta['frame']
    image = Image.open(data.parent / 'Karten' / (str(args.karte) + '.png')).convert('RGB')
    width, height = image.size
    west, east = area['west'], area['east']
    south, north = area['south'], area['north']
    left = (frame['west'] - west) / (east - west) * width
    right = (frame['east'] - west) / (east - west) * width
    top = (north - frame['north']) / (north - south) * height
    bottom = (north - frame['south']) / (north - south) * height
    crop = image.crop((round(left), round(top), round(right), round(bottom)))
    crop = crop.resize((meta['texture']['width'], meta['texture']['height']))
    relief = Image.open(target / 'relief.webp').convert('RGB')
    blend = Image.blend(crop, relief, 0.5)
    out = target / ('compare-drawn-%s.png' % args.karte)
    blend.save(out)
    print('wrote %s' % out)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
