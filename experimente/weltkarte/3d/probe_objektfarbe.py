#!/usr/bin/env python3
"""Object colour forensics for the Bree 3D atlas.

Answers, with numbers instead of impressions, why the textured houses read grey
and flat next to the painted radar roof colour:

1. slot -> material -> albedo: which slot carries the roof, which texture lies
   on it, and what the original client texture really shows;
2. the vertex tint (RGBA8 at offset 24): mean, percentiles and the rendered
   factor per house, plus the same view without tint (`probe_objektfarbe.js`
   writes `tint-*` and `notint-*`);
3. sRGB: where the texture is decoded, where the tint enters, where the result
   is encoded, and the pixel values that follow from it;
4. the material stage constants (0x0BB8/0x0BC3/0x07D0) in the client record;
5. three houses: mean roof colour in the render versus the painted radar roof
   at the same place;
6. lighting: the difference between the terrain and object shader terms.

Writes only to ~/.cache/llb-objektfarbe: PNG cuts, panels and befund.json.

    python3 experimente/weltkarte/3d/probe_objektfarbe.py
"""
from __future__ import annotations

import argparse
import io
import json
import math
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

DATEXPORT = Path.home() / 'Developer' / 'Lotro' / 'lotro-dat-exporter'
sys.path.insert(0, str(DATEXPORT))

from llb.dat.archive import DatArchive  # noqa: E402

CLIENT = Path.home() / 'Applications' / 'Games' / 'Der Herr der Ringe Online'
WELT = Path.home() / '.cache' / 'llb-weltkarte-3d' / 'welt'
BREE = Path.home() / '.cache' / 'llb-weltkarte-3d' / 'bree'
OUT = Path.home() / '.cache' / 'llb-objektfarbe'

MATERIALS = {
    '31005ADA': {'role': 'walls: plaster, timber and stone in one 2:1 atlas'},
    '31005AD9': {'role': 'stone plinth and the flat cobbled surface'},
    '31005B04': {'role': 'mossy stone-slab coursing on low side slabs'},
    '31005B07': {'role': 'window panes, cutout'},
}
HOUSES = [
    {'name': 'A 06000737', 'mesh': '06000737', 'x': -51.334, 'y': 2.024, 'z': -30.217},
    {'name': 'B 06000F6A', 'mesh': '06000F6A', 'x': -51.403, 'y': 2.040, 'z': -30.242},
    {'name': 'C 0600083D', 'mesh': '0600083D', 'x': -51.507, 'y': 2.044, 'z': -30.128},
]


# --------------------------------------------------------------------------
# reading the prepared world package
# --------------------------------------------------------------------------

def read_pool(target=WELT):
    return json.loads((target / 'objekte' / 'pool-1.json').read_text(encoding='utf-8'))


def read_mesh(pool, mesh_id):
    mesh = next(m for m in pool['meshes'] if m['id'] == mesh_id)
    raw = (WELT / 'objekte' / 'meshes' / f'{mesh_id}-l0.bin').read_bytes()
    _, slots, vertices, indices, _ = struct.unpack_from('<5I', raw, 8)
    offset = 28
    positions = struct.unpack_from(f'<{vertices * 3}f', raw, offset)
    offset += vertices * 12
    uvs = struct.unpack_from(f'<{vertices * 2}f', raw, offset)
    offset += vertices * 8
    colours = raw[offset:offset + vertices * 4]
    offset += vertices * 4
    triangles = struct.unpack_from(f'<{indices}H', raw, offset)
    return mesh, positions, uvs, colours, triangles


def texture_image(pool, texture):
    return Image.open(WELT / 'objekte' / 'texturen' / pool['texturen'][texture]).convert('RGB')


def sample(image, u, v, repeat):
    """One albedo repeat. The layer tiles the image `repeat` times; because the
    shader divides the client UV by `repeat`, the image coordinate is u mod 1
    (not u/repeat), else a 2:1 atlas is sampled at the wrong edge."""
    width, height = image.size
    x = min(width - 1, max(0, int((u % 1.0) * width)))
    y = min(height - 1, max(0, int((v % 1.0) * height)))
    return image.getpixel((x, y))


