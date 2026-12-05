# Language: where the site's own wording lives

The site speaks German, English and French. Its **own** words — menu, filters,
buttons, notes, page titles, search-engine descriptions — are ours to write;
**game words** (quest, deed and item names, area names, profession and stat
names) come from the client and are never translated by us.

This document is the inventory of the first kind. It names every place our
wording is kept, how it reaches the screen, and what has to change if a layer is
merged. The numbers come from `tools/sprachinventur.py` and are checked by
`tests/test_sprachinventur.py`; the cleanup itself is tracked in
[`docs/todos/sprachen.md`](../todos/sprachen.md).

Scope: **DE, EN and FR only.** A further interface language is not part of the
cleanup. One decision is prepared, though: today a language means *interface,
address and game data at once*; a later interface locale (`/es/`, `/ru/`) would
have to run on the English catalogue data. Every layer below therefore keeps the
two apart — wording is ours, names come from the data.

## The catalogue (since 05.12.2026)

`i18n/de.json`, `i18n/en.json` and `i18n/fr.json` hold the site's own words in
one flat, namespaced catalogue. Three programs read and write it:

| Who | What |
|---|---|
| `tools/build_texte.py` | writes the three files; `--pruefen` compares instead of writing and fails on drift; `--js` regenerates `web/filter-texte.js` (`filter.*`) and `web/texte-i18n.js` (`app.*`, all three languages) |
| `tools/texte_i18n.py` | the reader for every Python generator: `text(lang, key)`, `texte(lang, prefix)` |
| `php/src/Texte.php` | the reader for PHP: `Texte::get($lang, 'menu.barter_text')`; the copy it reads is `phpdata/i18n/<lang>.json`, written by `tools/build_php_labels.py` |
| Twig | `{{ t('landmark.evidenced') }}`, bound to the page language by `View.php` |
| Browser | `window.MQL_TEXTE` from `web/texte-i18n.js`, loaded by the shell of both page families; `sprache.js` / `listen-sprache.js` build `MQL_T` on top |

A key has exactly one owner. `build_texte.py` reports a key that two owners fill
with different text instead of letting the last one win, and a namespace a file
still provides is rebuilt from that file — so a deleted word disappears instead
of lingering. Keys whose file is gone (or that never had one) stay in the
catalogue untouched.

Namespaces in use: `app.*` (browser dictionary), `filter.*` (the filter
component), `word.*` / `extra.*` (catalogue wording), one per PHP list
(`vendors.*`, `givers.*`, …), `craft.bucket.*` / `craft.leaf.*`,
`title.kind.*`, `seo.*` and a few single keys (`meta.og_bild`, `menu.*`,
`landmark.*`).

The browser no longer reads ten `texte*.js` files: `web/texte-i18n.js` is
generated from `app.*` and loaded by the shell of both page families
(`php/templates/layout.twig` and `php/templates/app/layout.twig`), so every page
sees the same wording and a missing key cannot come from a page that forgot one
file. The menu is one namespace as well: `Shell::menuData()` and
`build_katalogseiten` read `app.menue_*`/`app.d_*`, the same keys `menue.js`
uses.

Moved out of their files on 05.12.2026: the filter's control words
(`web/filter-texte.js` is now generated), the title kinds
(`tools/titelarten.py`), the crafting buckets and their "Allgemein" leaf
(`tools/rezeptkategorien.py`), the search-engine nouns, plural forms and French
colon spacing (`tools/seo.py`), the catalogue words `WORDS`/`EXTRA`
(`build_katalogseiten.py` now reads `word.*`/`extra.*`), the eleven PHP list
vocabularies (`Vendors::words()` and its siblings call `Texte::gruppe()`) and the
section titles and legal-page wording. Their tables are gone.

Since then the Twig templates read `{{ t('word.qlabel') }}` instead of
`{{ w.qlabel }}`; `$w` remains only for PHP code that builds strings (menu,
breadcrumb, links) and is fed from the same catalogue.

