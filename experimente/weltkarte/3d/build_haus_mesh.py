#!/usr/bin/env python3
"""Export and render the two local Bree house meshes, without game materials."""
from __future__ import annotations

import argparse
import json
import math
import re
import struct
from contextlib import ExitStack
from pathlib import Path

from PIL import Image, ImageDraw

from build_bree_houses import STRIDES
from build_object import CLIENT, DatArchive
from llb.dat.landblock import read_landblock
from llb.dat.properties import PROPERTY_REGISTRY_ID, PropertyDecoder, load_registry


TARGET = Path.home() / '.cache' / 'llb-haus-probe'
# The requested second IID ends in 0000 and is absent from the current block.
# The wall-and-roof variant at IID ...0286 resolves to the same requested mesh.
EXAMPLES = ((119, 117, 0x0117775000000005, 0x0600083D),
            (119, 118, 0x0117776000000286, 0x06000737))
GROUP_HEADER = re.compile(rb'[\x01\x02]\0{3}[\x01-\x40]\0{3}\x04')


def decode_groups(data, offset, slots):
    """Find the draw lists in these records; ancillary group payloads are opaque."""
    count, = struct.unpack_from('<I', data, offset)
    start = offset + 4
    groups = []
    next_slot = 0
    for candidate in GROUP_HEADER.finditer(data, start):
        begin = candidate.start()
        kind, entry_count = struct.unpack_from('<II', data, begin)
        end = begin + 8 + 13 * entry_count
        if end > len(data) or next_slot + entry_count > len(slots):
            continue
        entries = list(struct.iter_unpack('<BIII', data[begin + 8:end]))
        expected = list(range(next_slot, next_slot + entry_count))
        # Both specimens use one draw per slot, in order. This removes spurious
        # headers inside a draw list or the large opaque per-group payload.
        if entries != [(4, slot, slot, slot) for slot in expected]:
            continue
        if groups and begin < groups[-1]['entriesEnd']:
            continue
        if not groups and begin != start:
            raise ValueError('First draw group does not start after its count')
        groups.append({'kind': kind, 'offset': begin, 'entriesEnd': end,
                       'draws': [{'tag': tag, 'materialSlot': material,
                                  'vertexSlot': vertex, 'indexSlot': index}
                                 for tag, material, vertex, index in entries]})
        next_slot += entry_count
    if len(groups) != count or next_slot != len(slots):
        raise ValueError('Draw groups do not account for every slot')
    return groups


def decode_mesh(data):
    mesh, flags, count = struct.unpack_from('<3I', data)
    if not 1 <= count <= 64:
        raise ValueError('Unsupported material count')
    materials = struct.unpack_from(f'<{count}I', data, 12)
    offset = 12 + count * 4
    if struct.unpack_from('<I', data, offset)[0] != count:
        raise ValueError('Material/vertex slot counts differ')
    offset += 4
    slots = []
    for material in materials:
        stage, size = struct.unpack_from('<II', data, offset)
        stride = STRIDES.get(stage)
        start = offset + 8
        if stride is None or not 1 <= size <= 65536 or start + size * stride + 28 > len(data):
            raise ValueError(f'Unsupported vertex block at {offset:#x}')
        vertices = [struct.unpack_from('<3f', data, start + i * stride) for i in range(size)]
        offset = start + size * stride
        *bounds, reserved = struct.unpack_from('<6fI', data, offset)
        actual = [extreme(axis) for extreme in (min, max) for axis in zip(*vertices)]
        if bounds != actual:
            raise ValueError(f'Vertex bounds disagree at {offset:#x}')
        slots.append({'material': f'{material:08X}', 'stage': f'{stage:08X}', 'stride': stride,
                      'vertexOffset': start, 'bounds': bounds, 'boundsWord': reserved,
                      'vertices': vertices})
        offset += 28

    if struct.unpack_from('<I', data, offset)[0] != count:
        raise ValueError('Vertex/index slot counts differ')
    offset += 4
    for slot in slots:
        size, = struct.unpack_from('<I', data, offset)
        start = offset + 4
        offset = start + size * 2
        if not size or size % 3 or offset > len(data):
            raise ValueError(f'Invalid index buffer at {start:#x}: {size} indices')
        slot['indexOffset'] = start
        slot['indices'] = struct.unpack_from(f'<{size}H', data, start)
        if max(slot['indices']) >= len(slot['vertices']):
            raise ValueError(f'Index {max(slot["indices"])} outside {len(slot["vertices"])} vertices')
    return {'mesh': f'{mesh:08X}', 'flags': flags, 'recordBytes': len(data), 'slots': slots,
            'groups': decode_groups(data, offset, slots)}


