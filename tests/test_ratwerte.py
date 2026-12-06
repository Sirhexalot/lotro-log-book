"""The advisor's stat file: built from the exporter, labelled, bounded.

The advisor compares a worn item with catalogue candidates by their values.
Those values come from a generated file (tools/build_ratwerte.py); this test
pins its shape, the labels in all three languages and the gaps the page must
survive.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import build_ratwerte  # noqa: E402

WERTE = ROOT / 'daten' / 'gegenstand-werte.json'
KATALOG = ROOT / 'daten' / 'items.json'

FIXTURE = {
    'items': {
        '70000001': {'item_level': 120, 'curves': [],
                     'stats': [['MORALE', 900], ['AGILITY', 120], ['ICPR', 0],
                               ['ARMOUR', 2177], ['TACTICAL_CRITICAL_MULTIPLIER', 2]]},
        '70000002': {'item_level': 200, 'curves': [],
                     'stats': [['ALL_SKILL_INDUCTION', -5], ['MIGHT', 40]]},
        '70000009': {'item_level': 10, 'curves': [['MORALE', 1879211535]],
                     'stats': [['MORALE', 10]]},
    },
    'labels': {
        'de': {'MORALE': 'Maximale Moral', 'AGILITY': 'Beweglichkeit', 'ICPR': 'Kraftregeneration im Kampf',
               'TACTICAL_CRITICAL_MULTIPLIER': 'Kritischer Multiplikator (Taktik)',
               'ALL_SKILL_INDUCTION': 'Anwendungsverzögerungen aller Fertigkeiten', 'MIGHT': 'Macht',
               'ARMOUR': 'Armour'},
        'en': {'MORALE': 'Maximum Morale', 'AGILITY': 'Agility', 'ICPR': 'In-combat Power Regen',
               'TACTICAL_CRITICAL_MULTIPLIER': 'Tactical critical multiplier',
               'ALL_SKILL_INDUCTION': 'All skill inductions', 'MIGHT': 'Might', 'ARMOUR': 'Armour'},
        'fr': {'MORALE': 'Moral maximale', 'AGILITY': 'Agilité', 'ICPR': 'Régénération de puissance en combat',
               'TACTICAL_CRITICAL_MULTIPLIER': 'Multiplicateur critique (tactique)',
               'ALL_SKILL_INDUCTION': 'Incantations de toutes les compétences', 'MIGHT': 'Puissance',
               'ARMOUR': 'Armour'},
    },
    'manifest': {'created_utc': '2026-11-08T18:19:30'},
}

KLASSEN_FIXTURE = {
    'classes': {
        'Hunter': {'code': 162, 'contributions': [
            ['AGILITY', 'PHYSICAL_MASTERY', 3.0], ['AGILITY', 'TACTICAL_MASTERY', 2.0],
            ['MIGHT', 'PHYSICAL_MASTERY', 1.0]]},
        'Lore-master': {'code': 185, 'contributions': [
            ['WILL', 'TACTICAL_MASTERY', 3.0], ['MIGHT', 'PHYSICAL_MASTERY', 1.0]]},
    },
}

KATALOG_FIXTURE = {
    '70000001': {'kat': 'ARMOUR', 'slot': 'HEAD', 'n': {'de': 'Helm'}},
    '70000002': {'kat': 'ARMOUR', 'slot': 'HEAD', 'n': {'de': 'Helm zwei'}},
    '70000003': {'kat': 'WEAPON', 'slot': 'MAIN_HAND', 'n': {'de': 'Bogen'},
                 'w': {'dps': 253.55}},
}


class RatwerteBauTests(unittest.TestCase):
    def baue(self):
        with tempfile.TemporaryDirectory() as ordner:
            ziel = Path(ordner)
            quelle = ziel / 'item-stats.json'
            quelle.write_text(json.dumps(FIXTURE), encoding='utf-8')
            klassen = ziel / 'class-stats.json'
            klassen.write_text(json.dumps(KLASSEN_FIXTURE), encoding='utf-8')
            return build_ratwerte.baue(quelle, KATALOG_FIXTURE,
                                       progressions_path=ziel / 'progressions.json',
                                       class_stats_path=klassen)

    def test_only_catalogue_items_with_values_or_dps_survive(self):
        daten = self.baue()
        # 70000009 fehlt im Katalog, 70000003 hat nur DPS.
        self.assertIn('70000001', daten['items'])
        self.assertNotIn('70000009', daten['items'])
        self.assertIn('70000003', daten['items'])
        self.assertEqual(daten['items']['70000003'][1], [[daten['keys'].index('DPS'), 253.6]])

    def test_zero_values_are_dropped(self):
        daten = self.baue()
        keys = daten['keys']
        werte = {keys[nummer]: wert for nummer, wert in daten['items']['70000001'][1]}
        self.assertNotIn('ICPR', werte)
        self.assertEqual(werte['MORALE'], 900)

    def test_labels_exist_in_all_three_languages(self):
        daten = self.baue()
        for sprache in ('de', 'en', 'fr'):
            namen = daten['labels'][sprache]
            with self.subTest(sprache=sprache):
                self.assertEqual(list(namen), daten['keys'])
        # The client's own ARMOUR label is untranslated; the site's word wins.
        self.assertEqual(daten['labels']['de']['ARMOUR'], 'Rüstung')
        self.assertEqual(daten['labels']['en']['ARMOUR'], 'Armour')
        self.assertEqual(daten['labels']['fr']['ARMOUR'], 'Armure')

    def test_percentage_and_direction_flags(self):
        daten = self.baue()
        self.assertIn('TACTICAL_CRITICAL_MULTIPLIER', daten['prozent'])
        self.assertIn('ALL_SKILL_INDUCTION', daten['niedriger'])
        self.assertNotIn('MORALE', daten['prozent'])
        self.assertNotIn('MORALE', daten['niedriger'])

    def test_written_files_are_valid_javascript(self):
        daten = self.baue()
        with tempfile.TemporaryDirectory() as ordner:
            ziel = Path(ordner)
            build_ratwerte.schreibe(daten, daten_ziel=ziel, web_ziel=ziel)
            for name in ('gegenstand-werte.js', 'gegenstand-filterwerte.js', 'gegenstand-wertarten-de.js',
                         'gegenstand-wertarten-en.js', 'gegenstand-wertarten-fr.js'):
                with self.subTest(name=name):
                    self.assertTrue((ziel / name).is_file())
                    subprocess.run(['node', '--check', str(ziel / name)], check=True)
            inhalt = (ziel / 'gegenstand-werte.js').read_text(encoding='utf-8')
            self.assertIn('window.MQL_GEGENSTAND_WERTE', inhalt)
            payload = json.loads(inhalt.split('window.MQL_GEGENSTAND_WERTE = ', 1)[1].split(';', 1)[0])
            self.assertEqual(payload['stat_curves'], {})
            filterwerte = (ziel / 'gegenstand-filterwerte.js').read_text(encoding='utf-8')
            self.assertIn('window.MQL_GEGENSTAND_FILTERWERTE', filterwerte)



@unittest.skipUnless(WERTE.is_file() and KATALOG.is_file(),
                     'generated data missing (tools/build_ratwerte.py)')
class RatwerteDatenTests(unittest.TestCase):
    """What the built data must hold for the advisor to compare honestly."""

    @classmethod
    def setUpClass(cls):
        cls.daten = json.loads(WERTE.read_text(encoding='utf-8'))
        cls.items = json.loads(KATALOG.read_text(encoding='utf-8'))['items']

    def test_every_index_points_at_a_key(self):
        anzahl = len(self.daten['keys'])
        for ident, eintrag in self.daten['items'].items():
            for nummer, wert in eintrag[1]:
                self.assertLess(nummer, anzahl, ident)
                self.assertIsInstance(wert, (int, float), ident)

    def test_gear_of_the_catalogue_is_covered(self):
        schmuck = {'FINGER', 'EAR', 'WRIST', 'NECK', 'POCKET', 'TOOL', 'CLASS_SLOT', 'BRIDLE'}
        geruest = set()
        for ident, item in self.items.items():
            if item.get('kat') in ('ARMOUR', 'WEAPON', 'LEGENDARY_WEAPON', 'LEGENDARY_WEAPON2'):
                if (item.get('ml') or 0) > 0:
                    geruest.add(ident)
            elif item.get('slot') in schmuck and (item.get('ml') or 0) > 0:
                geruest.add(ident)
        self.assertGreater(len(geruest), 10000)
        abgedeckt = len(geruest & set(self.daten['items']))
        self.assertGreaterEqual(abgedeckt / len(geruest), 0.9,
                                'zu wenige Stücke mit Werten: %d von %d' % (abgedeckt, len(geruest)))

    def test_weapons_carry_dps(self):
        dps = self.daten['keys'].index('DPS')
        geprueft = 0
        for ident, eintrag in self.daten['items'].items():
            item = self.items.get(ident) or {}
            if (item.get('w') or {}).get('dps'):
                self.assertIn(dps, [nummer for nummer, _ in eintrag[1]], ident)
                geprueft += 1
        self.assertGreater(geprueft, 100)

    def test_scale_is_bounded(self):
        # A page that loads this file without asking would be too heavy.
        # The pretty-printed JSON is a build artifact, not sent to visitors.
        # Bound the minified, lazy-loaded JavaScript payload instead.
        script = ROOT / 'web' / 'gegenstand-werte.js'
        self.assertLess(script.stat().st_size, 7 * 1024 * 1024)

    def test_class_primary_stat_comes_from_client_contributions(self):
        from tools.build_ratwerte import klassen_hauptwerte
        priorities = klassen_hauptwerte(build_ratwerte.KLASSEN_STATS)
        self.assertEqual(len(priorities), 12)
        self.assertEqual(priorities['Hunter'], 'AGILITY')
        self.assertEqual(priorities['Lore-master'], 'WILL')

    def test_client_curves_cover_real_scalable_helm(self):
        helm = self.daten['stat_curves'].get('700471D7')
        self.assertTrue(helm, 'Fellgefütterter Helm ohne Client-Statkurven')
        self.assertTrue(all(isinstance(key, int) and isinstance(curve, int)
                            for key, curve in helm))
        self.assertGreater(len(self.daten['progressions']), 0)


if __name__ == '__main__':
    unittest.main()
