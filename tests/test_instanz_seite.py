"""The instance page names the sets its chests yield, folded against spoilers.

The chest block comes from `daten/beute-truhen.json` through the page model
(`chest_sets`). This test renders the real template with a small synthetic page
so the block, its class rows and its spoiler fold stay in place without a full
build.
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTANZ = '7002C452'


def seite(chests, siblings=None):
    """A complete page model: the template reads every key directly."""
    return {'entities': None, 'instances': {INSTANZ: {
        'id': INSTANZ, 'name': 'Muckel: Moria',
        'description': 'In den Tiefen von Moria tobt ein uralter Kampf.',
        'description_seo': 'Muckel: Moria',
        'facts': [{'label': 'Spieler', 'value': '6'},
                  {'label': 'Dauer', 'value': '30 Min.', 'raster': True}],
        'cluster': 'Moria', 'siblings_label': 'Weitere Instanzen dieser Gruppe',
        'siblings': siblings or [], 'tasks': [], 'map': '', 'map_size': [],
        'enemies': [], 'enemy_groups': [], 'bosses': [],
        'enemy_count': 0, 'species_count': 0, 'quest_rewards': [],
        'chest_loot': [], 'chest_sets': chests,
    }}}


class InstanzSeiteTest(unittest.TestCase):
    """One class with one set per chest, one chest per series."""

    @classmethod
    def setUpClass(cls):
        if not shutil.which('php'):
            raise unittest.SkipTest('PHP required')
        cls.tmp = Path(tempfile.mkdtemp(prefix='llb-instanz-seite-'))
        subprocess.run(['python3', 'tools/build_php_labels.py',
                        '--ziel', str(cls.tmp / 'labels.json')],
                       cwd=ROOT, check=True, capture_output=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def schreibe(self, chests, siblings=None):
        for lang in ('de', 'en', 'fr'):
            ordner = self.tmp / lang
            ordner.mkdir(parents=True, exist_ok=True)
            (ordner / 'instance-details.json').write_text(
                json.dumps(seite(chests, siblings), ensure_ascii=False), encoding='utf-8')

    def render(self, url):
        env = dict(os.environ)
        env['LLB_ROOT'] = str(ROOT)
        env['LLB_DATA'] = str(self.tmp)
        env['LLB_WEB'] = str(ROOT / 'web')
        env['LLB_VENDOR'] = str(ROOT / 'vendor')
        env['LLB_CACHE'] = str(self.tmp / 'twig')
        script = ('require getenv("LLB_VENDOR")."/autoload.php";'
                  '$_SERVER["REQUEST_URI"]=' + json.dumps(url) + ';'
                  '$_GET=[];parse_str((string)parse_url($_SERVER["REQUEST_URI"],PHP_URL_QUERY),$_GET);'
                  'require ' + json.dumps(str(ROOT / 'php/public/index.php')) + ';')
        ergebnis = subprocess.run(['php', '-d', 'opcache.enable_cli=0', '-r', script],
                                  cwd=ROOT, capture_output=True, text=True, env=env)
        self.assertEqual(ergebnis.returncode, 0, ergebnis.stderr)
        self.assertNotIn('Interner Fehler', ergebnis.stdout)
        return ergebnis.stdout

    def test_chest_sets_are_named_per_class(self):
        self.schreibe([{
            'name': 'Schatz der Spinnenkönigin', 'tier': 'Stufe 3–5', 'anzahl': 3,
            'klassen': [
                {'label': 'Jäger', 'chance': 'je 5,6 %', 'sets': [
                    {'name': 'Jäger-Gewand des toten Herzens', 'pieces': 6,
                     'url': '/de/set/7005646E/'},
                    {'name': 'Jäger-Gewand der bösartigen Dornen', 'pieces': 6,
                     'url': '/de/set/7005646F/'},
                ]},
                {'label': 'Wächter', 'chance': 'je 5,6 %', 'sets': [
                    {'name': 'Rüstung der grimmigen Entschlossenheit', 'pieces': 6,
                     'url': '/de/set/70056470/'},
                ]},
            ],
        }])
        html = self.render('/de/instanz/%s/' % INSTANZ)
        self.assertIn('Sets aus den Truhen', html)
        self.assertIn('Schatz der Spinnenkönigin', html)
        self.assertIn('Stufe 3–5', html)
        self.assertIn('Jäger', html)
        self.assertIn('je 5,6 %', html)
        self.assertIn('href="/de/set/7005646E/">Jäger-Gewand des toten Herzens</a>', html)
        # Chest contents are spoilers: closed fold, out of the snippet.
        self.assertIn('<details class="instanz-truhe" data-nosnippet>', html)

    def test_without_chest_sets_no_block(self):
        self.schreibe([])
        html = self.render('/de/instanz/%s/' % INSTANZ)
        self.assertNotIn('Sets aus den Truhen', html)

    def test_sibling_group_and_duration_are_rendered(self):
        self.schreibe([], [{'id': '7002C453', 'name': 'Annúminas',
                            'url': '/de/instanz/7002C453/'}])
        html = self.render('/de/instanz/%s/' % INSTANZ)
        self.assertIn('Weitere Instanzen dieser Gruppe · 1', html)
        self.assertIn('href="/de/instanz/7002C453/"', html)
        self.assertIn('<strong class="mql-row-name">Annúminas</strong>', html)
        self.assertIn('30 Min.', html)

    def test_no_sibling_group_without_siblings(self):
        self.schreibe([])
        html = self.render('/de/instanz/%s/' % INSTANZ)
        self.assertNotIn('Weitere Instanzen dieser Gruppe', html)

    def test_encounter_facts_render_as_linked_quests(self):
        for lang in ('de', 'en', 'fr'):
            ordner = self.tmp / lang
            ordner.mkdir(parents=True, exist_ok=True)
            page = seite([])
            page['instances'][INSTANZ]['encounter'] = {
                'epic_quest': {'name': 'Kapitel', 'text': 'Kapitel',
                               'url': '/de/aufgabe/70000001/'},
                'weekly_instances': [{'name': 'Wöchentliche Instanz',
                                      'text': 'Wöchentliche Instanz',
                                      'url': '/de/aufgabe/70000002/'}],
                'random_quests': [{'name': 'Zufällige Aufgabe',
                                   'text': 'Zufällige Aufgabe',
                                   'url': '/de/aufgabe/70000003/'}],
            }
            (ordner / 'instance-details.json').write_text(
                json.dumps(page, ensure_ascii=False), encoding='utf-8')
        html = self.render('/de/instanz/%s/' % INSTANZ)
        self.assertIn('Epische Aufgabe', html)
        self.assertIn('Wöchentliche Instanz', html)
        self.assertIn('Zufällige Aufgaben', html)
        self.assertIn('href="/de/aufgabe/70000002/"', html)
        self.assertIn('href="/de/aufgabe/70000003/"', html)


if __name__ == '__main__':
    unittest.main()
