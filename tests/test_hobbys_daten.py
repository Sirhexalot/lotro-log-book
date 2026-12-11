"""Hobby find areas: the data file and its resolved area links.

The file comes from `tools/build_hobbys.py`, which joins the neutral catalogue's
hobby profiles with our area tree and map list.
"""
import json
import unittest
from pathlib import Path

HIER = Path(__file__).resolve().parents[1]
DATEN = HIER / 'daten' / 'hobbys.json'


class HobbyDatenTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not DATEN.is_file():
            raise unittest.SkipTest('daten/hobbys.json fehlt (tools/build_hobbys.py)')
        cls.daten = json.loads(DATEN.read_text(encoding='utf-8'))

    def test_both_hobbies_with_their_titles(self):
        hobbys = self.daten['hobbys']
        self.assertEqual(len(hobbys), 2)
        keys = {entry['key'] for entry in hobbys.values()}
        self.assertEqual(keys, {'fishing', 'birding'})
        for entry in hobbys.values():
            self.assertTrue(entry['name'].get('de'))
            self.assertEqual(len(entry.get('titles') or []), 5)
            self.assertTrue(entry.get('items'))

    def test_every_item_has_a_region_row(self):
        quellen = self.daten['item_sources']
        self.assertEqual(len(quellen), 580)
        for ident, entry in quellen.items():
            self.assertTrue(entry['regions'], ident)
            self.assertTrue(entry['name'].get('de'), ident)

    def test_links_only_point_to_area_pages(self):
        for entry in self.daten['item_sources'].values():
            for row in entry['regions']:
                url = row.get('url')
                if url:
                    self.assertRegex(url, r'^/de/gebiet/\d+/$')
                self.assertTrue((row.get('gebiet') or {}).get('de'), row)

    def test_a_known_bird_area_is_linked(self):
        entry = self.daten['item_sources']['7006E351']
        self.assertEqual(entry['name']['en'], 'Acre-gander')
        gebiete = {(row.get('gebiet') or {}).get('de'): row for row in entry['regions']}
        self.assertIn('Ackerland', gebiete)
        self.assertTrue(gebiete['Ackerland']['url'])


if __name__ == '__main__':
    unittest.main()
