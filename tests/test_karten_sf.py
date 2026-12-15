"""Map summary rows name the shard that carries them, so a map list never
silently loses entries that its counter counted.
"""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'
LANGS = ('de', 'en', 'fr')
ARTEN = (('', 'aufgaben'), ('-taten', 'taten'))


def js_datei(path: Path, variable: str):
    text = path.read_text(encoding='utf-8')
    marker = 'window.%s = ' % variable
    return json.JSONDecoder().raw_decode(text[text.index(marker) + len(marker):])[0]


class KartenShardZuordnungTest(unittest.TestCase):
    def test_every_summary_row_names_a_shard_that_contains_it(self):
        for lang in LANGS:
            for suffix, art in ARTEN:
                start = WEB / ('karten-start%s-%s.js' % (suffix, lang))
                if not start.is_file():
                    self.skipTest('karten-start fehlt: %s' % start)
                summary = js_datei(start, 'MQL_KARTEN_SUMMARY')
                self.assertTrue(summary, start)
                ids = [row['i'] for row in summary]
                self.assertEqual(len(ids), len(set(ids)), '%s: doppelte IDs' % start)
                ordner = WEB / 'karten-daten' / art / lang
                nach_datei = {}
                for row in summary:
                    self.assertTrue(row.get('sf'), '%s: sf fehlt an %s' % (start, row.get('i')))
                    nach_datei.setdefault(row['sf'], set()).add(row['i'])
                # Every referenced shard exists and carries every summary row
                # that names it. Parse each shard once per language/art.
                for datei, erwartet in nach_datei.items():
                    pfad = ordner / datei
                    self.assertTrue(pfad.is_file(), '%s: Shard fehlt: %s' % (start, datei))
                    eintraege = js_datei(pfad, 'MQL_GEBIETS_DATEN')
                    vorhanden = {row['i'] for row in eintraege}
                    fehlend = erwartet - vorhanden
                    self.assertFalse(fehlend, '%s: %s fehlt in %s: %s' % (
                        start, len(fehlend), datei, sorted(fehlend)[:5]))


if __name__ == '__main__':
    unittest.main()
