"""Map overview: Festival Grounds is no landscape; task zones are placed.

Pins the visible article/overview rules on the built web data: the event-only
Festival Grounds zone has no landscape or area tile, its event quests remain in
their region, the 301 tasks with an evidenced zone are assigned to their
landscape while the 239 tasks without a zone stay unassigned, and the task
board topic covers all 540.
"""
from __future__ import annotations

import json
import re
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'
LANGS = ('de', 'en', 'fr')
LABEL = {'de': 'Festplatz', 'en': 'Festival Grounds', 'fr': 'Pré aux festivités'}


def assignment(path: Path, variable: str):
    source = path.read_text(encoding='utf-8')
    match = re.search(r'window\.%s\s*=\s*' % re.escape(variable), source)
    if not match:
        raise AssertionError('%s missing %s' % (path, variable))
    return json.JSONDecoder().raw_decode(source[match.end():])[0]


def built():
    if not (WEB / 'daten-de.js').is_file():
        raise unittest.SkipTest('web data missing; data run first')
    return {
        lang: {
            'quests': assignment(WEB / ('daten-%s.js' % lang), 'MQL_QUESTS'),
            'deeds': assignment(WEB / ('daten-taten-%s.js' % lang), 'MQL_QUESTS'),
            'summary': assignment(WEB / ('karten-start-%s.js' % lang), 'MQL_KARTEN_SUMMARY'),
            'gebiete': assignment(WEB / ('gebiete-%s.js' % lang), 'MQL_GEBIETE'),
        }
        for lang in LANGS
    }


class AufgabenuebersichtTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.daten = built()

    def test_festival_grounds_is_no_landscape_or_area_tile(self):
        for lang in LANGS:
            gebiete = self.daten[lang]['gebiete']
            names = {gebiet['name'] for region in gebiete['regionen']
                     for gebiet in region['gebiete']}
            self.assertNotIn(LABEL[lang], names, '%s: Festplatz ist eine Kachel' % lang)
            for region in gebiete['regionen']:
                for gebiet in region['gebiete']:
                    self.assertNotIn(LABEL[lang], gebiet['name'], (lang, gebiet['name']))
                    for _id, name in gebiet.get('unter') or []:
                        self.assertNotEqual(name, LABEL[lang], (lang, gebiet['name']))

    def test_festival_event_quests_stay_in_region_eriodor_without_area(self):
        for lang in LANGS:
            quests = self.daten[lang]['quests']
            festival = [q for q in quests if LABEL[lang] in (q.get('zon') or [])]
            self.assertEqual(len(festival), 105, lang)
            for quest in festival:
                self.assertEqual(quest.get('topic'), 'event', (lang, quest['i']))
                self.assertEqual(quest.get('pl'), [['Eriador']], (lang, quest['i']))
                self.assertEqual(quest.get('pk'), [[268437557]], (lang, quest['i']))
            summary = self.daten[lang]['summary']
            self.assertEqual(sum(1 for row in summary
                                 if 'Festplatz' in str(row.get('pl')) or
                                 'Festival Grounds' in str(row.get('pl')) or
                                 'Pré aux festivités' in str(row.get('pl'))), 0, lang)
            self.assertEqual(sum(1 for row in summary if row.get('topic') == 'event'
                                 and row.get('pl') == [['Eriador']]), 105, lang)

    def test_festival_deeds_do_not_place_festival_grounds_as_landscape(self):
        for lang in LANGS:
            deeds = self.daten[lang]['deeds']
            festival = [d for d in deeds if LABEL[lang] in (d.get('zon') or [])]
            self.assertEqual(len(festival), 25, lang)
            for deed in festival:
                for labels in deed.get('pl') or []:
                    self.assertNotIn(LABEL[lang], labels, (lang, deed['i'], labels))
            alone = next(d for d in festival if d['i'] == '70024EB9')
            self.assertEqual(alone.get('pl'), [['Eriador']], lang)
            multi = next(d for d in festival if d['i'] == '7000B06B')
            self.assertEqual([labels[-1] for labels in multi.get('pl') or []],
                             [{'de': 'Das Auenland', 'en': 'The Shire', 'fr': 'Comté'}[lang]],
                             lang)

    def test_tasks_with_zone_are_placed_and_zone_less_stay_unassigned(self):
        expected = {
            'de': {'Nordhöhen': 46, 'Angmar': 33, 'Einsame Lande': 31, 'Evendim': 31,
                   'Trollhöhen': 27, 'Forochel': 22, 'Eregion': 20, 'Breeland': 18,
                   'Das Auenland': 10, 'Ered Luin': 10, 'Wildermark': 9, 'Nebelgebirge': 7},
            'en': {'North Downs': 46, 'Angmar': 33, 'Lone-Lands': 31, 'Evendim': 31,
                   'Trollshaws': 27, 'Forochel': 22, 'Eregion': 20, 'Bree-land': 18,
                   'The Shire': 10, 'Ered Luin': 10, 'Wildermore': 9, 'Misty Mountains': 7},
            'fr': {'Hauts du Nord': 46, 'Angmar': 33, 'Terres Solitaires': 31, 'Evendim': 31,
                   'Trouée des Trolls': 27, 'Forochel': 22, 'Eregion': 20, 'Pays de Bree': 18,
                   'Comté': 10, 'Ered Luin': 10, 'Landes farouches': 9, 'Monts Brumeux': 7},
        }
        for lang in LANGS:
            quests = self.daten[lang]['quests']
            tasks = [q for q in quests if q.get('topic') == 'task']
            self.assertEqual(len(tasks), 540, lang)
            zoned = [q for q in tasks if q.get('zon')]
            without = [q for q in tasks if not q.get('zon')]
            self.assertEqual((len(zoned), len(without)), (301, 239), lang)
            for task in zoned:
                self.assertTrue(task.get('pl'), (lang, task['i']))
                self.assertEqual(len(task['pl']), len(task['pk']), (lang, task['i']))
            for task in without:
                self.assertEqual(task.get('pl'), [], (lang, task['i']))
                self.assertEqual(task.get('pk'), [], (lang, task['i']))
                self.assertEqual(task.get('gpl'), [], (lang, task['i']))
            counts = Counter(labels[1] for task in zoned for labels in task['pl']
                             if len(labels) > 1)
            for landscape, number in expected[lang].items():
                self.assertEqual(counts[landscape], number, (lang, landscape))
            sample = next(q for q in tasks if q['i'] == '70024329')
            self.assertEqual(sample['pl'], [[{'de': 'Eriador', 'en': 'Eriador', 'fr': 'Eriador'}[lang],
                                              {'de': 'Einsame Lande', 'en': 'Lone-Lands',
                                               'fr': 'Terres Solitaires'}[lang]]], lang)
            no_zone = next(q for q in tasks if q['i'] == '70024829')
            self.assertEqual(no_zone.get('pl'), [], lang)

    def test_totals_and_board_topic_cover_all_visible_entries(self):
        for lang in LANGS:
            quests = self.daten[lang]['quests']
            self.assertEqual(len(quests), 15122, lang)
            self.assertEqual(len(self.daten[lang]['deeds']), 5462, lang)
            self.assertEqual(sum(1 for q in quests if q.get('topic') == 'task'), 540, lang)
            summary = self.daten[lang]['summary']
            self.assertEqual(len(summary), 15122, lang)
            self.assertEqual(sum(1 for row in summary if row.get('topic') == 'task'), 540, lang)
            self.assertEqual(sum(1 for row in summary if row.get('topic') == 'task'
                                 and row.get('pl') == []), 239, lang)


class AufgabenuebersichtSeitenTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (WEB / 'rezepte-de.js').is_file():
            raise unittest.SkipTest('website data missing; data run first')
        from build_php_data import load_language
        from php_viewmodel import ViewBuilder, deed_index, deed_view, members_index, quest_view
        cls.model = load_language('de')
        cls.maps = {str(entry['idx']): entry for entry in cls.model['maps']}
        cls.builder = ViewBuilder('de', cls.model, cls.maps)
        cls.quest_view = staticmethod(quest_view)
        cls.deed_view = staticmethod(deed_view)
        cls.deed_index = staticmethod(deed_index)
        cls.members_index = staticmethod(members_index)
        cls.quests = {q['i']: q for q in cls.model['quests']}
        cls.deeds = {d['i']: d for d in cls.model['deeds']}

    def test_task_pages_show_evidenced_zone_or_no_place(self):
        page = self.quest_view(self.builder, self.quests['70024329'])
        self.assertEqual([part['text'] for part in page['area_trail']],
                         ['Eriador', 'Einsame Lande'])
        self.assertIn('Eriador › Einsame Lande', page['chips'])
        empty = self.quest_view(self.builder, self.quests['70024829'])
        self.assertEqual(empty['area_trail'], [])
        self.assertFalse(any(fact['label'] == 'Gebiet' for fact in empty['facts']))

    def test_deed_area_lists_exclude_event_only_zone(self):
        index = self.deed_index(self.model)
        self.assertNotIn('Festplatz', index['by_area'])
        alone = self.deed_view(self.builder, self.deeds['70024EB9'], index)
        self.assertEqual(alone['related_area'], [])
        self.assertIn('Eriador · Festplatz', alone['chips'])

    def test_area_members_use_explicit_quest_places(self):
        members = self.members_index(self.builder, self.model)
        self.assertIn('70024329', [ident for ident, _ in members['q'].get(268437603, [])])
        self.assertIn('7004E17A', [ident for ident, _ in members['q'].get(268437557, [])])
        for map_id, rows in members['q'].items():
            ids = {ident for ident, _ in rows}
            self.assertNotIn('70024829', ids, map_id)
            if map_id != 268437557:
                self.assertNotIn('7004E17A', ids, map_id)


if __name__ == '__main__':
    unittest.main()
