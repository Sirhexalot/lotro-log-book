"""The advisor's set file: members, names and labelled bonuses.

The advisor shows the sets a character wears and the sets among its
suggestions. That needs set names, member ids and bonus values, but no set
page. This test pins the generator (tools/build_rat_sets.py), its language
coverage and the size the page may load on a click.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import build_rat_sets  # noqa: E402

DATEN = ROOT / 'daten' / 'rat-sets.json'
WEB = ROOT / 'web' / 'rat-sets.js'

FIXTURE_SETS = {
    '70000010': {
        'name': {'de': 'Set Eins', 'en': 'Set One', 'fr': 'Ensemble Un'},
        'items': ['70000001', '70000002', '70000099'],
        'bonuses': [[2, [['268436928', 40], ['268448148', 5]]],
                    [3, [['268436928', 80]]]],
    },
    # Only one member is in the catalogue: no use for the advisor.
    '70000011': {'name': {'de': 'Set Zwei'}, 'items': ['70000002', '70000098'],
                 'bonuses': [[2, [['268436928', 10]]]]},
    # A stat without a label in any language must not be named.
    '70000012': {'name': {'de': 'Set Drei'}, 'items': ['70000001', '70000002'],
                 'bonuses': [[2, [['999999999', 7]]]]},
}

FIXTURE_ITEMS = {'70000001': {}, '70000002': {}, '70000003': {}}

FIXTURE_LABELS = {
    'de': {'268436928': ['Macht', False], '268448148': ['Heilung', True]},
    'en': {'268436928': ['Might', False], '268448148': ['Outgoing Healing', True]},
    'fr': {'268436928': ['Puissance', False], '268448148': ['Soins prodigués', True]},
}


class RatsetsBauTests(unittest.TestCase):
    def baue(self):
        return build_rat_sets.baue(FIXTURE_SETS, FIXTURE_ITEMS, FIXTURE_LABELS)

    def test_only_sets_with_two_catalogue_members_survive(self):
        daten = self.baue()
        self.assertIn('70000010', daten['sets'])
        self.assertNotIn('70000011', daten['sets'])
        self.assertIn('70000012', daten['sets'])

    def test_names_in_all_three_languages(self):
        daten = self.baue()
        namen = daten['sets']['70000012']['n']
        self.assertEqual(set(namen), {'de', 'en', 'fr'})
        self.assertEqual(namen['de'], 'Set Drei')

    def test_unlabelled_bonus_stats_are_dropped(self):
        daten = self.baue()
        self.assertEqual(daten['sets']['70000012']['b'], [])
        self.assertEqual(daten['sets']['70000010']['b'][0][1],
                         [['268436928', 40], ['268448148', 5]])

    def test_labels_keep_their_percent_flag(self):
        daten = self.baue()
        self.assertEqual(daten['labels']['de']['268448148'], ['Heilung', True])
        self.assertEqual(daten['labels']['en']['268436928'], ['Might', False])

    def test_set_ids_become_the_hex_spelling_of_the_page_address(self):
        self.assertEqual(build_rat_sets.set_ident(1879087805), '70009ABD')
        self.assertEqual(build_rat_sets.set_ident('70000010'), '70000010')

    def test_written_files_are_valid_javascript(self):
        daten = self.baue()
        with tempfile.TemporaryDirectory() as ordner:
            ziel = Path(ordner)
            build_rat_sets.schreibe(daten, daten_ziel=ziel, web_ziel=ziel)
            self.assertTrue((ziel / 'rat-sets.js').is_file())
            subprocess.run(['node', '--check', str(ziel / 'rat-sets.js')], check=True)
            inhalt = (ziel / 'rat-sets.js').read_text(encoding='utf-8')
            self.assertIn('window.MQL_RAT_SETS', inhalt)


@unittest.skipUnless(DATEN.is_file() and WEB.is_file(),
                     'generated data missing (tools/build_rat_sets.py)')
class RatsetsDatenTests(unittest.TestCase):
    """What the built data must hold for the advisor to stay honest."""

    @classmethod
    def setUpClass(cls):
        cls.daten = json.loads(DATEN.read_text(encoding='utf-8'))
        cls.items = json.loads((ROOT / 'daten' / 'items.json').read_text(encoding='utf-8'))['items']

    def test_every_set_id_is_a_page_address(self):
        for ident in self.daten['sets']:
            with self.subTest(set=ident):
                self.assertRegex(ident, r'^[0-9A-F]{8}$')

    def test_every_set_has_two_catalogue_members(self):
        for ident, eintrag in self.daten['sets'].items():
            mitglieder = [teil for teil in eintrag['i'] if teil in self.items]
            with self.subTest(set=ident):
                self.assertGreaterEqual(len(mitglieder), 2)

    def test_every_set_is_named_in_all_three_languages(self):
        for ident, eintrag in self.daten['sets'].items():
            with self.subTest(set=ident):
                for sprache in ('de', 'en', 'fr'):
                    name = eintrag['n'].get(sprache)
                    self.assertTrue(name, (ident, sprache))
                    # Client markers must not reach the page.
                    self.assertNotRegex(name, r'/n|\[p\]|Höchststufe|^DNT\b|^key:')

    def test_every_bonus_stat_has_a_german_label(self):
        labels = self.daten['labels']['de']
        for ident, eintrag in self.daten['sets'].items():
            for _, werte in eintrag['b']:
                for schluessel, _ in werte:
                    with self.subTest(set=ident, wert=schluessel):
                        self.assertIn(schluessel, labels)

    def test_data_stays_small_enough_to_load_on_a_click(self):
        self.assertLess(WEB.stat().st_size, 3 * 1024 * 1024)


if __name__ == '__main__':
    unittest.main()
