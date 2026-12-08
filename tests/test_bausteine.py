"""The local component gallery: route, switch and release guard.

The gallery renders the real building blocks at `/de/bausteine/`. It is a
developer page: `Feature::BAUSTEINE` is off, `LLB_BAUSTEINE=1` turns it on in a
local checkout, and a visitor never sees it. The checks here cover the three
things that would go wrong silently: the route answering without the switch,
the page leaving the small set of components, and a release shipping it.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATEN = Path(os.environ.get('LLB_DATA') or Path.home() / '.cache' / 'llb-php' / 'phpdata')
TEMPLATES = ROOT / 'php' / 'templates'
WEB = ROOT / 'web'

QUELLE = '''require 'php/src/Feature.php'; require 'php/src/Catalogue.php'; require 'php/src/Data.php';
require 'php/src/Sprache.php'; require 'php/src/Router.php';
$dir = getenv('LLB_DATA');
$c = new \\Llb\\Catalogue($dir . '/labels.json', 'https://llb.sirhexalot.de');
$r = new \\Llb\\Router($c, new \\Llb\\Data($dir), 'de', getcwd() . '/web');
foreach (json_decode($argv[1], true) as $pfad) {
    $antwort = $r->resolve($pfad, []);
    echo $antwort['status'], ' ', $antwort['app'] ?? '-', "\\n";
}
'''

SEKTIONEN = ['flaechen', 'fakten', 'knoepfe', 'kacheln', 'hinweise', 'tabelle',
             'reiter', 'belohnungen', 'ziele', 'karte', 'ort', 'setkarte',
             'tausch', 'eignung', 'breiten']


@unittest.skipUnless(shutil.which('php'), 'PHP required')
@unittest.skipUnless((DATEN / 'labels.json').is_file(),
                     'phpdata fehlt (tools/build_php_data.py)')
class BausteineTest(unittest.TestCase):
    def aufloesen(self, pfad, bausteine):
        umgebung = dict(os.environ, LLB_DATA=str(DATEN))
        if bausteine:
            umgebung['LLB_BAUSTEINE'] = '1'
        else:
            umgebung.pop('LLB_BAUSTEINE', None)
        ergebnis = subprocess.run(
            ['php', '-r', QUELLE, json.dumps([pfad])], cwd=ROOT, env=umgebung,
            check=True, text=True, capture_output=True)
        return ergebnis.stdout.strip()

    def test_route_exists_only_with_the_switch(self):
        self.assertEqual(self.aufloesen('/de/bausteine/', False), '404 -')
        self.assertEqual(self.aufloesen('/de/bausteine/', True), '200 bausteine')

    def test_switch_is_off_for_a_release(self):
        quelle = (ROOT / 'php' / 'src' / 'Feature.php').read_text(encoding='utf-8')
        self.assertRegex(quelle, r'BAUSTEINE\s*=\s*false;')
        self.assertIn('function bausteine', quelle)

    def test_page_uses_the_real_components(self):
        seite = (TEMPLATES / 'app' / 'bausteine.twig').read_text(encoding='utf-8')
        for baustein in ('flaeche', 'fakten', 'karte', 'ort', 'reiter',
                         'belohnungen', 'ziele', 'setkarte', 'tausch-angebote'):
            self.assertIn("components/%s.twig' as" % baustein, seite)
        for kennung in SEKTIONEN:
            self.assertIn('id="%s"' % kennung, seite)
        # The embedded width view must not embed itself again.
        self.assertIn('{% if not bausteine_nur %}', seite)
        self.assertIn('canonical_url }}?nur=1', seite)
        self.assertIn('/bausteine.css', seite)
        self.assertTrue((WEB / 'bausteine.css').is_file())

    def test_pilot_route_follows_the_switch(self):
        self.assertEqual(self.aufloesen('/de/bausteine/tailwind/', False), '404 -')
        self.assertEqual(self.aufloesen('/de/bausteine/tailwind/', True),
                         '200 bausteine-tailwind')

    def test_pilot_page_and_build(self):
        seite = (TEMPLATES / 'app' / 'bausteine-tailwind.twig').read_text(encoding='utf-8')
        self.assertIn('/bausteine-tailwind.css', seite)
        self.assertIn('Tailwind', seite)
        self.assertIn('text-titel', seite)
        quelle = (WEB / 'tailwind-pilot.css').read_text(encoding='utf-8')
        self.assertIn('@import "tailwindcss/theme"', quelle)
        self.assertNotIn('@import "tailwindcss"', quelle, 'Preflight würde den Kopf zurücksetzen')
        self.assertIn('@utility text-titel', quelle, 'Textgrößen lesen die Tokens')
        werkzeug = (ROOT / 'tools' / 'bausteine_tailwind.py').read_text(encoding='utf-8')
        self.assertIn('bausteine-tailwind.css', werkzeug)
        self.assertIn('web/bausteine-tailwind.css', (ROOT / '.gitignore').read_text(encoding='utf-8'))

    def test_page_is_not_in_the_public_tables(self):
        # Menu and sitemaps come from these tables; the gallery must stay out.
        katalog = (ROOT / 'php' / 'src' / 'Catalogue.php').read_text(encoding='utf-8')
        self.assertNotIn("'bausteine'", katalog)
        sitemap = (ROOT / 'tools' / 'build_php_data.py').read_text(encoding='utf-8')
        self.assertNotIn('bausteine', sitemap)


class AufnahmeTest(unittest.TestCase):
    def test_noindex_and_local_only_marking(self):
        seite = (TEMPLATES / 'app' / 'bausteine.twig').read_text(encoding='utf-8')
        self.assertIn('Nur lokal', seite)
        page = (ROOT / 'php' / 'src' / 'Page.php').read_text(encoding='utf-8')
        self.assertIn("'noindex' => $istBausteine", page)
        self.assertIn("$istBausteine && !Feature::bausteine()", page)


if __name__ == '__main__':
    unittest.main()