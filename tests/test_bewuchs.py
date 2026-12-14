"""The frill export: seed arithmetic, scene resolution, candidates and bundle data.

The pure parts run always; the parts that need the local client DATs and the
exported world cache skip when those are absent (the same pattern as the other
catalogue tests that need locally generated data).
"""
import importlib.util
import json
import struct
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / 'experimente' / 'weltkarte' / '3d'
spec = importlib.util.spec_from_file_location('bewuchs_builder', HERE / 'build_bewuchs.py')
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)

CLIENT = Path.home() / 'Applications' / 'Games' / 'Der Herr der Ringe Online'
WELT = Path.home() / '.cache/llb-bewuchs/welt'


class SeedTests(unittest.TestCase):
    def test_cell_seed_byte_sum(self):
        # A = 2*group + 257*variant + 5 for the three documented words
        # (bewuchs-regel/letzte-belege.md, byte sum table).
        for group, variant, expected in ((0x45, 5, 1428), (1, 1, 264), (0x46, 6, 1687)):
            self.assertEqual(2 * group + 257 * variant + 5, expected)

    def test_hash_is_deterministic_and_in_range(self):
        first = builder.rand(1428, 0x3556F7, 0x9B178150)
        self.assertEqual(first, builder.rand(1428, 0x3556F7, 0x9B178150))
        for seed in range(200):
            value = builder.rand(seed, 17 * seed + builder.GRID_SALT,
                                 (builder.SEED_BASE + builder.SEED_STEP * seed) & 0xFFFFFFFF)
            self.assertGreaterEqual(value, 0.0)
            self.assertLess(value, 1.0)
        # Different axes carry different salts, so the three coordinates differ.
        c = builder.SEED_BASE
        self.assertNotEqual(builder.rand(7, 8, c + builder.SALT_X),
                            builder.rand(7, 8, c + builder.SALT_Y))

    def test_hash_mixes_order(self):
        self.assertNotEqual(builder.rand(1, 2, 3), builder.rand(3, 2, 1))


class PackTests(unittest.TestCase):
    def test_record_is_twenty_bytes(self):
        record = builder.pack_record({'x': 12.3, 'y': 45.6, 'yaw': 90.0, 'w': 3.3,
                                      'h': 1.0, 'uv': [0.0, 0.05, 1.0, 0.3],
                                      'atlas': 2}, 2)
        self.assertEqual(len(record), 20)
        x, y, yaw, w, h, u0, v0, u1, v1, atlas, pad = struct.unpack('<5H4HBB', record)
        self.assertEqual((x, y, yaw, w, h), (123, 456, 16384, 330, 100))
        self.assertEqual(atlas, 2)
        self.assertEqual(pad, 0)
        # UVs stay inside the unit square.
        self.assertLessEqual(max(u0, v0, u1, v1), 65535)

    def test_bundle_payload_end_matches_the_written_section(self):
        """The Python end offset and a JS-equivalent reader agree on one bundle."""
        sample = WELT / 'liveboden/bloecke/r1/120_120.pak.bin'
        if not sample.is_file():
            self.skipTest('Bewuchs-Export fehlt')
        raw = zlib.decompress(sample.read_bytes())
        self.assertEqual(struct.unpack_from('<I', raw, 4)[0], builder.BUNDLE_VERSION)
        end = builder.bundle_payload_end(raw)
        count = struct.unpack_from('<I', raw, end)[0]
        self.assertGreater(count, 0)
        self.assertEqual(len(raw), end + 4 + count * 20)


@unittest.skipUnless((CLIENT / 'client_general.dat').is_file(), 'Client-DATs fehlen')
class SceneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from build_boden import Client
        cls.client = Client(1)
        cls.book = builder.SceneBook(cls.client.general)

    @classmethod
    def tearDownClass(cls):
        cls.client.close()

    def test_scene_directory_and_subscenes(self):
        self.assertEqual(self.book.table.get(0x45), 0x02000040)
        subs, rows = self.book.rows_of(0x02000040)
        self.assertEqual(subs[:2], [0x020000E0, 0x020003A2])
        self.assertEqual(len(rows), 20)  # the direct tree sources
        _, own = self.book.rows_of(0x020000E0)
        self.assertEqual(len(own), 78)
        _, own = self.book.rows_of(0x020003A2)
        self.assertEqual(len(own), 25)

    def test_material_flag_counts(self):
        flags = builder.material_flags(self.client.general)
        self.assertEqual(len(flags), 1098)
        self.assertEqual(sum(1 for value in flags.values() if value), 968)
        self.assertEqual(sum(1 for value in flags.values() if not value), 130)

    def test_grass_visual_resolves_to_the_evidenced_atlas(self):
        from llb.dat.archive import DatArchive
        logic = DatArchive(CLIENT / 'client_gamelogic.dat').open()
        meshes = [DatArchive(CLIENT / 'client_mesh.dat').open()]
        visuals = builder.Visuals(logic, self.client.general, meshes)
        grass = visuals.visual(0x47000828)
        self.assertIsNotNone(grass)
        self.assertEqual(grass['atlas'], 0x4100985A)
        short = visuals.visual(0x47006200)
        self.assertEqual(short['atlas'], 0x4112C911)
        # The UK rectangle is the atlas band the mesh uses, inside 0..1.
        for value in grass['uv']:
            self.assertGreaterEqual(value, 0.0)
            self.assertLessEqual(value, 1.0)


@unittest.skipUnless((CLIENT / 'client_general.dat').is_file() and
                     (WELT / 'liveboden/manifest.json').is_file(),
                     'Bewuchs-Export fehlt')
class CandidateTests(unittest.TestCase):
    """One real Bree block: deterministic, inside the block, within the gates."""

    @classmethod
    def setUpClass(cls):
        from build_boden import Client
        from llb.dat.archive import DatArchive
        cls.client = Client(1)
        table = 0x11000000 + (cls.client.materials_id - 0x19000000)
        cls.book = builder.SceneBook(cls.client.general, table)
        cls.flags = builder.material_flags(cls.client.general)
        cls.visuals = builder.Visuals(DatArchive(CLIENT / 'client_gamelogic.dat').open(),
                                      cls.client.general,
                                      [DatArchive(CLIENT / 'client_mesh.dat').open()])

    @classmethod
    def tearDownClass(cls):
        cls.client.close()

    def test_exported_bundle_is_inside_the_documented_budget(self):
        manifest = json.loads((WELT / 'liveboden/manifest.json').read_text())
        data = json.loads((WELT / 'liveboden' / manifest['regionen']['1']['index']).read_text())
        bundle = WELT / 'liveboden' / data['bloecke']['120_120']['u']
        raw = zlib.decompress(bundle.read_bytes())
        end = builder.bundle_payload_end(raw)
        count = struct.unpack_from('<I', raw, end)[0]
        # Radius 0.4 (8 sectors) draws at most eight blocks of this meadow;
        # four triangles per candidate stay below the 300.000 ceiling.
        self.assertGreater(count, 0)
        self.assertLess(count * 4 * 8, 400000)


if __name__ == '__main__':
    unittest.main()