import unittest

import build_items


class GatheredWoodNamesTest(unittest.TestCase):
    def test_log_and_node_nouns_share_the_specific_stem(self):
        self.assertEqual(build_items.sammelholz_kandidaten('Langflut-Baumstamm'),
                         (['langflut'], 'holz'))
        self.assertEqual(build_items.sammelholz_kandidaten('Langflood Log'),
                         (['langflood'], 'holz'))
        self.assertEqual(build_items.sammelholz_kandidaten('Dicker Langflut-Baumstamm'),
                         (['langflut'], 'holz'))
        self.assertEqual(build_items.sammelholz_kandidaten('Stamm Mordor-Totholz'),
                         (['mordor', 'totholz'], 'holz'))
        self.assertEqual(build_items.sammelholz_kandidaten('Bûche du Long Fleuve'),
                         (['long', 'fleuve'], 'holz'))

    def test_unrelated_items_do_not_become_gathered_wood(self):
        self.assertEqual(build_items.sammelholz_kandidaten('Helm des Langfluts'),
                         ([], ''))
        self.assertEqual(build_items.sammelholz_kandidaten('Starker Gorgoroth-Ast'),
                         (['gorgoroth'], 'holz'))


if __name__ == '__main__':
    unittest.main()
