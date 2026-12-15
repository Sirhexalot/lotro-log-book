"""Consistency of the optional map layers (tools/build_kartenebenen.py output).

The generator needs the client's lore data, so these checks run against the
files it wrote into web/. They fail loudly on a half-written export: a map that
the overview lists without its layer file, layer numbers that do not match the
panel order, points outside their own map frame, or plants that repeat a
crafting spot of the resource layer.
"""
import json
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'
SPRACHEN = ('de', 'en', 'fr')
EBENEN = ['pflanzen', 'tiere', 'gegner', 'truhen', 'funde', 'innenkarten',
          'personen', 'marksteine', 'lagerfeuer']


def weltkarten():
    """Map ids with a landscape frame; room layers store percentages instead."""
    daten = json.loads((ROOT / 'daten' / 'karten.json').read_text(encoding='utf-8'))
    return {int(eintrag['idx']) for eintrag in daten}


def lies(sprache):
    datei = WEB / ('kartenebenen-%s.js' % sprache)
    if not datei.is_file():
        raise unittest.SkipTest('keine Kartenebenen – tools/build_kartenebenen.py zuerst')
    text = datei.read_text(encoding='utf-8')
    return json.loads(text[text.index('{'):text.rindex(';')])


def uebersicht():
    datei = WEB / 'kartenebenen-uebersicht.js'
    if not datei.is_file():
        raise unittest.SkipTest('keine Übersicht – tools/build_kartenebenen.py zuerst')
    text = datei.read_text(encoding='utf-8')
    return json.loads(text[text.index('{'):text.rindex(';')])


def karte(name):
    datei = WEB / 'kartenebenen' / ('%s.js' % name)
    if not datei.is_file():
        raise unittest.SkipTest('keine Ebenendaten – tools/build_kartenebenen.py zuerst')
    text = datei.read_text(encoding='utf-8')
    return json.loads(text[text.index('['):text.rindex(';')])


