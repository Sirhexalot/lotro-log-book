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

## The six layers

| # | Layer | Files | Keys per language | Read by |
|---|-------|-------|-------------------|---------|
| 1 | Browser dictionaries | `web/texte*.js` (10 files) plus `MQL_ABENTEUER_TEXTE` in `texte-abenteuer.js` | 766 (+52) | `data-t` in markup, `MQL_T()` in scripts |
| 2 | Server catalogue words | `build_katalogseiten.py`: `WORDS` + `EXTRA` | 423 (256 + 167) | `phpdata/labels.json` → `$w` in Twig, `Catalogue::words()` |
| 3 | PHP vocabularies | `php/src/*.php`: `words()` in 11 classes, plus inline triples and positional arrays | 426 (+ triples) | page intro, filter definition, `data-set-texte` |
| 4 | Dictionaries inside scripts | 19 hand-written files (`web/eignung.js`, `web/aufgaben-filter.js`, `web/menue.js`, …) | 304 key names | filter labels, suitability chips, dashboard, menu |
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

Nineteen hand-written scripts translate themselves, among them
`web/karten-aufgabenfilter.js` (49 keys, the map's quest finder),
`web/aufgaben-filter.js` (44, quests and deeds), `web/eignung.js` (49,
suitability chips), `web/menue.js` (28, the client menu), `web/filter-server.js`
(15, **positional** array: the key names are mapped by index).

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
- **Map finder**: its own `labels` and `topicNames` object in
  `web/karten-aufgabenfilter.js` — the theme names are written a second time
  there, next to the client names the data already carries.

So the same 15 words exist three times in JavaScript and partly again in each
PHP vocabulary. `filter-ui.js` itself is clean: it holds no wording, only keys.
That is the pattern the rest needs.

## What goes wrong today

1. **A bare key reaches the page.** `web/epik.js` asks for `keine_treffer`, which
   no dictionary holds; the empty state of the epic list shows `keine_treffer`.
   The test lists it as a known gap.
2. **A German sentence in the English page.** `sets-filter.js` falls back to the
   German text when its key is missing (`wort(key, 'Zurücksetzen')`); the same
   pattern appears in several filter modules. A missing key is silent there.
3. **One key name, several meanings.** 213 key names occur in more than one
   layer; 169 carry the same wording (pure duplication), 44 mean something else:
   `level` is "Stufe" in `WORDS`, "Gegenstandsstufe" in `Vendors`,
   "Aufgabenstufe" in `Givers`, "Benötigte Charakterstufe" in `Sets`; `map` is
   "Auf der Karte öffnen", "Auf Karte zeigen", "Innenkarte" and "Im
   Kartenwerkzeug öffnen". A single flat key space would merge these.
4. **The menu exists twice.** `Shell::menuData()` (PHP) and `web/menue.js`
   (client) build the same four families with their own vocabularies;
   `tests/test_menue_entitaeten.js` compares them because nothing else would.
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

One catalogue per language, one consumer interface per side:

```
i18n/de.json, i18n/en.json, i18n/fr.json      (one file per language, flat keys)
   ├── Twig:    {{ t('filter.reset') }}          via a small PHP translator
   └── Browser: window.MQL_TEXTE = {…}           generated from the same files
```

- **One source, two readers.** Twig gets the wording from a translator
  (`php/src/Texte.php` or a Twig extension); the browser gets the same keys as a
  JSON payload per language, generated by a tool, so a key exists once.
- **Namespaced keys**: `menu.*`, `filter.*`, `progress.*`, entity names
  (`vendor.*`, `giver.*`, `set.*`) where the wording really differs.
- **The filter is the first proof.** Its 15 control words come from the
  catalogue, every list passes the same `config.labels`, and a missing key fails
  the test instead of throwing at runtime in the browser.
- **Game names stay out.** They are read per language from the catalogue data
  (`daten-<sprache>.js`, `phpdata/<sprache>/…`), never looked up in the
  interface catalogue. An English-only catalogue with a translated interface
  would then be a data choice, not a code change.
- **Long pages become templates with keys** — not necessarily immediately: the
  start page may keep prose, but it should read its headings and labels from
  the catalogue so a missing language is visible.

## Migration in stages

1. **Ratchet, no rewrite.** The new test already pins parity, missing keys and
   the number of shared key names. Every further step lowers that number.
2. **Build the catalogue from today's layers.** `tools/build_texte.py` reads
   `WORDS`, `EXTRA`, the PHP `words()` dictionaries and `texte*.js`, writes
   `i18n/<lang>.json` and leaves duplicates to a decision list. The site keeps
   working because both readers are generated from it.
3. **Switch the filter component first** (one component, many lists): all lists
   pass `config.labels` from the catalogue, then `filter-server.js`,
   `aufgaben-filter.js` and `karten-aufgabenfilter.js` lose their dictionaries.
4. **Move Twig to `t()`** page by page, starting with the entity templates that
   already use `$w`, then the components, then the app pages.
5. **Menus: one source.** `Shell::menuData()` stays authoritative, the client
   menu reads a JSON built from it; `tests/test_menue_entitaeten.js` then
   compares wording, not structure.
6. **Start and chat pages** move from three files to one template with keys when
   they are next touched.
7. **Only then** a further interface locale becomes cheap: a fourth JSON file,
   an English catalogue and the language list in `Sprache::ERLAUBT` and
   `Catalogue::LANGS` — nothing else.

Each stage keeps DE/EN/FR visible and checked in the browser: one page with each
sort of text, the filter on desktop and phone, an empty result, and a page
without JavaScript.

## Checks

```bash
python3 tools/sprachinventur.py       # the inventory with all counts
python3 -m unittest tests.test_sprachinventur
node tests/test_i18n.js               # key, placeholder and empty-value parity
node tests/test_menue_entitaeten.js   # menu wording in both renderers
```

`tests/test_i18n.js` still lists its files by hand and therefore misses
`texte-abenteuer.js`, `texte-ratgeber.js` and `texte-vergleich.js`; the Python
test reads every `texte*.js` and covers them.
