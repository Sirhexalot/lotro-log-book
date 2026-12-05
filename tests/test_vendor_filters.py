"""Vendor filters distinguish regular vendors from barterers."""
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import texte_i18n  # noqa: E402


class VendorFilterLabelsTest(unittest.TestCase):
    def test_php_filter_labels_are_separate_from_detail_labels(self):
        code = (ROOT / 'php/src/Vendors.php').read_text(encoding='utf-8')
        # The words live in the text catalogue; the list reads them there.
        self.assertIn("Texte::gruppe($lang, 'vendors')", code)
        self.assertEqual(texte_i18n.text('de', 'vendors.type_filter_vendor'), 'Normale Händler')
        # Two filter groups only: a vendor that also barters belongs to both and
        # is counted in both. It gets no category of its own.
        self.assertEqual(texte_i18n.text('de', 'vendors.type_filter_barter'), 'Tauschhändler')
        self.assertNotIn('type_filter_both', texte_i18n.texte('de', 'vendors'))
        self.assertIn("$words['type_filter_' . $value]", code)
        self.assertEqual(texte_i18n.text('de', 'vendors.type_both'), 'Händler und Tauschhändler')

    def test_related_vendor_filter_uses_barterer_label(self):
        code = (ROOT / 'web/entitaeten-listen.js').read_text(encoding='utf-8')
        self.assertIn("barter:lang==='de'?'Tauschhändler'", code)
        self.assertIn("lang==='fr'?'Marchand troqueur':'Barterer'", code)

    def test_vendor_list_shows_stock_count_with_label(self):
        code = (ROOT / 'php/src/Vendors.php').read_text(encoding='utf-8')
        self.assertIn("$words['items_count_one']", code)
        self.assertIn("$words['items_count']", code)


if __name__ == '__main__':
    unittest.main()
