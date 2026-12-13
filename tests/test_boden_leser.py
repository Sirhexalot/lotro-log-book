"""Readers of the client ground records: material table, terrain record and
the coarse base grid.

The synthetic cases pin the bytes the parser has to accept; the client cases
use the locally installed game data and are skipped where it is absent.
"""
import hashlib
import importlib.util
import struct
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
THREED = ROOT / 'experimente' / 'weltkarte' / '3d'
DATEXPORT = Path.home() / 'Developer' / 'Lotro' / 'lotro-dat-exporter'
sys.path.insert(0, str(THREED))
sys.path.insert(0, str(DATEXPORT))

try:
    # The reader lives in the experimental 3D folder; a checkout without it
    # skips instead of failing the suite.
    SPEC = importlib.util.spec_from_file_location('build_boden', THREED / 'build_boden.py')
    boden = importlib.util.module_from_spec(SPEC)
    SPEC.loader.exec_module(boden)
    HAS_READER = True
except (ImportError, ModuleNotFoundError, FileNotFoundError, OSError):
    boden = None
    HAS_READER = False

CLIENT = Path.home() / 'Applications' / 'Games' / 'Der Herr der Ringe Online'
REGIONS = (1, 2, 6, 14)
HAS_CLIENT = HAS_READER and (CLIENT / 'client_general.dat').is_file() and all(
    (CLIENT / f'client_cell_{region}.dat').is_file() for region in REGIONS)

# Region 1 before the base grid was added: heights and triangle indices must
# stay byte for byte the same.
REGION1 = {
    (117, 119): ('5606a0e89c479053ddd19d3f9d4a0bcf0e12ca5e1ae09c2e135ad5fa61e113c0',
                 'dfc076da3bded7773548306be65a52037ad545c68af8d65b8b01a96c6e9b36b0',
                 18360, 14, 0x1256),
    (118, 119): ('50d9bfcda198a741618603c0314c9b939284978ef913393f892f5adddd4d9c04',
                 '0fc28312acfc7cf9808f676c2253e6080ccdc447e4f4e671d4ad2853cced1a50',
                 23622, 22, 0x12DE),
    (119, 117): ('5da4aaa47ba204b64b5d78ae9f301fecdc35c45bbf3a0cac05078882a71f31de',
                 '6c670f242c7df74282b3424eb51cbc1552ac862983ccd467653705ac4b51eed6',
                 18024, 18, 0x129A),
    (119, 120): ('19cc867d975083628f4660396a261e598163291cdd15f4f8467f7e99e781fbcc',
                 '4fd01e88a69cfdeeab68f82de31bac68cfcbaf95e4c4749c77abc29b243a12d8',
                 16440, 14, 0x1256),
}


def sha(values):
    return hashlib.sha256(b''.join(int(v).to_bytes(2, 'little') for v in values)).hexdigest()


def material_row(mid, name, extra=False):
    tail = bytearray(90)
    struct.pack_into('<I', tail, 0, 12)               # depth
    struct.pack_into('<I', tail, 4, 0x40000001)       # diffuse did
    tail[62:65] = b'\x11\x22\x33'                     # colour field
    if extra:
        block = bytearray(36)
        struct.pack_into('<I', block, 32, 3)          # marker at end+72
        tail = tail[:40] + block + tail[40:]
    return struct.pack('<IB', mid, len(name)) + name.encode() + bytes(tail)


def material_table(rows):
    data = struct.pack('<II', 0x19000000, len(rows))
    return data + b''.join(material_row(*row) for row in rows)


