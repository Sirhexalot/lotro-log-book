"""Fast, synthetic checks for the read-only map-source audit."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

from audit_kartenquellen import (  # noqa: E402
    MapIndex, marker_map, marker_rows, number, parse_pair,
)


class FakeMaps:
    maps = {
        10: {'id': 10, 'region': 2, 'west': -10, 'east': 10,
             'south': -10, 'north': 10, 'bounds': True},
        11: {'id': 11, 'region': 2, 'west': -2, 'east': 2,
             'south': -2, 'north': 2, 'bounds': True},
    }

    @staticmethod
    def contains(entry, lat, lon):
        return entry['south'] <= lat <= entry['north'] and entry['west'] <= lon <= entry['east']

    @staticmethod
    def depth(ident):
        return {10: 1, 11: 2}[ident]


class AuditMapSourceTests(unittest.TestCase):
    def setUp(self):
        self.index = MapIndex(FakeMaps())

    def test_world_match_prefers_deepest_map(self):
        self.assertEqual(self.index.attribute(0, 0, 2), 11)
        self.assertEqual(self.index.attribute(8, 8, 2), 10)

    def test_world_match_respects_region_and_missing_frames(self):
        self.assertIsNone(self.index.attribute(0, 0, 1))
        self.assertIsNone(self.index.attribute(50, 50, 2))

    def test_explicit_interior_zone_uses_its_frame(self):
        interiors = {99: {'map': 900, 'west': 2, 'east': 4, 'south': 5, 'north': 7}}
        self.assertEqual(
            marker_map(99, 6, 3, 2, self.index, interiors),
            (900, 'interior-frame'),
        )

    def test_interior_outside_frame_is_not_misassigned_to_world(self):
        interiors = {99: {'map': 900, 'west': 2, 'east': 4, 'south': 5, 'north': 7}}
        self.assertEqual(
            marker_map(99, 0, 0, 2, self.index, interiors),
            (None, 'interior-outside-frame'),
        )

    def test_pair_and_number_parsers_keep_invalid_data_explicit(self):
        self.assertEqual(parse_pair('-60.4/28.2'), [-60.4, 28.2])
        self.assertIsNone(parse_pair('1/2/3'))
        self.assertIsNone(number('nan'))
        self.assertIsNone(number(''))

    def test_marker_source_contract_keeps_ids_category_and_nullable_coordinates(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / 'markers.xml'
            source.write_text(
                '<markers><marker id="17" category="72" did="1879048193" '
                'label="Chest" parentZoneId="99" longitude="-4.5" '
                'latitude="2.25"/></markers>',
                encoding='utf-8',
            )
            row, = marker_rows(source, 3)
        self.assertEqual(set(row), {
            'marker_id', 'category', 'did', 'label_source', 'parent_zone',
            'longitude', 'latitude', 'region',
        })
        self.assertEqual(row['marker_id'], '17')
        self.assertEqual(row['category'], 72)
        self.assertEqual(row['did'], 1879048193)
        self.assertEqual(row['region'], 3)
        self.assertEqual((row['longitude'], row['latitude']), (-4.5, 2.25))


if __name__ == '__main__':
    unittest.main()