## The six layers

| # | Layer | Files | Keys per language | Read by |
|---|-------|-------|-------------------|---------|
| 1 | Browser payload | `web/texte-i18n.js`, generated from `app.*` | 814 | `data-t` in markup, `MQL_T()` in scripts |
| 2 | Catalogue words | `i18n/*.json`: `word.*` + `extra.*`, read by `build_katalogseiten.py` | 423 (256 + 167) | `phpdata/labels.json` → `Catalogue::words()` |
| 3 | PHP vocabularies | `php/src/*.php`: eleven `words()`/`klient()` methods that read `Texte::gruppe()`; a few inline triples remain | 0 in the source | page intro, filter definition, `data-set-texte` |
| 4 | Dictionaries inside scripts | the hand-written files that still carry their own words (`web/eignung.js`, `web/karten-aufgabenfilter.js`, …) | shrinking | suitability chips, map layers, dashboard |
| 5 | Dictionary inside a page | `web/impressum.html` | 12 | its own `data-t` keys |
| 6 | One template per language | `php/templates/app/start-{de,en,fr}.twig`, `chat-{de,en,fr}.twig` | three full texts | the whole start and chat page |

Above them sit two generators that shape wording rather than store it:
`tools/seo.py` builds every page title and description from rules (counts,
singular/plural, colon spacing, length limits) and `tools/php_viewmodel.py`
supplies facet labels — game labels from the client where they exist, a local
table (`TIER_LABEL`, `BERUF_LABEL`) where they do not. `php/src/Mcp.php` carries
the assistant instructions in English.

### 1. Browser dictionaries

`web/texte.js` sets `window.MQL_TEXTE`; every `texte-*.js` merges into it, so a
page must load `texte.js` first and `sprache.js` last. `web/sprache.js` exposes
`MQL_T(key)`, and it **returns the key itself** when a text is missing:
`<span data-t="aufgaben">` shows `aufgaben`. On the deeds view the same function
looks for `<key>_taten` first, so one key carries two wording variants without a
separate dictionary. `web/listen-sprache.js` does the same for pages that start
no application controller.

`texte-abenteuer.js` does not merge at all — it writes
`window.MQL_ABENTEUER_TEXTE` for the current language only. It is the only file
of its kind, but nothing prevents a second one.

### 2. Server catalogue words

`build_katalogseiten.py` holds `WORDS` (256 keys) and `EXTRA` (167) per
language; `tools/build_php_labels.py` exports them to `phpdata/labels.json`,
together with the start-page titles and descriptions from `build_seo.PAGES` and
the `sections` wording. `Catalogue::words($lang)` merges `WORDS` and `sections`,
`Shell::words()` hands the result to every page as `$w`, and Twig reads
`{{ w.qlabel }}`. Entity templates use no literal text, so layer 2 is complete
for them.

### 3. PHP list vocabularies

Every list that lives on the server carries its own dictionary:
`Adventures` (39 keys), `Barter` (44), `Bosses` (15), `Factions` (24), `Givers`
(61), `Instances` (73), `Landmarks` (24), `Sets` (36), `Titles` (25), `Vendors`
(48), `Vorkommen` (37). The same shape each time: `words(string $lang)` returns
`['de' => […], 'en' => […], 'fr' => […]]`. They are in parity, but each is a
separate copy — the menu already reads `Vendors::words()`, `Barter::words()`,
`Sets::words()` and `Vorkommen::words()` next to `$w`.

Next to them sit shorter forms of the same idea: **inline triples**
(`['de' => 'In der gefilterten Übersicht suchen', 'en' => …, 'fr' => …][$lang]`)
in `Page.php`, `Shell::menuData()`, `Items.php`, `Givers.php` and
`php/templates/entity/landmarke.twig`, and **positional arrays** whose index
carries the meaning (`Items.php` header row, the 15-word array in
`filter-server.js`).

