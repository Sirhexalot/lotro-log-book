"""Kampfgruppen: Kandidatenhinweis, belegte Kanten und die zwei Blöcke.

Geprüft wird gegen einen kleinen Katalogfixture (Kanten, Gegnerliste) und gegen
den echten Build: dort muss die Gîmtog-Gruppe auseinanderfallen, die Tat
700408B3 sieben Aufgaben zählen und ein Gegnertitel nur dann offen stehen, wenn
der sichtbare Aufgabentitel ihn schon nennt.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT))

import kampfgruppen                                            # noqa: E402

KATALOG = Path(os.environ.get('LLB_CATALOGUE')
               or (Path.home() / '.cache/llb-dist/epic-2026-12-15'
                   if (Path.home() / '.cache/llb-dist/epic-2026-12-15' / 'catalogue.json').is_file()
                   else Path.home() / '.cache/llb-catalogue'))
WEB = ROOT / 'web'

ASSETS = ('index.html', 'style.css', 'gemeinsam.css', 'katalog.css', 'flaeche.css',
          'fakten.css', 'kachel.css', 'hinweis.css', 'knopf.css', 'karte.css',
          'theme-light.css', 'theme.js', 'speicher.js', 'katalog.js')


def _kante(art, von, nach, typ='quest', ziel='mob'):
    return {'from': {'type': typ, 'id': von}, 'to': {'type': ziel, 'id': nach},
            'kind': art, 'attributes': {}, 'source': 'x'}


class FixtureTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)
        katalog = {
            'quests': {'de': [
                {'id': '70000001', 'name': 'Kampfgruppe: A', 'warband_candidate': 'Warband'},
                {'id': '70000002', 'name': 'Keine Gruppe'},
            ], 'en': [], 'fr': []},
            'deeds': {'de': [
                {'id': '70000003', 'name': 'Kampfgruppen: X', 'warband_candidate': 'Warbands'},
            ], 'en': [], 'fr': []},
        }
        (self.folder / 'catalogue.json').write_text(json.dumps(katalog), encoding='utf-8')
        (self.folder / 'mobs.json').write_text(json.dumps({'mobs': {
            '70000010': {'id': 1879048208,
                         'name': {'de': 'A', 'en': 'A', 'fr': 'A'}},
        }}), encoding='utf-8')
        (self.folder / 'edges-de.json').write_text(json.dumps({'edges': [
            _kante('targets', '70000001', '70000010'),
            _kante('targets', '70000002', '70000010'),
            _kante('counts', '70000003', '70000001', typ='deed', ziel='quest'),
        ]}), encoding='utf-8')

    def test_only_candidates_get_a_relation(self):
        daten = kampfgruppen.laden('de', self.folder)
        self.assertEqual(daten['quests'], {
            '70000001': {'ziele': ['70000010'], 'taten': ['70000003']}})
        self.assertEqual(daten['deeds'], {'70000003': {'quests': ['70000001']}})
        self.assertEqual(daten['mobs']['70000010']['de'], 'A')

    def test_missing_catalogue_or_edges_is_empty_not_an_error(self):
        leer = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, leer)
        self.assertEqual(kampfgruppen.laden('de', leer),
                         {'quests': {}, 'deeds': {}, 'mobs': {}})

    def test_leader_is_named_only_when_the_title_already_says_it(self):
        self.assertTrue(kampfgruppen.nennt_gegner('Kampfgruppe: Gîmtog', 'Gîmtog[mn]'))
        self.assertFalse(kampfgruppen.nennt_gegner(
            'Kampfgruppe: Alter Schnapper', 'Alte Schindkröte[m]'))
        self.assertFalse(kampfgruppen.nennt_gegner('', 'Gîmtog'))


class KuratiertTest(unittest.TestCase):
    """Die kuratierte Familie: Felder, Lesarten und die Zeile der Detailseite."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)
        self.katalog = {'quests': {'de': [
            {'id': '70000001', 'name': 'Kampfgruppe: Skútog der Wache',
             'warband_candidate': 'Warband'},
        ], 'en': [], 'fr': []}, 'deeds': {'de': []}}
        (self.folder / 'catalogue.json').write_text(
            json.dumps(self.katalog), encoding='utf-8')
        (self.folder / 'mobs.json').write_text(json.dumps({'mobs': {
            '70000010': {'id': 1879048208,
                         'name': {'de': 'Skútog', 'en': 'Skutog', 'fr': 'Skutog'}},
        }}), encoding='utf-8')
        (self.folder / 'edges-de.json').write_text(json.dumps({'edges': [
            _kante('targets', '70000001', '70000010'),
        ]}), encoding='utf-8')

    def _familie(self, **felder):
        anfuehrer = {
            'id': '70000999',
            'name': {'de': 'Skútog der Wache', 'en': 'Skutog the Guard',
                     'fr': 'Skutog le garde'},
            'area': {'key': 'area:Croftlands:Norcrofts',
                     'labels': {'de': 'Die Norhofen', 'en': 'Norcrofts',
                                'fr': 'Norcrofts'}},
            'quests': ['70000001'],
        }
        anfuehrer.update(felder)
        (self.folder / 'warbands.json').write_text(json.dumps(
            {'schema': 1, 'kind': 'warbands',
             'warbands': {'70000999': anfuehrer}}), encoding='utf-8')
        return anfuehrer

    def _warband(self):
        import build_katalogseiten
        import php_viewmodel
        daten = kampfgruppen.laden('de', self.folder)
        daten['kuratiert'] = kampfgruppen.kuratiert('de', self.folder)
        daten['namen'] = {}
        daten['nennt'] = kampfgruppen.nennt_gegner
        return build_katalogseiten.WORDS['de'], php_viewmodel.warband_context, daten

    def test_family_names_leader_landscape_daily_and_reputation(self):
        self._familie(daily_reset=True, reputation={
            'id': '7002E2B8', 'tier': 4,
            'name': {'de': 'Menschen der Norhofen', 'en': 'Men of the Norcrofts',
                     'fr': 'Hommes des Norcrofts'}})
        familie = kampfgruppen.kuratiert('de', self.folder)
        self.assertEqual(familie['quests']['70000001'], {
            'leiter': 'Skútog der Wache', 'landschaft': 'Die Norhofen',
            'taeglich': True,
            'ruf': {'name': 'Menschen der Norhofen', 'stufe': 4}})
        # Missing deeds and a missing reputation are no entries, not errors.
        self.assertEqual(familie['deeds'], {})
        self.assertEqual(kampfgruppen.kuratiert('en', self.folder)['quests'][
            '70000001']['landschaft'], 'Norcrofts')

    def test_missing_daily_reset_and_missing_reputation_stay_empty(self):
        self._familie()
        eintrag = kampfgruppen.kuratiert('de', self.folder)['quests']['70000001']
        self.assertFalse(eintrag['taeglich'])
        self.assertIsNone(eintrag['ruf'])

    def test_without_the_file_the_family_is_empty_not_an_error(self):
        self.assertEqual(kampfgruppen.kuratiert('de', self.folder),
                         {'quests': {}, 'deeds': {}})

    def test_row_prefers_the_family_leader_then_daily_and_reputation(self):
        self._familie(daily_reset=True, reputation={
            'tier': 4, 'name': {'de': 'Menschen der Norhofen'}})
        w, context, daten = self._warband()
        teile = context(w, 'de', {'i': '70000001',
                                  'n': 'Kampfgruppe: Skútog der Wache'}, daten)
        self.assertEqual([teil['text'] for teil in teile], [
            'Anführer Skútog der Wache', 'Täglich',
            'Ruf: Menschen der Norhofen (Stufe 4)'])

    def test_leader_stays_behind_the_spoiler_rule(self):
        # The family name is not in the visible title; the edge's creature name
        # is, so the fallback keeps the line instead of spoiling a new one.
        self._familie()
        w, context, daten = self._warband()
        teile = context(w, 'de', {'i': '70000001', 'n': 'Kampfgruppe: Skútog'}, daten)
        self.assertEqual([teil['text'] for teil in teile], ['Anführer Skútog'])

    def test_without_family_the_context_is_what_it_was(self):
        w, context, daten = self._warband()
        daten.pop('kuratiert')
        teile = context(w, 'de', {'i': '70000001', 'n': 'Kampfgruppe: Skútog'}, daten)
        self.assertEqual([teil['text'] for teil in teile], ['Anführer Skútog'])


