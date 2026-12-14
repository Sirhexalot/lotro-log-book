#!/usr/bin/env python3
"""Export the local Bree object comparison and the shader audit into the PoC cache."""
from __future__ import annotations

import argparse
import json
import re
import struct
from contextlib import ExitStack
from pathlib import Path

import export_paket as ground
from build_objekte import (CLIENT, DatArchive, ORIGIN, PROPERTY_REGISTRY_ID, PropertyDecoder,
                          VERTEX_LAYOUTS, VEGETATION, block_ids, classify, load_registry,
                          mesh_groups, mesh_slots, read_block)
from shader.extrahiere_shader import art, block_von

SOURCE = ground.ZIEL.parent / 'objektquelle'
NAME_CENSUS = Path.home() / '.cache/llb-baum-audit/namen_alle.json'
SELECTED = {'0352': 'house', '0359': 'wall', '0204': 'wall',
            '0358': 'trees', '036E': 'trees', '04D9': 'trees', '04DE': 'trees'}
REQUESTED = (0x2B00078E, 0x2B00070E, 0x2B0006F5)
# Only the daytime base pass. Projector, depth and other runtime permutations
# are inventoried separately, and are not silently substituted in the render.
BINDINGS = {
    'Sampler_ColorAndGloss': 0xBB8,
    'Sampler_ColorAndOpacity': 0xBB8,
    'Sampler_ColorAndGloss2': 0xBB9,
    'Sampler_TSNormal': 0xBC3,
    'Sampler_TSNormalAndGloss': 0xBC3,
}


def shader_blocks(raw):
    previous_end = 0
    for index, match in enumerate(re.finditer(rb'#version 110', raw)):
        offset = match.start()
        body = block_von(raw, offset)
        stage = art(body)
        marker = b'VSConstants' if stage == 'vs' else b'PSConstants'
        start = raw.rfind(bytes([len(marker)]) + marker, previous_end, offset)
        if start < 0:
            assert b'uniform' not in body, f'No {marker!r} table at {offset:#x}'
            size, slots, count = 0, 0, 0
            pos = offset - 8
        else:
            pos = start + len(marker) + 1
            size, slots, count = struct.unpack_from('<III', raw, pos)
            pos += 12
        constants = []
        for _ in range(count):
            length = raw[pos]
            name = raw[pos + 1:pos + 1 + length].decode('ascii')
            pos += 1 + length
            byte_offset, length, kind = struct.unpack_from('<IIB', raw, pos)
            pos += 9
            constants.append([name, byte_offset, length, kind])
        textures, = struct.unpack_from('<I', raw, pos)
        pos += 4
        samplers = []
        for _ in range(textures):
            length = raw[pos]
            samplers.append(raw[pos + 1:pos + 1 + length].decode('ascii'))
            pos += 1 + length
        source_size, = struct.unpack_from('<I', raw, pos)
        assert pos + 4 == offset
        assert raw[offset:offset + source_size].rstrip() == body.rstrip()
        reads = [
            [call.decode(), int(slot), samplers[int(slot)], coordinates.decode().strip()]
            for call, slot, coordinates in re.findall(rb'(texture\w*)\(\s*[pv]s_s(\d+),([^;]+)\);', body)
        ]
        literals = [line.decode() for line in body.splitlines() if line.startswith(b'const ')]
        previous_end = offset + len(body)
        yield dict(index=index, offset=offset, stage=stage, constantBytes=size,
                   constantRegisters=slots, constants=constants, samplers=samplers,
                   reads=reads, literals=literals), body


def stages(general, material):
    raw = general.read(material)
    _, shader, selector, count = struct.unpack_from('<4I', raw)
    rows = []
    for did in struct.unpack_from(f'<{count}I', raw, 16):
        data = general.read(did)
        assert did >> 24 == 0x30
        pos = 8
        properties = {}
        for _ in range(struct.unpack_from('<I', data, 4)[0]):
            key, kind = struct.unpack_from('<IH', data, pos)
            size, = struct.unpack_from('<I', data, pos + 6)
            if kind == 0x3E8:
                # Counted scalar/controller entries. 0x40 is a type marker,
                # not the number of serialized bytes.
                length = 11 + 12 * data[pos + 10]
                properties[key] = (kind, data[pos + 10:pos + length])
            else:
                length = 15 + size
                properties[key] = (kind, data[pos + 10:pos + 10 + size])
            pos += length
        assert pos == len(data), f'{did:08X}: {pos} / {len(data)}'
        rows.append((did, properties))
    return shader, selector, rows


