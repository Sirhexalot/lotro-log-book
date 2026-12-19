"""Adler 3D viewer: coverage list, PHP configuration and place helpers."""
import json
import os
import subprocess
import tempfile
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PHP_DATA = Path(os.environ.get('LLB_DATA') or Path.home() / '.cache' / 'llb-php' / 'phpdata')
for pfad in (ROOT, ROOT / 'tools'):
    if str(pfad) not in sys.path:
        sys.path.insert(0, str(pfad))

import adler_abdeckung  # noqa: E402


def php(code: str, env: dict | None = None) -> str:
    umgebung = {k: v for k, v in os.environ.items()
                if k not in ('LLB_ADLER_AKTIV', 'LLB_ADLER_BASIS')}
    umgebung.update(env or {})
    out = subprocess.run(['php', '-r', 'require "vendor/autoload.php"; ' + code],
                         cwd=str(ROOT), env=umgebung, capture_output=True, text=True,
                         check=True)
    return out.stdout


class AbdeckungTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = adler_abdeckung.erzeuge()

    def test_checked_stock_matches_the_required_counts(self):
        counts = self.doc['counts']
        self.assertEqual(counts['regions'], 8)
        self.assertEqual(counts['zones'], 78)
        self.assertEqual(counts['areas_checked'], 630)
        self.assertEqual(counts['areas_event'], 4)
        self.assertEqual(counts['areas_incomplete'], 11)
        self.assertEqual(counts['areas_ambiguous'], 0)
        self.assertEqual(counts['areas_covered'], 615)
        self.assertEqual(len(self.doc['areas']), 615)
        self.assertEqual(counts['maps'], len(self.doc['maps']))
        self.assertEqual(counts['maps'], 200)
        self.assertEqual(counts['maps_by_source'], {
            'adler-map': 59, 'exact-level2': 115, 'unique': 19, 'zone-descendant': 7})
        self.assertEqual(counts['level_maps_checked'], 186)
        self.assertEqual(counts['level_maps_resolved'], 184)
        self.assertEqual(counts['level_maps_unresolved'], 2)
        self.assertEqual(counts['maps_ambiguous'], 1)

    def test_gaps_are_named_not_silently_dropped(self):
        self.assertEqual(len(self.doc['gaps']['event']), 4)
        self.assertTrue(all(k.startswith('area:Festival Grounds:')
                            for k in self.doc['gaps']['event']))
        self.assertEqual(len(self.doc['gaps']['incomplete']), 11)
        self.assertIn('area:Rohan - Eastemnet:Dwergfant', self.doc['gaps']['incomplete'])
        for key in self.doc['gaps']['event'] + self.doc['gaps']['incomplete']:
            self.assertNotIn(key, self.doc['areas'])
        self.assertEqual(self.doc['gaps']['maps_level_unresolved'],
                         ['268450894', '268454617'])
        self.assertIn('268437557', self.doc['gaps']['maps_ambiguous'])
        self.assertEqual(self.doc['gaps']['maps_ambiguous']['268437557'],
                         ["area:Ered Luin:The Keg-race of Thorin's Hall",
                          'area:The Shire:Northcotton Farm',
                          'area:Dunland:The Pristine Glade'])

    def test_covered_areas_are_only_level2_and_carry_region_and_area(self):
        for key, row in self.doc['areas'].items():
            self.assertEqual(row['key'] if 'key' in row else key, key)
            self.assertTrue(row['region'].startswith('region:'))
            self.assertTrue(row['area'].startswith('area:'))
            self.assertRegex(row['map'], r'^\d+$')

    def test_bruchtal_shire_bree_and_representative_rule(self):
        bruchtal = self.doc['areas'].get('area:The Trollshaws:Rivendell Valley')
        self.assertIsNotNone(bruchtal)
        self.assertEqual(bruchtal['region'], 'region:Eriador')
        self.assertEqual(bruchtal['map'], '268437713')
        # Bree stays the exact level-2 areatree map, though its map ID is shared
        # by several Bree-land areas in the Adler export.
        self.assertEqual(self.doc['maps']['268437716']['key'], 'area:Bree-land:Bree')
        self.assertEqual(self.doc['maps']['268437716']['region'], 'region:Eriador')
        self.assertEqual(self.doc['maps']['268437716']['source'], 'exact-level2')
        # The Bruchtal main map resolves deterministically to Rivendell Valley
        # (45 evidenced entries vs. Delossad's 1).
        self.assertEqual(self.doc['maps']['268437713']['key'],
                         'area:The Trollshaws:Rivendell Valley')
        self.assertEqual(self.doc['maps']['268437713']['region'], 'region:Eriador')
        self.assertEqual(self.doc['maps']['268437713']['source'], 'adler-map')
        # The Shire zone map resolves to a covered Shire area: The Hill has the
        # most evidenced entries (145) of the 15 Shire areas on this map.
        self.assertEqual(self.doc['maps']['268437678']['key'], 'area:The Shire:The Hill')
        self.assertEqual(self.doc['maps']['268437678']['region'], 'region:Eriador')
        self.assertTrue(self.doc['maps']['268437678']['key'].startswith('area:The Shire:'))
        # Zone descendants fill a zone map without direct Adler owners.
        self.assertEqual(self.doc['maps']['268450882']['key'], 'area:Central Gondor:Pelargir')
        self.assertEqual(self.doc['maps']['268450882']['source'], 'zone-descendant')
        # The Eriador overview drawing is not a landscape map and stays out.
        self.assertNotIn('268437557', self.doc['maps'])
        # Event maps stay out of the map table.
        self.assertNotIn('268445611', self.doc['maps'])
        self.assertNotIn('268454775', self.doc['maps'])

    def test_every_resolved_map_points_to_a_covered_level2_area(self):
        for map_id, row in self.doc['maps'].items():
            self.assertIn(row['key'], self.doc['areas'], map_id)
            area = self.doc['areas'][row['key']]
            self.assertEqual(row['region'], area['region'], map_id)
            self.assertEqual(row['area'], area['area'], map_id)
            self.assertEqual(row['area'], row['key'], map_id)
            self.assertIn(row['source'], {'exact-level2', 'adler-map', 'zone-descendant', 'unique'})

    def test_generation_is_deterministic(self):
        self.assertEqual(adler_abdeckung.erzeuge(), self.doc)

    def test_generated_files_match_the_source(self):
        self.assertEqual((ROOT / 'web/adler-gebiete.json').read_text(encoding='utf-8'),
                         adler_abdeckung._json_text(self.doc))
        js = (ROOT / 'web/adler-gebiete.js').read_text(encoding='utf-8')
        self.assertEqual(js, adler_abdeckung._js_text(self.doc))
        self.assertIn('window.MQL_ADLER_GEBIETE = ', js)

    def test_adler_page_loads_the_shared_shell_and_surface_styles(self):
        template = (ROOT / 'php/templates/app/adler.twig').read_text(encoding='utf-8')
        for stylesheet in ('gemeinsam.css', 'flaeche.css', 'adler.css'):
            with self.subTest(stylesheet=stylesheet):
                self.assertIn(f'href="/{stylesheet}?v={{{{ asset_stand }}}}"', template)
        # style.css owns the map application grid (`main` columns) and must not
        # squeeze the landing page into a narrow stretched column.
        self.assertNotIn('href="/style.css?', template)
        for script in ('texte-i18n.js', 'sprache.js', 'speicher.js',
                       'menue.js', 'familienmenue.js'):
            with self.subTest(script=script):
                self.assertIn(f'src="/{script}?v={{{{ asset_stand }}}}"', template)
        # The app layout supplies the shared button and logo-tile styles.
        layout = (ROOT / 'php/templates/app/layout.twig').read_text(encoding='utf-8')
        self.assertIn('href="/knopf.css?v={{ asset_stand }}"', layout)

    def test_place_helper_accepts_only_outdoor_resolved_maps(self):
        bree = adler_abdeckung.adler_fuer_ort({'image': '268437716.png'})
        self.assertEqual(bree['area'], 'area:Bree-land:Bree')
        # Interior room picture and event map are not part of the coverage maps.
        self.assertIsNone(adler_abdeckung.adler_fuer_ort({'image': '1879048557.png'}))
        self.assertIsNone(adler_abdeckung.adler_fuer_ort({'image': '268445611.png'}))
        # Bruchtal main map now resolves to Rivendell Valley; Eriador overview stays out.
        self.assertEqual(adler_abdeckung.adler_fuer_ort({'image': '268437713.png'})['area'],
                         'area:The Trollshaws:Rivendell Valley')
        self.assertIsNone(adler_abdeckung.adler_fuer_ort({'image': '268437557.png'}))
        self.assertIsNone(adler_abdeckung.adler_fuer_ort({'image': None, 'map_url': None}))


