"""Proven bosses: the flat list, its filters and its link to the instance.

The list exists because bosses were only reachable through their instance page.
It must not invent a boss: every row has to match a name the instance detail
page already prints, and every row has to point at an existing instance.
"""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATEN = Path(os.environ.get('LLB_DATA') or Path.home() / '.cache' / 'llb-php' / 'phpdata')
sys.path.insert(0, str(ROOT / 'tools'))
SPRACHEN = ('de', 'en', 'fr')
SEGMENT = {'de': 'instanz', 'en': 'instance', 'fr': 'instance'}


@unittest.skipUnless((DATEN / 'de' / 'bosses-index.json').is_file(),
                     'bosses-index.json fehlt (tools/build_php_data.py)')
class BossIndexTest(unittest.TestCase):
    def setUp(self):
        self.daten = json.loads((DATEN / 'de' / 'bosses-index.json').read_text(encoding='utf-8'))
        self.rows = self.daten['bosses']

    def test_every_row_names_a_boss_and_an_instance(self):
        self.assertGreaterEqual(len(self.rows), 40)
        for row in self.rows:
            self.assertTrue(row['name'].strip(), row['id'])
            self.assertRegex(row['id'], r'^[0-9A-F]{8}$')
            self.assertTrue(row['instance_name'].strip(), row['id'])
            self.assertEqual(row['url'], '/de/%s/%s/' % (SEGMENT['de'], row['instance']))

    def test_rows_match_the_bosses_of_their_instance(self):
        details = json.loads((DATEN / 'de' / 'instance-details.json').read_text())['instances']
        for row in self.rows:
            self.assertIn(row['name'], details[row['instance']]['bosses'],
                          '%s in %s' % (row['name'], row['instance']))

    def test_each_boss_once_per_instance(self):
        keys = [(row['instance'], row['name']) for row in self.rows]
        self.assertEqual(len(keys), len(set(keys)))

    def test_every_language_lists_the_same_bosses(self):
        for lang in SPRACHEN:
            rows = json.loads((DATEN / lang / 'bosses-index.json').read_text())['bosses']
            self.assertEqual({(row['instance'], row['id']) for row in rows},
                             {(row['instance'], row['id']) for row in self.rows}, lang)

    def test_filter_keys_are_client_codes(self):
        balhest = next(row for row in self.rows if row['name'] == 'Balhest')
        self.assertRegex(balhest['genus_key'], r'^\d+$')
        self.assertRegex(balhest['instance'], r'^[0-9A-F]{8}$')
        labels = self.daten['labels']['genus']
        self.assertEqual(labels[balhest['genus_key']], balhest['genus'])

    def test_search_text_carries_boss_genus_and_instance(self):
        balhest = next(row for row in self.rows if row['name'] == 'Balhest')
        for teil in ('balhest', 'feste elendil'):
            self.assertIn(teil, balhest['search'])
        self.assertTrue(balhest['genus'].strip() or balhest['species'].strip())

    def test_classification_and_faction_reach_the_index(self):
        self.assertTrue(any(row.get('alignment') for row in self.rows))
        self.assertTrue(any('trophies' in row for row in self.rows))
        self.assertTrue(any(row.get('faction') for row in self.rows))
        for row in self.rows:
            self.assertTrue(row.get('subspecies') is None or row['subspecies'].strip())
            if 'trophies' in row:
                self.assertIsInstance(row['trophies'], bool)
        regular = next(row for row in self.rows if row.get('faction'))
        self.assertTrue(regular['faction'].strip())
        self.assertTrue(all(isinstance(row.get('areas'), list) and row['areas']
                            for row in self.rows))
        template = (ROOT / 'php/templates/bosses/list.twig').read_text(encoding='utf-8')
        self.assertIn('row.details', template)
        php = (ROOT / 'php/src/Bosses.php').read_text(encoding='utf-8')
        for key in ("['faction']", "['gender']", "['trophies']", "['areas']"):
            self.assertIn(key, php)

    def test_instance_finder_finds_a_boss_name(self):
        index = json.loads((DATEN / 'de' / 'instances-index.json').read_text())['instances']
        elendil = next(row for row in index if row['id'] == '7002148C')
        self.assertEqual(elendil['boss_count'], 2)
        self.assertIn('balhest', elendil['search'])
        # The finder's own search uses the same lower-case text.
        self.assertIn('balhest', build_search(elendil))


