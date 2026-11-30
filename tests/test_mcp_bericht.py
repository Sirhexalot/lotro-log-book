"""Daily MCP usage report: arguments, missing database, JSON hand-off.

The script runs on the host. The checks run it with a missing access file so no
database or SMTP is needed, and pin that the 08:00 report writes the file the
09:05 evaluation reads.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which('php'), 'PHP required')
class McpBerichtTest(unittest.TestCase):
    def run_script(self, *args, env_file='/tmp/llb-gibt-es-nicht.env'):
        env = dict(os.environ)
        env['LLB_FEEDBACK_ENV'] = env_file
        return subprocess.run(
            [shutil.which('php'), 'php/cron/mcp-bericht.php', *args],
            cwd=ROOT, capture_output=True, text=True, env=env)

    def test_invalid_day_is_refused(self):
        result = self.run_script('--tag=2026-13-40', '--trocken')
        self.assertEqual(result.returncode, 2)
        self.assertIn('Ungültiger Tag', result.stderr)

    def test_missing_access_file_stops_before_the_database(self):
        result = self.run_script('--trocken')
        self.assertEqual(result.returncode, 1)
        self.assertIn('MISSING', result.stderr)

    def test_the_morning_file_is_named_in_both_scripts(self):
        bericht = (ROOT / 'php' / 'cron' / 'mcp-bericht.php').read_text(encoding='utf-8')
        report = (ROOT / 'php' / 'cron' / 'report.php').read_text(encoding='utf-8')
        self.assertIn("phptmp/llb-mcp-bericht.json", bericht)
        self.assertIn("phptmp/llb-mcp-bericht.json", report)
        self.assertIn('--trocken', bericht)

    def test_the_aggregate_has_no_query_text(self):
        text = (ROOT / 'php' / 'src' / 'McpNutzung.php').read_text(encoding='utf-8')
        for feld in ('werkzeug', 'sprache', 'typ', 'filterfeld', 'ergebnis'):
            self.assertIn(feld, text)
        # The counter only stores filter names, never their values.
        self.assertNotIn('filterwert', text)


if __name__ == '__main__':
    unittest.main()
