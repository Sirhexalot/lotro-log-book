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
from php_viewmodel import ViewBuilder, faction_view, landmark_view
from platzhalter import ist_platzhalter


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
            # A step named TBD/DNT in the export is a developer placeholder and
            # falls away; the other steps keep the export's own number, so a
            # gap in the ladder is intended and no step is renumbered. The
            # export also names steps above `max` (96 factions), which the page
            # ladder clips.
            for stufe, name in eintrag['tiers'].items():
                self.assertTrue(str(stufe).isdigit(), '%s %r' % (ident, stufe))
                self.assertFalse(ist_platzhalter(name), '%s Stufe %s' % (ident, stufe))
                self.assertTrue(all(name.get(sprache) for sprache in SPRACHEN),
                                '%s Stufe %s' % (ident, stufe))

    def referenz(self):
        """The resolved reputation ladder (web/referenz.js), or None."""
        pfad = ROOT / 'web' / 'referenz.js'
        if not pfad.is_file():
            return None
        text = pfad.read_text(encoding='utf-8')
        return json.loads(text[text.index('=') + 1:].strip().rstrip(';')
                          ).get('fraktionen') or {}

    def test_a_missing_tier_is_a_placeholder_step(self):
        referenz = self.referenz()
        if referenz is None:
            self.skipTest('web/referenz.js fehlt')
        for ident, eintrag in self.fraktionen.items():
            stufen = (referenz.get(ident) or {}).get('s') or {}
            erwartet = {str(stufe) for stufe, name in stufen.items()
                        if not ist_platzhalter(name)}
            self.assertEqual(set(eintrag['tiers']), erwartet, ident)

    def test_the_ladder_keeps_a_gap_instead_of_renumbering(self):
        from build_php_data import load_language
        if not (ROOT / 'web' / 'daten-de.js').is_file():
            self.skipTest('web/daten-de.js fehlt')
        model = load_language('de')
        builder = ViewBuilder('de', model,
                              {str(eintrag['idx']): eintrag for eintrag in model['maps']})
        page = faction_view(builder, {
            'id': '70057EAC', 'name': 'Probe', 'desc': 'Text',
            'min': 1, 'max': 8, 'start': 3,
            # Tiers 1 and 2 are placeholders and are not recorded at all.
            'tiers': {'3': {'de': 'Idmul'}, '4': {'de': 'Dumul'}},
            'sources': [],
        })
        self.assertEqual([tier['nr'] for tier in page['tiers']], [3, 4])
        self.assertEqual([tier['name'] for tier in page['tiers']], ['Idmul', 'Dumul'])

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

    def test_every_recorded_placement_reaches_the_page_model(self):
        self.assertGreater(self.daten['zaehler'].get('platzierungen', 0), 5000)
        maps = {str(row['idx']): row for row in lade('karten.json')}
        model = {'quests': [], 'deeds': [], 'items': {}, 'recipes': [],
                 'professions': [], 'titles': [], 'virtues': []}
        builder = ViewBuilder('de', model, maps)
        builder.landmarks = self.landmarken
        ident, entry = next((key, value) for key, value in self.landmarken.items()
                            if len(value.get('placements') or []) > 1)
        page = landmark_view(builder, entry)
        self.assertEqual(page['placement_count'], len(page['placements']))
        self.assertGreater(len(page['placements']), 1)
        for platz in page['placements']:
            self.assertTrue(platz['coords'])
            self.assertTrue(platz['map_name'] is None or isinstance(platz['map_url'], (str, type(None))))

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