class PhpAdlerTest(unittest.TestCase):
    def test_front_controller_serves_fixture_loader_at_deep_route_without_redirect(self):
        if not (PHP_DATA / 'labels.json').is_file():
            self.skipTest('phpdata fehlt (tools/build_php_data.py)')
        code_version = 'c' * 64
        url = ('https://llb.sirhexalot.de/adler/preview/code/'
               + code_version + '/')
        routes = [
            ('/de/adler/3d/', 'de', ''),
            ('/en/eagle/3d/eriador/bree-land/bree/'
             '?npc=70000123&block=12&npcRegion=eriador', 'en',
             'eriador/bree-land/bree'),
            ('/fr/eagle/3d/rhovanion/', 'fr', 'rhovanion'),
        ]
        with tempfile.TemporaryDirectory() as temporary:
            fixture_root = Path(temporary)
            code_dir = fixture_root / 'adler' / 'preview' / 'code' / code_version
            code_dir.mkdir(parents=True)
            (code_dir / 'adler-kompakt-eriador.html').write_text(
                '<!doctype html><html lang="de"><head><title>Fixture viewer</title>'
                '</head><body><main id="viewer">fixture application</main></body></html>',
                encoding='utf-8')
            cache = fixture_root / 'twig'
            cache.mkdir()
            script = (
                '$_SERVER["REQUEST_URI"] = $argv[1]; '
                '$_SERVER["HTTP_HOST"] = "llb.sirhexalot.de"; '
                '$_SERVER["HTTP_ACCEPT_LANGUAGE"] = "en"; '
                'parse_str(parse_url($argv[1], PHP_URL_QUERY) ?? "", $_GET); '
                'include "php/public/index.php"; '
                'echo "\\n__CHECK__" . json_encode(['
                '(http_response_code() ?: 200), $_SERVER["REQUEST_URI"], $_GET]);'
            )
            env = dict(os.environ)
            env.update({
                'LLB_ROOT': str(ROOT),
                'LLB_VENDOR': str(ROOT / 'vendor'),
                'LLB_WEB': str(ROOT / 'web'),
                'LLB_DATA': str(PHP_DATA),
                'LLB_CACHE': str(cache),
                'LLB_BASE': 'https://llb.sirhexalot.de',
                'LLB_ADLER_3D_BASIS': url,
                'LLB_ADLER_3D_CODE_ROOT': str(fixture_root),
            })
            for route, lang, suffix in routes:
                with self.subTest(route=route):
                    result = subprocess.run(
                        ['php', '-r', script, route], cwd=ROOT, env=env,
                        check=True, text=True, capture_output=True)
                    html, check = result.stdout.split('\n__CHECK__', 1)
                    status, request_uri, query = json.loads(check)
                    slug = f'/{lang}/{"adler" if lang == "de" else "eagle"}/3d/'
                    if suffix:
                        slug += suffix + '/'
                    self.assertIn('<base href="' + url + '">', html)
                    self.assertIn(f'canonical" href="https://llb.sirhexalot.de{slug}"', html)
                    self.assertIn(f'<html lang="{lang}">', html)
                    self.assertIn('<main id="viewer">fixture application</main>', html)
                    self.assertNotIn('Interner Fehler', html)
                    self.assertEqual(status, 200)
                    self.assertEqual(request_uri, route)
                    if lang == 'en':
                        self.assertEqual(query, {
                            'npc': '70000123', 'block': '12', 'npcRegion': 'eriador'})

    def test_loopback_is_on_and_public_hosts_are_off(self):
        out = php('echo json_encode([Llb\\Adler::aktiv("127.0.0.1:8817"), '
                  'Llb\\Adler::aktiv("localhost"), Llb\\Adler::aktiv("::1"), '
                  'Llb\\Adler::aktiv("llb.sirhexalot.de")]);')
        self.assertEqual(json.loads(out), [True, True, True, False])

    def test_environment_overrides_switch_and_basis(self):
        out = php('echo Llb\\Adler::aktiv("127.0.0.1");', {'LLB_ADLER_AKTIV': '0'})
        self.assertEqual(out.strip(), '')
        out = php('echo Llb\\Adler::link("region:Eriador", "area:Bree-land:Bree", "example.org");',
                  {'LLB_ADLER_AKTIV': '1', 'LLB_ADLER_BASIS': 'http://127.0.0.1:9999/'})
        self.assertEqual(out,
                         'http://127.0.0.1:9999/prototyp/adler-kompakt-eriador.html'
                         '?region=region%3AEriador&area=area%3ABree-land%3ABree')
        out = php('echo json_encode(Llb\\Adler::kontext("llb.sirhexalot.de"));')
        ctx = json.loads(out)
        self.assertFalse(ctx['aktiv'])
        self.assertEqual(ctx['allgemein'], '')
        self.assertEqual(ctx['bruchtal'], '')
        self.assertEqual(ctx['routen'], {'de': '/de/adler/', 'en': '/en/eagle/', 'fr': '/fr/eagle/'})

    def test_configured_viewer_url_is_used_without_hardcoding_a_port(self):
        out = php('echo Llb\\Adler::link("region:Eriador", "area:Bree-land:Bree", "example.org");',
                  {'LLB_ADLER_AKTIV': '1',
                   'LLB_ADLER_VIEWER_URL': 'https://llb.sirhexalot.de/adler/code/r42/'})
        self.assertEqual(out, 'https://llb.sirhexalot.de/adler/code/r42/'
                              '?region=region%3AEriador&area=area%3ABree-land%3ABree')
        out = php('echo json_encode(Llb\\Adler::kontext("llb.sirhexalot.de"));',
                  {'LLB_ADLER_AKTIV': '1',
                   'LLB_ADLER_VIEWER_URL': 'https://llb.sirhexalot.de/adler/code/r42/'})
        context = json.loads(out)
        self.assertEqual(context['basis'], '')
        self.assertEqual(context['viewer'], 'https://llb.sirhexalot.de/adler/code/r42/')

    def test_adler_3d_fixture_is_served_with_base_and_localized_metadata(self):
        code = '''$html = \\Llb\\Adler3d::render(
            'en', 'eriador/bree-land/bree', $argv[1], 'https://llb.sirhexalot.de',
            'https://llb.sirhexalot.de/adler/preview/code/' . str_repeat('a', 64) . '/');
            echo $html === null ? 'NULL' : $html;'''
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            code_dir = root / 'adler' / 'preview' / 'code' / ('a' * 64)
            code_dir.mkdir(parents=True)
            fixture = ('<!doctype html><html lang="de"><head>'
                       '<meta charset="utf-8">'
                       '<meta name="viewport" content="width=device-width, initial-scale=1">'
                       '<link rel="icon" href="./favicon.svg">'
                       '<script type="importmap">{"imports":{"three":"./vendor/three.module.js"}}</script>'
                       '<script type="module" src="./app.js"></script></head>'
                       '<body><main id="viewer">unchanged viewer body</main></body></html>')
            (code_dir / 'adler-kompakt-eriador.html').write_text(fixture, encoding='utf-8')
            result = subprocess.run(
                ['php', '-r', "require 'vendor/autoload.php'; " + code, str(root)],
                cwd=ROOT, check=True, text=True, capture_output=True)
        html = result.stdout
        self.assertIn('<html lang="en">', html)
        base_tag = '<base href="https://llb.sirhexalot.de/adler/preview/code/' + 'a' * 64 + '/">'
        self.assertIn(base_tag, html)
        self.assertLess(html.index(base_tag), html.index('<link rel="icon" href="./favicon.svg">'),
                        'base href must precede URL-bearing tags')
        self.assertLess(html.index(base_tag), html.index('<script type="importmap">'),
                        'base href must precede the import map')
        self.assertGreater(html.index(base_tag), html.index('<meta charset="utf-8">'))
        self.assertGreater(html.index(base_tag), html.index('<meta name="viewport"'))
        self.assertIn('href="./favicon.svg"', html)
        self.assertIn('src="./app.js"', html)
        self.assertIn('<main id="viewer">unchanged viewer body</main>', html)
        self.assertIn('rel="canonical" href="https://llb.sirhexalot.de/en/eagle/3d/eriador/bree-land/bree/"', html)
        for lang, route in (('de', 'adler'), ('en', 'eagle'), ('fr', 'eagle')):
            self.assertIn(f'hreflang="{lang}" href="https://llb.sirhexalot.de/{lang}/{route}/3d/eriador/bree-land/bree/"', html)
        self.assertEqual(html.count('<base '), 1)

    def test_adler_3d_fixture_refuses_untrusted_code_origins(self):
        code = '''echo \\Llb\\Adler3d::render(
            'de', '', $argv[1], 'https://llb.sirhexalot.de',
            'https://example.invalid/adler/preview/code/' . str_repeat('b', 64) . '/') ?? 'NULL';'''
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            code_dir = root / 'adler' / 'preview' / 'code' / ('b' * 64)
            code_dir.mkdir(parents=True)
            (code_dir / 'adler-kompakt-eriador.html').write_text(
                '<html><head></head><body></body></html>', encoding='utf-8')
            result = subprocess.run(
                ['php', '-r', "require 'vendor/autoload.php'; " + code, str(root)],
                cwd=ROOT, check=True, text=True, capture_output=True)
        self.assertEqual(result.stdout, 'NULL')

    def test_encoding_matches_encode_uri_component_and_only_region_area(self):
        out = php('echo Llb\\Adler::encodeURIComponent("area:King\'s Gondor:A & B (x)*!~");')
        self.assertEqual(out, "area%3AKing's%20Gondor%3AA%20%26%20B%20(x)*!~")
        out = php('echo Llb\\Adler::link(" region:Eriador ", "area:The Trollshaws:Rivendell Valley", "127.0.0.1");')
        self.assertEqual(out, 'http://127.0.0.1:8946/prototyp/adler-kompakt-eriador.html'
                              '?region=region%3AEriador&area=area%3AThe%20Trollshaws%3ARivendell%20Valley')
        out = php('echo Llb\\Adler::link(null, "area:Bree-land:Bree", "127.0.0.1");')
        self.assertEqual(out, 'http://127.0.0.1:8946/prototyp/adler-kompakt-eriador.html')
        out = php('echo Llb\\Adler::link("region:Eriador", "area:Bree-land:Bree", "127.0.0.1");')
        self.assertEqual(out.count('='), 2)
        self.assertNotRegex(out, r'(map|lat|lon|kind|id)=')

    def test_map_lookup_uses_resolved_areas_only(self):
        out = php('echo json_encode([Llb\\Adler::linkFuerKarte("268437716", "127.0.0.1"), '
                  'Llb\\Adler::linkFuerKarte("268437713", "127.0.0.1"), '
                  'Llb\\Adler::linkFuerKarte("268437678", "127.0.0.1"), '
                  'Llb\\Adler::linkFuerKarte("268445611", "127.0.0.1"), '
                  'Llb\\Adler::linkFuerKarte("268437557", "127.0.0.1"), '
                  'Llb\\Adler::linkFuerArea("area:The Trollshaws:Rivendell Valley", "127.0.0.1")]);')
        rows = json.loads(out)
        self.assertIn('area=area%3ABree-land%3ABree', rows[0])
        self.assertIn('area=area%3AThe%20Trollshaws%3ARivendell%20Valley', rows[1])
        self.assertIn('area=area%3AThe%20Shire%3AThe%20Hill', rows[2])
        self.assertIsNone(rows[3])  # event
        self.assertIsNone(rows[4])  # Eriador overview
        self.assertIn('area=area%3AThe%20Trollshaws%3ARivendell%20Valley', rows[5])


if __name__ == '__main__':
    unittest.main()
