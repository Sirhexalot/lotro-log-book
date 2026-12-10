# Progressive loading for the paginated catalogue lists

Status: implemented on branch `feature/catalogue-infinite-scroll`; not
released. The shared server append, the eight server lists, sets, the vendor
and barter source groups, the plain alphabetical indexes and the deed no-JS
fix are in the working tree, with `tests/test_listen_nachladen.py` and
`tests/browser_nachladen.js`. Nothing is uploaded; a release stays with its
own session after the live gate.

## Goal

Every public catalogue list that today splits its results into pages gets the
same behaviour: the next block loads automatically while scrolling, without
visible page numbers in normal use. Direct `?page=` addresses, server-rendered
links for crawlers and the no-JS and error fallbacks stay intact. Filter,
search, sorting, counters, the return to the scroll position, focus, keyboard
and screen reader use, the end of a list, mobile layouts and competing requests
are part of the work order, not an afterthought.

The existing request is reused: these lists have no fragment endpoint. The
server returns the full page (5.6–11.6 KB gzip per page) and the client already
reads its filter model and result container. A new data path is not part of the
first stage.

## Current baseline

At the time of writing, the released baseline is `origin/main` at `db73944`
(NPC identity, milestones, camp sites, mount list). The release was verified with 391,041 of 391,041
addresses; the FTPS upload and the live gate run in their own release session.
This work order does not change, rebuild or upload that release.

Counts below are measured against the prepared 09.12 data. Treat them as
indicators: the page itself is authoritative, and the live data can differ
(for example the mount list has 10 pages live and 12 in the prepared data).

## Inventory of public catalogue lists

### A. Server-side filter model with a real page split (8)

The shared `FilterModel` renders a definition, facets, total and pagination and
links the server page as a normal GET address. All lists use 30 rows per page.

| List | Path (DE) | Rows | Pages | Note |
|---|---|---:|---:|---|
| Barter goods | `/de/tausch/` | 3,450 | 115 | largest list |
| Quest givers | `/de/auftraggeber/` | 5,114 | 171 | level column only when recorded |
| Landmarks | `/de/landmarke/` | 2,809 | 94 | three filter groups |
| Titles | `/de/titel/` | 3,101 | 104 | name is the only column |
| Vendors | `/de/haendler/` | 2,293 | 77 | stock level column |
| Mounts | `/de/reittier/` | 335 | 12 | 10 pages live |
| Factions | `/de/fraktion/` | 114 | 4 | reputation column filled in the browser |
| Resources | `/de/vorkommen/` | 158 | 6 | three filter groups |

### B. Page contract, but one page today (2)

`Bosses.php` and `Instances.php` use `PAGE_SIZE = 200` and therefore do not
split at the current size: bosses 52 rows, instances 167 rows, no pager. They
would only paginate above 200. Not part of the first rollout; revisiting them
means deciding whether they follow the 30-row rhythm at all.

### C. Client-side pager with visible page numbers (3 surfaces)

| Surface | Where | Rows / pages | Mechanism |
|---|---|---:|---|
| Sets | `/de/set/` | 2,218 / 74 | `sets-filter.js` over `sets-<lang>.js` (1.18 MB raw, 116 KB gzip), page kind, 30 |
| Vendor sources | item and recipe pages, `[data-vendor-filter-group]` | from 6 entries, 30 per page | `vendorSetup` in `web/entitaeten-listen.js` |
| Barter sources | item and recipe pages, `[data-barter-filter-group]` | from 6 entries, 30 per page | same adapter, `barterOnly` |

### D. Plain server-rendered index pages (200 rows per page)

These use `entity/list.twig` and only previous/next links. They have no filter
JavaScript, except the deed index on page 1.

