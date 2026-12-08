"""The CSS coverage baseline stays honest: every entry still exists."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'
BASELINE = ROOT / 'tests' / 'css-abdeckung-baseline.json'
WERKZEUG = ROOT / 'tests' / 'browser_css_abdeckung.js'


class AbdeckungTest(unittest.TestCase):
    def setUp(self):
        self.basis = json.loads(BASELINE.read_text(encoding='utf-8'))

    def test_baseline_names_only_existing_files_and_classes(self):
        self.assertTrue(self.basis, 'Baseline leer')
        for datei, klassen in self.basis.items():
            pfad = WEB / datei
            self.assertTrue(pfad.is_file(), f'Baseline nennt fehlende Datei: {datei}')
            text = pfad.read_text(encoding='utf-8')
            text = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
            vorhanden = set(re.findall(r'\.([a-zA-Z_][\w-]*)', text))
            for klasse in klassen:
                self.assertIn(klasse, vorhanden,
                              f'{datei}: Baseline nennt .{klasse}, die Datei nicht mehr hat')
            self.assertEqual(len(klassen), len(set(klassen)),
                             f'{datei}: doppelte Einträge in der Baseline')

    def test_baseline_is_smaller_than_the_stylesheets(self):
        gesamt = 0
        for pfad in WEB.glob('*.css'):
            text = re.sub(r'/\*.*?\*/', '', pfad.read_text(encoding='utf-8'), flags=re.S)
            gesamt += len(set(re.findall(r'\.([a-zA-Z_][\w-]*)', text)))
        offen = sum(len(v) for v in self.basis.values())
        self.assertLess(offen, gesamt)
        # A ratchet: the recorded gap must not creep up. 60 % seen is the
        # floor the tour of 08.12.2026 reached.
        self.assertLessEqual(offen, 560, f'{offen} nie gesehene Selektoren, mehr als vereinbart')

    def test_tool_documents_its_limits(self):
        quelle = WERKZEUG.read_text(encoding='utf-8')
        self.assertIn('--schreiben', quelle)
        self.assertIn('--pruefen', quelle)
        for datei in ('chat.css', 'tailwind-pilot.css', 'bausteine-tailwind.css'):
            self.assertIn(datei, quelle, f'{datei} muss als nicht erreichbar benannt sein')
        self.assertIn('Tour unvollständig', quelle,
                      'ein fehlgeschlagener Schritt darf den Vergleich nicht zulassen')
        self.assertIn('nirgends referenziert', quelle,
                      'der Abgleich mit Vorlagen und Skripten gehört zum Bericht')


if __name__ == '__main__':
    unittest.main()