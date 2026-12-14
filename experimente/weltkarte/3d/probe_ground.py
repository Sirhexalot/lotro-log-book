#!/usr/bin/env python3
"""Print local DAT evidence for the surface of Bree block 119/117."""
from collections import Counter
from contextlib import ExitStack
import io
import math
import re
import struct
from pathlib import Path
from statistics import correlation, mean

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from build_object import CLIENT, DatArchive
from llb.dat.landblock import read_landblock
from llb.dat.heightmap import read_height_map
from llb.dat.properties import (
    PROPERTY_REGISTRY_ID, PropertyDecoder, PropertiesSet, Reader, load_registry,
)
from probe_terrain_surfaces import decode_surface


OUT = Path.home() / '.cache/llb-boden-probe'
BLOCK = 0x7775
PATCH = 0x7575
END_NORMALS = 8 + 9801 * 5
HEIGHT_WORLD_SCALE = 2000 / 65535


def dump(data, start=0, stop=None):
    stop = len(data) if stop is None else min(len(data), stop)
    for offset in range(start, stop, 16):
        row = data[offset:min(offset + 16, stop)]
        text = ''.join(chr(v) if 32 <= v < 127 else '.' for v in row)
        print(f'{offset:05x}  {row.hex(" "):47}  {text}')


class TraceProperties(PropertyDecoder):
    def __init__(self, registry):
        super().__init__(registry)
        self.trace = []
        self.sets = []

    def _read_set(self, reader):
        offset = reader.pos
        result = super()._read_set(reader)
        self.sets.append((offset, reader.pos, result))
        return result

    def _read_property(self, reader, double_id):
        offset = reader.pos
        value = super()._read_property(reader, double_id)
        if value is not None:
            self.trace.append((offset, reader.pos, value))
        return value

    @staticmethod
    def print_trace(rows):
        for start, end, value in sorted(rows, key=lambda row: row[0]):
            raw = value.value
            if isinstance(raw, PropertiesSet):
                raw = list(raw.values)
            elif isinstance(raw, list) and raw and isinstance(raw[0], PropertiesSet):
                raw = [list(item.values) for item in raw]
            print(f'+0x{start:04x}..0x{end:04x} {value.definition.name}: {raw}')


def landscape_layers(data):
    offset = 16 + 2 * 1089 + 1
    for item_size, expected_size in ((1, 1089), (4, 289)):
        count, = struct.unpack_from('<I', data, offset)
        assert count == expected_size
        print(f'+{offset:#06x} array count {count}, stride {item_size}, histogram:',
              Counter(int.from_bytes(data[i:i + item_size], 'little')
                      for i in range(offset + 4, offset + 4 + count * item_size, item_size)).most_common(20))
        offset += 4 + count * item_size
    count, = struct.unpack_from('<I', data, offset)
    print(f'+{offset:#06x} layer count {count}')
    offset += 4
    layers = []
    for i in range(count):
        layers.append((offset, *struct.unpack_from('<IIB4H', data, offset)))
        offset += 17
    used = sum(3 * layer[5] for layer in layers)
    candidates = []
    for count_offset in (offset, offset + 2):
        count, = struct.unpack_from('<H', data, count_offset)
        if count < used or count_offset + 2 + count * 2 > len(data):
            continue
        indices = struct.unpack_from(f'<{used}H', data, count_offset + 2)
        if all(start + 3 * faces <= used and
               (min(indices[start:start + 3 * faces]), max(indices[start:start + 3 * faces]))
               == (low, low + span - 1) for _, _, _, _, start, faces, low, span in layers if faces):
            candidates.append((count_offset, count, indices))
    assert len(candidates) == 1, (offset, used, len(candidates))
    count_offset, count, indices = candidates[0]
    if offset < count_offset:
        print(f'+{offset:#06x} pre-index field {struct.unpack_from("<H", data, offset)[0]}')
    print(f'+{count_offset:#06x} count {count} uint16 vertex indices, {used} referenced by the layers')
    result = []
    consumed = 0
    for offset, mid, mask, flags, start, faces, low, high in layers:
        texture_faces = indices[start:start + 3 * faces]
        assert not faces or start == consumed, (mid, start, faces, consumed)
        consumed += 3 * faces
        actual = (min(texture_faces), max(texture_faces)) if texture_faces else None
        assert actual is None or actual == (low, low + high - 1)
        print(f'+{offset:#06x}: type={mid} mask={mask:08X} flags={flags} indexStart={start} '
              f'triangles={faces} range={low}/{high} actual={actual} first={texture_faces[:6]}')
        result.append((mid, mask, texture_faces))
    assert consumed == len(indices)
    return result


