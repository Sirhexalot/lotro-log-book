"""The Bullroarer test hub is no part of the live-server catalogue.

The Eyes and Guard Tavern (and the two test areas next to it) is shipped in
every client but only the test server opens it. Its NPCs sell endgame gear for
test currencies, so a vendor page for them would describe something no player
can visit. `tools/zonen.py` marks such places by their client area id.
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))
import build_haendler
import zonen


def platz(testort=False, ort_en=''):
    return {'ort': {'en': ort_en}, 'testort': testort} if testort else {'ort': {'en': ort_en}}


def haendler(name, plaetze):
    return {'name': {'en': name}, 'places': plaetze}


class TestHubAreasTest(unittest.TestCase):
    def test_the_client_test_areas_are_known(self):
        self.assertIn(1879140598, zonen.TESTORTE)  # Eyes and Guard Tavern
        self.assertIn(1879087594, zonen.TESTORTE)  # tavern room
        self.assertIn(1879063920, zonen.TESTORTE)  # Test
        self.assertIn(1879224060, zonen.TESTORTE)  # Mount Test Area


class TestHubFilterTest(unittest.TestCase):
    def test_vendor_with_only_the_test_place_disappears(self):
        rows = {'7003E002': haendler('Edgecase', [platz(True)])}
        self.assertEqual(build_haendler.ohne_testorte(rows), {})

    def test_copied_npc_keeps_its_real_places(self):
        rows = {'7000BF4F': haendler('Orion', [
            platz(True),
            platz(False, 'Glân Vraig'),
        ])}
        sauber = build_haendler.ohne_testorte(rows)['7000BF4F']
        self.assertEqual([p['ort']['en'] for p in sauber['places']], ['Glân Vraig'])

    def test_copied_real_vendor_keeps_its_page_without_a_place(self):
        # Relic of Umbar is a real vendor whose only recorded position is the
        # tavern copy; its page stays, only the place goes.
        rows = {'70071EA1': haendler('Relik von Umbar', [platz(True)])}
        sauber = build_haendler.ohne_testorte(rows)['70071EA1']
        self.assertEqual(sauber['places'], [])

    def test_qa_vendor_without_another_place_disappears(self):
        rows = {'7003DFFE': haendler('Squidtank', [platz(True)])}
        self.assertEqual(build_haendler.ohne_testorte(rows), {})

    def test_vendor_without_a_place_stays(self):
        rows = {'70000001': haendler('Händler', [])}
        self.assertIn('70000001', build_haendler.ohne_testorte(rows))

    def test_regular_place_stays(self):
        rows = {'70000002': haendler('Bert Goldblatt', [platz(False, 'Südbree')])}
        self.assertIn('70000002', build_haendler.ohne_testorte(rows))


class BuiltVendorDataTest(unittest.TestCase):
    """The built catalogue must not carry a test area in any language."""

    @classmethod
    def setUpClass(cls):
        pfad = ROOT / 'daten/haendler.json'
        if not pfad.is_file():
            raise unittest.SkipTest('daten/haendler.json not built')
        cls.vendors = json.loads(pfad.read_text(encoding='utf-8'))['vendors']

    def test_real_tavern_copy_is_in_the_catalogue(self):
        self.assertIn('70071EA1', self.vendors)
        self.assertEqual(self.vendors['70071EA1']['places'], [])

    def test_qa_vendors_are_not_in_the_catalogue(self):
        for ident in ('7003E002', '7003DFFE'):
            self.assertNotIn(ident, self.vendors)

    def test_no_vendor_stands_in_a_test_area(self):
        verboten = {'Eyes and Guard Tavern', 'The Eyes and Guard Tavern',
                    'Gasthaus „Zum Wachsamen Auge“',
                    'Taverne des Yeux du Garde', 'Test', 'Mount Test Area'}
        treffer = [ident for ident, row in self.vendors.items()
                   for place in row.get('places') or []
                   if ((place.get('ort') or {}).get('en') in verboten
                       or (place.get('ort') or {}).get('de') in verboten
                       or (place.get('ort') or {}).get('fr') in verboten)]
        self.assertEqual(treffer, [])


if __name__ == '__main__':
    unittest.main()
