#!/usr/bin/env python3
"""Collect the site's own wording into `i18n/<sprache>.json`.

Every owner that still keeps words in its own file is read here and written into
the catalogue under its namespace; owners that already read the catalogue are
not read again. The list below is therefore a migration list, not a fixed set:
an entry leaves `QUELLEN` as soon as its file takes its words from `i18n/`.

    python3 tools/build_texte.py            Katalog schreiben und Bericht drucken
    python3 tools/build_texte.py --pruefen  nur vergleichen (Exit 1 bei Abweichung)
    python3 tools/build_texte.py --js       zusätzlich web/filter-texte.js erzeugen

What is written where:

- `app.*`      `web/texte*.js` (browser dictionaries, still hand-written JS)
- `word.*` / `extra.*`  `build_katalogseiten.WORDS` / `.EXTRA`
- `<modul>.*`  the `words()` dictionaries of `php/src/*.php`
- `filter.*`   `web/filter-texte.js` — generated from the catalogue instead
- `craft.bucket.*`, `title.kind.*`, `seo.*` — moved out of the generators that
  now read `i18n` themselves

A key filled twice with different text is reported, never silently overwritten.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for pfad in (ROOT, ROOT / 'tools'):
    if str(pfad) not in sys.path:
        sys.path.insert(0, str(pfad))

import texte_i18n as i18n  # noqa: E402
import sprachinventur  # noqa: E402

# Files that still hold their words themselves: namespace -> how to read it.
# No source left: every namespace now lives in `i18n/` itself. The tuple stays
# so a future file (a page that still keeps its own words) can be listed here.
QUELLEN = ()

# One namespace per PHP list vocabulary; the class name names it.
PHP_MODULE_SKIP = {'catalogue', 'shell'}

# Tables that move out of their generator in the same change; `--import` reads
# them once to fill the catalogue, afterwards the catalogue is the source.
def import_tabellen() -> i18n.Sammlung:
    """Bootstrap: the words the generators still carry themselves."""
    import rezeptkategorien
    import seo
    import titelarten

    katalog_texte = i18n.Sammlung()
    katalog_texte.merge('title.kind', 'tools/titelarten.KINDS',
                        {lang: {key.replace(' ', '_'): werte[lang]
                                for key, werte in titelarten.KINDS.items()}
                         for lang in i18n.LANGS})
    katalog_texte.merge('craft.bucket', 'tools/rezeptkategorien.BUENDEL',
                        {lang: {kennung: beschriftung[lang]
                                for kennung, beschriftung, _ in rezeptkategorien.BUENDEL}
                         for lang in i18n.LANGS})
    katalog_texte.merge('seo.noun', 'tools/seo.NOUNS',
                        {lang: {('%s.%s' % (art, form)): wort
                                for art, formen in seo.NOUNS[lang].items()
                                for form, wort in zip(('one', 'many'), formen)}
                         for lang in i18n.LANGS})
    katalog_texte.merge('', 'tools/seo.COLON',
                        {lang: {'seo.colon': seo.COLON[lang]} for lang in i18n.LANGS})
    katalog_texte.merge('filter', 'web/filter-texte.js', js_filter_texte())
    return katalog_texte


def js_filter_texte() -> dict:
    """The filter table as the browser sees it: language -> key -> word."""
    skript = r"""
const fs = require('fs'), path = require('path'), vm = require('vm');
const ctx = {window: {}};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(process.argv[1], 'filter-texte.js'), 'utf8'), ctx);
process.stdout.write(JSON.stringify(ctx.window.MQL_FILTER_TEXTE || {}));
"""
    import json
    import subprocess
    aus = subprocess.run(['node', '-e', skript, str(ROOT / 'web')],
                         capture_output=True, text=True, check=True)
    return json.loads(aus.stdout)



def quell_namensraeume() -> set:
    """Namespaces that still come from a file of their own."""
    namen = {namespace for namespace, _, _ in QUELLEN}
    for modul in sprachinventur.php_module_words():
        if modul.lower() not in PHP_MODULE_SKIP:
            namen.add(modul.lower())
    return namen


def sammeln(importieren: bool = False) -> i18n.Sammlung:
    """Read every remaining source into one collection.

    The catalogue keeps every key whose namespace no file owns any more: those
    words live in `i18n/` alone (filter, craft, title, seo, meta, landmark, …).
    A namespace that a file still provides is rebuilt from that file, so a
    deleted word disappears instead of lingering.
    """
    eigen = quell_namensraeume()
    katalog_texte = i18n.Sammlung()

    for lang in i18n.LANGS:
        for key, wert in i18n.laden(lang).items():
            if key.split('.')[0] not in eigen:
                katalog_texte.merge('', 'i18n/%s.json' % lang, {lang: {key: wert}})

    if importieren:
        fremd = import_tabellen()
        for lang in i18n.LANGS:
            for key, wert in fremd.texte[lang].items():
                katalog_texte.merge('', 'Import', {lang: {key: wert}})

    for namespace, quelle, lesen in QUELLEN:
        katalog_texte.merge(namespace, quelle, lesen())

    for modul, sprachen in sorted(sprachinventur.php_module_words().items()):
        if modul.lower() in PHP_MODULE_SKIP:
            continue
        katalog_texte.merge(modul.lower(), 'php/src/%s.php' % modul, sprachen)
    return katalog_texte


def schreibe_js(sammlung: i18n.Sammlung, ziel: Path | None = None) -> Path:
    """`web/filter-texte.js` from the catalogue's filter namespace."""
    zeilen = {
        'de': [], 'en': [], 'fr': [],
    }
    for lang in i18n.LANGS:
        for key in ('search', 'filter', 'close', 'sort', 'reset', 'more', 'count', 'show',
                    'loading', 'error', 'retry', 'fallback', 'invalidRange', 'min', 'max',
                    'appended', 'end'):
            wert = sammlung.texte[lang].get('filter.' + key)
            if wert is None:
                raise SystemExit('filter.%s fehlt in %s – i18n nicht vollständig' % (key, lang))
            zeilen[lang].append('%s: %s' % (key, javascript(wert)))
    bloecke = []
    for lang in i18n.LANGS:
        bloecke.append("\t\t%s: {\n\t\t\t%s\n\t\t}" % (lang, ',\n\t\t\t'.join(zeilen[lang])))
    inhalt = """/* The filter component's own control words, in one place.
 *
 * Generated from i18n/<sprache>.json by tools/build_texte.py --js. Edit the
 * catalogue, not this file. `web/filter-ui.js` falls back to this table when a
 * list passed no label of its own; a list overrides only what it says
 * differently (its count, its search placeholder).
 *
 * Own wording only: filter option values are game terms and come from the
 * catalogue data.
 */
(function () {
	'use strict';
	window.MQL_FILTER_TEXTE = {
%s
	};
})();
""" % ',\n'.join(bloecke)
    ziel = ziel or (ROOT / 'web' / 'filter-texte.js')
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(inhalt, encoding='utf-8')
    return ziel