def triangle_stats(pool, mesh, positions, uvs, colours, triangles):
    """Per-slot geometry, tint and sampled albedo, split by face direction."""
    materials = pool['materialien']
    images = {}
    rows = []
    for slot, (material_index, vertex_start, vertex_count, index_start, index_count) in enumerate(
            mesh['st'][0]['s']):
        material = materials[material_index]
        texture = material['t']
        repeat = material['r']
        image = images.setdefault(texture, texture_image(pool, texture))
        categories = defaultdict(lambda: {'area': 0.0, 'tint': [0.0, 0.0, 0.0],
                                          'texture': [0.0, 0.0, 0.0], 'n': 0,
                                          'v': Counter()})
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
            area = length / 2
            normal_y = ny / length
            category = ('up' if normal_y > 0.7 else
                        'wall' if abs(normal_y) < 0.3 else 'slope')
            entry = categories[category]
            entry['area'] += area
            entry['n'] += 1
            for vertex in (a, b, c):
                red, green, blue = colours[vertex * 4:vertex * 4 + 3]
                entry['tint'][0] += red * area
                entry['tint'][1] += green * area
                entry['tint'][2] += blue * area
            u = sum(uvs[vertex * 2] for vertex in (a, b, c)) / 3
            v = sum(uvs[vertex * 2 + 1] for vertex in (a, b, c)) / 3
            red, green, blue = sample(image, u, v, repeat)
            entry['texture'][0] += red * area
            entry['texture'][1] += green * area
            entry['texture'][2] += blue * area
            entry['v'][int((v / repeat[1] % 1.0) * 10) / 10] += area
        total = sum(entry['area'] for entry in categories.values()) or 1.0
        summary = {}
        for name, entry in categories.items():
            area = entry['area'] or 1.0
            summary[name] = {
                'areaShare': round(entry['area'] / total, 4),
                'triangles': entry['n'],
                'tint': [round(channel / (3 * area), 1) for channel in entry['tint']],
                'texture': [round(channel / (3 * area), 1) for channel in entry['texture']],
                'vBands': {f'{band:.1f}': round(share / area, 3)
                           for band, share in sorted(entry['v'].items())},
            }
        xs = [positions[i] for i in range(vertex_start * 3, (vertex_start + vertex_count) * 3, 3)]
        ys = [positions[i] for i in range(vertex_start * 3 + 1, (vertex_start + vertex_count) * 3, 3)]
        zs = [positions[i] for i in range(vertex_start * 3 + 2, (vertex_start + vertex_count) * 3, 3)]
        rows.append({
            'slot': slot,
            'material': f'{mesh["id"]}:{material_index}',
            'texture': pool['texturen'][texture],
            'repeat': repeat,
            'vertices': vertex_count,
            'bounds': [[round(min(xs), 3), round(min(ys), 3), round(min(zs), 3)],
                       [round(max(xs), 3), round(max(ys), 3), round(max(zs), 3)]],
            'categories': summary,
        })
    return rows


