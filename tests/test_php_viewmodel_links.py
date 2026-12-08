"""Canonical map links use the actual map tier and every quest path segment."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

from build_php_data import build_relations, load_language
from php_viewmodel import ViewBuilder, landmark_view, quest_view
from catalogue_reader import record


class ViewModelLinksTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = load_language('de')
        cls.maps = {str(entry['idx']): entry for entry in cls.model['maps']}
        cls.builder = ViewBuilder('de', cls.model, cls.maps)
        cls.relations = build_relations(cls.model['quests'])

    def test_landmark_parent_map_uses_its_real_entity_type(self):
        page = landmark_view(self.builder, {
            'id': 'TEST0001', 'name': 'Testlandmarke', 'map': 268437713,
            'targets': [],
        })
        self.assertEqual(page['place']['map_url'], '/de/gebiet/268437713/')
        self.assertEqual(page['place']['region'], {
            'url': '/de/gebiet/268437592/', 'text': 'Trollhöhen',
        })

    def test_map_link_does_not_publish_technical_map_names(self):
        builder = ViewBuilder('de', self.model, {
            '123': {'idx': 123, 'name': 'Karte 123', 'tier': 2},
        })
        self.assertIsNone(builder.map_link(123, 'Karte 123'))

    def test_every_named_quest_path_segment_gets_its_map_link(self):
        quest = next(row for row in self.model['quests']
                     if len(row.get('f') or []) == len(row.get('fk') or []) > 2)
        page = quest_view(self.builder, dict(
            quest, rel=self.relations[quest['i']],
        ))
        self.assertEqual(len(page['area_trail']), len(quest['f']))
        for index, crumb in enumerate(page['area_trail']):
            map_entry = self.maps[str(quest['fk'][index])]
            kind = 'region' if map_entry.get('tier') == 1 else 'gebiet'
            self.assertEqual(crumb['url'], '/de/%s/%s/' % (kind, quest['fk'][index]))

    def test_shareable_and_raid_facts_are_conditional(self):
        quest = next(row for row in self.model['quests'])
        # The data may already carry these flags; the control is the function's
        # condition, so the base row is cleared first.
        basis = {key: value for key, value in quest.items() if key not in ('shareable', 'raid')}
        page = quest_view(self.builder, dict(basis, rel=self.relations[quest['i']],
                                             shareable=True, raid=True))
        self.assertEqual([row['label'] for row in page['facts']], ['Teilbar', 'Schlachtzug'])
        self.assertEqual([row['text'] for row in page['facts']], ['Ja', 'Ja'])
        without = quest_view(self.builder, dict(basis, rel=self.relations[quest['i']]))
        self.assertEqual(without['facts'], [])

    def test_shareable_and_raid_labels_are_translated(self):
        from texte_i18n import text
        self.assertEqual(text('de', 'word.shareable'), 'Teilbar')
        self.assertEqual(text('de', 'word.raid'), 'Schlachtzug')
        self.assertEqual(text('en', 'word.shareable'), 'Shareable')
        self.assertEqual(text('en', 'word.raid'), 'Raid')
        self.assertEqual(text('en', 'word.yes'), 'Yes')
        self.assertEqual(text('fr', 'word.shareable'), 'Partageable')
        self.assertEqual(text('fr', 'word.raid'), 'Raid')
        self.assertEqual(text('fr', 'word.yes'), 'Oui')

    def test_catalogue_flags_reach_web_record(self):
        source = {'id': '00000001', 'name': 'Example', 'level': None, 'path': [],
                  'shareable': True, 'raid': True}
        self.assertEqual({key: record(source)[key] for key in ('shareable', 'raid')},
                         {'shareable': True, 'raid': True})
        source['shareable'] = False
        self.assertEqual(record(source).get('shareable'), None)


if __name__ == '__main__':
    unittest.main()
