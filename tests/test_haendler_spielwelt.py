"""The Bullroarer test hub is no part of the live-server catalogue.

The Eyes and Guard Tavern exists only in the preview client. Its NPCs sell
endgame gear for test currencies, so a vendor page for them would describe
something no player can visit.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_haendler


def platz(ort_en, ort_de=''):
    return {'ort': {'en': ort_en, 'de': ort_de}}


def haendler(name, plaetze):
    return {'name': {'en': name}, 'places': plaetze}


class TestHubFilterTest(unittest.TestCase):
    def test_vendor_with_only_the_test_place_disappears(self):
        rows = {'7003E002': haendler('Edgecase', [platz('Eyes and Guard Tavern')])}
        self.assertEqual(build_haendler.nur_spielwelt(rows), {})

    def test_article_variant_of_the_name_is_recognised(self):
        rows = {'7003E010': haendler('Tybur', [platz('The Eyes and Guard Tavern')])}
        self.assertEqual(build_haendler.nur_spielwelt(rows), {})

    def test_copied_npc_keeps_its_real_places(self):
        rows = {'7000BF4F': haendler('Orion', [
            platz('Eyes and Guard Tavern'),
            platz('Glân Vraig'),
        ])}
        sauber = build_haendler.nur_spielwelt(rows)['7000BF4F']
        self.assertEqual([p['ort']['en'] for p in sauber['places']], ['Glân Vraig'])

    def test_vendor_without_a_place_stays(self):
        rows = {'70000001': haendler('Händler', [])}
        self.assertIn('70000001', build_haendler.nur_spielwelt(rows))

    def test_regular_place_stays(self):
        rows = {'70000002': haendler('Bert Goldblatt', [platz('Südbree')])}
        self.assertIn('70000002', build_haendler.nur_spielwelt(rows))


class BuiltVendorDataTest(unittest.TestCase):
    """The built catalogue must not carry the test hub in any language."""

    @classmethod
    def setUpClass(cls):
        pfad = Path(__file__).resolve().parents[1] / 'daten/haendler.json'
        if not pfad.is_file():
            raise unittest.SkipTest('daten/haendler.json not built')
        cls.vendors = json.loads(pfad.read_text(encoding='utf-8'))['vendors']

    def test_no_vendor_stands_in_the_test_tavern(self):
        treffer = [ident for ident, row in self.vendors.items()
                   if any('Eyes and Guard Tavern'
                          in ((place.get('ort') or {}).get('en') or '')
                          for place in row.get('places') or [])]
        self.assertEqual(treffer, [])


if __name__ == '__main__':
    unittest.main()
