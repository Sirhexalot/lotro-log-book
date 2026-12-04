"""The resource list and detail pages beside the existing map layer."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'
DATEN = ROOT / 'daten'
sys.path.insert(0, str(ROOT / 'tools'))
from build_php_data import read_assignment
import vorkommen_viewmodel as vm

SPRACHEN = ('de', 'en', 'fr')


def js(pfad, name):
    return read_assignment(pfad, name)


@unittest.skipUnless((WEB / 'vorkommen-de.js').is_file(), 'Vorkommendaten fehlen')
class VorkommenSeitenTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.quelle = js(WEB / 'vorkommen-de.js', 'MQL_VORKOMMEN')
        cls.karten = js(WEB / 'daten-de.js', 'MQL_KARTEN')
        cls.maps = {str(row['idx']): row for row in cls.karten}
        karte = 268453997
        cls.index, cls.seiten = vm.baue(cls.quelle, 'de', cls.maps, WEB, 'test', lambda *a, **k: '')

    def test_only_kinds_with_points_get_a_page(self):
        self.assertEqual(len(self.index['vorkommen']), 158)
        self.assertTrue(all(row['spots'] > 0 for row in self.index['vorkommen']))
        self.assertTrue(all(row['maps'] > 0 for row in self.index['vorkommen']))

    def test_eichenzweige_has_thirteen_maps(self):
        row = next(row for row in self.index['vorkommen'] if row['name'] == 'Eichenzweige')
        page = self.seiten[row['id']]
        self.assertEqual(page['spots'], 4031)
        self.assertEqual(len(page['maps']), 13)
        self.assertTrue(page['areas'])
        for karte in page['maps']:
            self.assertEqual(len(karte['frame']), 4)
            self.assertTrue(karte['spiel'])
            self.assertTrue(karte['gelaende'])

    def test_tier_names_come_from_the_crafting_data(self):
        """The list must say Lehrling, Geselle … exactly like the crafting page."""
        rows = js(WEB / 'rezepte-de.js', 'MQL_REZEPTE')['r']
        namen = {str(row[11]): row[4] for row in rows if row[4]}
        for row in self.index['vorkommen']:
            if row['tier']:
                self.assertEqual(row['tier_label'], namen[str(row['tier'])])
                self.assertEqual(self.seiten[row['id']]['tier_label'], row['tier_label'])
        labels = self.index['labels']['tier']
        self.assertEqual(labels['8'], 'Ost-Emnet')
        self.assertEqual(labels['16'], 'Sul Madásh')

    def test_area_counts_match_the_spots(self):
        for row in self.index['vorkommen']:
            page = self.seiten[row['id']]
            if not page['areas']:
                # Some placements have no named area; their maps still carry
                # the spots, so the page must not be empty.
                self.assertTrue(page['maps'], page['name'])
            else:
                self.assertLessEqual(sum(area['count'] for area in page['areas']), page['spots'])

    def test_every_map_has_a_game_and_a_terrain_picture(self):
        for page in self.seiten.values():
            for karte in page['maps']:
                self.assertRegex(karte['spiel'], r'^/karten/de/\d+\.webp$')
                self.assertRegex(karte['gelaende'], r'^/gelaende/[^/]+/gross/\d+\.webp$')

    def test_languages_agree_on_the_kinds(self):
        ids = [row['id'] for row in self.index['vorkommen']]
        for sprache in SPRACHEN[1:]:
            quelle = js(WEB / ('vorkommen-%s.js' % sprache), 'MQL_VORKOMMEN')
            index, _seiten = vm.baue(quelle, sprache, self.maps, WEB, 'test', lambda *a, **k: '')
            self.assertEqual({row['id'] for row in index['vorkommen']}, set(ids), sprache)


@unittest.skipUnless((Path.home() / '.cache' / 'llb-php' / 'phpdata/de/mcp-resource.json').is_file(),
                     'phpdata fehlt')
class VorkommenMcpTest(unittest.TestCase):
    def test_the_sitemap_uses_the_language_segment(self):
        # The 04.12.2026 build wrote /en/vorkommen/ and /fr/vorkommen/ into the
        # sitemap while the pages answer under /en/resources/ and
        # /fr/ressources/ — 316 published addresses returned 404.
        data = Path.home() / '.cache' / 'llb-php' / 'phpdata' / 'sitemaps.json'
        sections = json.loads(data.read_text(encoding='utf-8'))['sections']
        for lang, segment in (('de', 'vorkommen'), ('en', 'resources'),
                              ('fr', 'ressources')):
            key = '/%s/%s/sitemap.xml' % (lang, segment)
            self.assertIn(key, sections, key)
            for adresse in sections[key]:
                self.assertTrue(adresse.startswith('/%s/%s/' % (lang, segment)), adresse)
            if lang != 'de':
                self.assertNotIn('/%s/vorkommen/sitemap.xml' % lang, sections, lang)

    def test_mcp_rows_name_profession_tier_and_maps(self):
        rows = json.loads((Path.home() / '.cache' / 'llb-php' / 'phpdata/de/mcp-resource.json').read_text(encoding='utf-8'))['rows']
        self.assertEqual(len(rows), 158)
        row = next(row for row in rows if row[1] == 'Eichenzweige')
        self.assertEqual(row[0], '7002E9FD')
        self.assertIn('Förster', row[2])
        self.assertIn('Ost-Emnet', row[2])
        self.assertIn('13 Karten', row[2])
        self.assertIn('Bundwald', row[5])


if __name__ == '__main__':
    unittest.main()
