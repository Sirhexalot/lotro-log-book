#!/usr/bin/env python3
"""Is the client's Bree roof really grey, and why does the radar paint it warm?

Measures, on the same houses and the same world positions:

- the visible pitched-roof albedo per house, area-weighted and sampled on the
  real slot texture (the slot order differs between meshes);
- the painted radar colour at the same spot and the ΔE between both;
- the atlas bands the roof faces sample, so the grey is a number, not a claim;
- the drawn map's dominant roof colours in Bree-town;
- a ground cross-check: radar versus the client's baked material ground on the
  same roads and yards, which rules a global colour grade in or out;
- the map variant evidence: which Bree image the client ships.

Writes ~/.cache/llb-objektfarbe/2026-12-11/dachfarbe.json and prints the table.

    python3 experimente/weltkarte/3d/probe_dachfarbe.py
"""
from __future__ import annotations

import json
import math
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from PIL import Image, ImageStat  # noqa: E402

from probe_objektfarbe import (BREE, HOUSES, delta_e, mean_box, radar_point,  # noqa: E402
                               read_mesh, read_pool, sample, texture_image)

OUT = Path.home() / '.cache' / 'llb-objektfarbe' / '2026-12-11'
WELT = Path.home() / '.cache' / 'llb-weltkarte-3d' / 'welt'
ORIGIN = (-146.8, -124.4)
BLOCK = 0.8


def roof_albedo(pool, house, samples_per_triangle=4):
    """Area-weighted albedo of the pitched roof faces, sampled on their slots."""
    mesh, positions, uvs, colours, triangles = read_mesh(pool, house['mesh'])
    ys = positions[1::3]
    low, high = min(ys), max(ys)
    height = max(high - low, 1e-9)
    materials = pool['materialien']
    images = {}
    total = 0.0
    sums = [0.0, 0.0, 0.0]
    band_sum = [0.0, 0.0, 0.0]
    band_area = 0.0
    slots = Counter()
    slot_area = Counter()
    for slot, (material_index, vertex_start, vertex_count, index_start, index_count) in enumerate(
            mesh['st'][0]['s']):
        material = materials[material_index]
        image = images.setdefault(material['t'], texture_image(pool, material['t']))
        for k in range(index_start, index_start + index_count, 3):
            a, b, c = (triangles[k + i] + vertex_start for i in range(3))
            ax, ay, az = positions[a * 3:a * 3 + 3]
            bx, by, bz = positions[b * 3:b * 3 + 3]
            cx, cy, cz = positions[c * 3:c * 3 + 3]
            ux, uy, uz = bx - ax, by - ay, bz - az
            vx, vy, vz = cx - ax, cy - ay, cz - az
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            length = math.sqrt(nx * nx + ny * ny + nz * nz)
            if length < 1e-9:
                continue
            normal_y = ny / length
            centroid_y = (ay + by + cy) / 3
            if not (0.25 < normal_y < 0.95 and centroid_y > low + height * 0.55):
                continue
            area = length / 2
            total += area
            slots[slot] += 1
            slot_area[slot] += area
            # Sample the triangle on a small barycentric grid instead of one
            # centroid texel, which used to land on a dark mortar line.
            us = (uvs[a * 2], uvs[b * 2], uvs[c * 2])
            vs = (uvs[a * 2 + 1], uvs[b * 2 + 1], uvs[c * 2 + 1])
            for step in range(samples_per_triangle):
                wa = (step + 1) / (samples_per_triangle + 1)
                wb = (1 - wa) * 0.5
                wc = 1 - wa - wb
                u = wa * us[0] + wb * us[1] + wc * us[2]
                v = wa * vs[0] + wb * vs[1] + wc * vs[2]
                red, green, blue = sample(image, u, v, material['r'])
                for index, value in enumerate((red, green, blue)):
                    sums[index] += value * area / samples_per_triangle
                if 0.7 <= (v / material['r'][1]) % 1.0 < 0.9:
                    band_area += area / samples_per_triangle
                    band_sum[0] += red * area / samples_per_triangle
                    band_sum[1] += green * area / samples_per_triangle
                    band_sum[2] += blue * area / samples_per_triangle
    mean = [round(value / total, 1) for value in sums]
    band = [round(value / band_area, 1) for value in band_sum] if band_area else None
    dominant = max(slot_area, key=slot_area.get) if slot_area else None
    material_index = mesh['st'][0]['s'][dominant][0] if dominant is not None else None
    material = materials[material_index] if material_index is not None else None
    return {
        'albedo': mean,
        'greyBand0709': band,
        'greyBandShare': round(band_area / total, 3) if total else None,
        'slot': dominant,
        'texture': pool['texturen'][material['t']] if material else None,
        'slotShare': {str(slot): round(area / total, 3) for slot, area in slot_area.items()},
        'triangles': sum(slots.values()),
    }


def atlas_band(image: Image.Image, low: float, high: float) -> list[float]:
    width, height = image.size
    return [round(value) for value in ImageStat.Stat(
        image.crop((0, int(height * low), width, int(height * high)))).mean]


