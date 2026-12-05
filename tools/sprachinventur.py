#!/usr/bin/env python3
"""Where every visible word of the site comes from, and how the layers relate.

The site speaks German, English and French, but its own wording is not kept in
one place. This report names the places it is kept in, counts what each of them
holds and lists the names that occur in more than one of them. It is the base
for [`docs/fachbereiche/sprache.md`](../docs/fachbereiche/sprache.md) and is
checked by `tests/test_sprachinventur.py`.

Sources, in the order a page fills them:

1. browser dictionaries   `web/texte*.js`            -> `window.MQL_TEXTE`
2. server catalogue words `build_katalogseiten.py`   -> `phpdata/labels.json`
3. list modules           `php/src/*.php` `words()`  -> page + filter model
4. language templates     `php/templates/app/*-de.twig` and siblings
5. filter vocabularies    `web/*-filter.js`, `web/karten-aufgabenfilter.js`
6. inline page dictionaries  `<script>` blocks of `web/*.html`

The filter's own 15 control words are already unified in `web/filter-texte.js`
(layer 1b); everything else is still scattered. Below the wording sits the data
layer: the per-language artefacts the generators write, and the generators that
carry language tables of their own. Both are reported here, because a missing
language in the data is as visible as a missing sentence.

    python3 tools/sprachinventur.py [--json]

The browser dictionaries are read by running them in Node, because they merge
into one object and only the merged result is what a page sees.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'
TEMPLATES = ROOT / 'php' / 'templates'
PHP_SRC = ROOT / 'php' / 'src'
LANGS = ('de', 'en', 'fr')

# Keys without a text on purpose: the two legal pages carry their own
# dictionary inside the HTML (`inline_html_dicts`), not in `texte*.js`.
LEGAL_PAGES = ('impressum.html', 'datenschutz.html')


# --------------------------------------------------------------------------
# Layer 1: browser dictionaries
# --------------------------------------------------------------------------

_NODE_TEXTE = r"""
const fs = require('fs'), path = require('path'), vm = require('vm');
const ctx = {window: {}, document: {documentElement: {getAttribute: () => 'de'},
  addEventListener() {}, querySelector() { return null; }},
  localStorage: {getItem() { return null; }, setItem() {}},
  navigator: {language: 'de'}};
ctx.window.document = ctx.document;
ctx.window.localStorage = ctx.localStorage;
ctx.window.navigator = ctx.navigator;
vm.createContext(ctx);
const dir = process.argv[1];
const texts = fs.readdirSync(dir).filter((f) => /^texte-.*\.js$/.test(f)).sort();
const files = ['texte.js'].concat(texts, ['filter-texte.js']);
const perFile = {}, merged = {}, failures = {};
for (const file of files) {
  const before = new Set();
  for (const lang of Object.keys(ctx.window.MQL_TEXTE || {})) {
    for (const key of Object.keys(ctx.window.MQL_TEXTE[lang])) before.add(lang + '/' + key);
  }
  try {
    vm.runInContext(fs.readFileSync(path.join(dir, file), 'utf8'), ctx);
  } catch (error) {
    failures[file] = String(error && error.message || error);
    continue;
  }
  const texts = ctx.window.MQL_TEXTE || {};
  perFile[file] = {};
  for (const lang of Object.keys(texts)) {
    perFile[file][lang] = Object.keys(texts[lang])
      .filter((key) => !before.has(lang + '/' + key)).sort();
    merged[lang] = texts[lang];
  }
  /* A page may keep its wording in its own global instead of MQL_TEXTE;
     `texte-abenteuer.js` does. Name it so the report can count it. */
}
const globals = {};
for (const name of Object.keys(ctx.window)) {
  if (name === 'MQL_TEXTE' || name === 'MQL_FILTER_TEXTE' || !/^MQL_[A-Z0-9_]*_TEXTE$/.test(name)) continue;
  const table = ctx.window[name];
  if (table && typeof table === 'object') globals[name] = Object.keys(table).sort();
}
/* The filter vocabulary keeps one table per language. */
const filter = {};
for (const lang of Object.keys(ctx.window.MQL_FILTER_TEXTE || {})) {
  filter[lang] = Object.keys(ctx.window.MQL_FILTER_TEXTE[lang]).sort();
}
process.stdout.write(JSON.stringify({files, perFile, globals, filter, merged, failures}));
"""


def browser_texte() -> dict:
    """Per file and language the keys it adds, plus the merged dictionaries."""
    out = subprocess.run(['node', '-e', _NODE_TEXTE, str(WEB)],
                         capture_output=True, text=True, check=False)
    if out.returncode != 0:
        raise RuntimeError('node konnte die Textdateien nicht lesen: '
                           + (out.stderr or '').strip()[:400])
    data = json.loads(out.stdout)
    # Which file defines a global of its own (`window.MQL_ABENTEUER_TEXTE`).
    owners = {}
    for name in data.get('globals', {}):
        for path in sorted(WEB.glob('texte*.js')):
            if re.search(r'window\.%s\s*=' % re.escape(name), path.read_text(encoding='utf-8')):
                owners[name] = path.name
    data['globals'] = {name: {'file': owners.get(name, ''), 'keys': keys}
                       for name, keys in data.get('globals', {}).items()}
    return data


# --------------------------------------------------------------------------
# Layer 2: server catalogue words
# --------------------------------------------------------------------------

def server_words() -> dict:
    """`WORDS` and `EXTRA` of the static catalogue generator, per language."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import build_katalogseiten as katalog  # noqa: E402  (needs sys.path)

    return {'WORDS': katalog.WORDS, 'EXTRA': katalog.EXTRA}