class KartenebenenTests(unittest.TestCase):
    def test_every_language_names_the_same_layers_and_kinds(self):
        de = lies('de')
        self.assertEqual([e[1] for e in de['e']], EBENEN)
        for sprache in SPRACHEN:
            daten = lies(sprache)
            self.assertEqual([e[0] for e in daten['e']], [e[0] for e in de['e']], sprache)
            self.assertEqual([k[0] for k in daten['k']], [k[0] for k in de['k']], sprache)
            self.assertEqual(len(daten['k']), len(de['k']), sprache)
            for eintrag in daten['k']:
                self.assertTrue(eintrag[1], (sprache, eintrag[0]))

    def test_every_room_with_a_picture_has_a_name(self):
        """A vendor page links a room directly; the map app needs its title.

        Layer names `k` only cover marker kinds and entrance targets, so a room
        without an entrance would open untitled. `r` names every room the client
        has a picture of, in all three languages.
        """
        de = lies('de')
        self.assertTrue(de['r'], 'Raumnamen fehlen')
        for kennung, name in de['r'].items():
            self.assertTrue(name.strip(), kennung)
            self.assertTrue((WEB.parent / 'webp' / 'de' / ('%s.webp' % kennung)).is_file(),
                            'Raum %s hat kein Kartenbild' % kennung)
        for sprache in SPRACHEN:
            daten = lies(sprache)
            self.assertEqual(sorted(daten['r']), sorted(de['r']), sprache)
            for kennung, name in daten['r'].items():
                self.assertTrue(name.strip(), (sprache, kennung))
        # The room a vendor stands in without an entrance is named, not silent.
        self.assertIn('1879092134', de['r'])
        self.assertNotIn('1879092134', [str(k) for k, _ in de['k']])

    def test_required_dungeon_traits_are_localized(self):
        de = lies('de')
        if not de.get('d'):
            self.skipTest('keine Dungeon-Bedingungen im Kartenstand')
        for sprache in SPRACHEN:
            daten = lies(sprache)['d']
            self.assertEqual(sorted(daten), sorted(de['d']), sprache)
            self.assertTrue(all(name.strip() for name in daten.values()), sprache)
        if '1879124351' in de['d']:
            self.assertEqual(de['d']['1879124351'], 'Erkunder der Tiefen')
            self.assertEqual(lies('en')['d']['1879124351'], 'Seeker of Deep Places')
            self.assertNotIn('${', lies('fr')['d']['1879124351'])

    def test_every_listed_map_has_its_layer_files(self):
        de = lies('de')
        self.assertEqual([k[0] for k in de['k']], sorted(k[0] for k in de['k']))
        for kennung, paare in de['m']:
            self.assertTrue(paare, kennung)
            for nummer, anzahl in paare:
                self.assertLess(nummer, len(EBENEN), kennung)
                self.assertGreater(anzahl, 0, kennung)
                datei = WEB / 'kartenebenen' / ('%s-%s.js' % (kennung, EBENEN[nummer]))
                self.assertTrue(datei.is_file(), datei.name)
                self.assertEqual(len(karte('%s-%s' % (kennung, EBENEN[nummer]))), anzahl, datei.name)

    def test_overview_lists_the_landscapes_only(self):
        de = lies('de')
        kurz = uebersicht()
        self.assertEqual([e[1] for e in kurz['e']], EBENEN)
        raeume = {int(k) for k in de['i']}
        self.assertTrue(raeume, 'Raumkarten gehören in die Sprachdatei')
        self.assertFalse(any(int(k) in raeume for k, _ in kurz['m']),
                         'die Übersicht ist die Datei des Landschaftsfilters')
        alle = {int(k): p for k, p in de['m']}
        for kennung, paare in kurz['m']:
            self.assertEqual(paare, alle[int(kennung)], kennung)
        self.assertGreater(len(alle), len(kurz['m']))

    def test_landscape_points_stay_inside_their_map_frame(self):
        rahmen = {int(e['idx']): e for e in
                  json.loads((ROOT / 'daten' / 'karten.json').read_text(encoding='utf-8'))}
        de = lies('de')
        typen = len(de['k'])
        raeume = {int(k) for k in de['i']}
        for kennung, paare in de['m'][::40]:
            if int(kennung) in raeume or int(kennung) not in rahmen:
                continue
            eintrag = rahmen[int(kennung)]
            for nummer, _anzahl in paare:
                punkte = karte('%s-%s' % (kennung, EBENEN[nummer]))
                for lat, lon, art in punkte[:80]:
                    self.assertLess(art, typen, kennung)
                    self.assertGreaterEqual(lat, eintrag['south'] - 1, kennung)
                    self.assertLessEqual(lat, eintrag['north'] + 1, kennung)
                    self.assertGreaterEqual(lon, eintrag['west'] - 1, kennung)
                    self.assertLessEqual(lon, eintrag['east'] + 1, kennung)

    def test_room_points_are_pin_percentages(self):
        """A room layer must land on its exported picture, never on a world map."""
        de = lies('de')
        raeume = {int(k) for k in de['i']}
        paare = {int(kennung): paare for kennung, paare in de['m']}
        geprueft = 0
        for kennung in sorted(raeume):
            for nummer, _anzahl in paare.get(kennung, []):
                self.assertNotEqual(EBENEN[nummer], 'innenkarten', kennung)
                for x, y, art in karte('%s-%s' % (kennung, EBENEN[nummer]))[:20]:
                    self.assertGreaterEqual(x, 0, kennung)
                    self.assertLessEqual(x, 100, kennung)
                    self.assertGreaterEqual(y, 0, kennung)
                    self.assertLessEqual(y, 100, kennung)
                    geprueft += 1
                if geprueft > 2000:
                    return
        self.assertGreater(geprueft, 0, 'keine Innenraumpunkte erzeugt')

    def test_milestones_and_camp_sites_are_world_places(self):
        """Class 804 is a regular pin only for a world placement.

        A position in a content layer belongs to one game phase, and an interior
        coordinate has no landscape frame; the generator drops both. The three
        language files name the two kinds with the game's own words.
        """
        de = lies('de')
        rahmen = {int(e['idx']): e for e in
                  json.loads((ROOT / 'daten' / 'karten.json').read_text(encoding='utf-8'))}
        raeume = {int(k) for k in de['i']}
        for sprache, markstein, lagerfeuer in (
                ('de', 'Markstein', 'Lagerfeuerstätte'),
                ('en', 'Milestone', 'Camp Site Fire'),
                ('fr', 'Point de repère', 'Feu de camp')):
            namen = dict(lies(sprache)['k'])
            self.assertEqual(namen[1879063371], markstein, sprache)
            self.assertEqual(namen[1879089870], lagerfeuer, sprache)
        gesehen = {}
        for kennung, paare in de['m']:
            for nummer, anzahl in paare:
                ebene = EBENEN[nummer]
                if ebene not in ('marksteine', 'lagerfeuer'):
                    continue
                self.assertNotIn(int(kennung), raeume, kennung)
                eintrag = rahmen[int(kennung)]
                punkte = karte('%s-%s' % (kennung, ebene))
                self.assertEqual(len(punkte), anzahl, kennung)
                for lat, lon, art in punkte:
                    self.assertLess(art, len(de['k']), kennung)
                    self.assertGreaterEqual(lat, eintrag['south'] - 1, kennung)
                    self.assertLessEqual(lat, eintrag['north'] + 1, kennung)
                    self.assertGreaterEqual(lon, eintrag['west'] - 1, kennung)
                    self.assertLessEqual(lon, eintrag['east'] + 1, kennung)
                gesehen[ebene] = gesehen.get(ebene, 0) + len(punkte)
        self.assertGreater(gesehen.get('marksteine', 0), 0)
        self.assertGreater(gesehen.get('lagerfeuer', 0), 0)
        katalog = Path(os.environ.get('LLB_CATALOGUE')
                       or Path.home() / '.cache' / 'llb-catalogue') / 'milestones.json'
        if not katalog.is_file():
            return
        rohdaten = json.loads(katalog.read_text(encoding='utf-8'))
        welt, phase = set(), set()
        for eintrag in rohdaten['milestones']:
            for punkt in eintrag['positions']:
                schluessel = (eintrag['kind'], round(punkt['latitude'], 2),
                              round(punkt['longitude'], 2))
                if punkt.get('layer') == 0 and punkt.get('cell') == '00000000':
                    welt.add(schluessel)
                else:
                    phase.add(schluessel)
        gezeichnet = set()
        for kennung, paare in de['m']:
            for nummer, _anzahl in paare:
                if EBENEN[nummer] == 'marksteine':
                    art = 'milestone'
                elif EBENEN[nummer] == 'lagerfeuer':
                    art = 'camp_site'
                else:
                    continue
                for lat, lon, _ in karte('%s-%s' % (kennung, EBENEN[nummer])):
                    gezeichnet.add((art, round(lat, 2), round(lon, 2)))
        self.assertLessEqual(gezeichnet, welt, sorted(gezeichnet - welt)[:5])
        self.assertFalse(gezeichnet & (phase - welt),
                         'Standort einer Inhaltsebene als regulärer Pin')

    def test_plants_do_not_repeat_a_crafting_spot(self):
        """The agreed rule: what the resource layer already shows is not shown twice."""
        de = lies('de')
        for kennung, paare in de['m']:
            if not any(nummer == EBENEN.index('pflanzen') for nummer, _ in paare):
                continue
            roh = ROOT / 'daten' / 'vorkommen' / ('%s.json' % kennung)
            if not roh.is_file():
                continue
            belegt = {(round(p[0] / 0.05), round(p[1] / 0.05))
                      for p in json.loads(roh.read_text(encoding='utf-8'))}
            for lat, lon, _art in karte('%s-pflanzen' % kennung):
                self.assertNotIn((round(lat / 0.05), round(lon / 0.05)), belegt, kennung)

    def test_category_72_splits_chests_from_other_finds(self):
        de = lies('de')
        truhen_index = EBENEN.index('truhen')
        funde_index = EBENEN.index('funde')
        truhen = set()
        funde = set()
        for kennung, paare in de['m']:
            for nummer, _anzahl in paare:
                if nummer == truhen_index:
                    truhen.update(p[2] for p in karte('%s-truhen' % kennung))
                elif nummer == funde_index:
                    funde.update(p[2] for p in karte('%s-funde' % kennung))
        muster = {
            'de': re.compile(r'truhe|kiste|schatulle|kassette|koffer|vorratskiste', re.I),
            'en': re.compile(r'chest|coffer|strongbox|casket|crate|locker|box|\bcache\b', re.I),
            'fr': re.compile(r'coffre|coffret|cassette|caisse|casier|bo[iî]te|\bcache\b', re.I),
        }
        self.assertTrue(truhen)
        self.assertTrue(funde)
        namen = {
            sprache: [eintrag[1] for eintrag in lies(sprache)['k']]
            for sprache in SPRACHEN
        }
        for art in truhen | funde:
            ist_truhe = any(
                muster[sprache].search(namen[sprache][art])
                for sprache in SPRACHEN
            )
            self.assertEqual(art in truhen, ist_truhe, {s: namen[s][art] for s in SPRACHEN})
            self.assertNotIn(art, funde & truhen)

    def test_bree_map_has_optional_interior_entrances(self):
        """The Bree sub-map is the interior-transition example in the map app."""
        de = lies('de')
        paare = {int(kennung): paare for kennung, paare in de['m']}
        innen_index = EBENEN.index('innenkarten')
        # The neutral door table keeps every note the client has; Bree carries 46
        # entrance spots (Companion's older export listed 33).
        self.assertGreaterEqual(dict(paare[268437716])[innen_index], 33)
        self.assertGreaterEqual(len(karte('268437716-innenkarten')), 33)


