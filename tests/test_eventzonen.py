"""Event-only zones: generic rule and clear Festival Grounds case."""
from __future__ import annotations

import unittest
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

import eventzonen  # noqa: E402


class EventzonenTest(unittest.TestCase):
    def test_only_zones_with_exclusively_event_quests_qualify(self):
        rows = [
            {'id': 'A', 'topic': 'event', 'zon': ['Festplatz']},
            {'id': 'B', 'topic': 'event', 'zon': ['Festplatz']},
            {'id': 'C', 'topic': 'regional', 'zon': ['Breeland']},
            {'id': 'D', 'topic': 'event', 'zon': ['Breeland']},
            {'id': 'E', 'topic': 'task', 'zon': ['Einsame Lande']},
        ]
        self.assertEqual(eventzonen.aus_zeilen(rows), {'Festplatz'})
        self.assertEqual(eventzonen.aus_zeilen([
            {'id': 'A', 'topic': 'event', 'zon': ['Festplatz']},
            {'id': 'B', 'topic': 'regional', 'zon': ['Festplatz']},
        ]), set())

    def test_catalogue_fixture_and_hidden_entries(self):
        catalogue = {'quests': {'de': [
            {'id': '1', 'name': 'Fest', 'topic': 'event', 'zones': ['zone:Festplatz']},
            {'id': '2', 'name': 'Versteckt', 'topic': 'regional',
             'zones': ['zone:Festplatz'], 'hidden': True},
            {'id': '3', 'name': 'Normale Aufgabe', 'topic': 'regional',
             'zones': ['zone:Bree-land']},
        ]}}
        self.assertEqual(eventzonen.aus_katalog(catalogue, 'de'), {'zone:Festplatz'})

    def test_festival_grounds_is_the_catalogue_event_only_zone(self):
        import json
        katalog = Path.home() / '.cache/llb-catalogue-2026-12-14-r2/catalogue.json'
        if not katalog.is_file():
            self.skipTest('catalogue 2026-12-14-r2 unavailable')
        catalogue = json.loads(katalog.read_text(encoding='utf-8'))
        self.assertEqual(eventzonen.aus_katalog(catalogue, 'de'), {'zone:Festival Grounds'})


if __name__ == '__main__':
    unittest.main()
