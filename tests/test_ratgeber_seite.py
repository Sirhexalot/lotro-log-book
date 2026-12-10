"""The advisor page: route in three languages, menu entry, and a local import.

Gear, bags and the vault exist only in the browser. This test fixes the names
the import reads and the places the page is wired into, so a later rename in one
file cannot silently empty the page.
"""
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding='utf-8')


class RatgeberRouteTests(unittest.TestCase):
    def test_route_in_all_three_languages(self):
        catalogue = read('php/src/Catalogue.php')
        for segment in ("'ratgeber' => 'ratgeber'", "'ratgeber' => 'advisor'", "'ratgeber' => 'conseiller'"):
            with self.subTest(segment=segment):
                self.assertIn(segment, catalogue)

    def test_page_maps_template_file_and_seo(self):
        page = read('php/src/Page.php')
        self.assertIn("'ratgeber' => 'ratgeber',", page)
        self.assertIn("'ratgeber' => 'ratgeber.html',", page)
        self.assertIn("if ($page === 'ratgeber')", page)

    def test_template_exists_and_extends_the_app_layout(self):
        template = read('php/templates/app/ratgeber.twig')
        self.assertIn("{% extends 'app/layout.twig' %}", template)
        self.assertIn('data-seite="ratgeber"', template)
        # The shared text payload must load before sprache.js reads it.
        self.assertLess(template.index('texte-i18n.js'), template.index('sprache.js'))
        self.assertIn('/sprache.js', template)
        self.assertIn('/speicher.js', template)
        self.assertIn('/menue.js', template)


