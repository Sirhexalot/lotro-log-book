# "Beliebt im Logbuch": the four short lists on the start page

The landing page names the five most-opened items, landscapes, quests and deeds
since the count began, between *Neu im Logbuch* and *Mehr Möglichkeiten*. It is
a page-view ranking, so it shows names and links only — no numbers, no
"visitors".

Code: `php/src/Beliebt.php` (the block), `Aufrufe::spitzeGesamt()` (the read),
`Page::beliebt()` (wiring), `php/templates/app/start*.twig` (markup and words),
`web/start.css` (`.beliebt*`).

## What is counted

`llb_aufrufe` holds one row per month, kind and entity; a view is written after
the response, once per entity page, independent of the language. The block sums
**all months** — the running total since 24.11.2026, not the current month and
not the export of a single day. Reloads count again, and the counter cannot tell
people apart; it is not a visitor statistic.

Automatic requests are filtered by user agent rules (`jaybizzle/crawler-detect`,
prefetch/prerender headers). That filter is a heuristic: near-total coverage of
the catalogue within days looks like a crawler or an address run and does not
prove popularity. The lists therefore read as "most opened pages", never as
"most popular with players".

## Two caches keep the landing page cheap

`phptmp/llb-beliebt.json`, written through a temporary file:

- `ids` — the ordered keys per kind, refreshed from the database at most every
  six hours (107 ms for the full rollup on the live table);
- `texte` — names and addresses per language, so a page view reads one small
  file instead of catalogue shards (an item page model shard is ~20 MB).

A failed database read keeps the previous list; a corrupt cache or an unknown
`schema` is ignored. Fewer than three filled groups hide the whole block.

## Landscapes are no sub-areas

`art = area` covers every area page, landscapes and sub-areas alike. The block
takes the landscape set from `web/gebiete-<sprache>.js` — the same generated
navigation the map uses — so Bree-land appears and Rivendell (a sub-area of the
Trollshaws) does not. Without that file the landscape group stays empty instead
of listing sub-areas as landscapes.

## Checks

- `tests/test_beliebt.py` — cache shapes, expired id skipped and topped up,
  stale list survives a dead database, no landscape group without the map
  navigation, no counts in the cache.
- `tests/test_startseite.py` — position between news and extras, guarded block,
  rank boxes without numbers, words in all three languages, styles.
- `tests/browser_beliebt.js` — live and preview: four groups, five names each,
  links to real detail pages, no horizontal overflow at 390 px.

## Release note

A release that touches the start templates needs the Twig cache gone: with
`LLB_PRODUCTION=1` an old compiled template keeps rendering. `tools/cache_leeren.py`
can lose the race against PHP recreating files, so the cache directory is
renamed instead (`phptmp/twig` → `phptmp/twig.<stamp>`). A stale compiled
template without the new `start` keys breaks the page under `strict_variables`.
