"""Set cards share item models; missing pieces never become broken links."""
import unittest
from tools.set_viewmodel import link_items, set_pages


class SetViewModelTest(unittest.TestCase):
    def source(self):
        return {'sets': {'70000001': {
            'listable': True, 'name': {l: 'Set' for l in ('de', 'en', 'fr')},
            'members': [
                {'id': '70000002', 'available': True, 'name': {'de': 'Helm'}, 'class_labels': {'de': 'Jäger'}},
                {'id': '70000003', 'available': False, 'name': {'de': ''}, 'class_labels': {}},
            ],
            'bonuses': [{'pieces': 2, 'valid_threshold': True, 'entries': [
                {'display_ready': True, 'display': {'de': 'Ein belegter Effekt.'}},
                {'display_ready': False, 'mode': 'scaling', 'labels': {'de': 'Vitalität'}},
            ]}],
        }}}

    def test_cards_reuse_values_without_recursive_set_data(self):
        items = {'70000002': {'symbol': 1090000001, 'armour': 1234, 'bonuses': [{'display': '+5', 'label': 'Macht'}],
                              'set': {'head': 'Old · Level 515–154'}, 'required_class': 'Hunter',
                              'where_groups': [
                                   {'label': 'Tauschhändler', 'barter_filter': True,
                                    'entries': [{'text': 'Ormur', 'extra': 'Great Barrow - Armour Set',
                                                 'url': '/de/haendler/70000004/',
                                                 'barter_offers': [{'profile': 'Armour set',
                                                                    'label': 'Du gibst',
                                                                    'costs': [{'id': '70000005',
                                                                               'name': 'Mark',
                                                                               'quantity': 1,
                                                                               'url': '/de/gegenstand/70000005/'}]}],
                                                 'map_places': [{'coords': 'discard this detail'}]}]},
                                  {'label': 'Empty', 'entries': []},
                              ]}}
        source = self.source()
        link_items(items, source, 'de')
        self.assertIsNone(items['70000002']['set'])
        self.assertEqual(items['70000002']['set_links'][0]['url'], '/de/set/70000001/')
        page = set_pages(source, 'de', items)['70000001']
        self.assertEqual(page['members'][0]['card']['armour'], 1234)
        self.assertEqual(page['members'][0]['card']['required_class'], 'Jäger')
        self.assertEqual(page['members'][0]['card']['sources'], [{
            'label': 'Tauschhändler',
                         'entries': [{'text': 'Ormur', 'extra': 'Great Barrow - Armour Set',
                          'url': '/de/haendler/70000004/',
                          'barter_offers': [{'profile': 'Armour set',
                                             'label': 'Du gibst',
                                             'costs': [{'id': '70000005',
                                                        'name': 'Mark',
                                                        'quantity': 1,
                                                        'url': '/de/gegenstand/70000005/'}]}]}],
        }])
        self.assertNotIn('set', page['members'][0]['card'])
        self.assertIsNone(page['members'][1]['url'])
        self.assertIsNone(page['members'][1]['card'])
        self.assertEqual(page['bonuses'][0]['texts'], ['Ein belegter Effekt.'])
        self.assertEqual(page['bonuses'][0]['pending'], [{'label': 'Vitalität', 'scaling': True}])
        self.assertEqual(page['available_parts'], 1)

    def test_unavailable_member_still_links_when_its_item_page_exists(self):
        item_pages = {
            '70000002': {'name': 'Helm'},
            '70000003': {'name': 'Nicht verfügbar'},
        }
        page = set_pages(self.source(), 'de', item_pages)['70000001']
        missing = page['members'][1]
        self.assertEqual(missing['url'], '/de/gegenstand/70000003/')
        self.assertIsNone(missing['card'])


if __name__ == '__main__':
    unittest.main()