# --------------------------------------------------------------------------
# Layer 3: list modules in PHP
# --------------------------------------------------------------------------

def _array_at(text: str, start: int) -> str:
    """The `[...]` array starting at `start`, brackets balanced, strings kept."""
    depth, i = 0, start
    while i < len(text):
        char = text[i]
        if char in '([':
            depth += 1
        elif char in ')]':
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
        elif char in "'\"":
            quote, i = char, i + 1
            while i < len(text) and text[i] != quote:
                if text[i] == '\\':
                    i += 1
                i += 1
        i += 1
    return text[start:]


def _string_pairs(body: str) -> dict:
    """Top-level `'key' => 'value'` pairs of a PHP array literal."""
    pairs, depth, i = {}, 0, 0
    while i < len(body):
        char = body[i]
        if char in '[({':
            depth += 1
        elif char in '])}':
            depth -= 1
        elif char in "'\"":
            quote, j, chunk = char, i + 1, ''
            while j < len(body) and body[j] != quote:
                if body[j] == '\\':
                    j += 1
                    if j < len(body):
                        chunk += body[j]
                    j += 1
                    continue
                chunk += body[j]
                j += 1
            rest = body[j + 1:].lstrip()
            if depth == 1 and rest.startswith('=>'):
                found = re.match(r"=>\s*(?:'((?:[^'\\]|\\.)*)'|\"((?:[^\"\\]|\\.)*)\")", rest)
                if found:
                    pairs[chunk] = found.group(1) if found.group(1) is not None else found.group(2)
            i = j
        i += 1
    return pairs


def php_module_words() -> dict:
    """`words()` dictionaries of the PHP classes: class -> lang -> key -> value."""
    modules = {}
    for path in sorted(PHP_SRC.glob('*.php')):
        source = path.read_text(encoding='utf-8')
        head = re.search(r'function words\([^)]*\)[^{]*\{', source)
        if not head:
            continue
        body = source[head.end():]
        langs = {}
        for lang in LANGS:
            found = re.search(r"['\"]%s['\"]\s*=>\s*\[" % lang, body)
            if found:
                langs[lang] = _string_pairs(_array_at(body, found.end() - 1))
        if langs:
            modules[path.stem] = langs
    return modules


# --------------------------------------------------------------------------
# Layer 4: language-specific templates
# --------------------------------------------------------------------------

def language_twins() -> dict:
    """`base-de.twig` and its siblings: which triples exist, which are partial."""
    twins = {}
    for path in sorted(TEMPLATES.rglob('*.twig')):
        for lang in LANGS:
            if path.stem.endswith('-' + lang):
                twins.setdefault(path.stem[:-3], {})[lang] = str(path.relative_to(ROOT))
    return twins


