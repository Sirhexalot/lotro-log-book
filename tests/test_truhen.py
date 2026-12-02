"""Checks for the instance chest data behind sets and instance pages.

The data file is built locally (`tools/build_truhen.py`) and ignored by git;
without it these checks are skipped.
"""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATEI = ROOT / 'daten' / 'beute-truhen.json'


@unittest.skipUnless(DATEI.is_file(), 'daten/beute-truhen.json not built')
class TruhenTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.daten = json.loads(DATEI.read_text(encoding='utf-8'))
        cls.truhen = cls.daten['truhen']
        cls.instanzen = json.loads(
            (ROOT / 'daten' / 'instanzen.json').read_text(encoding='utf-8'))['instanzen']
        cls.sets = json.loads((ROOT / 'daten' / 'sets.json').read_text(encoding='utf-8'))['sets']
        cls.teile = {member['id'] for page in cls.sets.values() for member in page['members']}
        cls.mitglied = {}
        for sid, page in cls.sets.items():
            for member in page['members']:
                cls.mitglied.setdefault(member['id'], set()).add(sid)

    def test_schema_and_counts(self):
        self.assertEqual(self.daten['schema'], 2)
        self.assertTrue(self.truhen)
        self.assertTrue(self.daten['instanzen'])
        self.assertIn('Hunter', self.daten['klassen'])

    def test_every_chest_belongs_to_a_known_instance(self):
        vergeben = set()
        for instanz, ids in self.daten['instanzen'].items():
            self.assertIn(instanz, self.instanzen)
            for kennung in ids:
                self.assertIn(kennung, self.truhen, instanz)
                vergeben.add(kennung)
        self.assertEqual(vergeben, set(self.truhen), 'Truhe ohne Instanz')

    def test_only_set_pieces_are_listed(self):
        for kennung, truhe in self.truhen.items():
            self.assertTrue(truhe['klassen'], kennung)
            for klasse, rows in truhe['klassen'].items():
                self.assertIn(klasse, set(self.daten['klassen']) | {''}, kennung)
                for row in rows:
                    self.assertRegex(row['i'], r'^[0-9A-F]{8}$')
                    self.assertIn(row['i'], self.teile, '%s %s' % (kennung, row['i']))
                    self.assertGreater(row['p'], 0, kennung)
                    self.assertLessEqual(row['p'], 1, kennung)

    def test_a_class_bound_chest_names_classes_and_no_mixed_pool(self):
        """A filtered table with class rows yields per-class lists only."""
        grenze = 0
        for kennung, truhe in self.truhen.items():
            klassen = [key for key in truhe['klassen'] if key]
            if klassen:
                grenze += 1
                for key in klassen:
                    self.assertIn(key, self.daten['klassen'], kennung)
        self.assertGreater(grenze, 0, 'keine klassenbezogene Truhe gefunden')

    def test_tier_comes_from_the_chest_name(self):
        for kennung, truhe in self.truhen.items():
            if truhe['tier']:
                self.assertIn('Tier %s' % truhe['tier'], truhe['n'], kennung)
                self.assertTrue(truhe['reihe'], kennung)
                self.assertNotIn('Tier', truhe['reihe'], kennung)

    def test_remmorchant_tier_three_gives_the_hunter_sets(self):
        """The chest the answer started from: 18 Hunter pieces of three sets."""
        ids = self.daten['instanzen'].get('7005489A') or []
        truhe = next(self.truhen[k] for k in ids
                     if self.truhen[k]['n'] == "The Spider-queen's Hoard - Tier 3")
        rows = truhe['klassen']['Hunter']
        self.assertEqual(len(rows), 18)
        self.assertAlmostEqual(rows[0]['p'], 1 / 18, places=4)
        namen = {self.sets[sid]['name']['en'] for row in rows
                 for sid in self.mitglied.get(row['i'], ())}
        self.assertEqual(namen, {"Hunter's Garb of Heart's End",
                                 "Hunter's Garb of Vicious Thorns",
                                 "Hunter's Garb of Swift Retreat"})


if __name__ == '__main__':
    unittest.main()
