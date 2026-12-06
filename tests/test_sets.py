"""The set foundation preserves source IDs, missing pieces and bonus semantics.

Sets, stats and effects come from the neutral catalogue; only the class and
armour-type labels are still read from the Companion lore directory.
"""
import json
import tempfile
import unittest
from pathlib import Path
from xml.sax.saxutils import quoteattr

from build_sets import LANGS, build, identifier, bonus_text


def xml_labels(values):
    return '<labels>' + ''.join('<label key=%s value=%s/>' % (quoteattr(k), quoteattr(v))
                                for k, v in values.items()) + '</labels>'


def texts(value):
    return {lang: value for lang in LANGS}


class SetsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.lore = Path(self.temp.name)
        (self.lore / 'classes.xml').write_text('<classes><class id="3" key="Hunter"/></classes>')
        for lang in LANGS:
            folder = self.lore / 'labels' / lang
            folder.mkdir(parents=True)
            (folder / 'classes.xml').write_text(xml_labels({'3': 'Hunter'}), encoding='utf-8')

        self.item = identifier('1879480885')
        self.missing = identifier('1879481097')
        self.items_meta = {
            'schema': 1, 'kind': 'item-meta', 'items': [
                {'id': int(self.item, 16), 'name': texts('Helm'), 'class': 5},
                {'id': int(self.missing, 16), 'name': texts('Source name'), 'class': 5},
            ]}
        self.stats = {'schema': 1, 'kind': 'stats', 'stats': [
            {'id': 1, 'key': 'DURATION', 'type': None, 'percentage': False,
             'names': texts('Duration')},
            {'id': 2, 'key': 'Vitality', 'legacy_key': 'VITALITY', 'type': 'INTEGER',
             'percentage': False, 'names': texts('Vitality')},
        ]}
        self.effects = {'schema': 1, 'kind': 'effects', 'effects': [
            {'id': 42, 'name': texts('DNT - effect'), 'icon': 1}]}
        self.item_sets = {'schema': 1, 'kind': 'item-sets', 'sets': [
            {'id': identifier('1879481188'), 'name': texts('Same name\n(Max Level: 154)'),
             'level': 515, 'required_level': None, 'max_level': 154,
             'members': [self.item, self.missing], 'bonuses': [{
                 'count': 2,
                 'mods': [
                     {'kind': 'stat', 'stat': 'DURATION', 'operation': 6, 'constant': 5.0},
                     {'kind': 'stat', 'stat': 'VITALITY', 'operation': 7,
                      'progression': '%08X' % 1234},
                     {'kind': 'special_effect', 'label_key': 'key:description',
                      'label': texts('A recorded effect.')},
                 ],
                 'effects': [{'id': 42, 'spellcraft': -1.0}], 'scripts': []}]},
            {'id': identifier('1879481189'), 'name': texts('Same name'), 'level': None,
             'required_level': None, 'max_level': None,
             'members': [self.item, self.item], 'bonuses': []},
            {'id': identifier('1879481190'), 'name': texts('Empty set'), 'level': None,
             'required_level': None, 'max_level': None, 'members': [], 'bonuses': []},
        ]}
        self.neutral = {}
        for key, value in (('item_sets', self.item_sets), ('effects', self.effects),
                           ('stats', self.stats), ('items_meta', self.items_meta)):
            path = Path(self.temp.name) / (key + '.json')
            path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')
            self.neutral[key] = path
        self.items = {self.item: {'n': {lang: 'Helm' for lang in LANGS}, 'ic': 123}}
        self.details = {self.item: {'set': '1879481188', 'category': 'ARMOUR',
                                   'subtype': 'MEDIUM', 'minLevel': 150, 'level': 523,
                                   'requiredClass': 'Hunter'}}

    def test_stable_ids_and_missing_members(self):
        catalogue, report, indexes = build(self.neutral, self.lore, self.items, self.details)
        self.assertEqual(len(catalogue['sets']), 3, 'Same names must not merge sets')
        first = catalogue['sets'][identifier('1879481188')]
        self.assertEqual(first['name']['de'], 'Same name')
        self.assertEqual(first['source_metadata'], {'level': '515', 'maxLevel': '154'})
        self.assertNotIn('min_level', first, 'Source metadata is not a level interval')
        self.assertEqual(len(first['members']), 2)
        self.assertFalse(first['members'][1]['available'])
        counts = report['counts']['problems']
        self.assertEqual(counts['missing_item'], 1)
        self.assertEqual(counts['duplicate_member'], 1)
        self.assertEqual(counts['conflicting_membership'], 1)
        self.assertEqual(counts['empty_set'], 1)
        for lang in LANGS:
            self.assertEqual(len(indexes[lang]['sets']), 2)
            witness = indexes[lang]['sets'][0]['members'][0]
            self.assertEqual(witness['class'], 'Hunter')
            self.assertEqual(witness['armour'], 'MEDIUM')
            self.assertEqual(witness['min_level'], 150)

    def test_bonus_definitions_not_guessed(self):
        catalogue, report, _ = build(self.neutral, self.lore, self.items, self.details)
        entries = catalogue['sets'][identifier('1879481188')]['bonuses'][0]['entries']
        self.assertEqual(entries[0]['source']['operator'], 'SUBSTRACT')
        self.assertFalse(entries[0]['display_ready'], 'No invented unit or evaluated value')
        self.assertEqual(entries[1]['mode'], 'scaling')
        self.assertFalse(entries[1]['display_ready'])
        self.assertTrue(entries[2]['display_ready'])
        self.assertFalse(entries[3]['display_ready'], 'DNT must not become player text')
        self.assertEqual(entries[3]['labels']['de'], '')

    def test_deterministic_and_no_account_data(self):
        a = json.dumps(build(self.neutral, self.lore, self.items, self.details), sort_keys=True)
        self.assertEqual(a, json.dumps(build(self.neutral, self.lore, self.items, self.details),
                                       sort_keys=True))
        self.assertNotIn(str(self.lore), a)

    def test_invalid_and_duplicate_ids_fail(self):
        for value in ['0', '-1', '4294967296']:
            with self.assertRaises(ValueError):
                identifier(value)
        self.item_sets['sets'].append(dict(self.item_sets['sets'][0]))
        (self.neutral['item_sets']).write_text(json.dumps(self.item_sets), encoding='utf-8')
        with self.assertRaises(ValueError):
            build(self.neutral, self.lore, self.items, self.details)

    def test_typed_constants_and_operators(self):
        translated = {lang: 'Stat' for lang in LANGS}
        pct = {'isPercentage': 'true'}
        integer = {'type': 'INTEGER'}
        row = ET_from('<stat constant="15.000001"/>')
        self.assertEqual(bonus_text(row, translated, pct)['en'], 'Stat: +15 %')
        row = ET_from('<stat constant="2.5" operator="SUBSTRACT"/>')
        self.assertEqual(bonus_text(row, translated, pct)['de'], 'Stat: -2,5 %')
        self.assertEqual(bonus_text(ET_from('<stat constant="5" operator="SET"/>'), translated, integer)['en'], 'Stat: 5')
        self.assertIsNone(bonus_text(ET_from('<stat constant="5" operator="UNKNOWN"/>'), translated, integer))
        self.assertIsNone(bonus_text(ET_from('<stat constant="NaN"/>'), translated, integer))
        self.assertIsNone(bonus_text(ET_from('<stat scaling="1234"/>'), translated, integer))
        self.assertIsNone(bonus_text(ET_from('<stat constant="5"/>'), translated, {}), 'No guessed duration unit')

    def test_authored_override_and_unresolved_templates(self):
        row = ET_from('<stat scaling="1234" descriptionOverride="key:text"/>')
        text = {lang: 'A complete source description.' for lang in LANGS}
        self.assertEqual(bonus_text(row, text, {}), text)
        text['fr'] = 'Effect %s'
        self.assertIsNone(bonus_text(row, text, {}))

    def test_multiple_classes_use_source_keys(self):
        (self.lore / 'classes.xml').write_text('<classes><class id="3" key="Hunter"/><class id="4" key="Burglar"/></classes>')
        for lang in LANGS:
            (self.lore / 'labels' / lang / 'classes.xml').write_text(xml_labels({'3': 'Hunter', '4': 'Burglar'}))
        self.details[self.item]['requiredClass'] = 'Hunter;Burglar'
        catalogue, report, indexes = build(self.neutral, self.lore, self.items, self.details)
        member = catalogue['sets'][identifier('1879481188')]['members'][0]
        self.assertTrue(member['class_known'])
        self.assertEqual(member['classes'], ['Hunter', 'Burglar'])
        self.assertEqual(member['class_labels']['de'], 'Hunter / Burglar')
        self.assertNotIn('unknown_class', report['counts']['problems'])

    def test_missing_piece_can_still_have_a_source_name(self):
        catalogue, _, _ = build(self.neutral, self.lore, self.items, self.details)
        member = catalogue['sets'][identifier('1879481188')]['members'][1]
        self.assertEqual(member['name']['de'], 'Source name')
        self.assertFalse(member['available'], 'A translated name does not create an item page')


def ET_from(text):
    import xml.etree.ElementTree as ET
    return ET.fromstring(text)


if __name__ == '__main__':
    unittest.main()