class IndexTest(unittest.TestCase):
    """Die Liste: Zeilen aus der Familie, Kanten als Rückfallebene."""

    def setUp(self):
        self.ziel = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.ziel)
        self.models = {'q': {'70000001': {'i': '70000001', 'n': 'Kampfgruppe: A',
                                          'fk': []}},
                       'd': {'70000002': {'i': '70000002', 'n': 'Kampfgruppen: X',
                                          'fk': []}}}

    def _katalog(self, mit_familie: bool):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder)
        (folder / 'catalogue.json').write_text(json.dumps({
            'quests': {'de': [{'id': '70000001', 'name': 'Kampfgruppe: A',
                               'warband_candidate': 'Warband'}]},
            'deeds': {'de': [{'id': '70000002', 'name': 'Kampfgruppen: X',
                              'warband_candidate': 'Warbands'}]},
        }), encoding='utf-8')
        (folder / 'mobs.json').write_text(json.dumps({'mobs': {
            '70000010': {'id': 1879048208, 'name': {'de': 'A'}}}}),
            encoding='utf-8')
        (folder / 'edges-de.json').write_text(json.dumps({'edges': [
            _kante('targets', '70000001', '70000010'),
            _kante('counts', '70000002', '70000001', typ='deed', ziel='quest'),
        ]}), encoding='utf-8')
        if mit_familie:
            (folder / 'warbands.json').write_text(json.dumps({'warbands': {
                '70000999': {'id': '70000999', 'name': {'de': 'A'},
                             'quests': ['70000001']}}}), encoding='utf-8')
        return folder

    def _rows(self, folder):
        import build_php_data
        (self.ziel / 'de').mkdir(parents=True, exist_ok=True)
        build_php_data.write_kampfgruppen_index(self.ziel, 'de', self.models, {}, folder)
        payload = json.loads((self.ziel / 'de' / 'kampfgruppen-index.json')
                             .read_text(encoding='utf-8'))
        return payload['rows']

    def test_family_rows_win_and_a_missing_deed_makes_no_row(self):
        rows = self._rows(self._katalog(mit_familie=True))
        self.assertEqual([row['id'] for row in rows], ['70000001'])
        self.assertEqual(rows[0]['kind'], 'quest')
        self.assertEqual(sorted(rows[0]), ['areas', 'id', 'kind', 'name',
                                           'regions', 'search'])

    def test_without_the_family_the_candidates_fill_the_rows(self):
        rows = self._rows(self._katalog(mit_familie=False))
        self.assertEqual([row['id'] for row in rows], ['70000001', '70000002'])
        self.assertEqual({row['kind'] for row in rows}, {'quest', 'deed'})


