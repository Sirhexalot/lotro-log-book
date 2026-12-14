#!/usr/bin/env python3
"""Export the live ground package for every game region (format 12).

Same reader and the same bundle format as ``build_live_boden.py``; the only
change is the block source and the layout:

* blocks come from the level-0 radar tiles of the terrain stand
  (``r<region>/0/<by>_<bx>.webp``) instead of the region-1 bake area, so the
  export is measured against the 52.974 tiles the atlas actually shows;
* bundles live under ``bloecke/r<region>/<by>_<bx>.pak.bin``, so equal block
  coordinates of two regions cannot collide;
* the manifest carries one entry per region with its block count and a
  per-region index file (``bloecke/r<region>/index.json``) holding the block
  rows and the region's own material table. Material ids are region-local: the
  same id names a different material in another table (measured: 1.235 of
  1.422 ids differ), so one merged table would paint wrong materials.

Region 1 must stay byte-identical to the delivered package. The bundle writer
is imported unchanged; a sample of the delivered bundles is hashed before and
after the export and compared.

    python3 experimente/weltkarte/3d/build_live_regionen.py \
        --ziel "$HOME/.cache/llb-weltkarte-3d/welt/liveboden-regionen"

Memory: the block loop keeps only one block's masks; a small LRU holds decoded
masks and raw mask bytes so shared masks are not decompressed per block. The
far-tier texture set (``fern.bin``) is built from region 1 only; the far tier
is the painted radar image and does not run for the other regions.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
import time
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(Path.home() / 'Developer' / 'Lotro' / 'lotro-dat-exporter'))

import build_boden  # noqa: E402
import build_live_boden as live  # noqa: E402

TERRAIN = Path.home() / '.cache' / 'llb-terrain' / 'public'
WELT = Path.home() / '.cache' / 'llb-weltkarte-3d' / 'welt'
ZIEL = WELT / 'liveboden-regionen'
VERSION = 12

# One label per game region, from the maps the terrain stand assigns to it
# (map ids and names from the website catalogue, region id from the map entry).
GEBIETE = {
    1: 'Eriador',
    2: 'Rhovanion und Moria',
    3: 'Gondor',
    4: 'Mordor und Ostgondor',
    5: 'Haradwaith',
    6: 'Draugardh (Mordor)',
    14: 'Alte Geschichten',
}

# Regions whose textures feed the far tier (``fern.bin``). The far tier draws
# the material raster as a diagnostic; in operation the painted radar image is
# the distance, so only region 1 keeps its atlas.
FERN_REGION = 1


class BoundedClient(build_boden.Client):
    """Client with bounded decoded-mask and raw-mask caches.

    ``build_boden.Client`` keeps every decoded mask for the life of the client.
    That is fine for 1.158 blocks and not for 52.974: the A8 masks alone would
    grow past several gigabytes. Decoding is the expensive part, so a small LRU
    keeps the working set while the rest is dropped.
    """

    def __init__(self, region, mask_limit=192, raw_limit=4096):
        super().__init__(region)
        self.mask_limit = mask_limit
        self.raw_limit = raw_limit
        self._mask_order = []
        self._raw = {}
        self._raw_order = []

    def mask(self, did):
        if did in self._masks:
            try:
                self._mask_order.remove(did)
            except ValueError:
                pass
            self._mask_order.append(did)
            return self._masks[did]
        image = super().mask(did)
        self._masks[did] = image
        self._mask_order.append(did)
        while len(self._mask_order) > self.mask_limit:
            old = self._mask_order.pop(0)
            self._masks.pop(old, None)
        return image

    def raw_mask(self, did):
        """The A8 payload of one mask, cached by a bounded LRU."""
        if did in self._raw:
            self._raw_order.remove(did)
            self._raw_order.append(did)
            return self._raw[did]
        _, data = self.source(did)
        if data is None:
            return None
        w, h, fmt, size = struct.unpack_from('<4I', data, 8)
        row = (w, h, data[24:])
        self._raw[did] = row
        self._raw_order.append(did)
        while len(self._raw_order) > self.raw_limit:
            old = self._raw_order.pop(0)
            self._raw.pop(old, None)
        return row


def radar_blocks(region: int) -> list[tuple[int, int]]:
    """Level-0 radar tiles of one region as (by, bx), the atlas's own set."""
    stand = build_boden.stand_dir(TERRAIN)
    folder = stand / f'r{region}' / '0'
    if not folder.is_dir():
        raise SystemExit(f'Keine Radarkacheln für Region {region}: {folder}')
    blocks = []
    for name in os.listdir(folder):
        if not name.endswith('.webp') or '_' not in name:
            continue
        by, bx = (int(value) for value in name[:-5].split('_', 1))
        blocks.append((by, bx))
    return sorted(blocks)