def roof_tint(pool, house):
    """Area-weighted tint of the pitched roof faces (slope between 15 and 70 deg)."""
    mesh, positions, uvs, colours, triangles = read_mesh(pool, house['mesh'])
    ys = positions[1::3]
    low, high = min(ys), max(ys)
    height = max(high - low, 1e-9)
    result = {'area': 0.0, 'tint': [0.0, 0.0, 0.0], 'texture': [0.0, 0.0, 0.0], 'n': 0,
              'slots': Counter(), 'slotArea': Counter()}
    for slot, (material_index, vertex_start, vertex_count, index_start, index_count) in enumerate(
            mesh['st'][0]['s']):
        material = pool['materialien'][material_index]
        image = texture_image(pool, material['t'])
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
            area = length / 2
            normal_y = ny / length
            centroid_y = (ay + by + cy) / 3
            if not (0.25 < normal_y < 0.95 and centroid_y > low + height * 0.55):
                continue
            result['area'] += area
            result['n'] += 1
            result['slots'][slot] += 1
            result['slotArea'][slot] += area
            for vertex in (a, b, c):
                red, green, blue = colours[vertex * 4:vertex * 4 + 3]
                result['tint'][0] += red * area
                result['tint'][1] += green * area
                result['tint'][2] += blue * area
            u = sum(uvs[vertex * 2] for vertex in (a, b, c)) / 3
            v = sum(uvs[vertex * 2 + 1] for vertex in (a, b, c)) / 3
            red, green, blue = sample(image, u, v, material['r'])
            result['texture'][0] += red * area
            result['texture'][1] += green * area
            result['texture'][2] += blue * area
    if not result['area']:
        return None
    dominant = result['slotArea'].most_common(1)[0][0]
    material_index = mesh['st'][0]['s'][dominant][0]
    material = pool['materialien'][material_index]
    return {
        'mesh': house['mesh'],
        'triangles': result['n'],
        'tint': [round(channel / (3 * result['area']), 1) for channel in result['tint']],
        'texture': [round(channel / (3 * result['area']), 1) for channel in result['texture']],
        'slot': dominant,
        'textureFile': pool['texturen'][material['t']],
        'slotShare': {str(slot): round(area / result['area'], 3)
                      for slot, area in result['slotArea'].items()},
    }


def visible_top_uv(pool, mesh_id, size=300):
    """Which albedo band the visible top surfaces really show.

    A z-buffered orthographic top view, one colour per slot, is not enough: the
    roof and the walls share slot 0. This rasterises the same mesh and keeps the
    interpolated UV of the front-most texel, then histograms v for slot 0.
    """
    mesh, positions, uvs, colours, triangles = read_mesh(pool, mesh_id)
    xs, ys, zs = positions[0::3], positions[1::3], positions[2::3]
    west, east = min(xs) - 0.01, max(xs) + 0.01
    south, north = min(zs) - 0.01, max(zs) + 0.01
    depth = [[-1e9] * size for _ in range(size)]
    slot_at = [[-1] * size for _ in range(size)]
    uv_at = [[None] * size for _ in range(size)]
    for slot, (_, _, _, index_start, index_count) in enumerate(mesh['st'][0]['s']):
        for k in range(index_start, index_start + index_count, 3):
            a, b, c = (triangles[k + i] for i in range(3))
            points = []
            for vertex in (a, b, c):
                px = (positions[vertex * 3] - west) / (east - west) * size
                py = (positions[vertex * 3 + 2] - south) / (north - south) * size
                points.append((px, py, positions[vertex * 3 + 1],
                               uvs[vertex * 2], uvs[vertex * 2 + 1]))
            (x0, y0, _, u0, v0), (x1, y1, _, u1, v1), (x2, y2, _, u2, v2) = points
            denominator = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
            if abs(denominator) < 1e-9:
                continue
            for y in range(max(0, int(min(y0, y1, y2))), min(size, int(max(y0, y1, y2)) + 1)):
                for x in range(max(0, int(min(x0, x1, x2))), min(size, int(max(x0, x1, x2)) + 1)):
                    wa = ((y1 - y2) * (x - x2) + (x2 - x1) * (y - y2)) / denominator
                    wb = ((y2 - y0) * (x - x2) + (x0 - x2) * (y - y2)) / denominator
                    wc = 1 - wa - wb
                    if wa < -1e-4 or wb < -1e-4 or wc < -1e-4:
                        continue
                    z = wa * points[0][2] + wb * points[1][2] + wc * points[2][2]
                    if z > depth[y][x]:
                        depth[y][x] = z
                        slot_at[y][x] = slot
                        uv_at[y][x] = (wa * u0 + wb * u1 + wc * u2,
                                       wa * v0 + wb * v1 + wc * v2)
    bands = Counter()
    visible = 0
    slot_share = Counter()
    for y in range(size):
        for x in range(size):
            if slot_at[y][x] < 0:
                continue
            slot_share[slot_at[y][x]] += 1
            if slot_at[y][x] != 0:
                continue
            visible += 1
            bands[int((uv_at[y][x][1] % 1.0) * 10) / 10] += 1
    material = pool['materialien'][mesh['st'][0]['s'][0][0]]
    image = texture_image(pool, material['t'])
    samples = []
    for y in range(size):
        for x in range(size):
            if slot_at[y][x] != 0:
                continue
            u, v = uv_at[y][x]
            samples.append(sample(image, u, v, material['r']))
    mean = [round(sum(value[i] for value in samples) / len(samples), 1) for i in range(3)] if samples else None
    return {
        'visiblePixels': visible,
        'slotShare': {str(slot): round(count / max(1, sum(slot_share.values())), 3)
                      for slot, count in sorted(slot_share.items())},
        'vBands': {f'{band:.1f}': round(count / visible, 3)
                   for band, count in sorted(bands.items())},
        'albedoMean': mean,
    }


