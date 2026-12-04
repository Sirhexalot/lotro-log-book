"""The hidden chat trial: guard rails, not model behaviour.

The page must stay out of navigation, sitemap and search engines, and the
limits have to hold before any money is spent. The model call itself needs a
key and is checked live, not here.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEITE = ROOT / 'web' / 'chattest'
PHP = ['php', '-r']


def php(code: str) -> str:
    fertig = subprocess.run(PHP + [code], cwd=ROOT, capture_output=True, text=True, timeout=60)
    if fertig.returncode != 0:
        raise AssertionError(fertig.stderr or fertig.stdout)
    return fertig.stdout


@unittest.skipUnless((ROOT / 'vendor' / 'autoload.php').is_file(), 'vendor fehlt')
class ChatProbeTest(unittest.TestCase):
    def test_config_ignores_comments_and_missing_file(self):
        with tempfile.TemporaryDirectory() as ordner:
            datei = Path(ordner) / 'llb-chat.env'
            datei.write_text('# Kommentar\nCHAT_MODELL=test/modell\n\nCHAT_MAX_FRAGEN_TAG = 7 \n',
                             encoding='utf-8')
            werte = json.loads(php(
                "require 'vendor/autoload.php'; echo json_encode("
                "Llb\\ChatProbe::konfiguration('%s'));" % datei))
            self.assertEqual(werte['CHAT_MODELL'], 'test/modell')
            self.assertEqual(werte['CHAT_MAX_FRAGEN_TAG'], '7')
            leer = json.loads(php(
                "require 'vendor/autoload.php'; echo json_encode("
                "Llb\\ChatProbe::konfiguration('%s'));" % (Path(ordner) / 'fehlt.env')))
            self.assertEqual(leer, [])  # leeres PHP-Array wird zu []

    def test_minute_and_day_limits_hold(self):
        with tempfile.TemporaryDirectory() as ordner:
            probe = (
                "require 'vendor/autoload.php';"
                "echo json_encode(["
                "Llb\\ChatProbe::kontingentFuer(['CHAT_MAX_FRAGEN_TAG' => '2',"
                "'CHAT_MAX_FRAGEN_MINUTE' => '1'], '1.2.3.4', '%s'),"
                "Llb\\ChatProbe::kontingentFuer(['CHAT_MAX_FRAGEN_TAG' => '2',"
                "'CHAT_MAX_FRAGEN_MINUTE' => '1'], '1.2.3.4', '%s')]);" % (ordner, ordner))
            werte = json.loads(php(probe))
            self.assertTrue(werte[0]['erlaubt'])
            self.assertFalse(werte[1]['erlaubt'])
            self.assertEqual(werte[1]['grund'], 'minute')

    def test_spielstand_drops_junk_and_clamps_values(self):
        probe = (
            "require 'vendor/autoload.php'; echo json_encode("
            "Llb\\ChatProbe::spielstandSaeubern(["
            "'stufe' => '999', 'klasse' => '<b>Hunter</b>', 'volk' => 'Elf',"
            "'berufe' => [['key' => 'FORESTER', 'stufe' => '9', 'meister' => 1],"
            "['key' => 'böse', 'stufe' => 3], ['key' => 'COOK', 'stufe' => 99]],"
            "'fortschritt' => ['aufgaben' => '12', 'taten' => -4, 'ruf' => 0, 'importiert' => true],"
            "'schmuggel' => 'x', 'roh' => ['alles']], 'de'));")
        stand = json.loads(php(probe))
        self.assertEqual(stand['stufe'], 200)
        self.assertEqual(stand['klasse'], 'Hunter')
        self.assertEqual(stand['berufe'], [
            {'key': 'FORESTER', 'name': 'Förster', 'stufe': 9, 'meister': 1},
            {'key': 'COOK', 'name': 'Koch', 'stufe': 16, 'meister': 0},
        ])
        self.assertEqual(stand['fortschritt'],
                         {'aufgaben': 12, 'taten': 0, 'ruf': 0, 'importiert': True})
        self.assertNotIn('schmuggel', stand)
        self.assertNotIn('roh', stand)

    def test_spielstand_is_none_without_a_character(self):
        for ausdruck in ('[]', "'x'", 'null', "['stufe' => 0, 'klasse' => '', 'volk' => '']"):
            self.assertIsNone(json.loads(php(
                "require 'vendor/autoload.php'; echo json_encode("
                "Llb\\ChatProbe::spielstandSaeubern(%s));" % ausdruck)))

    def test_page_is_not_published_and_asks_for_basic_auth(self):
        seite = (SEITE / 'index.php').read_text(encoding='utf-8')
        basis = (SEITE / 'basis.php').read_text(encoding='utf-8')
        self.assertIn('WWW-Authenticate', basis)
        self.assertIn('noindex', seite)
        self.assertIn('noindex', (SEITE / '.htaccess').read_text(encoding='utf-8'))
        for datei in ('phpdata/sitemaps.json',):
            pfad = Path.home() / '.cache' / 'llb-php' / 'phpdata' / 'sitemaps.json'
            if not pfad.is_file():
                continue
            adressen = [adresse for liste in json.loads(pfad.read_text(encoding='utf-8'))['sections'].values()
                        for adresse in liste]
            self.assertFalse([a for a in adressen if '/chattest' in a], datei)
        shell = (ROOT / 'php/src/Shell.php').read_text(encoding='utf-8')
        self.assertNotIn('chattest', shell)

    def test_the_component_ships_with_its_licence(self):
        for name in ('deep-chat.js', 'deep-chat.LICENSE.txt', 'deep-chat.HERKUNFT.txt'):
            self.assertTrue((SEITE / name).is_file(), name)
        self.assertIn('MIT', (SEITE / 'deep-chat.LICENSE.txt').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
