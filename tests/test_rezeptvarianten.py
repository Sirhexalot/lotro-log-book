"""Recipe variants come from the neutral export's multi-output list.

A recipe can yield several outcomes (heraldry, essences); the client stores them
in `CraftRecipe_MultiOutputArray`, next to the single normal/critical pair. The
site used to read Companion's `recipes.xml` for them.
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from build_rezepte import result_variants  # noqa: E402

CATALOGUE = Path.home() / '.cache/llb-catalogue/recipes.json'


class RezeptVariantenTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not CATALOGUE.is_file():
            raise unittest.SkipTest('neutral recipe catalogue missing')
        cls.data = json.loads(CATALOGUE.read_text(encoding='utf-8'))
        cls.variants = result_variants(cls.data)

    def test_every_recipe_has_its_results(self):
        self.assertEqual(len(self.variants), len(self.data['recipes']))

    def test_multi_output_recipe_lists_every_outcome(self):
        # Heraldry of Healing or Recovery: four items, each with a normal and a
        # critical version (eight ids, four per role).
        rows = {row['id']: row for row in self.variants['70061C73']}
        self.assertEqual(len(rows), 8)
        self.assertEqual(sum(1 for row in rows.values() if row['normal']), 4)
        self.assertEqual(sum(1 for row in rows.values() if row['critical']), 4)

    def test_same_item_can_be_normal_and_critical_result(self):
        # A recipe whose critical result is the same item keeps both roles:
        # Cup of Tasty Frosting (quantity 3 on a critical success).
        rows = self.variants['70003347']
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]['normal'])
        self.assertTrue(rows[0]['critical'])


if __name__ == '__main__':
    unittest.main()
