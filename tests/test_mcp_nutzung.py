"""Daily MCP usage counters: fixed vocabulary, silent without a database.

`php/src/McpNutzung.php` writes one aggregate row per (day, tool, language,
type, active filters, result) into `llb_mcp_nutzung`. The checks pin the
vocabulary — no address, no query text, no filter values — and that a missing
database or table never breaks the endpoint.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PROBE = r'''require 'vendor/autoload.php';
require 'php/src/Feedback.php';
require 'php/src/Catalogue.php';
require 'php/src/McpNutzung.php';
$out = [];
$out['normal'] = \Llb\McpNutzung::satz('search_catalog', 'de', 'quest', ['type', 'query'], 'treffer');
$out['unknownTool'] = \Llb\McpNutzung::satz('evil', 'de', 'quest', ['query'], 'treffer');
$out['unknownLang'] = \Llb\McpNutzung::satz('get_entry', 'xx', 'item', [], 'leer');
$out['badType'] = \Llb\McpNutzung::satz('get_entry', 'en', 'Quest', [], 'treffer');
$out['unknownFilter'] = \Llb\McpNutzung::satz('search_catalog', 'fr', 'default',
    ['reward', 'password', 'area', 'area', 42], 'leer');
$out['badResult'] = \Llb\McpNutzung::satz('error', 'de', '', [], 'boom');
$out['tag'] = \Llb\McpNutzung::tag(1795651200);
$leer = new \Llb\McpNutzung('/tmp/llb-mcp-keine-datenbank.env');
$leer->zaehle('search_catalog', 'de', 'quest', ['query'], 'treffer');
$out['writeWithoutDb'] = $leer->uebersicht();
echo json_encode($out);
'''


@unittest.skipUnless(shutil.which('php'), 'PHP required')
class McpNutzungTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        result = subprocess.run(['php', '-r', PROBE], cwd=ROOT,
                                capture_output=True, text=True, check=True)
        cls.wert = json.loads(result.stdout)

    def test_only_known_values_are_stored(self):
        self.assertEqual(self.wert['normal'],
                         ['search_catalog', 'de', 'quest', 'query,type', 'treffer'])
        # Values never reach the table: only the filter names, sorted.
        self.assertEqual(self.wert['unknownFilter'][3], 'area,reward')
        self.assertEqual(self.wert['unknownTool'][0], 'error')
        self.assertEqual(self.wert['unknownLang'][1], 'de')
        self.assertEqual(self.wert['badType'][2], '')
        self.assertEqual(self.wert['badResult'][4], 'fehler')

    def test_day_is_utc(self):
        self.assertEqual(self.wert['tag'], '2026-11-26')

    def test_transport_values_are_fixed_buckets(self):
        code = r'''require 'vendor/autoload.php';
use Llb\McpNutzung;
echo json_encode([
    McpNutzung::acceptLanguage('fr-FR;q=0.3, en-US;q=0.8, de;q=0'),
    McpNutzung::acceptLanguage('es-MX, fr;q=0.5'),
    McpNutzung::acceptLanguage(''),
    McpNutzung::client(' Claude-Code '),
    McpNutzung::client('custom-user-entered-name'),
]);
'''
        result = subprocess.run(['php', '-r', code], cwd=ROOT, capture_output=True,
                                text=True, check=True)
        self.assertEqual(json.loads(result.stdout), ['en', 'unknown', 'unknown', 'claude-code', 'other'])

    def test_without_a_database_nothing_throws(self):
        self.assertEqual(self.wert['writeWithoutDb'], [])

    def test_schema_names_the_aggregate_table(self):
        schema = (ROOT / 'deploy' / 'mcp-nutzung-schema.sql').read_text(encoding='utf-8')
        self.assertIn('CREATE TABLE IF NOT EXISTS llb_mcp_nutzung', schema)
        for column in ('tag', 'werkzeug', 'sprache', 'typ', 'filterfeld', 'ergebnis', 'zahl'):
            self.assertIn(column, schema)
        self.assertIn('PRIMARY KEY (tag, werkzeug, sprache, typ, filterfeld, ergebnis)', schema)


if __name__ == '__main__':
    unittest.main()
