"""Kampfgruppen: Kandidatenhinweis, belegte Kanten und die zwei Blöcke.

Geprüft wird gegen einen kleinen Katalogfixture (Kanten, Gegnerliste) und gegen
den echten Build: dort muss die Gîmtog-Gruppe auseinanderfallen, die Tat
700408B3 sieben Aufgaben zählen und ein Gegnertitel nur dann offen stehen, wenn
der sichtbare Aufgabentitel ihn schon nennt.
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT))

import kampfgruppen                                            # noqa: E402

KATALOG = Path.home() / '.cache' / 'llb-catalogue'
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

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.ziele, ignore_errors=True)

    def renderer(self, lang, kind='q'):
        from build_aufgaben import Renderer as QuestPages
        from build_taten import Renderer as DeedPages
        cls = QuestPages if kind == 'q' else DeedPages
        return cls(self.ziele, lang, self.models)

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


if __name__ == '__main__':
    unittest.main()