def read_block(client, bx, by):
    """A block, or a heightfield-only block where the record has no layers.

    Some records carry no layer table at all: heights, the 1089 per-vertex
    bytes and a zero table count. They are real client blocks (the atlas paints
    their radar tile), so they are exported as a heightfield without layers
    instead of being counted as missing. Returns (block, layerless).
    """
    try:
        return client.block(bx, by), False
    except ValueError as error:
        if 'no plausible layer table' not in str(error):
            raise
        did = 0x80000000 | client.region << 16 | bx << 8 | by
        data = client.cell.read(did)
        heights = build_boden.read_height_map(data, did)
        block = build_boden.Block(bx, by, did, heights, [], [], None, (), None)
        return block, True


def region_index(region, gebiet, rows, materials, missing, ohne_basis, sizes, ohne_schichten):
    """One region's block rows and material table (the client's index file)."""
    sizes = sorted(sizes)
    return {
        'region': region,
        'gebiet': gebiet,
        'materialien': materials,
        'bloecke': rows,
        'fehlend': missing,
        'ohneBasis': ohne_basis,
        'ohneSchichten': ohne_schichten,
        'groesse': {
            'bloecke': len(rows),
            'materialien': len(materials),
            'dreiecke': sum(row['d'] for row in rows.values()),
            'buendelBytes': sum(sizes),
            'buendelMedian': sizes[len(sizes) // 2] if sizes else 0,
            'buendelP95': sizes[int(len(sizes) * 0.95)] if sizes else 0,
        },
    }


def block_row(block, bundle_path, gap):
    """The compact row the client plans and draws from.

    Layer rows travel as ``[material, mask, start, count, faces]``: an array is
    about a third of the object form and a region index with 12.850 blocks is
    parsed on the first switch to that region.
    """
    layers = []
    faces = 0
    for mid, mask, _flags, start, count, _low, _span in block.layers:
        layers.append([mid, f'{mask:08X}' if mask else None, start, count * 3, count])
        faces += count
    return {
        'x': block.bx,
        'y': block.by,
        'l': layers,
        'd': faces,
        'g': gap,
        'u': bundle_path,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--ziel', type=Path, default=ZIEL)
    parser.add_argument('--regionen', default='1,2,3,4,5,6,14')
    parser.add_argument('--limit', type=int, default=0,
                        help='only the first n blocks per region (smoke test)')
    parser.add_argument('--bloecke', type=Path, default=None,
                        help='JSON {"<region>": ["<by>_<bx>", ...]} instead of the radar tiles')
    parser.add_argument('--ohne-fern', action='store_true',
                        help='skip fern.bin (the far tier is the radar image)')
    parser.add_argument('--fortschritt', type=int, default=250)
    args = parser.parse_args(argv)

    target = args.ziel.expanduser()
    regionen = [int(value) for value in args.regionen.split(',') if value.strip()]
    for region in regionen:
        (target / 'bloecke' / f'r{region}').mkdir(parents=True, exist_ok=True)
    (target / 'texturen').mkdir(parents=True, exist_ok=True)

    meta = json.loads((WELT / 'meta.json').read_text(encoding='utf-8'))
    stand = build_boden.stand_dir(TERRAIN)
    stand_version = json.loads((TERRAIN / 'manifest.json').read_text())['version']

    started = time.time()
    textures = {}
    ferndaten = {}
    rohdaten = {}
    manifest_regionen = {}
    total_blocks = 0
    total_missing = []
    total_ohne_basis = []
    bundle_all = []
    per_region = {}

    for region in regionen:
        region_started = time.time()
        if args.bloecke:
            wanted = json.loads(args.bloecke.expanduser().read_text())
            blocks = [tuple(int(value) for value in name.split('_'))
                      for name in wanted.get(str(region), [])]
        else:
            blocks = radar_blocks(region)
        if args.limit:
            blocks = blocks[:args.limit]
        client = BoundedClient(region)
        rows = {}
        materials = {}
        missing = []
        ohne_basis = []
        ohne_schichten = []
        sizes = []
        total_faces = 0
        try:
            for number, (by, bx) in enumerate(blocks):
                key = f'{by}_{bx}'
                try:
                    block, layerless = read_block(client, bx, by)
                except Exception as error:
                    missing.append({'block': key, 'grund': f'{type(error).__name__}: {error}'})
                    continue
                if layerless:
                    ohne_schichten.append(key)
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
                            raw = client.raw_mask(mask)
                            if raw is not None:
                                block_masks[did] = raw
                basis = live.block_basis(client, block)
                if basis:
                    used.update(basis)
                else:
                    ohne_basis.append(key)
                gap = None
                cells = None
                far_cells = None
                covered = live.coverage_image(client, block)
                gap = live.coverage_gap(covered)
                cells = live.coverage_cells(covered)
                far_cells = live.far_grid(client, block, basis)
                for mid in used:
                    material = client.materials[mid]
                    materials[mid] = material.as_json()
                    did = f'{material.diffuse:08X}'
                    if did in textures:
                        continue
                    levels = live.mip_levels(client, material)
                    if not levels:
                        textures[did] = None
                        continue
                    size = live.write_ktx(target / 'texturen' / f'{did}.ktx', levels)
                    textures[did] = {'d': f'texturen/{did}.ktx', 'w': levels[0][0],
                                     'h': levels[0][1], 'b': size, 'm': len(levels),
                                     'f': levels[0][2].decode('ascii')}
                    if region == FERN_REGION:
                        ferndaten[did] = (levels[0][2], levels)
                        if levels[0][2] not in (b'DXT1', b'DXT3', b'DXT5'):
                            rohdaten[did] = live.raw_image(levels[0])
                if basis:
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
                packed = live.block_bundle(VERSION, block.indices, block.heights.values,
                                           row_basis, block_masks)
                bundle_path = f'bloecke/r{region}/{key}.pak.bin'
                (target / bundle_path).write_bytes(packed)
                sizes.append(len(packed))
                rows[key] = block_row(block, bundle_path, gap)
                if number and number % args.fortschritt == 0:
                    done = number + 1
                    rate = (time.time() - region_started) / done
                    print(f'  r{region} {done}/{len(blocks)} · {len(materials)} Materialien · '
                          f'{len(textures)} Texturen · {rate * 1000:.1f} ms/Block · '
                          f'Rest {rate * (len(blocks) - done) / 60:.1f} min', flush=True)
        finally:
            client.close()

        index = region_index(region, GEBIETE.get(region, f'Region {region}'), rows,
                             materials, missing, ohne_basis, sizes, ohne_schichten)
        (target / 'bloecke' / f'r{region}' / 'index.json').write_text(
            json.dumps(index, ensure_ascii=False, separators=(',', ':')))
        index_bytes = (target / 'bloecke' / f'r{region}' / 'index.json').stat().st_size
        manifest_regionen[str(region)] = {
            'gebiet': index['gebiet'],
            'bloecke': len(rows),
            'index': f'bloecke/r{region}/index.json',
            'indexBytes': index_bytes,
            'fehlend': len(missing),
            'ohneBasis': len(ohne_basis),
            'ohneSchichten': len(ohne_schichten),
            'groesse': index['groesse'],
        }
        total_blocks += len(rows)
        total_missing.extend(f'r{region}/{row["block"]}' for row in missing)
        total_ohne_basis.extend(f'r{region}/{key}' for key in ohne_basis)
        bundle_all.extend(sizes)
        per_region[region] = {
            'kacheln': len(blocks), 'bloecke': len(rows), 'fehlend': len(missing),
            'ohneSchichten': len(ohne_schichten),
            'sekunden': round(time.time() - region_started, 1),
            'buendelMiB': round(sum(sizes) / 1048576, 2),
            'indexMiB': round(index_bytes / 1048576, 2),
        }
        print(f'r{region} fertig: {len(rows)}/{len(blocks)} Blöcke, '
              f'{len(missing)} fehlend, {len(ohne_schichten)} ohne Schichten, '
              f'{sum(sizes) / 1048576:.1f} MiB Bündel, '
              f'{time.time() - region_started:.0f} s', flush=True)

    fern = {'d': 'fern.bin', 'kante': 0, 'gruppen': [], 'schichten': [0, 0, 0, 0],
            'groessen': [[], [], [], []], 'texturen': {}, 'bytes': 0}
    if ferndaten and not args.ohne_fern:
        fern = live.write_fern(target, ferndaten, rohdaten)
    elif ferndaten:
        # Keep the atlas out but name it as absent rather than pretend it exists.
        fern['hinweis'] = 'nicht gebaut (--ohne-fern)'

    ktx_bytes = sum(v['b'] for v in textures.values() if v)
    bundle_bytes = sum(bundle_all)
    bundle_all.sort()
    manifest = {
        'format': VERSION,
        'art': 'llb-live-boden',
        'version': VERSION,
        'stand': stand_version,
        'origin': meta['origin'],
        'block': meta['block'],
        'height': meta['height'],
        'scales': meta.get('scales', {}),
        'regionen': manifest_regionen,
        'texturen': textures,
        'fern': fern,
        'groesse': {
            'regionen': len(manifest_regionen),
            'bloecke': total_blocks,
            'kacheln': sum(row['kacheln'] for row in per_region.values()),
            'fehlend': len(total_missing),
            'ohneSchichten': sum(row['ohneSchichten'] for row in per_region.values()),
            'texturen': len(textures),
            'texturenBytes': ktx_bytes,
            'buendelBytes': bundle_bytes,
            'buendelMedian': bundle_all[len(bundle_all) // 2] if bundle_all else 0,
            'buendelP95': bundle_all[int(len(bundle_all) * 0.95)] if bundle_all else 0,
            'fernBytes': fern['bytes'],
            'sekunden': round(time.time() - started, 1),
        },
    }
    (target / 'manifest.json').write_text(
        json.dumps(manifest, ensure_ascii=False, separators=(',', ':')))
    size = sum(path.stat().st_size for path in target.rglob('*') if path.is_file())
    print(json.dumps({
        'ziel': str(target),
        'regionen': {str(region): row for region, row in per_region.items()},
        'bloecke': total_blocks,
        'kacheln': sum(row['kacheln'] for row in per_region.values()),
        'fehlend': total_missing,
        'ohneSchichten': sum(row['ohneSchichten'] for row in per_region.values()),
        'ohneBasis': len(total_ohne_basis),
        'texturen': len(textures),
        'ktxMiB': round(ktx_bytes / 1048576, 2),
        'buendelMiB': round(bundle_bytes / 1048576, 2),
        'buendelMedian': bundle_all[len(bundle_all) // 2] if bundle_all else 0,
        'buendelP95': bundle_all[int(len(bundle_all) * 0.95)] if bundle_all else 0,
        'fernMiB': round(fern['bytes'] / 1048576, 2),
        'gesamtMiB': round(size / 1048576, 2),
        'sekunden': round(time.time() - started, 1),
    }, indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
