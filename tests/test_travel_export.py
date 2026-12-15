"""Travel export keeps separate game nodes even when they share coordinates."""
import importlib.util
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    'travel_export', ROOT / 'tools' / 'travel_export.py')
travel_export = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(travel_export)


class TravelExportTest(unittest.TestCase):
    def test_node_parser_keeps_main_location_name(self):
        data = {'nodes': {'1': {'home': 10, 'locations': []}},
                'destinations': {'10': {'id': 10, 'swift': False,
                                       'name': {'en': 'South Bree'}}}}
        nodes = travel_export.knoten(data, travel_export.ziele(data))
        self.assertEqual(nodes['1']['name'], 'South Bree')

    def test_only_same_place_variants_are_merged(self):
        nodes = {
            'south': {'name': 'South Bree'},
            'south-swift': {'name': 'South Bree - Swift Travel'},
            'neighbourhood': {'name': 'Neighbourhood Stable-master'},
            'nearby-town': {'name': 'West Bree'},
        }
        positions = {
            'south': {'lon': -50.4213, 'lat': -31.9146},
            'south-swift': {'lon': -50.4214, 'lat': -31.9147},
            'neighbourhood': {'lon': -50.4213, 'lat': -31.9146},
            # Nearby, but not the same stable; distance alone is not identity.
            'nearby-town': {'lon': -50.2, 'lat': -31.8},
        }

        reps = travel_export.vertreter_fuer(nodes, positions)

        self.assertEqual(reps['south'], reps['south-swift'])
        self.assertNotEqual(reps['south'], reps['neighbourhood'])
        self.assertNotEqual(reps['south'], reps['nearby-town'])

    def test_a_counter_registered_at_two_places_is_a_network_node(self):
        orte = {
            'housing': [{'lon': -50.42, 'lat': -31.91},
                        {'lon': -55.64, 'lat': 22.66}],
            # Two NPCs of the same counter a few steps apart are one place.
            'echad': [{'lon': -14.27, 'lat': -36.78},
                      {'lon': -14.25, 'lat': -36.90}],
            'town': [{'lon': -50.42, 'lat': -31.91}],
        }
        self.assertEqual(travel_export.netzknoten(orte), {'housing'})

    def test_a_network_node_never_merges_into_a_town(self):
        nodes = {
            'south': {'name': 'South Bree'},
            'housing': {'name': 'Neighbourhood Stable-master'},
        }
        positions = {
            'south': {'lon': -50.4213, 'lat': -31.9146},
            'housing': {'lon': -50.4213, 'lat': -31.9146},
        }

        reps = travel_export.vertreter_fuer(nodes, positions, {'housing'})

        self.assertNotEqual(reps['south'], reps['housing'])
        self.assertEqual(reps['south'], 'south')
        self.assertEqual(reps['housing'], 'housing')

    def test_sold_by_and_masters_expand_to_every_seller(self):
        data = {
            'destinations': {
                '10': {'id': 10, 'name': {'en': 'South Bree'}, 'swift': False},
                '20': {'id': 20, 'name': {'en': 'Esteldín'}, 'swift': False},
            },
            'nodes': {},
            'routes': {
                '1': {'id': 1, 'destination': 20,
                      'name': {'en': 'Esteldín'}, 'cost': 2500, 'mode': 'HORSE',
                      'segments': 2, 'swift': False, 'paper_items': True,
                      'sold_by': [11, 12], 'masters': [101, 102]},
                '2': {'id': 2, 'destination': 10,
                      'name': {'en': 'South Bree'}, 'cost': 100, 'mode': 'HORSE',
                      'segments': 1, 'swift': False, 'paper_items': False,
                      'sold_by': [13]},
            },
        }
        result = travel_export.strecken(data, travel_export.ziele(data))
        self.assertEqual(set(result), {'11', '12', '13'})
        self.assertEqual(result['11'][0]['verkauft'], ['11', '12'])
        self.assertEqual(result['12'][0]['meister'], ['101', '102'])
        self.assertEqual(result['13'][0]['verkauft'], ['13'])
        self.assertIs(result['13'][0]['papier'], False)

    def test_haefen_keeps_every_npc_at_the_place(self):
        orte = {'k': [{'lon': 1.0, 'lat': 2.0, 'zone': 'z',
                       'npc': {'id': '1', 'en': 'Bert'},
                       'entdeckt': True, 'faktor': 1.0},
                      {'lon': 1.1, 'lat': 1.9, 'zone': 'z',
                       'npc': {'id': '2', 'en': 'Festival Announcer'},
                       'entdeckt': True, 'faktor': 1.0}]}
        ort = travel_export.haefen(orte)['k']
        self.assertEqual([n['en'] for n in ort['npcs']], ['Bert', 'Festival Announcer'])
        self.assertEqual(ort['anbieter']['id'], '1')
        self.assertEqual((ort['lon'], ort['lat']), (1.0, 2.0))


if __name__ == '__main__':
    unittest.main()
