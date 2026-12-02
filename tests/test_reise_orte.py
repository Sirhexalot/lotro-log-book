"""The place index for the travel planner: names, points, no interiors.

The planner resolves a typed place to a position and then takes the nearest
stable-master. Only places the client shows on a landscape map may appear here:
an interior position has no route in the game.
"""
import json
from pathlib import Path
import unittest

WEB = Path(__file__).resolve().parents[1] / 'web'
SPRACHEN = ('de', 'en', 'fr')
LANDMARKE, ORT = 0, 1


def lade(sprache):
    text = (WEB / ('reise-orte-%s.js' % sprache)).read_text(encoding='utf-8')
    return json.loads(text[text.index('{'):text.rindex('}') + 1])


class ReiseOrteTest(unittest.TestCase):
    def test_every_language_has_the_index(self):
        for sprache in SPRACHEN:
            daten = lade(sprache)
            self.assertEqual(daten['sprache'], sprache)
            self.assertEqual(daten['zahl'], len(daten['orte']))
            self.assertGreater(len(daten['orte']), 6000, sprache)
            # Hammerfell in size: the page loads this only when it needs it.
            groesse = (WEB / ('reise-orte-%s.js' % sprache)).stat().st_size
            self.assertLess(groesse, 300 * 1024, sprache)

    def test_both_kinds_are_present(self):
        arten = {eintrag[3] for eintrag in lade('de')['orte']}
        self.assertEqual(arten, {LANDMARKE, ORT})

    def test_entries_are_clean_and_positioned(self):
        for sprache in SPRACHEN:
            gesehen = set()
            for name, lat, lon, art in lade(sprache)['orte']:
                self.assertGreaterEqual(len(name), 2, (sprache, name))
                # The client export leaves markup behind; the index is cleaned.
                self.assertNotIn('\\q', name, (sprache, name))
                self.assertNotIn('[', name, (sprache, name))
                self.assertIn(art, (LANDMARKE, ORT), (sprache, name))
                self.assertLessEqual(abs(lat), 200, (sprache, name))
                self.assertLessEqual(abs(lon), 200, (sprache, name))
                schluessel = (name.casefold(), lat, lon, art)
                self.assertNotIn(schluessel, gesehen, (sprache, name))
                gesehen.add(schluessel)

    def test_names_are_translated(self):
        """The index is built per language, like the rest of the page."""
        deutsch = {(o[1], o[2]): o[0] for o in lade('de')['orte']}
        englisch = {(o[1], o[2]): o[0] for o in lade('en')['orte']}
        franzoesisch = {(o[1], o[2]): o[0] for o in lade('fr')['orte']}
        stelle = (-29.69, -51.19)
        self.assertEqual(deutsch[stelle], 'Zum Tänzelnden Pony')
        self.assertEqual(englisch[stelle], 'The Prancing Pony')
        self.assertEqual(franzoesisch[stelle], 'Au Poney Fringant')
        gleich = [k for k in deutsch if k in englisch and deutsch[k] == englisch[k]]
        self.assertLess(len(gleich), len(deutsch) // 2)

    def test_no_interior_place_sneaks_in(self):
        """Inn positions are interior ones and must not offer a route."""
        namen = {o[0] for o in lade('de')['orte']}
        # The Bird and Baby has no landscape position in the game data.
        self.assertNotIn('Gasthaus „Adler und Kind“', namen)


if __name__ == '__main__':
    unittest.main()
