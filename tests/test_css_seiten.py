"""Each page loads the stylesheets its own markup needs — and no more."""
import re
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHELL = (ROOT / 'php' / 'src' / 'Shell.php').read_text(encoding='utf-8')
SEITE = (ROOT / 'php' / 'src' / 'Page.php').read_text(encoding='utf-8')
LISTEN = ('Barter', 'Bosses', 'Factions', 'Givers', 'Instances', 'Landmarks',
          'Sets', 'Titles', 'Vendors', 'Vorkommen')
# The nine files a list page cannot use: it renders no surface, facts grid,
# note, button, map, place picker, tab bar or finder form.
OHNE_LISTE = ('flaeche.css', 'fakten.css', 'hinweis.css', 'knopf.css',
              'karte.css', 'ort.css', 'reiter.css', 'aufgabenfinder.css',
              'instanzen.css')


def styles_dateien(profil: str) -> list[str]:
    """Read the file list of one profile out of Shell::styles()."""
    start = SHELL.index('public function styles(')
    ende = SHELL.index('public function', start + 10)
    rumpf = SHELL[start:ende]
    dateien = re.findall(r"'([\w-]+\.css)'", rumpf.split('array_diff')[0])
    if profil == 'liste':
        abzug = re.search(r'array_diff\(\$dateien, \[(.*?)\]\)', rumpf, re.S)
        assert abzug, 'styles() kennt kein Profil liste'
        entfernt = re.findall(r"'([\w-]+\.css)'", abzug.group(1))
        dateien = [d for d in dateien if d not in entfernt]
    return dateien


class StylesTest(unittest.TestCase):
    def test_full_set_and_list_profile(self):
        voll = styles_dateien('seite')
        liste = styles_dateien('liste')
        self.assertEqual(len(voll), 21)
        self.assertEqual(len(liste), 12)
        self.assertTrue(set(liste) <= set(voll))
        self.assertEqual(sorted(set(voll) - set(liste)), sorted(OHNE_LISTE))
        for datei in voll:
            self.assertTrue((ROOT / 'web' / datei).is_file(), f'fehlt: {datei}')

    def test_default_stays_the_full_set(self):
        self.assertIn("public function styles(string $profil = 'seite')", SHELL)

    def test_entity_detail_pages_keep_the_full_set(self):
        self.assertIn("'styles' => $this->shell->styles(),\n", SEITE)
        start = SEITE.index('public function renderList(')
        ende = SEITE.index("'styles' =>", start)
        self.assertIn("$this->shell->styles('liste')", SEITE[ende:ende + 60])

    def test_every_list_profile_is_requested(self):
        for name in LISTEN:
            quelle = (ROOT / 'php' / 'src' / f'{name}.php').read_text(encoding='utf-8')
            self.assertIn('function context(', quelle, name)
            # Two shapes: a class that only ever renders a list names the
            # profile in its context; a class with list and detail takes a
            # parameter and the list call passes 'liste'.
            direkt = "styles('liste')" in quelle
            uebergeben = "styles($stil)" in quelle and "'liste'" in quelle
            self.assertTrue(direkt or uebergeben,
                            f'{name}: context gibt kein Listenprofil weiter')

    def test_lists_that_share_a_detail_take_a_parameter(self):
        for name in LISTEN:
            quelle = (ROOT / 'php' / 'src' / f'{name}.php').read_text(encoding='utf-8')
            if "styles('liste')" in quelle:
                continue
            self.assertIn("string $stil = 'seite'", quelle,
                          f'{name}: $stil fehlt in der Signatur')
            self.assertRegex(
                quelle, r"context\([^;]*'liste'",
                f'{name}: der Listenaufruf übergibt kein Profil')

    def test_foundation_belongs_to_the_shell(self):
        gemeinsam = (ROOT / 'web' / 'gemeinsam.css').read_text(encoding='utf-8')
        self.assertIn('html, body { background: var(--grund); color: var(--text); }',
                      gemeinsam)
        gegenstaende = (ROOT / 'web' / 'gegenstaende.css').read_text(encoding='utf-8')
        self.assertNotIn('background: var(--grund)', gegenstaende,
                         'die Grundfläche gehört zu gemeinsam.css')


class PrueferTest(unittest.TestCase):
    """The check itself: a class defined only in an unlinked file is a finding."""

    @classmethod
    def setUpClass(cls):
        klassen = {
            '/a.css': 'a { color: red; }\n.nur-a { color: red; }\n',
            '/b.css': 'b { color: blue; }\n.nur-b { color: blue; }\n',
        }
        seiten = {
            '/de/': '<link rel="stylesheet" href="/a.css">'
                    '<div class="nur-a">gut</div><div class="js-haken">ok</div>',
            '/de/kaputt/': '<link rel="stylesheet" href="/a.css">'
                           '<div class="nur-b">fehlt</div>',
        }

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                pfad = self.path.split('?')[0]
                if pfad in klassen:
                    rumpf = klassen[pfad].encode()
                elif pfad in seiten:
                    rumpf = seiten[pfad].encode()
                else:
                    self.send_response(404)
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.end_headers()
                self.wfile.write(rumpf)

            def log_message(self, *args):
                pass

        cls.server = HTTPServer(('127.0.0.1', 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.basis = f'http://127.0.0.1:{cls.server.server_port}'

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def importiere(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            'pruefe_css_seiten', ROOT / 'tools' / 'pruefe_css_seiten.py')
        modul = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modul)
        return modul

    def test_findet_fehlende_datei(self):
        modul = self.importiere()
        # Die Seiten kommen aus dem Testserver, die Klassenzuordnung wird
        # ersetzt: der Prüfer liest sie sonst aus web/.
        modul.klassen_je_datei = lambda: {
            'a.css': {'nur-a'}, 'b.css': {'nur-b'}}
        modul.app_pfade = lambda: {'de': ['/de/', '/de/kaputt/']}
        modul.detail_pfade = lambda *argumente, **optionen: []
        self.assertEqual(modul.pruefe(self.basis, 'de', 20), 1)

    def test_saubere_seite_ist_kein_fund(self):
        modul = self.importiere()
        modul.klassen_je_datei = lambda: {'a.css': {'nur-a'}, 'b.css': {'nur-b'}}
        modul.app_pfade = lambda: {'de': ['/de/']}
        modul.detail_pfade = lambda *argumente, **optionen: []
        self.assertEqual(modul.pruefe(self.basis, 'de', 20), 0)


if __name__ == '__main__':
    unittest.main()