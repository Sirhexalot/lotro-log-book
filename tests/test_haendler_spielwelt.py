"""The Bullroarer test hub is no part of the live-server catalogue.

The Eyes and Guard Tavern (and the two test areas next to it) is shipped in
every client but only the test server opens it. Its NPCs sell endgame gear for
test currencies, so a vendor page for them would describe something no player
can visit. The place resolution marks such places by their client area id and
the neutral vendor catalogue drops them
(`python3 -m lotro_dat_exporter.catalogue.vendors`); the filter itself is
checked in `lotro-dat-exporter/tests/test_vendors.py`. This module holds the
end of the chain: the built site data must not carry a test area.
"""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class BuiltVendorDataTest(unittest.TestCase):
    """The built catalogue must not carry a test area in any language."""

    @classmethod
    def setUpClass(cls):
        pfad = ROOT / 'daten/haendler.json'
        if not pfad.is_file():
            raise unittest.SkipTest('daten/haendler.json not built')
        cls.vendors = json.loads(pfad.read_text(encoding='utf-8'))['vendors']

    def test_real_tavern_copy_is_in_the_catalogue(self):
        self.assertIn('70071EA1', self.vendors)
        self.assertEqual(self.vendors['70071EA1']['places'], [])

    def test_qa_vendors_are_not_in_the_catalogue(self):
        for ident in ('7003E002', '7003DFFE'):
            self.assertNotIn(ident, self.vendors)

    def test_no_vendor_stands_in_a_test_area(self):
        verboten = {'Eyes and Guard Tavern', 'The Eyes and Guard Tavern',
                    'Gasthaus „Zum Wachsamen Auge“',
                    'Taverne des Yeux du Garde', 'Test', 'Mount Test Area'}
        treffer = [ident for ident, row in self.vendors.items()
                   for place in row.get('places') or []
                   if ((place.get('ort') or {}).get('en') in verboten
                       or (place.get('ort') or {}).get('de') in verboten
                       or (place.get('ort') or {}).get('fr') in verboten)]
        self.assertEqual(treffer, [])


if __name__ == '__main__':
    unittest.main()
