#!/usr/bin/env python3
"""Large terrain previews for the resource pages from the existing tiles.

The terrain pyramid already sits in ``~/.cache/llb-terrain/public/<version>``.
This tool composes 1280x960 previews for the maps that carry crafting
resources, using the same frame as the game map, so the resource pins line up.
It reads no client DAT files and does not touch the pyramid.

Usage:
    python3 tools/build_gelaende_gross.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from PIL import Image

REPO = Path(__file__).resolve().parents[1]
PUBLIC = Path.home() / '.cache' / 'llb-terrain' / 'public'
WEB = REPO / 'web'


def main() -> int:
    manifest = json.loads((PUBLIC / 'manifest.json').read_text(encoding='utf-8'))
    version = str(manifest.get('version') or '')
    if not version:
        raise SystemExit('MISSING: version in %s/manifest.json' % PUBLIC)
    maps = manifest.get('maps') or {}
    wanted = {path.stem for path in (WEB / 'vorkommen').glob('*.js') if path.stem.isdigit()}
    ziel = PUBLIC / version / 'gross'
    ziel.mkdir(parents=True, exist_ok=True)
    for ident in sorted(wanted):
        entry = maps.get(ident)
        if not entry or len(entry) < 5:
            continue
        region, west, north, east, south = entry[:5]
        if not (east > west and north > south):
            continue
        factor_level = max(0, min(8, math.ceil(math.log2(max(
            (east - west) * 250 / 400, (north - south) * 250 / 300, 1)))))
        factor = 2 ** factor_level
        size = .8 * factor
        x0, x1 = math.floor((west + 146.8) / size), math.ceil((east + 146.8) / size)
        y0, y1 = math.floor((south + 124.4) / size), math.ceil((north + 124.4) / size)
        bild = Image.new('RGBA', ((x1 - x0) * 200, (y1 - y0) * 200))
        ordner = PUBLIC / version / ('r%s' % region) / str(factor_level)
        for x in range(x0, x1):
            for y in range(y0, y1):
                tile = ordner / ('%s_%s.webp' % (y, x))
                if tile.is_file():
                    with Image.open(tile) as teil:
                        bild.paste(teil.convert('RGBA'), ((x - x0) * 200, (y1 - 1 - y) * 200))
        px = 250 / factor
        extent = ((west - (-146.8 + x0 * size)) * px, ((-124.4 + y1 * size) - north) * px,
                  (east - (-146.8 + x0 * size)) * px, ((-124.4 + y1 * size) - south) * px)
        scale = min(1280 / (east - west), 960 / (north - south))
        breite = max(1, round((east - west) * scale))
        hoehe = max(1, round((north - south) * scale))
        if breite < 2 or hoehe < 2:
            continue
        ausschnitt = bild.transform((breite, hoehe), Image.Transform.EXTENT, extent,
                                    Image.Resampling.BICUBIC)
        ergebnis = Image.new('RGB', (1280, 960), '#111610')
        ergebnis.paste(ausschnitt, ((1280 - breite) // 2, (960 - hoehe) // 2),
                       ausschnitt.getchannel('A'))
        ergebnis.save(ziel / ('%s.webp' % ident), 'WEBP', quality=82, method=4)
    print('Terrain-Großbilder: %d' % len(list(ziel.glob('*.webp'))))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
