"""The site's own wording stays complete in German, English and French.

The wording lives in several layers (see `tools/sprachinventur.py` and
`docs/fachbereiche/sprache.md`). No layer may drop a key in one language, and
every key the markup or a script asks for must have a text — otherwise a player
sees a bare key name or a German sentence in the English page.

The test reads the same report the tool prints, so a failure names the layer.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

import sprachinventur as inventur  # noqa: E402

# Known gaps, each with its reason. An entry belongs to the cleanup in
# docs/todos/sprachen.md and leaves this set when it is fixed.
KNOWN_SCRIPT_KEYS = {
    # The empty state of the epic list asks for a key no dictionary holds.
    ('web/epik.js', 'keine_treffer'),
}

# Key names that occur in more than one layer. The number may only go down:
# a cleanup that merges a layer lowers it, a new copy raises it.
# 124 since 10.12.2026: the five-family header names `familie_aufgaben` and
# `familie_belohnungen` in both the catalogue words and the extra table.
MAX_SHARED_KEY_NAMES = 124


class Sprachinventur(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = inventur.report()

    def test_browser_dictionaries_load(self):
        self.assertEqual(self.report['browser']['failures'], {},
                         'eine Textdatei lässt sich nicht laden')

    def test_browser_dictionaries_complete(self):
        for lang, diff in self.report['browser']['parity'].items():
            self.assertEqual(diff['missing'], [], 'web/texte*.js: %s fehlt' % lang)
            self.assertEqual(diff['extra'], [], 'web/texte*.js: %s zu viel' % lang)

    def test_server_words_complete(self):
        for table, info in self.report['server']['tables'].items():
            for lang in ('en', 'fr'):
                self.assertEqual(info[lang]['missing'], [], '%s: %s fehlt' % (table, lang))
                self.assertEqual(info[lang]['extra'], [], '%s: %s zu viel' % (table, lang))

    def test_module_words_complete(self):
        for name, info in self.report['modules'].items():
            self.assertNotIn('missing_language', info, '%s: Sprache fehlt' % name)
            self.assertEqual(info['inconsistent'], {}, '%s: Schlüssel weichen ab' % name)

    def test_markup_keys_have_a_text(self):
        self.assertEqual(self.report['markup']['unknown'], {},
                         'data-t ohne Text (eigene Seite oder texte*.js ergänzen)')

    def test_script_keys_have_a_text(self):
        unknown = {(path, key) for path, key in self.report['scripts']['unknown']}
        self.assertEqual(unknown - KNOWN_SCRIPT_KEYS, set(),
                         'MQL_T/T/t ohne Text')

    def test_language_templates_complete(self):
        self.assertEqual(self.report['templates']['incomplete'], {},
                         'eine Vorlage hat nicht alle drei Sprachen')

    def test_filter_vocabulary_complete(self):
        filter_table = self.report['filter']
        self.assertEqual(filter_table['keys'].get('de'), 17,
                         'web/filter-texte.js: nicht 17 Schlüssel')
        for lang, diff in filter_table['parity'].items():
            self.assertEqual(diff, [], 'web/filter-texte.js: %s weicht ab' % lang)

    def test_data_delivery_is_complete(self):
        # An artefact that exists for one language must exist for all three;
        # a language that was never generated counts as not built, not as gap.
        for pattern, info in self.report['data'].items():
            present = set(info['present'])
            self.assertFalse(present and present != set(('de', 'en', 'fr')),
                             '%s: nur %s erzeugt' % (pattern, ', '.join(sorted(present))))

    def test_shared_key_names_do_not_grow(self):
        names = self.report['shared_keys']['names']
        self.assertLessEqual(names, MAX_SHARED_KEY_NAMES,
                             'neuer Schlüsselname in einer zweiten Schicht: %d' % names)


if __name__ == '__main__':
    unittest.main()
