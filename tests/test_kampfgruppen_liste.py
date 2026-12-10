"""Der Kampfgruppen-Index: normale Katalogliste aus Aufgaben und Taten.

Geprüft wird die Datei, die `tools/build_php_data.write_kampfgruppen_index`
schreibt: je Sprache genau die Kandidaten des Katalogs, mit Typ und belegtem
Ort, ohne Gruppenschlüssel und ohne zusätzlichen Gegnernamen (Spoiler).
"""
import json
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PHPDATA = Path(os.environ.get('LLB_PHP_DATA', ROOT / 'phpdata'))
LANGS = ('de', 'en', 'fr')


def assignment(path: Path, variable: str):
    text = path.read_text(encoding='utf-8')
    match = re.search(r'window\.' + re.escape(variable) + r'\s*=\s*', text)
    return json.JSONDecoder().raw_decode(text[match.end():])[0]


class KampfgruppenIndexTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = {}
        for lang in LANGS:
            pfad = PHPDATA / lang / 'kampfgruppen-index.json'
            if not pfad.is_file():
                raise unittest.SkipTest('Kampfgruppen-Index nicht gebaut')
            cls.index[lang] = json.loads(pfad.read_text(encoding='utf-8'))

    def test_every_language_lists_the_same_candidates(self):
        for lang in LANGS:
            rows = self.index[lang]['rows']
            kinds = {}
            for row in rows:
                kinds[row['kind']] = kinds.get(row['kind'], 0) + 1
            self.assertEqual(kinds.get('quest'), 97, lang)
            self.assertEqual(kinds.get('deed'), 7, lang)
            ids = {row['id'] for row in rows}
            self.assertEqual(len(ids), len(rows), lang)

    def test_rows_carry_no_group_id(self):
        for lang in LANGS:
            for row in self.index[lang]['rows']:
                self.assertIn(row['kind'], ('quest', 'deed'))
                self.assertEqual(set(row), {'id', 'name', 'kind', 'regions',
                                            'areas', 'search'})

    def test_names_match_the_pages_the_rows_link_to(self):
        for lang in LANGS:
            quests = {row['i']: row for row in assignment(
                ROOT / 'web' / ('daten-%s.js' % lang), 'MQL_QUESTS')}
            deeds = {row['i']: row for row in assignment(
                ROOT / 'web' / ('daten-taten-%s.js' % lang), 'MQL_QUESTS')}
            for row in self.index[lang]['rows']:
                model = quests if row['kind'] == 'quest' else deeds
                self.assertIn(row['id'], model, '%s %s' % (lang, row['id']))
                name = re.sub(r'\[[A-Za-z]{1,4}\]', '', model[row['id']]['n']).strip()
                self.assertEqual(row['name'], name, '%s %s' % (lang, row['id']))

    def test_places_come_from_labels_and_stay_filterable(self):
        for lang in LANGS:
            labels = self.index[lang]['labels']
            for row in self.index[lang]['rows']:
                for region in row['regions']:
                    self.assertIn(str(region), labels['region'], lang)
                for area in row['areas']:
                    self.assertTrue(str(area) in labels['area']
                                    or str(area) in labels['region'], lang)

    def test_search_adds_no_name_beyond_title_and_place(self):
        """Spoiler: gesucht wird über Name und Ort, nie über einen Gegner."""
        for lang in LANGS:
            labels = self.index[lang]['labels']
            for row in self.index[lang]['rows']:
                orte = [labels['area'].get(str(area)) or labels['region'].get(str(area))
                        for area in row['areas']]
                erwartet = ' '.join(t for t in [row['name']] + orte if t).lower()
                # Genau Name + Ort: jede zusätzliche Zeichenkette wäre ein
                # neuer Suchbegriff und damit potenziell ein Spoiler.
                self.assertEqual(row['search'], erwartet, '%s %s' % (lang, row['id']))


if __name__ == '__main__':
    unittest.main()
