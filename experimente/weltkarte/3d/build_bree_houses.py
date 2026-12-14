#!/usr/bin/env python3
"""Export placed and textured Bree houses for the local world atlas."""
from __future__ import annotations

import argparse
import io
import json
import math
import re
import struct
from contextlib import ExitStack
from pathlib import Path

from PIL import Image

from build_object import CLIENT, DatArchive
from build_welt import BLOCK, HEIGHT_DIVISOR, HEIGHT_OFFSET, ORIGIN, SAMPLE, ZIEL
from llb.dat.landblock import read_landblock
from llb.dat.properties import PROPERTY_REGISTRY_ID, PropertyDecoder, load_registry


STRIDES = {0x30000152: 60, 0x30000112: 56, 0x112: 32}
REGION = 1
# Terrain keeps the atlas's normalised vertical ratio; buildings get their own
# ratio so that they are no longer squashed to half height.
TERRAIN_VERTICAL = 0.0025
BUILDING_VERTICAL = 0.005
TEXTURE_MAX = 512
# Fixed placements and their expected mesh IDs (not a scan for name matches).
HOUSES = (
    (119, 117, 0x0117775000000005, 0x0600083D),
    (119, 118, 0x0117776000000286, 0x06000737),
    (119, 117, 0x0117775000000006, 0x0600083D),
    (119, 117, 0x0117775000000012, 0x0600083A),
    (119, 117, 0x0117775000000014, 0x06001557),
    (119, 117, 0x0117775000000352, 0x0600083D),
    (119, 118, 0x01177760000000F4, 0x060015A4),
    (119, 118, 0x0117776000000270, 0x06000737),
    (119, 118, 0x0117776000000362, 0x06000F97),
    (119, 118, 0x011777600000008E, 0x06000737),
)


def mesh_slots(data: bytes):
    def uint(offset):
        return struct.unpack_from('<I', data, offset)[0]

    count = uint(8)
    if not 1 <= count <= 64 or uint(12 + 4 * count) != count:
        raise ValueError('Invalid material slot count')
    materials = struct.unpack_from(f'<{count}I', data, 12)
    offset = 16 + 4 * count
    vertices = []
    for _ in range(count):
        stage, size = struct.unpack_from('<2I', data, offset)
        stride = STRIDES.get(stage)
        start = offset + 8
        if not stride or not 0 < size <= 65536 or start + size * stride + 28 > len(data):
            raise ValueError(f'Unsupported vertex block at {offset:#x}')
        points = []
        uvs = []
        colours = []
        for i in range(size):
            base = start + i * stride
            points.append(struct.unpack_from('<3f', data, base))
            if stride == 60:
                # Floats 7/8 are the UV pair, bytes 24..27 an RGBA8 vertex colour.
                uvs.append(struct.unpack_from('<2f', data, base + 28))
                colours.append(struct.unpack_from('<4B', data, base + 24))
            else:
                uvs.append(struct.unpack_from('<2f', data, base + 24))
                colours.append((255, 255, 255, 255))
        offset = start + size * stride
        bounds = struct.unpack_from('<6f', data, offset)
        if list(bounds) != [extreme(axis) for extreme in (min, max) for axis in zip(*points)]:
            raise ValueError(f'Vertex bounds disagree at {offset:#x}')
        vertices.append((points, uvs, colours, bounds))
        offset += 28
    if uint(offset) != count:
        raise ValueError('Vertex and index slot counts differ')
    offset += 4
    indices = []
    for points, _, _, _ in vertices:
        size = uint(offset)
        offset += 4
        if size < 3 or size % 3 or offset + size * 2 > len(data):
            raise ValueError('Invalid triangle count')
        faces = struct.unpack_from(f'<{size}H', data, offset)
        if max(faces) >= len(points):
            raise ValueError('Triangle index outside its vertex block')
        indices.append(faces)
        offset += size * 2
    return materials, vertices, indices, offset


def draw_group(data, offset, count, kinds=(1,)):
    kind, size = struct.unpack_from('<2I', data, offset)
    if kind not in kinds or not 0 < size <= count:
        raise ValueError('Unsupported draw group')
    entries = []
    for offset in range(offset + 8, offset + 8 + 13 * size, 13):
        tag, material, vertex, index = struct.unpack_from('<B3I', data, offset)
        if tag != 4 or max(material, vertex, index) >= count:
            raise ValueError('Unsupported draw group entry')
        entries.append((material, vertex, index))
    return entries


