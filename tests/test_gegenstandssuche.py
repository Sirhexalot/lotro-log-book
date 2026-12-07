"""The item browser's data file must stay consistent with itself.

The page trusts index numbers into small label arrays; a shifted index would
show the wrong category without any error. These checks run against the files
build_gegenstandssuche.py wrote.

They also guard the grouping the browser draws: every item belongs to a
category, and every category can name its children, so a parent count never
stands above children that do not add up.
"""
import json
import unittest
from pathlib import Path
from instanzbeute_items import lade_beute, truhen_ids
from tools.sortierung import schluessel

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'
SPRACHEN = ('de', 'en', 'fr')

# Feste Reihenfolge: der Index steht in der Adresse, nicht der Name.
KATEGORIEN = ['ARMOUR', 'WEAPON', 'LEGENDARY_WEAPON', 'LEGENDARY_ITEM', 'ESSENCE', 'ITEM',
              'JEWELLERY']
# Welche Ebene die Kategorie im Baum aufklappt (erste Kindebene).
KINDER = {'ARMOUR': 'art', 'WEAPON': 'art', 'LEGENDARY_WEAPON': 'art',
          'LEGENDARY_ITEM': 'platz', 'JEWELLERY': 'gattung', 'ITEM': 'buendel'}
FELD = {'kat': 3, 'platz': 5, 'art': 6, 'klasse': 8, 'gattung': 9, 'buendel': 19}


def lies(sprache):
    datei = WEB / ('gegenstaende-%s.js' % sprache)
    text = datei.read_text(encoding='utf-8')
    return json.loads(text[text.index('{'):text.rindex(';')])


