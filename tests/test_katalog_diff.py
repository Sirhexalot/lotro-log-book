"""Catalogue build comparison: what a new client patch would add."""
import gzip
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    'katalog_diff', ROOT / 'tools' / 'katalog_diff.py')
katalog_diff = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(katalog_diff)


def build(ordner: Path, datei: str, inhalt: dict, gzip_ = False) -> None:
    text = __import__('json').dumps(inhalt, ensure_ascii=False)
    if gzip_:
        with gzip.open(ordner / (datei + '.gz'), 'wt', encoding='utf-8') as datei_:
            datei_.write(text)
    else:
        (ordner / datei).write_text(text, encoding='utf-8')


class KatalogDiffTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.alt = Path(self.tmp.name) / 'alt'
        self.neu = Path(self.tmp.name) / 'neu'
        self.alt.mkdir()
        self.neu.mkdir()

    def test_plain_and_gzipped_builds_can_be_compared(self):
        alt = {'quests': {'de': [{'id': '1', 'name': 'Alt'}]}, 'deeds': {'de': []}}
        neu = {'quests': {'de': [{'id': '1', 'name': 'Alt'}]}, 'deeds': {'de': []}}
        build(self.alt, 'catalogue.json', alt, gzip_=True)
        build(self.neu, 'catalogue.json', neu)
        geladen = katalog_diff.laden(self.alt, 'catalogue.json')
        self.assertEqual(geladen['quests']['de'][0]['name'], 'Alt')
        self.assertEqual(
            katalog_diff.vergleiche({'1': {'name': 'Alt'}}, {'1': {'name': 'Alt'}}, 5),
            {'vorher': 1, 'nachher': 1, 'neu': [], 'neu_anzahl': 0, 'weg': [],
             'weg_anzahl': 0, 'geaendert': 0, 'felder': {}})

    def test_added_and_removed_entities_carry_their_names(self):
        ergebnis = katalog_diff.vergleiche(
            {'1': {'name': 'Weg'}, '2': {'name': 'Bleibt'}},
            {'2': {'name': 'Bleibt'}, '3': {'name': 'Neu'}}, 10)
        self.assertEqual(ergebnis['neu'], [{'id': '3', 'name': 'Neu'}])
        self.assertEqual(ergebnis['weg'], [{'id': '1', 'name': 'Weg'}])
        self.assertEqual(ergebnis['geaendert'], 0)

    def test_changed_records_count_their_fields(self):
        ergebnis = katalog_diff.vergleiche(
            {'1': {'name': 'Alt', 't': 'Text', 'rw': ['a']}},
            {'1': {'name': 'Alt', 't': 'Neu', 'rw': ['a']}}, 10)
        self.assertEqual(ergebnis['geaendert'], 1)
        self.assertEqual(ergebnis['felder'], {'t': 1})

    def test_names_follow_the_german_catalogue(self):
        self.assertEqual(katalog_diff.name_of({'name': {'de': 'Jäger', 'en': 'Hunter'}}),
                         'Jäger')
        self.assertEqual(katalog_diff.name_of({'name': 'Ohne Sprache'}), 'Ohne Sprache')
        self.assertEqual(katalog_diff.name_of({}), '')

    def test_markdown_names_the_families_and_the_additions(self):
        ergebnisse = {'Aufgaben': {'vorher': 1, 'nachher': 2, 'neu': [{'id': '2', 'name': 'Neu'}],
                                  'neu_anzahl': 1, 'weg': [], 'weg_anzahl': 0,
                                  'geaendert': 0, 'felder': {}}}
        text = katalog_diff.markdown('alt', 'neu', ergebnisse, (('Aufgaben', ''),), 5)
        self.assertIn('## Katalogvergleich alt → neu', text)
        self.assertIn('| Aufgaben | 1 | 2 | 1 | 0 | 0 |', text)
        self.assertIn('`2` Neu', text)


if __name__ == '__main__':
    unittest.main()
