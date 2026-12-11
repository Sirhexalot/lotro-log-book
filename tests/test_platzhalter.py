"""Developer placeholders carry no page: TBD, DNT and their spellings.

The client export keeps the developers' own markers in names. The catalogue
hides its own `hidden_reason: placeholder` records, but "TBD - Switchstate Evil
A" arrived as an ordinary landmark and got a page. The shared rule in
`tools/platzhalter.py` turns such a name into a hidden entry in every family
before pages, lists and links are built.

Checked here: the rule itself (including the names it must not touch), the
catalogue reader for quests and deeds, and the generated data of the families
that have a name of their own.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from platzhalter import ist_platzhalter  # noqa: E402
import catalogue_reader  # noqa: E402


class RegelTest(unittest.TestCase):
    def test_the_known_placeholders_are_markers(self):
        for name in ('TBD',
                     'TBD - Switchstate Evil A',
                     'TBD High Elves',
                     'NEED A NAME <TBD>',
                     '(TBD)',
                     'IA MONSTER TBD',
                     'DNT - Ikorban Heavy Armour',
                     'HIDING CONTENT - The Black Tide of Angmar',
                     'DO NOT USE - old name',
                     'PLACEHOLDER',
                     'XXX',
                     'TBD\tSwitchstate'):
            self.assertTrue(ist_platzhalter(name), name)

    def test_any_language_hides_the_entry(self):
        self.assertTrue(ist_platzhalter(
            {'de': 'TBD', 'en': 'Improved Recipes', 'fr': 'TBD'}))

    def test_real_game_names_stay(self):
        # Training Dummy and Test of Will are real client texts; the entries
        # that are placeholders carry TBD or DNT, not the word "Test".
        for name in ('Training Dummy[e]',
                     'Test of Will',
                     'TBDish',
                     'Dargnákh',
                     'Switchstate Nature A',
                     '',
                     None):
            self.assertFalse(ist_platzhalter(name), name)


class KatalogleserTest(unittest.TestCase):
    def eintrag(self, ident, name):
        return {'id': ident, 'name': name, 'level': 5, 'path': [],
                'shareable': True, 'step_count': 1}

    def katalog(self, namen):
        return {'quests': {'de': [self.eintrag(ident, name)
                                  for ident, name in namen.items()],
                           'en': [self.eintrag(ident, name)
                                  for ident, name in namen.items()]}}

    def test_placeholder_quests_and_deeds_are_dropped(self):
        katalog = self.katalog({'70000001': 'A normal quest',
                                '70000002': 'QUEST TBD',
                                '70000003': '70000003'})
        ids = [record['id'] for record in catalogue_reader.records(
            katalog, {}, 'de', 'aufgaben')]
        self.assertEqual(ids, ['70000001', '70000003'])

    def test_one_marker_hides_all_languages(self):
        katalog = {'deeds': {
            'de': [self.eintrag('70000004', 'TBD'),
                   self.eintrag('70000005', 'Ein echter Name')],
            'en': [self.eintrag('70000004', 'A real name'),
                   self.eintrag('70000005', 'A real name')]}}
        ids = [record['id'] for record in catalogue_reader.records(
            katalog, {}, 'en', 'taten')]
        self.assertEqual(ids, ['70000005'])


class GebauteDatenTest(unittest.TestCase):
    """The generated data the site builds pages from."""

    def daten(self, name):
        path = ROOT / 'daten' / name
        if not path.is_file():
            self.skipTest('%s fehlt (Datenerzeuger noch nicht gelaufen)' % name)
        return json.loads(path.read_text(encoding='utf-8'))

    def test_no_landmark_carries_a_marker(self):
        landmarken = self.daten('landmarken.json')['landmarken']
        self.assertNotIn('7006DEDA', landmarken)
        self.assertEqual([ident for ident, entry in landmarken.items()
                          if ist_platzhalter(entry['name'])], [])
        self.assertIn('7000007C', landmarken)
        self.assertEqual(landmarken['7000007C']['name']['de'],
                         'Thorins Halle - Die Große Halle')

    def test_no_faction_carries_a_marker(self):
        fraktionen = self.daten('fraktionen.json')['fraktionen']
        for ident in ('7004882A', '7004E304'):
            self.assertNotIn(ident, fraktionen)
        self.assertGreater(len(fraktionen), 100)
        for ident, entry in fraktionen.items():
            # Tier 11 of nearly every faction is "TBD" in the client; the
            # label stays empty, and a source named "… TBD" has no row.
            self.assertEqual([name for name in (entry.get('tiers') or {}).values()
                              if ist_platzhalter(name)], [], ident)
            self.assertEqual([row for rows in (entry.get('sources') or {}).values()
                              for row in rows if ist_platzhalter(row.get('name'))],
                             [], ident)

    def test_no_vendor_carries_a_marker(self):
        haendler = self.daten('haendler.json')['vendors']
        self.assertNotIn('7002649E', haendler)
        self.assertNotIn('7004E403', haendler)
        self.assertGreater(len(haendler), 2000)

    def test_no_barter_list_carries_a_marker(self):
        profile = self.daten('tauschwaren.json')['profiles']
        for ident in ('7006C730', '7006EBFB'):
            self.assertNotIn(ident, profile)
        self.assertGreater(len(profile), 3000)


if __name__ == '__main__':
    unittest.main()