class RatgeberMenuTests(unittest.TestCase):
    """The advisor page exists but is not in the navigation (23.11.2026).

    It is not finished, so the character family names only classes and the
    character progress. The page keeps its family mark and stays reachable at
    its own address until it is released; the menu words stay for that day.
    """

    def test_menu_does_not_offer_the_advisor(self):
        shell = read('php/src/Shell.php')
        self.assertNotIn("['ratgeber', $app('ratgeber')", shell)
        menue = read('web/menue.js')
        self.assertNotIn("{ seite: 'ratgeber', href: app('ratgeber')", menue)

    def test_page_keeps_its_family_and_address(self):
        shell = read('php/src/Shell.php')
        block = shell.split('public function familyOf', 1)[1].split('public function menu', 1)[0]
        self.assertIn("'ratgeber'", block)
        self.assertRegex(block, r"'ratgeber'[^=]*=> 'charakter'")
        self.assertIn("app.menue_ratgeber", shell)
        menue = read('web/menue.js')
        self.assertIn("ratgeber: 'charakter'", menue)
        self.assertIn("ratgeber: 'advisor'", menue)

    def test_menu_words_exist_in_three_languages(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import texte_i18n

        erwartet = {'de': 'Ratgeber', 'en': 'Advisor', 'fr': 'Conseiller'}
        for lang, wort in erwartet.items():
            with self.subTest(lang=lang):
                self.assertEqual(texte_i18n.text(lang, 'app.menue_ratgeber'), wort)


class RatgeberImportTests(unittest.TestCase):
    def test_companion_reads_gear_bags_and_vault(self):
        companion = read('web/companion.js')
        for pair in ("'current.xml': 'gear'", "'inventory.xml': 'bags'", "'characterVault.xml': 'bank'"):
            with self.subTest(pair=pair):
                self.assertIn(pair, companion)
        self.assertIn("'gear', 'bags', 'bank'", companion)

    def test_storage_keeps_them_bounded(self):
        speicher = read('web/speicher.js')
        self.assertIn('gear: ausruestung(eintrag.gear)', speicher)
        self.assertIn('bags: taschen(eintrag.bags)', speicher)
        self.assertIn('bank: bank(eintrag.bank)', speicher)
        # A cap keeps one import from filling localStorage with bag contents.
        self.assertIn('slice(0, 240)', speicher)

    def test_page_shows_the_three_sets_and_the_search(self):
        seite = read('web/ratgeber.js')
        for schluessel in ("'Taschen'", "'Bank'", "'Gemeinsam'", 'rat-suche-feld'):
            with self.subTest(schluessel=schluessel):
                self.assertIn(schluessel, seite)
        for schluessel in ("KATALOG_PLATZ", "MQL_EIGNUNG", "gegenstaende-' + sprache"):
            with self.subTest(schluessel=schluessel):
                self.assertIn(schluessel, seite)

    def test_page_texts_exist_in_three_languages(self):
        texte = '\n'.join(read('i18n/%s.json' % lang) for lang in ('de', 'en', 'fr'))
        for sprache in ('"app.rat_einleitung"',):
            with self.subTest(sprache=sprache):
                self.assertIn(sprache, texte)
        self.assertEqual(texte.count('"app.rat_einleitung"'), 3)
        for schluessel in ('rat_kandidaten_knopf', 'rat_kandidaten_titel',
                           'rat_kandidaten_titel_platz', 'rat_kandidaten_hinweis',
                           'rat_kandidaten_ohne', 'rat_kandidaten_ohne_stand',
                           'rat_kandidaten_ohne_werte', 'rat_tausch_titel',
                           'rat_tausch_hinweis', 'rat_tausch_anzahl', 'rat_werte_fehlt',
                           'rat_werte_quelle', 'rat_vergleich_stufe'):
            with self.subTest(schluessel=schluessel):
                self.assertEqual(texte.count('"app.%s"' % schluessel), 3, schluessel)


class RatgeberWerteTests(unittest.TestCase):
    """Values decide the comparison; the item level stays the gate (30.11.2026).

    The stat file is generated (tools/build_ratwerte.py) and loads only when a
    player asks for candidates, so the page keeps working without it.
    """

    def test_values_load_only_with_the_candidates(self):
        seite = read('web/ratgeber.js')
        self.assertIn("'/gegenstand-werte.js'", seite)
        self.assertIn("gegenstand-wertarten-' + sprache", seite)
        self.assertIn('ladeWerte()', seite)
        self.assertIn('wertDelta', seite)
        self.assertIn('eigeneWerte', seite)
        # The item-level gate stays; the comparison decides the grouping.
        self.assertIn('wirksam <= ref.level', seite)

    def test_page_shows_a_second_list_for_trade_offs(self):
        template = read('php/templates/app/ratgeber.twig')
        for kennung in ('rat-kandidaten-tausch', 'rat-tausch-titel',
                        'rat-tausch-hinweis', 'rat-tausch-liste'):
            with self.subTest(kennung=kennung):
                self.assertIn(kennung, template)

    def test_row_component_carries_value_differences(self):
        zeile = read('web/treffer-zeile.js')
        self.assertIn('mql-row-deltas', zeile)
        self.assertIn('mql-delta-besser', zeile)
        css = read('web/filter-ui.css')
        for name in ('.mql-row-deltas', '.mql-delta-besser', '.mql-delta-schlechter'):
            with self.subTest(name=name):
                self.assertIn(name, css)

    def test_release_and_classification_know_the_files(self):
        ignore = read('.gitignore')
        self.assertIn('web/gegenstand-werte.js', ignore)
        self.assertIn('web/gegenstand-wertarten-*.js', ignore)
        teile = read('tools/release_components.py')
        self.assertIn('gegenstand-wertarten', teile)
        self.assertIn('gegenstand-werte.js', teile)
        release = read('tools/build_release.py')
        self.assertIn('baue_ratwerte', release)


class RatgeberSetsTests(unittest.TestCase):
    """Set check: worn sets, sets among the suggestions, a better set.

    The set file is generated (tools/build_rat_sets.py) and loads only when the
    folded block is opened, so the page pays nothing for it on load.
    """

    def test_template_carries_the_folded_set_block(self):
        template = read('php/templates/app/ratgeber.twig')
        for kennung in ('id="rat-sets"', 'rat-sets-liste', 'rat-sets-hinweis',
                        'rat-sets-pruefen', 'rat-sets-ergebnis',
                        'rat-sets-vorschlaege-liste', 'rat-sets-besser-liste'):
            with self.subTest(kennung=kennung):
                self.assertIn(kennung, template)

    def test_page_loads_the_set_file_only_when_the_block_opens(self):
        seite = read('web/ratgeber.js')
        self.assertIn("'/rat-sets.js'", seite)
        self.assertIn("block.addEventListener('toggle'", seite)
        self.assertIn('ladeSets()', seite)
        for name in ('setIndexVon', 'setPasst', 'setVorschlaege', 'setBesser',
                     'pruefeSets', 'starteSets'):
            with self.subTest(name=name):
                self.assertIn('function ' + name, seite)
        # Only worn pieces count; no set is invented from a name.
        self.assertIn('charakter.gear.slots', seite)

    def test_set_texts_exist_in_three_languages(self):
        texte = '\n'.join(read('i18n/%s.json' % lang) for lang in ('de', 'en', 'fr'))
        for schluessel in ('rat_sets_titel', 'rat_sets_hinweis', 'rat_sets_keine',
                           'rat_sets_stand', 'rat_sets_ab', 'rat_sets_naechster',
                           'rat_sets_laedt', 'rat_sets_fehlt', 'rat_sets_pruefen',
                           'rat_sets_vorschlaege', 'rat_sets_vorschlaege_keine',
                           'rat_sets_vorschlag_stand', 'rat_sets_besser',
                           'rat_sets_besser_keine', 'rat_sets_besser_stand'):
            with self.subTest(schluessel=schluessel):
                self.assertEqual(texte.count('"app.%s"' % schluessel), 3, schluessel)

    def test_release_knows_the_generated_file(self):
        ignore = read('.gitignore')
        self.assertIn('web/rat-sets.js', ignore)
        teile = read('tools/release_components.py')
        self.assertIn('rat-sets.js', teile)
        release = read('tools/build_release.py')
        self.assertIn('baue_rat_sets', release)


if __name__ == '__main__':
    unittest.main()
