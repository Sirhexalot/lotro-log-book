"""The reforge curve must come from the neutral progression file.

`web/umschmieden.js` tells the advisor at which character level a legendary item
reaches the next item level. The curve is a client progression and the cap is
the game's constant; both are neutral since 06.12.2026, no lore file is read.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import build_umschmieden  # noqa: E402


@unittest.skipUnless(build_umschmieden.PROGRESSIONS.is_file(),
                     'neutral progressions missing')
class UmschmiedenTest(unittest.TestCase):
    def test_curve_is_the_client_progression(self):
        daten = build_umschmieden.stufen()
        self.assertEqual(daten['max'], 570)
        self.assertEqual(daten['stufen'][0], [1, 1])
        self.assertEqual(daten['stufen'][-1], [156, 570])
        self.assertEqual(len(daten['stufen']), 26)
        # The documented advisor case: level 123 cannot reforge before 126.
        self.assertEqual(dict(daten['stufen'])[126], 449)
        levels = [level for level, _ in daten['stufen']]
        self.assertEqual(levels, sorted(levels))
        # Every value stays inside the cap.
        self.assertTrue(all(value <= daten['max'] for _, value in daten['stufen']))

    def test_written_file_matches_a_fresh_build(self):
        with tempfile.TemporaryDirectory() as folder:
            pfad = build_umschmieden.schreibe(build_umschmieden.stufen(), Path(folder))
            inhalt = pfad.read_text(encoding='utf-8')
        self.assertIn('window.MQL_UMSCHMIEDEN', inhalt)
        payload = json.loads(inhalt.split('window.MQL_UMSCHMIEDEN = ', 1)[1]
                             .split(';', 1)[0])
        self.assertEqual(payload['max'], 570)
        web = ROOT / 'web' / 'umschmieden.js'
        if web.is_file():
            self.assertEqual(web.read_text(encoding='utf-8'), inhalt)


if __name__ == '__main__':
    unittest.main()
