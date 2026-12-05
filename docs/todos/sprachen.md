# Language: wording in one place

## Current state

DE, EN and FR only. The inventory ([`../fachbereiche/sprache.md`](../fachbereiche/sprache.md))
and its checks are in place; nothing is merged yet.

- [x] Inventory (05.12.2026): six layers counted, the four routes a filter label
  takes, and the failure modes written down.
- [x] Filter vocabulary (05.12.2026): `web/filter-texte.js` is the one place for
  the component's 15 control words in DE/EN/FR; `filter-ui.js` falls back to it,
  and `filter-server.js` (positional array), `aufgaben-filter.js` and
  `karten-aufgabenfilter.js` lost their copies.
- [x] `tools/sprachinventur.py` prints the counts; `tests/test_sprachinventur.py`
  pins parity, missing keys, the filter table, the language template triples,
  the data artefacts per language and the number of key names shared between
  layers (213 as of 05.12.2026, may only go down).
- [ ] `web/epik.js` asks for `keine_treffer`, which no dictionary holds; the epic
  list's empty state shows the key. Pinned as a known gap in the test.
- [ ] `web/sets-filter.js` (and other filter modules) fall back to a German
  sentence when a key is missing instead of failing.
- [ ] Static start pages and PHP start templates are the same page twice; the
  news paragraph had drifted and was aligned on 05.12.2026. One copy should go.
- [ ] Positional arrays hide their key order (`Items.php` header row). They move
  into the catalogue like every other text.

## Cleanup, in stages

- [ ] `tools/build_texte.py`: build `i18n/<lang>.json` from `WORDS`, `EXTRA`,
  the PHP `words()` dictionaries and `texte*.js`; report duplicates and
  conflicting meanings for a decision list instead of merging them silently.
- [ ] Generate `phpdata/labels.json` and the browser payload from those files,
  so one key exists once and both sides read the same source.
- [ ] Filter: every list passes `config.labels` from the catalogue; the map
  finder takes the theme names from the data instead of writing them again.
  The component's own 15 control words are unified since 05.12.2026; still open
  are the item, crafting, reward and set filters, which keep their own text for
  `reset`, `count` and `loading` — they keep only what really differs, the rest
  comes from the shared table.
- [ ] Twig to `t('…')`: entity templates (already `$w`-based) first, then the
  components, then the app pages. `$w['key']` stays valid until each page is
  moved.
- [ ] Menu from one source: `Shell::menuData()` builds the client menu's data as
  well; `tests/test_menue_entitaeten.js` then compares wording only.
- [ ] Start page and chat guides: three files per page become one template with
  keys when they are next touched.
- [ ] Namespaced keys where wording differs (`filter.reset` next to
  `vendor.reset`); the shared-name count in the test is lowered with each merge.
- [ ] The filter vocabulary is one file (`web/filter-texte.js`, 15 words in
  DE/EN/FR): `filter-ui.js` falls back to it, `filter-server.js`,
  `aufgaben-filter.js` and `karten-aufgabenfilter.js` no longer keep a copy.
  Next: the item, crafting, reward and set filters hand over the same words, and
  the table moves into `i18n/<lang>.json`.
- [ ] `tests/test_i18n.js` reads `web/texte*.js` by pattern instead of a hand
  kept list (it misses `texte-abenteuer.js`, `texte-ratgeber.js` and
  `texte-vergleich.js` today).

## End to end: extractors, update, generation, delivery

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
