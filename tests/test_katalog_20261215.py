"""New fields of the 2026-12-15 catalogue on the website surfaces.

The generators read the published build; these checks guard the visible fields
at the data and view-model seam. A missing local build skips the check instead
of failing the fast suite.
"""
import json
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from php_viewmodel import honor_view, recipe_view, item_view, deed_view  # noqa: E402

DATEN = ROOT / 'daten'
WEB = ROOT / 'web'


def js_datei(datei, variable):
    text = datei.read_text(encoding='utf-8')
    marker = 'window.%s = ' % variable
    return json.JSONDecoder().raw_decode(text[text.index(marker) + len(marker):])[0]


class Katalog20261215Test(unittest.TestCase):
    def test_recipe_fields_reach_the_page_model(self):
        if not (WEB / 'rezepte-de.js').is_file():
            self.skipTest('web/rezepte-de.js fehlt')
        rows = js_datei(WEB / 'rezepte-de.js', 'MQL_REZEPTE')['r']
        self.assertTrue(all(len(row) == 27 for row in rows))
        self.assertTrue(any(row[22] for row in rows))
        self.assertTrue(any(row[23] for row in rows))
        self.assertTrue(any(row[24] for row in rows))
        self.assertTrue(any(row[25] for row in rows))
        self.assertTrue(any(row[26] for row in rows))
        self.assertTrue(all(row[22] is None or isinstance(row[22], int) for row in rows))
        self.assertTrue(all(row[23] is None or isinstance(row[23], bool) for row in rows))
        self.assertTrue(all(row[24] is None or isinstance(row[24], bool) for row in rows))
        self.assertTrue(all(row[26] is None or isinstance(row[26], int) for row in rows))
        self.assertEqual({row[26] for row in rows if row[26] is not None},
                         {64800, 237600, 583200})
        for sprache in ('en', 'fr'):
            lokal = js_datei(WEB / ('rezepte-%s.js' % sprache), 'MQL_REZEPTE')['r']
            self.assertTrue(any(row[25] for row in lokal), sprache)
            self.assertTrue(any(row[26] for row in lokal), sprache)
        w = {'recipelabel': 'Rezept', 'level': 'Stufe',
             'critical_result': 'Kritischer Erfolg', 'regular_result': 'Normales Ergebnis',
             'day_one': '1 Tag', 'days_n': '%s Tage',
             'hour_one': '1 Stunde', 'hours_n': '%s Stunden'}
        builder = SimpleNamespace(w=w, lang='de', professions={}, items={},
                                  item_link=lambda name: None)
        row = ['Ergebnis', 1, 12, 'Drechsler', 'Virtuose', 'Waffen', [], [], '', 'WOODWORKER',
               '70000001', 4, 5, 7, 0, 0, None, None, '70000002', None, []]
        row.extend([{}, 7, True, False, 'Überragende Werkbank', 237600])
        page = recipe_view(builder, row)
        self.assertEqual(page['xp'], 7)
        self.assertIs(page['guild'], True)
        self.assertIs(page['one_time'], False)
        self.assertEqual(page['facility'], 'Überragende Werkbank')
        self.assertEqual(page['cooldown'], 237600)
        self.assertEqual(page['cooldown_text'], '2 Tage 18 Stunden')
        row[26] = 64800
        self.assertEqual(recipe_view(builder, row)['cooldown_text'], '18 Stunden')
        row[26] = None
        self.assertIsNone(recipe_view(builder, row)['cooldown_text'])

    def test_item_facts_carry_class_and_value(self):
        if not (DATEN / 'items.json').is_file():
            self.skipTest('daten/items.json fehlt')
        items = json.loads((DATEN / 'items.json').read_text(encoding='utf-8'))['items']
        eintrag = items.get('70000411') or items.get('70001B7E')
        self.assertIsNotNone(eintrag)
        self.assertIsNotNone(eintrag.get('val'))
        self.assertTrue((eintrag.get('icl') or {}).get('de'))
        from build_katalogseiten import WORDS
        w = WORDS['de']
        builder = SimpleNamespace(w=w, lang='de', items={}, recipes={},
                                  maps={}, quests={}, deeds={}, professions={},
                                  titles={}, virtues={})
        ctx = SimpleNamespace(details={}, sets={}, labels={}, typen={}, vorkommen={},
                              boni={}, boni_labels={}, referenz={}, full={},
                              damage_types={}, vendor_ids=set(), vendor_names={},
                              catalog_sources={}, hobbys={}, item_sources={},
                              hobby_names={}, variant_members={}, tausch={},
                              tausch_profiles={}, barter={}, skalierung={},
                              werte_tabelle={}, by_name={}, orte={}, index={},
                              resource_names={}, variant_choices=lambda *a: [],
                              label=lambda section, key: '',
                              item_facts=lambda ident, item, details: (15, 15, 'UNCOMMON'),
                              quality=lambda item, details: 'UNCOMMON',
                              item_values=lambda *a: {'armour': 20, 'dps': 0, 'damage': 0,
                                                       'speed': 0, 'damageType': ''},
                              skalierung_index=lambda *a: -1,
                              skalierungskurven=lambda *a: [], stat_name=lambda key: (key, False),
                              profession_name=lambda key: key)
        item = {'n': {'de': 'Hengaim', 'en': 'Hengaim', 'fr': 'Hengaim'},
                'q': 'UNCOMMON', 'l': 15, 'ml': 15, 'ic': 1090520031,
                'val': 160, 'icl': {'de': 'Rüstung: Hände', 'en': 'Armour: Hands',
                                    'fr': 'Armure : Protection des mains'},
                'w': {'armour': 20}, 'quellen': [], 'herstellung': [], 'rezepte': [],
                'verwendung': [], 'zutat': [], 'vor': [], 'haendler': [], 'tausch': [],
                'besch': {}}
        page = item_view(builder, ctx, '70000411', item)
        facts = {row['label']: row['text'] for row in page['item_facts']}
        self.assertEqual(facts['Gegenstandsklasse'], 'Rüstung: Hände')
        self.assertEqual(facts['Wert'], '1 Silber 60 Kupfer')

    def test_title_placement_and_virtue_fields_in_the_page_models(self):
        if not (DATEN / 'titel.json').is_file() or not (DATEN / 'tugenden.json').is_file():
            self.skipTest('titel/tugenden data fehlt')
        builder = SimpleNamespace(w={'level': 'Stufe', 'min_level': 'Benötigt Stufe',
                                     'max_rank': 'Höchstrang'},
                                  lang='de', quests={}, deeds={}, items={})
        vor = next((ident, e) for ident, e in
                   json.loads((DATEN / 'titel.json').read_text(encoding='utf-8'))['eintraege'].items()
                   if e.get('pl') == 'before')
        page = honor_view(builder, 'title', vor[1])
        self.assertEqual(page['placement'], 'before')
        nach = next(e for e in
                    json.loads((DATEN / 'titel.json').read_text(encoding='utf-8'))['eintraege'].values()
                    if e.get('pl') == 'after')
        self.assertEqual(honor_view(builder, 'title', nach)['placement'], 'after')
        tugend = next(iter(json.loads((DATEN / 'tugenden.json').read_text(encoding='utf-8'))['eintraege'].values()))
        seite = honor_view(builder, 'virtue', dict(tugend, name=tugend['n']['de']))
        self.assertTrue(seite.get('description'))
        self.assertIsInstance(seite.get('max_rank'), int)
        self.assertIsInstance(seite.get('min_level'), int)
        self.assertIsInstance(seite.get('symbol'), int)

    def test_title_templates_reach_the_page_model(self):
        if not (DATEN / 'titel.json').is_file():
            self.skipTest('daten/titel.json fehlt')
        titel = json.loads((DATEN / 'titel.json').read_text(encoding='utf-8'))['eintraege']
        mit = [e for e in titel.values() if e.get('tpl')]
        self.assertGreater(len(mit), 3000)
        entry = next(e for e in mit if all(e['tpl'].get(lang) for lang in ('de', 'en', 'fr')))
        builder = SimpleNamespace(w={'level': 'Stufe'}, lang='de', quests={}, deeds={}, items={})
        page = honor_view(builder, 'title', entry)
        self.assertEqual(page.get('template'), entry['tpl']['de'])
        self.assertTrue(page.get('ranked'))
        self.assertNotIn('\\q', page.get('template', ''))

    def test_deed_min_level_is_a_page_fact(self):
        if not (DATEN / 'taten-de.json').is_file():
            self.skipTest('daten/taten-de.json fehlt')
        taten = json.loads((DATEN / 'taten-de.json').read_text(encoding='utf-8'))['quests']
        with_vl = [row for row in taten if row.get('vl')]
        self.assertGreater(len(with_vl), 4000)
        row = next((row for row in with_vl if row.get('type') and not row.get('rw')), with_vl[0])
        from build_katalogseiten import WORDS
        builder = SimpleNamespace(w=WORDS['de'], lang='de', items={}, maps={},
                                  quests={}, deeds={}, item_link=lambda name: None)
        page = deed_view(builder, row, {'by_area': {}, 'by_art': {}})
        labels = {fact['label']: fact['text'] for fact in page['facts']}
        self.assertEqual(labels.get(WORDS['de']['min_level']), row['vl'])

    def test_hobbies_have_resolved_title_names(self):
        if not (DATEN / 'hobbys.json').is_file():
            self.skipTest('daten/hobbys.json fehlt')
        hobbys = json.loads((DATEN / 'hobbys.json').read_text(encoding='utf-8'))['hobbys']
        for entry in hobbys.values():
            self.assertEqual(len(entry['titles']), 5)
            for titel in entry['titles']:
                for lang in ('de', 'en', 'fr'):
                    self.assertTrue(titel['name'].get(lang))

    def test_travel_legs_carry_swift_and_paper_flags(self):
        if not (DATEN / 'reise-de.json').is_file():
            self.skipTest('daten/reise-de.json fehlt')
        for sprache in ('de', 'en', 'fr'):
            daten = json.loads((DATEN / ('reise-%s.json' % sprache)).read_text(encoding='utf-8'))
            strecken = daten['strecken']
            self.assertTrue(all(isinstance(s.get('schnell'), bool) for s in strecken), sprache)
            self.assertTrue(all(isinstance(s.get('papier'), bool) for s in strecken), sprache)
            self.assertTrue(any(s['papier'] is False for s in strecken), sprache)
            self.assertTrue(any(s['papier'] is True for s in strecken), sprache)
        self.assertIn("kante.papier === false", (ROOT / 'web' / 'reise.js').read_text(encoding='utf-8'))

    def test_mobs_on_bosses_carry_classification_fields(self):
        phpdata = Path(os.environ.get('LLB_DATA') or (Path.home() / '.cache' / 'llb-php' / 'phpdata'))
        if not (phpdata / 'de' / 'bosses-index.json').is_file():
            self.skipTest('phpdata fehlt')
        rows = json.loads((phpdata / 'de' / 'bosses-index.json').read_text(encoding='utf-8'))['bosses']
        self.assertTrue(rows)
        self.assertTrue(any('alignment' in row for row in rows))
        self.assertTrue(any('trophies' in row for row in rows))
        self.assertTrue(any(row.get('faction') for row in rows))
        self.assertTrue(all(row.get('areas') for row in rows))
        for sprache in ('en', 'fr'):
            lokal = json.loads((phpdata / sprache / 'bosses-index.json')
                               .read_text(encoding='utf-8'))['bosses']
            self.assertEqual({(row['instance'], row['id']) for row in lokal},
                             {(row['instance'], row['id']) for row in rows}, sprache)
            self.assertTrue(any(row.get('alignment') for row in lokal), sprache)
            self.assertTrue(any(row.get('faction') for row in lokal), sprache)
            self.assertTrue(all(row.get('areas') for row in lokal), sprache)
        from texte_i18n import text
        for sprache in ('de', 'en', 'fr'):
            for key in ('bosses.faction', 'bosses.gender', 'bosses.male',
                        'bosses.female', 'bosses.trophies', 'bosses.areas',
                        'word.yes', 'word.no'):
                self.assertTrue(text(sprache, key), (sprache, key))

    def test_quest_flags_reach_web_data(self):
        datei = DATEN / 'quests-de.json'
        if not datei.is_file():
            self.skipTest('daten/quests-de.json fehlt')
        rows = json.loads(datei.read_text(encoding='utf-8'))['quests']
        for flag in ('contains_instance_quest', 'can_bestow_inside_instance',
                     'show_raid_in_journal', 'auto_share', 'pay_to_repeat_cost'):
            self.assertTrue(any(row.get(flag) for row in rows), flag)
        sample = next(row for row in rows if row['i'] == '700082EB')
        self.assertEqual(sample.get('pay_to_repeat_cost'), 1)
        self.assertNotIn('shareable', sample)

    def test_quest_targets_keep_client_condition_metadata(self):
        datei = DATEN / 'quests-de.json'
        if not datei.is_file():
            self.skipTest('daten/quests-de.json fehlt')
        quests = json.loads(datei.read_text(encoding='utf-8'))['quests']
        sample = next(row for row in quests if row['i'] == '70000013')
        self.assertTrue(sample['t'])
        self.assertEqual(sample['t'][0][4:7], [1, 0, '70000012'])
        self.assertTrue(all(len(ziel) >= 7 for row in quests for ziel in row.get('t') or []))

    def test_dungeon_required_traits_reach_the_interior_map_data(self):
        if not (WEB / 'kartenebenen-de.js').is_file():
            self.skipTest('kartenebenen-de.js fehlt')
        daten = js_datei(WEB / 'kartenebenen-de.js', 'MQL_EBENEN')
        if not daten.get('d'):
            self.skipTest('keine Dungeon-Bedingungen im Datenstand')
        self.assertEqual(len(daten['d']), 117)
        self.assertEqual(daten['d']['1879124351'], 'Erkunder der Tiefen')
        fr = js_datei(WEB / 'kartenebenen-fr.js', 'MQL_EBENEN')
        self.assertNotIn('${', fr['d']['1879124351'])
        en = js_datei(WEB / 'kartenebenen-en.js', 'MQL_EBENEN')
        self.assertEqual(en['d']['1879124351'], 'Seeker of Deep Places')


if __name__ == '__main__':
    unittest.main()