def template_literals(limit: int = 40) -> list:
    """Visible words in templates that come from no dictionary."""
    word = re.compile(r'[A-Za-zÄÖÜäöüßÀ-ÿ]{2,}')
    rows = []
    for path in sorted(TEMPLATES.rglob('*.twig')):
        source = path.read_text(encoding='utf-8')
        text = re.sub(r'\{#.*?#\}', ' ', source, flags=re.S)
        text = re.sub(r'/\*.*?\*/', ' ', text, flags=re.S)
        text = re.sub(r'\{\{.*?\}\}', ' ', text, flags=re.S)
        text = re.sub(r'\{%.*?%\}', ' ', text, flags=re.S)
        text = re.sub(r'<[^>]*>', ' ', text)
        count = len(word.findall(text))
        if count >= limit:
            rows.append((count, str(path.relative_to(ROOT))))
    return sorted(rows, reverse=True)


# --------------------------------------------------------------------------
# Layer 5 and 6: markup keys, script lookups, inline page dictionaries
# --------------------------------------------------------------------------

def markup_keys() -> dict:
    """`data-t="…"` keys per file, for templates and static pages."""
    keys = {}
    for path in list(TEMPLATES.rglob('*.twig')) + list(WEB.glob('*.html')):
        found = re.findall(r'data-t="([A-Za-z0-9_.-]+)"', path.read_text(encoding='utf-8'))
        if found:
            keys[str(path.relative_to(ROOT))] = found
    return keys


def script_lookup_keys() -> list:
    """`MQL_T('x')`, `T('x')` and `t('x')` calls: (file, line, key)."""
    calls = []
    pattern = re.compile(r"(?<![A-Za-z_.])(?:MQL_T|T|t)\('([A-Za-z0-9_]+)'\)")
    for path in sorted(WEB.rglob('*.js')):
        relative = str(path.relative_to(ROOT))
        if 'chattest' in relative or path.name.startswith('texte'):
            continue
        for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            for found in pattern.finditer(line):
                calls.append((relative, number, found.group(1)))
    return calls


def _js_object_keys(text: str, start: int) -> list:
    """Keys of a JavaScript object literal starting at `start` (`{`)."""
    keys, depth, i = [], 0, start
    while i < len(text):
        char = text[i]
        if char in '{([':
            depth += 1
        elif char in '})]':
            depth -= 1
            if depth == 0:
                return keys
        elif char in "'\"":
            quote, j, chunk = char, i + 1, ''
            while j < len(text) and text[j] != quote:
                if text[j] == '\\':
                    j += 1
                chunk += text[j] if j < len(text) else ''
                j += 1
            rest = text[j + 1:].lstrip()
            if depth == 1 and rest.startswith(':'):
                keys.append(chunk)
            i = j
        elif char.isalpha() or char == '_':
            end = i
            while end < len(text) and (text[end].isalnum() or text[end] == '_'):
                end += 1
            name = text[i:end]
            if depth == 1 and text[end:].lstrip().startswith(':'):
                keys.append(name)
            i = end
            continue
        i += 1
    return keys


def js_inline_dicts() -> dict:
    """Dictionaries a hand-written script carries itself: file -> keys.

    Same shape as the static pages: a `de:`/`en:`/`fr:` object. The two filter
    vocabularies in `web/aufgaben-filter.js` and `web/karten-aufgabenfilter.js`
    are found this way; the `texte*.js` files are counted separately.
    """
    found = {}
    for path in sorted(WEB.rglob('*.js')):
        relative = str(path.relative_to(ROOT))
        if path.name.startswith('texte') or 'chattest' in relative:
            continue
        # Generated material (catalogue, maps, icons) is data, not wording.
        if (re.search(r'-(de|en|fr)\.js$', path.name) or path.stat().st_size > 400_000
                or 'karten-daten' in relative or 'erkennung' in relative):
            continue
        source = path.read_text(encoding='utf-8')
        keys = set()
        for hit in re.finditer(r"\b(?:de|en|fr)\s*:\s*\{", source):
            keys.update(_js_object_keys(source, source.index('{', hit.start())))
        if keys:
            found[relative] = sorted(keys)
    return found


