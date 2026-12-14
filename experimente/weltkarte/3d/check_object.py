#!/usr/bin/env python3
"""Check the object-mesh layout and the exported sample.

The static single-material records in ``client_mesh.dat`` follow the layout in
``README.md``. This script re-reads four verified records, checks the index
header and the geometry (no degenerate triangles, most edges shared by two
triangles), and compares the extracted ``object.bin`` with ``object.json``.

    python3 experimente/weltkarte/3d/check_object.py
"""
from __future__ import annotations

import argparse
import collections
import json
import struct
import sys
from pathlib import Path

DATEXPORT = Path.home() / 'Developer' / 'Lotro' / 'lotro-dat-exporter'
sys.path.insert(0, str(DATEXPORT))

from llb.dat.archive import DatArchive

CLIENT = Path.home() / 'Applications' / 'Games' / 'Der Herr der Ringe Online'
ZIEL = Path.home() / '.cache' / 'llb-weltkarte-3d' / 'bree'
STRIDE = 56

# mesh id: (vertex count, index count, index offset)
CASES = {
    0x06006224: (1148, 5754, 0xFB60),
    0x0600000E: (304, 1128, 0x42C0),
    0x06000009: (158, 630, 0x22D0),
    0x0600001F: (93, 420, 0x1498),
}
failures: list[str] = []


def check(label: str, condition: bool, detail: str = '') -> None:
    if condition:
        print('ok   ' + label + (' — ' + detail if detail else ''))
    else:
        failures.append(label + (' — ' + detail if detail else ''))
        print('FAIL ' + label + (' — ' + detail if detail else ''))


def measure(indices) -> tuple[int, float]:
    """Return the number of degenerate triangles and the shared-edge share."""
    edges = collections.Counter()
    degenerate = 0
    for t in range(0, len(indices) - 2, 3):
        a, b, c = indices[t:t + 3]
        if len({a, b, c}) < 3:
            degenerate += 1
            continue
        for edge in ((a, b), (b, c), (c, a)):
            edges[tuple(sorted(edge))] += 1
    if not edges:
        return degenerate, 0.0
    shared = sum(1 for count in edges.values() if count == 2)
    return degenerate, shared / len(edges)


def check_records(client: Path) -> None:
    archive = DatArchive(client / 'client_mesh.dat').open()
    try:
        for mesh_id, (expect_vertices, expect_indices, expect_offset) in CASES.items():
            data = archive.read(mesh_id)
            if not data:
                check('mesh %08X present' % mesh_id, False)
                continue
            material_count = struct.unpack_from('<I', data, 0x08)[0]
            vertex_count = struct.unpack_from('<I', data, 0x14 + 4 * material_count)[0]
            vertex_end = 0x20 + 4 * material_count + vertex_count * STRIDE
            header = struct.unpack_from('<3I', data, vertex_end + 16)
            index_count = header[2]
            index_offset = vertex_end + 28
            indices = list(struct.unpack_from('<%dH' % index_count, data, index_offset))
            degenerate, shared = measure(indices)
            label = 'mesh %08X' % mesh_id
            check(label + ' vertex count', vertex_count == expect_vertices, str(vertex_count))
            check(label + ' index header', header[0] == 0 and header[1] == 1, str(header))
            check(label + ' index count', index_count == expect_indices, str(index_count))
            check(label + ' index offset', index_offset == expect_offset, '0x%X' % index_offset)
            check(label + ' indices in range', max(indices) < vertex_count, 'max %d' % max(indices))
            check(label + ' no degenerate triangles', degenerate == 0, str(degenerate))
            check(label + ' mostly shared edges', shared >= 0.7, '%.0f %%' % (shared * 100))
    finally:
        archive.close()


def check_export(target: Path) -> None:
    meta_file = target / 'object.json'
    bin_file = target / 'object.bin'
    if not meta_file.exists() or not bin_file.exists():
        print('skip export — run build_object.py first')
        return
    meta = json.loads(meta_file.read_text(encoding='utf-8'))
    raw = bin_file.read_bytes()
    vertices = meta['vertexCount']
    indices = meta['indexCount']
    positions = meta['bytes']['positions']
    uvs = meta['bytes']['uvs']
    check('export size', len(raw) == positions + uvs + indices * 2, str(len(raw)))
    values = struct.unpack_from('<%dH' % indices, raw, positions + uvs)
    check('export indices in range', max(values) < vertices, 'max %d' % max(values))
    degenerate, shared = measure(values)
    check('export no degenerate triangles', degenerate == 0, str(degenerate))
    check('export mostly shared edges', shared >= 0.7, '%.0f %%' % (shared * 100))
    bounds = meta['bounds']
    check('export bounds finite', all(abs(v) < 100 for v in bounds[0] + bounds[1]), str(bounds))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', type=Path, default=CLIENT)
    parser.add_argument('--ziel', type=Path, default=ZIEL)
    args = parser.parse_args()
    check_records(args.client.expanduser())
    check_export(args.ziel.expanduser())
    if failures:
        print('\n%d check(s) failed.' % len(failures))
        return 1
    print('\nall checks passed.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
