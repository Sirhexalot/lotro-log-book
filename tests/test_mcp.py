"""The read-only MCP endpoint: protocol, search, detail and spares.

The checks run the real classes against a small prepared data directory, so a
change in the protocol envelope, in the level rule or in the spoiler rule
fails here instead of in a client. `tools/mcp_index.py` is checked on its own
synthetic shards as well: the endpoint reads those files, not the sources.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

BASE = 'https://llb.sirhexalot.de'

LABELS = {'words': {}, 'sections': {}, 'app': {}, 'symbols': {}, 'familie': {}}

QUEST = {
    'i': '700000A4',
    'n': 'Prolog: Die Weisheit der Drosseln',
    'l': '8',
    'f': ['Eriador', 'Ered Luin', 'Thorins Tor'],
    'g': 'Dwalin',
    'd': 'Dwalin möchte wissen, wohin die Grimmhands gegangen sind.',
    'rw': [['c', 'Bogen der Jagd', 3, 48, 1, 1, '700010C3']],
}
QUEST_PAGE = {
    'id': '700000A4', 'kind': 'q', 'name': QUEST['n'], 'icon': 'aufgabe',
    'description': QUEST['d'],
    'chips': ['Stufe 8', 'Eriador › Ered Luin › Thorins Tor', 'Dwalin'],
    'givers': [{'text': 'Dwalin', 'url': '/de/auftraggeber/700000A2/'}],
    'place': {'map_name': 'Thorins Tor', 'coords': '15.0S, 103.7W',
              'map_link': '/de/karte/?id=700000A4'},
    'requirements': {'all': [{'text': 'Prolog: Dwalins schlechter Tag',
                              'url': '/de/aufgabe/70000096/'}],
                     'one': [], 'extra': False, 'level': None},
    'reward_groups': [{'label': 'Zur Auswahl',
                       'items': [{'text': 'Bogen der Jagd',
                                  'url': '/de/gegenstand/700010C3/', 'eignung': {}}]}],
    'context_columns': [[{'label': 'Davor',
                          'items': [{'text': 'Prolog: Dwalins schlechter Tag',
                                     'url': '/de/aufgabe/70000096/'}]}]],
    'steps': [{'objectives': ['Sprecht mit Wíli westlich von Frerins Platz'],
               'paragraphs': ['Reist nach Noglond.']}],
}

DEED_PAGE = {
    'id': '70005C1D', 'kind': 'd', 'name': 'Wurm-Bezwinger', 'icon': 'tat',
    'description': 'Besiegt viele Würmer in den Sümpfen Angmars.',
    'chips': ['Stufe 43', 'Eriador · Angmar', 'Bezwinger'],
    'facts': [{'label': 'Tat-Art', 'text': 'Bezwinger'}],
    'rewards_fixed': [{'kind': 'plain', 'label': 'LOTRO-Punkte', 'text': '10'}],
    'steps': [{'objectives': ['Besiegt 200 Würmer'], 'paragraphs': []}],
}

ITEM = {'i': '700010C3', 'name': 'Bogen der Jagd', 'l': 48, 'ml': 45}
ITEM_PAGE = {
    'id': '700010C3', 'kind': 'i', 'name': 'Bogen der Jagd', 'eyebrow': 'Bogen',
    'chips': [{'cls': 'q2', 'text': 'Ungewöhnlich'},
              {'cls': '', 'text': 'Benötigt Stufe 45', 'eignung': {'min': 45}}],
    'description': '',
    'bonuses': [{'display': '+12', 'label': 'Beweglichkeit'}],
    'sources': [{'kind': 'q', 'level': 27, 'text': 'Requisiten der Jagd',
                 'extra': 'Eriador › Breeland', 'url': '/de/aufgabe/70000036/'}],
    'crafted_by': [], 'used_in': [], 'set': None,
}

# A raw material: the page groups its gathering spots (with the wider area the
# page model resolved), a vendor group above the row cap, and the quest source
# that must not appear twice.
RESOURCE_PAGE = {
    'id': '700534FB', 'kind': 'i', 'name': 'Stamm Mordor-Totholz', 'eyebrow': 'Holz',
    'chips': [], 'description': 'Vielseitig verwendbares Holz.', 'bonuses': [],
    'sources': [{'kind': 'q', 'level': 27, 'text': 'Requisiten der Jagd',
                 'extra': 'Eriador › Breeland', 'url': '/de/aufgabe/70000036/'}],
    'crafted_by': [], 'set': None,
    'used_in': [{'text': 'Minas-Ithil-Brett', 'url': '/de/rezept/7005345A/'}],
    'where_groups': [
        {'label': 'Aufgaben', 'entries': [
            {'text': 'Requisiten der Jagd', 'extra': 'Eriador › Breeland',
             'url': '/de/aufgabe/70000036/'}]},
        {'label': 'Vorkommen', 'entries': [
            {'text': 'Schwere Totholzzweige aus Mordor', 'extra': 'Förster · Stufe 13',
             'places': [
                 {'name': 'Cirith Ungol', 'count': 236, 'chain': 'Mordor › Gorgoroth',
                  'url': '/de/karte/?vorkommen=1879396357&vorkarte=268452251'},
                 {'name': 'Parth Daenath', 'count': 210, 'chain': 'Mordor › Gorgoroth',
                  'url': '/de/karte/?vorkommen=1879396357&vorkarte=268453374'}]},
        ]},
        {'label': 'Händler', 'entries': [
            {'text': 'Händler %d' % number,
             'url': '/de/haendler/70003%03X/' % number,
             'map_places': [{'chain': ['Eriador', 'Breeland', 'Bree']}]}
            for number in range(6)
        ]},
    ],
}

PROBE = r'''require $argv[1] . '/php/src/Catalogue.php';
require $argv[1] . '/php/src/Data.php';
require $argv[1] . '/php/src/Mcp.php';
$catalogue = new \Llb\Catalogue($argv[2] . '/labels.json', 'https://llb.sirhexalot.de');
$data = new \Llb\Data($argv[2]);
$mcp = new \Llb\Mcp($catalogue, $data, 'de', null);
$requests = json_decode(file_get_contents($argv[3]), true);
$out = [];
foreach ($requests as $request) {
    $out[] = $mcp->handle($request);
}
echo json_encode($out, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
'''


def shard(identifier: str) -> str:
    return hashlib.md5(identifier.encode('utf-8')).hexdigest()[:2]


def write_pages(folder: Path, kind: str, entries: dict) -> None:
    for ident, page in entries.items():
        target = folder / ('page-' + kind)
        target.mkdir(parents=True, exist_ok=True)
        file = target / (shard(ident) + '.json')
        current = json.loads(file.read_text(encoding='utf-8')) if file.is_file() else {'entities': {}}
        current['entities'][ident] = page
        file.write_text(json.dumps(current, ensure_ascii=False), encoding='utf-8')


def write_index(folder: Path, kind: str, rows: list) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ('mcp-%s.json' % kind)).write_text(
        json.dumps({'rows': rows}, ensure_ascii=False), encoding='utf-8')


def call(body: dict) -> dict:
    return body


@unittest.skipUnless(shutil.which('php'), 'PHP required')
class McpTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='llb-mcp-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        data = self.tmp / 'phpdata'
        de = data / 'de'
        de.mkdir(parents=True)
        (data / 'labels.json').write_text(json.dumps(LABELS), encoding='utf-8')
        write_index(de, 'quest', [
            [QUEST['i'], QUEST['n'], 'Eriador › Ered Luin › Thorins Tor', 8, None, 'Dwalin Eriador',
             'Bogen der Jagd'],
            ['70000096', 'Prolog: Dwalins schlechter Tag', 'Eriador › Ered Luin', 5, None, 'Dwalin',
             'Hals alter Jagdbogen'],
        ])
        write_index(de, 'deed', [
            ['70005C1D', 'Wurm-Bezwinger / Wurm-Bewingerin', 'Eriador · Angmar', 43, None, ''],
        ])
        write_index(de, 'item', [
            [ITEM['i'], ITEM['name'], '', 48, 45, ''],
            ['7000FFFF', 'Bogen aus Eisenholz', '', 60, 58, ''],
            ['7000FFFE', 'Helm aus Eisen', '', 20, 20, ''],
            ['700534FB', 'Stamm Mordor-Totholz', 'Mordor › Gorgoroth', 116, 116, ''],
        ])
        write_index(de, 'quest-giver', [['700000A2', 'Dwalin', '', None, None, '']])
        write_index(de, 'set', [['7000FAE9', 'Rüstung des Reihenwächters', '', 56,
                                 None, '', '']])
        write_index(de, 'instance', [['7001A78B', 'Die Belagerung von Gondamon', 'Defensiv',
                                      20, None, 'gondamon defensiv', '']])
        write_index(de, 'area', [['268450273', 'Helms Klamm', 'Rohan', None, None, '', '']])
        write_index(de, 'profession-index', [['WOODWORKER', 'Drechsler', '', None, None, '', '']])
        write_index(de, 'recipe', [
            ['70001E76', 'Lebethron-Armbrust', 'Drechsler · Fernkampfwaffen (Stufe 32)',
             34, None, '', ''],
        ])
        (de / 'mcp-professions.json').write_text(json.dumps({'professions': {
            'WOODWORKER': {'name': 'Drechsler', 'description': 'Drechsler schnitzen Waffen.',
                           'recipes': 2, 'tiers': [
                               {'nr': 1, 'name': 'Lehrling', 'count': 2,
                                'samples': ['Lebethron-Armbrust', 'Eschenbogen']}]},
        }}), encoding='utf-8')
        (de / 'mcp-travel.json').write_text(json.dumps({
            'nodes': [
                ['1', 'Bree', 'Breeland', -30.5, -51.2, False, False],
                ['2', 'Tinnudir', 'Evendim', 10.0, -60.0, False, False],
                ['3', 'Rivendell', 'Trollshaws', 20.0, -40.0, False, False],
                ['4', 'Bree-Tor', 'Breeland', 31.0, -51.0, False, False],
                ['5', 'Bree-Tal', 'Breeland', 32.0, -52.0, False, False],
            ],
            'edges': [
                ['1', '2', 'Tinnudir', 250, False, None, None, None, 'HORSE'],
                ['2', '3', 'Rivendell', 300, True, 35, None, None, 'HORSE'],
            ],
            'skills': [['9', 'Führer nach Rivendell', 'guide', 'Rivendell']],
        }), encoding='utf-8')
        (de / 'mcp-recipes.json').write_text(json.dumps({
            'recipes': {'70001E76': ['WOODWORKER', 4, 'Virtuose']},
            'professions': {'WOODWORKER': 'Drechsler', 'FORESTER': 'Förster'},
            'tiers': {'1': 'Lehrling', '4': 'Virtuose'},
        }), encoding='utf-8')
        write_pages(de, 'q', {QUEST['i']: QUEST_PAGE, '70000096': dict(QUEST_PAGE, id='70000096')})
        write_pages(de, 'd', {'70005C1D': DEED_PAGE})
        write_pages(de, 'i', {ITEM['i']: ITEM_PAGE, '700534FB': RESOURCE_PAGE})
        write_pages(de, 'giver', {'700000A2': {
            'id': '700000A2', 'name': 'Dwalin', 'description': None,
            'places': [{'name': 'Thorins Tor', 'ort': '',
                        'chain': [{'name': 'Eriador'}, {'name': 'Ered Luin'}],
                        'map_link': '/de/karte/?vorkarte=268437722'}],
            'quests': [{'id': '700000A4', 'name': QUEST['n'], 'level': '8',
                        'url': '/de/aufgabe/700000A4/'}],
        }})
        (de / 'mcp-item-categories.json').write_text(json.dumps({
            'items': {ITEM['i']: ['LEGENDARY_WEAPON', 'BOW', 'RANGED_ITEM'],
                      '7000FFFF': ['WEAPON', 'BOW', 'RANGED_ITEM'],
                      '7000FFFE': ['ARMOUR', 'LIGHT', 'HEAD']},
            'names': {'LEGENDARY_WEAPON': 'Legendäre Waffe', 'WEAPON': 'Waffe',
                      'ARMOUR': 'Rüstung', 'LIGHT': 'Leichte Rüstung'},
            'type_names': {'BOW': 'Bogen', 'LIGHT': 'Leichte Rüstung'},
            'slot_names': {'HEAD': 'Kopf', 'RANGED_ITEM': 'Fernkampf'},
        }), encoding='utf-8')
        (de / 'mcp-sets.json').write_text(json.dumps({
            'sets': {'7000FAE9': ['Hunter', 56]}}), encoding='utf-8')
        (de / 'mcp-instances.json').write_text(json.dumps({
            'instances': {'7001A78B': [3, 23, 20]}}), encoding='utf-8')
        (de / 'mcp-areas.json').write_text(json.dumps({
            'areas': {'268450273': [40, 50]}}), encoding='utf-8')
        (de / 'mcp-class-guide.json').write_text(json.dumps({'classes': {
            'Hunter': {'description': ['Rolle: Schaden', 'Spielart: Fernkampf.'],
                       'specs': [{'name': 'Bogenmeister',
                                  'description': 'Ein stationärer Jäger.',
                                  'traits': ['Genauer Schuss', 'Schnelles Ziehen']}]},
        }}), encoding='utf-8')
        (de / 'mcp-classes.json').write_text(json.dumps({'rows': [
            ['Hunter', 'Jäger', 'Mensch · Elf', None, None, ''],
        ]}), encoding='utf-8')
        (de / 'mcp-class-profile.json').write_text(json.dumps({'classes': {
            'Hunter': {'name': 'Jäger', 'races': ['Mensch', 'Elf'],
                       'armour': [['Leichte Rüstung', 1], ['Mittlere Rüstung', 1]],
                       'weapons': [['Bogen', 1], ['Armbrust', 7]],
                       'quests': 21, 'deeds': 59, 'items': 2204},
        }}), encoding='utf-8')
        (de / 'mcp-class.json').write_text(json.dumps({
            'classes': {QUEST['i']: 'Hunter', '70005C1D': 'Hunter', '7000FAE9': 'Hunter'},
            'names': {'Hunter': ['Hunter', 'Jäger', 'Chasseur']},
        }), encoding='utf-8')
        (de / 'instances-index.json').write_text(json.dumps({'instances': []}), encoding='utf-8')
        (de / 'deed-redirects.json').write_text(json.dumps({'redirects': {}}), encoding='utf-8')

        self.data = data
        self.probe = self.tmp / 'probe.php'
        self.probe.write_text('<?php\n' + PROBE, encoding='utf-8')

    def run_requests(self, requests: list) -> list:
        request_file = self.tmp / 'requests.json'
        request_file.write_text(json.dumps(requests), encoding='utf-8')
        result = subprocess.run(
            ['php', str(self.probe), str(ROOT), str(self.data), str(request_file)],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_initialize_and_tools(self):
        out = self.run_requests([
            call({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                  'params': {'protocolVersion': '2025-06-18'}}),
            call({'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'}),
            call({'jsonrpc': '2.0', 'method': 'notifications/initialized'}),
        ])
        init = out[0]['body']['result']
        self.assertEqual(init['protocolVersion'], '2025-06-18')
        self.assertEqual(init['serverInfo']['name'], 'lotro-log-book-mcp')
        self.assertIn('minimum level', init['instructions'])
        self.assertIn('Answer with links', init['instructions'])
        self.assertIn('A named level is a band', init['instructions'])
        self.assertEqual(init['capabilities']['tools']['listChanged'], False)
        names = [tool['name'] for tool in out[1]['body']['result']['tools']]
        self.assertEqual(names, ['search_catalog', 'get_entry', 'plan_travel'])
        self.assertEqual(out[2]['status'], 202)
        self.assertIsNone(out[2]['body'])

    def test_unknown_version_falls_back(self):
        out = self.run_requests([
            {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
             'params': {'protocolVersion': '1999-01-01'}},
        ])
        self.assertEqual(out[0]['body']['result']['protocolVersion'], '2025-06-18')

    def test_search_defaults_to_quests_deeds_items(self):
        out = self.run_requests([
            {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'query': 'bogen', 'language': 'de'}}},
        ])
        result = out[0]['body']['result']
        self.assertFalse(result['isError'])
        data = result['structuredContent']
        self.assertEqual(data['type'], ['quest', 'deed', 'item'])
        self.assertEqual(data['total'], 2)
        self.assertEqual(data['results'][0]['name'], 'Bogen aus Eisenholz')
        self.assertEqual(data['results'][0]['url'],
                         BASE + '/de/gegenstand/7000FFFF/')
        self.assertIn('2 Treffer', result['content'][0]['text'])

    def test_item_filter_uses_minimum_level(self):
        out = self.run_requests([
            {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'query': 'bogen', 'type': 'item',
                                      'min_level': 50}}},
        ])
        data = out[0]['body']['result']['structuredContent']
        self.assertEqual([row['id'] for row in data['results']], ['7000FFFF'])
        self.assertEqual(data['results'][0]['min_level'], 58)

    def test_reward_filter(self):
        out = self.run_requests([
            {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'type': 'quest', 'reward': 'bogen'}}},
            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'type': 'quest', 'reward': 'sichel'}}},
        ])
        first = out[0]['body']['result']
        self.assertFalse(first['isError'])
        data = first['structuredContent']
        # "Bogen" matches "Bogen der Jagd" and the German compound "Jagdbogen".
        self.assertEqual(data['total'], 2)
        self.assertEqual([row['id'] for row in data['results']], [QUEST['i'], '70000096'])
        self.assertEqual(data['results'][0]['reward_matches'], ['Bogen der Jagd'])
        self.assertEqual(data['results'][1]['reward_matches'], ['Hals alter Jagdbogen'])
        self.assertIn('Bogen der Jagd', first['content'][0]['text'])
        self.assertEqual(out[1]['body']['result']['structuredContent']['total'], 0)

    def test_area_and_level_filter(self):
        out = self.run_requests([
            {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'type': 'deed', 'area': 'angmar'}}},
            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'query': 'prolog', 'max_level': 5}}},
        ])
        first = out[0]['body']['result']['structuredContent']
        self.assertEqual(first['total'], 1)
        self.assertEqual(first['results'][0]['type'], 'deed')
        second = out[1]['body']['result']['structuredContent']
        self.assertEqual([row['id'] for row in second['results']], ['70000096'])

    def test_limit_clamp_and_empty_query(self):
        out = self.run_requests([
            {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'query': 'bogen', 'limit': 999}}},
            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call',
             'params': {'name': 'search_catalog', 'arguments': {}}},
            {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'query': 'b'}}},
            {'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'query': 'test', 'type': 'ring'}}},
        ])
        self.assertFalse(out[0]['body']['result']['isError'])
        self.assertEqual(out[0]['body']['result']['structuredContent']['returned'], 2)
        for index in (1, 2, 3):
            self.assertTrue(out[index]['body']['result']['isError'])
        self.assertIn('Unknown type', out[3]['body']['result']['content'][0]['text'])

    def test_unknown_version_header_is_negotiated_down(self):
        # claude.ai's connector check sends a newer MCP-Protocol-Version header
        # and reads a plain 400 as "sign-in required". The endpoint therefore
        # takes an unknown header as a hint: initialize negotiates down and the
        # answer names the version it settled on.
        text = (ROOT / 'php' / 'public' / 'index.php').read_text(encoding='utf-8')
        self.assertNotIn('Unsupported MCP-Protocol-Version', text)
        self.assertIn("header('MCP-Protocol-Version: ' . Mcp::VERSIONS[0])", text)

    def test_class_filter(self):
        out = self.run_requests([
            call({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
                  'params': {'name': 'search_catalog',
                             'arguments': {'type': 'quest', 'class': 'Hunter'}}}),
            call({'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call',
                  'params': {'name': 'search_catalog',
                             'arguments': {'type': 'quest', 'class': 'Jäger'}}}),
            call({'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call',
                  'params': {'name': 'search_catalog',
                             'arguments': {'type': 'quest', 'class': 'Beorning'}}}),
            call({'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call',
                  'params': {'name': 'search_catalog',
                             'arguments': {'type': 'recipe', 'class': 'Hunter'}}}),
        ])
        for index in (0, 1):
            rows = out[index]['body']['result']['structuredContent']['results']
            self.assertEqual([row['id'] for row in rows], [QUEST['i']])
        self.assertTrue(out[2]['body']['result']['isError'])
        self.assertIn('Known classes: Hunter', out[2]['body']['result']['content'][0]['text'])
        self.assertTrue(out[3]['body']['result']['isError'])
        self.assertIn('applies to quests, deeds, items and sets',
                      out[3]['body']['result']['content'][0]['text'])

    def test_class_entry_and_search(self):
        out = self.run_requests([
            call({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
                  'params': {'name': 'search_catalog',
                             'arguments': {'type': 'class', 'query': 'Jäger'}}}),
            call({'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call',
                  'params': {'name': 'get_entry',
                             'arguments': {'type': 'class', 'id': 'Hunter'}}}),
            call({'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call',
                  'params': {'name': 'get_entry',
                             'arguments': {'type': 'class', 'id': 'Zauberer'}}}),
        ])
        rows = out[0]['body']['result']['structuredContent']['results']
        self.assertEqual([row['id'] for row in rows], ['Hunter'])
        entry = out[1]['body']['result']['structuredContent']
        self.assertEqual(entry['name'], 'Jäger')
        self.assertEqual(entry['url'], BASE + '/de/klassen/?klasse=Hunter')
        self.assertIn('Spielart: Fernkampf.', entry['description'])
        labels = [section['label'] for section in entry['sections']]
        self.assertEqual(labels, ['Spezialisierungen', 'Rassen', 'Rüstung', 'Waffen',
                                  'Im Katalog'])
        spec = entry['sections'][0]['items'][0]
        self.assertEqual(spec['text'], 'Bogenmeister')
        self.assertEqual(spec['extra'], 'Ein stationärer Jäger. · 2 Talente: '
                                        'Genauer Schuss, Schnelles Ziehen')
        weapons = entry['sections'][3]['items']
        self.assertEqual(weapons[0]['text'], 'Bogen')
        self.assertEqual(weapons[1]['extra'], 'ab Stufe 7')
        self.assertEqual(entry['sections'][4]['items'][0]['extra'], '21')
        self.assertTrue(out[2]['body']['result']['isError'])
        self.assertIn('Known classes: Hunter', out[2]['body']['result']['content'][0]['text'])

    def test_item_category_filter(self):
        out = self.run_requests([
            {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'type': 'item', 'category': 'Legendäre Waffe'}}},
            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'type': 'item', 'item_type': 'Bogen'}}},
            {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'type': 'item', 'category': 'LEGENDARY_WEAPON',
                                      'item_type': 'BOW'}}},
            {'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'type': 'item', 'category': 'Reittier'}}},
            {'jsonrpc': '2.0', 'id': 5, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'type': 'quest', 'category': 'WEAPON'}}},
            {'jsonrpc': '2.0', 'id': 6, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'type': 'item', 'category': 'Rüstung',
                                      'slot': 'Kopf'}}},
        ])
        first = out[0]['body']['result']['structuredContent']
        self.assertEqual([row['id'] for row in first['results']], [ITEM['i']])
        second = out[1]['body']['result']['structuredContent']
        self.assertEqual(set(row['id'] for row in second['results']), {'7000FFFF', ITEM['i']})
        third = out[2]['body']['result']['structuredContent']
        self.assertEqual([row['id'] for row in third['results']], [ITEM['i']])
        self.assertTrue(out[3]['body']['result']['isError'])
        self.assertIn('Known categories', out[3]['body']['result']['content'][0]['text'])
        self.assertTrue(out[4]['body']['result']['isError'])
        self.assertIn('applies to items', out[4]['body']['result']['content'][0]['text'])
        slots = out[5]['body']['result']['structuredContent']
        self.assertEqual([row['id'] for row in slots['results']], ['7000FFFE'])

    def test_recipe_profession_and_tier(self):
        out = self.run_requests([
            {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'profession': 'Drechsler', 'tier': 'Virtuose'}}},
            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'profession': 'WOODWORKER', 'tier': '4'}}},
            {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'profession': 'Förster'}}},
            {'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'profession': 'Bäcker'}}},
            {'jsonrpc': '2.0', 'id': 5, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'type': 'quest', 'profession': 'Drechsler'}}},
        ])
        for index in (0, 1):
            data = out[index]['body']['result']['structuredContent']
            self.assertEqual(data['type'], ['recipe'])
            self.assertEqual([row['id'] for row in data['results']], ['70001E76'])
        self.assertEqual(out[2]['body']['result']['structuredContent']['total'], 0)
        self.assertTrue(out[3]['body']['result']['isError'])
        self.assertIn('Known professions', out[3]['body']['result']['content'][0]['text'])
        self.assertTrue(out[4]['body']['result']['isError'])
        self.assertIn('applies to recipes', out[4]['body']['result']['content'][0]['text'])

    def test_travel_route(self):
        out = self.run_requests([
            {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
             'params': {'name': 'plan_travel', 'arguments': {'from': 'Bree', 'to': 'Rivendell'}}},
            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call',
             'params': {'name': 'plan_travel',
                        'arguments': {'from': '30.5S 51.2W', 'to': 'Rivendell'}}},
            {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call',
             'params': {'name': 'plan_travel',
                        'arguments': {'from': 'Bree', 'to': 'Rivendell',
                                      'avoid_swift': True}}},
            {'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call',
             'params': {'name': 'plan_travel',
                        'arguments': {'from': 'Bree-T', 'to': 'Rivendell'}}},
            {'jsonrpc': '2.0', 'id': 5, 'method': 'tools/call',
             'params': {'name': 'plan_travel',
                        'arguments': {'from': 'Bree', 'to': 'Nirgendwo'}}},
        ])
        route = out[0]['body']['result']['structuredContent']
        self.assertEqual(route['total'], 2)
        self.assertEqual(route['fare'], 550)
        self.assertEqual(route['level'], 35)
        self.assertTrue(route['legs'][1]['swift'])
        self.assertEqual(route['guide_skills'], ['Führer nach Rivendell'])
        self.assertIn('Tinnudir', out[0]['body']['result']['content'][0]['text'])
        coords = out[1]['body']['result']['structuredContent']
        self.assertEqual(coords['from'], 'Bree')
        no_swift = out[2]['body']['result']['structuredContent']
        self.assertTrue(no_swift['no_path'])
        self.assertEqual(out[3]['body']['result']['content'][0]['text'].count('Bree-'), 2)
        self.assertTrue(out[3]['body']['result']['isError'])
        self.assertIn('Mehrdeutig', out[3]['body']['result']['content'][0]['text'])
        self.assertTrue(out[4]['body']['result']['isError'])
        self.assertIn('No stable master', out[4]['body']['result']['content'][0]['text'])

    def test_set_instance_and_area_filters(self):
        out = self.run_requests([
            {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'type': 'set', 'class': 'Hunter'}}},
            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'type': 'set', 'min_level': 50, 'max_level': 60}}},
            {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'cluster': 'Defensiv'}}},
            {'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'players': 3, 'max_duration': 30}}},
            {'jsonrpc': '2.0', 'id': 5, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'type': 'area', 'min_level': 45, 'max_level': 45}}},
            {'jsonrpc': '2.0', 'id': 6, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'type': 'area', 'min_level': 60}}},
        ])
        self.assertEqual([r['id'] for r in out[0]['body']['result']['structuredContent']['results']],
                         ['7000FAE9'])
        self.assertEqual([r['id'] for r in out[1]['body']['result']['structuredContent']['results']],
                         ['7000FAE9'])
        self.assertEqual([r['id'] for r in out[2]['body']['result']['structuredContent']['results']],
                         ['7001A78B'])
        self.assertEqual([r['id'] for r in out[3]['body']['result']['structuredContent']['results']],
                         ['7001A78B'])
        self.assertEqual([r['id'] for r in out[4]['body']['result']['structuredContent']['results']],
                         ['268450273'])
        self.assertEqual(out[5]['body']['result']['structuredContent']['total'], 0)

    def test_profession_entry_and_search(self):
        out = self.run_requests([
            {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'type': 'profession', 'query': 'Drechsler',
                                      'language': 'de'}}},
            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call',
             'params': {'name': 'get_entry',
                        'arguments': {'type': 'profession', 'id': 'woodworker',
                                      'language': 'de'}}},
            {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call',
             'params': {'name': 'get_entry',
                        'arguments': {'type': 'profession', 'id': 'Bäcker',
                                      'language': 'de'}}},
        ])
        rows = out[0]['body']['result']['structuredContent']['results']
        self.assertEqual([row['id'] for row in rows], ['WOODWORKER'])
        entry = out[1]['body']['result']['structuredContent']
        self.assertEqual(entry['name'], 'Drechsler')
        self.assertEqual(entry['facts'], ['2 Rezepte'])
        self.assertEqual(entry['url'], BASE + '/de/handwerk/rezepte/?beruf=WOODWORKER')
        self.assertEqual(entry['sections'][0]['label'], 'Stufen')
        tier = entry['sections'][0]['items'][0]
        self.assertEqual(tier['text'], 'Lehrling')
        self.assertEqual(tier['extra'], '2 Rezepte · Beispiele: Lebethron-Armbrust, Eschenbogen')
        self.assertTrue(out[2]['body']['result']['isError'])
        self.assertIn('Known professions', out[2]['body']['result']['content'][0]['text'])

    def test_entry_hides_objectives_by_default(self):
        out = self.run_requests([
            {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
             'params': {'name': 'get_entry',
                        'arguments': {'id': '700000A4', 'type': 'quest'}}},
        ])
        result = out[0]['body']['result']
        self.assertFalse(result['isError'])
        entry = result['structuredContent']
        self.assertEqual(entry['type'], 'quest')
        self.assertEqual(entry['url'], BASE + '/de/aufgabe/700000A4/')
        self.assertTrue(entry['objectives_hidden'])
        labels = [section['label'] for section in entry['sections']]
        self.assertIn('Auftraggeber', labels)
        self.assertNotIn('Ziele und Schritte', labels)
        self.assertIn('include_objectives=true', result['content'][0]['text'])
        giver = next(section for section in entry['sections']
                     if section['label'] == 'Auftraggeber')
        self.assertEqual(giver['items'][0]['url'], BASE + '/de/auftraggeber/700000A2/')
        rewards = next(section for section in entry['sections'] if section['label'] == 'Belohnungen')
        self.assertEqual(rewards['items'][0]['text'], 'Bogen der Jagd')

    def test_entry_with_objectives_and_other_types(self):
        out = self.run_requests([
            {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
             'params': {'name': 'get_entry',
                        'arguments': {'id': '700000A4', 'type': 'quest',
                                      'include_objectives': True}}},
            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call',
             'params': {'name': 'get_entry',
                        'arguments': {'id': '70005C1D', 'type': 'deed',
                                      'include_objectives': True}}},
            {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call',
             'params': {'name': 'get_entry',
                        'arguments': {'id': '700010C3', 'type': 'item'}}},
            {'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call',
             'params': {'name': 'get_entry',
                        'arguments': {'id': '700000A2', 'type': 'quest-giver'}}},
        ])
        quest = out[0]['body']['result']['structuredContent']
        self.assertFalse(quest['objectives_hidden'])
        objectives = next(section for section in quest['sections']
                          if section['label'] == 'Ziele und Schritte')
        self.assertEqual(objectives['items'][0]['text'], 'Sprecht mit Wíli westlich von Frerins Platz')
        deed = out[1]['body']['result']['structuredContent']
        self.assertEqual(deed['facts'][0], 'Stufe 43')
        self.assertEqual(deed['sections'][0]['items'][0]['text'], 'LOTRO-Punkte 10')
        item = out[2]['body']['result']['structuredContent']
        self.assertEqual(item['facts'][0], 'Bogen')
        self.assertEqual(item['sections'][0]['label'], 'Werte')
        self.assertEqual(item['sections'][1]['label'], 'Woher')
        giver = out[3]['body']['result']['structuredContent']
        self.assertEqual(giver['sections'][0]['label'], 'Orte')
        self.assertEqual(giver['sections'][0]['items'][0]['text'], 'Thorins Tor')

    def test_type_aliases_resolve(self):
        """Models shorten "quest-giver" to "giver"; the French segment is "zone"."""
        out = self.run_requests([
            {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'type': 'giver', 'query': 'Dwalin'}}},
            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call',
             'params': {'name': 'get_entry',
                        'arguments': {'id': '700000A2', 'type': 'Giver'}}},
            {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'type': 'zone', 'min_level': 45,
                                      'max_level': 45}}},
            {'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'type': 'givers', 'query': 'Dwalin'}}},
        ])
        hits = out[0]['body']['result']['structuredContent']
        self.assertEqual(hits['results'][0]['type'], 'quest-giver')
        entry = out[1]['body']['result']['structuredContent']
        self.assertEqual(entry['type'], 'quest-giver')
        self.assertEqual(entry['name'], 'Dwalin')
        zones = out[2]['body']['result']['structuredContent']
        self.assertEqual([row['name'] for row in zones['results']], ['Helms Klamm'])
        unknown = out[3]['body']['result']
        self.assertTrue(unknown['isError'])
        self.assertIn('Unknown type', unknown['content'][0]['text'])

    def test_item_sources_carry_places_and_vendors(self):
        out = self.run_requests([
            {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
             'params': {'name': 'get_entry',
                        'arguments': {'id': '700534FB', 'type': 'item'}}},
        ])
        entry = out[0]['body']['result']['structuredContent']
        labels = [section['label'] for section in entry['sections']]
        self.assertEqual(labels, ['Aufgaben', 'Vorkommen', 'Händler', 'Wofür'])
        # The quest source stands once, under its group, not again as "Woher".
        self.assertNotIn('Woher', labels)
        quest = entry['sections'][0]['items']
        self.assertEqual(len(quest), 1)
        self.assertEqual(quest[0]['url'], BASE + '/de/aufgabe/70000036/')
        spots = entry['sections'][1]['items'][0]
        self.assertEqual(spots['text'], 'Schwere Totholzzweige aus Mordor')
        self.assertEqual(spots['extra'],
                         'Förster · Stufe 13 — Mordor › Gorgoroth: Cirith Ungol (236), '
                         'Parth Daenath (210)')
        vendors = entry['sections'][2]
        self.assertEqual(len(vendors['items']), 5)
        self.assertEqual(vendors['note'], '1 weitere')
        self.assertEqual(vendors['items'][0]['extra'], 'Eriador › Breeland › Bree')
        self.assertEqual(vendors['items'][0]['url'], BASE + '/de/haendler/70003000/')

    def test_item_area_search(self):
        out = self.run_requests([
            {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'type': 'item', 'area': 'gorgoroth'}}},
        ])
        rows = out[0]['body']['result']['structuredContent']['results']
        self.assertEqual([row['id'] for row in rows], ['700534FB'])
        self.assertEqual(rows[0]['context'], 'Mordor › Gorgoroth')

    def test_entry_errors(self):
        out = self.run_requests([
            {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
             'params': {'name': 'get_entry',
                        'arguments': {'id': 'ZZZ', 'type': 'quest'}}},
            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call',
             'params': {'name': 'get_entry',
                        'arguments': {'id': '700000A4', 'type': 'ring'}}},
            {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call',
             'params': {'name': 'get_entry',
                        'arguments': {'id': '70000099', 'type': 'quest'}}},
            {'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call',
             'params': {'name': 'nope', 'arguments': {}}},
            {'jsonrpc': '2.0', 'id': 5, 'method': 'does/not/exist'},
            {'jsonrpc': '2.0', 'id': 6, 'method': 'ping'},
        ])
        for index in range(0, 4):
            self.assertTrue(out[index]['body']['result']['isError'], out[index])
        self.assertIn('Invalid id', out[0]['body']['result']['content'][0]['text'])
        self.assertIn('Unknown type', out[1]['body']['result']['content'][0]['text'])
        self.assertIn('No quest with id', out[2]['body']['result']['content'][0]['text'])
        self.assertIn('Unknown tool', out[3]['body']['result']['content'][0]['text'])
        self.assertEqual(out[4]['body']['error']['code'], -32601)
        self.assertEqual(out[5]['body']['result'], {})

    def test_language_french(self):
        out = self.run_requests([
            {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
             'params': {'name': 'search_catalog',
                        'arguments': {'query': 'bogen', 'type': 'item',
                                      'language': 'fr'}}},
        ])
        # No French index in the fixture: the answer is empty, not an error,
        # and the labels follow the requested language.
        result = out[0]['body']['result']
        self.assertFalse(result['isError'])
        self.assertIn('Aucun résultat', result['content'][0]['text'])

    def test_rate_limit_and_aggregate_counter(self):
        probe = self.tmp / 'state.php'
        probe.write_text('<?php\n' + r'''require $argv[1] . '/php/src/Catalogue.php';
require $argv[1] . '/php/src/Data.php';
require $argv[1] . '/php/src/Mcp.php';
$mcp = new \Llb\Mcp(new \Llb\Catalogue($argv[2] . '/labels.json', 'https://llb.sirhexalot.de'),
    new \Llb\Data($argv[2]), 'de', $argv[3]);
$allowed = [];
for ($i = 0; $i < 61; $i++) {
    $allowed[] = $mcp->allow('192.0.2.7');
}
echo json_encode($allowed);
''', encoding='utf-8')
        state = self.tmp / 'state'
        state.mkdir()
        result = subprocess.run(
            ['php', str(probe), str(ROOT), str(self.data), str(state)],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        allowed = json.loads(result.stdout)
        self.assertEqual(allowed.count(True), 60)
        self.assertEqual(allowed[-1], False)
        self.assertTrue((state / 'llb-mcp-rate.json').is_file())

    def test_usage_metadata_per_call(self):
        probe = self.tmp / 'usage.php'
        probe.write_text('<?php\n' + r'''require $argv[1] . '/php/src/Catalogue.php';
require $argv[1] . '/php/src/Data.php';
require $argv[1] . '/php/src/Mcp.php';
require $argv[1] . '/php/src/McpNutzung.php';
$mcp = new \Llb\Mcp(new \Llb\Catalogue($argv[2] . '/labels.json', 'https://llb.sirhexalot.de'),
    new \Llb\Data($argv[2]), 'de', null, null);
$out = [];
$mcp->handle(['jsonrpc' => '2.0', 'id' => 1, 'method' => 'tools/call',
    'params' => ['name' => 'search_catalog', 'arguments' => ['query' => 'bogen']]]);
$out['search'] = $mcp->letzteNutzung();
$mcp->handle(['jsonrpc' => '2.0', 'id' => 2, 'method' => 'tools/call',
    'params' => ['name' => 'search_catalog',
                 'arguments' => ['query' => 'sichel', 'type' => 'item']]]);
$out['empty'] = $mcp->letzteNutzung();
$mcp->handle(['jsonrpc' => '2.0', 'id' => 3, 'method' => 'tools/call',
    'params' => ['name' => 'get_entry',
                 'arguments' => ['id' => '700000A4', 'type' => 'quest']]]);
$out['entry'] = $mcp->letzteNutzung();
$mcp->handle(['jsonrpc' => '2.0', 'id' => 4, 'method' => 'tools/call',
    'params' => ['name' => 'get_entry',
                 'arguments' => ['id' => '700000A4', 'type' => 'ring']]]);
$out['error'] = $mcp->letzteNutzung();
$mcp->handle(['jsonrpc' => '2.0', 'id' => 5, 'method' => 'ping']);
$out['ping'] = $mcp->letzteNutzung();
echo json_encode($out);
''', encoding='utf-8')
        result = subprocess.run(
            ['php', str(probe), str(ROOT), str(self.data)],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        out = json.loads(result.stdout)
        self.assertEqual(out['search'], ['search_catalog', 'de', 'default', ['query'], 'treffer'])
        self.assertEqual(out['empty'], ['search_catalog', 'de', 'item', ['query', 'type'], 'leer'])
        self.assertEqual(out['entry'], ['get_entry', 'de', 'quest', [], 'treffer'])
        self.assertEqual(out['error'], ['get_entry', 'de', '', [], 'fehler'])
        self.assertIsNone(out['ping'])

    def test_usage_values_come_from_resolved_catalogue_data(self):
        requests = [
            ('search_catalog', {'query': 'private note', 'reward': 'private reward',
                                'type': 'item', 'category': 'Legendäre Waffe',
                                'area': 'Helms Klamm', 'min_level': 0, 'max_level': 201}),
            ('search_catalog', {'area': 'private place'}),
            ('get_entry', {'type': 'quest', 'id': '700000a4'}),
            ('get_entry', {'type': 'quest', 'id': '70000000'}),
            ('plan_travel', {'from': 'Bree', 'to': 'Rivendell'}),
        ]
        code = r'''require 'vendor/autoload.php';
$mcp = new \Llb\Mcp(new \Llb\Catalogue($argv[1] . '/labels.json', 'https://llb.sirhexalot.de'),
    new \Llb\Data($argv[1]), 'de', null, new \Llb\McpNutzung('/nonexistent/llb.env'));
$usage = new ReflectionProperty($mcp, 'lastUsageValues');
$out = [];
foreach (json_decode($argv[2], true) as [$name, $arguments]) {
    $mcp->handle(['jsonrpc' => '2.0', 'id' => 1, 'method' => 'tools/call',
        'params' => ['name' => $name, 'arguments' => $arguments]]);
    $out[] = array_filter($usage->getValue($mcp), static fn ($value) => $value !== null && $value !== '');
}
echo json_encode($out);
'''
        result = subprocess.run(
            ['php', '-r', code, str(self.data), json.dumps(requests)], cwd=ROOT,
            capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout), [
            {'category': 'LEGENDARY_WEAPON', 'min_level': 0, 'area': '268450273'},
            [], {'id': '700000A4'}, [], {'from': '1', 'to': '3'},
        ])


class McpIndexTest(unittest.TestCase):
    def test_index_from_shards(self):
        from mcp_index import baue
        tmp = Path(tempfile.mkdtemp(prefix='llb-mcp-index-'))
        self.addCleanup(shutil.rmtree, tmp, True)
        de = tmp / 'de'

        def shards(kind: str, entities: dict):
            folder = de / kind
            folder.mkdir(parents=True, exist_ok=True)
            grouped: dict = {}
            for ident, value in entities.items():
                grouped.setdefault(shard(ident), {})[ident] = value
            for part, records in grouped.items():
                (folder / (part + '.json')).write_text(
                    json.dumps({'entities': records}, ensure_ascii=False), encoding='utf-8')

        shards('q', {'700000A4': QUEST})
        shards('d', {'70005C1D': {'i': '70005C1D', 'n': 'Wurm-Bezwinger',
                                   'f': ['Eriador', 'Angmar'], 'l': '43'}})
        shards('i', {ITEM['i']: ITEM,
                     '700534FB': {'name': 'Stamm Mordor-Totholz', 'l': '116', 'ml': '116'}})
        shards('recipe', {'70001E76': ['Lebethron-Armbrust', 4, 34, 'Drechsler',
                                       'Virtuose', 'Fernkampfwaffen (Stufe 32)', [], [],
                                       'Edle Lebethron-Armbrust', 'WOODWORKER', '70001E76']})
        shards('title', {'70001DAA': {'n': {'de': 'Meister'}, 'name': 'Meister',
                                      'k': ['Crafting']}})
        shards('set', {'7000FAE9': {'id': '7000FAE9', 'name': 'Rüstung des Reihenwächters'}})
        shards('giver', {'700000A2': {'id': '700000A2', 'name': 'Dwalin'}})
        shards('page-giver', {'700000A2': {
            'id': '700000A2', 'name': 'Dwalin',
            'places': [{'chain': [{'name': 'Eriador'}, {'name': 'Ered Luin'}]}],
            'quests': [{'name': 'Prolog: Die Weisheit der Drosseln'}],
        }})
        shards('vendor', {'70003694': {'id': '70003694', 'name': 'Schmiedin'}})
        shards('page-vendor', {'70003694': {
            'id': '70003694', 'name': 'Schmiedin',
            'places': [{'chain': [{'name': 'Eriador'}, {'name': 'Das Auenland'}]}],
            'items': [{'name': 'Besteckform aus Bronze'}], 'offers': [],
            'type': 'barter',
        }})
        shards('l', {'70003C2E': {'id': '70003C2E', 'name': 'Feste Baranor',
                                  'ort': 'Chetwald', 'kette': [{'name': 'Breeland'}]}})
        shards('area', {'268450273': {'id': '268450273', 'name': 'Helms Klamm',
                                      'region': 'Rohan'}})
        (de / 'instances-index.json').write_text(json.dumps({'instances': [
            {'id': '7001A78B', 'name': 'Die Belagerung von Gondamon',
             'cluster': 'Defensiv', 'level': 20, 'search': 'gondamon defensiv'},
        ]}), encoding='utf-8')
        (de / 'mcp-item-areas.json').write_text(json.dumps({'areas': {
            '700534FB': 'Mordor › Gorgoroth'}}), encoding='utf-8')

        total = baue(tmp, 'de')
        self.assertEqual(total, 12)
        quests = json.loads((de / 'mcp-quest.json').read_text(encoding='utf-8'))['rows']
        self.assertEqual(quests[0][0], QUEST['i'])
        self.assertEqual(quests[0][2], 'Eriador › Ered Luin › Thorins Tor')
        self.assertEqual(quests[0][3], 8)
        self.assertEqual(quests[0][5], 'Dwalin')
        self.assertEqual(quests[0][6], 'Bogen der Jagd')
        items = {row[0]: row for row in json.loads(
            (de / 'mcp-item.json').read_text(encoding='utf-8'))['rows']}
        self.assertEqual(items[ITEM['i']][2], '')
        self.assertEqual(items['700534FB'][2], 'Mordor › Gorgoroth')
        self.assertEqual(items[ITEM['i']][3:5], [48, 45])
        recipes = json.loads((de / 'mcp-recipe.json').read_text(encoding='utf-8'))['rows']
        self.assertEqual(recipes[0][2], 'Drechsler · Fernkampfwaffen (Stufe 32)')
        self.assertEqual(recipes[0][3], 34)
        landmarks = json.loads((de / 'mcp-landmark.json').read_text(encoding='utf-8'))['rows']
        self.assertEqual(landmarks[0][2], 'Chetwald · Breeland')
        instances = json.loads((de / 'mcp-instance.json').read_text(encoding='utf-8'))['rows']
        self.assertEqual(instances[0][0], '7001A78B')
        self.assertEqual(instances[0][5], 'gondamon defensiv')
        givers = json.loads((de / 'mcp-quest-giver.json').read_text(encoding='utf-8'))['rows']
        self.assertEqual(givers[0][2], 'Eriador › Ered Luin')
        self.assertIn('Prolog: Die Weisheit der Drosseln', givers[0][5])
        vendors = json.loads((de / 'mcp-vendor.json').read_text(encoding='utf-8'))['rows']
        self.assertEqual(vendors[0][2], 'Eriador › Das Auenland')
        self.assertIn('Besteckform aus Bronze', vendors[0][5])
        self.assertIn('Tauschhändler', vendors[0][5])
        areas = json.loads((de / 'mcp-area.json').read_text(encoding='utf-8'))['rows']
        self.assertEqual(areas[0][2], 'Rohan')


if __name__ == '__main__':
    unittest.main()
