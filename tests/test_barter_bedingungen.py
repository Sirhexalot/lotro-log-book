"""Access requirements of a barter list: shown when the client states them.

The fields sit on the profile (class 1943 `DefaultPermissionBlobStruct`), not
on a single offer. A list without an evidenced faction, tier, level or event
text must leave the requirement block out - no zero, no "unknown".
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

import barter_bedingungen  # noqa: E402
from barter_viewmodel import barter_pages  # noqa: E402
from vendor_viewmodel import angebote  # noqa: E402

FRAKTIONEN = {
    '70018E35': {
        'name': {'de': 'Galadhrim', 'en': 'Galadhrim', 'fr': 'Galadhrim'},
        'tiers': {'4': {'de': 'Bekannter / Bekannte', 'en': 'Acquaintance',
                        'fr': 'Connaissance'}},
    },
}

MIT_BEDARF = {
    'faction': {'id': '70018E35', 'tier': 4},
    'min_level': 71,
    'events': [{'text': {'de': 'Verfügbar, sobald die maximale Stufe 75 erreicht.',
                         'en': 'Available once the Level Cap reaches 75.',
                         'fr': 'Disponible lorsque le niveau maximal atteint 75.'}}],
}
OHNE_BEDARF = {}

DATEN = {'profiles': {
    '70000010': {'name': {'de': 'Galadhrim-Tausch', 'en': 'Galadhrim barter',
                          'fr': 'Troc des Galadhrim'},
                 'vendors': [{'id': '70000059'}],
                 'offers': [{'give': [{'i': '70001000', 'qty': 5, 'name': {}}],
                             'receive': [{'i': '70001001', 'qty': 1, 'name': {}}]}],
                 'requires': MIT_BEDARF},
    '70000011': {'name': {'de': 'Schlichte Liste', 'en': 'Plain list', 'fr': 'Liste simple'},
                 'vendors': [{'id': '70000059'}],
                 'offers': [{'give': [{'i': '70001000', 'qty': 1, 'name': {}}],
                             'receive': [{'i': '70001002', 'qty': 1, 'name': {}}]}],
                 'requires': OHNE_BEDARF},
}}


class BedingungenTest(unittest.TestCase):
    def setUp(self):
        barter_bedingungen._FRAKTIONEN = FRAKTIONEN

    def test_stated_requirement_resolves_in_three_languages(self):
        for lang, standing, event in (
                ('de', 'Bekannter / Bekannte',
                 'Verfügbar, sobald die maximale Stufe 75 erreicht.'),
                ('en', 'Acquaintance',
                 'Available once the Level Cap reaches 75.'),
                ('fr', 'Connaissance',
                 'Disponible lorsque le niveau maximal atteint 75.')):
            with self.subTest(lang=lang):
                rows = barter_bedingungen.fuer_seite(MIT_BEDARF, lang, FRAKTIONEN)
                self.assertEqual(rows['faction']['name'], 'Galadhrim')
                self.assertEqual(rows['faction']['tier'], 4)
                self.assertEqual(rows['faction']['tier_label'], standing)
                segment = 'fraktion' if lang == 'de' else 'faction'
                self.assertEqual(rows['faction']['url'],
                                 '/%s/%s/70018E35/' % (lang, segment))
                self.assertEqual(rows['min_level'], 71)
                self.assertEqual(rows['events'], [event])

    def test_missing_requirement_is_no_requirement(self):
        self.assertEqual(barter_bedingungen.fuer_seite({}, 'de', FRAKTIONEN), {})
        self.assertEqual(barter_bedingungen.fuer_seite(None, 'de', FRAKTIONEN), {})

    def test_unknown_faction_is_left_out_not_guessed(self):
        unknown = {'faction': {'id': 'DEADBEEF', 'tier': 4}}
        self.assertEqual(barter_bedingungen.fuer_seite(unknown, 'de', FRAKTIONEN), {})
        # An event whose only reference is a world event ID (its record is a
        # developer note) carries no player text and stays out too.
        reference_only = {'events': [{'world_event': '7003A2AB', 'operator': 1,
                                      'value': 75}]}
        self.assertEqual(barter_bedingungen.fuer_seite(reference_only, 'de', FRAKTIONEN), {})

    def test_list_page_shows_the_requirements_only_where_stated(self):
        pages = barter_pages(DATEN, 'de', {}, {}, set(), {})
        with_first = pages['70000010']['requires']
        self.assertEqual(with_first['faction']['name'], 'Galadhrim')
        self.assertEqual(with_first['min_level'], 71)
        self.assertEqual(with_first['events'],
                         ['Verfügbar, sobald die maximale Stufe 75 erreicht.'])
        self.assertEqual(pages['70000011']['requires'], {})

    def test_vendor_group_carries_the_list_requirement(self):
        source = {'barterProfiles': {
                      '70000010': {'de': 'Galadhrim-Tausch', 'en': 'Galadhrim barter',
                                   'fr': 'Troc des Galadhrim'}},
                  'barterRequires': {'70000010': MIT_BEDARF}}
        vendor = {'offers': [
            {'profile': '70000010', 'give': [['70001000', 5]],
             'receive': [['70001001', 1]]},
            {'profile': '70000011', 'give': [['70001000', 1]],
             'receive': [['70001002', 1]]},
        ]}
        items = {'70001001': {'name': 'Gegenstand A'}, '70001002': {'name': 'Gegenstand B'}}
        source['barterRequires']['70000011'] = OHNE_BEDARF
        source['barterProfiles']['70000011'] = {'de': 'Schlichte Liste',
                                                'en': 'Plain list', 'fr': 'Liste simple'}
        groups = angebote(vendor, 'de', items, source)
        by_name = {group['profile']: group for group in groups}
        self.assertEqual(by_name['Galadhrim-Tausch']['requires'][0]['faction']['tier'], 4)
        self.assertEqual(by_name['Schlichte Liste']['requires'], [])

    def test_resolved_requirement_survives_a_second_pass(self):
        """The site data is resolved once when written; the page resolves again.

        `build_haendler`/`build_tauschwaren` store `bedingungen()` output, the
        view models call `fuer_seite()` on it. A second pass must keep the
        world-event sentence instead of dropping it as a raw `text` lookup.
        """
        resolved = barter_bedingungen.bedingungen(MIT_BEDARF, FRAKTIONEN)
        self.assertEqual(barter_bedingungen.bedingungen(resolved, FRAKTIONEN), resolved)
        self.assertEqual(
            barter_bedingungen.fuer_seite(resolved, 'de', FRAKTIONEN)['events'],
            ['Verfügbar, sobald die maximale Stufe 75 erreicht.'])
        source = {'barterProfiles': {'70000010': {'de': 'Galadhrim-Tausch'}},
                  'barterRequires': {'70000010': resolved}}
        vendor = {'offers': [{'profile': '70000010', 'give': [['70001000', 5]],
                              'receive': [['70001001', 1]]}]}
        items = {'70001001': {'name': 'Gegenstand A'}}
        group = angebote(vendor, 'de', items, source)[0]
        self.assertEqual(group['requires'][0]['events'],
                         ['Verfügbar, sobald die maximale Stufe 75 erreicht.'])


if __name__ == '__main__':
    unittest.main()