| Page | Path (DE) | Pages | Note |
|---|---|---:|---|
| Quests | `/de/aufgabe/` | 76 | linked from the quest finder as the quest list |
| Deeds | `/de/tat/` | 28 | page 1 mounts the client filter over all deeds; pages 2+ are the plain list |
| Recipes | `/de/rezept/` | 40 | linked from the crafting page |
| Areas | `/de/gebiet/` | 2 | 220 areas |
| Regions | `/de/region/` | 1 | 6 rows, no pager |
| Virtues | `/de/tugend/` | 1 | 20 rows, no pager |

All `seite/N` addresses are public, answer 200 and are listed in the sitemaps
(for example 75 quest pages, 27 deed pages and 39 recipe pages per language).
`/de/gegenstand/` and `/de/beruf/` are 301 redirects, not lists. The hubs
`/de/katalog/` and `/de/handwerk/` carry sections and links, not rows.

### E. Already loading progressively (`kind=limit`)

No work is needed here; these lists are the reference for the shared behaviour:

- Item search `/de/gegenstandssuche/` (50, with a no-JS 200-per-page browse
  including numbered jump pages).
- Crafting `/de/handwerk/` recipes and raw materials (50).
- Quest finder `/de/finden/` and deed finder `/de/finden/taten/` (50 each).
- Rewards `/de/belohnungen/` (50).
- Deed index page 1 `/de/tat/` (50, client side).
- Class profile `/de/klassen/` quests, deeds and items (50).
- Detail pages: task and deed sources (50), chest and instance sources (30),
  instance loot (50), vendor stock (50), related quest/deed/item/recipe lists
  (50).
- Map list `/de/karte/` and `/de/karte/taten/` (200-row steps over area
  shards, own model in `app.js`).

### F. No page split, not part of this work order

- Search `/de/suche/`: ten hits per group, expanded to at most 300; this is a
  reachability cap, not pagination.
- Reputation `/de/ruf/`, adventure `/de/abenteuer/`, travel `/de/reise/`, the
  start page and the character pages: no paginated catalogue list.
- Hubs and redirects named above.

## Technical concept

### Server-side filter model

A list opts in through a new `pagination.auto` flag in its definition
(`Mounts`, `Titles`, `Givers`, `Vendors`, later `Barter`, `Factions`,
`Vorkommen`, `Landmarks`). Without the flag nothing changes, so the six other
`FilterModel` consumers keep their current behaviour until they are migrated
deliberately.

`web/filter-ui.js` observes the end of the result list and asks for the next
page through the existing state (`page + 1`). `web/filteradapter.js` appends the
rows of the response fragment to the current table instead of replacing it and
keeps the next-page state from the response. The address stays on the page
where loading started; the loaded depth and the scroll position live in the
history entry (`replaceState`), so returning from a detail page rebuilds them
within a request limit. An explicit page click keeps `pushState`. A direct
`?page=N` still answers with that server page.

Rules for the shared component:

- A filter, search or sort change replaces the list and starts at page 1; only
  an unchanged state may append.
- The counter remains the server total and does not change while appending.
- A focusable "load more" control stays available for keyboard and screen
  reader users even while the sentinel loads automatically; a polite live
  region names the appended rows once, and the end of the list is stated once.
- A failed append keeps the rows already shown, offers retry and only advances
  the page after a successful response. An in-flight request is aborted when
  the question changes; duplicate pages are rejected.
- A changed total or sort between two pages replaces the list instead of
  appending.
- Appended rows run the same browser decoration as the first page; the faction
  reputation column depends on this.

The server recomputes all facets for every page request. That cost, not the
payload, decides the budget (measured 0.1–0.45 s per page, 5.6–11.6 KB gzip).
The largest lists are barter (115 pages), quest givers (171), titles (104) and
landmarks (94); an automatic budget or a later larger block is an open
decision.

### Client-side pager

`Sets` and the vendor and barter source groups on item and recipe pages switch
from `kind:page` to `kind:limit` (30). The shared component already knows the
sentinel and the append for that kind, so these lists become immediate and need
no request. A `?page=N` address on sets maps to the first `N × 30` rows; the
GET form remains the no-JS page. The visible pager is removed in normal use.

