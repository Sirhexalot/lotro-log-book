#!/usr/bin/env python3
"""Card-sized thumbnails of the map images.

The area overview, the map tabs and the adventure page show a small preview
before the full map loads. A release gets them into `karten/<sprache>/thumb/`;
a local checkout needs the same files under `webp/<sprache>/thumb/`, otherwise
the preview requests them and gets a 404.

    python3 tools/karten_vorschau.py --sprache de
    python3 tools/karten_vorschau.py --sprache alle

The source is `webp/<sprache>/<id>.webp`, the result
`webp/<sprache>/thumb/<id>.webp` (320x240, quality 80). A thumbnail is only
rewritten when its source is newer. `tools/build_release.py` calls `erzeuge()`
for the release folder, so both sides share one rule.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parents[1]
SPRACHEN = ('de', 'en', 'fr')
GROESSE = (320, 240)
GUETE = 80


def erzeuge(quelle: Path, ziel: Path) -> int:
    """Write a thumbnail per `.webp` in `quelle` into `ziel`; returns the count."""
    from PIL import Image

    ziel.mkdir(parents=True, exist_ok=True)
    geschrieben = 0
    for bild in sorted(quelle.glob('*.webp')):
        zielbild = ziel / bild.name
        if zielbild.is_file() and zielbild.stat().st_mtime >= bild.stat().st_mtime:
            continue
        with Image.open(bild) as original:
            original.convert('RGB').resize(GROESSE, Image.Resampling.LANCZOS).save(
                zielbild, 'WEBP', quality=GUETE, method=4)
        geschrieben += 1
    return geschrieben


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--sprache', choices=SPRACHEN + ('alle',), default='alle')
    parser.add_argument('--quelle', type=Path, default=None,
                        help='default: webp/<sprache>/')
    parser.add_argument('--ziel', type=Path, default=None,
                        help='default: <quelle>/thumb/')
    optionen = parser.parse_args()

    sprachen = SPRACHEN if optionen.sprache == 'alle' else (optionen.sprache,)
    gesamt = 0
    for sprache in sprachen:
        quelle = optionen.quelle or HIER / 'webp' / sprache
        ziel = optionen.ziel or quelle / 'thumb'
        if not quelle.is_dir():
            print(f'fehlt: {quelle}')
            continue
        anzahl = erzeuge(quelle, ziel)
        gesamt += anzahl
        print(f'{sprache}: {anzahl} Vorschauen in {ziel}')
    print(f'{gesamt} Vorschauen geschrieben')
    return 0


if __name__ == '__main__':
    sys.exit(main())
