"""NPC identities: roles, quest relations and which placement is a regular one.

The rule is the exporter's, not a guess about names or coordinates: a
placement is regular when it stands in a landscape layer (`layer < 0x10000000`)
outside an instance. A content-layer variant or an instance copy never becomes
a regular place, and two rows of the same point stay one place.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import build_npc_identitaeten as ident


def place(layer=0, instance=0, lat=-34.0, lon=-75.0, region=1, cell='00000002'):
    return {'layer': layer, 'instance': instance, 'region': region,
            'cell': cell, 'block_x': 89, 'block_y': 113,
            'latitude': lat, 'longitude': lon, 'area_id': 1879064016}


def npc(**extra):
    row = {'name': {'de': 'Karlo', 'en': 'Carlo', 'fr': 'Carlo'},
           'class': 1724, 'roles': ['quest_giver']}
    row.update(extra)
    return row


class RegularPlaceTest(unittest.TestCase):
    def test_landscape_layers_are_regular_and_a_variant_is_not(self):
        self.assertTrue(ident.ist_regulaer(place(layer=0)))
        self.assertTrue(ident.ist_regulaer(place(layer=1)))
        self.assertTrue(ident.ist_regulaer(place(layer=2)))
        self.assertFalse(ident.ist_regulaer(place(layer=0x10000005)))
        self.assertFalse(ident.ist_regulaer(place(layer=1, instance=7)))

    def test_two_rows_of_one_point_are_one_place(self):
        row = npc(positions=[place(layer=1), place(layer=1, cell='00000003')])
        self.assertEqual(len(ident.orte(row)), 1)
        self.assertEqual(ident.orte(row)[0]['lat'], -34.0)

    def test_a_variant_copy_of_a_landscape_place_adds_no_second_point(self):
        row = npc(positions=[place(layer=1), place(layer=0x10000005)])
        self.assertEqual(len(ident.orte(row)), 1)
        self.assertEqual(ident.zaehle(row), (1, 0))

    def test_a_place_only_in_a_variant_is_no_regular_place(self):
        row = npc(positions=[place(layer=0x10000005)])
        self.assertEqual(ident.orte(row), [])
        self.assertEqual(ident.zaehle(row), (1, 0))

    def test_an_instance_copy_is_counted_but_never_a_place(self):
        row = npc(positions=[place(instance=3)])
        self.assertEqual(ident.orte(row), [])
        self.assertEqual(ident.zaehle(row), (0, 1))


class IdentityTest(unittest.TestCase):
    def build(self, raw):
        return ident.build({'count': len(raw), 'generator_version': 'test',
                            'npcs': raw})

    def test_roles_and_quest_relations_keep_the_site_spelling(self):
        ergebnis = self.build({'70000002': npc(
            roles=['quest_giver', 'vendor'], gives=[1879048195],
            part_of=[1879185135])})
        row = ergebnis['npcs']['70000002']
        self.assertEqual(row['roles'], ['quest_giver', 'vendor'])
        self.assertEqual(row['gives'], ['70000003'])
        self.assertEqual(row['part_of'], ['700216EF'])

    def test_an_entry_without_role_or_quest_stays_out(self):
        ergebnis = self.build({'70000002': {'name': {}, 'class': 1724,
                                            'positions': [place()]}})
        self.assertEqual(ergebnis['npcs'], {})

    def test_inanimate_and_bestower_class_are_kept(self):
        roh = {
            '70000002': npc(),
            '70000009': {'name': {'de': 'Alter Brief', 'en': 'Old Letter',
                                  'fr': 'Vieille lettre'}, 'class': 796,
                         'roles': ['quest_giver']},
        }
        ergebnis = ident.build({'count': 2, 'npcs': roh}, {'70000002'})
        # A plain NPC is class 1724; a bestower keeps its own client class.
        self.assertEqual(ergebnis['npcs']['70000002']['class'], 1724)
        self.assertTrue(ergebnis['npcs']['70000002']['inanimate'])
        self.assertEqual(ergebnis['npcs']['70000009']['class'], 796)
        self.assertNotIn('inanimate', ergebnis['npcs']['70000009'])

    def test_two_namesakes_stay_two_identities(self):
        ergebnis = self.build({
            '70000002': npc(positions=[place(lat=-34.0)]),
            '7000000C': npc(positions=[place(lat=10.0, lon=20.0, region=2)]),
        })
        self.assertEqual(sorted(ergebnis['npcs']), ['70000002', '7000000C'])
        self.assertEqual(len(ergebnis['npcs']['70000002']['places']), 1)

    def test_counts_name_what_the_entries_hold(self):
        ergebnis = self.build({
            '70000002': npc(roles=['quest_giver', 'vendor'], positions=[place()]),
            '70000003': npc(roles=['quest_giver'], positions=[place(layer=0x10000005)]),
        })
        self.assertEqual(ergebnis['counts']['entries'], 2)
        self.assertEqual(ergebnis['counts']['with_places'], 1)
        self.assertEqual(ergebnis['counts']['phase_only'], 1)
        self.assertEqual(ergebnis['rules']['regular'],
                         'instance == 0 and layer < 0x10000000')


class VendorPlaceTest(unittest.TestCase):
    def test_vendor_places_keep_only_what_the_identity_calls_regular(self):
        import build_haendler as haendler
        identity = {'places': [{'region': 1, 'lat': -34.0, 'lon': -75.0}]}
        spots = [{'block': [1, 89, 113, 2], 'lat': -34.0, 'lon': -75.0},
                 {'block': [1, 89, 113, 2], 'lat': 76.6, 'lon': 47.4}]
        kept = haendler.regular_places(spots, identity)
        self.assertEqual([spot['lat'] for spot in kept], [-34.0])

    def test_a_vendor_without_a_regular_place_keeps_none(self):
        import build_haendler as haendler
        identity = {'phase_places': 2}
        spots = [{'block': [1, 89, 113, 2], 'lat': 76.6, 'lon': 47.4}]
        self.assertEqual(haendler.regular_places(spots, identity), [])


class VendorMapTest(unittest.TestCase):
    def test_two_places_of_one_npc_keep_two_dots(self):
        import build_haendler_karte as karte
        daten = {'vendors': {'70000002': {
            'name': {'de': 'Karlo'}, 'type': 'vendor',
            'places': [{'map': 268437678, 'lat': -34.0, 'lon': -75.0},
                       {'map': 268437678, 'lat': -34.2, 'lon': -75.3}]}}}
        self.assertEqual(len(karte.rows(daten, 'de')['268437678']), 2)

    def test_one_room_pin_twice_is_one_dot(self):
        import build_haendler_karte as karte
        raum = {'map': None, 'bild': '1879048193.png', 'lat': -34.0, 'lon': -75.0,
                'pin_x': 62.9, 'pin_y': 47.8}
        daten = {'vendors': {'70000002': {
            'name': {'de': 'Karlo'}, 'type': 'vendor',
            'places': [raum, dict(raum)]}}}
        self.assertEqual(len(karte.rows(daten, 'de')['1879048193']), 1)

    def test_two_rooms_with_the_same_coordinates_are_two_dots(self):
        import build_haendler_karte as karte
        daten = {'vendors': {'70000002': {
            'name': {'de': 'Karlo'}, 'type': 'vendor',
            'places': [{'map': None, 'bild': '1879048193.png', 'lat': -34.0,
                        'lon': -75.0, 'pin_x': 62.9, 'pin_y': 47.8},
                       {'map': None, 'bild': '1879342514.png', 'lat': -34.0,
                        'lon': -75.0, 'pin_x': 62.9, 'pin_y': 47.8}]}}}
        karten = karte.rows(daten, 'de')
        self.assertEqual(sorted(karten), ['1879048193', '1879342514'])


if __name__ == '__main__':
    unittest.main()