def materials(data):
    did, count = struct.unpack_from('<II', data)
    print(f'{did:08X} {len(data)} bytes; +0x04 count={count}')
    result = {}
    offset = 8
    for _ in range(count):
        mid, size = struct.unpack_from('<IB', data, offset)
        end = offset + 5 + size
        name = data[offset + 5:end].decode('ascii')
        depth, diffuse, u, v, rotation = struct.unpack_from('<IIfff', data, end)
        n_u, u_offset, n_v, v_offset, axis = struct.unpack_from('<IfIfI', data, end + 20)
        limit = end + 90
        result[mid] = (name, offset, end, depth, diffuse, u, v, rotation, axis,
                       (n_u, u_offset, n_v, v_offset), data[end:limit])
        offset = limit
    assert offset == len(data), (offset, len(data))
    assert len(result) == count
    return result


def images(archives, layers, catalogue):
    source_names = ('surface', 'highres', 'surface_aux_1', 'surface_aux_2',
                    'highres_aux_1', 'highres_aux_2', 'highres_aux_3')

    def fetch(did):
        for name in source_names:
            if data := archives[name].read(did):
                return name, data
        return None, None

    _, radar_data = fetch(0x410EA6E0)
    radar = Image.open(io.BytesIO(radar_data[24:])).convert('RGB')
    radar.save(OUT / 'radar-117_119.png')
    print('Radar: 410EA6E0 payload at +0x18', len(radar_data), radar.size)

    masks = {}
    textures = {}
    for mid, mask, indices in layers:
        name, offset, fields, depth, diffuse, u, v, rotation, axis, uv_offset, raw = catalogue[mid]
        general = archives['general']
        print(f'19000000 +{offset:#07x} {mid} {name}: +{fields:#07x} depth={depth} '
              f'+{fields+4:#07x} diffuse={diffuse:08X} +{fields+8:#07x} U={u:.6g} V={v:.6g} '
              f'rot={rotation:.6g} +{fields+20:#07x} offsets={uv_offset} '
              f'+{fields+36:#07x} axis={axis}; {raw.hex(" ")}')
        if diffuse and (chain := general.read(diffuse)):
            _, kind, count = struct.unpack_from('<IBI', chain)
            if kind == 2:
                mip_ids = struct.unpack_from(f'<{count}I', chain, 9)
                print(f'  {diffuse:08X} len={len(chain)} +0x09', [f'{mip:08X}' for mip in mip_ids])
                for mip in mip_ids:
                    archive, data = fetch(mip)
                    if data is None:
                        continue
                    try:
                        image, (_, _, width, height, fmt, size) = decode_surface(data)
                    except ValueError as exc:
                        print(' ', exc)
                        continue
                    print(f'  {mip:08X} {archive} record={len(data)} payload={size} '
                          f'format={fmt:#x} {width}x{height} +0x18')
                    print(f'  UV probe assumption: {width*u:.3f}/{height*v:.3f} '
                          f'texels per projected client unit, {160*u:.3f}/{160*v:.3f} repeats per 160 units')
                    image.save(OUT / f'{mid:03d}-{name}.png')
                    textures[mid] = image
                    break
        if mask:
            archive, data = fetch(mask)
            if not data:
                print(f'  mask {mask:08X} absent')
                continue
            _, _, width, height, fmt, size = struct.unpack_from('<6I', data)
            if fmt != 28:
                print(f'  mask {mask:08X} unexpected format {fmt}')
                continue
            assert len(data) == 24 + size == 24 + width * height
            image = Image.frombytes('L', (width, height), data[24:])
            image.save(OUT / f'{mid:03d}-mask-{mask:08X}.png')
            hist = image.histogram()
            print(f'  mask {mask:08X} {archive} record={len(data)} +0x18 {image.size} fmt={fmt} '
                  f'zero={hist[0]} full={hist[255]} intermediate={sum(hist[1:255])}')
            masks[mid] = image
    return radar, masks, textures


