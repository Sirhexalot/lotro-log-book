"""Reisedaten: exported from the game files, checked against known examples."""
import collections
import json
from pathlib import Path
import unittest

from build_reise import skill_knoten

DATEN = Path(__file__).resolve().parents[1] / 'daten'
SPRACHEN = ('de', 'en', 'fr')


def lade(sprache):
    return json.loads((DATEN / ('reise-%s.json' % sprache)).read_text(encoding='utf-8'))


def lade_seite(sprache):
    """What the page really loads: build_reise.py adds regions and maps."""
    text = (DATEN.parent / 'web' / ('reise-%s.js' % sprache)).read_text(encoding='utf-8')
    return json.loads(text[text.index('{', text.index('=')):text.rindex(';')])


def station(inhalt, name):
    """One station by name. A name used twice resolves to the busiest counter."""
    treffer = [k for k in inhalt['knoten'] if k['n'] == name]
    if not treffer:
        raise AssertionError('Station fehlt: %s' % name)
    if len(treffer) == 1:
        return treffer[0]
    zahl = collections.Counter(s['von'] for s in inhalt['strecken'])
    return max(treffer, key=lambda k: (zahl[k['id']], k['id']))


class ReiseDatenTest(unittest.TestCase):
    def test_every_language_has_the_same_network(self):
        daten = {sprache: lade(sprache) for sprache in SPRACHEN}
        for sprache, inhalt in daten.items():
            self.assertEqual(inhalt['sprache'], sprache)
            self.assertGreater(len(inhalt['knoten']), 300, sprache)
            self.assertGreater(len(inhalt['strecken']), 4000, sprache)
            self.assertGreater(len(inhalt['skills']), 250, sprache)
        anzahl = {(len(i['knoten']), len(i['strecken']), len(i['skills'])) for i in daten.values()}
        self.assertEqual(len(anzahl), 1)
        knotenmengen = [frozenset(k['id'] for k in i['knoten']) for i in daten.values()]
        self.assertEqual(len(set(knotenmengen)), 1)

    def test_route_ends_exist_and_are_plausible(self):
        for sprache in SPRACHEN:
            inhalt = lade(sprache)
            knoten = {k['id'] for k in inhalt['knoten']}
            for strecke in inhalt['strecken']:
                self.assertIn(strecke['von'], knoten)
                self.assertIn(strecke['nach'], knoten, 'Ziel muss eine Station sein')
                self.assertNotEqual(strecke['von'], strecke['nach'])
                if strecke['kosten'] is not None:
                    self.assertGreaterEqual(strecke['kosten'], 0)
                    self.assertLess(strecke['kosten'], 100000)
                if strecke['stufe'] is not None:
                    self.assertGreater(strecke['stufe'], 0)
                    self.assertLessEqual(strecke['stufe'], 160)

    def test_known_stables_and_prices(self):
        inhalt = lade('de')
        for name in ('Michelbinge', 'Südbree', 'Westbree', 'Udûn-Brückenkopf'):
            station(inhalt, name)
        ziele = {(s['von'], s['nach']) for s in inhalt['strecken']}
        michel = station(inhalt, 'Michelbinge')['id']
        celondim = station(inhalt, 'Celondim')['id']
        bockland = station(inhalt, 'Bockland')['id']
        westbree = station(inhalt, 'Westbree')['id']
        self.assertIn((michel, bockland), ziele)
        self.assertIn((celondim, westbree), ziele)

    def test_south_bree_does_not_inherit_neighbourhood_stable_routes(self):
        inhalt = lade('de')
        suedbree = station(inhalt, 'Südbree')
        anwohner = station(inhalt, 'Ansässiger Stallmeister')
        estolad = '1879395116'
        magh_ashtu = '1879357199'
        kanten = {(s['von'], s['nach']) for s in inhalt['strecken']}

        self.assertEqual(suedbree['id'], '1879072572')
        self.assertEqual(anwohner['id'], '1879399380')
        self.assertEqual({a['n'] for a in suedbree['anbieter']}, {'Bert Goldblatt'})
        self.assertEqual(suedbree['knoten'], ['1879072572'])
        # The neighbourhood counter is registered at several places; it is no
        # town stable and must not be pinned to one of its entrances.
        self.assertTrue(anwohner['netz'])
        self.assertIn((suedbree['id'], magh_ashtu), kanten)
        self.assertNotIn((suedbree['id'], estolad), kanten)
        self.assertIn((anwohner['id'], estolad), kanten)

    def test_the_planned_way_uses_only_counters_that_sell_it(self):
        """The settlement network node is no stop; the way goes over real counters.

        Südbree does not sell Estolad Lân. The planner must not hop through the
        neighbourhood counter, whose tickets no single counter offers.
        """
        inhalt = lade('de')
        knoten = {k['id']: k for k in inhalt['knoten']}
        nach_name = {k['n']: k['id'] for k in inhalt['knoten']}
        kanten = {}
        for strecke in inhalt['strecken']:
            if knoten[strecke['von']].get('netz') or knoten[strecke['nach']].get('netz'):
                continue
            kanten.setdefault(strecke['von'], []).append(strecke['nach'])
        start, ziel = nach_name['Südbree'], nach_name['Estolad Lân']
        gesehen, rand = {start: None}, [start]
        while rand:
            neu = []
            for knoten_id in rand:
                for naechster in kanten.get(knoten_id, []):
                    if naechster in gesehen:
                        continue
                    gesehen[naechster] = knoten_id
                    neu.append(naechster)
            rand = neu
        self.assertIn(ziel, gesehen, 'Estolad Lân ist über echte Theken erreichbar')
        kette, lauf = [], ziel
        while lauf is not None:
            kette.append(knoten[lauf]['n'])
            lauf = gesehen[lauf]
        kette.reverse()
        self.assertEqual(kette, ['Südbree', 'Osgiliath', 'Estolad Lân'])
        self.assertNotIn('Ansässiger Stallmeister', kette)

    def test_every_route_names_the_counter_that_sells_it(self):
        for sprache in SPRACHEN:
            inhalt = lade(sprache)
            knoten = {k['id']: k for k in inhalt['knoten']}
            for strecke in inhalt['strecken']:
                self.assertIn('anbieter', strecke, (sprache, strecke))
                self.assertIn(strecke['anbieter'], knoten[strecke['von']]['knoten'],
                              (sprache, strecke['von'], strecke['n']))

    def test_every_route_names_the_masters_that_sell_it(self):
        for sprache in SPRACHEN:
            inhalt = lade(sprache)
            self.assertTrue(any(s.get('meister') for s in inhalt['strecken']), sprache)
            for strecke in inhalt['strecken']:
                if strecke.get('meister'):
                    self.assertIsInstance(strecke['meister'], list)
                    self.assertTrue(all(name.strip() for name in strecke['meister']), strecke)
        de = lade('de')
        jax = station(de, 'Jax Phanâl')
        kanten = [s for s in de['strecken']
                  if s['von'] == jax['id'] and s['n'] == 'Khûtra']
        self.assertTrue(any('Stallmeisterin' in (s.get('meister') or []) for s in kanten))

    def test_a_place_names_its_counters_when_they_differ(self):
        inhalt = lade('de')
        anbieter = {k['n']: {a['n'] for a in k['anbieter']} for k in inhalt['knoten']}
        self.assertEqual(anbieter['Ställe in Bruchtal'],
                         {'Ladrochan', 'Helfer des Stallmeisters'})
        self.assertIn('Sûg-Nidar-Entdeckerin', anbieter['Urmâkh'])
        self.assertIn('Sûg-Nidar-Entdecker', anbieter['Ub Nishir'])
        self.assertIn('Sûg-Nidar-Entdeckerin', anbieter['Malgâma'])
        self.assertEqual(anbieter['Jax Phanâl'], {'Hafenmeister', 'Stallmeisterin'})
        self.assertEqual(anbieter['Wulfs Kluft (Aussichtspunkt)'],
                         {'Reservepferd', 'Gwin'})
        # The housing counter keeps its own offer instead of bleeding into a town.
        self.assertNotIn('Stallmeister', anbieter['Südbree'])

    def test_network_counter_is_not_pinned_to_one_entrance(self):
        """A counter registered at several places has no single spot on a map."""
        for sprache in SPRACHEN:
            inhalt = lade_seite(sprache)
            netz = [k for k in inhalt['knoten'] if k.get('netz')]
            self.assertTrue(netz, sprache)
            for ort in netz:
                self.assertIsNone(ort['karte'], (sprache, ort['n']))
                self.assertIn('region', ort)

    def test_swift_and_slow_are_separate_routes(self):
        inhalt = lade('de')
        udun = next(k for k in inhalt['knoten'] if k['n'] == 'Udûn-Brückenkopf')
        strecken = [s for s in inhalt['strecken'] if s['von'] == udun['id']]
        self.assertTrue(any(s['schnell'] for s in strecken))
        self.assertTrue(any(not s['schnell'] for s in strecken))
        schnell = next(s for s in strecken if s['schnell'])
        langsam = next(s for s in strecken if not s['schnell'])
        self.assertGreater(schnell['kosten'], langsam['kosten'])

    def test_names_are_translated(self):
        de, en, fr = lade('de'), lade('en'), lade('fr')
        ids = {k['id']: k['n'] for k in de['knoten']}
        englisch = {k['id']: k['n'] for k in en['knoten']}
        franzoesisch = {k['id']: k['n'] for k in fr['knoten']}
        self.assertGreater(len([i for i in ids if ids[i] != englisch[i]]), 100)
        self.assertGreater(len([i for i in ids if ids[i] != franzoesisch[i]]), 100)
        self.assertTrue(any(ids[i] == 'Michelbinge' and englisch[i] == 'Michel Delving' for i in ids))

    def test_travel_skills_cover_classes_and_kinds(self):
        inhalt = lade('de')
        arten = {s['art'] for s in inhalt['skills']}
        self.assertLessEqual({'guide', 'muster', 'return'}, arten)
        namen = {s['n'] for s in inhalt['skills']}
        self.assertIn('Führer nach Bree', namen)
        # Warden ports are called "Appell" in the German client.
        self.assertTrue(any('Appell' in n for n in namen), 'Wächter-Ports fehlen')

    def test_the_network_connects_distant_regions(self):
        """A route the player would actually ask for: Shire to Mordor."""
        inhalt = lade('de')
        nach_name = {k['n']: k['id'] for k in inhalt['knoten']}
        kanten = {}
        for strecke in inhalt['strecken']:
            kanten.setdefault(strecke['von'], []).append(strecke['nach'])

        def weg(von, nach, grenze=12):
            gesehen = {von: None}
            rand = [von]
            for _ in range(grenze):
                naechste = []
                for knoten in rand:
                    for ziel in kanten.get(knoten, []):
                        if ziel in gesehen:
                            continue
                        gesehen[ziel] = knoten
                        if ziel == nach:
                            schritte, lauf = 0, ziel
                            while gesehen[lauf] is not None:
                                schritte += 1
                                lauf = gesehen[lauf]
                            return schritte
                        naechste.append(ziel)
                rand = naechste
            return None

        self.assertIsNotNone(weg(nach_name['Michelbinge'], nach_name['Udûn-Brückenkopf']))
        self.assertIsNotNone(weg(nach_name['Celondim'], nach_name['Edoras']))

        # The game's network really has separate clusters: King's Gondor, boats and
        # a few instance-locked stables do not connect to the mainland. The planner
        # says so instead of inventing a route, so the test only guards the main net.
        alle = {k['id'] for k in inhalt['knoten']}
        erreicht, rand = {nach_name['Südbree']}, [nach_name['Südbree']]
        while rand:
            neu = [z for k in rand for z in kanten.get(k, []) if z not in erreicht]
            erreicht.update(neu)
            rand = neu
        self.assertGreater(len(erreicht), 300)
        self.assertGreater(len((alle - erreicht)), 20, 'Cluster sollten bestehen bleiben, nicht verschwinden')

    def test_class_ports_point_at_real_stations(self):
        inhalt = lade('de')
        knoten = {k['id'] for k in inhalt['knoten']}
        ports = [s for s in inhalt['skills'] if s['art'] in ('guide', 'muster') and s.get('knoten')]
        self.assertGreater(len(ports), 20)
        for port in ports:
            self.assertIn(port['knoten'], knoten)

    def test_annak_class_ports_are_built_for_every_language(self):
        for sprache in SPRACHEN:
            ports = {s['id']: s for s in lade_seite(sprache)['skills']}
            self.assertEqual(ports['1879410033']['knoten'], '1879409830', sprache)
            self.assertEqual(ports['1879410034']['knoten'], '1879409830', sprache)

    def test_skill_destination_is_only_inferred_from_unique_station_name(self):
        englische_stationen = lade('en')['knoten']
        skills = [
            {'ziel': 'Guide to Annâk-khurfu', 'knoten': None},
            {'ziel': 'Muster in Annâk-khurfu', 'knoten': None},
            {'ziel': 'Guide to Annâk-khurfu', 'knoten': 'existing'},
            {'ziel': 'Guide to ambiguous', 'knoten': None},
        ]
        skill_knoten(skills, englische_stationen + [
            {'id': 'duplicate-one', 'n': 'Ambiguous'},
            {'id': 'duplicate', 'n': 'Ambiguous'},
        ])
        self.assertEqual(skills[0]['knoten'], '1879409830')
        self.assertEqual(skills[1]['knoten'], '1879409830')
        self.assertEqual(skills[2]['knoten'], 'existing')
        self.assertIsNone(skills[3]['knoten'])

    def test_every_map_the_page_draws_exists_as_an_image(self):
        for sprache in SPRACHEN:
            inhalt = lade_seite(sprache)
            self.assertTrue(inhalt['karten'], sprache)
            self.assertEqual(len([k for k in inhalt['karten'] if k.get('welt')]), 1, sprache)
            for karte in inhalt['karten']:
                self.assertTrue(karte['nm'].strip(), (sprache, karte))
                bild = Path(__file__).resolve().parents[1] / 'webp' / sprache / karte['bild']
                self.assertTrue(bild.is_file(), (sprache, bild))

    def test_stations_know_their_region_and_their_map(self):
        """A marker must lie inside the frame of the map it is drawn on."""
        for sprache in SPRACHEN:
            inhalt = lade_seite(sprache)
            karten = {k['i']: k for k in inhalt['karten']}
            ohne_karte = 0
            for ort in inhalt['knoten']:
                self.assertIn('region', ort, ort['n'])
                if ort.get('karte') is None:
                    ohne_karte += 1
                    continue
                karte = karten.get(ort['karte'])
                self.assertIsNotNone(karte, (sprache, ort['n']))
                self.assertTrue(karte['w'] <= ort['lon'] <= karte['o'], (ort['n'], karte['nm']))
                self.assertTrue(karte['s'] <= ort['lat'] <= karte['no'], (ort['n'], karte['nm']))
            # Only a handful of interior places have no map with a frame.
            self.assertLess(ohne_karte, 15, (sprache, ohne_karte))

    def test_known_station_sits_on_the_expected_map(self):
        inhalt = lade_seite('de')
        karten = {k['i']: k for k in inhalt['karten']}
        suedbree = next(k for k in inhalt['knoten'] if k['n'] == 'Südbree')
        self.assertEqual(karten[suedbree['karte']]['nm'], 'Bree')
        udun = next(k for k in inhalt['knoten'] if k['n'] == 'Udûn-Brückenkopf')
        self.assertEqual(karten[udun['karte']]['nm'], 'Udûn')

    def test_display_groups_do_not_replace_travel_map_ids(self):
        expected = {
            'de': (268448407, 'Ost-Rohan', 'Die Steppe'),
            'en': (268448407, 'East Rohan', 'The Wold'),
            'fr': (268448407, 'Rohan oriental', 'Le Plateau'),
        }
        for lang, (ident, group, name) in expected.items():
            page = lade_seite(lang)
            maps = {int(row['i']): row for row in page['karten']}
            self.assertEqual(maps[ident]['i'], ident)
            self.assertEqual(maps[ident]['gruppe'], group)
            self.assertEqual(maps[ident]['nm'], name)


if __name__ == '__main__':
    unittest.main()
