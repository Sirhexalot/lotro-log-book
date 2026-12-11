"""Loss-sensitive checks for the shared item model and item detail relations."""
import json
import os
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from instanzbeute_items import lade_beute, truhen_ids


ROOT = Path(__file__).resolve().parents[1]
# Der gebaute Datenstand, nicht ein alter Ordner im Arbeitsbaum.
DATEN = Path(os.environ.get('LLB_DATA') or Path.home() / '.cache' / 'llb-php' / 'phpdata')
ITEMS = json.loads((ROOT / 'daten/items.json').read_text(encoding='utf-8'))['items']
DETAILS = json.loads(
    (ROOT / 'daten/gegenstand-details.json').read_text(encoding='utf-8')
)['items']


def search_data(lang='de'):
    text = (ROOT / ('web/gegenstaende-%s.js' % lang)).read_text(encoding='utf-8')
    return json.loads(text[text.index('{'):text.rindex(';')])


class ItemModelTests(unittest.TestCase):
    def test_binding_mode_preserves_client_distinction(self):
        meta_path = Path.home() / 'Developer/Lotro/lotro-data/items-meta.json'
        if not meta_path.is_file():
            self.skipTest('neutral item catalogue missing')
        meta = {'%08X' % entry['id']: entry
                for entry in json.loads(meta_path.read_text(encoding='utf-8'))['items']}
        detail_ids = set(DETAILS)
        self.assertEqual(len(detail_ids), 40755)
        for ident in detail_ids:
            expected = (meta.get(ident) or {}).get('binding')
            self.assertEqual(ITEMS[ident].get('bm'), expected, ident)
        # Every binding kind the client knows appears, so the page can tell
        # "on acquire", "on equip" and "account-bound on acquire" apart.
        self.assertEqual(
            {mode: sum(ITEMS[i].get('bm') == mode for i in detail_ids)
             for mode in ('BIND_ON_ACQUIRE', 'BOUND_TO_ACCOUNT_ON_ACQUIRE', 'BIND_ON_EQUIP')},
            {'BIND_ON_ACQUIRE': 12987, 'BOUND_TO_ACCOUNT_ON_ACQUIRE': 12814,
             'BIND_ON_EQUIP': 14697},
        )
        self.assertNotEqual(ITEMS['70043B7E']['bm'], ITEMS['7001C51E']['bm'])

    def test_recipe_roles_are_not_mixed(self):
        critical = ITEMS['7001C51E']
        entry = next(row for row in critical['herstellung']
                     if row['recipe'] == '7001C164' and row['role'] == 'critical_result')
        self.assertEqual(entry['quantity'], 1)
        self.assertEqual(entry.get('result'), '7001C51E')
        self.assertNotIn('7001C164', critical['zutat'])
        optional = [
            item for item in ITEMS.values()
            if any(row['role'] == 'optional_ingredient' for row in item['verwendung'])
        ]
        self.assertEqual(len(optional), 149)
        self.assertTrue(all(
            all(row['role'] in ('ingredient', 'optional_ingredient')
                for row in item['verwendung'])
            for item in ITEMS.values()
        ))

    def test_filter_page_keeps_same_ids_and_existing_dimensions(self):
        ids = set(ITEMS)
        chest_ids = truhen_ids(lade_beute())
        for lang in ('de', 'en', 'fr'):
            data = search_data(lang)
            indexed_ids = {row[0] for row in data['e']}
            self.assertEqual(indexed_ids - ids, chest_ids - ids)
            self.assertEqual(ids - indexed_ids, set())
            self.assertEqual(set(data['instanceChest']), chest_ids)
            self.assertEqual(
                data['katKey'],
                ['ARMOUR', 'WEAPON', 'LEGENDARY_WEAPON', 'LEGENDARY_ITEM',
                 'ESSENCE', 'ITEM', 'JEWELLERY'],
            )
            # id, name, icon, category, quality, slot, type, level, class,
            # genre, required class/race, armour, weapon, min level, extra
            # condition, scalable, damage type, scaling curve, item group
            self.assertEqual(len(data['e'][0]), 20)
            self.assertNotIn('binding', data)

    def test_php_item_page_has_separate_where_and_used_for_models(self):
        shard = __import__('hashlib').md5(b'7001C51E').hexdigest()[:2]
        page_file = DATEN / ('de/page-i/%s.json' % shard)
        self.assertTrue(page_file.is_file())
        page = json.loads(page_file.read_text(encoding='utf-8'))['entities']['7001C51E']
        self.assertTrue(page['has_where_from'])
        self.assertFalse(page['has_used_for'])
        critical = [entry for group in page['where_groups']
                    for entry in group['entries']
                    if entry.get('role') == 'Kritischer Erfolg']
        self.assertTrue(critical)
        self.assertTrue(critical[0].get('recipe_level'))
        self.assertTrue(critical[0].get('result'))
        self.assertEqual(critical[0]['result']['id'], '7001C51E')

    def test_barter_only_item_has_no_empty_where_tab(self):
        """An item that hangs only on a barterer has no „Woher" content.

        The tab bar used to show a „Woher" tab with nothing in it; the section
        only exists when there is something besides barter.
        """
        shard = __import__('hashlib').md5(b'7006FE2E').hexdigest()[:2]
        page = json.loads((DATEN / ('de/page-i/%s.json' % shard))
                          .read_text(encoding='utf-8'))['entities']['7006FE2E']
        self.assertTrue(page['barter_sources'])
        self.assertFalse(page['vendor'])
        if 'has_where_other' in page:
            self.assertFalse(page['has_where_other'])
        template = (ROOT / 'php/templates/entity/item.twig').read_text(encoding='utf-8')
        self.assertIn('has_where_other is defined', template)
        self.assertIn('{% if where_other %}', template)

    def test_large_item_source_gets_task_finder_rows(self):
        shard = __import__('hashlib').md5(b'7002E28D').hexdigest()[:2]
        page_file = DATEN / ('de/page-i/%s.json' % shard)
        page = json.loads(page_file.read_text(encoding='utf-8'))['entities']['7002E28D']
        self.assertEqual(len(page['task_filter']['q']), 428)

    def test_vendor_sources_are_concrete_and_keep_item_namespace(self):
        # The item export is allowed to grow when a newly discovered source
        # points at an item that was not present in the previous catalogue.
        # The search-data test above is the loss-sensitive check for parity.
        self.assertEqual(len(search_data('de')['e']) - len(ITEMS),
                         len(truhen_ids(lade_beute()) - set(ITEMS)))
        self.assertEqual(sum(bool(item.get('haendler')) for item in ITEMS.values()), 2891)
        vendor = ITEMS['70000D75']['haendler'][0]
        self.assertEqual(vendor['name']['de'], 'Karlo Schwarzhain')
        shard = __import__('hashlib').md5(b'70000D75').hexdigest()[:2]
        page = json.loads(
            (DATEN / ('de/page-i/%s.json' % shard)).read_text(encoding='utf-8')
        )['entities']['70000D75']
        groups = {group['label']: group['entries'] for group in page['where_groups']}
        self.assertIn('Händler', groups)
        self.assertEqual(groups['Händler'][0]['text'], 'Karlo Schwarzhain')


    def test_barterers_have_a_page_and_the_recipe_links_them(self):
        """Pure barterers live in barters.xml, not in the vendor export.

        The barter source belongs to the recipe, not to the crafted item.
        """
        ident = '7001F07E'
        for lang, name in (('de', 'Heilziest Gruber'), ('en', 'Betony Diggins'),
                           ('fr', 'Trèfle Picquet')):
            shard = __import__('hashlib').md5(ident.encode()).hexdigest()[:2]
            page = json.loads((DATEN / ('%s/page-vendor/%s.json'
                                       % (lang, shard))).read_text(encoding='utf-8'))[
                'entities'][ident]
            self.assertEqual(page['type'], 'barter')
            self.assertEqual(page['name'], name)
            # Die Ware steht im Tausch (Preis → Ware), nicht in der Verkaufsliste.
            self.assertTrue(any(group['rows'] for group in page['offers']))
            self.assertEqual(page['items'], [])
            self.assertEqual(page['id'], ident)

        item = '70001B7E'
        shard = __import__('hashlib').md5(item.encode()).hexdigest()[:2]
        page = json.loads((DATEN / ('de/page-i/%s.json' % shard)).read_text(
            encoding='utf-8'))['entities'][item]
        self.assertFalse(any(group.get('barter_filter') for group in page['where_groups']))
        self.assertTrue(any(group['label'] == 'Herstellung' for group in page['where_groups']))

        recipe_id = '70021427'
        shard = __import__('hashlib').md5(recipe_id.encode()).hexdigest()[:2]
        recipe = json.loads((DATEN / ('de/page-recipe/%s.json' % shard)).read_text(
            encoding='utf-8'))['entities'][recipe_id]
        sources = {source['id']: source for source in recipe['sources']}
        self.assertIn('7001F07E', sources)
        self.assertEqual(sources['7001F07E']['url'], '/de/haendler/7001F07E/')
        self.assertEqual(sources['7001F07E']['label'], 'Tauschhändler')
        self.assertTrue(all('/de/haendler/' in source['url']
                            for source in recipe['sources'] if source['url']))

    def test_barter_row_keeps_each_exchange_and_links_catalogue_costs(self):
        """Tauschlisten show each exact offer and link costs with catalogue pages."""
        import hashlib
        item = '70000F2C'
        for lang, profile in (('de', 'Geringe Klassen-Gegenstände'),
                              ('en', 'Minor Class Items'),
                              ('fr', 'Objets de classe mineurs')):
            shard = hashlib.md5(item.encode()).hexdigest()[:2]
            page = json.loads((DATEN / ('%s/page-i/%s.json' % (lang, shard))).read_text(
                encoding='utf-8'))['entities'][item]
            group = next(g for g in page['where_groups'] if g.get('barter_filter'))
            offers = group['entries'][0]['barter_offers']
            self.assertTrue(any(offer['profile'] == profile for offer in offers), lang)
            self.assertTrue(all(offer['costs'] for offer in offers), lang)
            self.assertTrue(all('label' in offer for offer in offers), lang)

    def test_remmorchant_exchange_preserves_each_piece_and_dust_cost(self):
        """Costs are not flattened into a misleading cross-product of labels."""
        item = '7005650A'
        shard = __import__('hashlib').md5(item.encode()).hexdigest()[:2]
        page = json.loads((DATEN / ('de/page-i/%s.json' % shard)).read_text(
            encoding='utf-8'))['entities'][item]
        group = next(g for g in page['where_groups'] if g.get('barter_filter'))
        offers = [offer for entry in group['entries'] for offer in entry['barter_offers']]
        matching = [offer for offer in offers
                    if offer['profile'] == 'Jäger - Seidenverstärkte Lederrüstung (Tausch)']
        self.assertTrue(matching)
        self.assertTrue(any(
            any(cost['name'] == 'Staub der Verzauberung' and cost['quantity'] == 250
                for cost in offer['costs'])
            and any(cost['quantity'] == 1 and 'Rückzugs' in cost['name']
                    for cost in offer['costs'])
            for offer in matching
        ))
        self.assertFalse(any(offer['profile'] == 'Remmorchant-Rüstung: Jäger & Hüter'
                             for offer in offers))
        template = (ROOT / 'php/templates/components/tausch-angebote.twig').read_text(
            encoding='utf-8')
        self.assertIn('offer.profile', template)
        self.assertIn('cost.url', template)

    def test_barter_item_page_keeps_its_own_name(self):
        """Der Händlername in der Tauschzeile darf den Seitentitel nicht ersetzen."""
        import hashlib
        item = '7004CA88'
        shard = hashlib.md5(item.encode()).hexdigest()[:2]
        page = json.loads((DATEN / ('de/page-i/%s.json' % shard)).read_text(
            encoding='utf-8'))['entities'][item]
        self.assertEqual(page['name'], ITEMS[item]['n']['de'])

    def test_barter_vendor_page_names_its_goods(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import texte_i18n

        erwartet = {'de': 'Tauschgegenstände', 'en': 'Barter goods', 'fr': 'Objets de troc'}
        for lang, wort in erwartet.items():
            self.assertEqual(texte_i18n.text(lang, 'vendors.barter_items'), wort)
        self.assertTrue(texte_i18n.text('de', 'vendors.type_filter_barter'))
        source = (ROOT / 'php/src/Vendors.php').read_text(encoding='utf-8')
        self.assertIn("Texte::gruppe($lang, 'vendors')", source)
        template = (ROOT / 'php/templates/vendors/detail.twig').read_text(encoding='utf-8')
        self.assertIn('{{ vendor.items_label }}', template)

    def test_recipe_variants_link_to_the_recipe_and_its_sources(self):
        """A recipe can produce several named results; all belong to it.

        The recipe export only carried the first result. The plain
        "Crossbow of the Vales" (`70052A0F`) therefore had no source while its
        sibling `70052A0A` did.
        """
        recipe_id = '700529FC'
        for ident in ('70052A0F', '70052A13'):
            item = ITEMS[ident]
            entries = [entry for entry in item.get('herstellung') or []
                       if entry.get('recipe') == recipe_id]
            self.assertEqual({entry['role'] for entry in entries},
                             {'regular_result', 'critical_result'})
            self.assertTrue(all(entry.get('result') == ident for entry in entries))
        self.assertEqual(ITEMS['70052A0A'].get('tausch'), [])

        import hashlib
        recipe_shard = hashlib.md5(recipe_id.encode()).hexdigest()[:2]
        recipe = json.loads((DATEN / 'de' / 'page-recipe' / (recipe_shard + '.json')).read_text(
            encoding='utf-8'))['entities'][recipe_id]
        result_ids = {entry['id'] for entry in recipe['results']}
        self.assertTrue({'70052A0A', '700529EE', '70052A0F', '70052A13'} <= result_ids)
        sources = {entry['id']: entry for entry in recipe['sources']}
        # Source links are emitted only when the vendor has a catalogue page.
        # The bookshelf vendor stands only as a tavern copy, so its page stays
        # (without a place) and the source row links it.
        self.assertEqual(sources['70020870']['url'], '/de/haendler/70020870/')
        self.assertEqual(sources['70020870']['label'], 'Händler')
        self.assertEqual(sources['70053663']['url'], '/de/haendler/70053663/')
        self.assertEqual(sources['70053663']['label'], 'Tauschhändler')

        item_shard = hashlib.md5(b'70052A0F').hexdigest()[:2]
        page = json.loads((DATEN / 'de' / 'page-i' / (item_shard + '.json')).read_text(
            encoding='utf-8'))['entities']['70052A0F']
        groups = {group['label']: group for group in page['where_groups']}
        self.assertIn('Herstellung', groups)
        self.assertEqual(len(groups['Herstellung']['entries']), 2)
        self.assertNotIn('Tauschhändler', groups)

    def test_vendor_entity_has_evidenced_place_and_item_links_in_all_languages(self):
        for lang, name, path in (
            ('de', 'Karlo Schwarzhain', 'haendler'),
            ('en', 'Carlo Blagrove', 'vendor'),
            ('fr', 'Carlo Noirbosquet', 'marchand'),
        ):
            shard = __import__('hashlib').md5(b'70000002').hexdigest()[:2]
            page = json.loads(
                (DATEN / ('%s/page-vendor/%s.json' % (lang, shard))).read_text()
            )['entities']['70000002']
            self.assertEqual(page['name'], name)
            self.assertTrue(any(place['map_url'] or place['image']
                                for place in page['places']))
            # Every sold good is a row since d6d9123; a good without an item
            # page stands as text with its client name and level, and only a
            # row that links carries the language's item address.
            prefix = {'de': 'gegenstand', 'en': 'item', 'fr': 'objet'}[lang]
            self.assertEqual(page['total'], len(page['items']))
            self.assertTrue(any(row['url'] for row in page['items']))
            for row in page['items']:
                self.assertTrue(row['name'])
                if row['url']:
                    self.assertTrue(row['url'].startswith('/%s/%s/' % (lang, prefix)))

    def test_single_place_moves_to_the_page_overview(self):
        """Exactly one place stands beside the values, not under the source row.

        The overview keeps the description full width, the values left and the
        place right; the source row only names the vendor. Several places keep
        the picker under their row, because a block would hide the choice.
        """
        def page(ident, lang='de'):
            shard = __import__('hashlib').md5(ident.encode()).hexdigest()[:2]
            return json.loads(
                (DATEN / ('%s/page-i/%s.json' % (lang, shard))).read_text()
            )['entities'][ident]

        one = page('7000ABAF')
        self.assertTrue(one['single_place'])
        self.assertIn('haendler=', one['single_place']['place']['map_url'])
        self.assertEqual(one['single_place']['titel'], 'Celegdes')
        vendor_entries = [entry for group in one['where_groups']
                          if group.get('vendor_filter')
                          for entry in group['entries']]
        self.assertTrue(vendor_entries)
        self.assertTrue(all(entry.get('place_aussen') for entry in vendor_entries))

        many = page('70074B81')
        self.assertFalse(many['single_place'])
        self.assertFalse(any(entry.get('place_aussen')
                             for group in many['where_groups']
                             for entry in group.get('entries') or []))

    def test_numeric_hex_vendor_key_keeps_its_places(self):
        """A hex vendor key without a letter is no decimal number.

        70000002 (Karlo) and 70000087 (Sindri) are vendor keys. Reading them as
        decimal ids dropped the places of 291 vendors on item pages; the page
        identity must stay the item's as well.
        """
        def page(ident, lang='de'):
            shard = __import__('hashlib').md5(ident.encode()).hexdigest()[:2]
            return json.loads(
                (DATEN / ('%s/page-i/%s.json' % (lang, shard))).read_text()
            )['entities'][ident]

        item = page('70000D75')
        self.assertEqual(item['id'], '70000D75')
        self.assertEqual(item['name'], 'Schwarzhain Dunkel')
        entry = next(entry for group in item['where_groups']
                     if group.get('vendor_filter') for entry in group['entries'])
        self.assertEqual(entry['text'], 'Karlo Schwarzhain')
        self.assertEqual(entry['url'], '/de/haendler/70000002/')
        self.assertTrue(entry['map_places'])
        self.assertIn('innenkarte=1879048193', entry['map_places'][0]['map_url'])
        self.assertEqual(entry['map_places'][0]['ort'], 'Gasthaus „Adler und Kind“')
        # The place moved into the overview, so the row carries no second map.
        self.assertTrue(entry.get('place_aussen'))
        self.assertTrue(item['single_place'])

    def test_one_place_layout_is_shared_by_items_and_vendors(self):
        """One place, one shape: description full width, details left, place right."""
        item = (ROOT / 'php/templates/entity/item.twig').read_text(encoding='utf-8')
        vendor = (ROOT / 'php/templates/vendors/detail.twig').read_text(encoding='utf-8')
        css = (ROOT / 'web/katalog.css').read_text(encoding='utf-8')
        for text in (item, vendor):
            self.assertIn('entity-detail-place-pair', text)
        self.assertIn('page.single_place', item)
        self.assertIn('entity-detail-lead', item)
        self.assertIn('entity-detail-stats', item)
        self.assertIn("vendor.places|length == 1", vendor)
        self.assertIn('vendor-overview', vendor)
        for rule in ('.entity-detail-place-pair > .entity-detail-lead',
                     '.entity-detail-place-pair > .entity-detail-stats',
                     '.entity-detail-place-pair > .entity-detail-place'):
            self.assertIn(rule, css)

    def test_item_source_rows_carry_the_shared_place_component(self):
        """An item's vendor source answers "where do I get this?" on the spot.

        The place is the same component as on the vendor page: exactly one place
        is the block, several are the picker. A filtered list carries none,
        because every row would repeat it.
        """
        template = (ROOT / 'php/templates/entity/_item_group.twig').read_text(
            encoding='utf-8')
        self.assertIn("ort.block(lang, orte|first, gw, '', '', false)", template)
        self.assertIn('ort.wahl(lang, orte, gw, false)', template)
        self.assertIn("filter(platz => platz.map_url|default('') or platz.image|default(''))",
                      template)
        self.assertNotIn('ort.quellen(', template)
        self.assertIn("{% if not gefiltert and orte|length == 1 %}", template)


if __name__ == '__main__':
    unittest.main()
