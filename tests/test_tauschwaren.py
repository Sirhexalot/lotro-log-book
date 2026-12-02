"""Barter lists and their cost sources."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from barter_viewmodel import barter_index, barter_pages, ware_pages


def lade(name):
    return json.loads((ROOT / 'daten' / name).read_text(encoding='utf-8'))


@unittest.skipUnless((ROOT / 'daten/tauschwaren.json').is_file(), 'Tauschdaten fehlen')
class TauschwarenTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.daten = lade('tauschwaren.json')
        cls.haendler = lade('haendler.json')['vendors']
        cls.items = lade('items.json')['items']
        cls.maps = {str(row['idx']): row for row in lade('karten.json')}

    def test_every_list_has_a_vendor_and_an_offer(self):
        for ident, profile in self.daten['profiles'].items():
            self.assertTrue(profile['vendors'], ident)
            self.assertTrue(profile['offers'], ident)

    def test_list_names_are_cleaned(self):
        index = barter_index(self.daten, 'de', self.haendler, self.maps)
        for row in index['profiles']:
            self.assertNotIn('${PLAYERNAME', row['name'])

    def test_token_of_resolution_has_chests_and_offers(self):
        marke = self.daten['costs']['7005A002']
        self.assertFalse(marke['in_catalogue'])
        self.assertEqual(marke['offer_count'], 216)
        orte = {row['area']['de'] for row in marke['sources']['chests']}
        self.assertIn('Agoroth, die Schmale Senke', orte)
        self.assertIn('Klage der Weide', orte)
        mengen = {(row['tier'], row['qty']) for row in marke['sources']['chests']}
        self.assertIn(('3', 6), mengen)
        self.assertIn(('4', 10), mengen)
        self.assertIn(('5', 14), mengen)

    def test_motes_have_disenchant_sources(self):
        staub = self.daten['costs']['7004A3B7']
        self.assertTrue(staub['in_catalogue'])
        zerlegung = staub['sources']['disenchant']
        self.assertGreater(zerlegung['rows'], 1000)
        self.assertIn('10', zerlegung['quantities'])

    def test_detail_and_ware_pages_carry_names(self):
        pages = barter_pages(self.daten, 'de', self.haendler, self.maps,
                             set(self.items), {})
        self.assertIn('70057278', pages)
        self.assertTrue(pages['70057278']['offers'])
        ware = ware_pages(self.daten, 'de', set(self.items), {})
        self.assertIn('7005A002', ware)
        self.assertTrue(ware['7005A002']['offers'][0]['profile_name'])
        self.assertTrue(ware['7005A002']['chests'])


if __name__ == '__main__':
    unittest.main()
