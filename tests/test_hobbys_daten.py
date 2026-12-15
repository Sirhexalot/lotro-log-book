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
            for titel in entry.get('titles') or []:
                for sprache in ('de', 'en', 'fr'):
                    self.assertTrue((titel.get('name') or {}).get(sprache),
                                    '%s: Titel ohne %s-Namen' % (entry.get('key'), sprache))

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


class HobbyFacetteTest(unittest.TestCase):
    """The find area facet and the item rows speak the same keys.

    Older builds keyed the facet by the area name while the rows carried the
    map id, so most options stayed empty and the areas the items name had no
    option at all. The view model now takes both from the rows.
    """

    @classmethod
    def setUpClass(cls):
        if not DATEN.is_file():
            raise unittest.SkipTest('daten/hobbys.json fehlt (tools/build_hobbys.py)')
        import sys
        sys.path.insert(0, str(HIER / 'tools'))
        import hobby_viewmodel
        cls.daten = json.loads(DATEN.read_text(encoding='utf-8'))
        cls.seiten = {(lang, ident): hobby_viewmodel.hobby_view(lang, ident, entry,
                                                                cls.daten['item_sources'])
                      for ident, entry in cls.daten['hobbys'].items()
                      for lang in ('de', 'en', 'fr')}

    def test_every_option_has_a_count_and_a_name(self):
        for (lang, ident), seite in self.seiten.items():
            labels = seite['filter']['labels']['region']
            gezaehlt = set()
            for row in seite['filter']['rows']:
                gezaehlt.update(row['r'])
            self.assertEqual(set(labels), gezaehlt, '%s/%s: Facette und Zeilen passen nicht' % (lang, ident))
            self.assertTrue(all(labels.values()), '%s/%s: Option ohne Namen' % (lang, ident))

    def test_the_rows_and_the_facet_use_the_map_key(self):
        seite = self.seiten[('de', '7000EE1E')]
        labels = seite['filter']['labels']['region']
        self.assertTrue(any(key.isdigit() for key in labels),
                        'kein Gebiet über die Kartenkennung verknüpft')
        self.assertIn('Angmar', labels.values())


if __name__ == '__main__':
    unittest.main()
