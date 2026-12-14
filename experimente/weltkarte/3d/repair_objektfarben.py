#!/usr/bin/env python3
"""Re-export the object albedos whose colour the old resize step killed.

`build_objekte.py` used to resize the RGBA DXT3 image before dropping the shine
alpha. Pillow's RGBA resize weights colour by alpha, so every texel with a
near-zero mask byte became black -- including the brown roof coursing at v0.6
of atlas 41133969. The generator now converts to RGB before resizing; this tool
repairs the already built package without rebuilding the meshes and blocks.

Only non-cutout albedos (`alphaBelow128 >= 0.995`) that were downscaled are
touched; leaves and window panes keep their RGBA.

    python3 experimente/weltkarte/3d/repair_objektfarben.py --trocken
    python3 experimente/weltkarte/3d/repair_objektfarben.py \
      --ziel-dir ~/.cache/llb-weltkarte-3d/objekte/texturen \
      --ziel-dir ~/.cache/llb-weltkarte-3d/welt/objekte/texturen
"""
from __future__ import annotations

import argparse
import json
import sys
from contextlib import ExitStack
from pathlib import Path

from PIL import Image

DATEXPORT = Path.home() / 'Developer' / 'Lotro' / 'lotro-dat-exporter'
sys.path.insert(0, str(DATEXPORT))

from llb.dat.archive import DatArchive  # noqa: E402

from build_objekte import CLIENT, decode_surface  # noqa: E402

PACKAGE = Path.home() / '.cache' / 'llb-weltkarte-3d' / 'objekte'


def changed_textures(manifest: Path) -> list[dict]:
    entries = json.loads(manifest.read_text(encoding='utf-8'))
    seen = {}
    for material, entry in entries.items():
        albedo = entry.get('albedo')
        if not albedo:
            continue
        texture = albedo['textur']
        if texture in seen:
            continue
        if albedo.get('alphaBelow128', 1.0) < 0.995:
            continue
        original = albedo.get('original')
        export = albedo.get('export')
        if not original or not export or max(export) >= max(original):
            continue
        seen[texture] = {'material': material, 'texture': texture,
                        'original': original, 'export': export}
    return sorted(seen.values(), key=lambda row: row['texture'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', type=Path, default=CLIENT)
    parser.add_argument('--paket', type=Path, default=PACKAGE)
    parser.add_argument('--ziel-dir', type=Path, action='append', default=[])
    parser.add_argument('--trocken', action='store_true')
    args = parser.parse_args()
    package = args.paket.expanduser()
    manifest = package / 'manifest-texturen.json'
    rows = changed_textures(manifest)
    targets = [path.expanduser() for path in args.ziel_dir] or [package / 'texturen']
    print(f'{len(rows)} non-cutout albedos lost colour in the resize; '
          f'targets: {", ".join(str(path) for path in targets)}')
    if args.trocken:
        for row in rows[:10]:
            print(' ', row['texture'], row['original'], '->', row['export'])
        print(' ...')
        return
    client = args.client.expanduser()
    surface_archives = [p for family in ('highres', 'surface')
                        for p in sorted(client.glob(f'client_{family}*.dat*'))]
    changed = 0
    with ExitStack() as stack:
        archives = [stack.enter_context(DatArchive(path)) for path in surface_archives]
        for number, row in enumerate(rows, 1):
            data = next((archive.read(int(row['texture'], 16)) for archive in archives
                         if archive.read(int(row['texture'], 16)) is not None), None)
            if data is None:
                print(f"  {row['texture']}: record missing")
                continue
            image, _ = decode_surface(data)
            image = image.convert('RGB')
            if image.size != tuple(row['export']):
                image = image.resize(tuple(row['export']), Image.Resampling.LANCZOS)
            for target in targets:
                path = target / f"{row['texture']}.webp"
                image.save(path, 'WEBP', quality=82, method=4)
            changed += 1
            if number % 50 == 0:
                print(f'  {number}/{len(rows)}')
    print(f'{changed} textures re-exported')


if __name__ == '__main__':
    main()