### 4. Dictionaries inside scripts

Twenty hand-written scripts translate themselves, among them
`web/karten-aufgabenfilter.js` (36 keys, the map's quest finder),
`web/aufgaben-filter.js` (30, quests and deeds), `web/eignung.js` (49,
suitability chips), `web/menue.js` (28, the client menu). `web/filter-texte.js`
is their shared table for the filter's control words (see below).

`web/sets-filter.js` takes a fourth route: it reads `data-set-texte`, a JSON
attribute that `php/templates/sets/list.twig` fills from `Sets::words()`.

### 5. Dictionary inside a page

`web/impressum.html` carries its own three-language dictionary for its 12
`data-t` keys. The other static pages borrow layer 1.

### 6. One template per language

`start-de.twig`, `start-en.twig`, `start-fr.twig` and the three chat guides are
written out per language (≈460–520 words and ≈820–910 words of visible text
each). They are consistent today because a change touches three files, but no
check compares them and no key exists to compare.

## One filter label, four ways

The filter is one component (`web/filter-ui.js`), mounted by every list. Its 15
control words (`search`, `filter`, `close`, `sort`, `reset`, `more`, `count`,
`show`, `loading`, `error`, `retry`, `fallback`, `invalidRange`, `min`, `max`)
reach it in four different ways:

- **Server lists** (vendors, givers, titles, factions, landmarks, instances,
  bosses, barter, ressources): `X::words()` writes the labels into the filter
  definition (`php/src/FilterModel.php`), `web/filter-server.js` builds
  `config.labels` from it, `filter-ui.js` throws `Missing filter label` if one
  is absent.
- **Browser lists** (quests, deeds, item search, crafting, rewards, quest
  finder): `web/listen/*.js` holds `labelKey` names, `web/*-filter.js` resolves
  them through `MQL_T()` into layer 1.
- **Sets**: `Sets::words()['klient']` → `data-set-texte` → `sets-filter.js`.
- **Map finder**: a dictionary of its own in `web/karten-aufgabenfilter.js`,
  which also writes the theme names a second time.

**Since 05.12.2026 the component's own control words live in one file**,
`web/filter-texte.js`: `filter-ui.js` falls back to it for all 15 keys, and a
list passes only what it says differently (its count, its search placeholder, a
narrower reset word). `filter-server.js` (a positional array), `aufgaben-filter.js`
and `karten-aufgabenfilter.js` were reduced to those exceptions. The item,
crafting, reward and set filters still carry their own `reset`, `count` and
`loading`; they follow when they are next touched. The server vocabularies
(`X::words()`) still repeat the 15 as well — they belong to stage 4.

## The data pipeline: what the extractors write, and where

The interface wording is one half. The other half is the text the extractors and
generators produce, and it has to arrive in the same three languages, every time,
from the client file to the published page. Six stages, one rule each:

| Stage | Place | Rule |
|---|---|---|
| Export | `tools/update_data.py`, `tools/hole_karten.py`, the DAT readers | A new client state is staged in its own folder with `diff.json`; nothing replaces live data. |
| Update | `~/.cache/llb-data-update-*`, `daten/*.json` | Old and new inputs are built with the **same** generators, otherwise the diff compares texts, not data. |
| Localisation | `lore/labels/<sprache>/…`, `Quests_<sprache>.lua`, `items.xml` labels | A game name is taken from the client in that language. A missing label is a finding: the field is left out, never filled with the German or English word. |
| Generation | `web/daten-<lang>.js`, `rezepte-<lang>.js`, `gegenstaende-<lang>.js`, `vorkommen-<lang>.js`, `klassen-guide-<lang>.js`, `phpdata/<lang>/…` | One language list drives every generator (`build_katalogseiten.LANGS`, `Catalogue::LANGS`, the tools' `SPRACHEN`). A generator writes text only from the catalogue or from client labels — never a heading of its own. |
| Delivery | `tools/build_release.py`, `upload.py` | Every language artefact is carried together. A release missing one language fails `pruefen()` instead of shipping a half-translated site. |
| Test | `tools/sprachinventur.py`, `tests/test_sprachinventur.py`, the per-data tests | Parity per artefact: an artefact that exists for one language must exist for all three; the existing data tests (`test_reisedaten`, `test_vorkommen_seiten`, `test_sets_client`) hold the content. |

What that means for the extractors, concretely:

- **No default language inside a builder.** `'de'` must not stand in for
  "whatever the site speaks". A generator receives the language and writes only
  that language's file.
- **No interface wording in a generator.** A builder that prints "Vorkommen",
  "Handwerksstufe" or "%s Rezepte" writes a word that belongs to the catalogue.
  Today 31 generator files still hold 182 language entries of their own
  (`tools/seo.py`, `build_seo.py`, `tools/rezeptkategorien.py`,
  `tools/php_viewmodel.py`, `build_gegenstandssuche.py`, `tools/titelarten.py`,
  `tools/vorkommen_viewmodel.py` …). They are the work list; a generator keeps a
  word only while it is a **client label** it reads, not a sentence it invents.
- **Every text names its origin** — client label, plugin catalogue, or our
  catalogue. Mixing them silently is how a German noun ends up in the French
  item page.
- **Data stays language-neutral.** `daten/*.json` carries keys and ids; the
  per-language output sits beside it. A future interface language can then run
  on the English catalogue without touching a single generator.

`tools/sprachinventur.py` prints the data artefacts and their languages
(`Datenschicht`), so a missing language is visible before a release. On
05.12.2026 every listed artefact existed in all three languages; only
`phpdata/<lang>/mcp-class.json` was missing in the local checkout, because its
`phpdata` predates the class map.

## What goes wrong today

1. **A bare key reaches the page.** `web/epik.js` asks for `keine_treffer`, which
   no dictionary holds; the empty state of the epic list shows `keine_treffer`.
   The test lists it as a known gap.
2. **A German sentence in the English page.** `sets-filter.js` still falls back
   to German for its three exceptions (`count`, `invalidRange`, `placeholder`,
   `wort(key, 'Zurücksetzen')`). The control words themselves come from the
   catalogue, so a missing one is an error again, not a silent German word.
3. **One key name, several meanings.** 122 key names occur in more than one
   layer; 121 carry the same wording (pure duplication), one means something
   else: `word.vorkommen` is the URL slug `vorkommen`, `app.vorkommen` the
   display word "Vorkommen". The rest is duplication that shrinks with each
   merge — the count in `tests/test_sprachinventur.py` may only go down.
4. **The menu is built twice, named once.** `Shell::menuData()` (PHP) and
   `web/menue.js` (client) still build the four families separately, but both
   read `app.menue_*`/`app.d_*` from the catalogue; only structure and links are
   duplicated, and `tests/test_menue_entitaeten.js` compares them.
5. **Prose drifts between two copies.** `web/start*.html` and
   `php/templates/app/start-*.twig` carry the same page twice. The news
   paragraph had already drifted by 05.12.2026 (`tests/test_i18n.js` caught it;
   the static copies were brought back to the template's wording). A change to
   the start or chat page is three hand-made edits, and nothing compares more
   than that one block.

## Rules for new wording

- **Our words in a dictionary, game words from the data.** Never translate a
  quest, item, area, class, profession or stat name. Where the client has a
  label, use it; where it has none, leave the field out rather than invent a
  word.
- **A new text gets a key in all three languages at once**, in the layer that
  already owns the page. No page-local dictionary for new pages; the existing
  ones shrink as they are touched.
- **No fallback that hides a gap.** A missing key must fail a test, not show a
  German sentence or a key name. Where a fallback is unavoidable at runtime,
  choose the English text and report the key.
- **Names carry their owner**: `filter.reset` next to `vendor.reset` when the
  wording differs. A name that means different things in two layers is a bug.
- **Markup uses keys, not German defaults.** New `data-t` spans carry the key and
  the German text only as a no-JavaScript fallback that the build may strip.

## Target shape

The shape the site is moving into, with the first parts already in place:

```
i18n/de.json, i18n/en.json, i18n/fr.json      (one file per language, flat keys)
   ├── Python generators  texte_i18n.text(lang, 'craft.bucket.waffen')
   ├── Twig:    {{ t('landmark.evidenced') }}      via a small PHP reader
   ├── PHP:     Texte::get($lang, 'menu.barter_text')
   └── Browser: window.MQL_FILTER_TEXTE = {…}      generated from filter.*
```

- **One source, many readers.** The catalogue is authoritative; both browser
  assets (`web/filter-texte.js`, `web/texte-i18n.js`) are generated from it, so a
  key exists once.
- **Namespaced keys** with one owner each; a name that means different things in
  two places gets its own namespace.
- **The filter is the first proof.** Its 15 control words come from the
  catalogue, every list passes only its exceptions, and a list that passes
  nothing still renders. Done for server lists, quest/deed filter, map finder,
  item search, crafting, rewards, sets, vendor barter list and the related
  lists.
- **Game names stay out.** They are read per language from the catalogue data
  (`daten-<sprache>.js`, `phpdata/<sprache>/…`), never looked up in the
  interface catalogue. An English-only catalogue with a translated interface
  would then be a data choice, not a code change.
- **Long pages become templates with keys** — not necessarily immediately: the
  start page may keep prose, but it should read its headings and labels from
  the catalogue so a missing language is visible.

## Migration in stages

1. **Ratchet, no rewrite.** The tests pin parity, missing keys, the data
   artefacts and the number of shared key names. Every further step lowers that
   number.
2. **Catalogue built (05.12.2026).** `tools/build_texte.py` reads every source
   that still keeps words itself — `texte*.js`, `WORDS`, `EXTRA` and the PHP
   `words()` dictionaries — and writes `i18n/<lang>.json`; the filter, title
   kinds, crafting buckets and search-engine nouns already live there.
3. **Filter done (05.12.2026).** The component's control words are one table; a
   list passes only what it says differently. The remaining crafting group
   labels (`words[]` in `handwerk-filter.js`) follow when that file is next
   touched.
4. **Next: Twig to `t()`** page by page, starting with the entity templates that
   already use `$w`, then the components, then the app pages.
5. **Next: menus from one source.** `Shell::menuData()` stays authoritative, the
   client menu reads a JSON built from it; `tests/test_menue_entitaeten.js` then
   compares wording, not structure.
6. **Next: start and chat pages** move from three files to one template with
   keys.
7. **Only then** a further interface locale becomes cheap: a fourth JSON file,
   an English catalogue and the language list in `Sprache::ERLAUBT` and
   `Catalogue::LANGS` — nothing else.

Each stage keeps DE/EN/FR visible and checked in the browser: one page with each
sort of text, the filter on desktop and phone, an empty result, and a page
without JavaScript.

## Checks

```bash
python3 tools/build_texte.py --pruefen  # ist i18n/ aktuell gegenüber seinen Quellen?
python3 tools/texte_i18n.py filter.reset  # einen Text in allen Sprachen anzeigen
python3 tools/sprachinventur.py         # die Inventur mit allen Zahlen
python3 -m unittest tests.test_texte_i18n tests.test_sprachinventur
node tests/test_i18n.js                 # Schlüssel, Platzhalter, leere Texte
node tests/test_menue_entitaeten.js     # Menüwort in beiden Renderern
```

`tests/test_i18n.js` still lists its files by hand and therefore misses
`texte-abenteuer.js`, `texte-ratgeber.js` and `texte-vergleich.js`; the Python
test reads every `texte*.js` and covers them.
