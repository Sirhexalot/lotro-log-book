"""Factions and landmarks: what the build files must contain.

Both lists come from the client export and are the whole basis of their pages,
so the checks are about completeness and about not inventing a place: a landmark
without a position keeps its page, but no pin.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATEN = ROOT / 'daten'
SPRACHEN = ('de', 'en', 'fr')
sys.path.insert(0, str(ROOT / 'tools'))
from php_viewmodel import ViewBuilder, landmark_view


def lade(name: str) -> dict:
    pfad = DATEN / name
    if not pfad.is_file():
        raise unittest.SkipTest('%s fehlt (tools/build_%s.py)' % (name, name.split('.')[0]))
    return json.loads(pfad.read_text(encoding='utf-8'))


class FraktionenTest(unittest.TestCase):
    def setUp(self):
        self.fraktionen = lade('fraktionen.json')['fraktionen']

    def test_every_faction_has_a_name_in_all_languages(self):
        ohne = [ident for ident, eintrag in self.fraktionen.items()
                if not all((eintrag.get('name') or {}).get(sprache) for sprache in SPRACHEN)]
        self.assertEqual(ohne, [])

    def test_description_and_tiers_come_from_the_export(self):
        ohne_text = [ident for ident, eintrag in self.fraktionen.items()
                     if not (eintrag.get('desc') or {}).get('de')]
        self.assertEqual(ohne_text, [])
        for ident, eintrag in self.fraktionen.items():
            self.assertLessEqual(eintrag['min'], eintrag['max'], ident)
            for stufe in range(eintrag['min'], eintrag['max'] + 1):
                self.assertIn(str(stufe), eintrag['tiers'], '%s Stufe %d' % (ident, stufe))

    def test_sources_are_only_ids_from_our_catalogue(self):
        # A source without a name would render as an empty list item.
        for ident, eintrag in self.fraktionen.items():
            for sprache, quellen in (eintrag.get('sources') or {}).items():
                for quelle in quellen:
                    self.assertTrue(quelle.get('id'), ident)
                    self.assertTrue(quelle.get('name'), '%s %s' % (ident, sprache))
                    self.assertIn(quelle.get('kind'), ('q', 'd', 't'), ident)

    def test_t_is_a_deed_not_a_title(self):
        """In ruf-quellen-<sprache>.js is `t` a deed. The page labelled it as a
        title and linked nothing, so this checks the ids against both lists."""
        titel = json.loads((DATEN / 'titel.json').read_text(encoding='utf-8'))['eintraege']
        for ident, eintrag in self.fraktionen.items():
            for quelle in (eintrag.get('sources') or {}).get('de', []):
                if quelle.get('kind') == 't':
                    self.assertNotIn(quelle['id'], titel, ident)

    def test_level_and_strength_come_from_the_source(self):
        # z[2] is the quest level, z[4] the strength 1-6 the old page showed.
        for ident, eintrag in self.fraktionen.items():
            for quelle in (eintrag.get('sources') or {}).get('de', []):
                self.assertIn('level', quelle, ident)
                self.assertIn('strength', quelle, ident)
                self.assertGreaterEqual(quelle['strength'], 0, ident)
                self.assertLessEqual(quelle['strength'], 1000, ident)


class LandmarkenTest(unittest.TestCase):
    def setUp(self):
        self.daten = lade('landmarken.json')
        self.landmarken = self.daten['landmarken']

    def test_counts_match_the_export(self):
        self.assertGreater(len(self.landmarken), 2000)
        self.assertEqual(self.daten['zaehler']['gesamt'], len(self.landmarken))

    def test_names_exist_in_all_languages(self):
        ohne = [ident for ident, eintrag in self.landmarken.items()
                if not all((eintrag.get('name') or {}).get(sprache) for sprache in SPRACHEN)]
        self.assertEqual(ohne, [])

    def test_pins_lie_within_their_map(self):
        for ident, eintrag in self.landmarken.items():
            if not eintrag.get('map'):
                continue
            self.assertGreaterEqual(eintrag['x'], 0, ident)
            self.assertLessEqual(eintrag['x'], 100, ident)
            self.assertGreaterEqual(eintrag['y'], 0, ident)
            self.assertLessEqual(eintrag['y'], 100, ident)

    def test_mapless_places_use_localised_landblock_names(self):
        benannt = [entry for entry in self.landmarken.values()
                   if not entry.get('map') and entry.get('ort')]
        self.assertGreater(len(benannt), 200)
        for entry in benannt:
            self.assertTrue(all((entry['ort'].get(lang) for lang in SPRACHEN)))
            self.assertTrue(entry.get('kette'))
            self.assertNotIn('area', entry)
            self.assertNotIn('region', entry)
        for entry in self.landmarken.values():
            if entry.get('bild'):
                self.assertIsNone(entry.get('map'))
                self.assertIsNotNone(entry.get('pin_x'))
                self.assertIsNotNone(entry.get('pin_y'))

    def test_a_landmark_without_position_gets_no_pin(self):
        # Nothing is invented: no coordinates, no map, no pin.
        for ident, eintrag in self.landmarken.items():
            if eintrag.get('lat') is None:
                self.assertNotIn('map', eintrag, ident)

    def test_map_view_contains_only_landmarks_on_the_assigned_map(self):
        maps = {str(row['idx']): row for row in lade('karten.json')}
        model = {'quests': [], 'deeds': [], 'items': {}, 'recipes': [],
                 'professions': [], 'titles': [], 'virtues': []}
        builder = ViewBuilder('de', model, maps)
        builder.landmarks = self.landmarken
        ident, entry = next((key, value) for key, value in self.landmarken.items()
                            if value.get('map'))
        terrain_root = Path(tempfile.mkdtemp())
        terrain_file = terrain_root / 'test' / 'gross' / (str(entry['map']) + '.webp')
        terrain_file.parent.mkdir(parents=True)
        terrain_file.touch()
        builder.terrain_root = terrain_root
        builder.terrain_version = 'test'
        page = landmark_view(builder, entry)
        view = page['landmark_map']
        self.assertEqual(view['id'], str(entry['map']))
        self.assertTrue(view['terrain'].endswith('/%s.webp' % entry['map']))
        self.assertIn(ident, [point['id'] for point in view['points']])
        self.assertTrue(all(0 <= point['x'] <= 100 and 0 <= point['y'] <= 100
                            for point in view['points']))
        self.assertTrue(all(point['url'].startswith('/de/landmarke/') for point in view['points']))


if __name__ == '__main__':
    unittest.main()
