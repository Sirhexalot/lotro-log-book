# Language: wording in one place

## Current state

DE, EN and FR only. The inventory ([`../fachbereiche/sprache.md`](../fachbereiche/sprache.md)),
the text catalogue `i18n/<sprache>.json` and its end-to-end checks are in place;
the filter and four generators already read only the catalogue.

- [x] Inventory (05.12.2026): six layers counted, the four routes a filter label
  takes, and the failure modes written down.
- [x] Filter vocabulary (05.12.2026): `web/filter-texte.js` is the one place for
  the component's 15 control words in DE/EN/FR; `filter-ui.js` falls back to it,
  and `filter-server.js` (positional array), `aufgaben-filter.js` and
  `karten-aufgabenfilter.js` lost their copies.
- [x] Text catalogue (05.12.2026): `i18n/<sprache>.json` is written by
  `tools/build_texte.py` from every source that still keeps words itself
  (`texte*.js`, `WORDS`/`EXTRA`, the PHP `words()` dictionaries), read by the
  generators through `tools/texte_i18n.py` and by PHP/Twig through
  `php/src/Texte.php` and `t()`. The filter table, title kinds, crafting
  buckets and search-engine nouns live only there; `phpdata/i18n/` is the copy
  the site reads.
- [x] End-to-end test (05.12.2026): `tests/test_texte_i18n.py` checks parity,
  the generators' output against the catalogue, the generated
  `web/filter-texte.js`, freshness (`build_texte.py --pruefen`), every key a
  template or PHP class asks for, and that `phpdata/i18n/` equals `i18n/`.
- [x] `tools/sprachinventur.py` prints the counts; `tests/test_sprachinventur.py`
  pins parity, missing keys, the filter table, the language template triples,
  the data artefacts per language and the number of key names shared between
  layers (213 as of 05.12.2026, may only go down).
- [ ] `web/epik.js` asks for `keine_treffer`, which no dictionary holds; the epic
  list's empty state shows the key. Pinned as a known gap in the test.
- [x] `web/sets-filter.js` no longer falls back to a German sentence for the
  filter's control words: the component answers from the catalogue table.
- [ ] Crafting keeps 17 group labels in `words[]` inside `handwerk-filter.js`;
  they belong in `web/listen/handwerk.js` as `labelKey`s.
- [ ] Static start pages and PHP start templates are the same page twice; the
  news paragraph had drifted and was aligned on 05.12.2026. One copy should go.
- [ ] Positional arrays hide their key order (`Items.php` header row). They move
  into the catalogue like every other text.

## Cleanup, in stages

- [x] `tools/build_texte.py`: builds `i18n/<lang>.json` from `WORDS`, `EXTRA`,
  the PHP `words()` dictionaries and `texte*.js`; a key that two owners fill
  differently is reported, and a namespace a file still provides is rebuilt from
  that file.
- [x] `word.*`, `extra.*`, the PHP module namespaces and the section titles come
  from the catalogue: `build_katalogseiten` reads `word.*`/`extra.*`, the eleven
  PHP vocabularies call `Texte::gruppe()`, the Twig templates ask `t(…)`.
- [x] The browser payload is generated: `web/texte-i18n.js` replaces the ten
  `texte*.js` files and is loaded by the shell of both page families. `QUELLEN`
  in `tools/build_texte.py` is empty — every namespace now lives in `i18n/`.
- [x] The menu has one wording: `Shell::menuData()` and `build_katalogseiten`
  read `app.menue_*`/`app.d_*` like `menue.js`; the 92 duplicate
  `word./extra.` menu keys are gone.
- [ ] `phpdata/labels.json` still carries `WORDS`/`EXTRA` for Twig's `$w`. Once
  that namespace lives in the catalogue, `Catalogue::words()` reads the same
  file as `Texte`.
- [ ] Filter: every list passes only its exceptions; the map finder takes the
  theme names from the data instead of writing them again. Done on 05.12.2026
  for server lists, quest/deed filter, map finder, item search, crafting,
  rewards, sets, the vendor barter list and the related lists.
- [x] Twig reads `t('…')`: 137 `w.<key>` in the templates were replaced by
  `t('word.<key>')` or `t('section.<key>')`. `$w` remains only for PHP that
  builds strings.
- [ ] Menu from one source: `Shell::menuData()` builds the client menu's data as
  well; `tests/test_menue_entitaeten.js` then compares wording only.
- [ ] Start page and chat guides: three files per page become one template with
  keys when they are next touched.
- [ ] Namespaced keys where wording differs (`filter.reset` next to
  `vendor.reset`); the shared-name count in the test is lowered with each merge.
- [x] The filter vocabulary is one table (`i18n/*.json`, `filter.*`), generated
  as `web/filter-texte.js` and answered by `filter-ui.js`. The item, crafting,
  reward, set, barter and related-list filters no longer keep a copy of the
  control words.
- [ ] `tests/test_i18n.js` reads `web/texte*.js` by pattern instead of a hand
  kept list (it misses `texte-abenteuer.js`, `texte-ratgeber.js` and
  `texte-vergleich.js` today).

## End to end: extractors, update, generation, delivery

- [x] One-language rule for the words: the catalogue and the PHP/JS readers use
  the same three codes; a licence to add a fourth is not given yet.
- [ ] One language list for the generators: `build_katalogseiten.LANGS`,
  `Catalogue::LANGS` and the tools' `SPRACHEN` are the same three values; no
  builder defaults to German when the language is absent.
- [ ] Move the generators' own wording into the catalogue (today 31 files with
  182 language entries). Start with what a player sees: `tools/seo.py` titles and
  descriptions, `tools/vorkommen_viewmodel.py` tier and profession words,
  `tools/rezeptkategorien.py` bucket names, `tools/titelarten.py`.
- [ ] `tools/update_data.py` reports after staging which labels a language is
  missing, next to `diff.json`; a missing client label stays a finding, never a
  filled-in German word.
- [ ] `tools/build_release.py::pruefen()` refuses a release in which a language
  artefact exists for one language only (the inventory lists the artefacts).
- [ ] The per-language data files carry a test each (`test_reisedaten`,
  `test_vorkommen_seiten`, `test_sets_client`, …) and the inventory counts them:
  a new generator adds its file to `DATA_ARTEFACTS` in
  `tools/sprachinventur.py` in the same change.
- [ ] Document in the generator's own docstring which text comes from the client
  and which from the catalogue, so the next extractor does not invent a heading.

## Open after this round

- [ ] Start page and chat guides are still three templates each.
- [ ] `web/start*.html` and `php/templates/app/start-*.twig` remain two copies
  of the same page.
- [ ] Faction and landmark detail pages build their relation list themselves
  (see `docs/todos/entitaetenvertrag-abgleich.md`); the contract calls for the
  shared filter.

## Later, not now

- [ ] An additional interface locale (for example `/es/`) with the English
  catalogue behind it: language list in `Sprache::ERLAUBT`, `Catalogue::LANGS`,
  `web/sprache.js`, a fourth JSON file. The catalogue pages then carry English
  names with a translated interface; titles, `hreflang` and sitemaps must say so
  honestly rather than pretend the catalogue is translated.

## Checks after every stage

```bash
python3 tools/sprachinventur.py
python3 -m unittest tests.test_sprachinventur
node tests/test_i18n.js
node tests/test_menue_entitaeten.js
```

Plus the browser: one entity page, one list with the filter (desktop and phone),
an empty result, the map finder, and one page without JavaScript — each in DE, EN
and FR.
