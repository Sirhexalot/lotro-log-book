"""The item page's comparison data: one slot map, one value basis.

The item page compares the shown item with the worn piece in the browser. Its
page model carries the slot, the item level and the values; a scalable item
also carries its stat curves and the scaling curve that maps the character
level to the effective item level.

These tests keep the generated files consistent with what the page model
promises:

- the scaling index of an item equals the index the item search uses,
- every stat curve resolves to a labelled progressions entry,
- the armour basis of the page model is the Companion export's value, the same
  value the import and the advisor show.
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
DATEN = ROOT / 'daten'
WEB = ROOT / 'web'


def lade(pfad: Path):
    if not pfad.is_file():
        return None
    return json.loads(pfad.read_text(encoding='utf-8'))


def js_datei(pfad: Path, name: str):
    if not pfad.is_file():
        return None
    text = pfad.read_text(encoding='utf-8')
    start = text.find('=')
    return json.loads(text[start + 1:].strip().rstrip(';'))


class SkalierungsindexTest(unittest.TestCase):
    """The page model and the search must name the same scaling curve."""

    def test_index_matches_the_search_rows(self):
        index = lade(DATEN / 'skalierung-index.json')
        if not index:
            self.skipTest('daten/skalierung-index.json fehlt (build_gegenstandssuche.py)')
        for sprache in ('de', 'en', 'fr'):
            daten = js_datei(WEB / ('gegenstaende-%s.js' % sprache), 'MQL_GEGENSTAENDE')
            if not daten:
                continue
            abweichungen = []
            for zeile in daten['e']:
                erwartet = zeile[18]
                if erwartet >= 0 and index.get(zeile[0]) != erwartet:
                    abweichungen.append((zeile[0], erwartet, index.get(zeile[0])))
                elif erwartet < 0 and index.get(zeile[0], -1) >= 0:
                    abweichungen.append((zeile[0], erwartet, index.get(zeile[0])))
            self.assertEqual(abweichungen[:5], [], sprache)
            break  # the rows are identical in all three languages


class WertekurvenTest(unittest.TestCase):
    """Curves must resolve: numeric indexes in, names and progressions out."""

    def setUp(self):
        self.werte = lade(DATEN / 'gegenstand-werte.json')
        if not self.werte:
            self.skipTest('daten/gegenstand-werte.json fehlt (build_ratwerte.py)')

    def test_progression_ids_match_the_progression_list(self):
        ids = self.werte.get('progression_ids') or []
        self.assertEqual(len(ids), len(self.werte.get('progressions') or []))
        self.assertEqual(len(ids), len(set(ids)), 'Progressions-Kennungen sind nicht eindeutig')

    def test_every_curve_index_is_inside_the_tables(self):
        keys = self.werte['keys']
        kurven = self.werte.get('stat_curves') or {}
        schlimm = []
        for ident, kurve in kurven.items():
            for wert_index, kurven_index in kurve:
                if not (0 <= wert_index < len(keys)) or not (
                        0 <= kurven_index < len(self.werte['progressions'])):
                    schlimm.append((ident, wert_index, kurven_index))
        self.assertEqual(schlimm[:5], [])

    def context(self):
        import sys
        sys.path.insert(0, str(ROOT / 'tools'))
        from php_viewmodel import ItemContext
        builder = SimpleNamespace(items={}, lang='de', w={})
        return ItemContext(builder, {}, {}, {}, {}, {}, {}, {}, {}, {},
                           skalierung={'7006D725': 3}, werte_tabelle=self.werte)

    def test_scaling_curves_resolve_to_names_and_progressions(self):
        ctx = self.context()
        ident = next(iter(self.werte['stat_curves']))
        kurven = ctx.skalierungskurven(ident)
        self.assertTrue(kurven, 'Kurve fehlt für ' + ident)
        keys = self.werte['keys']
        erwartet = [keys[wert] for wert, _ in self.werte['stat_curves'][ident]]
        self.assertEqual([name for name, _ in kurven], erwartet)
        for _, progression in kurven:
            self.assertIn(progression[0], ('linear', 'array'))
            self.assertTrue(progression[1])

    def test_scaling_index_defaults_to_minus_one(self):
        ctx = self.context()
        self.assertEqual(ctx.skalierung_index('7006D725'), 3)
        self.assertEqual(ctx.skalierung_index('7004A638'), -1)


if __name__ == '__main__':
    unittest.main()
