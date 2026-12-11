"""Every sold good stands on the vendor page, and an evidenced "buys items" shows.

Two defects of the vendor page are pinned here:

* The stock used to be limited to goods with an item page, so a vendor that
  sells six rations counted two. Adela Topper (`7001F05B`) and Aessoneth
  (`70016BEB`) sell the same six goods; four of them have no page and keep their
  client name without a link.
* The client's `Vendor_BuysItems` flag reaches the page through the NPC
  identity, the vendor data and the page model, and is shown only where the
  record sets it.

The model tests run on fixtures. The tests against the built data and the
neutral export skip while those files are absent (a checkout without a data
run).
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT))
import texte_i18n  # noqa: E402
from vendor_viewmodel import vendor_pages  # noqa: E402
import build_haendler  # noqa: E402
import build_npc_identitaeten  # noqa: E402

# The six goods both vendors sell, as the client names them. Two have a page
# (`700005D1`, `700017DD`), four only a name.
WAREN = ('700005D1', '700017DD', '700017DE', '700017DF', '700017E0', '700017E1')
OHNE_SEITE = {
    '700017DE': {'n': {'de': 'Trockenrationen', 'en': 'Dry Rations',
                       'fr': 'Rations séchées'}, 'l': 10, 'm': 10},
    '700017DF': {'n': {'de': 'Harte Rationen', 'en': 'Hard Rations',
                       'fr': 'Rations dures'}, 'l': 15, 'm': 20},
    '700017E0': {'n': {'de': 'Reichhaltige Rationen', 'en': 'Rich Rations',
                       'fr': 'Rations riches'}, 'l': 20, 'm': 30},
    '700017E1': {'n': {'de': 'Schmackhafte Rationen', 'en': 'Tasty Rations',
                       'fr': 'Rations goûteuses'}, 'l': 25, 'm': 40},
}
SEITE = {
    '700005D1': {'de': 'Kleinholz', 'en': 'Kindling Material',
                 'fr': 'Morceau de petit bois'},
    '700017DD': {'de': 'Einfache Rationen', 'en': 'Simple Rations',
                 'fr': 'Rations fades'},
}
SEGMENT = {'de': 'gegenstand', 'en': 'item', 'fr': 'objet'}
ERWARTET = {
    'de': {'Kleinholz', 'Einfache Rationen', 'Trockenrationen', 'Harte Rationen',
           'Reichhaltige Rationen', 'Schmackhafte Rationen'},
    'en': {'Kindling Material', 'Simple Rations', 'Dry Rations', 'Hard Rations',
           'Rich Rations', 'Tasty Rations'},
    'fr': {'Morceau de petit bois', 'Rations fades', 'Rations séchées',
           'Rations dures', 'Rations riches', 'Rations goûteuses'},
}


def quelle(buys=False, sold=WAREN, sold_goods=None):
    """The vendor data as `build_haendler.py` writes it."""
    vendor = {
        'id': '7001F05B',
        'name': {'de': 'Adela Topper', 'en': 'Adela Topper', 'fr': 'Adela Dumieux'},
        'type': 'vendor',
        'title': {'de': 'Vorräte', 'en': 'Provisions', 'fr': 'Provisions'},
        'places': [],
        'items': list(sold),
        'sold': list(sold),
    }
    if buys:
        vendor['buys'] = True
    return {'vendors': {'7001F05B': vendor},
            'soldGoods': OHNE_SEITE if sold_goods is None else sold_goods}


def app_url(lang, page, **params):
    return '/%s/%s' % (lang, page)


def coords(lat, lon):
    return ''


def seite(lang, source=None):
    items = {ident: {'name': namen[lang]} for ident, namen in SEITE.items()}
    return vendor_pages(source or quelle(), lang, items, {}, app_url, coords,
                        {})['7001F05B']


class SoldGoodsTest(unittest.TestCase):
    def test_all_six_goods_stand_in_all_three_languages(self):
        for lang in ('de', 'en', 'fr'):
            with self.subTest(lang=lang):
                page = seite(lang)
                self.assertEqual(page['total'], 6)
                self.assertEqual(len(page['items']), 6)
                self.assertEqual({row['name'] for row in page['items']}, ERWARTET[lang])

    def test_a_good_without_a_page_is_a_row_without_a_link(self):
        for lang in ('de', 'en', 'fr'):
            with self.subTest(lang=lang):
                rows = {row['name']: row for row in seite(lang)['items']}
                for ident, gut in OHNE_SEITE.items():
                    row = rows[gut['n'][lang]]
                    self.assertIsNone(row['url'], ident)
                    self.assertEqual(row['id'], ident)
                    self.assertTrue(row['level'], ident)
                for ident, namen in SEITE.items():
                    self.assertEqual(rows[namen[lang]]['url'],
                                     '/%s/%s/%s/' % (lang, SEGMENT[lang], ident))

    def test_an_unnamed_good_is_no_row(self):
        """Without a name in the data there is nothing to show; the row of an
        unknown good does not appear with an id as its label."""
        page = seite('de', quelle(sold=('700005D1', '70123456'),
                                  sold_goods={}))
        self.assertEqual([row['name'] for row in page['items']], ['Kleinholz'])
        self.assertEqual(page['total'], 1)


class BuysItemsTest(unittest.TestCase):
    def test_the_flag_reaches_the_page_model(self):
        self.assertTrue(seite('de', quelle(buys=True))['buys'])
        self.assertFalse(seite('de', quelle(buys=False))['buys'])

    def test_the_client_property_is_read_and_only_a_one_counts(self):
        zeilen = [
            {'id': '70000001', 'properties': {'Vendor_BuysItems': 1}},
            {'id': '70000002', 'properties': {'Vendor_BuysItems': 0}},
            {'id': '70000003', 'properties': {'Other': 1}},
            {'id': '70000004', 'properties': {'Vendor_BuysItems': 1}},
        ]
        with tempfile.TemporaryDirectory() as ordner:
            pfad = Path(ordner) / 'raw.jsonl'
            pfad.write_text('\n'.join(json.dumps(row) for row in zeilen) + '\n',
                            encoding='utf-8')
            kaeufer = build_npc_identitaeten.kauft_an(pfad)
        self.assertEqual(kaeufer, {'70000001', '70000004'})
        # A missing file states nothing; it is no error.
        self.assertEqual(build_npc_identitaeten.kauft_an(Path(ordner) / 'fehlt.jsonl'),
                         set())

    def test_the_identity_carries_the_flag(self):
        payload = {'count': 2, 'npcs': {
            '7001F05B': {'name': {'de': 'Adela Topper'}, 'roles': ['vendor']},
            '70016BEB': {'name': {'de': 'Aessoneth'}, 'roles': ['vendor']},
        }}
        ident = build_npc_identitaeten.build(payload, kaeufer={'7001F05B'})
        self.assertTrue(ident['npcs']['7001F05B']['buys'])
        self.assertNotIn('buys', ident['npcs']['70016BEB'])
        self.assertEqual(ident['counts']['buyers'], 1)

    def test_the_template_shows_the_note_only_with_the_flag(self):
        twig = (ROOT / 'php/templates/vendors/detail.twig').read_text(encoding='utf-8')
        self.assertIn('{% if vendor.buys|default(false) %}', twig)
        self.assertIn('{{ gw.buys }}', twig)
        for lang in ('de', 'en', 'fr'):
            text = texte_i18n.text(lang, 'vendors.buys')
            self.assertTrue(text, lang)
            self.assertTrue(text.endswith('.'), lang)

    def test_the_item_filter_only_mounts_when_every_good_has_a_page(self):
        twig = (ROOT / 'php/templates/vendors/detail.twig').read_text(encoding='utf-8')
        self.assertIn('{% if vendor.item_filter %}', twig)
        # The plain list renders a row without a link for a good without a page.
        self.assertIn('{% if item.url %}<a class="gs-zeile" href="{{ item.url }}">'
                      '{% else %}<span class="gs-zeile">{% endif %}', twig)
        code = (ROOT / 'php/src/Vendors.php').read_text(encoding='utf-8')
        self.assertIn("count($page_ids) === $vendor['item_total']", code)


class BuiltDataTest(unittest.TestCase):
    """The neutral export names the four goods no page has."""

    @classmethod
    def setUpClass(cls):
        pfad = Path.home() / '.cache' / 'llb-catalogue' / 'items.json'
        if not pfad.is_file():
            raise unittest.SkipTest('neutral item export not present')
        cls.waren = build_haendler.warenkunde(['700017DE', '700017DF',
                                               '700017E0', '700017E1'])

    def test_the_neutral_export_names_the_sold_goods(self):
        self.assertEqual(set(self.waren), set(OHNE_SEITE))
        for ident, expected in OHNE_SEITE.items():
            with self.subTest(item=ident):
                self.assertEqual(self.waren[ident]['n'], expected['n'])
                self.assertEqual(self.waren[ident]['l'], expected['l'])
                self.assertEqual(self.waren[ident]['m'], expected['m'])

    def test_both_vendors_carry_the_six_goods_after_the_data_run(self):
        pfad = ROOT / 'daten/haendler.json'
        if not pfad.is_file():
            raise unittest.SkipTest('daten/haendler.json not built')
        payload = json.loads(pfad.read_text(encoding='utf-8'))
        if 'soldGoods' not in payload:
            raise unittest.SkipTest('daten/haendler.json predates the soldGoods field')
        for ident in ('7001F05B', '70016BEB'):
            with self.subTest(vendor=ident):
                vendor = payload['vendors'][ident]
                self.assertEqual(vendor['sold'], list(WAREN))
                self.assertTrue(vendor.get('buys'))
                for item in WAREN[2:]:
                    self.assertIn(item, payload['soldGoods'])
                    self.assertNotIn(item, json.loads(
                        (ROOT / 'daten/items.json').read_text(encoding='utf-8'))['items'])


if __name__ == '__main__':
    unittest.main()
