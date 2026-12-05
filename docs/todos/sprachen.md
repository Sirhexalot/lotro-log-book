# Language: wording in one place

## Current state

DE, EN and FR only. The inventory ([`../fachbereiche/sprache.md`](../fachbereiche/sprache.md))
and its checks are in place; nothing is merged yet.

- [x] Inventory (05.12.2026): six layers counted, the four routes a filter label
  takes, and the failure modes written down.
- [x] `tools/sprachinventur.py` prints the counts; `tests/test_sprachinventur.py`
  pins parity, missing keys, the language template triples and the number of key
  names shared between layers (213 as of 05.12.2026, may only go down).
- [ ] `web/epik.js` asks for `keine_treffer`, which no dictionary holds; the epic
  list's empty state shows the key. Pinned as a known gap in the test.
- [ ] `web/sets-filter.js` (and other filter modules) fall back to a German
  sentence when a key is missing instead of failing.
- [ ] Static start pages and PHP start templates are the same page twice; the
  news paragraph had drifted and was aligned on 05.12.2026. One copy should go.
- [ ] Positional arrays hide their key order (`Items.php` header row,
  `filter-server.js`). They move into the catalogue like every other text.

## Cleanup, in stages

- [ ] `tools/build_texte.py`: build `i18n/<lang>.json` from `WORDS`, `EXTRA`,
  the PHP `words()` dictionaries and `texte*.js`; report duplicates and
  conflicting meanings for a decision list instead of merging them silently.
- [ ] Generate `phpdata/labels.json` and the browser payload from those files,
  so one key exists once and both sides read the same source.
- [ ] Filter first: every list passes `config.labels` from the catalogue;
  `filter-server.js` (positional array), `aufgaben-filter.js` and
  `karten-aufgabenfilter.js` lose their own dictionaries; the map finder takes
  the theme names from the data instead of writing them again.
- [ ] Twig to `t('…')`: entity templates (already `$w`-based) first, then the
  components, then the app pages. `$w['key']` stays valid until each page is
  moved.
- [ ] Menu from one source: `Shell::menuData()` builds the client menu's data as
  well; `tests/test_menue_entitaeten.js` then compares wording only.
- [ ] Start page and chat guides: three files per page become one template with
  keys when they are next touched.
- [ ] Namespaced keys where wording differs (`filter.reset` next to
  `vendor.reset`); the shared-name count in the test is lowered with each merge.
- [ ] `tests/test_i18n.js` reads `web/texte*.js` by pattern instead of a hand
  kept list (it misses `texte-abenteuer.js`, `texte-ratgeber.js` and
  `texte-vergleich.js` today).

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
