"""Catalogue schema 3: area tree, areas.json, aliases and hidden nodes on the website.

The website reads the neutral catalogue directly. These checks pin the geography
contract at the reader seam, the generated browser files, the web data, the PHP
page models and the central search index. The area tree itself is unchanged
between schema 2 and schema 3; schema 3 adds the epic chain/station model.
"""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'
sys.path.insert(0, str(ROOT / 'tools'))


def katalog_pfad() -> Path:
    candidates = [
        os.environ.get('LLB_CATALOGUE'),
        str(Path.home() / '.cache/llb-dist/epic-2026-12-15'),
        str(Path.home() / '.cache/llb-dist/area-2026-12-15'),
        str(Path.home() / '.cache/llb-catalogue'),
    ]
    for candidate in candidates:
        if candidate and (Path(candidate) / 'catalogue.json').is_file():
            data = json.loads((Path(candidate) / 'catalogue.json').read_text(encoding='utf-8'))
            if data.get('schema') == 3:
                return Path(candidate)
    raise unittest.SkipTest('schema-3 catalogue build missing')


def js_datei(datei: Path, variable: str):
    text = datei.read_text(encoding='utf-8')
    marker = 'window.%s = ' % variable
    return json.JSONDecoder().raw_decode(text[text.index(marker) + len(marker):])[0]


class Schema3ReaderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from catalogue_reader import geography, load, load_areas
        cls.katalog = katalog_pfad()
        cls.catalogue, cls.details = load(cls.katalog)
        cls.areas = load_areas(cls.katalog)
        cls.geo = geography(cls.catalogue, cls.areas)

    def test_reader_accepts_schema_3_and_areas_file(self):
        self.assertEqual(self.catalogue.get('schema'), 3)
        self.assertEqual(self.catalogue.get('builder_schema'), 4)
        self.assertEqual(self.areas.get('schema'), 1)
        self.assertEqual(len(self.areas.get('areas') or {}), 679)
        self.assertEqual(self.geo['counts'].get('areas'), 679)

    def test_visible_tree_filters_hidden_nodes_and_keeps_colon_zone(self):
        nodes = self.geo['nodes']
        self.assertEqual(len(nodes), 716)
        self.assertEqual(sum(1 for n in nodes.values() if n['level'] == 0), 8)
        self.assertEqual(sum(1 for n in nodes.values() if n['level'] == 1), 78)
        self.assertEqual(sum(1 for n in nodes.values() if n['level'] == 2), 630)
        for hidden in self.geo['hidden_keys']:
            self.assertNotIn(hidden, nodes)
        self.assertIn('area:Bree-land:Eyes and Guard Tavern', self.geo['hidden_keys'])
        zone = nodes['zone:Tales of Yore: Azanulbizar']
        self.assertEqual(zone['parent'], 'region:Tales of Yore')
        self.assertEqual(zone['labels']['en'], 'Tales of Yore: Azanulbizar')
        self.assertEqual(zone['labels']['de'], 'Alte Geschichten: Azanulbizar')
        # Children resolve through parent, not by splitting the key on ':'.
        self.assertTrue(all(nodes[child]['parent'] == zone['key'] for child in zone['children']))

    def test_aliases_resolve_and_self_merged_zones_carry_client_metadata(self):
        from catalogue_reader import resolve_area_key
        aliases = self.geo['aliases']
        self.assertEqual(len(aliases), 21)
        for old, target in aliases.items():
            self.assertNotIn(old, self.geo['nodes'])
            self.assertIn(target, self.geo['nodes'])
            self.assertEqual(resolve_area_key(old, aliases), target)
        zone = self.geo['nodes']['zone:Eastfold']
        self.assertTrue(zone.get('client_ids'))
        self.assertTrue(zone.get('icon'))
        # Client rows are visible except the hidden test/placeholder rows.
        visible = [row for row in self.geo['clients'].values() if row.get('visible')]
        hidden = [row for row in self.geo['clients'].values() if not row.get('visible')]
        self.assertEqual(len(self.geo['clients']), 679)
        self.assertEqual(len(hidden), 15)
        self.assertTrue(all(row['tree_key'] in self.geo['nodes'] for row in visible))
        self.assertTrue(all(len(name) == 8 for name in self.geo['clients']))