def schreibe_browser(sammlung: i18n.Sammlung, ziel: Path | None = None) -> Path:
    """`web/texte-i18n.js`: das Browser-Paket aus dem Namensraum `app.*`."""
    import json

    bloecke = []
    for lang in i18n.LANGS:
        zeilen = ['\t"%s": %s' % (key[len('app.'):], json.dumps(wert, ensure_ascii=False))
                  for key, wert in sorted(sammlung.texte[lang].items())
                  if key.startswith('app.')]
        bloecke.append('\twindow.MQL_TEXTE.%s = {\n\t\t%s\n\t};'
                       % (lang, ',\n\t\t'.join(zeilen)))
    inhalt = """/* Die Texte der Browseroberfläche, in drei Sprachen.
 *
 * Erzeugt aus i18n/<sprache>.json (Namensraum `app.*`) von
 * tools/build_texte.py --js. Diese Datei bearbeiten heißt: den Katalog
 * bearbeiten und neu erzeugen. Geladen wird sie auf jeder Seite vor
 * sprache.js; `MQL_T` (sprache.js) wählt die Sprache.
 */
(function () {
\t'use strict';
\twindow.MQL_TEXTE = window.MQL_TEXTE || {};
%s
\t/* Die Abenteuerübersicht liest ihr eigenes Global; es zeigt auf dieselben
\t   Texte der gerade geöffneten Sprache. */
\twindow.MQL_ABENTEUER_TEXTE = window.MQL_TEXTE[
\t\t(typeof document !== 'undefined' && document.documentElement
\t\t\t? document.documentElement.getAttribute('lang') || 'de' : 'de').slice(0, 2)
\t] || window.MQL_TEXTE.de;
})();
""" % '\n'.join(bloecke)
    ziel = ziel or (ROOT / 'web' / 'texte-i18n.js')
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(inhalt, encoding='utf-8')
    return ziel


def javascript(wert: str) -> str:
    return "'" + wert.replace('\\', '\\\\').replace("'", "\\'") + "'"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pruefen', action='store_true', help='nur vergleichen')
    parser.add_argument('--js', action='store_true', help='web/filter-texte.js erzeugen')
    parser.add_argument('--import', dest='importieren', action='store_true',
                        help='Tabellen der Generatoren einmalig übernehmen')
    options = parser.parse_args()

    sammlung = sammeln(options.importieren)
    fehler = sammlung.pruefen()
    for zeile in sammlung.kollisionen[:20]:
        print('KOLLISION ' + zeile)
    if len(sammlung.kollisionen) > 20:
        print('… %d weitere Kollisionen' % (len(sammlung.kollisionen) - 20))

    if options.pruefen:
        abweichend = []
        for lang in i18n.LANGS:
            datei = i18n.pfad(lang)
            vorhanden = i18n.laden(lang)
            neu = sammlung.texte[lang]
            for key in sorted(set(vorhanden) | set(neu)):
                if vorhanden.get(key) != neu.get(key):
                    abweichend.append('%s: %s' % (lang, key))
        if abweichend:
            print('i18n veraltet – %d Abweichungen, z. B. %s'
                  % (len(abweichend), ', '.join(abweichend[:5])))
            return 1
        if fehler:
            print('\n'.join(fehler[:20]))
            return 1
        print('i18n: %d Schlüssel je Sprache, in Ordnung' % len(sammlung.texte['de']))
        return 0

    sammlung.schreiben(herkunft=True)
    print('i18n: %d Schlüssel je Sprache geschrieben (%d Kollisionen)'
          % (len(sammlung.texte['de']), len(sammlung.kollisionen)))
    if options.js:
        print('geschrieben:', schreibe_js(sammlung).relative_to(ROOT))
        print('geschrieben:', schreibe_browser(sammlung).relative_to(ROOT))
    if fehler:
        print('\n'.join(fehler[:20]))
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