def decode_mesh(data: bytes) -> list:
    materials, vertices, indices, offset = mesh_slots(data)
    # The first draw group is the near view.
    if not struct.unpack_from('<I', data, offset)[0]:
        raise ValueError('Unsupported first draw group')
    selected = []
    for material, vertex, index in draw_group(data, offset + 4, len(materials)):
        points, uvs, colours, bounds = vertices[vertex]
        if max(indices[index]) >= len(points):
            raise ValueError('Draw group index outside its vertex block')
        selected.append((points, indices[index], bounds, uvs, colours, materials[material]))
    return selected


def linked_mesh(gamelogic, general, physics):
    seen = set()
    while physics >> 24 == 0x47 and physics not in seen:
        seen.add(physics)
        entity = gamelogic.read(physics)
        if not entity or len(entity) < 16:
            raise ValueError('Missing entity definition')
        setup_id = struct.unpack_from('<I', entity, 12)[0]
        if setup_id >> 24 != 0x47:
            break
        # A derived entity can inherit its visual setup from another 0x47 DID.
        physics = setup_id
    else:
        raise ValueError('Missing entity definition or cyclic inheritance')
    setup = general.read(setup_id) if setup_id >> 24 == 0x1F else None
    if not setup or len(setup) != 26:
        raise ValueError('Unsupported setup record')
    rig_id = struct.unpack_from('<I', setup, 22)[0]
    rig = general.read(rig_id) if rig_id >> 24 == 4 else None
    if not rig or len(rig) < 13 or b'hkBaseObject\0' not in rig:
        raise ValueError('Unsupported rig record')
    mesh = struct.unpack_from('<I', rig, len(rig) - 4)[0]
    if mesh >> 24 != 6:
        raise ValueError(f'Invalid mesh reference: {mesh:08X}')
    return mesh


def placement_rotation(landblock, entity, *, yaw_only=True):
    # read_landblock verifies the entity and its flags; it discards the four
    # quaternion floats. Find the IID as uint64 and check the following fields
    # against the decoded entity before reading its quaternion.
    iid = struct.pack('<Q', entity.iid)
    matches = []
    for match in re.finditer(re.escape(iid), landblock):
        if match.end() + 32 > len(landblock):
            continue
        physics, east, north, up, *rotation = struct.unpack_from('<I7f', landblock, match.end())
        if physics == entity.physics and (east, north, up) == entity.position:
            matches.append(rotation)
    if len(matches) != 1:
        raise ValueError(f'Placement record not unique for {entity.name}')
    w, x, y, z = matches[0]
    if not math.isclose(math.hypot(w, x, y, z), 1, abs_tol=1e-5):
        raise ValueError(f'Invalid quaternion for {entity.name}')
    if yaw_only and (abs(x) > 1e-5 or abs(y) > 1e-5):
        raise ValueError(f'Unexpected non-yaw rotation for {entity.name}')
    return w, x, y, z


class TerrainHeights:
    """The atlas's height grid, sampled exactly like the viewer does."""

    def __init__(self, cells):
        self.cells = cells
        self.grids = {}

    def grid(self, bx, by):
        key = bx, by
        if key not in self.grids:
            raw = self.cells.read(0x80000000 + (REGION << 16) + (bx << 8) + by)
            if not raw or len(raw) < 16 + 1089 * 2:
                self.grids[key] = None
            else:
                # The client stores the 33x33 grid column-major; the viewer
                # transposes it into j * 33 + i (i east, j north).
                self.grids[key] = [struct.unpack_from('<H', raw, 16 + 2 * (i * 33 + j))[0]
                                   for j in range(33) for i in range(33)]
        return self.grids[key]

    def height(self, x, z):
        bx = math.floor((x - ORIGIN[0]) / BLOCK)
        by = math.floor((z - ORIGIN[1]) / BLOCK)
        own = self.grid(bx, by)
        if not own:
            return None
        u = min(max((x - (ORIGIN[0] + bx * BLOCK)) / SAMPLE, 0), 32)
        v = min(max((z - (ORIGIN[1] + by * BLOCK)) / SAMPLE, 0), 32)
        i, j = min(int(u), 31), min(int(v), 31)
        dx, dz = u - i, v - j
        k = j * 33 + i
        a, b, c, d = own[k], own[k + 1], own[k + 33], own[k + 34]
        raw = (a + (b - a) * dx + (c - a) * dz) if dx + dz <= 1 \
            else (d + (c - d) * (1 - dx) + (b - d) * (1 - dz))
        return (raw / HEIGHT_DIVISOR + HEIGHT_OFFSET) * TERRAIN_VERTICAL


