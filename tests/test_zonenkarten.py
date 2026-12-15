"""Evidenced zone/territory map associations for the map overview.

Client territories such as Croftlands, Entwash, Fangorn, Eastemnet and
Westemnet have several map tiles and no single tile of their own. These tests
pin the evidence rules (name match, client map/tterritory definitions, Rohan
presentation groups), the generated browser tree and the landscape tiles.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'
sys.path.insert(0, str(ROOT / 'tools'))
from zonenkarten import (KARTEN_FILE, MAP_DEFINITIONS, GEO_AREAS,
                         assignments, normalize_name)


def katalog_pfad() -> Path:
    for candidate in (os.environ.get('LLB_CATALOGUE'),
                      Path.home() / '.cache/llb-dist/epic-2026-12-15',
                      Path.home() / '.cache/llb-dist/area-2026-12-15',
                      Path.home() / '.cache/llb-catalogue'):
        if candidate and (Path(candidate) / 'catalogue.json').is_file():
            data = json.loads((Path(candidate) / 'catalogue.json').read_text(encoding='utf-8'))
            if data.get('schema') == 3:
                return Path(candidate)
    raise unittest.SkipTest('schema-3 catalogue build missing')


def js_datei(path: Path, variable: str):
    text = path.read_text(encoding='utf-8')
    marker = 'window.%s = ' % variable
    return json.JSONDecoder().raw_decode(text[text.index(marker) + len(marker):])[0]


class ZoneMapsGeneratedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.maps = {int(row['idx']) for row in json.loads(KARTEN_FILE.read_text(encoding='utf-8'))}
        cls.trees = {lang: js_datei(WEB / ('areatree-%s.js' % lang), 'MQL_AREATREE')
                     for lang in ('de', 'en', 'fr')}

    def test_rohan_and_multi_map_territories_are_listed_from_their_maps(self):
        nodes = self.trees['de']['nodes']
        self.assertNotIn('map', nodes['zone:Croftlands'])
        self.assertEqual(nodes['zone:Croftlands']['maps'],
                         [268448416, 268448419, 268448422, 268448941])
        self.assertEqual(nodes['zone:Entwash']['maps'], [268448413, 268449749])
        self.assertEqual(nodes['zone:Fangorn']['maps'], [268448410, 268450628])
        self.assertEqual(nodes['zone:Rohan - Eastemnet']['maps'],
                         [268448407, 268448410, 268448413, 268448416,
                          268448419, 268448422, 268448916, 268448941])
        west = set(nodes['zone:Rohan - Westemnet']['maps'])
        for ident in (268449746, 268449752, 268449758, 268449755,
                      268449749, 268449767, 268449761):
            self.assertIn(ident, west)
        self.assertTrue({268453893, 268453919}.issubset(west))
        # Großer Fluss and Wildermark have their own single card.
        self.assertEqual(nodes['zone:Great River']['map'], 268447390)
        self.assertEqual(nodes['zone:Wildermore']['map'], 268449335)
        self.assertNotIn('maps', nodes['zone:Great River'])
        # Multi-map Gondor/Rhovanion/Haradwaith territories stay lists.
        # Theme-only Festival Grounds is not part of the geographic tree; its
        # maps remain recorded in excluded_zones for the theme branch.
        self.assertNotIn('zone:Festival Grounds', nodes)
        excluded = self.trees['de']['excluded_zones']
        festival = next(zone for zone in excluded if zone['key'] == 'zone:Festival Grounds')
        self.assertEqual(festival['maps'], [268445611, 268454775])
        self.assertEqual(nodes['zone:The Dwarf-holds']['maps'],
                         [268452631, 268452634, 268452655, 268452659, 268452717])
        self.assertEqual(nodes['zone:Strongholds of the North']['maps'],
                         [268452525, 268452526])
        self.assertIn(268451105, nodes['zone:Anórien']['maps'])
        self.assertEqual(nodes['zone:Ithilien']['maps'], [268451784, 268451785])

    def test_single_map_territories_and_localized_names_get_a_tile(self):
        for lang, tree in self.trees.items():
            nodes = tree['nodes']
            self.assertEqual(nodes['zone:The North Downs']['map'], 268437634, lang)
            self.assertEqual(nodes['zone:The Lone-lands']['map'], 268437603, lang)
            self.assertEqual(nodes['zone:The Misty Mountains']['map'], 268437691, lang)
            self.assertEqual(nodes['zone:The Trollshaws']['map'], 268437592, lang)
            self.assertEqual(nodes['zone:The Ettenmoors']['map'], 268437700, lang)
            self.assertEqual(nodes['zone:Ikorbân Valley']['map'], 268454617, lang)
            for key, ident in (('zone:Heledhris, Rift of Shornshards', 268455274),
                               ('zone:Parth Rhavas, the Lothfold', 268455278),
                               ('zone:Adagím, the Moulder-wood', 268454949),
                               ('zone:An Shêru, the Height of the Sky', 268454941),
                               ('zone:Sûg Nidar, the Fearwater', 268454943),
                               ('zone:Tales of Yore: Azanulbizar', 268453555),
                               ('zone:Ringló Vale', 268450894)):
                self.assertEqual(nodes[key]['map'], ident, (lang, key))
            for key, node in nodes.items():
                if node.get('map') is not None:
                    self.assertIn(int(node['map']), self.maps, (lang, key))
                    self.assertNotIn('maps', node, (lang, key))
                if node.get('maps'):
                    self.assertNotIn('map', node, (lang, key))
                    self.assertEqual(len(node['maps']), len(set(node['maps'])), (lang, key))
                    self.assertTrue(all(int(ident) in self.maps for ident in node['maps']), (lang, key))

    def test_every_visible_zone_has_evidence_mapping(self):
        nodes = self.trees['de']['nodes']
        zones = [key for key, node in nodes.items()
                 if key.startswith('zone:')]
        self.assertEqual(len(zones), 77)
        self.assertNotIn('zone:Festival Grounds', nodes)
        for key in zones:
            node = nodes[key]
            self.assertTrue(node.get('map') is not None or node.get('maps'), key)
        # Area nodes only carry a map when the name match is evidenced.
        self.assertEqual(nodes['area:Croftlands:Norcrofts']['map'], 268448419)
        self.assertEqual(nodes['area:Croftlands:Nen Hithoel'].get('map'), None)
        self.assertIn('maps', nodes['area:Belfalas & Dor-en-Ernil:Dol Amroth'])

    def test_landscape_tiles_never_keep_an_arbitrary_tile_for_multi_map_territories(self):
        for lang, names in (('de', ('Ackerland', 'Entwasser', 'Fangorn', 'Rohan - Ost-Emnet', 'Rohan - West-Emnet')),
                            ('en', ('Croftlands', 'Entwash', 'Fangorn', 'Rohan - Eastemnet', 'Rohan - Westemnet')),
                            ('fr', ('Les Crofts', "L'Entalluve", 'Fangorn', 'Rohan – Estemnet', 'Rohan – Ouestemnet'))):
            tree = self.trees[lang]
            liste = js_datei(WEB / ('gebiete-%s.js' % lang), 'MQL_GEBIETE')
            gebiete = {gebiet['name']: gebiet for region in liste['regionen']
                       for gebiet in region['gebiete']}
            for name in names:
                self.assertTrue(gebiete[name].get('zone'), (lang, name))
                self.assertIsNone(gebiete[name]['karte'], (lang, name))
                self.assertIsNotNone(gebiete[name].get('cover'), (lang, name))
                self.assertIn(gebiete[name]['cover'], gebiete[name]['maps'], (lang, name))
            # A unique territory map corrects an old path tile into a normal card.
            self.assertEqual(gebiete['Der Große Fluss' if lang == 'de' else
                                     'The Great River' if lang == 'en' else 'Le Grand Fleuve']['karte'], 268447390)
            if 'Heledhris die Splitterschlucht' in gebiete:
                self.assertFalse(gebiete['Heledhris die Splitterschlucht'].get('zone', False))
        # Tree and generated landscape tiles agree on the own map of a zone.
        self.assertEqual(self.trees['de']['nodes']['zone:Heledhris, Rift of Shornshards']['map'], 268455274)


class ZoneMapEvidenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from catalogue_reader import geography, load, load_areas
        cls.katalog = katalog_pfad()
        cls.catalogue, _details = load(cls.katalog)
        cls.geo = geography(cls.catalogue, load_areas(cls.katalog))
        cls.result = assignments(cls.geo, catalogue=cls.catalogue)

    def test_assignments_match_generated_tree(self):
        nodes = self.trees_de()['nodes']
        for key, value in self.result.items():
            self.assertEqual(nodes[key].get('map'), value.get('map'), key)
            self.assertEqual(nodes[key].get('maps'), value.get('maps'), key)

    @staticmethod
    def trees_de():
        return js_datei(WEB / 'areatree-de.js', 'MQL_AREATREE')

    def test_neutral_map_definitions_evidence_the_rohan_territories(self):
        geo_areas = json.loads(GEO_AREAS.read_text(encoding='utf-8'))
        map_defs = json.loads(MAP_DEFINITIONS.read_text(encoding='utf-8'))
        territories = geo_areas['territories']
        areas = geo_areas['areas']
        territory_maps = {}
        for entry in map_defs['maps']:
            for area_id in entry.get('areas') or []:
                area = areas.get(str(area_id))
                territory = territories.get(str(area.get('territory'))) if area else None
                if not territory:
                    continue
                name = territory['name']['en']
                territory_maps.setdefault(name, set()).add(int(entry['id']))
        self.assertTrue({268448416, 268448419, 268448422, 268448941}
                        .issubset(territory_maps['Croftlands']))
        self.assertEqual(territory_maps['Entwash'], {268448413, 268449749})
        self.assertTrue({268448410, 268450628}.issubset(territory_maps['Fangorn']))
        self.assertIn(268448413, self.result['zone:Entwash']['maps'])

    def test_name_normalization_ignores_articles_prefixes_and_accents(self):
        self.assertEqual(normalize_name('Ost-Rohan: Die Norhofen'.split(':')[-1]),
                         normalize_name('Die Norhofen'))
        self.assertEqual(normalize_name('The North Downs'),
                         normalize_name('North Downs'))
        self.assertEqual(normalize_name('Rohan\u00a0–\u00a0Estemnet'),
                         normalize_name('Rohan - Estemnet'))
        self.assertEqual(normalize_name('Anórîen'), normalize_name('Anorien'))

    def test_tile_alignment_clears_stale_zone_map_and_keeps_single_map(self):
        spec = importlib.util.spec_from_file_location('build_gebiete', ROOT / 'tools/build_gebiete.py')
        gebiete = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gebiete)
        baum = {'regions': [{'label': 'Rohan', 'zones': [
            {'label': 'Ackerland', 'maps': [268448416, 268448419]},
            {'label': 'Großer Fluss', 'map': 268447390},
        ]}]}
        liste = [{'name': 'Rohan', 'gebiete': [
            {'name': 'Ackerland', 'karte': 268448416, 'zone': False, 'unter': []},
            {'name': 'Großer Fluss', 'karte': None, 'zone': True, 'unter': []},
        ]}]
        gebiete.wende_zonenkarten_an(liste, baum)
        self.assertIsNone(liste[0]['gebiete'][0]['karte'])
        self.assertTrue(liste[0]['gebiete'][0]['zone'])
        self.assertEqual(liste[0]['gebiete'][1]['karte'], 268447390)
        self.assertNotIn('zone', liste[0]['gebiete'][1])


if __name__ == '__main__':
    unittest.main()