def terrain_record(did, gap, base_value, ceiling=False):
    head = struct.pack('<IIII', did, 0, 0, 1089) + struct.pack('<1089H', *([100] * 1089))
    filler = struct.pack('<289I', *([0] * 289))
    rows = [(2, 0x41000001, 0, 0, 1, 5, 3)]
    table = struct.pack('<I', len(rows))
    for row in rows:
        table += struct.pack('<IIB4H', *row)
    indices = struct.pack('<3H', 5, 6, 7)
    base = struct.pack('<1024H', *([base_value] * 1023 + [13]))
    data = head + filler + table + b'\x00' * gap + indices + b'\x00\x00' + base
    if ceiling:
        rows2 = [(30, 0, 0, 0, 1, 0, 3)]
        table2 = struct.pack('<I', len(rows2)) + b''.join(
            struct.pack('<IIB4H', *row) for row in rows2)
        data += table2 + b'\x00\x00' + struct.pack('<3H', 0, 1, 2)
    return data


def base_only_record(did, base_value=537, mark=True):
    """A table with faces=0 and its base grid behind the rows (80019028)."""
    head = struct.pack('<IIII', did, 0, 0, 1089) + struct.pack('<1089H', *([100] * 1089))
    filler = struct.pack('<289I', *([0] * 289))
    rows = [(537, 0, 1, 0, 0, 0, 0)]
    table = struct.pack('<I', len(rows)) + b''.join(
        struct.pack('<IIB4H', *row) for row in rows)
    grid = struct.pack('<1024H', *([base_value] * 1024))
    marker = b'\x84\x00' if mark else b'\x00\x00'
    return head + filler + table + b'\x00' + marker + grid


def stub_then_full_record(did):
    """A degenerate stub table in front of the real one (80017574/80017773)."""
    head = struct.pack('<IIII', did, 0, 0, 1089) + struct.pack('<1089H', *([100] * 1089))
    filler = struct.pack('<289I', *([0] * 289))
    stub = struct.pack('<I', 1) + struct.pack('<IIB4H', 0, 0, 0, 0, 1, 5, 3)
    stub += struct.pack('<3H', 5, 5, 7)
    rows = [(2, 0x41000001, 0, 0, 2, 7, 4)]
    table = struct.pack('<I', len(rows)) + b''.join(
        struct.pack('<IIB4H', *row) for row in rows)
    indices = struct.pack('<6H', 7, 8, 9, 9, 8, 10)
    grid = struct.pack('<1024H', *([9] * 1024))
    return head + filler + stub + b'\x00' * 16 + table + b'\x00\x00' + indices + b'\x84\x00' + grid


class MaterialTableTests(unittest.TestCase):
    def setUp(self):
        if not HAS_READER:
            self.skipTest('exporter and PIL needed')

    def test_rows_of_90_and_126_bytes(self):
        # 205 stays short, 206 carries the inserted block: one file, both rows.
        parsed = boden.parse_materials(
            material_table([(0, 'Ground_Grass_Green'), (206, 'Liquid_Flow', True)]))
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0].depth, 12)
        self.assertEqual(parsed[0].diffuse, 0x40000001)
        self.assertEqual(parsed[0].extra, b'')
        self.assertEqual(len(parsed[206].extra), 36)
        self.assertEqual(parsed[206].extra[32:36], b'\x03\x00\x00\x00')
        short = boden.parse_materials(material_table([(0, 'A'), (205, 'Still')]))
        self.assertEqual([bool(m.extra) for m in short.values()], [False, False])

    def test_colour_field_follows_the_row_length(self):
        data = material_table([(0, 'A'), (206, 'Flow', True)])
        colours = {}
        offset = 8
        for index in range(2):
            mid, size = struct.unpack_from('<IB', data, offset)
            end = offset + 5 + size
            tail = boden.material_row_tail(data, end, index == 1)
            at = end + (62 if tail == 90 else 98)
            colours[mid] = tuple(data[at:at + 3])
            offset = end + tail
        self.assertEqual(colours[0], (0x11, 0x22, 0x33))
        self.assertEqual(colours[206], (0x11, 0x22, 0x33))

    def test_truncated_table_is_rejected(self):
        data = material_table([(0, 'A'), (1, 'B')])
        with self.assertRaises(ValueError):
            boden.parse_materials(data[:-5])

    def test_wrong_id_is_rejected(self):
        data = material_table([(0, 'A')])
        with self.assertRaises(ValueError):
            boden.parse_materials(data, 0x1900000A)


