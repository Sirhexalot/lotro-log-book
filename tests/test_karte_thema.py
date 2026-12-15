"""Map list, topic filter and detail without the old quest.a grouping.

The 2026-12-15 catalogue names a quest's journal topic in ``topic`` (with the
theme path in ``tp``). The map list is flat, the map filter offers the topics
with current counts in DE/EN/FR, and the detail pane names the topic instead of
the old ``a`` section. The epic special view keeps its own tree.
"""
from __future__ import annotations

import json
import os
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'
DATEN = ROOT / 'daten'
KATALOG = Path(os.environ.get('LLB_CATALOGUE')
               or Path.home() / '.cache/llb-dist/epic-2026-12-15'
               if (Path.home() / '.cache/llb-dist/epic-2026-12-15' / 'catalogue.json').is_file()
               else Path.home() / '.cache' / 'llb-catalogue')
TOPICS = ('regional', 'epic', 'task', 'event', 'class', 'origin', 'craft',
          'mission', 'instance', 'delving', 'reputation', 'allegiance',
          'neighbour', 'special', 'housing')


def js_datei(datei: Path, variable: str):
    text = datei.read_text(encoding='utf-8')
    marker = 'window.%s = ' % variable
    return json.JSONDecoder().raw_decode(text[text.index(marker) + len(marker):])[0]


