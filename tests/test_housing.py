"""Houses and homesteads from the neutral housing catalogue.

The 2026-12-15 catalogue adds characteristic traits and the template fields
of every homestead. Developer test templates are no live content and stay out.
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATEN = ROOT / 'daten'
SPRACHEN = ('de', 'en', 'fr')


@unittest.skipUnless((DATEN / 'housing.json').is_file(), 'daten/housing.json fehlt')
class HousingDataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.daten = json.loads((DATEN / 'housing.json').read_text(encoding='utf-8'))

    def test_test_templates_are_not_published(self):
        self.assertEqual(self.daten['counts']['homesteads'], 11)
        self.assertEqual(self.daten['counts']['houses'], 224)
        self.assertNotIn('700244DB', self.daten['homesteads'])
        self.assertNotIn('70059A0C', self.daten['homesteads'])
        text = json.dumps(self.daten, ensure_ascii=False)
        self.assertNotIn('Estate Test Template', text)
        self.assertNotIn('Kinship Keep Prototype', text)

    def test_every_homestead_carries_the_template_fields(self):
        for sid, stelle in self.daten['homesteads'].items():
            for feld in ('house_plots', 'initial_instances', 'rollout_step',
                         'occupancy_threshold'):
                self.assertIsNotNone(stelle.get(feld), (sid, feld))
            self.assertTrue(stelle.get('houses'), sid)
            for haus in stelle['houses']:
                self.assertTrue(all((haus.get('address') or {}).get(lang)
                                    for lang in SPRACHEN), haus.get('id'))
                self.assertIsInstance(haus.get('characteristics'), list)

    def test_characteristic_traits_are_localised(self):
        mit = [haus for stelle in self.daten['homesteads'].values()
               for haus in stelle['houses'] if haus.get('characteristics')]
        self.assertGreater(len(mit), 200)
        for haus in mit:
            for merkmal in haus['characteristics']:
                self.assertTrue(all(merkmal.get(lang) for lang in SPRACHEN), merkmal)

    def test_language_index_has_fields_and_skips_empty_values(self):
        import sys
        sys.path.insert(0, str(ROOT / 'tools'))
        from housing_viewmodel import housing_index
        for lang in SPRACHEN:
            index = housing_index(lang, self.daten)
            self.assertEqual(index['title'], index['title'].strip())
            self.assertTrue(index['intro'])
            self.assertEqual(index['counts'], {'homesteads': 11, 'houses': 224})
            for stelle in index['rows']:
                self.assertTrue(stelle['name'])
                self.assertTrue(stelle['occupancy_text'].endswith('%'))
                self.assertTrue(stelle['houses'])
                for haus in stelle['houses']:
                    self.assertTrue(haus['address'])
                    self.assertTrue(isinstance(haus['characteristics'], list))
                    self.assertNotIn('None', haus['description'] + haus['type'])

    def test_page_wiring_exists(self):
        template = (ROOT / 'php/templates/housing/list.twig').read_text(encoding='utf-8')
        for marker in ('housing.plots', 'housing.initial_instances',
                       'housing.rollout_step', 'housing.occupancy_threshold',
                       'haus.characteristics', 'haus.description'):
            self.assertIn(marker, template)
        for path in ('php/src/Housing.php', 'tools/build_housing.py',
                     'tools/housing_viewmodel.py'):
            self.assertTrue((ROOT / path).is_file(), path)
        catalogue = (ROOT / 'php/src/Catalogue.php').read_text(encoding='utf-8')
        self.assertIn("'housing' => 'haus'", catalogue)
        self.assertIn("'housing' => 'housing'", catalogue)
        self.assertIn("'housing' => 'maison'", catalogue)


if __name__ == '__main__':
    unittest.main()