def new_tree(name):
    return bool(name) and classify(name)[0] == 'Baum' and not VEGETATION.search(name)


def group_stat(census, client):
    names = json.loads(census.read_text())
    regions = {region: sum(count for name, count in names[region].items() if new_tree(name))
               for region in ('1', '2', '3', '4', '5', '6', '14')}
    sample = []
    bree = []
    sample_blocks = {(bx, by) for by, bx, _ in ground.BLOCKS}
    with DatArchive(CLIENT / 'client_gamelogic.dat') as logic:
        decoder = PropertyDecoder(load_registry(logic.read(PROPERTY_REGISTRY_ID)))
        for did in block_ids(client.cell, 1):
            bx, by = (did >> 8) & 255, did & 255
            if not (116 <= bx < 123 and 115 <= by < 122):
                continue
            block = read_block(client.cell.read(did), decoder)
            for entity in block.entities:
                # The ordinary atlas build skips dungeons and entities that
                # cannot be placed; the scope here is the same outdoor view.
                if (block.dungeon or entity.type != 7 or not entity.position
                        or not (entity.name or '').endswith('.entity') or not new_tree(entity.name)):
                    continue
                row = [bx, by, f'{entity.iid:016X}', entity.name]
                bree.append(row)
                if (bx, by) in sample_blocks:
                    sample.append(row)
    return {'regionen': regions, 'bree7x7': bree, 'poc': sample}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--quelle', type=Path, default=SOURCE)
    parser.add_argument('--namenszaehlung', type=Path, default=NAME_CENSUS)
    parser.add_argument('--paket', type=Path, default=ground.ZIEL)
    args = parser.parse_args()
    out = args.paket / 'objekte'
    out.mkdir(parents=True, exist_ok=True)
    audit = out.parent.parent / 'objektshader-roh'
    audit.mkdir(parents=True, exist_ok=True)
    load = lambda relative: json.loads((args.quelle / relative).read_text())
    names = load('manifest.json')['namen']
    meshes = {v['index']: (k, v) for k, v in load('manifest-meshes.json').items()}
    block = load('region-1/bloecke/119-117.json')
    objects, textures, materials, sources, shader_index = [], {}, {}, {}, {}
    client = ground.Client()
    general = client.general
    try:
        tree_audit = group_stat(args.namenszaehlung, client)
        new_ids = {row[2] for row in tree_audit['poc']}
        def fragment(did):
            key = f'{did:08X}'
            if key not in sources:
                raw = general.read(did)
                variants = []
                source = {}
                for block_info, body in shader_blocks(raw):
                    index = block_info['index']
                    (audit / f'{key}-{index:02d}-{block_info["stage"]}.glsl').write_bytes(body)
                    variants.append(block_info)
                    if index < 2:
                        source[block_info['stage']] = body.decode('ascii')
                source['vertexConstants'] = variants[0]['constants']
                source['vertexRegisters'] = variants[0]['constantRegisters']
                sources[key] = source
                shader_index[key] = {
                    'bytes': len(raw), 'dxbcSignaturen': raw.count(b'DXBC'), 'bodies': variants,
                    'samplerNamesInRecord': {
                        label: raw.count(f'Sampler_{label}'.encode())
                        for label in ('BakedLight', 'BakedShadow', 'DirLightMaskAndAmbOcc',
                                      'TSNormal', 'Environment', 'LightProjector')
                    },
                }
            return shader_index[key]['bodies'][1]['samplers']

        def texture(did):
            key = f'{did:08X}'
            if key not in textures:
                levels = ground.mip_levels(client, did)
                if not levels:
                    raise ValueError(f'{key}: no native mip chain')
                ktx = ground.write_ktx(out / f'{key}.ktx', [level[:4] for level in levels])
                w, h, fmt, _, top = levels[0]
                archive, _ = client.source(top)
                textures[key] = dict(width=w, height=h, format=fmt.decode('ascii'),
                                     mips=len(levels), nativeBytes=ktx,
                                     top=f'{top:08X}', archive=archive.path.name)
            return key

        def material(mid, group):
            shader, selector, rows = stages(general, int(mid, 16))
            key = f'{shader:08X}'
            samplers = fragment(shader)
            props = {k: v for _, row in rows for k, v in row.items()}
            bindings = {}
            for name in samplers:
                property_id = BINDINGS.get(name)
                kind, payload = props.get(property_id, (None, b''))
                if kind != 0xBB8 or len(payload) != 4:
                    raise ValueError(f'{mid}: no texture {name} ({property_id})')
                bindings[name] = texture(struct.unpack('<I', payload)[0])
            color = next(iter(bindings.values()))
            cutout = 'Sampler_ColorAndOpacity' in bindings
            legacy = f'{color}-{128 if group == "trees" else 256}-{int(cutout)}.webp'
            if not (out / legacy).exists():
                image = client.decoded(int(textures[color]['top'], 16))
                image = image.convert('RGBA' if cutout else 'RGB')
                edge = 128 if group == 'trees' else 256
                image.resize((edge, edge), ground.Image.Resampling.LANCZOS).save(
                    out / legacy, 'WEBP', quality=82)
            extra = {}
            for prop, (kind, payload) in props.items():
                if kind == 0xBB8 and prop not in (BINDINGS[name] for name in bindings):
                    extra[f'{prop:04X}'] = texture(struct.unpack('<I', payload)[0])
            # This scalar is a threshold candidate in the two cutout
            # materials, not a capture of the client's uploaded uniform.
            threshold = struct.unpack_from('<f', props[0x413][1], 5)[0] if cutout else 0
            materials[mid] = dict(shader=key, selector=f'{selector:08X}', bindings=bindings, extra=extra,
                                  threshold=threshold,
                                  cutout=cutout, legacy=legacy,
                                  legacyBytes=(out / legacy).stat().st_size,
                                  stages={f'{did:08X}': {
                                      f'{prop:04X}': [kind, value.hex()]
                                      for prop, (kind, value) in row.items()
                                  } for did, row in rows})
            return materials[mid]

        for did in REQUESTED:
            fragment(did)
        with ExitStack() as stack:
            archives = [stack.enter_context(DatArchive(path))
                        for path in sorted(CLIENT.glob('client_mesh*.dat*'))]
            for row in block['objekte']:
                iid = row[1]
                group = 'trees' if iid in new_ids else SELECTED.get(iid[-4:])
                if not group:
                    continue
                mesh_id, mesh_data = meshes[row[2]]
                mesh = int(mesh_id, 16)
                raw = next(data for archive in archives if (data := archive.read(mesh)))
                original_materials, slots, offset = mesh_slots(raw)
                draw = mesh_groups(raw, offset, slots)[0][1]
                geom = []
                offsets = []
                pos = 16 + 4 * len(slots)
                for slot in slots:
                    offsets.append(pos + 8)
                    tail = pos + 8 + len(slot['points']) * slot['stride']
                    pos = tail + 28 + 4 * struct.unpack_from('<I', raw, tail + 24)[0]
                level = mesh_data['stufen'][0]
                assert len(level['slots']) == len(draw)
                for info, (mi, vertex, _) in zip(level['slots'], draw, strict=True):
                    mid = block['materialien'][row[14][mi]]
                    assert info['material'] == f'{original_materials[mi]:08X}'
                    mat = material(mid, group)
                    slot = slots[vertex]
                    stride, uv, _ = VERTEX_LAYOUTS[slot['stage']]
                    assert stride in (56, 60), info
                    for i in range(len(slot['points'])):
                        base = offsets[vertex] + i * stride
                        normal = struct.unpack_from('<3f', raw, base + 12)
                        tangent, binormal = struct.unpack_from('<3f', raw, base + uv + 8), \
                            struct.unpack_from('<3f', raw, base + uv + 20)
                        geom.extend((*normal, *tangent, *binormal))
                    info['instanceMaterial'] = mid
                    assert mat['bindings']
                geometry = (args.quelle / 'meshes' / level['datei']).read_bytes()
                geometry += b'\0' * (-len(geometry) % 4) + struct.pack(f'<{len(geom)}f', *geom)
                file = f'{mesh_id}.bin'
                (out / file).write_bytes(geometry)
                objects.append(dict(iid=iid, mesh=mesh_id, name=names[row[-1]], group=group,
                                    addedTree=iid in new_ids,
                                    file=file, bytes=len(geometry), slots=level['slots'],
                                    pos=[row[3] - ORIGIN[0] - 119 * 0.8, row[4] / 0.005,
                                         -(row[5] - ORIGIN[1] - 117 * 0.8)],
                                    q=row[6:10], scale=row[10:13], bounds=level['bounds']))
        assert len(objects) == len(SELECTED) + len(new_ids)
        (audit / 'index.json').write_text(json.dumps(shader_index, indent=2))
        (out / 'szene.json').write_text(json.dumps(dict(
            objects=objects, textures=textures, materials=materials, sources={
                key: value for key, value in sources.items() if int(key, 16) not in REQUESTED
            }, treeAudit=tree_audit), separators=(',', ':')))
    finally:
        client.close()


if __name__ == '__main__':
    main()
