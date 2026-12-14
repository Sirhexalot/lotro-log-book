#!/usr/bin/env python3
"""Derive the lossless 256 px layer from the published mixed ground bake."""

import argparse
import hashlib
import json
import tempfile
from pathlib import Path

from PIL import Image

SIZE = 256


def build(source: Path, target: Path) -> None:
    if target.exists():
        raise FileExistsError(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    sources = {}
    for folder, resolution in (('r1', 1024), ('r1-512', 512)):
        base = source / folder
        meta = json.loads((base / 'meta.json').read_text())
        if meta['resolution'] != resolution:
            raise ValueError(f'Unexpected resolution in {base}')
        for key in meta['blocks']:
            if key in sources:
                raise ValueError(f'Overlapping high-resolution blocks: {key}')
            sources[key] = (base / (key + '.webp'), resolution)

    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        staged = Path(tmp) / '256'
        output = staged / 'r1'
        output.mkdir(parents=True)
        input_hashes = {}
        total_bytes = 0
        for key, (path, resolution) in sorted(sources.items()):
            input_hashes[key] = hashlib.sha256(path.read_bytes()).hexdigest()
            with Image.open(path) as image:
                if image.size != (resolution, resolution) or image.mode != 'RGB':
                    raise ValueError(f'Unexpected image format: {path}')
                # Integer-area filtering averages all 2×2 or 4×4 source texels.
                # Water and radar fallback are already composited in the bake.
                reduced = image.resize((SIZE, SIZE), Image.Resampling.BOX)
                tile = output / path.name
                reduced.save(tile, lossless=True, method=3)
                total_bytes += tile.stat().st_size
        meta = {
            'version': 7, 'resolution': SIZE, 'role': 'far',
            'block_units': meta['block_units'], 'radar_resolution': meta['radar_resolution'],
            'resampling': 'Pillow BOX, RGB, lossless WebP',
            'blocks': sorted(sources), 'count': len(sources), 'bytes_total': total_bytes,
            'source_sha256': input_hashes,
        }
        (staged / 'meta.json').write_text(json.dumps(meta, indent=1) + '\n')
        staged.rename(target)
    print(f'{len(sources)} ground blocks, {total_bytes} bytes: {target}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='served boden directory')
    parser.add_argument('target', type=Path, help='new offline 256 directory')
    args = parser.parse_args()
    build(args.source, args.target)
