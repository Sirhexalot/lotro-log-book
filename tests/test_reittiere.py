"""Mounts: one entry per collectible, its sets, page models and index.

The catalogue already joins horse and pony; this test holds that join, the
collection titles and the list index together. Run
`tools/build_reittiere.py` and `tools/build_php_data.py` first; the page-model
checks skip when the prepared data is absent.
"""
import json
import os
import sys
import unittest
from pathlib import Path

HIER = Path(__file__).resolve().parents[1]
DATEN = HIER / 'daten'
sys.path.insert(0, str(HIER / 'tools'))
from mount_viewmodel import mount_index, mount_view  # noqa: E402

PHPDATA = Path(os.environ.get('LLB_DATA') or Path.home() / '.cache/llb-php/phpdata')
ROTBRAUN = '7001B4B0'


class ReittiereTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        datei = DATEN / 'reittiere.json'
        if not datei.is_file():
            raise unittest.SkipTest('daten/reittiere.json fehlt – tools/build_reittiere.py zuerst')
        cls.reittiere = json.loads(datei.read_text(encoding='utf-8'))['reittiere']

    def test_every_mount_has_three_names_and_one_entry_per_collectible(self):
        self.assertEqual(len(self.reittiere), 335)
        for ident, eintrag in self.reittiere.items():
            self.assertRegex(ident, r'^[0-9A-F]{8}$')
            for sprache in ('de', 'en', 'fr'):
                self.assertTrue((eintrag.get('name') or {}).get(sprache),
                                '%s ohne %s-Namen' % (ident, sprache))

    def test_rider_sizes_share_one_entry(self):
        eintrag = self.reittiere[ROTBRAUN]
        self.assertEqual(eintrag['name']['de'], 'Rotbrauner')
        self.assertEqual([v['size'] for v in eintrag['variants']], ['horse', 'pony'])
        self.assertEqual(eintrag['variants'][1]['name']['de'], 'Rotbraunes Pony')

    def test_collections_are_joined_by_piece_id(self):
        with_sets = [e for e in self.reittiere.values() if e['sets']]
        self.assertEqual(len(with_sets), 51)
        eintrag = with_sets[0]
        sammlung = eintrag['sets'][0]
        self.assertRegex(sammlung['id'], r'^[0-9A-F]{8}$')
        self.assertTrue(sammlung['name']['de'])

    def test_the_page_names_the_other_rider_size(self):
        seite = mount_view('de', self.reittiere[ROTBRAUN])
        self.assertEqual(seite['name'], 'Rotbrauner')
        self.assertEqual(seite['alternative'], ['Rotbraunes Pony'])
        self.assertIn('Hengstacker-Hof', seite['source'])
        self.assertEqual(seite['symbol'], self.reittiere[ROTBRAUN]['icon'])
        self.assertIn('Rotbrauner', seite['seo']['title'])

    def test_a_set_name_is_listed_once_per_page(self):
        eintrag = next(e for e in self.reittiere.values() if len(e['sets']) > 1)
        seite = mount_view('de', eintrag)
        namen = [sammlung['name'] for sammlung in seite['collections']]
        self.assertEqual(len(namen), len(set(namen)))

    def test_index_counts_and_alternative_search(self):
        index = mount_index('de', self.reittiere)
        self.assertEqual(index['counts'],
                         {'total': 335, 'visible': 293, 'store': 79, 'collection': 51})
        treffer = [row for row in index['mounts'] if 'rotbraunes pony' in row['search']]
        self.assertIn(ROTBRAUN, [row['id'] for row in treffer])

    def test_prepared_pages_and_index_exist(self):
        for sprache in ('de', 'en', 'fr'):
            shard = PHPDATA / sprache / 'page-mount'
            if not shard.is_dir():
                self.skipTest('page-mount fehlt – tools/build_php_data.py zuerst')
            index = json.loads((PHPDATA / sprache / 'mounts-index.json').read_text(encoding='utf-8'))
            self.assertEqual(index['counts']['total'], 335, sprache)
            self.assertTrue(index['mounts'][0]['name'], sprache)

    def test_central_search_carries_mounts(self):
        datei = HIER / 'web' / 'suche-de.js'
        if not datei.is_file():
            self.skipTest('web/suche-de.js fehlt – build_suche.py zuerst')
        text = datei.read_text(encoding='utf-8')
        self.assertIn('["m","7001B4B0","Rotbrauner"', text)


if __name__ == '__main__':
    unittest.main()
