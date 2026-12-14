#!/usr/bin/env python3
"""Reproduce the Bree material and DXBC shadow binding evidence."""
import re
import struct
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from export_paket import BLOCKS, Client, normal_references


def dxbc_chunks(record, offset):
    count, = struct.unpack_from('<I', record, offset + 28)
    for location in struct.unpack_from(f'<{count}I', record, offset + 32):
        name, size = struct.unpack_from('<4sI', record, offset + location)
        start = offset + location + 8
        yield name, record[start:start + size]


def shadow_bindings(record):
    for index, match in enumerate(re.finditer(b'DXBC', record)):
        chunks = dict(dxbc_chunks(record, match.start()))
        rdef, shader = chunks[b'RDEF'], chunks[b'SHDR']
        count, start = struct.unpack_from('<2I', rdef, 8)
        bindings = {}
        for i in range(count):
            name, *_, slot, _, _ = struct.unpack_from('<8I', rdef, start + i * 32)
            name = rdef[name:rdef.index(b'\0', name)].decode()
            if 'Shadow' in name and name.startswith('Sampler_'):
                bindings[name] = slot
        if index not in (1, 4, 5, 11):
            continue
        words = struct.unpack(f'<{len(shader) // 4}I', shader)
        comparisons = Counter()
        pos = 2
        while pos < len(words):
            token = words[pos]
            opcode, size = token & 0x7FF, (token >> 24) & 0x7F
            if opcode == 53:  # D3D10_SB_OPCODE_CUSTOMDATA
                size = words[pos + 1]
            assert size
            if opcode in (70, 71):  # SAMPLE_C / SAMPLE_C_LZ, resource and sampler operands
                operands = pos + 1
                while words[operands - 1] >> 31:
                    operands += 1
                assert words[operands + 4] == 0x107006 and words[operands + 6] == 0x106000
                comparisons[opcode, words[operands + 5], words[operands + 7]] += 1
            pos += size
        assert pos == len(words)
        print(f'DXBC #{index} @ {match.start():#x}:', bindings,
              'depth compare (opcode, texture slot, sampler slot):', dict(comparisons),
              'LandscapeShadowColor in RDEF:', b'c_LandscapeShadowColor\0' in rdef)


def main():
    client = Client()
    try:
        refs = normal_references(client.general.read(0x19000000))
        ids = sorted({mid for by, bx, _ in BLOCKS
                      for mid, _, _, _, count, _, _ in client.block(bx, by).layers if count})
        for mid in ids:
            mat, normal = client.materials[mid], refs[mid]
            if not normal:
                print(mid, mat.name, f'{mat.diffuse:08X}', '(no +66 texture)', mat.rot)
                continue
            data = client.general.read(normal)
            _, kind, count, mip = struct.unpack_from('<IBII', data)
            assert kind == 2 and len(data) == 17 + 4 * count
            source, raw = client.source(mip)
            width, height, format_code = struct.unpack_from('<3I', raw, 8)
            image = client.decoded(mip)
            print(mid, mat.name, f'{mat.diffuse:08X} → {normal:08X} → {mip:08X}',
                  source.path.name, (width, height), format_code, image.getextrema(), mat.rot)
        shadow_bindings(client.general.read(0x2B0009C7))
    finally:
        client.close()


if __name__ == '__main__':
    main()