class PageTest(unittest.TestCase):
    """The two blocks as the builders render them, on the real build."""

    @classmethod
    def setUpClass(cls):
        if not (KATALOG / 'catalogue.json').is_file() or not (WEB / 'daten-de.js').is_file():
            raise unittest.SkipTest('catalogue or web data unavailable')
        cls.ziele = Path(tempfile.mkdtemp())
        for name in ASSETS:
            shutil.copy2(WEB / name, cls.ziele / name)
        import build_katalogseiten as katalog
        cls.katalog = katalog
        cls.models = {lang: katalog.load_model(WEB, lang) for lang in katalog.LANGS}
        cls._renderers = {}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.ziele, ignore_errors=True)

    def renderer(self, lang, kind='q'):
        from build_aufgaben import Renderer as QuestPages
        from build_taten import Renderer as DeedPages
        klasse = QuestPages if kind == 'q' else DeedPages
        schluessel = (klasse, lang)
        if schluessel not in self._renderers:
            self._renderers[schluessel] = klasse(self.ziele, lang, self.models)
        return self._renderers[schluessel]

    def test_quest_with_deed_links_the_deed(self):
        quest = self.models['de']['all']['q']['7003F2D0']
        block = self.renderer('de').kampfgruppe(quest)
        self.assertIn('/de/tat/700408B3/', block)
        self.assertIn('Kampfgruppen: Die umherstreifenden Feinde von West-Gondor', block)

    def test_quest_without_deed_shows_no_deed_row(self):
        quest = self.models['de']['all']['q']['70030F81']
        block = self.renderer('de').kampfgruppe(quest)
        self.assertIn('Anführer Dahámab', block)
        self.assertNotIn('/de/tat/', block)

    def test_deed_lists_its_seven_counted_quests(self):
        deed = self.models['de']['all']['d']['700408B3']
        block = self.renderer('de', 'd').kampfgruppen(deed)
        self.assertEqual(block.count('<li>'), 7)
        self.assertIn('/de/aufgabe/7003F2D0/', block)
        self.assertIn('/de/aufgabe/700410E9/', block)

    def test_a_quest_that_is_no_candidate_gets_no_block(self):
        self.assertEqual(self.renderer('de').kampfgruppe(
            {'i': '70000003', 'n': 'Gasthaus'}), '')

    def test_the_two_warbands_of_one_leader_stay_apart(self):
        models = self.models['de']['all']
        erste = models['q']['70034D75']
        zweite = models['q']['70035A7D']
        self.assertIn('Gîmtog', self.renderer('de').kampfgruppe(erste))
        self.assertIn('Gîmtog', self.renderer('de').kampfgruppe(zweite))
        # They share the leader but are two quests; neither names a group id.
        self.assertNotEqual(erste['i'], zweite['i'])

    def test_no_leader_name_that_the_title_hides(self):
        """Spoiler: a creature name never appears before the folded objectives."""
        for lang in ('de', 'en', 'fr'):
            daten = kampfgruppen.laden(lang)
            for ident, eintrag in daten['quests'].items():
                quest = self.models[lang]['all']['q'].get(ident)
                if not quest:
                    continue
                block = self.renderer(lang).kampfgruppe(quest)
                for gegner in eintrag.get('ziele') or []:
                    titel = (daten['mobs'].get(gegner) or {}).get(lang) or ''
                    if titel and not kampfgruppen.nennt_gegner(quest['n'], titel):
                        self.assertNotIn(titel, block, '%s %s' % (lang, ident))

    def _katalog_kopie(self, mit_familie: bool) -> Path:
        """A catalogue folder of symlinks, with or without the family file."""
        import os
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder)
        for name in ('catalogue.json', 'mobs.json', 'edges-de.json',
                     'edges-en.json', 'edges-fr.json'):
            quelle = KATALOG / name
            if quelle.is_file():
                os.symlink(quelle, folder / name)
        if mit_familie:
            kandidaten = kampfgruppen.laden('de', folder)
            anfuehrer = {}
            for nummer, ident in enumerate(sorted(kandidaten['quests'])):
                anfuehrer['7009%04X' % nummer] = {
                    'id': ident, 'name': {'de': 'Anführer %d' % nummer},
                    'area': {'labels': {'de': 'Landschaft'}},
                    'quests': [ident]}
            anfuehrer['7009FFFF'] = {
                'id': '7009FFFF', 'name': {'de': 'Tatenführer'},
                'quests': [], 'deeds': sorted(kandidaten['deeds'])}
            (folder / 'warbands.json').write_text(
                json.dumps({'schema': 1, 'warbands': anfuehrer}), encoding='utf-8')
        return folder

    def _index_zeilen(self, katalog: Path, lang='de') -> list:
        import build_php_data
        ziel = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, ziel)
        (ziel / lang).mkdir(parents=True, exist_ok=True)
        build_php_data.write_kampfgruppen_index(
            ziel, lang, self.models[lang]['all'], self.models[lang]['maps'], katalog)
        payload = json.loads((ziel / lang / 'kampfgruppen-index.json')
                             .read_text(encoding='utf-8'))
        return payload['rows']

    def test_index_without_the_family_keeps_the_104_live_rows(self):
        rows = self._index_zeilen(self._katalog_kopie(False))
        self.assertEqual(len(rows), 104)
        self.assertEqual(sum(1 for row in rows if row['kind'] == 'quest'), 97)
        self.assertEqual(sum(1 for row in rows if row['kind'] == 'deed'), 7)
        for row in rows:
            self.assertEqual(sorted(row), ['areas', 'id', 'kind', 'name',
                                           'regions', 'search'])

    def test_index_from_the_family_keeps_the_same_rows(self):
        ohne = self._index_zeilen(self._katalog_kopie(False))
        mit = self._index_zeilen(self._katalog_kopie(True))
        self.assertEqual(mit, ohne)


if __name__ == '__main__':
    unittest.main()