class TerrainRecordTests(unittest.TestCase):
    def setUp(self):
        if not HAS_READER:
            self.skipTest('exporter and PIL needed')

    def test_index_buffer_one_byte_after_the_rows(self):
        data = terrain_record(0x80016F68, gap=1, base_value=6)
        heights, layers, indices, basis, ceiling, index_base = boden.parse_record(data, 0x80016F68)
        self.assertEqual(len(heights.values), 1089)
        self.assertEqual(indices, (5, 6, 7))
        self.assertEqual(index_base, boden.TABLE_SCAN_START + 1156 + 4 + 17 + 1)
        self.assertEqual(len(basis), 1024)
        self.assertEqual(basis[0], 6)
        self.assertEqual(basis[-1], 13)
        self.assertEqual(ceiling, [])

    def test_index_buffer_at_the_observed_gaps(self):
        for gap in range(0, 9):
            data = terrain_record(0x80010000, gap=gap, base_value=7)
            _, _, indices, _, _, _ = boden.parse_record(data, 0x80010000)
            self.assertEqual(indices, (5, 6, 7), gap)

    def test_second_table_is_kept_as_ceiling(self):
        data = terrain_record(0x80023190, gap=2, base_value=6, ceiling=True)
        _, layers, _, _, ceiling, _ = boden.parse_record(data, 0x80023190)
        self.assertEqual([row[0] for row in layers], [2])
        self.assertEqual(len(ceiling), 1)
        rows, indices = ceiling[0]
        self.assertEqual([row[0] for row in rows], [30])
        self.assertEqual(indices, (0, 1, 2))

    def test_broken_index_chain_is_rejected(self):
        data = terrain_record(0x80010000, gap=2, base_value=6)
        broken = bytearray(data)
        struct.pack_into('<H', broken, boden.TABLE_SCAN_START + 1156 + 4 + 17 + 2, 9)
        with self.assertRaises(ValueError):
            boden.parse_record(bytes(broken), 0x80010000)

    def test_table_without_faces_carries_the_base_grid(self):
        # 2.412 bundles: no triangle, but marker 84 00 and the 32x32 grid.
        data = base_only_record(0x80019028)
        _, layers, indices, basis, ceiling, index_base = boden.parse_record(data, 0x80019028)
        self.assertEqual([row[4] for row in layers], [0])
        self.assertEqual(indices, ())
        self.assertEqual(ceiling, [])
        self.assertEqual(index_base, boden.TABLE_SCAN_START + 1156 + 4 + 17)
        self.assertEqual(basis, [537] * 1024)

    def test_table_without_faces_and_without_marker_stays_empty(self):
        # 3.723 bundles: no grid at all, the block stays a heightfield.
        data = base_only_record(0x80012F62, mark=False)
        with self.assertRaises(ValueError):
            boden.parse_record(data, 0x80012F62)

    def test_degenerate_stub_gives_way_to_the_real_table(self):
        # 80017574/80017773: a zero-area triangle in front of the real table.
        data = stub_then_full_record(0x80017574)
        _, layers, indices, basis, ceiling, _ = boden.parse_record(data, 0x80017574)
        self.assertEqual([row[4] for row in layers], [2])
        self.assertEqual(indices, (7, 8, 9, 9, 8, 10))
        self.assertEqual(len(ceiling), 1)
        self.assertEqual(ceiling[0][1], (5, 5, 7))
        self.assertEqual(basis, [9] * 1024)