def triangles(indices, size):
    coverage = Image.new('L', (size * 8, size * 8))
    draw = ImageDraw.Draw(coverage)
    for tri in zip(indices[::3], indices[1::3], indices[2::3]):
        draw.polygon([tuple(round(q * size * 8 / 32) for q in divmod(vertex, 33))
                      for vertex in tri], fill=255)
    return coverage.resize((size, size), Image.Resampling.BOX)


ORIENTATIONS = {
    'identity': None,
    **{mode.name: mode for mode in Image.Transpose},
}


def oriented(image, mode):
    return image if mode is None else image.transpose(mode)


def render(layers, catalogue, fields, heights, match):
    """Source-over probe; UV phase/projection remain hypotheses."""
    radar, masks, textures = fields
    size = radar.width
    preview = Image.new('RGB', radar.size)
    coverage = Image.new('L', radar.size)
    for mid, mask, indices in layers:
        if not indices:
            continue
        _, _, _, _, _, u, v, rotation, axis, uv_offset, _ = catalogue[mid]
        triangle_area = triangles(indices, size)
        if mask:
            alpha = oriented(masks[mid], match).resize(radar.size, Image.Resampling.BILINEAR)
            alpha = ImageChops.multiply(alpha, triangle_area)
        else:
            alpha = triangle_area
        texture = textures[mid].convert('RGB')
        w, h = texture.size
        source = texture.load()
        angle = math.radians(rotation)
        cos, sin = math.cos(angle), math.sin(angle)
        layer_image = Image.new('RGB', radar.size)
        pixels = []
        for row in range(size):
            east = (row + 0.5) * 160 / size
            for col in range(size):
                north = (col + 0.5) * 160 / size
                z = heights.height(east, north) * 32768 * HEIGHT_WORLD_SCALE
                s, t = {1: (east, z), 2: (north, z), 3: (east, north)}[axis]
                a = (s * cos - t * sin) * u + uv_offset[1]
                b = (s * sin + t * cos) * v + uv_offset[3]
                pixels.append(source[int(a % 1 * w), int(b % 1 * h)])
        layer_image.putdata(pixels)
        preview.paste(layer_image, mask=alpha)
        coverage = ImageChops.screen(coverage, alpha)
    return preview, coverage