class ReisepunktZeichenTests(unittest.TestCase):
    """The old map signs 55/57 are their own switches now, not Kartenzeichen."""

    def test_map_notes_no_longer_carry_milestones_or_camp_sites(self):
        for sprache in SPRACHEN:
            datei = WEB / ('notizen-%s.js' % sprache)
            if not datei.is_file():
                raise unittest.SkipTest('keine notizen-%s.js – build_notizen.py zuerst' % sprache)
            text = datei.read_text(encoding='utf-8')
            daten = json.loads(text[text.index('{'):text.rindex(';')])
            codes = [eintrag[0] for eintrag in daten['k']]
            self.assertEqual(len(codes), 21, sprache)
            self.assertNotIn(55, codes, sprache)
            self.assertNotIn(57, codes, sprache)
            self.assertFalse(any(punkt[3] in (55, 57) for punkt in daten['p']), sprache)


class MapPageTests(unittest.TestCase):
    """The filter panel, the loader and the texts have to agree."""

    def test_map_page_has_the_groups_and_the_loader(self):
        seite = (WEB / 'index.html').read_text(encoding='utf-8')
        self.assertIn('id="notizen-liste"', seite)
        self.assertIn('id="legende-ebenen"', seite)
        self.assertNotRegex(seite, r'<ul id="notizen-liste"')
        js = (WEB / 'app.js').read_text(encoding='utf-8')
        for name in ('kartenebenen-uebersicht.js', 'kartenebenen-', 'ebenenListeBauen',
                     'ebenen-zeile', 'zeichneEbenen'):
            self.assertIn(name, js)

    def test_every_layer_has_its_texts_in_three_languages(self):
        import json
        katalog = {lang: json.loads((ROOT / 'i18n' / ('%s.json' % lang)).read_text(encoding='utf-8'))['texte']
                   for lang in ('de', 'en', 'fr')}
        for schluessel in ('notizen_gruppe', 'ebene_hinweis',
                           'ebene_titel', 'legende_ebenen',
                           'ebene_pflanzen', 'ebene_tiere', 'ebene_gegner',
                           'ebene_truhen', 'ebene_funde', 'ebene_innenkarten',
                           'ebene_personen', 'ebene_marksteine', 'ebene_lagerfeuer'):
            for lang, texte in katalog.items():
                self.assertIn('app.' + schluessel, texte, '%s/%s' % (lang, schluessel))

    def test_only_the_map_signs_form_a_group(self):
        """A collapsible group around a single switch hides it. Only the 25 map
        signs collapse; every layer is a plain row."""
        js = (WEB / 'app.js').read_text(encoding='utf-8')
        self.assertNotIn("gruppe.setAttribute('data-ebene'", js)
        self.assertIn("zeile.setAttribute('data-ebene'", js)

    def test_layers_start_off(self):
        js = (WEB / 'app.js').read_text(encoding='utf-8')
        muster = re.search(r'EBENEN\.forEach\(function \(ebene\) \{ ebenenAn\[ebene\.id\] = false; \}\);', js)
        self.assertIsNotNone(muster)


if __name__ == '__main__':
    unittest.main()