class Schema3WebDataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tree = js_datei(WEB / 'areatree-de.js', 'MQL_AREATREE')
        cls.quests = js_datei(WEB / 'daten-de.js', 'MQL_QUESTS')
        cls.deeds = js_datei(WEB / 'daten-taten-de.js', 'MQL_QUESTS')

    def test_browser_tree_is_visible_and_matches_catalogue_counts(self):
        self.assertEqual(self.tree['schema'], 2)
        # Theme-only zones such as Festival Grounds are hidden from the
        # geographic browser tree (but stay in the theme branch).
        self.assertEqual(self.tree['counts'], {'regions': 8, 'zones': 77, 'areas': 626})
        self.assertEqual(len(self.tree['aliases']), 21)
        self.assertEqual(len(self.tree['nodes']), 711)
        self.assertNotIn('zone:Festival Grounds', self.tree['nodes'])
        self.assertEqual([zone['key'] for zone in self.tree['excluded_zones']],
                         ['zone:Festival Grounds'])
        self.assertTrue(all(node.get('map') or node.get('maps')
                            for key, node in self.tree['nodes'].items()
                            if key.startswith('zone:')))
        self.assertTrue(all(bool(node.get('label')) for node in self.tree['nodes'].values()))
        for hidden in ('area:Bree-land:Eyes and Guard Tavern',
                       'area:Bree-land:Mount Test Area', 'area:Bree-land:Test',
                       'area:Bree-land:Unexplored Territory'):
            self.assertNotIn(hidden, self.tree['nodes'])
        zone = self.tree['nodes']['zone:Tales of Yore: Azanulbizar']
        self.assertEqual(zone['label'], 'Alte Geschichten: Azanulbizar')
        self.assertEqual(self.tree['nodes']['zone:Eastfold'].get('client_ids'),
                         ['70032F42', '7003E570'])

    def test_web_data_uses_only_visible_canonical_keys(self):
        nodes = self.tree['nodes']
        # Theme-only zones stay in the catalogue data for their topic branch
        # but are not part of the geographic browser tree.
        theme_keys = {key for zone in self.tree['excluded_zones'] for key in zone['keys']}
        old_keys = set(self.tree['aliases'])
        for kind, rows in (('quest', self.quests), ('deed', self.deeds)):
            for row in rows:
                for labels, keys in zip(row.get('geo') or [], row.get('gek') or []):
                    self.assertEqual(len(labels), 3, (kind, row['i'], labels))
                    self.assertEqual(len(keys), 3, (kind, row['i'], keys))
                    self.assertTrue(keys[0] in nodes, (kind, row['i'], keys))
                    for key in keys:
                        if key:
                            if key in theme_keys:
                                self.assertNotIn(key, nodes, (kind, row['i'], key))
                            else:
                                self.assertIn(key, nodes, (kind, row['i'], key))
                            self.assertNotIn(key, old_keys)
                    self.assertFalse(keys[1] in theme_keys and keys[0] not in nodes, (kind, row['i'], keys))
                    self.assertTrue(labels[0])
                    if not labels[1]:
                        self.assertEqual(keys[1], '')
                    if not labels[2]:
                        self.assertEqual(keys[2], '')

    def test_moved_and_multi_zone_entries_keep_their_new_hierarchy(self):
        quest = next(row for row in self.quests if row['i'] == '70034A72')
        self.assertEqual(quest['geo'][0], ['Rohan', 'Fangorn', 'Bundwald'])
        self.assertEqual(quest['gek'][0],
                         ['region:Rohan', 'zone:Fangorn', 'area:Fangorn:Balewood'])
        self.assertNotIn('Wildermark', quest['zon'])
        deed = next(row for row in self.deeds if row['i'] == '7003E669')
        self.assertEqual({tuple(path[:2]) for path in deed['geo']},
                         {('Rohan', 'Ostfold'), ('Rohan', 'Entwasser'), ('Rohan', 'Westfold')})
        self.assertIn('Edoras', deed['are'])
        # The same client area name exists under both zones in the tree, with
        # different canonical keys and parents.
        edoras = [key for key, node in self.tree['nodes'].items()
                  if node['label'] == 'Edoras' and node['level'] == 2]
        self.assertGreaterEqual(len(edoras), 2)
        self.assertEqual({self.tree['nodes'][key]['parent'] for key in edoras},
                         {'zone:Eastfold', 'zone:Rohan - Westemnet'})

    def test_php_viewmodel_uses_explicit_paths(self):
        from build_php_data import load_language
        from php_viewmodel import ViewBuilder, deed_index, deed_view, quest_view
        model = load_language('de')
        maps = {str(entry['idx']): entry for entry in model['maps']}
        builder = ViewBuilder('de', model, maps)
        quest = next(q for q in model['quests'] if q['i'] == '70035920')
        page = quest_view(builder, quest)
        self.assertEqual([part['text'] for part in page['area_trail']],
                         ['Rohan', 'Fangorn', 'Bundwald'])
        deed = next(d for d in model['deeds'] if d['i'] == '700624DE')
        page_d = deed_view(builder, deed, deed_index(model))
        self.assertTrue(any('Schwanenfleet' in chip and 'Mooshang' in chip
                            for chip in page_d['chips']), page_d['chips'][:3])

    def test_task_rows_carry_zone_area_and_stable_keys(self):
        from related_filter_data import task_rows
        rows = task_rows({'D1': {
            'n': 'Mehrzonig', 'l': '20', 'type': 'Entdecker', 'dtype': 'explorer',
            'geo': [['Rohan', 'Ostfold', 'Edoras']],
            'gek': [['region:Rohan', 'zone:Eastfold', 'area:Eastfold:Edoras']],
        }}, {'D1': {'facts': []}})
        self.assertEqual(rows['D1']['places'], [{
            'region': 'Rohan', 'zone': 'Ostfold', 'area': 'Edoras',
            'region_key': 'region:Rohan', 'zone_key': 'zone:Eastfold',
            'area_key': 'area:Eastfold:Edoras',
        }])
        self.assertEqual(rows['D1']['region'], 'Rohan')
        self.assertEqual(rows['D1']['area'], 'Ostfold › Edoras')

    def test_search_index_contains_region_zone_and_area(self):
        path = WEB / 'suche-de.js'
        rows = js_datei(path, 'MQL_SUCHE')
        quest = next(row for row in rows if row[0] == 'q' and row[1] == '70035920')
        self.assertIn('Rohan', quest[3])
        self.assertIn('Fangorn', quest[3])
        self.assertIn('Bundwald', quest[3])
        # Hidden test/placeholder nodes never reach the search context.
        joined = ' '.join(row[3] for row in rows if row[0] in ('q', 'd'))
        for hidden in ('Eyes and Guard Tavern', 'Mount Test Area', 'Skirmish-ville',
                       'Unexplored Territory'):
            self.assertNotIn(hidden, joined)

    def test_reward_browser_sources_use_schema2_keys(self):
        data = js_datei(WEB / 'belohnungen-de.js', 'MQL_BELOHNUNGEN')
        source = next(row[5][0] for row in data['g']
                      if row[5] and row[5][0][0] == 'q' and row[5][0][1] == '7002844F')
        self.assertEqual(source[7][0][0], 'region:Eriador')
        self.assertEqual(source[7][1][0], 'zone:Dunland')
        self.assertEqual(source[7][2][0], 'area:Dunland:Isengard')
        self.assertEqual([pair[1] for pair in source[7]], ['Eriador', 'Dunland', 'Isengart'])
        self.assertEqual(len(source[8]), 2)
        self.assertTrue(all(path[0][0].startswith('region:') and
                            path[1][0].startswith('zone:') and
                            path[2][0].startswith('area:') for path in source[8]))
        # The moved quest from Wildermore to Fangorn points at the new zone.
        moved = next(row for row in data['g'] if row[5] and
                     any(s[0] == 'q' and s[1] == '70034A72' for s in row[5]))
        moved_source = next(s for s in moved[5] if s[0] == 'q' and s[1] == '70034A72')
        self.assertEqual(moved_source[7][1], ['zone:Fangorn', 'Fangorn'])
        self.assertEqual(moved_source[7][2], ['area:Fangorn:Balewood', 'Bundwald'])

    def test_mcp_context_and_places_use_explicit_geography(self):
        from mcp_index import _deed, _quest
        from build_php_data import record_places
        row = {'i': 'TEST0001', 'n': 'Umzug', 'l': '30', 'rw': [],
               'geo': [['Rohan', 'Fangorn', 'Bundwald']],
               'gek': [['region:Rohan', 'zone:Fangorn', 'area:Fangorn:Balewood']]}
        quest = _quest({'TEST0001': row})[0]
        self.assertEqual(quest[2], 'Rohan › Fangorn › Bundwald')
        self.assertIn('Fangorn', quest[5])
        multi = {'i': 'TEST0002', 'n': 'Mehrzonig', 'l': '30', 'rw': [],
                 'geo': [['Rohan', 'Ostfold', 'Edoras'], ['Rohan', 'Entwasser', '']],
                 'gek': [['region:Rohan', 'zone:Eastfold', 'area:Eastfold:Edoras'],
                         ['region:Rohan', 'zone:Entwasser', '']]}
        deed = _deed({'TEST0002': multi})[0]
        self.assertEqual(deed[2], 'Rohan › Ostfold › Edoras · Rohan › Entwasser')
        labels = {'region': {}, 'area': {}, 'area_region': {}}
        regions, areas, names = record_places(multi, labels)
        self.assertEqual(regions, {'region:Rohan'})
        self.assertEqual(areas, {'area:Eastfold:Edoras', 'zone:Entwasser'})
        self.assertEqual(labels['area_region']['area:Eastfold:Edoras'], 'region:Rohan')
        self.assertEqual(labels['area_region']['zone:Entwasser'], 'region:Rohan')
        self.assertEqual(names, ['Rohan', 'Ostfold', 'Edoras', 'Rohan', 'Entwasser'])


if __name__ == '__main__':
    unittest.main()
