"""Adler 3D viewer: coverage list, PHP configuration and place helpers."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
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
        self.assertEqual(counts['maps'], 120)
        self.assertEqual(counts['maps_ambiguous'], 74)

    def test_gaps_are_named_not_silently_dropped(self):
        self.assertEqual(len(self.doc['gaps']['event']), 4)
        self.assertTrue(all(k.startswith('area:Festival Grounds:')
                            for k in self.doc['gaps']['event']))
        self.assertEqual(len(self.doc['gaps']['incomplete']), 11)
        self.assertIn('area:Rohan - Eastemnet:Dwergfant', self.doc['gaps']['incomplete'])
        for key in self.doc['gaps']['event'] + self.doc['gaps']['incomplete']:
            self.assertNotIn(key, self.doc['areas'])
        self.assertIn('268437653', self.doc['gaps']['maps_ambiguous'])

    def test_covered_areas_are_only_level2_and_carry_region_and_area(self):
        for key, row in self.doc['areas'].items():
            self.assertEqual(row['key'] if 'key' in row else key, key)
            self.assertTrue(row['region'].startswith('region:'))
            self.assertTrue(row['area'].startswith('area:'))
            self.assertRegex(row['map'], r'^\d+$')

    def test_bruchtal_and_bree_resolution(self):
        bruchtal = self.doc['areas'].get('area:The Trollshaws:Rivendell Valley')
        self.assertIsNotNone(bruchtal)
        self.assertEqual(bruchtal['region'], 'region:Eriador')
        self.assertEqual(bruchtal['map'], '268437713')
        # Bree is an exact level-2 areatree map, though its map ID is shared
        # by several Bree-land areas in the Adler export.
        self.assertEqual(self.doc['maps']['268437716']['key'], 'area:Bree-land:Bree')
        self.assertEqual(self.doc['maps']['268437716']['region'], 'region:Eriador')
        # Bruchtal's map is shared by Delossad and Rivendell Valley -> hidden.
        self.assertNotIn('268437713', self.doc['maps'])
        # Event map stays out of the map table.
        self.assertNotIn('268445611', self.doc['maps'])

    def test_generated_files_match_the_source(self):
        self.assertEqual((ROOT / 'web/adler-gebiete.json').read_text(encoding='utf-8'),
                         adler_abdeckung._json_text(self.doc))
        js = (ROOT / 'web/adler-gebiete.js').read_text(encoding='utf-8')
        self.assertEqual(js, adler_abdeckung._js_text(self.doc))
        self.assertIn('window.MQL_ADLER_GEBIETE = ', js)

    def test_place_helper_accepts_only_outdoor_resolved_maps(self):
        bree = adler_abdeckung.adler_fuer_ort({'image': '268437716.png'})
        self.assertEqual(bree['area'], 'area:Bree-land:Bree')
        # Interior room picture and event map are not part of the coverage maps.
        self.assertIsNone(adler_abdeckung.adler_fuer_ort({'image': '1879048557.png'}))
        self.assertIsNone(adler_abdeckung.adler_fuer_ort({'image': '268445611.png'}))
        # Ambiguous Bruchtal map stays without a link.
        self.assertIsNone(adler_abdeckung.adler_fuer_ort({'image': '268437713.png'}))
        self.assertIsNone(adler_abdeckung.adler_fuer_ort({'image': None, 'map_url': None}))


class PhpAdlerTest(unittest.TestCase):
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
                  'Llb\\Adler::linkFuerKarte("268445611", "127.0.0.1"), '
                  'Llb\\Adler::linkFuerArea("area:The Trollshaws:Rivendell Valley", "127.0.0.1")]);')
        rows = json.loads(out)
        self.assertIn('area=area%3ABree-land%3ABree', rows[0])
        self.assertIsNone(rows[1])
        self.assertIsNone(rows[2])
        self.assertIn('area=area%3AThe%20Trollshaws%3ARivendell%20Valley', rows[3])


if __name__ == '__main__':
    unittest.main()