# --------------------------------------------------------------------------
# client originals and material stage records
# --------------------------------------------------------------------------

def decode_surface(data):
    did, flags, width, height, fmt, size = struct.unpack_from('<6I', data)
    payload = data[24:]
    fourcc = struct.pack('<I', fmt)
    if fourcc in (b'DXT1', b'DXT3', b'DXT5'):
        header = struct.pack('<7I44x2I4s20xI16x', 124, 0x81007, height, width, size,
                             0, 0, 32, 4, fourcc, 0x1000)
        return Image.open(io.BytesIO(b'DDS ' + header + payload)).convert('RGB')
    if fmt == 20:
        return Image.frombytes('RGB', (width, height), payload, 'raw', 'BGR')
    raise ValueError(f'{did:08X}: format {fmt:#x}')


def client_originals(target, textures):
    archive = DatArchive(CLIENT / 'client_highres.dat').open()
    written = {}
    for texture in textures:
        data = archive.read(int(texture, 16))
        if data is None:
            continue
        image = decode_surface(data)
        path = target / f'original-{texture}.png'
        image.save(path)
        written[texture] = {'path': path.name, 'size': list(image.size)}
    return written


def vertex_signature():
    """The input signature of the building shader: six elements, COLOR as float4.

    The 60-byte vertex holds position (12), normal (12), colour (4), UV (8),
    tangent (12) and binormal (12); the shader wants 18 floats, so the 4-byte
    colour is expanded to float4 by the vertex declaration -- in D3D9 that is
    D3DDECLTYPE_D3DCOLOR, i.e. 0xAARRGGBB and bytes B,G,R,A in memory.
    """
    general = DatArchive(CLIENT / 'client_general.dat').open()
    data = general.read(0x2B000700)
    index = data.find(b'ISGN')
    if index < 0:
        return None
    _, count, _ = struct.unpack_from('<3I', data, index + 4)
    names = ['POSITION', 'NORMAL', 'COLOR', 'TEXCOORD', 'TANGENT', 'BINORMAL']
    elements = []
    for n in range(count):
        offset = index + 16 + 24 * n
        name_offset, semantic, system, component, register, _ = struct.unpack_from(
            '<6I', data, offset)
        mask = data[offset + 20]
        elements.append({'name': names[n] if n < len(names) else f'element {n}',
                         'components': bin(mask).count('1'),
                         'componentType': component, 'register': register})
    return {'shader': '2B000700', 'elements': elements}


def pipeline_example():
    """One wall texel through the shipped shader and the gamma-space variant."""
    texture = 194 / 255           # a plaster texel in the atlas
    tint = 145 / 255              # the wall tint mean
    direct = 0.75                 # 0.55 + 0.6 * d with d ~= 0.33
    linear = srgb_to_linear(194)
    shipped = linear_to_srgb(linear * tint * direct + 0.015)
    gamma = 255 * (texture * tint) * direct + 4
    return {'textureSRGB': 194, 'tintByte': 145, 'lightTerm': direct,
            'shippedPixel': round(shipped, 1), 'gammaSpacePixel': round(gamma, 1),
            'note': 'both decode the texture once and encode once; the difference is '
                    'where the 0.57 tint enters'}


