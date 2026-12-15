"""Honor-page sources match the catalogue's grants edges; recipe links are complete."""
import json
import os
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT))
from build_php_data import title_grants, virtue_grants  # noqa: E402

CATALOGUE = Path(os.environ.get('LLB_CATALOGUE')
                 or Path.home() / '.cache' / 'llb-catalogue')


def assignment(path, variable):
    text = path.read_text(encoding='utf-8')
    match = re.search(r'window\.' + re.escape(variable) + r'\s*=\s*', text)
    return json.JSONDecoder().raw_decode(text[match.end():])[0]


class GrantsSourceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CATALOGUE / 'edges-de.json').is_file():
            raise unittest.SkipTest('catalogue edge files unavailable')
        cls.titles = json.loads((ROOT / 'daten/titel.json').read_text(encoding='utf-8'))['eintraege']
        cls.virtues = json.loads((ROOT / 'daten/tugenden.json').read_text(encoding='utf-8'))['eintraege']

    def test_title_and_virtue_sources_match_edges_in_every_language(self):
        for lang in ('de', 'en', 'fr'):
            with self.subTest(language=lang):
                quests = {row['i']: row for row in assignment(
                    ROOT / 'web' / ('daten-%s.js' % lang), 'MQL_QUESTS')}
                deeds = {row['i']: row for row in assignment(
                    ROOT / 'web' / ('daten-taten-%s.js' % lang), 'MQL_QUESTS')}
                for entries, resolve in (
                    (self.titles, title_grants),
                    (self.virtues, virtue_grants),
                ):
                    expected = resolve(lang, entries, quests, deeds)
                    pairs = [pair for rows in expected.values() for pair in rows]
                    self.assertEqual(len(pairs), len({(ident, row[0], row[1])
                                                      for ident, rows in expected.items()
                                                      for row in rows}))
                    for ident, rows in expected.items():
                        self.assertIn(ident, entries)
                        for row in rows:
                            self.assertIn(row[0], ('q', 'd'))
                            self.assertIn(row[1], quests if row[0] == 'q' else deeds)
                            self.assertTrue(row[2], '%s %s has an unnamed source' % (lang, ident))
                    if entries is self.titles:
                        # 2,593 since the client patch of 09.12.2026 added the
                        # Yule deed and its title ("Party-planner").
                        self.assertEqual(len(pairs), 2593)
                    else:
                        self.assertEqual(len(pairs), 592)

    def test_recipe_ingredients_optional_and_results_match_neutral_catalogue(self):
        catalogue_path = CATALOGUE / 'recipes.json'
        if not catalogue_path.is_file():
            self.skipTest('neutral recipe catalogue unavailable')
        catalogue = json.loads(catalogue_path.read_text(encoding='utf-8'))
        items = catalogue.get('items') or {}

        def hat_namen(item_id, lang):
            # build_rezepte.name(): the language first, then English. A result
            # item without either (four German-only Sul Madásh dishes) has no
            # page in that language, so the recipe stays out of that list.
            eintrag = items.get(item_id) or {}
            texte = eintrag.get('n') or eintrag.get('name') or {}
            return bool(texte.get(lang) or texte.get('en'))

        for lang in ('de', 'en', 'fr'):
            with self.subTest(language=lang):
                expected = {}
                for recipe in catalogue.get('recipes') or []:
                    if not hat_namen((recipe.get('result') or [None])[0], lang):
                        continue
                    expected[recipe['id']] = {
                        'ingredients': {part['item_id'] for part in recipe.get('ingredients') or []},
                        'optional': {part['item_id'] for part in
                                     recipe.get('optional_ingredients') or []},
                        'results': {item_id for pair in (recipe.get('outputs') or
                                                         [[(recipe.get('result') or [None])[0],
                                                           (recipe.get('critical_result') or [None])[0]]])
                                    for item_id in pair if item_id},
                    }
                rows = assignment(ROOT / 'web' / ('rezepte-%s.js' % lang),
                                  'MQL_REZEPTE')['r']
                actual = {}
                for row in rows:
                    actual[row[10]] = {
                        'ingredients': {part[3] for part in row[6] if len(part) > 3},
                        'optional': {part[4] for part in row[7] if len(part) > 4},
                        'results': {variant[0] for variant in (row[20] or []) if variant},
                    }
                self.assertEqual(actual, expected)


if __name__ == '__main__':
    unittest.main()