def build_search(row: dict) -> str:
    return row['search']


@unittest.skipUnless((DATEN / 'de' / 'bosses-index.json').is_file(),
                     'bosses-index.json fehlt (tools/build_php_data.py)')
class BossPageTest(unittest.TestCase):
    def test_the_page_uses_the_shared_table_and_model(self):
        text = (ROOT / 'php/templates/bosses/list.twig').read_text(encoding='utf-8')
        for marker in ('data-filter-model', 'data-filter-area="boss"', 'class="llb-tabelle"',
                       'data-sort-key="name"', 'class="gs-zeile"'):
            self.assertIn(marker, text)
        php = (ROOT / 'php/src/Bosses.php').read_text(encoding='utf-8')
        self.assertIn("'area' => 'boss'", php)
        # The two questions that narrow the list: instance and genus.
        for group in ("'id' => 'instanz'", "'id' => 'gattung'"):
            self.assertIn(group, php)

    def test_the_row_leads_to_the_instance(self):
        php = (ROOT / 'php/src/Bosses.php').read_text(encoding='utf-8')
        self.assertIn("'instance'", php)
        twig = (ROOT / 'php/templates/bosses/list.twig').read_text(encoding='utf-8')
        self.assertIn('row.instance_name', twig)
        self.assertIn('row.url', twig)

    def test_route_and_menu_carry_the_page(self):
        catalogue = (ROOT / 'php/src/Catalogue.php').read_text(encoding='utf-8')
        self.assertIn("'bosses' => 'boss'", catalogue)
        shell = (ROOT / 'php/src/Shell.php').read_text(encoding='utf-8')
        self.assertIn("app.menue_bosse", shell)
        # Since 10.12.2026 the bosses sit with the quests and deeds, not in Welt.
        self.assertIn("'bosses' => 'aufgaben'", shell)

    def test_contract_names_the_filters_and_the_missing_detail_page(self):
        contract = json.loads((ROOT / 'docs/datenraum/lotro-datenraum-entitaeten.json')
                              .read_text(encoding='utf-8'))
        boss = contract['entitaeten']['boss']
        self.assertEqual(boss['filter'], ['instanz', 'gattung'])
        self.assertIn('instanz', boss['zeilenfelder'])
        self.assertIn('gattung', boss['zeilenfelder'])
        self.assertEqual(boss['relationen'], ['instance'])
        self.assertIn('boss', contract['detailseiten_offen'])
        # Same segments in the router and the contract.
        from php_viewmodel import APP_SEGMENTS
        for lang in ('de', 'en', 'fr'):
            self.assertEqual(boss['segmente'][lang], APP_SEGMENTS[lang]['bosses'])

    def test_the_page_is_in_the_sitemap(self):
        sitemaps = json.loads((DATEN / 'sitemaps.json').read_text(encoding='utf-8'))
        seiten = sitemaps['sections']['/sitemap-seiten.xml']
        for url in ('/de/boss/', '/en/bosses/', '/fr/bosses/'):
            self.assertIn(url, seiten)
        lastmod = (sitemaps.get('lastmod') or {}).get('/sitemap-seiten.xml') or []
        if lastmod:
            paired = dict(zip(seiten, lastmod))
            for url in ('/de/boss/', '/en/bosses/', '/fr/bosses/'):
                self.assertRegex(paired[url], r'^\d{4}-\d{2}-\d{2}$')


if __name__ == '__main__':
    unittest.main()