def material_stage_records():
    """Material -> stage -> the typed property entries in the client record.

    The 19-byte texture entry is id u16, 0 u16, 0x0BB8 u16, length u16, 0 u16,
    surface group u32, 5 bytes; the constant entry carries the same 10-byte
    header and a float4 payload. 0x0BB8/0x0BC3 name a surface group, i.e. a
    texture; the float4 is named here only by its record position because the
    client does not ship an id-to-name table with it.
    """
    general = DatArchive(CLIENT / 'client_general.dat').open()
    out = {}
    for material in MATERIALS:
        record = general.read(int(material, 16))
        stages = struct.unpack_from('<5I', record)[4]
        data = general.read(stages)
        entries = []
        offset = 8
        for _ in range(struct.unpack_from('<I', data, 4)[0]):
            if offset + 10 > len(data):
                break
            key, _, kind, length, _ = struct.unpack_from('<5H', data, offset)
            payload = data[offset + 10:offset + 10 + length]
            entry = {'key': f'0x{key:04X}', 'kind': f'0x{kind:04X}', 'length': length}
            if kind == 0x0BB8 and length == 4:
                entry['surfaceGroup'] = f'{struct.unpack_from("<I", payload)[0]:08X}'
            elif kind == 0x07D0 and length == 16:
                entry['float4'] = [round(value, 5) for value in struct.unpack('<4f', payload)]
            entries.append(entry)
            offset += 10 + length + 5
        out[material] = {'stage': f'{stages:08X}', 'records': entries}
    return out


# --------------------------------------------------------------------------
# colour maths
# --------------------------------------------------------------------------

def srgb_to_linear(value):
    value /= 255.0
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def linear_to_srgb(value):
    value = min(1.0, max(0.0, value))
    return 255.0 * (value * 12.92 if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055)


def lab(rgb):
    red, green, blue = (srgb_to_linear(channel) for channel in rgb)
    x = (0.4124 * red + 0.3576 * green + 0.1805 * blue) / 0.95047
    y = 0.2126 * red + 0.7152 * green + 0.0722 * blue
    z = (0.0193 * red + 0.1192 * green + 0.9505 * blue) / 1.08883

    def f(value):
        return value ** (1 / 3) if value > 0.008856 else 7.787 * value + 16 / 116

    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def delta_e(rgb_a, rgb_b):
    la, aa, ba = lab(rgb_a)
    lb, ab, bb = lab(rgb_b)
    return round(math.hypot(la - lb, aa - ab, ba - bb), 1)


def mean_box(image, x, y, radius=6):
    values = [image.getpixel((x + dx, y + dy))
              for dx in range(-radius, radius + 1)
              for dy in range(-radius, radius + 1)]
    count = len(values)
    return [sum(value[i] for value in values) / count for i in range(3)]


# --------------------------------------------------------------------------
# panels
# --------------------------------------------------------------------------

def label(draw, x, y, text, fill='black'):
    draw.text((x + 4, y + 3), text, fill=fill)


def radar_point(house, target=BREE):
    meta = json.loads((target / 'meta.json').read_text(encoding='utf-8'))
    frame = meta['frame']
    radar = Image.open(target / 'terrain.webp').convert('RGB')
    width, height = radar.size
    x = (house['x'] - frame['west']) / (frame['east'] - frame['west']) * width
    y = (frame['north'] - house['z']) / (frame['north'] - frame['south']) * height
    return int(x), int(y)