### Plain server-rendered index pages

A small dedicated controller for `.katalog-seiten` appends the next server page
of the alphabetical indexes. It parses the existing list, keeps the page links
in the source for crawlers, hides them only after mounting and leaves the no-JS
page untouched. The deed index needs its own case: page 1 mounts the client
filter, pages 2+ are the plain list. The current no-JS gap on deed page 1 (the
server list is `hidden`, the filter container stays empty, so no row is
visible) is a separate defect and should be fixed with this stage.

The 200-row step is kept: these pages are prepared data, fast (about 0.08 s and
6–7 KB gzip) and not the primary browsing entry.

### Shared behaviour

The focusable control, live region, end state and error recovery live in the
shared filter component once. They also improve the lists that already load
progressively, where the observer currently hides the "more" button entirely.

## Edge cases

- Sets is client-side, not a server pager; the URL carries no page in normal use.
- Bosses and instances use 200 rows per page and have no pager today.
- The deed index mixes a client filter (page 1) with a plain server list
  (pages 2+) and is publicly indexed.
- The plain alphabetical indexes use 200 rows per page with previous/next only.
- The no-JS item search uses numbered jump pages (1, quarter, half, three
  quarters, last); it is a fallback and stays as it is.
- Appended faction rows need the browser reputation decoration; the row
  decorator currently listens to `mql:filter-rendered`/`mql:filterchange`.
- The global search caps an expanded group at 300 hits; that is no pagination.
- The map list uses 200-row steps over area shards and an own model.
- Live and prepared counts can differ; derive test numbers from the page.

## Staged rollout and effort

| Stage | Scope | Effort |
|---|---|---:|
| 1 | Server lists mounts, titles, quest givers, vendors | 2–3 days |
| 2 | Server lists barter, factions, resources, landmarks | +1–1.5 days |
| 3 | Sets and the vendor/barter source groups | 1–2 days |
| 4 | Plain indexes quests, deeds, recipes, areas; deed no-JS gap | about 2 days |
| 5 | Shared focus/live/end, decoration, tests, documentation | 1–2 days |

Total 6–9 days for all stages; 4–7 days without the plain SEO indexes. Each
stage is a separate reviewable commit series; the shared component lands before
the per-list flags.

## Acceptance per stage

Stage 1: 30 → 60 rows on the sentinel, exactly one request for `?page=2`, no
visible page number, unchanged total, no duplicate row, filter/search/sort
resets to page 1, failed append keeps the rows and retries, direct `?page=N`
answers 200, no-JS still shows 30 rows and the pager, mobile 390 px without
overflow, DE/EN/FR.

Stage 2: the same for the four larger lists, including the faction reputation
column on appended rows and the request budget at 94–171 pages.

Stage 3: sets 30 → 60 without a request; vendor and barter groups 30 → 60,
pager absent; `?page=N` still reaches the expected rows; no-JS unchanged.

Stage 4: quest index 200 → 400, pager hidden, sitemap links unchanged, deed
page 1 unchanged and usable without JavaScript, deed pages 2+ append.

Stage 5: keyboard and screen reader pass, 200 % zoom, end state once, error and
retry, no duplicate append under rapid scrolling, documentation updated.

## Decisions taken

1. **Reload and back on `?page=N`:** the address answers with exactly that
   server page; scrolling continues from it. There is no backfill of earlier
   pages. The address stays on the page where loading started, so scrolling does
   not fill the browser history and a reload keeps a clean list address. The
   history entry carries loaded depth and scroll position; a return from a
   detail page rebuilds at most six appended server blocks (four on the plain
   indexes, seven client blocks) and then scrolls to the saved position. The
   remembered filter state keeps the question only and starts again at page 1.
2. **Automatic budget:** five automatic blocks, then the focusable
   **Weitere anzeigen** button. One click re-arms five more. The 30-row server
   step stays; the plain indexes keep their 200-row step with three automatic
   blocks.