def compare_ground(layers, catalogue, fields, heights):
    radar, masks, textures = fields
    scores = Counter()
    for mid, _, indices in layers:
        if mid not in masks or not indices:
            continue
        mask = masks[mid]
        shape = triangles(indices, mask.width)
        shape_pixels = list(shape.getdata())
        values = {}
        for key, mode in ORIENTATIONS.items():
            opacities = list(oriented(mask, mode).getdata())
            outside = sum(a * (255-b) for a, b in zip(opacities, shape_pixels)) / (255 * sum(opacities))
            values[key] = outside
            scores[key] += outside
        print(f'{mid} mask alpha outside its indexed triangles:',
              ' '.join(f'{key}={value:.3f}' for key, value in values.items()))
        if mid in textures:
            print(f'{mid} diffuse alpha range', textures[mid].getextrema()[-1])
    mask_key = min(scores, key=scores.get)
    print('Mask orientation by total outside fraction:', mask_key, dict(scores))
    preview, coverage = render(layers, catalogue, fields, heights, ORIENTATIONS[mask_key])
    print('Composite alpha extrema', coverage.getextrema())
    gray = radar.convert('L')
    candidates = []
    for key, mode in ORIENTATIONS.items():
        ground = oriented(preview, mode)
        diff = ImageChops.difference(ground, radar)
        mae = mean(channel for rgb in diff.getdata() for channel in rgb)
        r = correlation(gray.getdata(), ground.convert('L').getdata())
        candidates.append((r, mae, key))
        print(f'Radar vs. reconstruction {key}: gray r={r:.4f}, RGB MAE={mae:.3f}/255')
    _, _, key = max(candidates)
    ground = oriented(preview, ORIENTATIONS[key])
    ground.save(OUT / 'ground-117_119.png')
    for radius in (2, 6):
        smoothed = [image.convert('L').filter(ImageFilter.GaussianBlur(radius))
                    for image in (radar, ground)]
        print(f'Low-pass grayscale r ({radius}px Gaussian):',
              f'{correlation(*(image.getdata() for image in smoothed)):.4f}')
    sheet = Image.new('RGB', (600, 220), '#ddd')
    def north_up_mask(mid):
        return oriented(oriented(masks[mid], ORIENTATIONS[mask_key]).resize(radar.size),
                        ORIENTATIONS[key])

    road = ImageChops.lighter(*(north_up_mask(mid) for mid in (10, 674)))
    for col, image, label in ((0, radar, 'Radar'), (200, ground, 'Diffuse + alpha probe'),
                              (400, road, 'Road masks')):
        sheet.paste(image, (col, 0))
        ImageDraw.Draw(sheet).text((col + 5, 202), label, fill='black')
    sheet.save(OUT / 'comparison-117_119.png')
    road.save(OUT / 'road-117_119.png')
    rock = ImageChops.lighter(ImageChops.lighter(north_up_mask(676), north_up_mask(677)),
                             north_up_mask(678))
    rock.save(OUT / 'rock-117_119.png')
    for x, y in ((110, 67), (150, 73), (180, 77), (141, 135), (152, 165), (115, 77),
                 (180, 22), (190, 48)):
        print(f'North-up pixel {x},{y}: road alpha={road.getpixel((x, y))} '
              f'rock alpha={rock.getpixel((x, y))} '
              f'radar={radar.getpixel((x, y))} ground={ground.getpixel((x, y))}')
    print('North-up rock alpha >=128 bounds:', rock.point(lambda v: 255 if v >= 128 else 0).getbbox())


def height_edges(cell):
    def values(x, y):
        did = 0x80010000 | x << 8 | y
        return read_height_map(cell.read(did), did).values

    def edges(grid):
        return grid[:33], grid[-33:], grid[::33], grid[32::33]

    center = edges(values(119, 117))
    for x, y in ((118, 117), (120, 117), (119, 116), (119, 118)):
        other = edges(values(x, y))
        best = max((sum(a == b for a, b in zip(edge, edge2)), i, j)
                   for i, edge in enumerate(center) for j, edge2 in enumerate(other))
        print(f'Height seam 119/117 vs {x}/{y}, matches/sourceEdge/otherEdge:', best)


