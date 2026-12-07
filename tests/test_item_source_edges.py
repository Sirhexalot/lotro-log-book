"""Build-time item provenance edges and the no-source notice."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

from item_source_edges import item_source_edges


class ItemSourceEdgeTests(unittest.TestCase):
    def test_build_index_keeps_each_source_kind_and_only_published_vendor_ids(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            files = {
                'vendor-edges.json': {'edges': [
                    {'kind': 'sold_by', 'from': {'type': 'item', 'id': 'I1'},
                     'to': {'type': 'vendor', 'id': 'V1'}},
                    {'kind': 'bartered_for', 'from': {'type': 'item', 'id': 'I1'},
                     'to': {'type': 'vendor', 'id': 'V2'}},
                    {'kind': 'sold_by', 'from': {'type': 'item', 'id': 'I1'},
                     'to': {'type': 'vendor', 'id': 'V3'}},
                ]},
                'container-edges.json': {'edges': [
                    {'kind': 'dropped_in', 'from': {'type': 'item', 'id': 'I1'},
                     'to': {'type': 'container', 'id': 'C1'}},
                ]},
                'containers.json': {'containers': {
                    'C1': {'name': {'de': 'Truhe', 'en': 'Chest', 'fr': 'Coffre'},
                           'tier': '2', 'rows': []},
                }},
                'edges-de.json': {'edges': [
                    {'kind': 'reward', 'from': {'type': 'quest', 'id': 'Q1'},
                     'to': {'type': 'item', 'id': 'I1'}},
                ]},
                'recipe-edges.json': {'edges': [
                    {'kind': 'result', 'from': {'type': 'recipe', 'id': 'R1'},
                     'to': {'type': 'item', 'id': 'I1'},
                     'attributes': {'critical': True}},
                ]},
            }
            for name, value in files.items():
                (root / name).write_text(json.dumps(value), encoding='utf-8')

            indexed = item_source_edges(
                root, 'de', {'I1'}, {'V1', 'V2'}, {'R1'}, {'Q1'}, set(), {'C1'})

        self.assertEqual(set(indexed['vendor']['I1']), {'V1'})
        self.assertNotIn('barter', indexed)
        self.assertEqual(indexed['container']['I1']['C1']['name'], 'Truhe')
        self.assertEqual(set(indexed['task']['I1']), {'Q1'})
        self.assertEqual(indexed['recipe']['I1']['R1']['attributes']['critical'], True)

    def test_no_source_sentence_is_present_in_each_language(self):
        expected = {
            'de': 'Für diesen Gegenstand ist hier keine Quelle aufgeführt.',
            'en': 'No source is listed here for this item.',
            'fr': 'Aucune source n’est indiquée ici pour cet objet.',
        }
        for language, sentence in expected.items():
            dictionary = json.loads((ROOT / f'i18n/{language}.json').read_text(
                encoding='utf-8'))
            self.assertEqual(dictionary['texte']['word.item_no_source'], sentence)
        template = (ROOT / 'php/templates/entity/item.twig').read_text(encoding='utf-8')
        self.assertIn("not page.has_where_from|default(false)", template)
        self.assertIn("t('word.item_no_source')", template)

        data_root = Path(os.environ.get('LLB_DATA') or
                         Path.home() / '.cache/llb-php/phpdata')
        for language in expected:
            item_ids = set()
            for shard in (data_root / language / 'page-i').glob('*.json'):
                data = json.loads(shard.read_text(encoding='utf-8'))
                item_ids.update(ident for ident, page in data['entities'].items()
                                if not page.get('has_where_from', False))
            self.assertTrue(item_ids, language)


if __name__ == '__main__':
    unittest.main()