class GegenstandssucheTests(unittest.TestCase):
    def test_damage_type_is_a_weapon_only_filter(self):
        """Damage type is evidenced only for weapons and never invented.

        The dimension is its own filter, not a level of the category tree: a
        third tree level would multiply every weapon type by every damage type.
        """
        for sprache in SPRACHEN:
            daten = lies(sprache)
            self.assertEqual(len(daten['schaden']), len(daten['schadenKey']), sprache)
            self.assertTrue(all(name.strip() for name in daten['schaden']), sprache)
            waffen = [row for row in daten['e'] if daten['katKey'][row[3]] in
                      ('WEAPON', 'LEGENDARY_WEAPON')]
            kennungen = {row[0] for row in waffen}
            andere = [row for row in daten['e'] if row[0] not in kennungen]
            # Every row carries the slot; only weapons carry a damage type.
            self.assertTrue(all(row[17] >= 0 for row in waffen), sprache)
            self.assertTrue(all(row[17] == -1 for row in andere), sprache)
            for row in daten['e']:
                self.assertLess(row[17], len(daten['schaden']), (sprache, row))
        # The keys are the game values, so an address keeps its meaning in
        # every language while the labels, and with them the display order,
        # follow the language.
        keys = {frozenset(lang['schadenKey']) for lang in (lies(sprache) for sprache in SPRACHEN)}
        self.assertEqual(len(keys), 1, 'Schadensarten-Schlüssel je Sprache verschieden')
        for sprache in SPRACHEN:
            daten = lies(sprache)
            self.assertEqual(daten['schaden'], sorted(daten['schaden'], key=schluessel),
                             (sprache, 'Schadensarten nicht nach Anzeigenamen sortiert'))
        self.assertIn('FIRE', lies('de')['schadenKey'])
        self.assertIn('Feuer', lies('de')['schaden'])
        self.assertIn('Fire', lies('en')['schaden'])

    def test_every_item_is_present_with_a_name(self):
        items = json.loads((ROOT / 'daten' / 'items.json').read_text(encoding='utf-8'))['items']
        daten = lies('de')
        kennungen = [zeile[0] for zeile in daten['e']]
        self.assertEqual(len(kennungen), len(set(kennungen)), 'doppelte Kennung')
        # Only items without any name may be missing.
        ohne_name = {k for k, v in items.items()
                     if not ((v.get('n') or {}).get('de') or (v.get('n') or {}).get('en'))}
        self.assertEqual(set(kennungen), (set(items) - ohne_name) | set(daten['instanceChest']))
        for zeile in daten['e'][:200]:
            self.assertRegex(zeile[0], r'^[0-9A-F]{8}$')
            self.assertTrue(zeile[1].strip())

    def test_chest_source_is_positive_evidence_not_an_item_name(self):
        audit = lade_beute()
        if not audit:
            self.skipTest('instance loot data not built')
        for lang in SPRACHEN:
            index = lies(lang)
            self.assertEqual(set(index['instanceChest']), truhen_ids(audit))
            self.assertIn('70020830', index['instanceChest'])

    def test_indices_point_into_the_label_arrays(self):
        for sprache in SPRACHEN:
            daten = lies(sprache)
            self.assertEqual(len(daten['kat']), len(KATEGORIEN), sprache)
            self.assertTrue(all(name.strip() for name in daten['kat']), sprache)
            for zeile in daten['e']:
                kat, qual, platz, art, stufe, klasse, gattung = (
                    zeile[3], zeile[4], zeile[5], zeile[6], zeile[7], zeile[8], zeile[9])
                self.assertIn(kat, range(len(KATEGORIEN)), zeile)
                self.assertTrue(0 <= qual <= 5, zeile)
                for wert, feld in ((platz, 'platz'), (art, 'art'),
                                   (klasse, 'klasse'), (gattung, 'gattung')):
                    if wert >= 0:
                        self.assertLess(wert, len(daten[feld]), (feld, zeile))
                self.assertTrue(isinstance(stufe, int) and stufe >= 0, zeile)

    def test_languages_share_ids_and_their_names_differ(self):
        deutsch = lies('de')
        for sprache in SPRACHEN[1:]:
            andere = lies(sprache)
            # Each file is sorted by its own names, so only the set must match.
            self.assertEqual(sorted(z[0] for z in andere['e']),
                             sorted(z[0] for z in deutsch['e']), sprache)
        self.assertNotEqual([z[1] for z in deutsch['e'][:400]],
                            [z[1] for z in lies('en')['e'][:400]])

    def test_sorted_by_name(self):
        # Die gemeinsame Sortierung ignoriert führende Satzzeichen und vergleicht
        # Zahlenreihen nach Wert; die Datei muss genau so sortiert sein.
        for sprache in SPRACHEN:
            namen = [z[1] for z in lies(sprache)['e']]
            self.assertEqual(namen, sorted(namen, key=schluessel), sprache)

    def test_catalogue_links_use_stable_keys(self):
        # A catalogue page links "same slot, same type" by key, not by a label:
        # labels differ per language and change over time.
        for sprache in SPRACHEN:
            daten = lies(sprache)
            self.assertEqual(daten['katKey'], KATEGORIEN, sprache)
            for feld in ('platz', 'art', 'klasse', 'gattung'):
                self.assertEqual(len(daten[feld + 'Key']), len(daten[feld]), (sprache, feld))
                self.assertTrue(all(schluessel == schluessel.strip() and schluessel
                                    for schluessel in daten[feld + 'Key']), (sprache, feld))
            self.assertIn('RANGED_ITEM', daten['platzKey'])
            self.assertIn('LIGHT', daten['artKey'])
            for zeile in daten['e']:
                if zeile[5] >= 0:
                    self.assertTrue(daten['platzKey'][zeile[5]], zeile)
            self.assertTrue({'14', '20'} <= set(daten['classToolKeys']), sprache)
            self.assertTrue(all(len(zeile) >= 16 for zeile in daten['e']), sprache)
        english = lies('en')
        bear_trap = next(row for row in english['e'] if row[1] == 'Barrow-iron Bear Trap')
        fire_oil = next(row for row in english['e'] if row[1] == 'Fire-oil')
        self.assertEqual(bear_trap[10], 'Hunter')
        self.assertEqual(fire_oil[10], 'Hunter;Warden')
        item_classes = dict(zip(english['klasseKey'], english['klasse']))
        player_classes = {'Beorning', 'Brawler', 'Burglar', 'Captain', 'Champion',
                          'Corsair', 'Guardian', 'Hunter', 'Lore-master', 'Minstrel',
                          'Rune-keeper', 'Warden'}
        covered_classes = {
            required for row in english['e']
            if english['katKey'][row[3]] == 'ITEM'
            and english['klasseKey'][row[8]] in english['classToolKeys']
            for required in (row[10] or '').split(';')
        }
        self.assertTrue(player_classes <= covered_classes, player_classes - covered_classes)
        for class_item in ('Shield-spikes', 'Champion Horns', 'Word of Mastery',
                           'Mariner Items'):
            code = next(key for key, label in item_classes.items()
                        if label == class_item)
            self.assertIn(code, english['classToolKeys'], class_item)

    def test_minimum_level_is_complete_and_kept(self):
        """The client catalogue misses the minimum level for many items.

        The full export carries it as "ml". The search rows must fall back to
        it; otherwise a level-130 ring looks usable at level 1.
        """
        for sprache in SPRACHEN:
            daten = lies(sprache)
            for zeile in daten['e']:
                self.assertIsInstance(zeile[14], int, (sprache, zeile))
                self.assertGreaterEqual(zeile[14], 0, (sprache, zeile))
            mit_stufe = [z for z in daten['e'] if z[14] > 0]
            self.assertGreater(len(mit_stufe), 52000, sprache)
            self.assertLess(len(daten['e']) - len(mit_stufe), 500, sprache)
        ring = next(z for z in lies('de')['e'] if z[0] == '7005FE09')
        self.assertEqual(ring[7], 456)
        self.assertEqual(ring[14], 130)
        cosmetic = next(z for z in lies('de')['e'] if z[0] == '70047CE1')
        self.assertEqual(cosmetic[14], 100)

    def test_player_and_monster_play_class_facets_are_separate_and_localized(self):
        monster = {'Blackarrow', 'Defiler', 'Reaver', 'Sorceress',
                   'Stalker', 'Warleader', 'Weaver'}
        for language in SPRACHEN:
            data = lies(language)
            classes = {value for row in data['e'] for value in (row[10] or '').split(';') if value}
            self.assertEqual(classes & monster, monster)
            self.assertEqual(classes - monster, set(data['classNames']))
            self.assertEqual(len(data['classNames']), 12)
            for key, names in data['classNames'].items():
                self.assertTrue(names.get(language), (language, key))
        source = (ROOT / 'web' / 'gegenstaende-filter.js').read_text(encoding='utf-8')
        self.assertIn("id:'playerClass',kind:'multi'", source)
        self.assertIn("id:'monsterPlay',kind:'multi'", source)
        self.assertIn("playerClass.some(function(c){return itemClasses.includes(c);})", source)
        self.assertIn("monsterPlay.some(function(c){return itemClasses.includes(c);})", source)
        for language in SPRACHEN:
            catalog = json.loads((ROOT / 'i18n' / (language + '.json')).read_text(encoding='utf-8'))
            self.assertTrue(catalog['texte']['app.gs_spielerklasse'])
            self.assertTrue(catalog['texte']['app.gs_monsterplay'])

    def test_minimum_level_filter_excludes_unknown_and_composes_with_quality(self):
        source = (ROOT / 'web' / 'gegenstaende-filter.js').read_text(encoding='utf-8')
        self.assertIn('(row[14]>0)', source)
        self.assertIn("skip==='quality'||!quality.length||quality.includes(row[4])", source)
        self.assertIn("skip==='minLevel'", source)
        # A required class is an independent facet from the existing category tree.
        self.assertIn("{param:'class',id:'playerClass'}", source)
        self.assertIn("{param:'monster',id:'monsterPlay'}", source)

    def test_every_category_names_its_children(self):
        """A category may never show a count its children cannot add up to."""
        for sprache in SPRACHEN:
            daten = lies(sprache)
            for nummer, schluessel in enumerate(KATEGORIEN):
                teil = [z for z in daten['e'] if z[3] == nummer]
                self.assertTrue(teil, (sprache, schluessel))
                if schluessel == 'ESSENCE':
                    continue
                feld = KINDER[schluessel]
                self.assertTrue(all(z[FELD[feld]] >= 0 for z in teil),
                                (sprache, schluessel, 'ohne Einordnung'))
                # Labels come from the client; only its unclassified class has
                # none, and the page shows those as "ohne Angabe".
                beschriftet = [z for z in teil
                               if daten[feld][z[FELD[feld]]].strip()]
                self.assertGreater(len(beschriftet), len(teil) * 0.95,
                                   (sprache, schluessel))

    def test_item_group_is_a_readable_middle_level(self):
        """„Sonstiges“ holds 27.600 items; the middle level must keep it usable.

        The buckets come from the client's ItemClass names, so the exact class
        stays visible below. Nothing may fall out, and the same game key must
        mean the same thing in every language.
        """
        for sprache in SPRACHEN:
            daten = lies(sprache)
            self.assertEqual(len(daten['buendel']), len(daten['buendelKey']), sprache)
            self.assertTrue(all(name.strip() for name in daten['buendel']), sprache)
            item = [z for z in daten['e'] if daten['katKey'][z[3]] == 'ITEM']
            self.assertTrue(all(z[19] >= 0 for z in item), (sprache, 'Sonstiges ohne Bündel'))
            # Nur Gegenstände im Sonstigen tragen ein Bündel.
            andere = [z for z in daten['e'] if daten['katKey'][z[3]] != 'ITEM' and z[19] >= 0]
            self.assertEqual(andere, [], (sprache, 'Bündel außerhalb des Sonstigen'))
            rest = daten['buendelKey'].index('rest')
            ohne = sum(1 for z in item if z[19] == rest)
            self.assertLess(ohne, len(item) * 0.1, (sprache, 'zu viel ohne Zuordnung'))
            schrift = daten['buendelKey'].index('tracery')
            self.assertGreater(sum(1 for z in item if z[19] == schrift), 10000, sprache)
        # Dieselben Schlüssel in derselben Reihenfolge, nur die Wörter wechseln.
        schluessel = {tuple(lang['buendelKey']) for lang in (lies(s) for s in SPRACHEN)}
        self.assertEqual(len(schluessel), 1, 'Bündel-Schlüssel je Sprache verschieden')

    def test_jewellery_is_its_own_category(self):
        """The client calls it Geschmeide/Jewellery/Bijoux, not "other"."""
        erwartet = {'de': 'Geschmeide', 'en': 'Jewellery', 'fr': 'Bijoux'}
        for sprache in SPRACHEN:
            daten = lies(sprache)
            stelle = daten['katKey'].index('JEWELLERY')
            self.assertEqual(daten['kat'][stelle], erwartet[sprache], sprache)
            schmuck = [z for z in daten['e'] if z[3] == stelle]
            self.assertGreater(len(schmuck), 10000, sprache)
            # Every jewellery item is named by the client's equipment category.
            self.assertTrue(all(z[9] >= 0 for z in schmuck), sprache)
            namen = {daten['gattung'][z[9]] for z in schmuck}
            self.assertTrue({'Ring', 'Ohrring', 'Halskette', 'Armband', 'Talisman'}
                            <= namen if sprache == 'de' else namen, sprache)
            # And no other category keeps a plain "other" bucket of jewellery.
            andere = [z for z in daten['e'] if z[3] != stelle and z[9] >= 0]
            self.assertFalse(andere, sprache)

    def test_names_carry_no_export_markup(self):
        """A title must read like the game's title, not like the DAT string."""
        for sprache in SPRACHEN:
            daten = lies(sprache)
            for zeile in daten['e']:
                for zeichen in ('\\', '$', '[', ']'):
                    self.assertNotIn(zeichen, zeile[1], (sprache, zeile))
        namen = {zeile[0]: zeile[1] for zeile in lies('de')['e']}
        # The two titles that were visibly wrong on the page.
        self.assertEqual(namen['70017CB2'], 'Erkunder von Ghân-gharâf')
        self.assertEqual(namen['7005FD7A'],
                         '\u201eEssenz des lebhaften Erkunders\u201c-Kiste')

    def test_page_links_to_the_browser(self):
        # The menu builds one address per language, never an .html form.
        texte = (WEB / 'menue.js').read_text(encoding='utf-8')
        self.assertIn("gegenstandssuche: 'gegenstandssuche'", texte)
        self.assertIn("gegenstandssuche: 'item-search'", texte)
        self.assertIn("gegenstandssuche: 'recherche-objets'", texte)
        seite = (WEB / 'gegenstaende.html').read_text(encoding='utf-8')
        self.assertIn('data-seite="gegenstaende"', seite)
        self.assertIn('gegenstaende.js', seite)
        lader = (WEB / 'sprache.js').read_text(encoding='utf-8')
        self.assertIn("gegenstaende-' + sprache", lader)
        self.assertIn('gegenstaende', (ROOT / 'baue_website.py').read_text(encoding='utf-8'))

    def test_builder_reads_the_neutral_item_sources(self):
        """No Companion file feeds the item search since 06.12.2026.

        Class, equipment category, requirements, damage type and the scaling
        specification come from `items-meta.json`, the labels from the client
        enum export and the level curves from `progressions.json`.
        """
        import build_gegenstandssuche as bau
        quelltext = (ROOT / 'build_gegenstandssuche.py').read_text(encoding='utf-8')
        self.assertNotIn('LOTRO-Companion', quelltext)
        self.assertNotIn("'items.xml'", quelltext)
        for datei in (bau.ITEM_META, bau.ENUMS, bau.PROGRESSIONS):
            self.assertTrue(datei.is_file(), datei)
        # The client writes `[m]`/`[f]` marks into enum labels; the page shows
        # the bare word.
        namen = bau.enum_namen('EquipmentCategory')
        self.assertTrue(all('[' not in text for names in namen.values()
                            for text in names.values()))
        # The six socketable classes are Companion's; the client table lacks them.
        klassen = bau.enum_namen('ItemClass')
        self.assertEqual([code for code, _ in bau.ZUSATZ_KLASSEN],
                         ['2350700', '2350100', '2350200', '2350300',
                          '2350400', '2350500'])
        self.assertEqual(list(klassen)[-6:], [code for code, _ in bau.ZUSATZ_KLASSEN])


if __name__ == '__main__':
    unittest.main()
