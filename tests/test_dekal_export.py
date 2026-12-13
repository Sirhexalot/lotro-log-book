"""Decal export of type-2 landblock entities (13.12.2026).

The checks read the client DATs and the built object export, so they run only on
a machine that has both; without them the class skips instead of failing.
Evidence for the fields and the sample block:
~/.cache/llb-boden-back/dekals/regeln.md
"""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BAUER = ROOT / 'experimente' / 'weltkarte' / '3d' / 'build_objekte.py'
CLIENT = Path.home() / 'Applications' / 'Games' / 'Der Herr der Ringe Online'
ZIEL = Path.home() / '.cache' / 'llb-weltkarte-3d' / 'objekte'
BLOCK = 0x80217475
BLOKDATEI = ZIEL / 'region-1' / 'bloecke' / '116-117.json'
FELDER = {'iid', 'name', 'position', 'quaternion', 'ortho', 'vorlage',
          'pass', 'shader', 'textur', 'grund'}
WEGSCHLAMM = {
    'iid': '0117475000000022',
    'name': 'dec_st_shared_road_mud.entity',
    'position': [14.693298, 48.090057, 383.773651],
    'quaternion': [-0.410972, 0.374107, -0.559634, 0.614781],
    'ortho': [8.400014, 8.400014, 8.400014],
    'vorlage': '47000B49', 'pass': '310007B7', 'shader': '2B000760',
    'textur': '40001317', 'grund': None}


def lade_bauer():
    if not BAUER.is_file():
        # The builder lives in the experimental 3D folder; a checkout without
        # it skips instead of failing the suite.
        raise unittest.SkipTest(f'Objektexport fehlt: {BAUER}')
    import sys
    spec = importlib.util.spec_from_file_location('objekte_bauer', BAUER)
    modul = importlib.util.module_from_spec(spec)
    # dataclasses looks the module up in sys.modules while the class body runs
    sys.modules[spec.name] = modul
    spec.loader.exec_module(modul)
    return modul


class DekalKlasseTests(unittest.TestCase):
    def test_dekal_ist_eigene_klasse_ohne_alte_indizes_zu_verschieben(self):
        bauer = lade_bauer()
        self.assertEqual(bauer.CLASSES[-1], 'Dekal')
        self.assertEqual(bauer.CLASS_INDEX['Dekal'], 8)
        self.assertEqual(bauer.CLASS_INDEX['Gebäude'], 0)
        self.assertEqual(bauer.CLASS_INDEX['Wasser'], 7)

    def test_typ_und_funktionen_sind_da(self):
        bauer = lade_bauer()
        self.assertEqual(bauer.DECAL_TYPE, 2)
        for name in ('decal_rows', 'decal_texture', 'patch_dekals'):
            self.assertTrue(callable(getattr(bauer, name)))


class BlockdateiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not BLOKDATEI.exists():
            raise unittest.SkipTest(f'Blockdatei fehlt: {BLOKDATEI}')
        cls.datei = json.loads(BLOKDATEI.read_text(encoding='utf-8'))

    def test_der_belegte_wegschlamm_steht_mit_seinen_werten_da(self):
        treffer = [row for row in self.datei.get('dekals') or []
                   if row['iid'] == WEGSCHLAMM['iid']]
        self.assertEqual(len(treffer), 1)
        self.assertEqual(treffer[0], WEGSCHLAMM)

    def test_block_haelt_zwei_wegschlamm_dekals(self):
        # The evidence note named one placement; the block stores two. The
        # second one is named here instead of being folded into the first.
        rows = [row for row in self.datei.get('dekals') or []
                if row['name'] == 'dec_st_shared_road_mud.entity']
        self.assertEqual([row['iid'] for row in rows],
                         ['0117475000000022', '0117475000000023'])

    def test_objekte_bleiben_unberuehrt(self):
        self.assertIn('objekte', self.datei)
        self.assertTrue(self.datei['objekte'])
        # A decal is not an object row: every object keeps a class index below
        # the new one, so the mesh indices stay valid.
        self.assertTrue(all(row[0] < 8 for row in self.datei['objekte']))

    def test_jede_zeile_traegt_nur_benannte_felder(self):
        for row in self.datei.get('dekals') or []:
            self.assertEqual(set(row), FELDER)
            for key in ('iid', 'name', 'position', 'vorlage'):
                self.assertIsNotNone(row[key])
            if row['textur'] is None:
                self.assertTrue(row['grund'])


class LeserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_cell_1.dat').exists():
            raise unittest.SkipTest('Client-DATs fehlen')

    def test_leser_und_blockdatei_stimmen_ueberein(self):
        import sys
        sys.path.insert(0, str(ROOT / 'experimente' / 'weltkarte' / '3d'))
        sys.path.insert(0, str(Path.home() / 'Developer' / 'Lotro' / 'lotro-dat-exporter'))
        from llb.dat.archive import DatArchive
        from llb.dat.properties import PROPERTY_REGISTRY_ID, PropertyDecoder, load_registry
        bauer = lade_bauer()
        with DatArchive(CLIENT / 'client_gamelogic.dat') as logic, \
                DatArchive(CLIENT / 'client_general.dat') as general, \
                DatArchive(CLIENT / 'client_cell_1.dat') as cells:
            decoder = PropertyDecoder(load_registry(logic.read(PROPERTY_REGISTRY_ID)))
            rows = bauer.decal_rows(bauer.read_block(cells.read(BLOCK), decoder),
                                    logic, general, {})
        if not BLOKDATEI.exists():
            self.skipTest(f'Blockdatei fehlt: {BLOKDATEI}')
        self.assertEqual(rows, json.loads(BLOKDATEI.read_text(encoding='utf-8'))['dekals'])

    def test_bauschritt_schreibt_objekte_und_dekals(self):
        # Regression: the block loop must not let the decal keys replace the
        # object rows of the same block.
        import tempfile
        bauer = lade_bauer()
        with tempfile.TemporaryDirectory() as tmp:
            bauer.build(CLIENT, Path(tmp), [1], bounds=(116, 116, 117, 117),
                        log=lambda *_: None)
            payload = json.loads((Path(tmp) / 'region-1' / 'bloecke' / '116-117.json')
                                 .read_text(encoding='utf-8'))
        self.assertTrue(payload['objekte'])
        self.assertEqual([row['iid'] for row in payload['dekals']],
                         ['0117475000000022', '0117475000000023'])


if __name__ == '__main__':
    unittest.main()
