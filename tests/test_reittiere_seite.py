"""Mount list and detail pages render from the prepared models.

The list is a server-filtered application page, the detail a catalogue page.
This test builds the two shards a mount needs, runs the front controller in PHP
and holds the visible decisions: hidden mounts stay out by default, the other
rider size is named, and the source and collection stand on the page.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from mount_viewmodel import mount_index, mount_view  # noqa: E402

VISIBLE = '7001B4B0'
HIDDEN = '7001B4B1'


def mount(ident, name, variants, *, hidden=False, store=False, sets=None):
    return {
        'id': ident,
        'name': dict.fromkeys(('de', 'en', 'fr'), name),
        'description': {'de': None, 'en': None, 'fr': None},
        'source': {'de': 'Erhältlich bei Éogar auf dem Hengstacker-Hof.',
                   'en': 'Available from Éogar at Hengstacer Farm.',
                   'fr': 'Disponible chez Eogar à la ferme d’Anstacier.'},
        'hidden': hidden, 'store': store, 'icon': 1091564742,
        'variants': variants, 'sets': sets or [],
    }


@unittest.skipUnless(shutil.which('php'), 'PHP required')
class MountPageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='llb-reittier-seite-'))
        subprocess.run(['python3', 'tools/build_php_labels.py',
                        '--ziel', str(cls.tmp / 'labels.json')],
                       cwd=ROOT, check=True, capture_output=True)
        cls.reittiere = {
            VISIBLE: mount(VISIBLE, 'Rotbrauner', [
                {'id': VISIBLE, 'name': dict.fromkeys(('de', 'en', 'fr'), 'Rotbrauner'),
                 'size': 'horse', 'icon': 1091564742},
                {'id': '7001B4B2', 'name': dict.fromkeys(('de', 'en', 'fr'), 'Rotbraunes Pony'),
                 'size': 'pony', 'icon': 1091564742},
            ], sets=[{'id': '70000010',
                      'name': dict.fromkeys(('de', 'en', 'fr'), 'Fest der Pferde'),
                      'tab': 'mounts',
                      'titles': [{'de': 'Freund der Pferde', 'en': 'Friend of Horses',
                                  'fr': 'Ami des chevaux'}]}]),
            HIDDEN: mount(HIDDEN, 'Verborgenes Ross', [
                {'id': HIDDEN, 'name': dict.fromkeys(('de', 'en', 'fr'), 'Verborgenes Ross'),
                 'size': 'horse', 'icon': 1091564742},
            ], hidden=True, store=True),
        }
        for lang in ('de', 'en', 'fr'):
            index = mount_index(lang, cls.reittiere)
            (cls.tmp / lang).mkdir(parents=True)
            (cls.tmp / lang / 'mounts-index.json').write_text(
                json.dumps(index, ensure_ascii=False), encoding='utf-8')
            folder = cls.tmp / lang / 'page-mount'
            folder.mkdir(parents=True)
            entities = {ident: mount_view(lang, entry) for ident, entry in cls.reittiere.items()}
            shards = {}
            for ident, page in entities.items():
                shards.setdefault(hashlib.md5(ident.encode()).hexdigest()[:2], {})[ident] = page
            for shard, rows in shards.items():
                (folder / (shard + '.json')).write_text(
                    json.dumps({'entities': rows}, ensure_ascii=False), encoding='utf-8')
            # The router checks the raw catalogue shard before it renders.
            raw = cls.tmp / lang / 'mount'
            raw.mkdir(parents=True)
            for shard, rows in shards.items():
                (raw / (shard + '.json')).write_text(
                    json.dumps({'entities': {ident: {'id': ident,
                                                     'name': page['name']}
                                             for ident, page in rows.items()}},
                               ensure_ascii=False), encoding='utf-8')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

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
        result = subprocess.run(['php', '-d', 'opcache.enable_cli=0', '-r', script],
                                cwd=ROOT, capture_output=True, text=True, env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('Interner Fehler', result.stdout)
        self.assertNotIn('Frodo sucht den Weg', result.stdout)
        return result.stdout

    def test_the_list_names_the_alternative_and_hides_hidden_mounts(self):
        html = self.render('/de/reittier/')
        self.assertIn('Rotbrauner', html)
        self.assertNotIn('Verborgenes Ross', html)
        self.assertIn('Auch als: Rotbraunes Pony', html)
        self.assertIn('data-filter-total="1"', html)
        self.assertIn('"id":"art"', html)
        # The list picture fills the shared 64/54 tile like every item row.
        # The bare `symbol` class would shrink it to 22 px.
        self.assertIn('mql-row-icon mql-row-icon-item"><img src="/bild/items/', html)
        self.assertNotIn('class="symbol" src="/bild/items/', html)

    def test_hidden_mounts_come_back_with_the_switch(self):
        html = self.render('/de/reittier/?anzeige%5B%5D=hidden')
        self.assertIn('data-filter-total="2"', html)
        self.assertIn('Verborgenes Ross', html)

    def test_the_pony_name_finds_the_mount(self):
        html = self.render('/de/reittier/?q=Rotbraunes%20Pony')
        self.assertIn('data-filter-total="1"', html)
        self.assertIn('Rotbrauner', html)

    def test_the_detail_page_names_source_and_collection_title(self):
        html = self.render('/de/reittier/%s/' % VISIBLE)
        self.assertIn('<h1>Rotbrauner</h1>', html)
        self.assertIn('Rotbraunes Pony', html)
        self.assertIn('Hengstacker-Hof', html)
        self.assertIn('Fest der Pferde', html)
        self.assertIn('Freund der Pferde', html)
        self.assertIn('Alle Reittiere', html)

    def test_the_languages_have_their_own_addresses(self):
        self.assertEqual(self.render('/en/mount/%s/' % VISIBLE).count('<h1>'), 1)
        self.assertEqual(self.render('/fr/monture/%s/' % VISIBLE).count('<h1>'), 1)


if __name__ == '__main__':
    unittest.main()