class KarteThemaTest(unittest.TestCase):
    def test_filter_dialog_carries_the_topic_group_in_both_entry_points(self):
        for path in ('php/templates/app/karte.twig', 'web/index.html'):
            text = (ROOT / path).read_text(encoding='utf-8')
            self.assertIn('id="kartenfilter-themen"', text, path)
            self.assertIn('data-t="kartenfilter_thema"', text, path)
            self.assertIn('class="kartenfilter-status kartenfilter-optionen" id="kartenfilter-themen"', text, path)
            self.assertIn('id="kartenfilter-typen"', text, path)
            self.assertIn('data-t="kartenfilter_tatentyp"', text, path)
            self.assertIn('class="kartenfilter-status kartenfilter-optionen" id="kartenfilter-typen"', text, path)
            self.assertNotIn('kartenfilter-themen"', text.replace('id="kartenfilter-themen"', ''), path)
        css = (ROOT / 'web/style.css').read_text(encoding='utf-8')
        # Topic and deed-type fieldsets share the one-column option layout.
        self.assertIn('.kartenfilter-optionen { grid-template-columns: minmax(0, 1fr); }', css)
        self.assertIn('.kartenfilter-optionen label { align-items: center; gap: 10px; min-height: 30px; padding: 4px 8px; }', css)
        self.assertIn('.kartenfilter-optionen .kartenfilter-zahl {', css)
        self.assertIn('overflow-wrap: normal; word-break: normal; hyphens: none;', css)
        filter_css = css.split('.kartenfilter {', 1)[1].split('\n.ast {', 1)[0]
        self.assertNotIn('overflow-wrap: anywhere', filter_css)
        # Header and footer stay visible on desktop too; the popup fits the viewport.
        self.assertIn('.kartenfilter-kopf, .kartenfilter-fuss {', css)
        self.assertIn('max-height: min(72vh, 580px, calc(100vh - 235px));', css)
        self.assertIn('min-width: 32px;', css)

    def test_topic_labels_exist_in_all_three_languages(self):
        for lang in ('de', 'en', 'fr'):
            texte = json.loads((ROOT / 'i18n' / ('%s.json' % lang)).read_text(encoding='utf-8'))['texte']
            self.assertTrue(texte.get('app.kartenfilter_thema'), lang)
            labels = [texte.get('app.kartenthema_' + key) for key in TOPICS]
            self.assertTrue(all(labels), lang)
            self.assertEqual(len(set(labels)), len(labels), lang)
            for key in TOPICS:
                self.assertIn('"kartenthema_%s":' % key,
                              (WEB / 'texte-i18n.js').read_text(encoding='utf-8'), (lang, key))
        texte = json.loads((ROOT / 'i18n/de.json').read_text(encoding='utf-8'))['texte']
        self.assertEqual(texte['app.kartenthema_housing'], 'Unterkunft')
        self.assertEqual(texte['app.kartenthema_delving'], 'Erkundungen')
        self.assertEqual(json.loads((ROOT / 'i18n/fr.json').read_text(encoding='utf-8'))
                         ['texte']['app.kartenthema_task'], 'Tableau des tâches')

    def test_catalogue_topics_match_the_map_topic_list(self):
        if not (KATALOG / 'catalogue.json').is_file():
            self.skipTest('catalogue.json fehlt')
        catalogue = json.loads((KATALOG / 'catalogue.json').read_text(encoding='utf-8'))
        for lang in ('de', 'en', 'fr'):
            topics = {row.get('topic') for row in catalogue['quests'][lang]
                      if not row.get('hidden') and row.get('topic')}
            self.assertEqual(topics, set(TOPICS), lang)
        code = (WEB / 'app.js').read_text(encoding='utf-8')
        self.assertIn("var THEMEN = ['regional', 'epic', 'task', 'event', 'class', 'origin', 'craft',", code)
        self.assertIn("'mission', 'instance', 'delving', 'reputation', 'allegiance', 'neighbour',", code)
        self.assertIn("'special', 'housing'];", code)

    def test_map_list_is_flat_and_detail_names_the_topic(self):
        code = (WEB / 'app.js').read_text(encoding='utf-8')
        start = code.index('function zeigeListeIn(')
        end = code.index('function zeigeListe(', start)
        block = code[start:end]
        self.assertNotIn('quest.a', block)
        self.assertNotIn('abschnittPrefix', block)
        self.assertNotIn('listenfalten', block)
        self.assertIn('function geografieSchluessel(quest)', code)
        self.assertIn("faktum(t('kartenfilter_thema'), thema)", code)
        self.assertNotIn("faktum(t('bl_art'), quest.a)", code)
        self.assertIn('function themaVon(quest)', code)
        self.assertIn('function themaFilterAktiv()', code)
        self.assertIn("if (themaFilterAktiv()) {", code)
        self.assertIn("zustand.thema = THEMEN.filter", code)
        self.assertIn("input[name=\"kartenthema\"]", code)
        self.assertIn("data-themazahl", code)
        # The epic special view keeps its own tree and ignores the map topic filter.
        self.assertIn("!(zustand.knoten && sonderFuer(zustand.knoten))", code)
        self.assertIn('if (sonder && sonder.zahlen) {', code)
        self.assertIn('themenAnzeigen({}); typenAnzeigen({}); return;', code)

    def test_summary_keeps_topic_for_the_map_filter(self):
        generator = (ROOT / 'tools/build_karten_kurz.py').read_text(encoding='utf-8')
        self.assertIn("'topic'", generator)
        for lang in ('de', 'en', 'fr'):
            path = WEB / ('karten-start-%s.js' % lang)
            if not path.is_file():
                self.skipTest('karten-start fehlt')
            summary = js_datei(path, 'MQL_KARTEN_SUMMARY')
            self.assertTrue(any(row.get('topic') for row in summary), lang)
            self.assertTrue(all(not {'n', 'd', 'gt', 't'} & row.keys() for row in summary), lang)
        shard = WEB / 'karten-daten' / 'aufgaben' / 'de' / 'map-268437678.js'
        if shard.is_file():
            rows = js_datei(shard, 'MQL_GEBIETS_DATEN')
            self.assertTrue(any(row.get('topic') for row in rows))

    def test_deed_type_labels_and_source(self):
        for lang in ('de', 'en', 'fr'):
            texte = json.loads((ROOT / 'i18n' / ('%s.json' % lang)).read_text(encoding='utf-8'))['texte']
            self.assertTrue(texte.get('app.kartenfilter_tatentyp'), lang)
            for key in ('slayer', 'explorer', 'lore', 'class', 'reputation', 'event', 'race'):
                self.assertEqual(texte.get('app.kartentyp_' + key), texte.get('word.deed_type_' + key), (lang, key))
            for key in ('kartenfilter_tatentyp', 'kartentyp_slayer', 'kartentyp_explorer',
                        'kartentyp_lore', 'kartentyp_class', 'kartentyp_reputation',
                        'kartentyp_event', 'kartentyp_race'):
                self.assertIn(('"%s":' % key), (WEB / 'texte-i18n.js').read_text(encoding='utf-8'), (lang, key))
        self.assertEqual(json.loads((ROOT / 'i18n/de.json').read_text(encoding='utf-8'))['texte']
                         ['app.kartenfilter_tatentyp'], 'Taten-Typ')
        self.assertEqual(json.loads((ROOT / 'i18n/en.json').read_text(encoding='utf-8'))['texte']
                         ['app.kartenfilter_tatentyp'], 'Deed type')
        self.assertEqual(json.loads((ROOT / 'i18n/fr.json').read_text(encoding='utf-8'))['texte']
                         ['app.kartenfilter_tatentyp'], 'Type de prouesse')
        code = (WEB / 'app.js').read_text(encoding='utf-8')
        self.assertIn("var TATENTYPEN = ['slayer', 'explorer', 'lore', 'class', 'reputation', 'event', 'race'];", code)
        start = code.index('function typVon(eintrag)')
        end = code.index('function typName(key)', start)
        block = code[start:end]
        self.assertIn('eintrag.dtype', block)
        self.assertNotIn('eintrag.a', block)
        self.assertNotIn('quest.a', block)
        self.assertIn('function zeichneCheckboxOptionen(', code)
        self.assertIn("zeichneCheckboxOptionen(typenFeld, optionen, zustand.typ, 'kartentyp', 'typzahl')", code)
        self.assertIn("if (typFilterAktiv()) {", code)
        self.assertIn("zustand.typ = TATENTYPEN.filter", code)
        # The old category field stays out of the deed type source and filter.
        self.assertNotIn("typVon(eintrag) === eintrag.a", code)
        for lang in ('de', 'en', 'fr'):
            path = WEB / ('daten-taten-%s.js' % lang)
            if not path.is_file():
                self.skipTest('daten-taten fehlt')
            rows = js_datei(path, 'MQL_QUESTS')
            self.assertEqual({row.get('dtype') for row in rows},
                             {'slayer', 'explorer', 'lore', 'class', 'reputation', 'event', 'race'}, lang)
            for row in rows:
                self.assertTrue(row.get('dtype'), (lang, row.get('i')))
                self.assertTrue(row.get('type'), (lang, row.get('i')))

    def test_web_quest_data_has_a_topic_for_every_visible_quest(self):
        path = DATEN / 'quests-de.json'
        if not path.is_file():
            self.skipTest('daten/quests-de.json fehlt')
        rows = json.loads(path.read_text(encoding='utf-8'))['quests']
        self.assertTrue(rows)
        self.assertEqual({row.get('topic') for row in rows}, set(TOPICS))
        for row in rows:
            self.assertIn(row.get('topic'), TOPICS, row.get('i'))


if __name__ == '__main__':
    unittest.main()
