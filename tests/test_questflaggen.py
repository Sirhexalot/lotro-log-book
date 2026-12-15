"""Quest flags from the catalogue to the website data and the one-time view.

`repeatable`, `daily_reset`, `session_play`, `instance` and `technical` decide
whether the adventure overview may count an entry. A data run that loses one
shifts the one-time basis without a new quest, so this test compares the
catalogue with ``daten/quests-<lang>.json`` entry by entry, keeps hidden
entries and developer placeholders out, and checks that every row of the built
adventure catalogue is one-time.

It reads the locally built catalogue and web data and skips without them.
"""
from __future__ import annotations

import importlib.util
import json
import os
import unittest
from pathlib import Path

HIER = Path(__file__).resolve().parents[1]
DATEN = HIER / 'daten'
WEB = HIER / 'web'
KATALOG = Path(os.environ.get('LLB_CATALOGUE')
               or (Path.home() / '.cache/llb-dist/epic-2026-12-15'
                   if (Path.home() / '.cache/llb-dist/epic-2026-12-15' / 'catalogue.json').is_file()
                   else Path.home() / '.cache/llb-catalogue'))
SPRACHEN = ('de', 'en', 'fr')

# readable catalogue field -> short web key; booleans arrive as 1
BOOLEAN_FLAGS = (('daily_reset', 'dy'), ('session_play', 'x'), ('instance', 'ix'),
                 ('shareable', 'shareable'), ('raid', 'raid'),
                 ('contains_instance_quest', 'contains_instance_quest'),
                 ('can_bestow_inside_instance', 'can_bestow_inside_instance'),
                 ('show_raid_in_journal', 'show_raid_in_journal'),
                 ('auto_share', 'auto_share'))


def load(path):
    path = Path(path)
    if not path.is_file():
        raise unittest.SkipTest('missing built data: %s' % path)
    return json.loads(path.read_text(encoding='utf-8'))


def one_time():
    spec = importlib.util.spec_from_file_location(
        'build_abenteuer_flaggen', HIER / 'tools' / 'build_abenteuer.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.one_time


def assignment(path):
    text = Path(path).read_text(encoding='utf-8')
    return json.loads(text[text.index('=') + 1:].strip().rstrip(';'))


class FlagHandoverTest(unittest.TestCase):
    def test_every_language_carries_the_flags_unchanged(self):
        # The reader drops two kinds of entry before the flags travel: the
        # catalogue's own hidden records and names that are developer markers
        # (tools/platzhalter.py). Both belong to the expected set, otherwise
        # this test would demand placeholder quests back in the web data.
        from tools.catalogue_reader import placeholder_ids
        catalogue = load(KATALOG / 'catalogue.json')
        markers = {str(ident).upper() for ident in placeholder_ids(catalogue, 'quests')}
        for lang in SPRACHEN:
            entries = catalogue['quests'][lang]
            visible = {row['id'].upper(): row
                       for row in entries
                       if not row.get('hidden') and row['id'].upper() not in markers}
            hidden = {row['id'].upper() for row in entries if row.get('hidden')}
            built = {row['i'].upper(): row for row in
                     load(DATEN / ('quests-%s.json' % lang))['quests']}
            self.assertEqual(set(built), set(visible),
                             '%s: the visible quest set differs' % lang)
            self.assertFalse(set(built) & hidden,
                             '%s: a hidden entry reached the web data' % lang)
            self.assertFalse(set(built) & markers,
                             '%s: a placeholder reached the web data' % lang)
            for ident, source in visible.items():
                row = built[ident]
                self.assertEqual(row.get('rp'), source.get('repeatable'),
                                 '%s %s: repeatable' % (lang, ident))
                for readable, short in BOOLEAN_FLAGS:
                    self.assertEqual(bool(row.get(short)), bool(source.get(readable)),
                                     '%s %s: %s' % (lang, ident, readable))
                self.assertEqual(row.get('pay_to_repeat_cost') or 0,
                                 source.get('pay_to_repeat_cost') or 0,
                                 '%s %s: pay_to_repeat_cost' % (lang, ident))
                # technical is a real boolean: one_time() checks `is True`,
                # relevant() checks `=== true`.
                self.assertEqual('technical' in row, bool(source.get('technical')),
                                 '%s %s: technical' % (lang, ident))
                if source.get('technical'):
                    self.assertIs(row['technical'], True,
                                  '%s %s: technical is not a boolean' % (lang, ident))

    def test_reader_passes_the_flags_and_drops_hidden(self):
        from tools.catalogue_reader import records
        entry = {'id': '70000001', 'name': 'Probe', 'level': 5, 'path': [],
                 'repeatable': -1, 'daily_reset': True, 'session_play': True,
                 'instance': True, 'technical': True,
                 'shareable': True, 'raid': True,
                 'contains_instance_quest': True,
                 'can_bestow_inside_instance': True,
                 'show_raid_in_journal': True, 'auto_share': True,
                 'pay_to_repeat_cost': 5}
        catalogue = {'quests': {'de': [entry,
                                       dict(entry, id='70000002', hidden=True)]}}
        rows = records(catalogue, {}, 'de', 'aufgaben')
        self.assertEqual([row['id'] for row in rows], ['70000001'])
        row = rows[0]
        self.assertEqual(row['rp'], -1)
        for _, short in BOOLEAN_FLAGS:
            self.assertEqual(row[short], 1, short)
        self.assertEqual(row['pay_to_repeat_cost'], 5)
        self.assertIs(row['technical'], True)

    def test_adventure_rows_are_all_one_time(self):
        keep = one_time()
        for lang in SPRACHEN:
            source = {row['i'].upper(): row for row in
                      load(DATEN / ('quests-%s.json' % lang))['quests']}
            payload = assignment(WEB / ('abenteuer-%s.js' % lang))
            self.assertTrue(payload['quests'], '%s: empty adventure catalogue' % lang)
            for row in payload['quests']:
                ident = row['i'].upper()
                self.assertIn(ident, source, '%s %s: unknown quest' % (lang, ident))
                self.assertTrue(keep(source[ident]),
                                '%s %s: a non-one-time entry reached the overview'
                                % (lang, ident))


if __name__ == '__main__':
    unittest.main()
