"""The dashboard index: totals, region marks and crafting tiers.

The browser builds the progress page from `fortschritt-index-<sprache>.js`
only. These checks pin the three data parts that are easy to lose while
regenerating it: the full quest/deed rows, the six region marks on the world
map (the game's own links, as in the adventure overview) and the number of
crafting tiers per profession.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'
DATEN = ROOT / 'daten'
SPRACHEN = ('de', 'en', 'fr')
sys.path.insert(0, str(ROOT / 'tools'))


def lade_index(sprache: str) -> dict:
    pfad = WEB / ('fortschritt-index-%s.js' % sprache)
    if not pfad.is_file():
        raise unittest.SkipTest('fortschritt-index-%s.js fehlt (tools/build_php_data.py)' % sprache)
    return json.loads(pfad.read_text(encoding='utf-8').split('=', 1)[1].rstrip(';\n'))


class DashboardIndexTest(unittest.TestCase):
    def setUp(self):
        self.index = lade_index('de')

    def test_quests_and_deeds_are_complete_rows(self):
        for kind, minimum in (('quests', 10000), ('deeds', 4000)):
            rows = self.index.get(kind) or []
            self.assertGreaterEqual(len(rows), minimum)
            for row in rows[:50]:
                self.assertEqual(len(row), 3, row)
                self.assertTrue(row[0])
                self.assertTrue(row[2] is None or isinstance(row[2], str), row)

    def test_regions_carry_the_game_positions(self):
        from build_abenteuer import ROOT_MAP, link_positions
        links = link_positions().get(ROOT_MAP, {})
        maps = {str(row['idx']): row for row in
                json.loads((DATEN / 'karten.json').read_text(encoding='utf-8'))}
        regionen = self.index.get('regionen') or []
        self.assertEqual(len(regionen), len(links), 'one mark per linked region')
        for ident, name, x, y in regionen:
            self.assertEqual(name, maps[ident]['name'])
            self.assertTrue(0 <= x <= 100 and 0 <= y <= 100, (name, x, y))
            px, py = links[int(ident)]
            self.assertAlmostEqual(x, round(px / 1024 * 100, 2), places=2)
            self.assertAlmostEqual(y, round(-py / 768 * 100, 2), places=2)

    def test_crafting_tiers_look_like_the_client(self):
        stufen = self.index.get('stufen') or {}
        self.assertGreaterEqual(len(stufen), 10, 'one entry per profession')
        for profession, count in stufen.items():
            self.assertIsInstance(count, int, profession)
            self.assertTrue(10 <= count <= 20, (profession, count))

    def test_every_language_has_the_same_shape(self):
        for sprache in SPRACHEN[1:]:
            index = lade_index(sprache)
            self.assertEqual([row[0] for row in index['regionen']],
                             [row[0] for row in self.index['regionen']])
            self.assertEqual(sorted(index['stufen']), sorted(self.index['stufen']))


if __name__ == '__main__':
    unittest.main()


class EmpfehlungenTest(unittest.TestCase):
    """Recipe suggestions need the recipe level, not only the crafting tier."""

    def test_recipes_carry_a_usable_level(self):
        pfad = WEB / 'fortschritt-empfehlungen-de.js'
        if not pfad.is_file():
            raise unittest.SkipTest('fortschritt-empfehlungen-de.js fehlt')
        daten = json.loads(pfad.read_text(encoding='utf-8').split('=', 1)[1].rstrip(';\n'))
        rows = daten.get('recipes') or []
        self.assertGreater(len(rows), 1000)
        for row in rows[:200]:
            self.assertEqual(len(row), 5, row)
            self.assertIsInstance(int(row[4]), int, row)
        # The case that surfaced the gap: a tier-16 recipe whose result is 150.
        hoch = [row for row in rows if row[1].startswith('Auswahlkiste mit handgefertigter')]
        if hoch:
            self.assertTrue(all(int(row[4]) >= 100 for row in hoch), hoch[:3])
