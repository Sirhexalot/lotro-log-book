"""What the live/preview comparison tools read out of a page.

The three tools (`filter_vergleich.py`, `filter_vergleich_finder.py`,
`relation_vergleich.py`) compare the published site with the preview. Their
value depends on reading both sides the same way, so this test pins the parsing:
filter groups come from the `legend`, their options keep name, label and count,
section headings lose their count, and only catalogue links count as relations.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

import filter_vergleich  # noqa: E402
import filter_vergleich_finder  # noqa: E402
import relation_vergleich  # noqa: E402

FILTER = """
<details class="sets-filters" open><summary>Filter</summary>
  <fieldset class="giver-tree"><legend>Region und Landschaft</legend>
    <label class="sets-option"><input type="checkbox" name="region[]" value="1"><span>Eriador</span><small>860</small></label>
    <label class="sets-option"><input type="checkbox" name="area[]" value="2"><span>Angmar</span><small>84</small></label>
  </fieldset>
  <fieldset><legend>Art</legend>
    <label><input type="checkbox" name="art[]" value="a"><span>Tauschhändler</span></label>
  </fieldset>
</details>
"""

SEITE = """
<article>
  <section class="katalog-abschnitt"><h2>Woher</h2>
    <a href="/de/aufgabe/70000003/">Erste Aufgabe</a>
    <a href="/de/auftraggeber/70000002/">Ein Auftraggeber</a>
    <a href="https://example.org/">extern</a>
  </section>
  <section><h2>Taten (308)</h2><a href="/de/tat/7001A340/">Eine Tat</a></section>
  <section><h2>Ohne Links</h2><p>nur Text</p></section>
</article>
"""


class FilterTest(unittest.TestCase):
    def test_gruppen_und_optionen(self):
        gruppen = filter_vergleich.facetten(FILTER)
        self.assertEqual(list(gruppen), ['Region und Landschaft', 'Art'])
        self.assertEqual(gruppen['Region und Landschaft'],
                         [('region[]', 'Eriador', '860'),
                          ('area[]', 'Angmar', '84')])
        self.assertEqual(gruppen['Art'], [('art[]', 'Tauschhändler', '')])

    def test_leere_gruppe_faellt_weg(self):
        self.assertEqual(filter_vergleich.facetten('<legend>Leer</legend>'), {})

    def test_trefferzahl_trennen(self):
        self.assertEqual(filter_vergleich_finder.zahl('Eriador 1.037'), ('Eriador', '1.037'))
        self.assertEqual(filter_vergleich_finder.zahl('Händler'), ('Händler', ''))
        # A label that is only a number keeps it as the label.
        self.assertEqual(filter_vergleich_finder.zahl('12'), ('12', ''))

    def test_gruppen_des_finders(self):
        daten = {'gruppen': [
            {'name': 'Kategorie', 'zweige': [
                {'name': 'Waffe', 'optionen': ['Schwert 8.923', 'Bogen 1.200']}],
             'direkt': ['Sonstiges 27.600']},
            {'name': 'Leer', 'zweige': [], 'direkt': []},
        ]}
        gesammelt = filter_vergleich_finder.sammle(daten)
        self.assertEqual(gesammelt['Kategorie'][0],
                         {'Schwert': '8.923', 'Bogen': '1.200', 'Sonstiges': '27.600'})
        self.assertEqual(gesammelt['Kategorie'][1], ['Waffe'])
        self.assertEqual(gesammelt['Leer'], ({}, []))


class RelationTest(unittest.TestCase):
    def test_abschnitte_und_ziele(self):
        abschnitte = relation_vergleich.abschnitte(SEITE)
        self.assertEqual(sorted(abschnitte), ['Taten', 'Woher'])
        self.assertEqual(abschnitte['Woher'],
                         ['/de/aufgabe/70000003/', '/de/auftraggeber/70000002/'])

    def test_zaehlwert_in_ueberschrift_faellt_weg(self):
        self.assertIn('Taten', relation_vergleich.abschnitte(SEITE))
        self.assertNotIn('Taten (308)', relation_vergleich.abschnitte(SEITE))

    def test_abschnitt_ohne_ziele_faellt_weg(self):
        self.assertNotIn('Ohne Links', relation_vergleich.abschnitte(SEITE))


if __name__ == '__main__':
    unittest.main()
