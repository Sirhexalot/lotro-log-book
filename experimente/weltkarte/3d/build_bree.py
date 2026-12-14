#!/usr/bin/env python3
"""Build a top-down relief prototype (and optionally 3D) from client height maps.

The default frame is the Bree excerpt. ``--karte <map id>`` uses the client map
frame from ``daten/karten.json``, for example Cardolan (268454004) at LOD 2.
Read-only on the client. The generated files go to ``~/.cache/llb-weltkarte-3d``
(override with ``--ziel``); nothing is written into the repository.

    python3 experimente/weltkarte/3d/build_bree.py
    python3 experimente/weltkarte/3d/build_bree.py --karte 268454004 --lod 2 --modi relief

Inputs:
  - client: ``~/Applications/Games/Der Herr der Ringe Online``
  - height maps: ``client_cell_1.dat`` via the exporter's ``llb.dat.heightmap``
  - radar tiles: ``~/.cache/llb-terrain/public/<stand>/r1/0/<Y>_<X>.webp``
  - markers: ``daten/landmarken.json`` and ``daten/auftraggeber.json`` from the
    main checkout (or this checkout)
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import struct
import sys
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageStat

HERE = Path(__file__).resolve().parent
DATEXPORT = Path.home() / 'Developer' / 'Lotro' / 'lotro-dat-exporter'
sys.path.insert(0, str(DATEXPORT))

from llb.dat.archive import DatArchive  # noqa: E402
from llb.dat.heightmap import height_map_id, read_height_map  # noqa: E402

CLIENT = Path.home() / 'Applications' / 'Games' / 'Der Herr der Ringe Online'
TERRAIN = Path.home() / '.cache' / 'llb-terrain' / 'public'
MARKERS = Path.home() / 'Developer' / 'Lotro' / 'lotro-log-book' / 'daten'
ZIEL = Path.home() / '.cache' / 'llb-weltkarte-3d'

REGION = 1
# Default: 10 x 13 blocks around Bree. `--karte` overrides this with a client map frame.
BX0, BX1 = 114, 124          # exclusive east
BY0, BY1 = 114, 127          # exclusive north
TILE = 200
LOD = 0
NAME = 'Bree'
MODES = ('relief', '3d')
LAYER_LABELS = ('Landmarken', 'Questgeber')
MAP_ID = None
MARKERS_ON = True
BLOCK = 0.8
ORIGIN_WEST, ORIGIN_NORTH = -146.8, -124.4
SAMPLE_SPACING = 5.0
HEIGHT_DIVISOR = 32.0        # z = raw / 32 - 9, measured on Bree entities
HEIGHT_OFFSET = -9.0
VERTICAL = 0.005             # one client unit in game coordinates

FEATURE_NAMES = {
    'Bree', 'Archet', 'Gutfangsee', 'Grünwegkreuzung', 'Westtor',
    'Altstein-Ruinen', 'Hohe Treppe', 'Tor von Archet', 'Das Steinviertel',
}

LIGHT = (-0.5, 0.72, -0.48)  # from the north-west, above


def norm(v: tuple[float, float, float]) -> tuple[float, float, float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return v[0] / n, v[1] / n, v[2] / n


def stand_dir(path: Path) -> Path:
    """Accept the cache root or a concrete stand directory."""
    if (path / 'r1').is_dir():
        return path
    manifest = path / 'manifest.json'
    if manifest.is_file():
        version = json.loads(manifest.read_text())['version']
        candidate = path / version
        if candidate.is_dir():
            return candidate
    raise SystemExit('Terrain stand not found: %s' % path)


def frame() -> dict:
    return {
        'west': ORIGIN_WEST + BX0 * BLOCK,
        'east': ORIGIN_WEST + BX1 * BLOCK,
        'south': ORIGIN_NORTH + BY0 * BLOCK,
        'north': ORIGIN_NORTH + BY1 * BLOCK,
    }


def block_range(bounds: dict) -> tuple[int, int, int, int]:
    x0 = math.floor((bounds['west'] + 146.8) / BLOCK)
    x1 = math.ceil((bounds['east'] + 146.8) / BLOCK)
    y0 = math.floor((bounds['south'] + 124.4) / BLOCK)
    y1 = math.ceil((bounds['north'] + 124.4) / BLOCK)
    if min(x0, y0) < 0 or max(x1, y1) > 256:
        raise SystemExit('Frame outside the supported block range: %s' % bounds)
    return x0, x1, y0, y1


def read_heights(archive: DatArchive) -> tuple[list[float], dict]:
    width = (BX1 - BX0) * 32 + 1
    height = (BY1 - BY0) * 32 + 1
    grid = [0.0] * (width * height)
    missing = []
    surfaces = {}
    for by in range(BY0, BY1):
        for bx in range(BX0, BX1):
            did = height_map_id(REGION, bx, by)
            data = archive.read(did)
            if not data:
                missing.append([bx, by])
                continue
            try:
                hm = read_height_map(data, did)
            except ValueError as exc:
                missing.append([bx, by, str(exc)])
                continue
            for i in range(33):
                col = (bx - BX0) * 32 + i
                for j in range(33):
                    row = (BY1 - 1 - by) * 32 + (32 - j)
                    grid[row * width + col] = hm.values[i * 33 + j] / HEIGHT_DIVISOR + HEIGHT_OFFSET
            extra = data[20 + 1089 * 2:]
            found_ids = []
            for off in range(0, min(len(extra) - 4, 6000), 4):
                value = struct.unpack_from('<I', extra, off)[0]
                if 0x41000000 <= value <= 0x41FFFFFF:
                    found_ids.append(value)
                    if len(found_ids) >= 12:
                        break
            if found_ids:
                surfaces[(bx, by)] = found_ids
    return grid, {'width': width, 'height': height, 'missing': missing,
                  'blocks': (BX1 - BX0) * (BY1 - BY0), 'surfaces': surfaces}


def read_texture(root: Path) -> tuple[Image.Image, dict]:
    step = 2 ** LOD
    size = TILE
    span = BLOCK * step
    bounds = frame()
    width = max(1, round((bounds['east'] - bounds['west']) / span * size))
    height = max(1, round((bounds['north'] - bounds['south']) / span * size))
    canvas = Image.new('RGB', (width, height), (42, 36, 28))
    missing = []
    tx0 = math.floor(BX0 / step)
    tx1 = math.ceil(BX1 / step)
    ty0 = math.floor(BY0 / step)
    ty1 = math.ceil(BY1 / step)
    for ty in range(ty0, ty1):
        for tx in range(tx0, tx1):
            path = root / ('r%d' % REGION) / str(LOD) / ('%d_%d.webp' % (ty, tx))
            if not path.is_file():
                missing.append([tx, ty])
                continue
            tile_west = ORIGIN_WEST + tx * span
            tile_north = ORIGIN_NORTH + (ty + 1) * span
            px = round((tile_west - bounds['west']) / span * size)
            py = round((bounds['north'] - tile_north) / span * size)
            with Image.open(path) as tile:
                canvas.paste(tile.convert('RGB'), (px, py))
    return canvas, {'width': width, 'height': height, 'missing': missing,
                    'present': (tx1 - tx0) * (ty1 - ty0) - len(missing),
                    'total': (tx1 - tx0) * (ty1 - ty0)}


def hillshade(grid: list[float], width: int, height: int) -> Image.Image:
    lx, ly, lz = norm(LIGHT)
    image = Image.new('L', (width, height))
    pixels = image.load()
    for row in range(height):
        r0 = max(row - 1, 0)
        r1 = min(row + 1, height - 1)
        for col in range(width):
            c0 = max(col - 1, 0)
            c1 = min(col + 1, width - 1)
            dx = (grid[row * width + c1] - grid[row * width + c0]) / ((c1 - c0) * 0.025)
            dz = (grid[r1 * width + col] - grid[r0 * width + col]) / ((r1 - r0) * 0.025)
            nx, ny, nz = -dx, 1.0, -dz
            n = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            light = max(0.0, min(1.0, (nx * lx + ny * ly + nz * lz) / n))
            pixels[col, row] = int((0.62 + 0.38 * light) * 255)
    return image


def read_lightmap(client: Path, surfaces: dict, texture: Image.Image, block_px: int) -> tuple[Image.Image, int, int]:
    """Per-block baked light masks from the heightmap records.

    The first surface record of a block is a 128x128 8-bit mask. Normalised
    per block so that the tiles do not show different exposures.
    """
    width, height = texture.size
    target_mean, target_std = 180.0, 45.0
    mask = Image.new('L', (width, height), int(target_mean))
    found = missing = 0
    archives = []
    try:
        for name in ('client_surface.dat', 'client_surface_aux_1.datx'):
            path = client / name
            if path.is_file():
                archives.append(DatArchive(path).open())
        for (bx, by), ids in surfaces.items():
            tile = None
            for ident in ids:
                data = None
                for archive in archives:
                    data = archive.read(ident)
                    if data:
                        break
                if not data:
                    continue
                try:
                    w, h = struct.unpack_from('<II', data, 8)
                    fmt = struct.unpack_from('<I', data, 16)[0]
                    if fmt != 0x1C or w * h > len(data) - 24:
                        continue
                    tile = Image.frombytes('L', (w, h), data[24:24 + w * h])
                    break
                except Exception:
                    continue
            if tile is None:
                missing += 1
                continue
            try:
                stat = ImageStat.Stat(tile)
                mean = stat.mean[0]
                std = stat.stddev[0] or 1.0
                lut = [max(0, min(255, int(target_mean + (v - mean) * target_std / std))) for v in range(256)]
                tile = tile.point(lut).resize((block_px, block_px), Image.Resampling.BICUBIC)
                mask.paste(tile, ((bx - BX0) * block_px, (BY1 - 1 - by) * block_px))
                found += 1
            except Exception:
                missing += 1
    finally:
        for archive in archives:
            archive.close()
    mask = mask.filter(ImageFilter.GaussianBlur(max(1, block_px / 100.0)))
    return mask, found, missing


def apply_lightmap(texture: Image.Image, mask: Image.Image) -> Image.Image:
    factor = mask.point([int((0.72 + 0.28 * (v / 255.0)) * 255) for v in range(256)])
    lit = ImageChops.multiply(texture, Image.merge('RGB', (factor, factor, factor)))
    return ImageEnhance.Brightness(lit).enhance(1.12)


def read_markers(data_dir: Path, bounds: dict) -> dict:
    landmarks = []
    path = data_dir / 'landmarken.json'
    if path.is_file():
        raw = json.loads(path.read_text(encoding='utf-8')).get('landmarken', {})
        for ident, item in raw.items():
            lon, lat = item.get('lon'), item.get('lat')
            if item.get('game_region') != REGION or lon is None or lat is None:
                continue
            if not (bounds['west'] <= lon <= bounds['east'] and bounds['south'] <= lat <= bounds['north']):
                continue
            name = (item.get('name') or {}).get('de') or ident
            landmarks.append({'id': ident, 'name': name, 'lon': lon, 'lat': lat,
                              'feature': name in FEATURE_NAMES})
    givers = []
    path = data_dir / 'auftraggeber.json'
    if path.is_file():
        raw = json.loads(path.read_text(encoding='utf-8')).get('givers', {})
        for ident, item in raw.items():
            roles = item.get('roles') or ([item.get('role')] if item.get('role') else [])
            if 'quest_giver' not in roles:
                continue
            place = None
            for candidate in item.get('places') or []:
                lon, lat = candidate.get('lon'), candidate.get('lat')
                if lon is None or lat is None:
                    continue
                if bounds['west'] <= lon <= bounds['east'] and bounds['south'] <= lat <= bounds['north']:
                    place = candidate
                    break
            if place is None:
                continue
            name = (item.get('name') or {}).get('de') or ident
            givers.append({'id': ident, 'name': name, 'lon': place['lon'], 'lat': place['lat'],
                           'ort': (place.get('ort') or {}).get('de', '')})
    landmarks.sort(key=lambda m: m['name'])
    givers.sort(key=lambda m: m['name'])
    return {'landmarks': landmarks, 'givers': givers}


def main() -> int:
    global BX0, BX1, BY0, BY1, LOD, NAME, MODES, LAYER_LABELS, MAP_ID, REGION, MARKERS_ON
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, default=CLIENT)
    parser.add_argument('--gelaende', type=Path, default=TERRAIN)
    parser.add_argument('--daten', type=Path, default=MARKERS)
    parser.add_argument('--ziel', type=Path, default=ZIEL)
    parser.add_argument('--karte', type=int, default=None, help='client map id; use its frame instead of the Bree excerpt')
    parser.add_argument('--name', default=None, help='title shown by the viewer')
    parser.add_argument('--lod', type=int, default=0, help='terrain tile level (0..4)')
    parser.add_argument('--modi', default='relief,3d', help='comma list: relief,3d')
    parser.add_argument('--labels', default='Landmarken,Questgeber', help='two marker labels')
    parser.add_argument('--marker-default', choices=('on', 'off'), default='on')
    parser.add_argument('--licht', action='store_true', help='apply the per-block baked light masks')
    parser.add_argument('--region', type=int, default=1)
    parser.add_argument('--vertikal', type=float, default=None,
                        help='vertical scale per client unit (default: 7 %% of the frame width at 2x exaggeration)')
    args = parser.parse_args()

    REGION = args.region
    LOD = args.lod
    MODES = tuple(x.strip() for x in args.modi.split(',') if x.strip())
    LAYER_LABELS = tuple(x.strip() for x in args.labels.split(',') if x.strip())
    MARKERS_ON = args.marker_default == 'on'
    if len(LAYER_LABELS) != 2:
        raise SystemExit('--labels needs exactly two comma-separated names')
    data_dir = args.daten.expanduser()
    if args.karte:
        definitions = json.loads((data_dir / 'karten.json').read_text(encoding='utf-8'))
        area = next((a for a in definitions if str(a.get('idx')) == str(args.karte)), None)
        if area is None:
            raise SystemExit('Map %s not found in %s/karten.json' % (args.karte, data_dir))
        bounds = {key: area[key] for key in ('west', 'east', 'south', 'north')}
        BX0, BX1, BY0, BY1 = block_range(bounds)
        MAP_ID = args.karte
        NAME = args.name or area.get('name') or str(args.karte)
    else:
        NAME = args.name or NAME

    client = args.client.expanduser()
    cell = client / ('client_cell_%d.dat' % REGION)
    if not cell.is_file():
        raise SystemExit('Client cell archive not found: %s' % cell)
    terrain_root = stand_dir(args.gelaende.expanduser())
    target = args.ziel.expanduser()
    target.mkdir(parents=True, exist_ok=True)

    with DatArchive(cell) as archive:
        grid, height_meta = read_heights(archive)
    texture, texture_meta = read_texture(terrain_root)
    if height_meta['missing']:
        print('missing height maps: %d %s' % (len(height_meta['missing']), height_meta['missing'][:5]))
    if texture_meta['missing']:
        print('missing terrain tiles: %d %s' % (len(texture_meta['missing']), texture_meta['missing'][:5]))

    shade = hillshade(grid, height_meta['width'], height_meta['height'])
    shade = shade.resize(texture.size, Image.Resampling.BICUBIC).convert('RGB')
    light_on = args.licht
    light_found = light_missing = 0
    base = texture
    if light_on:
        block_px = max(1, texture.width // (BX1 - BX0))
        light_mask, light_found, light_missing = read_lightmap(client, height_meta['surfaces'], texture, block_px)
        base = apply_lightmap(texture, light_mask)
        print('light masks: %d found, %d missing' % (light_found, light_missing))
    shaded = ImageChops.multiply(base, shade)
    relief = Image.blend(base, shaded, 0.35 if light_on else 0.5)
    relief = ImageEnhance.Brightness(relief).enhance(1.06)
    relief = ImageEnhance.Contrast(relief).enhance(1.02)
    texture.save(target / 'terrain.webp', 'WEBP', quality=86, method=4)
    relief.save(target / 'relief.webp', 'WEBP', quality=88, method=4)

    raw = bytearray()
    if '3d' in MODES:
        for value in grid:
            raw += struct.pack('<f', value)
        (target / 'height.bin').write_bytes(bytes(raw))

    bounds = frame()
    markers = read_markers(data_dir, bounds)
    (target / 'markers.json').write_text(json.dumps(markers, ensure_ascii=False), encoding='utf-8')

    values = [v for v in grid if v != 0.0]
    height_range = max(values) - min(values)
    if args.vertikal is not None:
        vertical = args.vertikal
    else:
        # Normalise the relief per area so that Mordor's deep valleys do not
        # turn into walls: the full height range is about 14 % of the frame at
        # the default 2x exaggeration.
        vertical = 0.07 * max(bounds['east'] - bounds['west'], bounds['north'] - bounds['south']) / height_range if height_range else VERTICAL
    meta = {
        'schema': 1,
        'name': NAME,
        'karte': MAP_ID,
        'lod': LOD,
        'modes': list(MODES),
        'layerLabels': list(LAYER_LABELS),
        'markersOn': MARKERS_ON,
        'light': light_on,
        'lightFound': light_found,
        'lightMissing': light_missing,
        'build': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'region': REGION,
        'blocks': {'x0': BX0, 'x1': BX1 - 1, 'y0': BY0, 'y1': BY1 - 1},
        'frame': bounds,
        'grid': {'width': height_meta['width'], 'height': height_meta['height'],
                 'sampleSpacing': SAMPLE_SPACING, 'blockSize': BLOCK},
        'height': {'min': min(values), 'max': max(values), 'base': min(values),
                   'divisor': HEIGHT_DIVISOR, 'offset': HEIGHT_OFFSET,
                   'verticalScale': vertical},
        'texture': {'width': texture_meta['width'], 'height': texture_meta['height'],
                    'present': texture_meta['present'], 'total': texture_meta['total'],
                    'missing': texture_meta['missing']},
        'heights': {'present': height_meta['blocks'] - len(height_meta['missing']),
                    'total': height_meta['blocks'], 'missing': height_meta['missing']},
        'markers': {'landmarks': len(markers['landmarks']), 'givers': len(markers['givers'])},
        'terrainStand': terrain_root.name,
        'client': str(cell),
        'clientMtime': cell.stat().st_mtime,
        'sources': {'heightmap': str(DATEXPORT / 'llb' / 'dat' / 'heightmap.py'),
                    'terrain': str(terrain_root),
                    'markers': str(data_dir)},
    }
    (target / 'meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding='utf-8')

    for name in ('viewer.html', 'viewer.css', 'viewer.js'):
        shutil.copyfile(HERE / name, target / name)

    print('wrote %s' % target)
    print('name %s, lod %d, modes %s' % (NAME, LOD, ','.join(MODES)))
    print('frame %.3f..%.3f E, %.3f..%.3f N' % (bounds['west'], bounds['east'], bounds['south'], bounds['north']))
    print('grid %dx%d, texture %dx%d' % (height_meta['width'], height_meta['height'],
                                        texture_meta['width'], texture_meta['height']))
    print('terrain %d/%d, heights %d/%d' % (texture_meta['present'], texture_meta['total'],
                                           height_meta['blocks'] - len(height_meta['missing']),
                                           height_meta['blocks']))
    print('markers: %d landmarks, %d quest givers' % (meta['markers']['landmarks'], meta['markers']['givers']))
    print('relief %.1f..%.1f (%.1f units)' % (meta['height']['min'], meta['height']['max'],
                                              meta['height']['max'] - meta['height']['min']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
