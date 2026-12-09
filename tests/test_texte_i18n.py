"""The text catalogue `i18n/<sprache>.json`, from the generator to the page.

One test per stage of the chain, in the order a change takes it:

1. every language holds the same keys and no empty text;
2. the generators read the catalogue and return exactly what stands in it;
3. `web/filter-texte.js` is the catalogue's `filter.*` section, byte for byte;
4. the catalogue is up to date with its remaining sources (`build_texte.py`);
5. every key a template or a PHP class asks for exists in all three languages;
6. the copy PHP reads (`phpdata/i18n/`) is the same file, when the data is built.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for pfad in (ROOT, ROOT / 'tools'):
    if str(pfad) not in sys.path:
        sys.path.insert(0, str(pfad))

import texte_i18n  # noqa: E402
import seo  # noqa: E402

LANGS = ('de', 'en', 'fr')


class KatalogTest(unittest.TestCase):
    def test_every_language_holds_the_same_keys(self):
        daten = texte_i18n.katalog()
        basis = set(daten['de'])
        self.assertGreater(len(basis), 1000)
        for lang in LANGS:
            self.assertEqual(sorted(set(daten[lang]) - basis), [], '%s: zu viel' % lang)
            self.assertEqual(sorted(basis - set(daten[lang])), [], '%s: fehlt' % lang)
            leer = [key for key, wert in daten[lang].items() if not str(wert).strip()]
            self.assertEqual(leer, [], '%s: leerer Text' % lang)

    def test_keys_are_namespaced(self):
        for key in texte_i18n.katalog()['de']:
            self.assertRegex(key, r'^[a-z][a-z0-9_]*\.[A-Za-z0-9_.]+$', key)


class GeneratorTest(unittest.TestCase):
    """The generators take their words from the catalogue, not from a table."""

    def test_seo_nouns_and_colon(self):
        for lang in LANGS:
            one, many = seo.noun(lang, 'quest')
            self.assertEqual(one, texte_i18n.text(lang, 'seo.noun.quest.one'))
            self.assertEqual(many, texte_i18n.text(lang, 'seo.noun.quest.many'))
            self.assertEqual(seo.colon(lang), texte_i18n.text(lang, 'seo.colon'))
            self.assertEqual(seo.count(lang, 1, 'quest'), seo.num(1, lang) + ' ' + one)
            self.assertEqual(seo.count(lang, 3, 'quest'), seo.num(3, lang) + ' ' + many)

    def test_title_kinds(self):
        import titelarten

        for client_key, slug in titelarten.KINDS.items():
            for lang in LANGS:
                self.assertEqual(titelarten.label(client_key, lang),
                                 texte_i18n.text(lang, 'title.kind.' + slug.replace(' ', '_')),
                                 '%s/%s' % (client_key, lang))
        self.assertEqual(titelarten.label('Unbekannt', 'de'), '')

    def test_recipe_buckets(self):
        import rezeptkategorien as rezepte

        for schluessel, _basen in rezepte.BUENDEL:
            for lang in LANGS:
                self.assertTrue(texte_i18n.text(lang, 'craft.bucket.' + schluessel))
        liste, eintraege, _hinweise = rezepte.baum(
            {'1': {'de': 'Leichte Rüstung', 'en': 'Light Armour', 'fr': 'Armure légère'}},
            'fr')
        self.assertEqual(eintraege['Armure légère'][0], rezepte.buendel('Light Armour'))
        for schluessel, label in liste:
            self.assertEqual(label, texte_i18n.text('fr', 'craft.bucket.' + schluessel))


class BrowserPayloadTest(unittest.TestCase):
    """`web/texte-i18n.js` is generated from the `app.*` namespace."""

    def test_payload_matches_the_catalogue(self):
        import build_texte

        sammlung = build_texte.sammeln()
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / 'texte-i18n.js'
            erzeugt = build_texte.schreibe_browser(sammlung, ziel).read_text(encoding='utf-8')
        vorhanden = (ROOT / 'web' / 'texte-i18n.js').read_text(encoding='utf-8')
        self.assertEqual(vorhanden, erzeugt,
                         'web/texte-i18n.js ist veraltet: python3 tools/build_texte.py --js')

    def test_payload_carries_every_app_key(self):
        import re
        payload = (ROOT / 'web' / 'texte-i18n.js').read_text(encoding='utf-8')
        for lang in LANGS:
            block = re.search(r'window\.MQL_TEXTE\.%s = \{(.*?)\n\t\};' % lang, payload, re.S)
            self.assertIsNotNone(block, lang)
            keys = set(re.findall(r'^\t\t\t"([a-z0-9_]+)":', block.group(1), re.M))
            soll = set(texte_i18n.texte(lang, 'app'))
            self.assertEqual(sorted(soll - keys), [], '%s: fehlt im Paket' % lang)


class FilterJsTest(unittest.TestCase):
    """`web/filter-texte.js` is generated from the catalogue."""

    def test_file_matches_the_catalogue(self):
        import build_texte

        sammlung = build_texte.sammeln()
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / 'filter-texte.js'
            erzeugt = build_texte.schreibe_js(sammlung, ziel).read_text(encoding='utf-8')
        vorhanden = (ROOT / 'web/filter-texte.js').read_text(encoding='utf-8')
        self.assertEqual(vorhanden, erzeugt,
                         'web/filter-texte.js ist veraltet: python3 tools/build_texte.py --js')

    def test_every_control_word_is_in_the_catalogue(self):
        erwartet = ('search', 'filter', 'close', 'sort', 'reset', 'more', 'count', 'show',
                    'loading', 'error', 'retry', 'fallback', 'invalidRange', 'min', 'max',
                    'appended', 'end')
        for key in erwartet:
            self.assertTrue(texte_i18n.text('de', 'filter.' + key))
        self.assertEqual(set(texte_i18n.texte('de', 'filter')), set(erwartet))


class BuildTest(unittest.TestCase):
    def test_catalogue_is_up_to_date_with_its_sources(self):
        if shutil.which('node') is None:
            self.skipTest('node fehlt')
        lauf = subprocess.run([sys.executable, str(ROOT / 'tools' / 'build_texte.py'),
                               '--pruefen'], capture_output=True, text=True, cwd=str(ROOT))
        self.assertEqual(lauf.returncode, 0,
                         lauf.stdout.strip() + lauf.stderr.strip())


class NutzungTest(unittest.TestCase):
    """No page asks for a key the catalogue does not have."""

    def test_twig_and_php_keys_exist(self):
        daten = texte_i18n.katalog()
        fehlend = []
        for path in sorted((ROOT / 'php').rglob('*.twig')):
            quelle = path.read_text(encoding='utf-8')
            for key in re.findall(r"(?<![A-Za-z_.])t\('([a-z][a-z0-9_.]+)'\)", quelle):
                for lang in LANGS:
                    if key not in daten[lang]:
                        fehlend.append('%s: %s (%s)' % (path.name, key, lang))
        for path in sorted((ROOT / 'php' / 'src').glob('*.php')):
            quelle = path.read_text(encoding='utf-8')
            for key in re.findall(r"Texte::get\(\s*[^,]+,\s*'([a-z][a-z0-9_.]+)'", quelle):
                for lang in LANGS:
                    if key not in daten[lang]:
                        fehlend.append('%s: %s (%s)' % (path.name, key, lang))
        self.assertEqual(fehlend, [])

    def test_php_reads_the_same_file(self):
        phpdata = Path(os.environ.get('LLB_PHP_DATA', ROOT / 'phpdata')) / 'i18n'
        if not phpdata.is_dir():
            self.skipTest('phpdata/i18n fehlt (tools/build_php_labels.py)')
        for lang in LANGS:
            self.assertEqual(json.loads((phpdata / ('%s.json' % lang)).read_text(encoding='utf-8')),
                             json.loads((ROOT / 'i18n' / ('%s.json' % lang)).read_text(encoding='utf-8')),
                             'phpdata/i18n/%s.json weicht ab' % lang)


if __name__ == '__main__':
    unittest.main()