def region_link(general):
    for did, offsets in ((0x28000000, (0x94, 0x1d1)),
                         (0x28000008, (0x0d, 0x56)),
                         (0x0f000000, (0, 0x6e))):
        data = general.read(did)
        print(f'general {did:08X} len={len(data)}')
        for offset in offsets:
            dump(data, offset, offset + 24)
    assert struct.unpack_from('<I', general.read(0x0f000000), 0x6e)[0] == 0x19000000


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        names = ('cell_1', 'map_1', 'general', 'gamelogic', 'surface', 'highres',
                 'surface_aux_1', 'surface_aux_2', 'highres_aux_1', 'highres_aux_2', 'highres_aux_3')
        archives = {name: stack.enter_context(DatArchive(
            CLIENT / f'client_{name}.{"datx" if "_aux_" in name else "dat"}')) for name in names}
        for name, archive in archives.items():
            groups = Counter(did >> 16 for did in archive.index())
            print(name, len(archive.index()), 'families:',
                  ' '.join(f'{key:04x}={count}' for key, count in sorted(groups.items())
                           if name in ('cell_1', 'map_1') or (key >> 8) in (0x28, 0x34, 0x80)))
        for name in ('cell_1', 'map_1'):
            archive = archives[name]
            for did in sorted(archive.index()):
                if did & 0xFFFF not in (BLOCK, PATCH):
                    continue
                data = archive.read(did)
                print(f'{name} {did:08x}, {len(data)} bytes:', data[:32].hex(' '))
                (OUT / f'{name}-{did:08x}.bin').write_bytes(data)
        general = archives['general']
        region_link(general)
        map_record = archives['map_1'].read(0x80117775)
        map_neighbor = archives['map_1'].read(0x80117575)
        print('map_1 offsets different from block 117/117:',
              [(f'{i:#x}', a, b) for i, (a, b) in enumerate(zip(map_record, map_neighbor)) if a != b])
        dump(map_record)
        paths = {name: archives[name].read(PROPERTY_REGISTRY_ID) for name in ('general', 'gamelogic')}
        for name, data in paths.items():
            print(name, f'registry {len(data)} bytes' if data else 'no registry')
        registry = load_registry(next(data for data in paths.values() if data))
        for d in registry.definitions.values():
            if re.search(r'terrain|land.?surface|splat|landscape|material', d.name, re.I):
                print(f'{d.id:#x} type={d.type} {d.name}')
        decoder = TraceProperties(registry)
        cell = archives['cell_1']
        height_edges(cell)
        for did in (0x80417775, 0x80017775, 0x80517575, 0x80217775):
            data = cell.read(did)
            if data is None:
                continue
            print(f'\n{did:08x} len={len(data)}')
            if did >> 16 == 0x8051:
                dump(data, END_NORMALS, END_NORMALS + 700)
                print('8051 tail Surface fields:',
                      [(f'{i:#06x}', f'{struct.unpack_from("<I", data, i)[0]:08X}')
                       for i in range(END_NORMALS + 5, END_NORMALS + 5 + 9 * 66, 66)])
                height_values = read_height_map(cell.read(0x80017775), 0x80017775).values
                bounds_offset = END_NORMALS + 2 * 66 + 12
                bounds = struct.unpack_from('<6f', data, bounds_offset)
                expected_z = tuple(value * HEIGHT_WORLD_SCALE
                                   for value in (min(height_values), max(height_values)))
                assert max(abs(a - b) for a, b in zip(bounds[2::3], expected_z)) < 0.00005
                print(f'80517575 +{bounds_offset:#06x} bounds 119/117:', bounds,
                      'height min/max * 2000 / 65535:', expected_z)
                continue
            if did >> 16 == 0x8001:
                layers = landscape_layers(data)
                legacy_start = 20 + 1089 * 2
                legacy = [(offset, val) for offset in range(legacy_start, legacy_start + 6000, 4)
                          if 0x41000000 <= (val := struct.unpack_from('<I', data, offset)[0]) <= 0x41ffffff][:12]
                print('Legacy --licht scan candidates:', [(f'{i:#06x}', f'{val:08X}') for i, val in legacy])
                catalogue = materials(general.read(0x19000000))
                assert [catalogue[layer[0]][3] for layer in layers] == sorted(
                    catalogue[layer[0]][3] for layer in layers)
                fields = images(archives, layers, catalogue)
                compare_ground(layers, catalogue, fields, read_height_map(data, did))
                continue
            decoder.trace.clear()
            decoder.sets.clear()
            block = None
            try:
                if did >> 16 == 0x8021:
                    block = read_landblock(data, decoder)
                    print('cell positions', len(block.cell_positions), 'entities', len(block.entities),
                          'links', len(block.links), 'block properties', list(block.properties.values))
                    for start, end, properties in decoder.sets:
                        if properties is block.properties:
                            print(f'Block property set +{start:#07x}..{end:#07x}:', data[start:end].hex(' '))
                else:
                    decoder.decode(data)
            except ValueError as exc:
                print('Not a property set:', exc)
                dump(data, 0, 256)
            rows = decoder.trace
            if block is not None:
                rows = [row for row in rows if row[2].definition.name in block.properties or
                        re.search(r'terrain|land.?surface|splat|landscape|material', row[2].definition.name, re.I)]
            decoder.print_trace(rows)


if __name__ == '__main__':
    main()