3. **Scope:** all three groups — the eight server lists, the client lists
   (sets and the vendor/barter source groups) and the plain alphabetical
   indexes. The deed index page 1 keeps its client filter and gets its no-JS
   fallback fixed.
4. **Bosses and instances** stay at 200 rows and keep no pager; they are not
   part of this work order.
5. **The global search's 300-hit cap** is unchanged and stays its own task;
   it is no pagination.
6. **The map list** stays as it is and is only documented as already
   progressive.

## Implemented surfaces

- Shared: `pagination.auto` in the server definition, append in
  `web/filter-ui.js` and `web/filteradapter.js`, the focusable button, polite
  announcements, the end state, abort/dedupe/retry and the decoration event.
- Server lists: mounts, titles, quest givers, vendors, barter, factions,
  resources, landmarks.
- Client lists: sets switch to `kind:limit`; `?page=N` opens the first
  `N × 30` rows and leaves the address alone. The vendor and barter source
  groups on item and recipe pages do the same. `web/sets-filter.js` is now
  trackable (the `sets-*.js` ignore pattern had hidden the hand-written file).
- Plain indexes: quests, deeds (pages 2+), recipes and areas append their
  next 200-row server page; the nav links stay in the source (`rel="prev"`/
  `rel="next"`), the address does not change, and the deed index page 1 shows
  its server list again without JavaScript.

## Release separation

Nothing here is uploaded. The work starts on its own branch and worktree after
the running NPC/map release has passed its live gate; the release session owns
the live check and the upload. The title builder change and the data worktree
are separate packages and do not belong to this branch.

## References

- `docs/oberflaeche/filter-komponente.md` – the shared component and its
  acceptance.
- `docs/oberflaeche/filter-inventur.md` – filter groups per list.
- `docs/oberflaeche/entitaeten-listen.md` – result rows and relation lists.
- `AGENTS.md` – release records and the current data state.
- `php/src/FilterModel.php`, `web/filter-server.js`, `web/filter-ui.js`,
  `web/filteradapter.js`, `web/sets-filter.js` – the code involved.

## Verification (09.12.2026, isolated preview)

The preview ran on `127.0.0.1:8819` with the prepared data of
`~/.cache/llb-php/phpdata-20261209` (the page models carry `part_of`); the
shared preview on 8817 stayed untouched.

- `node tests/browser_filter_alle.js` – every surface in its table passed,
  including the quest-giver detail pages that the older prepared data answered
  with 500.
- `node tests/browser_related_lists.js` – all relation lists in DE/EN/FR at
  1280 and 390 px passed.
- `node tests/browser_nachladen.js` – eight server lists (first and second
  block, one page request, unchanged total, no duplicate row, announcement,
  search reset), direct `?page=2` and continuation, error and retry, end state
  with focus and budget, sets, vendor sources, quest index, no-JS pages, the
  deed index and DE/EN/FR at 390 px: all passed.
- The same run covers back and scroll with bfcache disabled: two appends,
  open a row, back. Mounts restored 90 rows and the exact scroll position,
  sets 90 rows, the quest index 600 rows; the address stayed on the page the
  list started on (`?page=2` stayed `?page=2`). A run with bfcache active
  restored the same state without appending twice.
- `node tests/browser_filter_consistency.js` – synthetic DE/EN/FR client and
  server lists, 60 viewports, dialog/history and transport errors: passed.
- `python3 -m unittest tests.test_listen_nachladen tests.test_filter_model
  tests.test_filterbereiche tests.test_sets_client tests.test_sets_seite
  tests.test_seo` – passed.
- `node tests/test_filterzustand.js`, `test_filteradapter.js`,
  `test_filtergedaechtnis.js`, `test_sets_controls.js` – passed.

Not run: the full entity-address run and a release build. The worktree also
carries locally generated catalogue files that are not part of this work.
