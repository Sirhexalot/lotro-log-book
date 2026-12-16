"""Website data enrichment: missions/encounters, reputation bonuses, tasks, warbands.

The checks run against the built web catalogue, the generated PHP page models
and raw PHP rendering. They keep hidden records out, keep the existing entity
lists and IDs unchanged, and prove that the new facts reach the real pages.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'
DATEN = ROOT / 'daten'
PHPDATA = Path(os.environ.get('LLB_DATA') or Path.home() / '.cache' / 'llb-php' / 'phpdata')
KATALOG = Path(os.environ.get('LLB_CATALOGUE')
               or (Path.home() / '.cache/llb-dist/epic-2026-12-15'
                   if (Path.home() / '.cache/llb-dist/epic-2026-12-15' / 'catalogue.json').is_file()
                   else Path.home() / '.cache/llb-catalogue'))
SPRACHEN = ('de', 'en', 'fr')


def assignment(path: Path, variable: str):
    text = path.read_text(encoding='utf-8')
    marker = 'window.%s = ' % variable
    start = text.index(marker) + len(marker)
    return json.JSONDecoder().raw_decode(text[start:])[0]


def page_file(lang: str, kind: str, ident: str) -> Path:
    return PHPDATA / lang / ('page-' + kind) / (hashlib.md5(ident.encode()).hexdigest()[:2] + '.json')


class WebdatenTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = WEB / 'daten-de.js'
        if not path.is_file():
            raise unittest.SkipTest('web data missing; build_daten.py first')
        cls.quests = {row['i']: row for row in assignment(path, 'MQL_QUESTS')}

    def test_tasks_stay_ordinary_quests_with_complete_board_facts(self):
        tasks = [row for row in self.quests.values() if row.get('topic') == 'task']
        self.assertEqual(len(tasks), 540)
        self.assertFalse(any('DNT' in row['n'] or 'HIDING' in row['n'] for row in tasks))
        task = self.quests['70065919']
        self.assertEqual(task['task']['hand_in'][0]['count'], 10)
        self.assertEqual(task['task']['faction']['id'], '7006595D')
        self.assertEqual(task['task']['max_times'], -1)
        self.assertTrue(task['task']['objectives'])
        self.assertIn('Marken des Heldentums', task['task']['objectives'][0])

    def test_missions_rest_on_existing_quest_pages_only(self):
        missions = [row for row in self.quests.values() if row.get('mission')]
        self.assertEqual(len(missions), 412)
        mission = self.quests['70057EBE']['mission']
        self.assertEqual(mission['levels'], [20, 160])
        self.assertEqual(mission['group_sizes'], [1, 2])
        self.assertEqual(mission['max_players'], 2)
        self.assertTrue(mission['delving_eligible'])
        self.assertTrue(mission['description'].startswith('In den Hallen von Thikil-gundu'))
        self.assertNotIn('70057BDC', self.quests)

    def test_warband_profiles_use_the_curated_family_and_keep_links(self):
        if not (KATALOG / 'warbands.json').is_file():
            self.skipTest('catalogue warbands.json missing')
        import sys
        sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
        import kampfgruppen
        profile = kampfgruppen.profile('de', KATALOG)
        self.assertEqual(len(profile['quests']), 97)
        self.assertEqual(len(profile['deeds']), 7)
        self.assertEqual(len({row['id'] for row in profile['quests'].values()}), 84)
        sample = profile['quests']['70030F81']
        self.assertEqual(sample['title'], 'Kampfgruppe: Dahámab')
        self.assertEqual(sample['group'], ['Schlachtzug'])
        self.assertTrue(sample['description'])
        self.assertEqual([row['item'] for row in sample['loot']],
                         ['7002E28D', '70031BE2'])
        self.assertEqual(sample['path'], ['Rohan', 'Ackerland', 'Die Norhofen'])
        self.assertTrue(sample['places'])
        self.assertTrue(sample['repeatable'])

    def test_reputation_modifiers_are_linked_to_existing_factions(self):
        path = DATEN / 'fraktionen.json'
        if not path.is_file():
            self.skipTest('daten/fraktionen.json missing')
        fraktionen = json.loads(path.read_text(encoding='utf-8'))['fraktionen']
        with_modifier = {ident: row['modifier'] for ident, row in fraktionen.items()
                         if row.get('modifier')}
        self.assertEqual(len(with_modifier), 69)
        self.assertEqual(sum(len(row['tiers']) for row in with_modifier.values()), 221)
        self.assertTrue(all(row['vip_exclusive'] for row in with_modifier.values()))
        self.assertIn('7000A88C', with_modifier)
        self.assertEqual([row['tier'] for row in with_modifier['7000A88C']['tiers']],
                         [5, 6, 7])
        self.assertNotIn('points', with_modifier['7000A88C'])

    def test_instances_keep_167_rows_and_receive_matching_encounter_facts(self):
        path = DATEN / 'instanzen.json'
        if not path.is_file():
            self.skipTest('daten/instanzen.json missing')
        instanzen = json.loads(path.read_text(encoding='utf-8'))['instanzen']
        self.assertEqual(len(instanzen), 167)
        self.assertEqual(sum('encounter' in row for row in instanzen.values()), 55)
        self.assertEqual(instanzen['7002148C']['encounter']['featured_instance']['cap_quest'],
                         '7004567C')
        self.assertIn('random_bestowal_quests', instanzen['7002148C']['encounter'])
        self.assertEqual(instanzen['700360CB']['encounter']['epic_quest']['quest'], '700379ED')
        # Hidden finder/test templates from encounters.json never enter the list.
        self.assertNotIn('7002ADEC', instanzen)
        self.assertNotIn('700355EA', instanzen)


class BuilderFixtureTest(unittest.TestCase):
    def test_encounter_helper_ignores_hidden_and_keeps_only_known_facts(self):
        import sys
        sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
        from build_instanzen import _begegnung
        encounters = {
            '70000001': {'id': '70000001', 'description': {'de': 'x'},
                         'featured_instance': {'cap_quest': '70000002',
                                               'non_cap_quest': '70000003'},
                         'random_bestowal_quests': [{'count': 1,
                                                     'quests': ['70000004']}],
                         'epic_quest': {'quest': '70000005', 'objective': 1}},
            '70000006': {'id': '70000006', 'hidden': True,
                         'featured_instance': {'cap_quest': '70000002'}},
        }
        self.assertEqual(_begegnung(encounters, '70000001'), {
            'featured_instance': {'cap_quest': '70000002',
                                  'non_cap_quest': '70000003'},
            'random_bestowal_quests': [{'count': 1, 'quests': ['70000004']}],
            'epic_quest': {'quest': '70000005', 'objective': 1},
        })
        self.assertEqual(_begegnung(encounters, '70000006'), {})
        self.assertEqual(_begegnung(encounters, '70000007'), {})

    def test_reputation_modifier_loader_ignores_unknown_links(self):
        import sys
        sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
        from build_fraktionen import modifikatoren
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, 'reputation-modifiers.json').write_text(json.dumps({
                'modifiers': {'70000001': {
                    'id': 1, 'name': {'de': 'Bonus', 'en': 'Bonus',
                                      'fr': 'Bonus'},
                    'description': {'de': 'Text', 'en': 'Text', 'fr': 'Text'},
                    'vip_exclusive': True,
                    'tiers': [{'tier': 5, 'modifier': 0.1}],
                }},
                'factions': {'70000002': {'modifier': 1},
                             '70000003': {'modifier': 999}},
            }), encoding='utf-8')
            result = modifikatoren(Path(folder))
            self.assertEqual(set(result), {'70000002'})
            self.assertEqual(result['70000002']['tiers'],
                             [{'tier': 5, 'modifier': 0.1}])
            self.assertTrue(result['70000002']['vip_exclusive'])


class PhpSeitenTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which('php'):
            raise unittest.SkipTest('PHP required')
        if not (PHPDATA / 'de' / 'instance-details.json').is_file() \
                or not (PHPDATA / 'i18n' / 'de.json').is_file():
            raise unittest.SkipTest('phpdata missing; tools/build_php_data.py + build_php_labels.py')
        cls.tmp = Path(tempfile.mkdtemp(prefix='llb-anreicherung-'))
        cls.cache = cls.tmp / 'twig'

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def seite(self, ident: str, kind: str):
        return json.loads(page_file('de', kind, ident).read_text(encoding='utf-8'))[
            'entities'][ident]

    def render(self, url: str) -> str:
        env = dict(os.environ)
        env['LLB_ROOT'] = str(ROOT)
        env['LLB_DATA'] = str(PHPDATA)
        env['LLB_WEB'] = str(ROOT / 'web')
        env['LLB_VENDOR'] = str(ROOT / 'vendor')
        env['LLB_CACHE'] = str(self.cache)
        script = ('require getenv("LLB_VENDOR")."/autoload.php";'
                  '$_SERVER["REQUEST_URI"]=' + json.dumps(url) + ';'
                  '$_GET=[];parse_str((string)parse_url($_SERVER["REQUEST_URI"],PHP_URL_QUERY),$_GET);'
                  'require ' + json.dumps(str(ROOT / 'php/public/index.php')) + ';')
        result = subprocess.run(['php', '-d', 'opcache.enable_cli=0', '-r', script],
                                cwd=ROOT, capture_output=True, text=True, env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('Interner Fehler', result.stdout)
        return result.stdout

    def test_task_page_has_board_facts_and_same_url(self):
        page = self.seite('70065919', 'q')
        self.assertTrue(page['task'])
        labels = {fact['label']: fact for fact in page['task']['facts']}
        self.assertIn('Abgabe', labels)
        self.assertIn('Fraktion', labels)
        self.assertIn('Wiederholbar', labels)
        html = self.render('/de/aufgabe/70065919/')
        self.assertIn('id="aufgabenbrett"', html)
        self.assertIn('10 × Marke des Heldentums', html)
        self.assertIn('Der Pfad der Tapferkeit (Stufe 2)', html)
        self.assertIn('Unbegrenzt wiederholbar', html)
        self.assertIn('Sammelt bei Schlachten in Mittelerde Marken des Heldentums.', html)
        self.assertIn('href="/de/fraktion/7006595D/"', html)

    def test_mission_page_shows_encounter_facts_and_loot(self):
        page = self.seite('70057EBE', 'q')
        self.assertTrue(page['mission'])
        html = self.render('/de/aufgabe/70057EBE/')
        self.assertIn('id="mission"', html)
        self.assertIn('20–160', html)
        self.assertIn('Für Erkundungen', html)
        self.assertIn('In den Hallen von Thikil-gundu', html)
        # A mission with its own loot table links the item when it has a page.
        quests = assignment(WEB / 'daten-de.js', 'MQL_QUESTS')
        with_loot = next(row for row in quests if (row.get('mission') or {}).get('loot'))
        html_loot = self.render('/de/aufgabe/%s/' % with_loot['i'])
        loot_name = with_loot['mission']['loot'][0]['name']
        self.assertIn(loot_name, html_loot)
        self.assertIn('id="mission"', html_loot)

    def test_warband_profile_is_on_the_existing_quest_and_deed_pages(self):
        page = self.seite('70030F81', 'q')
        self.assertTrue(page['warband_profile'])
        html = self.render('/de/aufgabe/70030F81/')
        self.assertIn('id="kampfgruppe"', html)
        self.assertIn('Kampfgruppe: Dahámab', html)
        self.assertIn('Kampfgruppenanführer Dahámab', html)
        self.assertIn('Rohan › Ackerland › Die Norhofen', html)
        self.assertIn('Schlachtzug', html)
        self.assertIn('Silbermünze aus der Riddermark', html)
        self.assertIn('href="/de/gegenstand/7002E28D/"', html)
        # A warband quest counted by a deed keeps that existing link.
        with_deed = self.render('/de/aufgabe/7003F2D0/')
        self.assertIn('/de/tat/700408B3/', with_deed)
        deed = self.seite('700408B3', 'd')
        self.assertEqual(len(deed['warband_quests']), 7)
        self.assertTrue(all(row['url'].startswith('/de/aufgabe/') for row in deed['warband_quests']))

    def test_faction_page_keeps_ladder_sources_and_adds_bonus(self):
        page = self.seite('7000A88C', 'f')
        self.assertEqual(page['modifier']['tiers'][1]['text'], 'Stufe 6: +17,5 %')
        html = self.render('/de/fraktion/7000A88C/')
        self.assertIn('id="rufbonus"', html)
        self.assertIn('Rufbonus', html)
        self.assertIn('Sonderstellung: Menschen von Bree', html)
        self.assertIn('Stufe 6: +17,5 %', html)
        self.assertIn('VIP-exklusiv', html)
        self.assertIn('Wodurch du Ruf bekommst', html)

    def test_instance_page_shows_encounter_quests(self):
        page = json.loads((PHPDATA / 'de' / 'instance-details.json').read_text(encoding='utf-8'))[
            'instances']['7002148C']
        self.assertIn('weekly_instances', page['encounter'])
        html = self.render('/de/instanz/7002148C/')
        self.assertIn('Wöchentliche Instanz', html)
        self.assertIn('Wöchentliche Instanz: &quot;Feste Elendil&quot;', html)
        self.assertIn('Zufällige Aufgaben', html)
        html_epic = self.render('/de/instanz/700360CB/')
        self.assertIn('Epische Aufgabe', html_epic)
        self.assertIn('Buch 13, Kapitel 9: Die Glitzernden Grotten', html_epic)

    def test_english_and_french_pages_use_their_own_labels(self):
        en = self.render('/en/quest/70065919/')
        self.assertIn('Task board', en)
        self.assertIn('Turn in', en)
        self.assertIn('Repeatable without limit', en)
        fr = self.render('/fr/quete/70065919/')
        self.assertIn('Tableau des tâches', fr)
        self.assertIn('À remettre', fr)
        self.assertIn('Répétable sans limite', fr)
        en_mission = self.render('/en/quest/70057EBE/')
        self.assertIn('Eligible for delvings', en_mission)
        fr_faction = self.render('/fr/faction/7000A88C/')
        self.assertIn('Bonus de réputation', fr_faction)
        self.assertIn('Palier 6 : +17,5 %', fr_faction)
        en_faction = self.render('/en/faction/7000A88C/')
        self.assertIn('Tier 6: +17.5%', en_faction)
        self.assertIn('VIP exclusive', en_faction)
        fr_instance = self.render('/fr/instance/7002148C/')
        self.assertIn('Instance hebdomadaire', fr_instance)


if __name__ == '__main__':
    unittest.main()
