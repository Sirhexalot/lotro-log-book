"""Router behaviour on a real data set: one public address per entity.

The lowercase form used to be a separate Apache-side script (`kennung.php`),
because Apache cannot change case and the host does not load `mod_speling`.
The router answers it now, with the same one-hop 301 - including professions,
which no longer have pages of their own.

The test needs prepared data, so it runs only where `tools/build_php_data.py`
has produced some (default `~/.cache/llb-php/phpdata` or `$LLB_DATA`).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATEN = Path(os.environ.get('LLB_DATA') or Path.home() / '.cache' / 'llb-php' / 'phpdata')

QUELLE = '''require 'php/src/Catalogue.php'; require 'php/src/Data.php'; require 'php/src/Sprache.php'; require 'php/src/Router.php';
$dir = getenv('LLB_DATA');
$c = new \\Llb\\Catalogue($dir . '/labels.json', 'https://llb.sirhexalot.de');
$r = new \\Llb\\Router($c, new \\Llb\\Data($dir), 'de', getcwd() . '/web');
$out = [];
foreach (json_decode($argv[1], true) as $pfad) {
    parse_str(parse_url($pfad, PHP_URL_QUERY) ?? '', $query);
    $antwort = $r->resolve(parse_url($pfad, PHP_URL_PATH), $query);
    $out[$pfad] = [$antwort['status'], $antwort['redirect'] ?? null];
    if (($antwort['app'] ?? null) === 'adler-3d') {
        $out[$pfad][] = $antwort['lang'];
        $out[$pfad][] = $antwort['subpath'];
    }
}
echo json_encode($out);
'''


@unittest.skipUnless(shutil.which('php'), 'PHP required')
@unittest.skipUnless((DATEN / 'labels.json').is_file(),
                     'phpdata fehlt (tools/build_php_data.py)')
class RouterTest(unittest.TestCase):
    def aufloesen(self, pfade):
        umgebung = dict(os.environ, LLB_DATA=str(DATEN))
        ergebnis = subprocess.run(
            ['php', '-r', QUELLE, json.dumps(pfade)], cwd=ROOT, env=umgebung,
            check=True, text=True, capture_output=True)
        return json.loads(ergebnis.stdout)

    def test_lowercase_ids_lead_to_the_stored_address(self):
        antworten = self.aufloesen(['/de/aufgabe/700005c0/', '/de/gegenstand/7004358a/'])
        self.assertEqual(antworten['/de/aufgabe/700005c0/'],
                         [301, '/de/aufgabe/700005C0/'])
        self.assertEqual(antworten['/de/gegenstand/7004358a/'],
                         [301, '/de/gegenstand/7004358A/'])

    def test_lowercase_professions_keep_their_redirect(self):
        # The key is uppercase in the data; the page itself is gone.
        for pfad, ziel in (('/de/beruf/cook/', '/de/handwerk/rezepte/?beruf=COOK'),
                           ('/de/beruf/COOK/', '/de/handwerk/rezepte/?beruf=COOK')):
            self.assertEqual(self.aufloesen([pfad])[pfad], [301, ziel])

    def test_one_public_address_per_entity(self):
        antworten = self.aufloesen(['/de/aufgabe/700005C0.html',
                                    '/de/aufgabe/700005C0',
                                    '/de/aufgabe/700005C0/'])
        self.assertEqual(antworten['/de/aufgabe/700005C0.html'],
                         [301, '/de/aufgabe/700005C0/'])
        self.assertEqual(antworten['/de/aufgabe/700005C0'],
                         [301, '/de/aufgabe/700005C0/'])
        self.assertEqual(antworten['/de/aufgabe/700005C0/'][0], 200)

    def test_old_item_catalogue_pages_keep_their_number_in_the_item_search(self):
        for base, search in (('/de/gegenstand/', '/de/gegenstandssuche/'),
                             ('/en/item/', '/en/item-search/'),
                             ('/fr/objet/', '/fr/recherche-objets/')):
            redirects = {base: 1, base.rstrip('/'): 1, base + 'index.html': 1,
                         base + 'seite/385/': 385, base + '?page=385': 385}
            answers = self.aufloesen([search, search + '?page=385', *redirects])
            self.assertEqual(answers[search], [200, None])
            self.assertEqual(answers[search + '?page=385'], [200, None])
            for alias, number in redirects.items():
                self.assertEqual(answers[alias], [301, search + (f'?page={number}' if number > 1 else '')])

    def test_removed_profession_list_leads_to_crafting(self):
        self.assertEqual(self.aufloesen(['/de/beruf/'])['/de/beruf/'],
                         [301, '/de/handwerk/rezepte/'])

    def test_quest_and_deed_finder_have_one_route_per_language_and_kind(self):
        pfade = ['/de/finden/', '/de/finden/taten/',
                 '/en/find/', '/en/find/deeds/',
                 '/fr/trouver/', '/fr/trouver/prouesses/']
        antworten = self.aufloesen(pfade)
        for pfad in pfade:
            self.assertEqual(antworten[pfad][0], 200, pfad)

    def test_eagle_feature_routes_are_localized_and_canonical(self):
        routes = ['/de/adler/', '/en/eagle/', '/fr/eagle/']
        answers = self.aufloesen(routes + [route.rstrip('/') for route in routes])
        for route in routes:
            self.assertEqual(answers[route][0], 200, route)
            self.assertEqual(answers[route.rstrip('/')],
                             [301, route])

    def test_adler_3d_routes_keep_localized_slugs_and_query_in_place(self):
        paths = [
            '/de/adler/3d/',
            '/en/eagle/3d/eriador/bree-land/bree/?npc=70000123&block=12&npcRegion=eriador',
            '/fr/eagle/3d/rhovanion/',
            '/de/adler/',
        ]
        answers = self.aufloesen(paths)
        self.assertEqual(answers[paths[0]], [200, None, 'de', ''])
        self.assertEqual(answers[paths[1]], [200, None, 'en', 'eriador/bree-land/bree'])
        self.assertEqual(answers[paths[2]], [200, None, 'fr', 'rhovanion'])
        # The existing localized information page is still its normal app route.
        self.assertEqual(answers[paths[3]], [200, None])

    def test_adler_3d_does_not_accept_unsafe_or_unknown_language_paths(self):
        paths = [
            '/de/adler/3d/../secret/',
            '/de/adler/3d/%2e%2e/secret/',
            '/es/eagle/3d/eriador/',
        ]
        answers = self.aufloesen(paths)
        for path in paths:
            self.assertEqual(answers[path][0], 404, path)

    def test_former_quest_finder_addresses_redirect_permanently(self):
        # One hop, no chain, query string kept: old links keep their filters.
        # The form without the trailing slash lands on the new page directly.
        paare = [('/de/aufgabenfinder/', '/de/finden/'), ('/de/aufgabenfinder', '/de/finden/'),
                 ('/en/quest-finder/', '/en/find/'), ('/en/quest-finder', '/en/find/'),
                 ('/fr/recherche-quetes/', '/fr/trouver/'), ('/fr/recherche-quetes', '/fr/trouver/')]
        antworten = self.aufloesen([alt for alt, _ in paare])
        for alt, neu in paare:
            self.assertEqual(antworten[alt], [301, neu], alt)
        mit_filter = self.aufloesen(['/de/aufgabenfinder/?q=ring',
                                     '/de/aufgabenfinder?q=ring'])
        self.assertEqual(mit_filter['/de/aufgabenfinder/?q=ring'], [301, '/de/finden/?q=ring'])
        self.assertEqual(mit_filter['/de/aufgabenfinder?q=ring'], [301, '/de/finden/?q=ring'])

    def test_application_address_without_the_trailing_slash_gets_one_301(self):
        # Multi-segment application pages used to fall through to the id
        # pattern and answer 404; they now redirect to the canonical form.
        paare = [('/de/finden/taten', '/de/finden/taten/'),
                 ('/de/karte/taten', '/de/karte/taten/'),
                 ('/de/handwerk/rezepte', '/de/handwerk/rezepte/')]
        antworten = self.aufloesen([pfad for pfad, _ in paare])
        for pfad, ziel in paare:
            self.assertEqual(antworten[pfad], [301, ziel], pfad)

    def test_readable_map_state_paths_serve_the_existing_map_application(self):
        paths = ['/de/karte/Cardolan/', '/en/map/Cardolan/', '/fr/carte/Cardolan/']
        answers = self.aufloesen(paths)
        for path in paths:
            self.assertEqual(answers[path][0], 200, path)

    def test_unknown_readable_map_paths_remain_real_404s(self):
        paths = ['/de/karte/not-a-map/', '/en/map/not-a-map/', '/fr/carte/not-a-map/']
        answers = self.aufloesen(paths)
        for path in paths:
            self.assertEqual(answers[path], [404, None], path)

    def test_duplicate_and_unicode_map_slugs_are_validated(self):
        paths = [
            '/de/karte/helms-klamm-268450268/',
            '/de/karte/helms-klamm-268450269/',
            '/fr/carte/Trou%C3%A9e-des-Trolls/',
        ]
        answers = self.aufloesen(paths)
        for path in paths:
            self.assertEqual(answers[path][0], 200, path)
        self.assertEqual(self.aufloesen(['/de/karte/helms-klamm/'])
                         ['/de/karte/helms-klamm/'], [404, None])

    def test_class_race_browser_has_one_route_per_language(self):
        pfade = ['/de/klassen/', '/en/classes/', '/fr/classes/']
        antworten = self.aufloesen(pfade)
        for pfad in pfade:
            self.assertEqual(antworten[pfad][0], 200, pfad)

    def test_instance_details_have_canonical_routes_in_every_language(self):
        paths = ['/de/instanz/700331AB/', '/en/instance/700331AB/', '/fr/instance/700331AB/']
        answers = self.aufloesen(paths + [
            '/de/instanz/700331ab/', '/de/instanz/700331AB.html',
            '/en/instance/700331AB'])
        for path in paths:
            self.assertEqual(answers[path][0], 200, path)
        self.assertEqual(answers['/de/instanz/700331ab/'],
                         [301, '/de/instanz/700331AB/'])
        self.assertEqual(answers['/de/instanz/700331AB.html'],
                         [301, '/de/instanz/700331AB/'])
        self.assertEqual(answers['/en/instance/700331AB'],
                         [301, '/en/instance/700331AB/'])

    def test_replaced_deed_ids_redirect_to_the_current_page(self):
        datei = DATEN / 'de' / 'deed-redirects.json'
        if not datei.is_file():
            self.skipTest('no deed redirects in this data set')
        redirects = json.loads(datei.read_text(encoding='utf-8')).get('redirects') or {}
        if not redirects:
            self.skipTest('no duplicate deeds in this data set')
        alt, neu = next(iter(redirects.items()))
        ziel = '/de/tat/%s/' % neu
        antworten = self.aufloesen(['/de/tat/%s/' % alt,
                                    '/de/tat/%s' % alt,
                                    '/de/tat/%s.html' % alt,
                                    ziel])
        self.assertEqual(antworten['/de/tat/%s/' % alt], [301, ziel])
        self.assertEqual(antworten['/de/tat/%s' % alt], [301, ziel])
        self.assertEqual(antworten['/de/tat/%s.html' % alt], [301, ziel])
        self.assertEqual(antworten[ziel][0], 200)

    def test_unknown_paths_stay_404(self):
        antworten = self.aufloesen(['/de/gibtsnicht/', '/de/aufgabe/70000000/'])
        self.assertEqual(antworten['/de/gibtsnicht/'][0], 404)
        self.assertEqual(antworten['/de/aufgabe/70000000/'][0], 404)


if __name__ == '__main__':
    unittest.main()
