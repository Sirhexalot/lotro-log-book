"""Package reviewed water coverage and inventory the client shader locally."""
from __future__ import annotations

import json
import re
import struct
from pathlib import Path

from export_objektszene import shader_blocks

AREAS = {'fluss': 'r1-breeland-west-river', 'see': 'r1-evendim-lake'}


def compute_inventory(raw):
    containers = []
    for match in re.finditer(rb'DXBC', raw):
        start = match.start()
        size, count = struct.unpack_from('<II', raw, start + 24)
        blob = raw[start:start + size]
        chunks = {}
        for offset in struct.unpack_from(f'<{count}I', blob, 32):
            name, length = struct.unpack_from('<4sI', blob, offset)
            chunks[name] = blob[offset + 8:offset + 8 + length]
        rdef = chunks[b'RDEF']
        _, _, count, offset = struct.unpack_from('<4I', rdef)
        resources = []
        for index in range(count):
            name, kind, _, dimension, _, slot, slots, _ = struct.unpack_from(
                '<8I', rdef, offset + 32 * index)
            resources.append({'name': rdef[name:rdef.index(0, name)].decode(),
                              'kind': kind, 'dimension': dimension, 'slot': slot, 'slots': slots})
        program = chunks.get(b'SHEX', chunks.get(b'SHDR'))
        containers.append({'offset': start, 'versionToken': hex(struct.unpack_from('<I', program)[0]),
                           'resources': resources,
                           'symbols': sorted({x.decode() for x in re.findall(rb'\b(?:cb|g_)\w+', rdef)})})
    return containers


def export_water(client, target, shard, scene, blocks):
    raw = json.loads(shard.read_text())
    assert (raw['kind'], raw['region'], raw['mask_encoding']) == (
        'water-areas', 1, 'north-up-row-major-runs')
    area = raw['water_areas'][AREAS[scene]]
    assert area['confidence'] == 'supported'
    resolution = raw['resolution']
    out = target / 'wasser'
    out.mkdir(exist_ok=True)
    selected = {}
    for key, block in blocks.items():
        if key not in area['blocks']:
            continue
        coverage = area['blocks'][key]
        assert block['did'] == coverage['height_record_id']
        # North-up occupancy; each run is a linear index into the 200² raster.
        mask = bytearray(resolution ** 2)
        for start, count in coverage['runs']:
            mask[start:start + count] = b'\xff' * count
        assert len(mask) == resolution ** 2 and mask.count(255) == coverage['wet_pixels']
        # Keep the runs for transfer; the browser expands them directly to R8.
        path = f'wasser/{key}.json'
        (target / path).write_text(json.dumps(coverage['runs'], separators=(',', ':')))
        selected[key] = {'mask': path, 'wetPixels': coverage['wet_pixels']}

    shader_id = 0x2B0007FD
    shader = client.general.read(shader_id)
    stages = list(shader_blocks(shader))
    audit = target.parent.parent / 'wasser' / 'inventar'
    audit.mkdir(parents=True, exist_ok=True)
    for info, source in stages:
        (audit / f'{shader_id:08X}-{info["index"]:02d}-{info["stage"]}.glsl').write_bytes(source)
    compute = {f'{did:08X}': compute_inventory(client.general.read(did))
               for did in range(0x2D000000, 0x2D000003)}
    info = {'record': f'{shader_id:08X}', 'bytes': len(shader),
            'glsl': [info for info, _ in stages], 'compute': compute}
    (audit / 'index.json').write_text(json.dumps(info, indent=2))
    runtime = {'vs': stages[0][1].decode(), 'ps': stages[1][1].decode(),
               'samplers': stages[1][0]['samplers']}
    (out / 'shader.json').write_text(json.dumps(runtime, separators=(',', ':')))
    return {'id': area['id'], 'height': area['water_height'], 'resolution': resolution,
            'blocks': selected, 'shader': 'wasser/shader.json'}