def render(model, target):
    """Draw two opposite oblique views of the first group's triangles."""
    size = 520
    image = Image.new('RGB', (2 * size, size), '#25282e')
    parts = [(model['slots'][entry['vertexSlot']]['vertices'],
              model['slots'][entry['indexSlot']]['indices'])
             for entry in model['groups'][0]['draws']]
    for view, angle in enumerate((math.radians(30), math.radians(210))):
        canvas = Image.new('RGB', (size * 2, size * 2), '#25282e')
        draw = ImageDraw.Draw(canvas)
        triangles = []
        for vertices, indices in parts:
            projected = []
            for x, y, z in vertices:
                horizontal = x * math.cos(angle) - y * math.sin(angle)
                forward = x * math.sin(angle) + y * math.cos(angle)
                projected.append((horizontal, forward * 0.53 - z * 0.85,
                                  forward * 0.85 + z * 0.53))
            for a, b, c in zip(indices[::3], indices[1::3], indices[2::3]):
                polygon = [projected[a], projected[b], projected[c]]
                normal = (
                    (vertices[b][1] - vertices[a][1]) * (vertices[c][2] - vertices[a][2])
                    - (vertices[b][2] - vertices[a][2]) * (vertices[c][1] - vertices[a][1]),
                    (vertices[b][2] - vertices[a][2]) * (vertices[c][0] - vertices[a][0])
                    - (vertices[b][0] - vertices[a][0]) * (vertices[c][2] - vertices[a][2]),
                    (vertices[b][0] - vertices[a][0]) * (vertices[c][1] - vertices[a][1])
                    - (vertices[b][1] - vertices[a][1]) * (vertices[c][0] - vertices[a][0]),
                )
                length = math.hypot(*normal)
                if length:
                    shade = int(95 + 135 * abs(sum(a * b for a, b in zip(normal, (0.32, 0.5, 0.8)))) / length)
                    triangles.append((sum(point[2] for point in polygon), polygon, shade))
        xs, ys, _ = zip(*(point for _, polygon, _ in triangles for point in polygon))
        scale = (canvas.width - 96) / max(max(xs) - min(xs), max(ys) - min(ys))
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        for _, polygon, shade in sorted(triangles, key=lambda triangle: triangle[0]):
            draw.polygon([(canvas.width / 2 + (x - cx) * scale, canvas.height / 2 + (y - cy) * scale)
                          for x, y, _ in polygon], fill=(shade, int(shade * 0.93), int(shade * 0.78)))
        image.paste(canvas.resize((size, size), Image.Resampling.LANCZOS), (view * size, 0))
    image.save(target)


def export(client, target):
    target.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        game, general, cells, meshes = [
            stack.enter_context(DatArchive(client / f'client_{name}.dat'))
            for name in ('gamelogic', 'general', 'cell_1', 'mesh')
        ]
        decoder = PropertyDecoder(load_registry(game.read(PROPERTY_REGISTRY_ID)))
        for x, y, iid, expected_mesh in EXAMPLES:
            landblock = cells.read(0x80210000 + x * 256 + y)
            entities = read_landblock(landblock, decoder).entities
            if expected_mesh == 0x06000737:
                requested = 0x0117776000000000
                print(f'{requested:016X} in {x}/{y}:',
                      sum(entity.iid == requested for entity in entities), 'of', len(entities), 'entities,',
                      landblock.count(struct.pack('<Q', requested)), 'raw matches')
            entity = next(entity for entity in entities if entity.iid == iid)
            setup, = struct.unpack_from('<I', game.read(entity.physics), 12)
            setup_data = general.read(setup)
            if setup >> 24 != 0x1F or not setup_data or len(setup_data) != 26:
                raise ValueError(f'Unsupported setup for {iid:016X}: {setup:08X}')
            rig, = struct.unpack_from('<I', setup_data, 22)
            rig_data = general.read(rig)
            if rig >> 24 != 4 or not rig_data or len(rig_data) != 425 or b'hkBaseObject' not in rig_data:
                raise ValueError(f'Unsupported rig for {iid:016X}: {rig:08X}')
            mesh, = struct.unpack_from('<I', rig_data, len(rig_data) - 4)
            if mesh != expected_mesh:
                raise ValueError(f'Unexpected mesh for {iid:016X}: {mesh:08X}')
            model = decode_mesh(meshes.read(mesh))
            model['entity'] = {'name': entity.name, 'block': [x, y], 'iid': f'{iid:016X}',
                               'physics': f'{entity.physics:08X}', 'setup': f'{setup:08X}',
                               'rig': f'{rig:08X}'}
            (target / f'{mesh:08X}.json').write_text(json.dumps(model, separators=(',', ':')), encoding='utf-8')
            render(model, target / f'{mesh:08X}.png')
            print(model['entity'], 'mesh', model['mesh'], 'bytes', model['recordBytes'])
            for number, slot in enumerate(model['slots']):
                print(number, slot['stage'], slot['stride'], len(slot['vertices']), len(slot['indices']) // 3,
                      max(slot['indices']), [round(value, 3) for value in slot['bounds']])
            for group in model['groups']:
                print(f"group kind {group['kind']} at {group['offset']:#x}:",
                      [(draw['materialSlot'], draw['vertexSlot'], draw['indexSlot']) for draw in group['draws']])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', type=Path, default=CLIENT)
    parser.add_argument('--ziel', type=Path, default=TARGET)
    args = parser.parse_args()
    export(args.client.expanduser(), args.ziel.expanduser())
