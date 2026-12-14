#!/usr/bin/env python3
"""Export Bree vegetation and optionally inventory Eriador exterior structures."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
from functools import cache
from itertools import combinations
import math
from pathlib import Path
import re
import struct

from build_bree_houses import (
    BLOCK, BUILDING_VERTICAL, CLIENT, ORIGIN, TERRAIN_VERTICAL, ZIEL, DatArchive,
    PROPERTY_REGISTRY_ID, PropertyDecoder, load_registry, read_landblock,
    draw_group, linked_mesh, mesh_slots, placement_rotation, prepare_textures, write_json,
)

BREE = {(x, y) for x in range(116, 123) for y in range(115, 122)}
VEGETATION = re.compile(
    r'(?:^|[/_ ])(tree|foliage|bush|plant|hedge|shrub|fern|sapling|grass|'
    r'flowers?|wildflowers?|reeds?|moss|wheat|ivy|bramble|vine)(?=[_. /]|$)', re.I)
BUILDING = re.compile(
    r'(?:^|[/_ ])(house|houseboat|building|barn|inn|tavern|stable|hall|hut|hovel|'
    r'cottage|shack|tower|windmill|watermill|mill|workshop|forge|storehouse|'
    r'warehouse|granary|farmhouse|loft|gatehouse|barracks|manor|castle|keep|'
    r'boathouse|greenhouse|lighthouse|chapel|temple)(?=[_. /]|$)', re.I)
DOOR = re.compile(r'(?:^|[/_ ])(door|doorway|doorframe|gate|portcullis)(?=[_. /]|$)', re.I)
PARTS = set('door doorway doorframe gate window roof wall fence prop furniture stairs foundation '
            'light sign platform deco pillar rubble grill arch masabaroof vaultroof stones'.split())


def building_name(name, match):
    # Variant suffixes like house_row_wall_tudor describe whole houses. Exclude
    # only a component head, as in wall_tower or house_roof, or a preceding prop.
    prefix = name[:match.start(1)].split('/')[-1].strip('_').split('_')
    suffix = name[match.end(1):].lstrip('_').split('.')[0].split('_', 1)[0]
    return suffix not in PARTS and not PARTS.intersection(prefix)


def stride_evidence(raw, start, count):
    if not 0 < count <= 65536:
        return 'no vertex count'
    strides = []
    for stride in range(24, 129, 4):
        bound = start + count * stride
        if bound + 28 > len(raw):
            break
        points = [struct.unpack_from('<3f', raw, offset) for offset in range(start, bound, stride)]
        if list(struct.unpack_from('<6f', raw, bound)) == [
            extreme(axis) for extreme in (min, max) for axis in zip(*points)
        ]:
            strides.append(stride)
    return f'candidate strides {strides}'


def mesh_groups(raw):
    materials, vertices, indices, offset = mesh_slots(raw)
    declared = struct.unpack_from('<I', raw, offset)[0]
    offset += 4
    first = draw_group(raw, offset, len(vertices))
    # Other group headers are interleaved with vertex-remap/auxiliary payloads.
    # A later candidate must refer only to unused vertex and index slots.
    groups = [first]
    kinds = [1]
    used = {vertex for _, vertex, _ in first} | {index for _, _, index in first}
    start = offset + 8 + 13 * len(first)
    for match in re.finditer(rb'[\x01\x02]\x00\x00\x00[\x01-\x40]\x00\x00\x00\x04', raw[start:]):
        if len(groups) >= declared:
            break
        try:
            group = draw_group(raw, start + match.start(), len(vertices), kinds=(1, 2))
        except (ValueError, struct.error):
            continue
        slots = {vertex for _, vertex, _ in group} | {index for _, _, index in group}
        if not slots & used and all(max(indices[i]) < len(vertices[v][0]) for _, v, i in group):
            used.update(slots)
            groups.append(group)
            kinds.append(match[0][0])
    return materials, vertices, indices, groups, declared, kinds


def geometry(vertices, indices, group, materials):
    points, faces, uvs, colours, slots = [], [], [], [], []
    for material, vertex, index in group:
        positions, coords, rgba, _ = vertices[vertex]
        start = len(points) // 3
        slots.append({'material': f'{materials[material]:08X}', 'vertices': len(positions),
                      'vertexStart': start, 'triangles': len(indices[index]) // 3})
        points.extend(round(value, 6) for p in positions for value in p)
        uvs.extend(round(value, 6) for uv in coords for value in uv)
        colours.extend(value for colour in rgba for value in colour)
        for i in range(0, len(indices[index]), 3):
            a, b, c = indices[index][i:i + 3]
            faces.extend((start + a, start + c, start + b))
    return {'points': points, 'uvs': uvs, 'colours': colours, 'slots': slots, 'indices': faces}


def minus(a, b):
    return tuple(x - y for x, y in zip(a, b))


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return y * w - z * v, z * u - x * w, x * v - y * u


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def pierces(edge, triangle):
    start, end = edge
    a, b, c = triangle
    ab, ac, ray, offset = minus(b, a), minus(c, a), minus(end, start), minus(start, a)
    h = cross(ray, ac)
    det = dot(ab, h)
    if abs(det) < 1e-8:
        return False
    u = dot(offset, h) / det
    q = cross(offset, ab)
    v = dot(ray, q) / det
    t = dot(ac, q) / det
    return 0 <= u <= 1 and 0 <= v <= 1 - u and 1e-5 < t < 1 - 1e-5


def card_geometry(points, faces):
    """Detect isolated flat two-triangle cards and their transverse intersections."""
    welded = [tuple(round(x, 4) for x in point) for point in points]
    triangles = {tuple(sorted(welded[i] for i in faces[offset:offset + 3]))
                 for offset in range(0, len(faces), 3)}
    by_edge = defaultdict(set)
    for tri in triangles:
        for edge in combinations(tri, 2):
            by_edge[edge].add(tri)
    cards = []
    while triangles:
        pending = [triangles.pop()]
        island = []
        while pending:
            tri = pending.pop()
            island.append(tri)
            for edge in combinations(tri, 2):
                neighbours = by_edge[edge] & triangles
                triangles.difference_update(neighbours)
                pending.extend(neighbours)
        if len(island) != 2 or len(set(island[0] + island[1])) != 4:
            continue
        a, b, c = island[0]
        normal = cross(minus(b, a), minus(c, a))
        length = math.hypot(*normal)
        if length < 1e-8:
            continue
        normal = tuple(x / length for x in normal)
        if all(abs(dot(normal, minus(p, a))) < 0.001 for p in island[1]):
            edges = set(combinations(island[0], 2)) ^ set(combinations(island[1], 2))
            cards.append((island, edges, normal))
    crossing = 0
    for (a, ea, na), (b, eb, nb) in combinations(cards, 2):
        if abs(dot(na, nb)) < 0.94 and (any(pierces(e, t) for e in ea for t in b)
                                       or any(pierces(e, t) for e in eb for t in a)):
            crossing += 1
    return {'cards': len(cards), 'crossingPairs': crossing}


def transform(bx, by, raw, entity):
    w, x, y, z = placement_rotation(raw, entity, yaw_only=False)
    prop = entity.properties.get('Render_AdjustableScale') if entity.properties else None
    scale = [prop.value.x, prop.value.y, prop.value.z] if prop else [1, 1, 1]
    if not all(math.isfinite(value) and value > 0 for value in scale):
        raise ValueError('Invalid placement scale')
    east, north, up = entity.position
    return {'block': [bx, by], 'origin': [ORIGIN[0] + bx * BLOCK + east / 200, up * TERRAIN_VERTICAL,
                                           ORIGIN[1] + by * BLOCK + north / 200],
            'rotation': [x, y, z, w], 'scale': scale}


def inventory(client, target, eriador=False):
    with ExitStack() as stack:
        logic, general, cells = [
            stack.enter_context(DatArchive(client / f'client_{name}.dat'))
            for name in ('gamelogic', 'general', 'cell_1')
        ]
        meshes = [stack.enter_context(DatArchive(path))
                  for path in sorted(client.glob('client_mesh*.dat*'))]
        decoder = PropertyDecoder(load_registry(logic.read(PROPERTY_REGISTRY_ID)))

        @cache
        def mesh_archive(mesh):
            return next((archive for archive in meshes if archive.entry(mesh)), None)

        @cache
        def link(physics):
            try:
                mesh = linked_mesh(logic, general, physics)
                return (mesh, None) if mesh_archive(mesh) else (None, 'Mesh absent')
            except ValueError as error:
                return None, str(error)

        @cache
        def format_status(mesh):
            raw = mesh_archive(mesh).read(mesh)
            try:
                slots, _, _, offset = mesh_slots(raw)
                draw_group(raw, offset + 4, len(slots))
                return 'Supported'
            except (ValueError, struct.error) as error:
                count = struct.unpack_from('<I', raw, 8)[0] if len(raw) >= 12 else 0
                stage = 16 + 4 * count
                if 'vertex block' in str(error):
                    stage = int(str(error).rsplit(' ', 1)[1], 16)
                if stage + 8 > len(raw):
                    return str(error)
                tag, vertices = struct.unpack_from('<2I', raw, stage)
                return f'{error!s}; stage {tag:#010x}; ' + stride_evidence(raw, stage + 8, vertices)

        ids = sorted(key.file_id for key in cells.iter_entries()
                     if 0x80210000 <= key.file_id <= 0x8021FFFF) if eriador else [
                         0x80210000 + bx * 256 + by for bx, by in sorted(BREE)]
        bree_names = defaultdict(Counter)
        building_names = defaultdict(Counter)
        block_counts = Counter()
        bree_meshes = set()
        all_vegetation = {}
        instances = defaultdict(list)
        omissions = Counter()
        scopes = ('buildings', 'structural-name', 'doors')
        mesh_sets = {scope: defaultdict(set) for scope in scopes}
        for did in ids:
            bx, by = (did >> 8) & 255, did & 255
            bree = (bx, by) in BREE
            raw = cells.read(did)
            if not raw:
                block_counts['missing'] += 1
                continue
            block = read_landblock(raw, decoder)
            block_counts['read'] += 1
            if block.dungeon:
                block_counts['dungeon'] += 1
            if bree:
                block_counts['bree'] += 1
            for entity in block.entities:
                name = entity.name or ''
                if bree:
                    row = bree_names[(entity.type, name)]
                    row['total'] += 1
                    mesh, reason = link(entity.physics)
                    row['linked' if mesh else reason] += 1
                    if mesh:
                        bree_meshes.add(mesh)
                    match = VEGETATION.search(name)
                    if entity.type == 7 and match and name.endswith('.entity') and '_trellis_' not in name:
                        details = all_vegetation.setdefault((entity.type, name), {
                            'kind': match[1].lower(), 'count': 0, 'linked': 0, 'meshes': Counter()})
                        details['count'] += 1
                        if mesh:
                            details['linked'] += 1
                            details['meshes'][f'{mesh:08X}'] += 1
                            try:
                                instances[mesh].append(transform(bx, by, raw, entity))
                            except ValueError as error:
                                omissions[str(error)] += 1
                if not eriador or block.dungeon or entity.type != 7 or not name.endswith('.entity') \
                        or entity.position is None:
                    continue
                kinds = []
                match = BUILDING.search(name)
                if match:
                    kinds.append('structural-name')
                    if building_name(name, match):
                        kinds.append('buildings')
                if DOOR.search(name):
                    kinds.append('doors')
                for kind in kinds:
                    row = building_names[(kind, name)]
                    row['total'] += 1
                    mesh, reason = link(entity.physics)
                    status = format_status(mesh) if mesh else reason
                    row[status] += 1
                    if mesh:
                        mesh_sets[kind]['linked'].add(mesh)
                        mesh_sets[kind][status].add(mesh)

        target.mkdir(parents=True, exist_ok=True)
        report = {'blocks': dict(block_counts), 'breeUniqueMeshes': len(bree_meshes), 'bree': [
            {'type': kind, 'name': name, **row} for (kind, name), row in sorted(bree_names.items())],
            'vegetation': [{'type': kind, 'name': name, **row}
                           for (kind, name), row in sorted(all_vegetation.items())],
            'omissions': dict(omissions)}
        if eriador:
            report['eriador'] = {kind: {
                'meshes': {status: len(mesh_ids) for status, mesh_ids in mesh_sets[kind].items()},
                'names': {name: row for (group, name), row in sorted(building_names.items()) if group == kind},
            } for kind in scopes}
        models, analysis, materials = {}, {}, set()
        for mesh, placements in sorted(instances.items()):
            key = f'{mesh:08X}'
            try:
                mats, verts, inds, groups, declared, kinds = mesh_groups(mesh_archive(mesh).read(mesh))
            except (ValueError, struct.error) as error:
                analysis[key] = {'placements': len(placements), 'error': str(error)}
                continue
            info = {'placements': len(placements), 'declaredGroups': declared, 'groupKinds': kinds, 'groups': []}
            for group in groups:
                materials.update(mats[m] for m, _, _ in group)
                info['groups'].append([{'material': f'{mats[m]:08X}', 'vertexSlot': v, 'indexSlot': i,
                                        'vertices': len(verts[v][0]), 'triangles': len(inds[i]) // 3,
                                        **card_geometry(verts[v][0], inds[i])}
                                       for m, v, i in group])
            analysis[key] = info
            near = geometry(verts, inds, groups[0], mats)
            models[key] = {**near, 'placements': placements}
        textures = [stack.enter_context(DatArchive(path))
                    for family in ('highres', 'surface')
                    for path in sorted(client.glob(f'client_{family}*.dat*'))]
        manifest = prepare_textures(general, textures, materials, target / 'baum-tex', alpha=True)
        report['materials'] = manifest['materialien']
        for key, model in models.items():
            filename = f'baum-{key}.json'
            for slot in model['slots']:
                albedo = manifest['materialien'][slot['material']]['albedo']
                if albedo:
                    slot['texture'] = albedo['datei']
                    slot['textureSize'] = albedo['export']
                    # Several opaque bark maps store a non-opacity channel.
                    # Their entire alpha channel lies below the cutout threshold.
                    slot['cutout'] = 0 < albedo['alphaBelow128'] < 1
            write_json(target / filename, model)
        write_json(target / 'baum-index-1.json', {
            'files': [f'baum-{key}.json' for key in models],
            'vertical': BUILDING_VERTICAL})
        report['meshes'] = analysis
        write_json(target.parent / ('eriador-erhebung.json' if eriador else 'vegetation-erhebung.json'), report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', type=Path, default=CLIENT)
    parser.add_argument('--ziel', type=Path, default=ZIEL)
    parser.add_argument('--eriador', action='store_true')
    args = parser.parse_args()
    inventory(args.client.expanduser(), args.ziel.expanduser(), args.eriador)
