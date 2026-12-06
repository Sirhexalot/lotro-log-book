"""The class guide: client texts, specializations and their place on the page.

The guide quotes the game's own strings; a missing Companion checkout only
means the test skips, never that the page silently loses the section.
"""
from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path.home() / 'Developer' / 'Lotro' / 'lotro-data'


@unittest.skipUnless((DATA / 'classes.json').is_file(), 'neutral class data missing')
class ClassGuideTest(unittest.TestCase):
    def test_guide_from_client_texts(self):
        from tools.build_klassen_guides import build
        tmp = Path(tempfile.mkdtemp(prefix='llb-guide-'))
        self.addCleanup(shutil.rmtree, tmp, True)
        build(DATA / 'classes.json', tmp, ('de', 'en', 'fr'),
              DATA / 'traits.json', DATA / 'trait-trees.json')
        de = json.loads((tmp / 'klassen-guide-de.json').read_text(encoding='utf-8'))
        hunter = de['classes']['Hunter']
        self.assertEqual([spec['name'] for spec in hunter['specs']],
                         ['Jägersmann', 'Bogenmeister', 'Fallensteller'])
        self.assertTrue(hunter['description'][0].startswith('Klassenschwierigkeit'))
        for spec in hunter['specs']:
            self.assertTrue(spec['description'])
            self.assertGreater(len(spec['traits']), 10)
            for trait in spec['traits']:
                self.assertTrue(trait['name'])
                self.assertNotIn('${NUM}', trait['description'])
        en = json.loads((tmp / 'klassen-guide-en.json').read_text(encoding='utf-8'))
        self.assertEqual([spec['name'] for spec in en['classes']['Hunter']['specs']],
                         ['Huntsman', 'Bowmaster', 'Trapper of Foes'])

    def test_page_carries_the_guide(self):
        template = (ROOT / 'php' / 'templates' / 'app' / 'klassen.twig').read_text(encoding='utf-8')
        self.assertIn('id="klassen-guide"', template)
        self.assertIn('klassen-guide-titel', template)
        self.assertIn('klassen-spezialisierungen', template)
        self.assertIn('klassen-guide-{{ lang }}.js', template)
        script = (ROOT / 'web' / 'klassen.js').read_text(encoding='utf-8')
        self.assertIn('MQL_KLASSEN_GUIDE', script)
        self.assertIn('paintGuide(', script)
        css = (ROOT / 'web' / 'klassen.css').read_text(encoding='utf-8')
        self.assertIn('.klassen-spez', css)
        build = (ROOT / 'tools' / 'build_release.py').read_text(encoding='utf-8')
        self.assertIn('build_klassen_guides.py', build)
        self.assertIn('build_berufe_guides.py', build)

    def test_profession_page_shows_the_guide_text(self):
        template = (ROOT / 'php' / 'templates' / 'entity' / 'profession.twig').read_text(encoding='utf-8')
        self.assertIn('page.description', template)
        self.assertIn('page.tier_line', template)
        view = (ROOT / 'tools' / 'php_viewmodel.py').read_text(encoding='utf-8')
        self.assertIn("'description': guide.get('description')", view)


if __name__ == '__main__':
    unittest.main()