def inline_html_dicts() -> dict:
    """Keys a static page defines in its own `<script>` block: file -> keys.

    Recognised by the shape of a dictionary: a `de:`/`en:`/`fr:` object inside
    a script. A page without that shape translates nothing of its own.
    """
    defined = {}
    for path in sorted(WEB.glob('*.html')):
        source = path.read_text(encoding='utf-8')
        keys = set()
        for block in re.findall(r'<script[^>]*>(.*?)</script>', source, re.S):
            for found in re.finditer(r"\b(?:de|en|fr)\s*:\s*\{", block):
                keys.update(_js_object_keys(block, block.index('{', found.start())))
        if keys:
            defined[path.name] = sorted(keys)
    return defined


# --------------------------------------------------------------------------
# The report
# --------------------------------------------------------------------------

# --------------------------------------------------------------------------
# The data layer: what the extractors and generators write per language
# --------------------------------------------------------------------------

# One entry per artefact a generator writes once per language. A missing
# language is a delivery gap, not only a text gap.
DATA_ARTEFACTS = {
    'web/daten-{lang}.js': 'quests and deeds (build_daten.py)',
    'web/daten-taten-{lang}.js': 'deeds (build_daten.py --art taten)',
    'web/rezepte-{lang}.js': 'recipes (build_rezepte.py)',
    'web/gegenstaende-{lang}.js': 'item search index (build_gegenstandssuche.py)',
    'web/gegenstand-wertarten-{lang}.js': 'stat labels (build_ratwerte.py)',
    'web/belohnungen-{lang}.js': 'reward browser (build_belohnungen.py)',
    'web/sets-{lang}.js': 'set list (build_sets_client.py)',
    'web/suche-{lang}.js': 'central search index (build_suche.py)',
    'web/gebiete-{lang}.js': 'shared landscape navigation (build_gebiete.py)',
    'web/karten-start-{lang}.js': 'map start metadata (build_php_data.py)',
    'web/karten-kurz-{lang}.js': 'compact map counts (build_karten_kurz.py)',
    'web/kartenebenen-{lang}.js': 'map layers (build_kartenebenen.py)',
    'web/reise-{lang}.js': 'travel planner (build_reise.py)',
    'web/ruf-quellen-{lang}.js': 'reputation sources (build_fraktionen.py)',
    'web/epik-{lang}.js': 'epic story view (build_epik.py)',
    'web/abenteuer-{lang}.js': 'adventure overview (build_abenteuer.py)',
    'web/vorkommen-{lang}.js': 'resource occurrences (build_vorkommen.py)',
    'web/klassen-guide-{lang}.js': 'class guide (build_klassen_guides.py)',
    'phpdata/{lang}/mcp-class.json': 'MCP class map (build_php_data.py)',
    'phpdata/{lang}/mcp-vendor.json': 'MCP vendor index (build_php_data.py)',
}


def data_files() -> dict:
    """Which per-language artefacts exist, and where a language is missing."""
    report = {}
    for pattern, source in DATA_ARTEFACTS.items():
        present = [lang for lang in LANGS if (ROOT / pattern.format(lang=lang)).is_file()]
        report[pattern] = {'source': source, 'present': present}
    return report


def python_words() -> dict:
    """Generators that carry their own per-language word tables.

    A builder may name a game label the client delivers; when it writes a
    heading or a noun of its own, that word belongs in the wording catalogue.
    The count is a reminder, not a failure: the doc names the known places.
    """
    found = {}
    pattern = re.compile(r"""['"]de['"]\s*:\s*[({'"]""")
    for path in sorted(list(ROOT.glob('*.py')) + list((ROOT / 'tools').glob('*.py'))):
        source = path.read_text(encoding='utf-8')
        hits = len(pattern.findall(source))
        if hits:
            found[str(path.relative_to(ROOT))] = hits
    return found