def house_panels(target, pool, houses, render_path, radar, tint_path, notint_path,
                 source_path):
    render = Image.open(render_path).convert('RGB') if render_path.exists() else None
    tinted = Image.open(tint_path).convert('RGB') if tint_path.exists() else render
    before = Image.open(target / 'vorher-draufsicht.png').convert('RGB') \
        if (target / 'vorher-draufsicht.png').exists() else tinted
    plain = Image.open(notint_path).convert('RGB') if notint_path.exists() else None
    meta = json.loads((BREE / 'meta.json').read_text(encoding='utf-8'))
    frame = meta['frame']
    tile_w, tile_h = radar.size
    projection = json.loads((target / 'houses.json').read_text(encoding='utf-8')) \
        if (target / 'houses.json').exists() else None
    projected = {house['name']: house for house in projection['houses']} if projection else {}

    rows = []
    for house in houses:
        roof = roof_tint(pool, house)
        texture = roof['textureFile'].removesuffix('.webp') if roof else None
        atlas = Image.open(target / f'original-{texture}.png').convert('RGB') \
            if texture and (target / f'original-{texture}.png').exists() else None
        if atlas is None and roof:
            atlas = texture_image(pool, pool['texturen'].index(roof['textureFile']))
        if atlas is None:
            atlas = Image.new('RGB', (220, 160), '#888')
        # The wall atlas is 2:1; its lower part (v 0.6..1.0) is the coursing the
        # visible roof faces sample. Crop that band instead of the whole sheet.
        if texture == '41133969':
            width, height = atlas.size
            atlas = atlas.crop((0, int(height * 0.6), width, height))
        texture_cut = atlas.resize((220, 160), Image.Resampling.NEAREST)

        entry = projected.get(house['mesh'])
        if entry:
            rx, ry = round(entry['sx']), round(entry['sy'])
        else:
            rx, ry = 800, 440
        render_cut = tinted.crop((rx - 22, ry - 16, rx + 22, ry + 16)).resize((220, 160),
                                                                              Image.Resampling.NEAREST)
        px = (house['x'] - frame['west']) / (frame['east'] - frame['west']) * tile_w
        py = (frame['north'] - house['z']) / (frame['north'] - frame['south']) * tile_h
        px, py = int(px), int(py)
        radar_cut = radar.crop((px - 44, py - 32, px + 44, py + 32)).resize((220, 160),
                                                                           Image.Resampling.NEAREST)
        before_cut = before.crop((rx - 22, ry - 16, rx + 22, ry + 16)).resize(
            (220, 160), Image.Resampling.NEAREST)
        plain_cut = plain.crop((rx - 22, ry - 16, rx + 22, ry + 16)).resize(
            (220, 160), Image.Resampling.NEAREST) if plain else None
        render_mean = mean_box(tinted, rx, ry)
        before_mean = mean_box(before, rx, ry)
        radar_mean = mean_box(radar, px, py)
        plain_mean = mean_box(plain, rx, ry) if plain else None
        rows.append({
            'house': house['name'],
            'screen': [rx, ry],
            'roofTint': roof_tint(pool, house),
            'renderBefore': [round(value, 1) for value in before_mean],
            'renderMean': [round(value, 1) for value in render_mean],
            'renderNoTint': [round(value, 1) for value in plain_mean] if plain_mean else None,
            'radarMean': [round(value, 1) for value in radar_mean],
            'deltaEBefore': delta_e(before_mean, radar_mean),
            'deltaE': delta_e(render_mean, radar_mean),
            'rgbDelta': [round(render_mean[i] - radar_mean[i], 1) for i in range(3)],
        })

        sheet = Image.new('RGB', (220 * 4 + 5 * 8, 214), '#e8e4dc')
        draw = ImageDraw.Draw(sheet)
        panels = [(f'Textur {texture}', texture_cut), ('Render vorher', before_cut),
                  ('Render nachher', render_cut), ('Radar, gleiche Stelle', radar_cut)]
        for index, (title, image) in enumerate(panels):
            x = 8 + index * 228
            sheet.paste(image, (x, 8))
            label(draw, x, 172, title, '#111')
        rendered = rows[-1]
        label(draw, 8, 188, f"{rendered['house']}  vorher {rendered['renderBefore']}  "
                            f"nachher {rendered['renderMean']}  Radar {rendered['radarMean']}  "
                            f"ΔE {rendered['deltaEBefore']} → {rendered['deltaE']}", '#111')
        sheet.save(target / f"tafel-{house['name'].split()[0]}.png")

    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ziel', type=Path, default=OUT)
    args = parser.parse_args()
    target = args.ziel.expanduser()
    target.mkdir(parents=True, exist_ok=True)
    pool = read_pool()

    mesh, positions, uvs, colours, triangles = read_mesh(pool, '0600083D')
    slots = triangle_stats(pool, mesh, positions, uvs, colours, triangles)

    houses = []
    for house in HOUSES:
        tint = roof_tint(pool, house)
        houses.append({**house, 'roofTint': tint})

    textures = sorted({row['texture'].removesuffix('.webp') for row in slots}
                      | {house['roofTint']['textureFile'].removesuffix('.webp')
                         for house in houses if house['roofTint']})
    originals = client_originals(target, textures)
    radar = Image.open(BREE / 'terrain.webp').convert('RGB')
    render_rows = house_panels(
        target, pool, HOUSES, target / 'tint-draufsicht.png', radar,
        target / 'tint-draufsicht.png', target / 'notint-draufsicht.png', None)

    # A tint map from the texture and vertex colour alone, for the same mesh.
    tint_effect = {}
    for name, row in (('roof', slots[0]['categories'].get('slope')),
                      ('walls', slots[0]['categories'].get('wall')),
                      ('flat stone', slots[1]['categories'].get('up'))):
        if not row:
            continue
        tint_effect[name] = {
            'tint': row['tint'],
            'linearFactor': [round(channel / 255, 3) for channel in row['tint']],
            'sRGBFactor': [round(linear_to_srgb(channel / 255) / 255, 3) for channel in row['tint']],
        }

    # The same three roof points through every shader variant: a change is only
    # useful if it moves the render towards the painted radar colour.
    variants = {}
    projection = json.loads((target / 'houses.json').read_text(encoding='utf-8')) \
        if (target / 'houses.json').exists() else None
    projected = {entry['name']: entry for entry in projection['houses']} if projection else {}
    for variant in ('vorher', 'tint', 'notint', 'gamma', 'tintlin', 'bgr', 'noamb'):
        path = target / f'{variant}-draufsicht.png'
        if not path.exists():
            continue
        image = Image.open(path).convert('RGB')
        rows = []
        for house in HOUSES:
            entry = projected.get(house['mesh'])
            if not entry:
                continue
            point = (round(entry['sx']), round(entry['sy']))
            render_mean = mean_box(image, *point)
            radar_mean = mean_box(radar, *radar_point(house))
            rows.append({
                'house': house['name'],
                'renderMean': [round(value, 1) for value in render_mean],
                'deltaE': delta_e(render_mean, radar_mean),
            })
        variants[variant] = rows

    report = {
        'format': 1,
        'variants': variants,
        'mesh': '0600083D',
        'slots': slots,
        'visibleRoof': visible_top_uv(pool, '0600083D'),
        'tintEffect': tint_effect,
        'clientOriginals': originals,
        'materialRecords': material_stage_records(),
        'vertexSignature': vertex_signature(),
        'pipelineExample': pipeline_example(),
        'houses': houses,
        'renderRows': render_rows,
        'gamma': {
            'texture': 'TEXTURE_2D_ARRAY SRGB8_ALPHA8 -> linear sample (one decode)',
            'tint': 'RGBA8 normalised (UNSIGNED_BYTE) -> multiplied as linear',
            'output': 'one sRGB encode in the fragment shader',
            'note': 'no double decode; a gamma-space client shader would multiply the '
                    'sRGB values instead and land darker',
        },
        'lighting': {
            'terrain': 'col = c * (0.55 + 0.6 * d) + vec3(0.015, 0.015, 0.02)',
            'objects': 'lit = albedo * (0.55 + 0.6 * d) + vec3(0.015, 0.015, 0.02)',
            'light': [-0.5, 0.72, -0.48],
            'missing': 'no shadow, no ambient occlusion, no baked ground light on objects',
        },
    }
    (target / 'befund.json').write_text(json.dumps(report, indent=1, ensure_ascii=False),
                                        encoding='utf-8')

    for key, row in (('slots', slots),):
        print(key)
        for entry in row:
            print(' ', entry['slot'], entry['texture'], entry['repeat'],
                  {name: value['areaShare'] for name, value in entry['categories'].items()})
    print('tint effect', json.dumps(tint_effect, ensure_ascii=False))
    print('houses')
    for entry in render_rows:
        print(' ', entry['house'], 'render', entry['renderMean'], 'noTint', entry['renderNoTint'],
              'radar', entry['radarMean'], 'dE', entry['deltaE'], 'rgb', entry['rgbDelta'])
    print('written to', target)


if __name__ == '__main__':
    main()
