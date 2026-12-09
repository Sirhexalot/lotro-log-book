"""The progressive catalogue loading: opt-in, controls and fallbacks.

Static guards only; the behaviour is checked in the browser by
`tests/browser_nachladen.js` against the local preview. What this file pins is
easy to lose in a later edit: which server lists opted in, that the no-JS
fallback and the plain indexes stay intact, and that both client lists no
longer carry a visible page number.
"""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

AUTO_LISTS = ('Barter', 'Factions', 'Givers', 'Landmarks', 'Mounts', 'Titles',
              'Vendors', 'Vorkommen')
NOT_YET = ('Bosses', 'Instances')


class ListenNachladenTest(unittest.TestCase):
    def read(self, path):
        return (ROOT / path).read_text(encoding='utf-8')

    def test_the_eight_server_lists_opt_in(self):
        for name in AUTO_LISTS:
            text = self.read('php/src/%s.php' % name)
            self.assertIn("'auto' => true", text, name)
        for name in NOT_YET:
            text = self.read('php/src/%s.php' % name)
            self.assertNotIn("'auto' => true", text, name + ' stays on 200 rows per page')

    def test_the_shell_appends_and_reuses_the_request(self):
        ui = self.read('web/filter-ui.js')
        for marker in ('autoAppend', 'autoBudget', "load('append'", 'appendedOnce',
                       'nextPageState', 'mqlAppend', 'restoreEntry', 'restoreLimit',
                       "text('appended')", "text('end')"):
            self.assertIn(marker, ui, marker)
        adapter = self.read('web/filteradapter.js')
        self.assertIn('appendResults', adapter)
        self.assertIn('document.importNode', adapter)

    def test_the_labels_exist_in_every_language(self):
        for lang in ('de', 'en', 'fr'):
            text = self.read('i18n/%s.json' % lang)
            self.assertIn('"filter.appended"', text, lang)
            self.assertIn('"filter.end"', text, lang)
            self.assertIn('appended:', self.read('web/filter-texte.js'), lang)
            self.assertIn('end:', self.read('web/filter-texte.js'), lang)

    def test_sets_and_source_groups_are_client_blocks(self):
        sets = self.read('web/sets-filter.js')
        self.assertIn("kind:'limit'", sets)
        self.assertNotIn('sets-pagination', sets)
        # The hand-written script must stay trackable; the generated data
        # beside it remains ignored.
        self.assertTrue((ROOT / 'web/sets-filter.js').is_file())
        self.assertIn('!web/sets-filter.js', self.read('.gitignore'))
        sources = self.read('web/entitaeten-listen.js')
        self.assertIn("pagination:{kind:'limit',size:30}", sources)
        self.assertNotIn('sets-pagination', sources)

    def test_plain_indexes_keep_their_server_pager(self):
        template = self.read('php/templates/entity/list.twig')
        self.assertIn('data-katalog-eintraege', template)
        self.assertIn('data-katalog-navi', template)
        self.assertIn('rel="next"', template)
        # Page 1 of the deed index keeps its server list for no-JS visitors;
        # the filter script hides it once it has mounted.
        self.assertIn('<div id="taten-bisher">', template)
        self.assertNotIn('<div id="taten-bisher" hidden>', template)
        self.assertIn('katalogseiten.js', self.read('php/src/Shell.php'))
        self.assertIn('bisher.hidden = true', self.read('web/taten-index.js'))
        index_js = self.read('web/katalogseiten.js')
        self.assertIn('mqlKatalog', index_js)
        self.assertIn('snapshot', index_js)
        self.assertTrue((ROOT / 'web/katalogseiten.js').is_file())


if __name__ == '__main__':
    unittest.main()
