"""Explicit catalogue structure fields reach the website model and pages.

Checks the visible deed/quest data for localized types, explicit places,
multi-zone placement and the deed page rules (real area chip, no empty area
chip on pure type deeds, "More deeds in this area" grouped by zone).
"""
from __future__ import annotations

import json
import os
import re
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT))

from texte_i18n import text  # noqa: E402


def assignment(path: Path, variable: str):
    source = path.read_text(encoding='utf-8')
    match = re.search(r'window\.%s\s*=\s*' % re.escape(variable), source)
    if not match:
        raise AssertionError('%s missing %s' % (path, variable))
    return json.JSONDecoder().raw_decode(source[match.end():])[0]


def data(lang):
    if not (WEB / ('daten-%s.js' % lang)).is_file():
        raise unittest.SkipTest('web data missing; build_daten.py first')
    return (assignment(WEB / ('daten-%s.js' % lang), 'MQL_QUESTS'),
            assignment(WEB / ('daten-taten-%s.js' % lang), 'MQL_QUESTS'))


def catalogue():
    candidates = [
        os.environ.get('LLB_CATALOGUE'),
        str(Path.home() / '.cache/llb-catalogue-2026-12-14-r2'),
        str(Path.home() / '.cache/llb-catalogue'),
    ]
    for candidate in candidates:
        if candidate and (Path(candidate) / 'catalogue.json').is_file():
            return json.loads((Path(candidate) / 'catalogue.json').read_text(encoding='utf-8'))
    return None


class StrukturfelderDatenTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.daten = {lang: data(lang) for lang in ('de', 'en', 'fr')}
        cls.kat = catalogue()
        cls.arealabels = {}
        if cls.kat:
            for entry in cls.kat.get('area_tree') or []:
                cls.arealabels[entry['key']] = entry['labels']

    def test_deed_type_counts_and_localization(self):
        counts = {'slayer': 2270, 'reputation': 1203, 'class': 610,
                  'explorer': 502, 'lore': 501, 'event': 375, 'race': 1}
        for lang in ('de', 'en', 'fr'):
            _quests, deeds = self.daten[lang]
            self.assertEqual(len(deeds), 5462, lang)
            self.assertEqual(Counter(deed.get('dtype') for deed in deeds), counts, lang)
            for key, number in counts.items():
                label = text(lang, 'word.deed_type_' + key)
                self.assertEqual(sum(1 for deed in deeds if deed.get('type') == label),
                                 number, '%s %s' % (lang, key))
            self.assertFalse(any(deed.get('type') == 'Aufgabentat' for deed in deeds))

    def test_explicit_places_and_multi_zone_rule(self):
        for lang in ('de', 'en', 'fr'):
            _quests, deeds = self.daten[lang]
            for deed in deeds:
                self.assertIn('reg', deed, deed['i'])
                self.assertIn('zon', deed, deed['i'])
                self.assertIn('gpl', deed, deed['i'])
                if deed.get('zon'):
                    self.assertTrue(deed.get('pl'), '%s %s ohne Platzierung' % (lang, deed['i']))
                    self.assertEqual(len(deed['pl']), len(deed['pk']), deed['i'])
                    for labels, ids in zip(deed['pl'], deed['pk']):
                        self.assertTrue(all(labels), (deed['i'], labels))
                        self.assertEqual(len(labels), len(ids), (deed['i'], labels, ids))
                else:
                    self.assertNotIn('pl', deed, '%s %s: reine Typ-Tat ohne Gebiet' % (lang, deed['i']))
        if not self.kat:
            self.skipTest('catalogue for zone labels unavailable')
        targets = {'zone:Moria': 172, 'zone:Mirkwood': 53,
                   'zone:Croftlands': 55, 'zone:Rohan - Eastemnet': 23}
        for lang in ('de', 'en', 'fr'):
            _quests, deeds = self.daten[lang]
            for key, number in targets.items():
                label = self.arealabels[key].get(lang) or self.arealabels[key]['en']
                label = label.replace('\xa0', ' ')
                zoned = sum(1 for deed in deeds if label in (deed.get('zon') or []))
                self.assertEqual(zoned, number, '%s %s zon' % (lang, key))
                placed = sum(1 for deed in deeds
                             if any(path and path[-1] == label for path in deed.get('pl') or []))
                self.assertEqual(placed, number, '%s %s pl' % (lang, key))
        # A multi-zone deed appears in every affected landscape path.
        multi = next(deed for deed in self.daten['de'][1]
                     if len(deed.get('zon') or []) >= 2 and 'Moria' in deed['zon'])
        ends = {path[-1] for path in multi['pl']}
        self.assertIn('Moria', ends)
        self.assertIn('Düsterwald', ends)

    def test_quest_structure_fields_reach_the_model(self):
        for lang in ('de', 'en', 'fr'):
            quests, _deeds = self.daten[lang]
            self.assertEqual(len(quests), 15122, lang)
            topics = Counter(quest.get('topic') for quest in quests)
            self.assertEqual(topics['event'], 652, lang)
            self.assertEqual(sum(topics.values()), 15122, lang)
            self.assertEqual(sum(1 for quest in quests if quest.get('event')), 625, lang)
            self.assertTrue(all(quest.get('topic') == 'event'
                                for quest in quests if quest.get('event')), lang)
            self.assertEqual(sum(1 for quest in quests if quest.get('origin')), 93, lang)
            self.assertEqual(sum(1 for quest in quests if quest.get('cls')), 290, lang)
            for quest in quests:
                if quest.get('event') or quest.get('topic') == 'event' or quest.get('cls') or quest.get('topic') in ('class', 'origin'):
                    self.assertTrue(quest.get('topic'), '%s %s ohne topic' % (lang, quest['i']))
            sample = next(quest for quest in quests if quest['i'] == '70035920')
            self.assertEqual(sample.get('topic'), 'regional')
            self.assertEqual(sample.get('zon'), [{'de': 'Fangorn', 'en': 'Fangorn', 'fr': 'Fangorn'}[lang]])
            self.assertEqual(sample.get('are'), [{'de': 'Bundwald', 'en': 'Balewood', 'fr': 'Bottebois'}[lang]])
            self.assertEqual(sample.get('gpl'), [[{'de': 'Rohan', 'en': 'Rohan', 'fr': 'Rohan'}[lang],
                                                  {'de': 'Fangorn', 'en': 'Fangorn', 'fr': 'Fangorn'}[lang]]])
            self.assertEqual(sample.get('geo'), [[
                {'de': 'Rohan', 'en': 'Rohan', 'fr': 'Rohan'}[lang],
                {'de': 'Fangorn', 'en': 'Fangorn', 'fr': 'Fangorn'}[lang],
                {'de': 'Bundwald', 'en': 'Balewood', 'fr': 'Bottebois'}[lang]]])


class StrukturfelderSeitenTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (WEB / 'rezepte-de.js').is_file():
            raise unittest.SkipTest('website data missing; data run first')
        from build_php_data import load_language
        from php_viewmodel import ViewBuilder, deed_index, deed_view, quest_view
        cls.model = load_language('de')
        cls.maps = {str(entry['idx']): entry for entry in cls.model['maps']}
        cls.builder = ViewBuilder('de', cls.model, cls.maps)
        cls.index = deed_index(cls.model)
        cls.render_deed = staticmethod(lambda deed: deed_view(cls.builder, deed, cls.index, None))
        cls.render_quest = staticmethod(lambda quest: quest_view(cls.builder, quest))
        cls.deeds = {deed['i']: deed for deed in cls.model['deeds']}

    def test_swanfleet_tab_deed_shows_real_area_and_type(self):
        page = self.render_deed(self.deeds['700624DE'])
        self.assertIn('Ruf', page['chips'])
        self.assertTrue(any(c.startswith('Eriador · Schwanenfleet (') and 'Mooshang' in c
                            for c in page['chips']), page['chips'])
        self.assertNotIn('Weitere Inhalte', ' '.join(page['chips']))
        self.assertNotIn('Ohne Gebiet', ' '.join(page['chips']))
        self.assertEqual(page['facts'][0], {'label': 'Taten-Typ', 'text': 'Ruf'})
        self.assertTrue(any(f['label'] == 'Gebiet' and 'Schwanenfleet' in f['text']
                            for f in page['facts']))

    def test_class_deed_without_zone_gets_no_empty_area_chip(self):
        deed = next(d for d in self.model['deeds']
                    if d.get('type') == 'Klasse' and not d.get('zon'))
        page = self.render_deed(deed)
        self.assertIn('Klasse', page['chips'])
        self.assertFalse(any(f['label'] == 'Gebiet' for f in page['facts']))
        self.assertFalse(any('Ohne Gebiet' in chip for chip in page['chips']))
        self.assertEqual(len(page['chips']), len([c for c in page['chips']
                                                  if not any(part in c for part in ('Weitere Inhalte', 'Ohne Gebiet'))]))

    def test_moria_deed_counts_every_moria_deed_in_its_context(self):
        deed = next(d for d in self.model['deeds']
                    if d.get('zon') == ['Moria'] and d.get('type') == 'Entdecker')
        page = self.render_deed(deed)
        self.assertIn('Rhovanion · Moria', page['chips'])
        self.assertEqual(len(page['related_area']), 171)

    def test_quest_page_keeps_sample_place_and_trail(self):
        quest = next(quest for quest in self.model['quests'] if quest['i'] == '70035920')
        page = self.render_quest(quest)
        texts = [part['text'] for part in page['area_trail']]
        self.assertEqual(texts, ['Rohan', 'Fangorn', 'Bundwald'])
        self.assertIn('Rohan › Fangorn › Bundwald', page['chips'])
        self.assertEqual(quest.get('are'), ['Bundwald'])


if __name__ == '__main__':
    unittest.main()
