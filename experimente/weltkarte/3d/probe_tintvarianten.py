#!/usr/bin/env python3
"""Measure the three vertex-tint variants on the same Bree houses.

Reads the screenshots and projections written by ``probe_tintvarianten.js``
and reports, per variant:

- ΔE against the painted radar at the same world position (top-down view,
  the view the radar can be compared in);
- local contrast on the visible roof patch (luminance standard deviation,
  normalised contrast, edge energy) so a variant cannot win by flattening;
- one contact sheet per variant (bodennah, mittel, Abstand 8, radar cut).

Writes only to ~/.cache/llb-objektfarbe/2026-12-11.

    python3 experimente/weltkarte/3d/probe_tintvarianten.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from PIL import Image, ImageDraw  # noqa: E402

from probe_objektfarbe import BREE, HOUSES, delta_e, mean_box, radar_point  # noqa: E402

OUT = Path.home() / '.cache' / 'llb-objektfarbe' / '2026-12-11'
VARIANTS = ['voll', 'lerp50', 'ambient']
LABELS = {'06000737': 'A', '06000F6A': 'B', '0600083D': 'C'}
VIEWS = [('bodennah', 'Bodennah · 0,45'), ('mittel', 'Mittel · 1,8'),
         ('abstand8', 'Abstand 8'), ('draufsicht', 'Draufsicht · 4,4')]


def luminance(image: Image.Image) -> Image.Image:
    return image.convert('L')


def contrast(image: Image.Image, x: int, y: int, half: int = 16) -> dict:
    box = image.crop((x - half, y - half, x + half, y + half)).convert('L')
    values = list(box.getdata())
    count = len(values)
    mean = sum(values) / count
    variance = sum((value - mean) ** 2 for value in values) / count
    std = math.sqrt(variance)
    ordered = sorted(values)
    p05, p95 = ordered[int(count * 0.05)], ordered[int(count * 0.95) - 1]
    width, height = box.size
    pixels = box.load()
    edges = []
    for yy in range(height - 1):
        for xx in range(width - 1):
            edges.append(abs(pixels[xx + 1, yy] - pixels[xx, yy]))
            edges.append(abs(pixels[xx, yy + 1] - pixels[xx, yy]))
    energy = sum(edges) / len(edges)
    return {
        'mean': round(mean, 1),
        'std': round(std, 2),
        'normalised': round(std / mean, 4) if mean else None,
        'rangeP05P95': p95 - p05,
        'edgeEnergy': round(energy, 2),
    }


def crop_around(image: Image.Image, x: int, y: int, width=560, height=360) -> Image.Image:
    left = max(0, min(image.width - width, x - width // 2))
    top = max(0, min(image.height - height, y - height // 2))
    return image.crop((left, top, left + width, top + height))


def panel(title: str, image: Image.Image, size=(280, 180)) -> tuple[str, Image.Image]:
    return title, image.resize(size, Image.Resampling.LANCZOS)


def main() -> int:
    radar = Image.open(BREE / 'terrain.webp').convert('RGB')
    report = {'format': 1, 'variants': {}, 'radar': {}, 'houses': {}}
    sheets = {}

    for variant in VARIANTS:
        rows = []
        sheet_panels = []
        for view, title in VIEWS:
            path = OUT / f'{variant}-{view}.png'
            proj_path = OUT / f'proj-{variant}-{view}.json'
            if not path.exists() or not proj_path.exists():
                continue
            image = Image.open(path).convert('RGB')
            projection = json.loads(proj_path.read_text(encoding='utf-8'))
            projected = {row['name']: row for row in projection['houses']}
            if view == 'draufsicht':
                for house in HOUSES:
                    row = projected[house['mesh']]
                    x, y = round(row['sx']), round(row['sy'])
                    render = mean_box(image, x, y)
                    painted = mean_box(radar, *radar_point(house))
                    rows.append({
                        'house': house['name'],
                        'label': LABELS[house['mesh']],
                        'render': [round(value, 1) for value in render],
                        'radar': [round(value, 1) for value in [*painted]],
                        'deltaE': delta_e(render, painted),
                        'contrast': contrast(image, x, y),
                        'rgbDelta': [round(render[i] - painted[i], 1) for i in range(3)],
                    })
            if view == 'draufsicht':
                continue
            anchor = projected['06000F6A']
            sheet_panels.append(panel(title, crop_around(image, round(anchor['sx']), round(anchor['sy']))))
        centre = radar_point(next(house for house in HOUSES if house['mesh'] == '06000F6A'))
        sheet_panels.append(panel('Radar, gleiche Stelle',
                                  crop_around(radar, centre[0], centre[1])))

        sheet = Image.new('RGB', (2 * 292 + 8, 2 * 212 + 8), '#e8e4dc')
        draw = ImageDraw.Draw(sheet)
        for index, (title, image) in enumerate(sheet_panels[:4]):
            column, line = index % 2, index // 2
            x = 8 + column * 292
            y = 8 + line * 212
            draw.text((x + 4, y + 2), title, fill='#111')
            sheet.paste(image, (x, y + 18))
        sheet.save(OUT / f'tafel-{variant}.png')
        sheets[variant] = sheet
        report['variants'][variant] = rows

    # One sheet, rows = variant, columns = the three views plus the radar cut.
    columns = []
    for view, title in VIEWS[:3]:
        columns.append(panel(title, crop_around(
            Image.open(OUT / f'voll-{view}.png').convert('RGB'),
            round(json.loads((OUT / f'proj-voll-{view}.json').read_text())['houses'][1]['sx']),
            round(json.loads((OUT / f'proj-voll-{view}.json').read_text())['houses'][1]['sy']))))
    columns.append(panel('Radar, gleiche Stelle',
                         crop_around(radar, *radar_point(next(h for h in HOUSES
                                                              if h['mesh'] == '06000F6A')))))
    big = Image.new('RGB', (4 * 292 + 8, len(VARIANTS) * 212 + 8), '#e8e4dc')
    draw = ImageDraw.Draw(big)
    for index, title in enumerate([title for _, title in VIEWS[:3]] + ['Radar, gleiche Stelle']):
        x = 8 + index * 292
        draw.text((x + 4, 2), title, fill='#111')
    for row_index, variant in enumerate(VARIANTS):
        y = 24 + row_index * 212
        draw.text((8, y + 182), variant, fill='#111')
        for column in range(4):
            if column == 3:
                image = columns[3][1]
            else:
                view = VIEWS[column][0]
                projection = json.loads((OUT / f'proj-{variant}-{view}.json').read_text())
                anchor = projection['houses'][1]
                image = panel('', crop_around(Image.open(OUT / f'{variant}-{view}.png').convert('RGB'),
                                              round(anchor['sx']), round(anchor['sy'])))[1]
            big.paste(image, (8 + column * 292, y))
    big.save(OUT / 'vergleich-varianten.png')
    report['sheets'] = [f'tafel-{variant}.png' for variant in VARIANTS] + \
                       ['vergleich-varianten.png']
    (OUT / 'varianten.json').write_text(json.dumps(report, indent=1, ensure_ascii=False),
                                        encoding='utf-8')
    for variant, rows in report['variants'].items():
        print(variant)
        for row in rows:
            print(' ', row['label'], row['house'], 'render', row['render'], 'radar', row['radar'],
                  'dE', row['deltaE'], 'std', row['contrast']['std'],
                  'norm', row['contrast']['normalised'], 'edge', row['contrast']['edgeEnergy'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())