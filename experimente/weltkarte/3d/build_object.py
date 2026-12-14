#!/usr/bin/env python3
"""Extract one static object mesh from the client for the 3D prototype.

The single-material records in ``client_mesh.dat`` use a 56-byte vertex stride:
position float3 at offset 0 and a UV candidate at offset 16. After the vertex
block come 16 unknown bytes, the three uint32 ``0, 1, index count`` and the
uint16 index buffer. This tool writes positions, UVs and indices to
``object.bin`` plus ``object.json`` for the viewer.

    python3 experimente/weltkarte/3d/build_object.py
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

DATEXPORT = Path.home() / 'Developer' / 'Lotro' / 'lotro-dat-exporter'
sys.path.insert(0, str(DATEXPORT))

from llb.dat.archive import DatArchive

CLIENT = Path.home() / 'Applications' / 'Games' / 'Der Herr der Ringe Online'
ZIEL = Path.home() / '.cache' / 'llb-weltkarte-3d' / 'bree'
MESH_ID = 0x06006224
STRIDE = 56


def extract(client: Path, mesh_id: int, target: Path) -> dict:
    archive = DatArchive(client / 'client_mesh.dat').open()
    try:
        data = archive.read(mesh_id)
        if data is None:
            raise SystemExit('Mesh %08X not found' % mesh_id)
        material_count = struct.unpack_from('<I', data, 0x08)[0]
        if not 1 <= material_count <= 16:
            raise SystemExit('Unexpected material count: %d' % material_count)
        stage = struct.unpack_from('<I', data, 0x10 + 4 * material_count)[0]
        vertex_count = struct.unpack_from('<I', data, 0x14 + 4 * material_count)[0]
        data_offset = 0x20 + 4 * material_count
        vertex_end = data_offset + vertex_count * STRIDE
        if vertex_end + 28 >= len(data):
            raise SystemExit('Vertex block outside the record')
        # After the vertex block: 16 unknown bytes, then three uint32
        # (0, 1, index count), then the uint16 index buffer.
        header = struct.unpack_from('<3I', data, vertex_end + 16)
        if header[0] != 0 or header[1] != 1:
            raise SystemExit('Unexpected index header at 0x%X: %s' % (vertex_end + 16, header))
        index_count = header[2]
        index_offset = vertex_end + 28
        if index_count < 3 or index_count % 3 or index_offset + index_count * 2 > len(data):
            raise SystemExit('Implausible index buffer: %d at 0x%X' % (index_count, index_offset))
        positions = []
        uvs = []
        for i in range(vertex_count):
            base = data_offset + i * STRIDE
            positions.extend(struct.unpack_from('<3f', data, base))
            uvs.extend(struct.unpack_from('<2f', data, base + 16))
        indices = list(struct.unpack_from('<%dH' % index_count, data, index_offset))
        if max(indices) >= vertex_count:
            raise SystemExit('Index out of range')
        xs = positions[0::3]
        ys = positions[1::3]
        zs = positions[2::3]
        bounds = [[min(xs), min(ys), min(zs)], [max(xs), max(ys), max(zs)]]
        payload = bytearray()
        payload += struct.pack('<%df' % len(positions), *positions)
        payload += struct.pack('<%df' % len(uvs), *uvs)
        payload += struct.pack('<%dH' % len(indices), *indices)
        target.mkdir(parents=True, exist_ok=True)
        (target / 'object.bin').write_bytes(bytes(payload))
        meta = {
            'mesh': '%08X' % mesh_id,
            'materialCount': material_count,
            'stage': '%08X' % stage,
            'vertexCount': vertex_count,
            'stride': STRIDE,
            'indexCount': index_count,
            'positionOffset': 0,
            'uvOffset': 16,
            'dataOffset': data_offset,
            'indexOffset': index_offset,
            'bounds': bounds,
            'bytes': {
                'positions': len(positions) * 4,
                'uvs': len(uvs) * 4,
                'indices': len(indices) * 2,
            },
            'note': 'sample static mesh; texture table and model-to-entity placement are open',
        }
        (target / 'object.json').write_text(json.dumps(meta, indent=1), encoding='utf-8')
        return meta
    finally:
        archive.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, default=CLIENT)
    parser.add_argument('--ziel', type=Path, default=ZIEL)
    parser.add_argument('--mesh', type=lambda value: int(value, 0), default=MESH_ID)
    args = parser.parse_args()
    meta = extract(args.client.expanduser(), args.mesh, args.ziel.expanduser())
    print('wrote object for %s: %d vertices, %d indices, stride %d' % (
        meta['mesh'], meta['vertexCount'], meta['indexCount'], meta['stride']))
    print('bounds', meta['bounds'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