def ground_colour(package: Path, x: float, z: float, radius: int = 10):
    bx = int((x - ORIGIN[0]) / BLOCK)
    by = int((z - ORIGIN[1]) / BLOCK)
    path = package / 'boden' / 'r1' / f'{by}_{bx}.webp'
    if not path.exists():
        return None
    image = Image.open(path).convert('RGB')
    width, height = image.size
    u = (x - (ORIGIN[0] + bx * BLOCK)) / BLOCK
    v = (z - (ORIGIN[1] + by * BLOCK)) / BLOCK
    cx, cy = int(u * width), int(height - v * height)
    return [round(value) for value in ImageStat.Stat(image.crop(
        (max(0, cx - radius), max(0, cy - radius),
         min(width, cx + radius), min(height, cy + radius)))).mean]


def radar_colour(image: Image.Image, house, radius: int = 6) -> list[float]:
    return [round(value, 1) for value in mean_box(image, *radar_point(house), radius)]


def main() -> int:
    pool = read_pool()
    radar = Image.open(BREE / 'terrain.webp').convert('RGB')
    atlas = Image.open(WELT / 'objekte' / 'texturen' / '41133969.webp').convert('RGB')
    rows = []
    for house in HOUSES:
        roof = roof_albedo(pool, house)
        painted = radar_colour(radar, house)
        rows.append({
            'house': house['name'],
            'label': house['name'][0],
            'roof': roof,
            'radar': painted,
            'deltaE': delta_e(roof['albedo'], painted),
            'radarMinusRoof': [round(painted[i] - roof['albedo'][i], 1) for i in range(3)],
        })

    bands = {
        'v0.5-0.6': atlas_band(atlas, 0.5, 0.6),
        'v0.6-0.7': atlas_band(atlas, 0.6, 0.7),
        'v0.7-0.9': atlas_band(atlas, 0.7, 0.9),
        'v0.9-1.0': atlas_band(atlas, 0.9, 1.0),
    }

    # Dominant colours of the drawn Bree-town area, to show what the map paints.
    frame = json.loads((BREE / 'meta.json').read_text(encoding='utf-8'))['frame']
    width, height = radar.size
    box = (int((-52.2 - frame['west']) / (frame['east'] - frame['west']) * width),
           int((frame['north'] - -29.6) / (frame['north'] - frame['south']) * height),
           int((-50.6 - frame['west']) / (frame['east'] - frame['west']) * width),
           int((frame['north'] - -30.9) / (frame['north'] - frame['south']) * height))
    town = radar.crop(box)
    quantised = town.quantize(colors=10, method=Image.Quantize.MEDIANCUT).convert('RGB')
    counts = Counter(quantised.getdata())
    total = sum(counts.values())
    clusters = [{'rgb': list(colour), 'share': round(count / total, 3)}
                for colour, count in counts.most_common(10)]
    warm = [entry for entry in clusters
            if entry['rgb'][0] > entry['rgb'][1] + 5 and entry['rgb'][0] > entry['rgb'][2] + 10]
    mean_warm = [round(sum(entry['rgb'][i] * entry['share'] for entry in warm)
                       / sum(entry['share'] for entry in warm)) for i in range(3)] \
        if warm else None

    # Ground cross-check: radar versus the client's baked ground material.
    ground_points = {
        'Strasse Nord': (-51.30, -30.00),
        'Strasse West': (-51.60, -30.20),
        'Hof': (-51.44, -30.30),
        'Weg Sued': (-51.36, -30.33),
    }
    ground = []
    for name, (x, z) in ground_points.items():
        ground.append({
            'place': name,
            'radar': [round(value) for value in ImageStat.Stat(
                radar.crop((int((x - frame['west']) / (frame['east'] - frame['west']) * width) - 4,
                            int((frame['north'] - z) / (frame['north'] - frame['south']) * height) - 4,
                            int((x - frame['west']) / (frame['east'] - frame['west']) * width) + 4,
                            int((frame['north'] - z) / (frame['north'] - frame['south']) * height) + 4)
                )).mean],
            'bakedGround': ground_colour(WELT, x, z),
        })

    report = {
        'format': 1,
        'atlas': '41133969',
        'atlasBands': bands,
        'houses': rows,
        'radarTownClusters': clusters,
        'radarWarmRoof': mean_warm,
        'radarWarmShare': round(sum(entry['share'] for entry in warm), 3),
        'groundCrossCheck': ground,
        'mapVariant': {
            'breeMap': '268437716',
            'image': '1090552116',
            'siblings': ['268437716 Bree', '268440603 Bree-land Homesteads',
                         '268453543 The Wildwood of Bree-land'],
            'note': 'the client map definitions carry one Bree image; no seasonal '
                    'Bree map exists in the data set',
        },
    }
    (OUT / 'dachfarbe.json').write_text(json.dumps(report, indent=1, ensure_ascii=False),
                                        encoding='utf-8')
    print('atlas bands', json.dumps(bands))
    for row in rows:
        print(row['label'], row['house'], 'roof', row['roof']['albedo'],
              'band', row['roof']['greyBand0709'], 'radar', row['radar'],
              'dE', row['deltaE'], 'radar-roof', row['radarMinusRoof'])
    print('radar warm roofs', mean_warm, 'share', report['radarWarmShare'])
    print('clusters', json.dumps(clusters))
    for row in ground:
        print('ground', row)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())