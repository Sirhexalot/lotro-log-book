#!/usr/bin/env python3
"""Reproduce the Bree scene evidence (read-only; no export into the PoC)."""
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path.home() / 'Developer/Lotro/lotro-dat-exporter'))
from llb.dat.archive import DatArchive
from llb.dat.backend import DatSource
from llb.dat.enums import load_enum_entries
from llb.dat.properties import Reader


ROOT = Path.home() / 'Applications/Games/Der Herr der Ringe Online'
SKY_PROPERTY = 0x1D8


def main():
    root = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else ROOT
    with DatSource(root, ['en']) as source, DatArchive(root / 'client_map_1.dat') as maps:
        general = source.archive_for(0x0F000000)
        region = general.read(0x0F000000)
        assert len(region) == 114 and struct.unpack_from('<II', region) == (0x0F000000, 1)
        print(f'0F000000 header: {region[:36].hex(" ")}')
        for offset in range(36, 106, 10):
            did, = struct.unpack_from('<I', region, offset + 6)
            print(f'  @{offset:#04x} {region[offset:offset+10].hex(" ")} -> {did:08X}')
            assert general.entry(did)
        print(f'  @0x6a {region[106:].hex(" ")} -> 19000000')
        assert region[110:] == struct.pack('<I', 0x19000000)

        # 0x18000000 descriptor for Environment_LocalSky, a vector of enum values.
        registry = source.decoder.registry
        sky = registry.get(SKY_PROPERTY)
        assert sky.name == 'Environment_LocalSky' and sky.data == 0x230000E9
        sky_names = load_enum_entries(general, sky.data, source.context)
        desc = general.read(0x18000000)
        sky_id, echo, key, _marker, count = struct.unpack_from('<IIIBI', desc, 0x1721)
        assert sky_id == echo == SKY_PROPERTY and count == 250
        sky_values = 0x1721 + struct.calcsize('<IIIBI')
        for did in [0x80117775, 0x80117577, 0x80117877]:
            block = Reader(maps.read(did))
            assert block.u32() == did
            pairs = dict((block.u32(), block.u16()) for _ in range(block.tsize()))
            index = pairs[key]
            offset = sky_values + index * 8
            prop, value = struct.unpack_from('<II', desc, offset)
            assert prop == SKY_PROPERTY and value == 0x10000070
            print(f'{did:08X}: key {key:08X} index {index} -> '
                  f'18000000 @{offset:#x}: {value:08X} {sky_names[value].text}')

        # The first four groups have 49 B headers and counted lists of
        # <enum, unknown, flag, count, (profile DID, float) × count> rows.
        table = general.read(0x15000007)
        weather_names = load_enum_entries(general, 0x230000E8, source.context)
        groups, = struct.unpack_from('<I', table, 0x2C)
        offset = 0x30
        for _ in range(groups):
            weather, = struct.unpack_from('<I', table, offset)
            count, = struct.unpack_from('<I', table, offset + 49)
            offset += 53
            for _ in range(count):
                local_sky, _unknown, _flag, variants = struct.unpack_from('<IIBI', table, offset)
                if local_sky == 0x10000070:
                    for j in range(variants):
                        did, weight = struct.unpack_from('<If', table, offset + 13 + 8 * j)
                        print(f'15000007 @{offset:#x}: {weather_names[weather].text}: {did:08X} {weight:g}')
                        if weather == 0x10000001:
                            assert (did, weight) == (0x1A000000, 1.0)
                offset += 13 + 8 * variants

        profile = general.read(0x1A000000)
        assert struct.unpack_from('<III', profile) == (0, 0x1A000000, 13)
        offset = 12
        for _ in range(13):
            t, fog1, fog2, fog3, fog_color, sun, angle1, angle2, sun_color, second_color, \
                ambient, upper_color, lower_color, extra_color, entries = struct.unpack_from(
                    '<4fI3fIIf4I', profile, offset)
            print(f'1A000000 @{offset:#06x} t={t:.4f} '
                  f'fog candidate=({fog1:g}, {fog2:g}, {fog3:g}, #{fog_color:08X}) '
                  f'dir candidate=({sun:.2f}, {angle1:g}, {angle2:g}, #{sun_color:08X}, #{second_color:08X}) '
                  f'ambient candidates=({ambient:.2f}, #{upper_color:08X}, #{lower_color:08X}, #{extra_color:08X}) '
                  f'entries={entries}')
            offset += 128 + entries * 20
        assert offset == 0x14C4


if __name__ == '__main__':
    main()
