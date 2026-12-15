"""The epic story is its own view: catalogue schema-3 stations, cleaned names,
proven places and the published chain model.

It must not depend on the map's catalogue path, and the app must not know its
internals (checked in test_kartenstart).
"""
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANGS = ('de', 'en', 'fr')
MARKER = re.compile(r'^(?:Epos|Episch|Epic|Épique|Epique)\s*[-–—:]', re.I)
VOLUME = re.compile(r'^(?:Band|Vol\.?|Volume)\s+[IVXLCDM0-9]+\s*[,:]', re.I)


def katalog_pfad() -> Path:
    for candidate in (os.environ.get('LLB_CATALOGUE'),
                      Path.home() / '.cache/llb-dist/epic-2026-12-15',
                      Path.home() / '.cache/llb-catalogue'):
        if candidate and (Path(candidate) / 'catalogue.json').is_file():
            data = json.loads((Path(candidate) / 'catalogue.json').read_text(encoding='utf-8'))
            if data.get('schema') == 3:
                return Path(candidate)
    raise unittest.SkipTest('schema-3 catalogue build missing')


def daten(lang: str) -> dict:
    text = (ROOT / 'web' / ('epik-%s.js' % lang)).read_text(encoding='utf-8')
    return json.JSONDecoder().raw_decode(
        text.split('window.MQL_EPIK_DATEN = ', 1)[1])[0]


def karten(lang: str) -> set:
    text = (ROOT / 'web' / ('karten-start-%s.js' % lang)).read_text(encoding='utf-8')
    return {int(karte['idx']) for karte in json.JSONDecoder().raw_decode(
        text.split('window.MQL_KARTEN = ', 1)[1])[0]}


class EpikTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.katalog = katalog_pfad()
        subprocess.run([sys.executable, 'tools/build_epik.py', '--katalog', str(cls.katalog)],
                       cwd=ROOT, check=True, stdout=subprocess.DEVNULL)

    def test_tree_has_ten_groups_and_all_quests(self):
        for lang in LANGS:
            inhalt = daten(lang)
            self.assertEqual(inhalt['karte'], 268437557, lang)
            self.assertEqual(len(inhalt['gruppen']), 10, lang)
            self.assertEqual(sum(len(g['buecher']) for g in inhalt['gruppen']), 61, lang)
            self.assertEqual(len(inhalt['stationen']), 908, lang)
            self.assertEqual(len(inhalt['quests']), 1551, lang)
            ids = []
            for gruppe in inhalt['gruppen']:
                for buch in gruppe['buecher']:
                    ids.extend(inhalt['quests'][qid]['i'] for qid in buch['seiten'])
                    for index in buch['stationen']:
                        station = inhalt['stationen'][index]
                        ids.extend(station['members'])
            self.assertEqual(set(ids), set(inhalt['quests']), lang)

    def test_group_and_book_order_come_from_the_catalogue(self):
        for lang in LANGS:
            gruppen = [gruppe['name'] for gruppe in daten(lang)['gruppen']]
            self.assertEqual(gruppen[:5], ['Band I', 'Band II', 'Band III', 'Band IV', 'Band V']
                             if lang == 'de' else
                             ['Book I', 'Book II', 'Book III', 'Book IV', 'Book V']
                             if lang == 'en' else
                             ['Livre I', 'Livre II', 'Livre III', 'Livre IV', 'Livre V'],
                             lang)
            self.assertEqual(gruppen[5], {'de': 'Vor dem Schatten',
                                          'en': 'Before the Shadow',
                                          'fr': "Avant l'Ombre"}[lang], lang)
            self.assertRegex(gruppen[6],
                             {'de': 'Schwarze Buch', 'en': 'Black Book',
                              'fr': 'livre noir'}[lang])
            bts = daten(lang)['gruppen'][5]
            self.assertEqual(bts.get('start'), 1, lang)
            self.assertEqual([b['kind'] for b in bts['buecher']],
                             ['prologue', 'book', 'book', 'book', 'afterword'], lang)
            self.assertEqual([len(b['stationen']) for b in bts['buecher'][:4]],
                             [6, 11, 8, 12], lang)
            bts_stationen = [daten(lang)['stationen'][index]
                             for buch in bts['buecher'] for index in buch['stationen']]
            self.assertEqual(len(bts_stationen), 37, lang)
            self.assertEqual(sum(1 for s in bts_stationen if s['counts_progress']), 31, lang)
            self.assertEqual(sum(1 for s in bts_stationen if not s['counts_progress']), 6, lang)
            bts_mitglieder = {m for s in bts_stationen for m in s['members']}
            # The two IDs of the Live Feldobar plugin file are crafting guild /
            # festival entries, never Before-the-Shadow progress.
            self.assertFalse({'7005480D', '70032DBA'} & bts_mitglieder, lang)

    def test_names_are_clean(self):
        for lang in LANGS:
            for gruppe in daten(lang)['gruppen']:
                for name in [gruppe['name']] + [buch['name'] for buch in gruppe['buecher']]:
                    self.assertIsNone(MARKER.match(name), (lang, name))
                    self.assertIsNone(VOLUME.match(name), (lang, name))
                    self.assertNotIn('  ', name, (lang, name))

    def test_prologue_books_come_first(self):
        for lang in LANGS:
            for gruppe in daten(lang)['gruppen']:
                if not gruppe['buecher']:
                    continue
                if any(re.match(r'^(?:Prolog|Prologue)', buch['name'], re.I)
                       for buch in gruppe['buecher']):
                    self.assertRegex(gruppe['buecher'][0]['name'],
                                     r'^(?:Prolog|Prologue)', lang)

    def test_places_only_name_real_maps(self):
        for lang in LANGS:
            bekannt = karten(lang)
            mit_ort = 0
            for quest in daten(lang)['quests'].values():
                orte = ([quest['gt']] if quest.get('gt') else []) + (quest.get('t') or [])
                if orte:
                    mit_ort += 1
                for ort in orte:
                    self.assertIn(int(ort[0]), bekannt, (lang, quest.get('n')))
                    self.assertIsInstance(float(ort[1]), float, (lang, quest.get('n')))
                    self.assertIsInstance(float(ort[2]), float, (lang, quest.get('n')))
            self.assertGreater(mit_ort, 500, lang)

    def test_before_the_shadow_prologue_two_is_one_station_with_13_members(self):
        katalog = json.loads((self.katalog / 'catalogue.json').read_text(encoding='utf-8'))
        raw = next(s for s in katalog['epic_stations']
                   if s['id'] == 'epic:before-the-shadow:prologue:2')
        self.assertEqual(len(raw['members']), 13)
        self.assertFalse(raw['counts_progress'])
        for lang in LANGS:
            inhalt = daten(lang)
            bts = next(g for g in inhalt['gruppen'] if g.get('start'))
            prolog = bts['buecher'][0]
            treffer = [index for index in prolog['stationen']
                       if inhalt['stationen'][index]['id'] == 'epic:before-the-shadow:prologue:2']
            self.assertEqual(len(treffer), 1, lang)
            station = inhalt['stationen'][treffer[0]]
            self.assertEqual(len(station['members']), 13, lang)
            self.assertFalse(station['counts_progress'], lang)
            # All 13 members point at that one station; the view renders one row.
            rows = [q for q in inhalt['quests'].values() if q.get('si') == treffer[0]]
            self.assertEqual(len(rows), 13, lang)

    def test_every_station_member_and_implication_is_resolvable(self):
        for lang in LANGS:
            inhalt = daten(lang)
            ids = set(inhalt['quests'])
            seen = set()
            for index, station in enumerate(inhalt['stationen']):
                self.assertTrue(station['members'], (lang, station['id']))
                self.assertTrue(set(station['members']) <= ids, (lang, station['id']))
                self.assertTrue(all(0 <= ziel < index for ziel in station['implies']),
                                (lang, station['id'], station['implies']))
                self.assertNotIn(station['id'], seen)
                seen.add(station['id'])
            # Side entries never become a station and never carry a station id.
            for qid, row in inhalt['quests'].items():
                if row.get('ro') == 'side':
                    self.assertNotIn('si', row, (lang, qid))

    def test_release_refuses_a_build_without_the_epic_data(self):
        release = (ROOT / 'tools' / 'build_release.py').read_text(encoding='utf-8')
        guard = release.split('def pruefen(', 1)[1].split('\ndef ', 1)[0]
        self.assertIn("'epik.js'", guard)
        self.assertIn("'epik-kapitel.js'", guard)
        self.assertIn("'epik.css'", guard)
        self.assertIn("('epik-%s.js' % sprache)", guard)
        for lang in LANGS:
            self.assertTrue((ROOT / 'web' / ('epik-%s.js' % lang)).is_file(), lang)


if __name__ == '__main__':
    unittest.main()