def report() -> dict:
    texte = browser_texte()
    merged = texte['merged']
    base = set(merged.get('de', {}))
    parity = {}
    for lang in LANGS[1:]:
        keys = set(merged.get(lang, {}))
        parity[lang] = {'missing': sorted(base - keys), 'extra': sorted(keys - base)}

    words = server_words()
    words_parity = {}
    for table, languages in words.items():
        reference = set(languages['de'])
        words_parity[table] = {'count': len(reference)}
        for lang in LANGS[1:]:
            words_parity[table][lang] = {
                'missing': sorted(reference - set(languages[lang])),
                'extra': sorted(set(languages[lang]) - reference),
            }

    modules = php_module_words()
    module_parity = {}
    for name, languages in modules.items():
        if set(languages) != set(LANGS):
            module_parity[name] = {'missing_language': sorted(set(LANGS) - set(languages)), 'keys': 0}
            continue
        reference = set(languages['de'])
        module_parity[name] = {
            'keys': len(reference),
            'inconsistent': {lang: sorted(reference ^ set(languages[lang]))
                             for lang in LANGS[1:] if reference ^ set(languages[lang])},
        }

    # Keys whose name exists in more than one layer, with the German value each
    # layer gives it. A name that means different things is not reusable.
    places = collections.defaultdict(list)
    for key, value in merged.get('de', {}).items():
        if isinstance(value, str):
            places[key].append(('texte', value))
    for table, languages in words.items():
        for key, value in languages['de'].items():
            places[key].append((table, value))
    for name, languages in modules.items():
        for key, value in languages.get('de', {}).items():
            places[key].append((name, value))
    shared = {key: value for key, value in places.items() if len(value) > 1}
    conflicting = {key: value for key, value in shared.items()
                   if len({text for _, text in value}) > 1}

    # Keys the markup and the scripts ask for.
    known = set(base)
    for keys in inline_html_dicts().values():
        known.update(keys)
    markup = markup_keys()
    markup_unknown = {path: sorted({key for key in keys if key not in known})
                      for path, keys in markup.items()}
    markup_unknown = {path: keys for path, keys in markup_unknown.items() if keys}
    calls = script_lookup_keys()
    call_unknown = sorted({(path, key) for path, _, key in calls if key not in known})

    twins = language_twins()
    incomplete = {base: langs for base, langs in twins.items()
                  if set(langs) != set(LANGS)}

    return {
        'browser': {
            'files': texte['files'],
            'failures': texte['failures'],
            'keys': {lang: len(merged.get(lang, {})) for lang in LANGS},
            'parity': parity,
            'per_file': {name: {lang: len(keys) for lang, keys in languages.items()}
                         for name, languages in texte['perFile'].items()
                         if name != 'filter-texte.js'},
            'separate': {name: len(info['keys']) for name, info in texte['globals'].items()},
            'owners': {info['file']: {'global': name, 'keys': len(info['keys'])}
                       for name, info in texte['globals'].items() if info['file']},
        },
        'filter': {
            'keys': {lang: len(keys) for lang, keys in texte.get('filter', {}).items()},
            'parity': {lang: sorted(set(texte['filter'].get('de', []))
                                    ^ set(texte['filter'].get(lang, [])))
                       for lang in LANGS},
        },
        'server': {'tables': words_parity},
        'modules': module_parity,
        'scripts_own': {name: len(keys) for name, keys in js_inline_dicts().items()},
        'shared_keys': {
            'names': len(shared),
            'same_wording': len(shared) - len(conflicting),
            'conflicting': len(conflicting),
            'examples': {key: value for key, value in list(conflicting.items())[:12]},
        },
        'markup': {'keys': len({key for keys in markup.values() for key in keys}),
                   'unknown': markup_unknown},
        'scripts': {'calls': len(calls), 'unknown': call_unknown},
        'templates': {'twins': len(twins), 'incomplete': incomplete,
                      'literals': template_literals()},
        'inline': inline_html_dicts(),
        'data': data_files(),
        'python_words': python_words(),
    }