@unittest.skipUnless(HAS_CLIENT, 'client DAT data not installed')
class ClientRecordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.clients = {region: boden.Client(region) for region in REGIONS}

    @classmethod
    def tearDownClass(cls):
        for client in cls.clients.values():
            client.close()

    def test_region_6_material_table_is_read_completely(self):
        client = self.clients[6]
        self.assertEqual(client.materials_id, 0x1900000A)
        self.assertEqual(len(client.materials), 467)
        long_rows = [m for m in client.materials.values() if m.extra]
        self.assertEqual(len(long_rows), 165)
        self.assertTrue(all(len(m.extra) == 36 for m in long_rows))

    def test_region_6_block_96_82(self):
        client = self.clients[6]
        block = client.block(82, 96)
        active = [row for row in block.layers if row[4]]
        self.assertEqual(len(block.layers), 47)
        self.assertEqual(len(active), 33)
        chains = []
        for row in active:
            mip = client.first_mip(client.materials[row[0]])
            self.assertIsNotNone(mip, row[0])
            if mip not in chains:
                chains.append(mip)
        self.assertEqual(len(chains), 13)
        self.assertIsNotNone(block.basis)
        self.assertEqual(len(block.basis), 1024)

    def test_104_111_index_and_base_grid(self):
        block = self.clients[1].block(111, 104)
        self.assertEqual(block.index_base, 0x1220)
        self.assertEqual(len(block.indices), 48)
        self.assertEqual((min(block.indices), max(block.indices)), (0, 70))
        self.assertEqual(block.ceiling, [])
        counts = Counter(block.basis)
        self.assertEqual(counts[6], 1023)
        self.assertEqual(counts[13], 1)

    def test_119_120_missing_vertices_carry_base_material(self):
        block = self.clients[1].block(120, 119)
        used = set(block.indices)
        missing = [v for v in range(1089) if v not in used]
        self.assertEqual(len(missing), 60)
        values = {block.basis[min(v // 33, 31) * 32 + min(v % 33, 31)] for v in missing}
        self.assertEqual(values, {2})

    def test_interior_second_table_is_the_ceiling(self):
        for region, by, bx in [(2, 144, 49), (14, 203, 10)]:
            block = self.clients[region].block(bx, by)
            self.assertEqual(len(block.ceiling), 1, (by, bx))
            rows, indices = block.ceiling[0]
            self.assertTrue(indices)
            names = [self.clients[region].materials[row[0]].name
                     for row in rows if row[4]]
            self.assertIn('Ground_Moria_WL_Roughstone_Ceiling', names, (by, bx))

    def test_80017574_and_80017773_use_their_second_table(self):
        # A degenerate stub in front, the real floor behind it, the grid behind that.
        for by, bx, faces, raster in ((116, 117, 5166, 40), (115, 119, 6192, 675)):
            block = self.clients[1].block(bx, by)
            self.assertEqual(sum(row[4] for row in block.layers), faces, (by, bx))
            self.assertEqual(len(block.indices), 3 * faces, (by, bx))
            self.assertEqual(len(block.ceiling), 1, (by, bx))
            self.assertEqual(sum(row[4] for row in block.ceiling[0][0]), 1, (by, bx))
            self.assertEqual(len(block.basis), 1024, (by, bx))
            self.assertEqual(Counter(block.basis).most_common(1)[0][0], raster, (by, bx))

    def test_80019028_carries_its_base_grid(self):
        # 2.412 records: no face, but the whole ground as the 32x32 grid.
        block = self.clients[1].block(144, 40)
        self.assertEqual(sum(row[4] for row in block.layers), 0)
        self.assertEqual(block.indices, ())
        self.assertEqual(block.ceiling, [])
        self.assertEqual(Counter(block.basis).most_common(1), [(537, 1024)])

    def test_80012F62_stays_a_heightfield(self):
        with self.assertRaises(ValueError):
            self.clients[1].block(47, 98)

    def test_region_1_is_unchanged(self):
        client = self.clients[1]
        for (by, bx), (heights, indices, count, layers, index_base) in REGION1.items():
            block = client.block(bx, by)
            self.assertEqual(sha(block.heights.values), heights, (by, bx))
            self.assertEqual(sha(block.indices), indices, (by, bx))
            self.assertEqual(len(block.indices), count, (by, bx))
            self.assertEqual(len(block.layers), layers, (by, bx))
            self.assertEqual(block.index_base, index_base, (by, bx))
            self.assertEqual(block.ceiling, [], (by, bx))
            self.assertEqual(len(block.basis), 1024, (by, bx))


if __name__ == '__main__':
    unittest.main()