def geometry(parts, block, position, yaw, scale):
    bx, by = block
    east, north, up = position
    cs, sn = math.cos(yaw), math.sin(yaw)
    base = up * TERRAIN_VERTICAL
    points = []
    faces = []
    uvs = []
    colours = []
    slots = []
    low = [math.inf] * 3
    high = [-math.inf] * 3
    for vertices, indices, bounds, slot_uvs, slot_colours, material in parts:
        for low_i, high_i in ((0, 3), (1, 4), (2, 5)):
            low[low_i] = min(low[low_i], bounds[low_i])
            high[low_i] = max(high[low_i], bounds[high_i])
        offset = len(points) // 3
        face_offset = len(faces) // 3
        for x, y, z in vertices:
            x, y = x * scale.x, y * scale.y
            points.extend((round(ORIGIN[0] + bx * BLOCK + (east + cs * x - sn * y) / 200, 6),
                           round(base + z * scale.z * BUILDING_VERTICAL, 6),
                           round(ORIGIN[1] + by * BLOCK + (north + sn * x + cs * y) / 200, 6)))
        for u, v in slot_uvs:
            uvs.extend((round(u, 6), round(v, 6)))
        for colour in slot_colours:
            colours.extend(colour)
        # Swapping the client's north and up axes reverses winding.
        for i in range(0, len(indices), 3):
            a, b, c = indices[i:i + 3]
            faces.extend((offset + a, offset + c, offset + b))
        slots.append({'material': f'{material:08X}', 'vertices': len(vertices),
                      'vertexStart': offset, 'indexStart': face_offset,
                      'triangles': len(indices) // 3})
    cx, cy = (low[0] + high[0]) / 2 * scale.x, (low[1] + high[1]) / 2 * scale.y
    hx = (high[0] - low[0]) / 2 * scale.x / 200
    hy = (high[1] - low[1]) / 2 * scale.y / 200
    footprint = {
        'mitte': [round(ORIGIN[0] + bx * BLOCK + (east + cs * cx - sn * cy) / 200, 6),
                  round(ORIGIN[1] + by * BLOCK + (north + sn * cx + cs * cy) / 200, 6)],
        'halb': [round(hx, 6), round(hy, 6)],
        'gier': round(yaw, 6),
    }
    bottom = min(points[1::3])
    return points, faces, uvs, colours, slots, footprint, base, bottom, max(points[1::3])


def surface_groups(general, material):
    """Material → stage list → albedo/specular/normal surface groups."""
    record = general.read(material)
    fields = struct.unpack_from('<5I', record)
    stages = fields[4]
    data = general.read(stages)
    count = struct.unpack_from('<I', data, 4)[0]
    groups = []
    for n in range(count):
        base = 8 + 19 * n
        if base + 19 > len(data):
            break
        _, _, _, size, _, did = struct.unpack_from('<HHHHHI', data, base)
        # Later entries are stage constants, not surface groups.
        if 0x40000000 <= did <= 0x400FFFFF and general.read(did) is not None:
            groups.append({'did': did, 'size': size})
    if groups:
        return stages, groups
    # Some vegetation materials put a constants-only stage before the albedo
    # stage. Match the albedo property and validate its referenced surface.
    for offset in range(20, min(len(record) - 3, 16 + 4 * fields[3]), 4):
        stage = struct.unpack_from('<I', record, offset)[0]
        data = general.read(stage) if stage >> 24 == 0x30 else None
        if not data:
            continue
        for match in re.finditer(rb'\xb8\x0b\x00\x00\xb8\x0b\x04\x00\x00\x00', data):
            if match.end() + 4 <= len(data):
                did = struct.unpack_from('<I', data, match.end())[0]
                if did >> 24 == 0x40 and general.read(did) is not None:
                    return stage, [{'did': did, 'size': 4}]
    return stages, groups


def decode_surface(data):
    did, flags, width, height, fmt, size = struct.unpack_from('<6I', data)
    payload = data[24:]
    if len(payload) != size:
        raise ValueError(f'{did:08X}: {len(payload)} payload != {size}')
    fourcc = struct.pack('<I', fmt)
    if fourcc in (b'DXT1', b'DXT3', b'DXT5'):
        header = struct.pack('<7I44x2I4s20xI16x', 124, 0x81007, height, width, size, 0, 0, 32, 4,
                             fourcc, 0x1000)
        image = Image.open(io.BytesIO(b'DDS ' + header + payload)).convert('RGBA')
    elif fmt == 20:
        image = Image.frombytes('RGB', (width, height), payload, 'raw', 'BGR').convert('RGBA')
    elif fmt == 21:
        image = Image.frombytes('RGBA', (width, height), payload, 'raw', 'BGRA')
    else:
        raise ValueError(f'{did:08X}: unsupported {fmt:#x}')
    return image, {'width': width, 'height': height, 'format': fourcc.decode('latin1'),
                   'bytes': size}


def prepare_textures(general, textures, materials, target, *, alpha=False):
    """Write the albedo map of every house material as WebP plus a manifest."""
    target.mkdir(parents=True, exist_ok=True)
    manifest = {'herkunft': 'client_highres.dat / client_surface.dat', 'uv': 'repeat',
                'maxKante': TEXTURE_MAX, 'materialien': {}}
    for material in sorted(materials):
        stages, groups = surface_groups(general, material)
        entry = {'stages': f'{stages:08X}', 'albedo': None, 'weitere': []}
        for number, group in enumerate(groups):
            group_data = general.read(group['did'])
            _, _, count = struct.unpack_from('<IBI', group_data)
            refs = struct.unpack_from(f'<{count}I', group_data, 9)
            archive, data = None, None
            for candidate in textures:
                data = candidate.read(refs[0])
                if data is not None:
                    archive = candidate.path.name
                    break
            if data is None:
                entry['weitere'].append({'gruppe': f"{group['did']:08X}", 'fehlt': True})
                continue
            image, info = decode_surface(data)
            record = {'gruppe': f"{group['did']:08X}", 'textur': f'{refs[0]:08X}',
                      'herkunft': archive, 'original': [info['width'], info['height']],
                      'format': info['format'], 'bytes': info['bytes'], 'mapebenen': count}
            if number == 0:
                if alpha:
                    histogram = image.getchannel('A').histogram()
                    pixels = image.width * image.height
                    record['alphaBelow255'] = sum(histogram[:255]) / pixels
                    record['alphaBelow128'] = sum(histogram[:128]) / pixels
                scale = min(1.0, TEXTURE_MAX / max(image.width, image.height))
                if scale < 1.0:
                    image = image.resize((max(1, round(image.width * scale)),
                                          max(1, round(image.height * scale))),
                                         Image.Resampling.LANCZOS)
                path = target / f"{refs[0]:08X}.webp"
                (image if alpha else image.convert('RGB')).save(path, 'WEBP', quality=82, method=4)
                record['datei'] = path.name
                record['export'] = [image.width, image.height]
                record['dateiBytes'] = path.stat().st_size
                entry['albedo'] = record
            else:
                entry['weitere'].append(record)
        manifest['materialien'][f'{material:08X}'] = entry
    (target / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=1),
                                          encoding='utf-8')
    return manifest


def terrace(terrain, footprint, base):
    """Highest terrain above the house base inside the rotated footprint."""
    (cx, cz), (hx, hy), yaw = footprint['mitte'], footprint['halb'], footprint['gier']
    ax, az = math.cos(yaw), math.sin(yaw)      # local x (east side)
    bx_, bz = -math.sin(yaw), math.cos(yaw)    # local y (north side)
    step = 1.0 / 200
    highest = -math.inf
    lowest = math.inf
    nx = max(2, int(math.ceil(hx / step)))
    ny = max(2, int(math.ceil(hy / step)))
    for iy in range(ny + 1):
        v = -hy + 2 * hy * iy / ny
        for ix in range(nx + 1):
            u = -hx + 2 * hx * ix / nx
            x, z = cx + ax * u + bx_ * v, cz + az * u + bz * v
            height = terrain.height(x, z)
            if height is None:
                continue
            highest = max(highest, height)
            lowest = min(lowest, height)
    return highest - base, lowest - base


def export(client, target, textures_target=None):
    result = []
    materials = set()
    landblocks = {}
    models = {}
    with ExitStack() as stack:
        gamelogic, general, cells, meshes = [
            stack.enter_context(DatArchive(client / f'client_{name}.dat'))
            for name in ('gamelogic', 'general', 'cell_1', 'mesh')
        ]
        surface = [stack.enter_context(DatArchive(path)) for path in
                   sorted(Path(client).glob('client_surface*.dat*')) +
                   sorted(Path(client).glob('client_highres*.dat*'))]
        terrain = TerrainHeights(cells)
        decoder = PropertyDecoder(load_registry(gamelogic.read(PROPERTY_REGISTRY_ID)))
        for bx, by, iid, expected_mesh in HOUSES:
            block = bx, by
            if block not in landblocks:
                data = cells.read(0x80200000 + (REGION << 16) + (bx << 8) + by)
                landblocks[block] = data, {e.iid: e for e in read_landblock(data, decoder).entities}
            landblock, entities = landblocks[block]
            entity = entities[iid]
            mesh = linked_mesh(gamelogic, general, entity.physics)
            if mesh != expected_mesh:
                raise ValueError(f'Mesh changed for {entity.name}: {mesh:08X}')

            w, x, y, z = placement_rotation(landblock, entity)
            scale = entity.properties.get('Render_AdjustableScale').value
            if not all(math.isfinite(value) and value > 0 for value in (scale.x, scale.y, scale.z)):
                raise ValueError(f'Invalid scale for {entity.name}')
            if mesh not in models:
                models[mesh] = decode_mesh(meshes.read(mesh))
            parts = models[mesh]
            yaw = 2 * math.atan2(z, w)
            points, faces, uvs, colours, slots, footprint, ground, base, top = geometry(
                parts, (bx, by), entity.position, yaw, scale)
            terrace_depth, terrain_low = terrace(terrain, footprint, base)
            materials.update(int(s['material'], 16) for s in slots)
            result.append({'name': entity.name, 'iid': f'{iid:016X}', 'mesh': f'{mesh:08X}', 'block': [bx, by],
                           'position': list(entity.position), 'rotation': [w, x, y, z],
                           'scale': [scale.x, scale.y, scale.z], 'vertical': BUILDING_VERTICAL,
                           'slots': slots, 'slotAnzahl': len(slots), 'base': round(base, 6),
                           'ground': round(ground, 6), 'roof': round(top, 6),
                           'height': round(top - base, 6),
                           'footprint': footprint,
                           'terrace': round(max(0.0, terrace_depth), 6),
                           'terrainLow': round(terrain_low, 6),
                           'points': points, 'uvs': uvs, 'colours': colours, 'indices': faces})
            print(f'{iid:016X} → {mesh:08X}: {len(faces) // 3} triangles, base {base:.4f}, '
                  f'roof {top - base:.4f}, terrace {max(0.0, terrace_depth):.4f}')
        manifest = prepare_textures(general, surface, materials, textures_target or target / 'haus-tex')
        for entry in result:
            for slot in entry['slots']:
                albedo = manifest['materialien'].get(slot['material'], {}).get('albedo')
                if albedo:
                    slot['texture'] = albedo['datei']
                    slot['textureId'] = albedo['textur']
                    slot['textureSize'] = albedo['export']
                    slot['uv'] = 'repeat'
    target.mkdir(parents=True, exist_ok=True)
    names = []
    for entry in result:
        single = target / f"haus-{entry['iid']}.json"
        write_json(single, entry)
        names.append(single.name)
    write_json(target / f'haus-index-{REGION}.json', names)
    (target / f'haeuser-{REGION}.json').unlink(missing_ok=True)


def write_json(path, value):
    temporary = path.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(value, separators=(',', ':'), allow_nan=False), encoding='utf-8')
    temporary.replace(path)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', type=Path, default=CLIENT)
    parser.add_argument('--ziel', type=Path, default=ZIEL)
    parser.add_argument('--texturen', type=Path)
    args = parser.parse_args()
    export(args.client.expanduser(), args.ziel.expanduser(), args.texturen.expanduser() if args.texturen else None)