def _print(data: dict) -> None:
    browser = data['browser']
    print('Browser-Wörterbücher (web/texte*.js), Schlüssel je Datei und Sprache')
    for name, counts in browser['per_file'].items():
        own = browser['owners'].get(name)
        extra = '  (eigenes Global %s: %d)' % (own['global'], own['keys']) if own else ''
        print('  %-24s %s%s' % (name, '  '.join('%s %d' % (lang, counts.get(lang, 0))
                                                for lang in LANGS), extra))
    print('  %-24s %s' % ('zusammen', '  '.join('%s %d' % (lang, browser['keys'][lang])
                                               for lang in LANGS)))
    for lang, diff in browser['parity'].items():
        print('  %s: fehlt %d, zu viel %d' % (lang, len(diff['missing']), len(diff['extra'])))
    for name, keys in browser['separate'].items():
        print('  eigenes Global %-26s %d Schlüssel' % (name, keys))
    if browser['failures']:
        print('  Fehler beim Laden:', browser['failures'])

    print('\nWörterbuch des Filter-Bausteins (web/filter-texte.js)')
    print('  %d Schlüssel je Sprache%s' % (max(data['filter']['keys'].values() or [0]),
                                           '' if not any(data['filter']['parity'].values()) else '  ABWEICHUNG'))

    print('\nServer-Wörter (build_katalogseiten.py -> phpdata/labels.json)')
    for table, info in data['server']['tables'].items():
        print('  %-6s %3d Schlüssel je Sprache' % (table, info['count']))

    print('\nWörterbücher der PHP-Listenmoduln (words())')
    for name, info in data['modules'].items():
        if 'missing_language' in info:
            print('  %-12s unvollständig: %s' % (name, info['missing_language']))
        else:
            print('  %-12s %3d Schlüssel%s' % (name, info['keys'],
                                               '  ABWEICHUNG' if info['inconsistent'] else ''))

    shared = data['shared_keys']
    print('\nGleiche Schlüsselnamen in mehreren Schichten: %d '
          '(gleicher Wortlaut %d, abweichend %d)'
          % (shared['names'], shared['same_wording'], shared['conflicting']))
    for key, places in shared['examples'].items():
        print('  %-14s %s' % (key, ' | '.join('%s=%s' % (where, text) for where, text in places)))

    markup = data['markup']
    print('\nMarkup: %d Schlüssel mit data-t' % markup['keys'])
    for path, keys in markup['unknown'].items():
        print('  ohne Text: %s -> %s' % (path, ', '.join(keys)))

    scripts = data['scripts']
    print('Skripte: %d Aufrufe von MQL_T/T/t' % scripts['calls'])
    for path, key in scripts['unknown']:
        print('  ohne Text: %s -> %s' % (path, key))

    templates = data['templates']
    print('\nVorlagen in mehreren Sprachen: %d Familien' % templates['twins'])
    for base, langs in templates['incomplete'].items():
        print('  unvollständig: %s -> %s' % (base, ', '.join(sorted(langs))))
    print('  Text ohne Wörterbuch (ab 40 Wörtern):')
    for count, path in templates['literals'][:12]:
        print('    %5d  %s' % (count, path))

    print('\nEigene Wörterbücher in statischen Seiten')
    for name, keys in data['inline'].items():
        print('  %-18s %d Schlüssel' % (name, len(keys)))

    own = data['scripts_own']
    print('\nEigene Wörterbücher in Skripten: %d Dateien, %d Schlüsselnamen'
          % (len(own), sum(own.values())))
    for name, count in sorted(own.items(), key=lambda row: -row[1])[:12]:
        print('  %-34s %3d' % (name, count))

    print('\nDatenschicht: je Sprache erzeugte Dateien')
    for pattern, info in data['data'].items():
        missing = [lang for lang in LANGS if lang not in info['present']]
        state = 'vollständig' if not missing else ('fehlt: ' + ', '.join(missing)
                                                   if info['present'] else 'nicht gebaut')
        print('  %-36s %-20s %s' % (pattern, state, info['source']))

    words = data['python_words']
    print('\nSprachtabellen in Generatoren: %d Dateien, %d Einträge'
          % (len(words), sum(words.values())))
    for name, count in sorted(words.items(), key=lambda row: -row[1])[:8]:
        print('  %-34s %3d' % (name, count))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json', action='store_true', help='als JSON ausgeben')
    options = parser.parse_args()
    data = report()
    if options.json:
        print(json.dumps(data, ensure_ascii=False, indent=1, default=str))
    else:
        _print(data)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
