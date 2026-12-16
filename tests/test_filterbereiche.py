"""Filter memory: one key per list, not one key for all three.

Quest givers, factions and landmarks share `web/auftraggeber.js` and the same
filter markup. While the memory key was hardcoded to "auftraggeber", the three
lists overwrote each other: a landmark filter (`?area[]=…`) was restored on
/de/fraktion/ and emptied the faction list, so the page looked broken.

The key follows the list's language segment; these checks keep it that way.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Language segment -> memory area.
SEGMENTE = {
    'auftraggeber': 'auftraggeber', 'quest-giver': 'auftraggeber',
    'donneur-de-quete': 'auftraggeber',
    'fraktion': 'fraktion', 'faction': 'fraktion',
    'landmarke': 'landmarke', 'landmark': 'landmarke', 'site': 'landmarke',
}


class FilterbereicheTest(unittest.TestCase):
    def test_memory_key_follows_the_list(self):
        text = (ROOT / 'web' / 'auftraggeber.js').read_text(encoding='utf-8')
        for aufruf in ("merker.write('auftraggeber'", "merker.read('auftraggeber'",
                       "merker.clear('auftraggeber'"):
            self.assertNotIn(aufruf, text, 'ein Schlüssel für alle Listen')
        for aufruf in ('merker.write(bereich', 'merker.read(bereich',
                       'merker.clear(bereich'):
            self.assertIn(aufruf, text)
        for segment in SEGMENTE:
            # Keys may be written as `faction:` or `'faction':`.
            self.assertRegex(text, r"['\"]?%s['\"]?\s*:" % re.escape(segment))

    def test_back_links_know_all_three_lists(self):
        text = (ROOT / 'web' / 'katalog.js').read_text(encoding='utf-8')
        for segment, bereich in SEGMENTE.items():
            treffer = re.search(
                r"['\"]?%s['\"]?\s*:\s*['\"]%s['\"]"
                % (re.escape(segment), re.escape(bereich)), text)
            self.assertIsNotNone(treffer, '%s fehlt in der lists-Tabelle' % segment)


class TaskRowsTest(unittest.TestCase):
    def test_fellowship_sizes_and_task_board_are_separate_flags(self):
        import sys
        sys.path.insert(0, str(ROOT / 'tools'))
        from related_filter_data import task_rows

        records = {
            'A': {'n': 'A', 'l': '10', 'gr': 1, 'a': 'Auftrag'},
            'B': {'n': 'B', 'l': '20', 'gr': 2, 'a': 'Task'},
            'C': {'n': 'C', 'l': '30', 'a': 'Tâche'},
            'D': {'n': 'D', 'l': '40'},
            'E': {'n': 'E', 'l': '40', 'topic': 'task'},
            'F': {'n': 'F', 'l': '40', 'topic': 'task', 'cid': 112},
        }
        rows = task_rows(records, {key: {'facts': []} for key in records})
        self.assertEqual(rows['A']['flags'], ['gr1', 'tb'])
        self.assertEqual(rows['B']['flags'], ['gr2', 'tb'])
        self.assertEqual(rows['C']['flags'], ['tb'])
        self.assertEqual(rows['D']['flags'], [])
        self.assertEqual(rows['E']['flags'], ['tb'])
        self.assertEqual(rows['F']['flags'], ['tb'])
        self.assertNotIn('gr', rows['A']['flags'])

    def test_explicit_places_and_type_reach_the_filter_rows(self):
        import sys
        sys.path.insert(0, str(ROOT / 'tools'))
        from related_filter_data import task_rows

        records = {
            'D1': {'n': 'Multi', 'l': '10', 'type': 'Bezwinger', 'dtype': 'slayer',
                   'reg': ['Rohan', 'Eriador'], 'zon': ['Ackerland', 'Das Auenland'],
                   'gpl': [['Rohan', 'Ackerland'], ['Eriador', 'Das Auenland']]},
            'D2': {'n': 'Klasse', 'l': '20', 'type': 'Klasse', 'dtype': 'class',
                   'reg': [], 'zon': [], 'gpl': []},
        }
        rows = task_rows(records, {key: {'facts': []} for key in records})
        self.assertEqual(rows['D1']['type'], 'Bezwinger')
        self.assertEqual(rows['D1']['type_key'], 'slayer')
        self.assertEqual(rows['D1']['places'], [
            {'region': 'Rohan', 'area': 'Ackerland'},
            {'region': 'Eriador', 'area': 'Das Auenland'},
        ])
        self.assertEqual(rows['D2']['places'], [])
        self.assertEqual(rows['D2']['region'], '')


if __name__ == '__main__':
    unittest.main()
