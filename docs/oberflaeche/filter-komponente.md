# Common filter component – local implementation status

## Scope

The common building blocks are implemented and checked with isolated synthetic
test pages. **Item search, sets and rewards are now bound locally in the
regular PHP templates, but not yet published.**
Quest givers, landmarks, factions, instances as well as the three crafting tabs
are likewise migrated locally to the component. No
publication has taken place. The detailed implementation plan lies under
`~/.opencode/plan/lotro-filter-navigation-handwerk-2026-11-12.md`.

- `web/filterzustand.js`: pure state normalisation, actions, chips and
  adapter-based URL codecs; directly testable with Node.
- `web/filteradapter.js`: declarative query codecs, client adapter with
  deduplication/pagination and server adapter with validated HTML model.
- `web/filtergedaechtnis.js`: compatible read/write/clear API; new entries
  use `{v:2,q:...}`, `readState` recognises legacy and unknown versions.
- `web/filter-ui.js` and `.css`: one mounted UI per list root, desktop sidebar,
  native mobile dialog, focus management, chips, range validation, history and
  request abort. UI texts come from the configuration.

## Adapter contract

`MQL_FILTER_UI.mount(root, {config, adapter, characterContext})` delivers
`ready`, `dispatch`, `getState`, `setCharacterContext` and asynchronous `destroy`.
The root needs an element with `data-filter-results`. Initial GET markup
can be marked with `data-filter-fallback` and is hidden only in extended
mode. The component is not to be mounted within a competing
form controller. Detach old page listeners when migrating.

`adapter.load(state, {signal, characterContext})` delivers
`{state,total,facets,pagination,capabilities,payload}`.
`adapter.renderResults(result,target)` renders exclusively the results.
Domain filter predicates, sorting and facets remain in the data adapter.
The public server adapter serialises only the configured URL codec,
never the character context.

Sorting by column (22.11.2026): the state carries `sort` and `sortDir`
(`asc`/`desc`). A list that sorts through its table head passes
`sort.keys` and an empty `sort.options` (no select), sets `aria-sort` in its
own head and leaves the click to the shell, which dispatches `sortToggle`.
A list that keeps its select still sends only the key; the direction stays
`asc`.

Page-specific options (class profile, 22.11.2026):

- `MQL_ITEM_FILTER_SETUP(data, {ids, area, levelGroups, defaultSort,
  descendingSort, countLabel, emptyLabel})`; `levelGroups:false` removes the item
  and minimum level ranges together with their URL fields; an explicit empty
  `ids` list renders the empty state instead of the whole index.
- `MQL_TASK_FILTER_SETUP(rows, kind, {level, defaultSort, descendingSort,
  countLabel, emptyLabel})`; `level:false` removes the level range and its
  fields.

The wording and the level behaviour are in
[Class profile](klassenprofil.md).

Tree groups may set `exclusivePaths` (a branch replaces its ancestors and
descendants) or `exclusiveRoot` (a branch in another top-level key replaces the
previous category); the item search uses `exclusiveRoot:'kat'`.

Server response: exactly one root with `data-filter-area="<bereich>"` and
`data-filter-schema="1"`, in it a JSON script
`type="application/json" data-filter-model` and exactly one
`data-filter-results` fragment. Serialise JSON HTML-safe in PHP with JSON_HEX_TAG,
JSON_HEX_AMP, JSON_HEX_APOS and JSON_HEX_QUOT. The existing
GET endpoint must remain fully operable without JavaScript.
Pagination links of extended mode receive `data-filter-page="2"` etc.
A complete executable example is delivered by the isolated test fixtures.

### The server model (23.11.2026)

`php/src/FilterModel.php` writes one JSON with `definition`, `state`, `facets`,
`total` and `pagination`. The definition carries the area, the group order with
labels and options, the sort keys and first directions, the columns and the
paging mode; the rest describes this response. `filter-server.js` builds its
config from the definition and hands the response to the shared adapter, so
nothing is scraped from the markup any more.

All server lists use the model since 23.11.2026 (eight today): titles, factions,
landmarks, vendors, instances and quest givers. The result is a real table
whose head is a link without JavaScript (`?sort=-name` or `?sort=stufe`, PHP
sorts) and a button-like sort target with JavaScript. A changed question
resets page-based lists to page 1. Personal columns such as the faction
reputation appear only when the import carries the data; the server writes the
hidden head and cell, the browser fills and shows them. A grouped tree level
without its own value (the landmark area groups) is a `heading` node: it is
not selectable and appears with its children. The older form/markup scan stays
in `filter-server.js` for lists without a model.

### Progressive loading (09.12.2026)

Server lists opt in with `pagination.auto` in their definition. The client then
appends the next block on the sentinel through the same request and the same
state (`page + 1`); no fragment endpoint and no second data path. Without the
flag a `kind:page` list keeps its server pager, so bosses and instances are
unchanged.

Rules the shell owns:

- A filter, search or sort change replaces the list and starts at page 1; only
  an unchanged question appends.
- A changed total or sort between two pages replaces the list instead of
  appending; a page out of sequence never appends.
- Appended rows are imported from the response `tbody`; an already present
  link is not appended twice.
- The total stays the server total. The address stays on the page where
  loading started; the history entry carries the loaded depth and the scroll
  position. Returning from a detail page rebuilds at most six appended server
  blocks (seven client blocks) and then restores the scroll position, also
  without bfcache; a direct `?page=N` still answers with that page. The
  remembered filter state stores the question and starts again at page 1.
- The focusable **Weitere anzeigen** button stays visible while more rows
  exist, also where the observer is active. After five automatic blocks it is
  the only way on; one click re-arms five more. A direct `?page=N` answers with
  that page.
- A visually hidden polite live region names each appended block once; the end
  of the list is stated once with the button gone.
- A failed append keeps the shown rows, shows the existing error row and
  retries the same page; an in-flight request is aborted when the question
  changes.
- After an explicit click focus moves to the first appended row; appended rows
  fire `mql:filterchange`, so suitability and the faction reputation column are
  decorated again. The server pager stays in the source and is hidden only
  after mounting.

`web/katalogseiten.js` does the same for the plain alphabetical indexes
(200 rows per server page, three automatic blocks, address unchanged). The deed
index page 1 keeps the client filter; its server list is now visible without
JavaScript and hidden only when the filter mounts.

Checked by `tests/browser_nachladen.js` (DE/EN/FR, desktop and 390 px, direct
page address, error/retry, end state, sets, vendor sources, plain indexes and
the no-JS deed index) and `tests/test_listen_nachladen.py`.

### Wording of the component (05.12.2026)

`filter-ui.js` holds no text of its own beyond the fallback table it reads from
`web/filter-texte.js`: it asks the mounted list for a label, then the shared
table, and throws `Missing filter label` when both are silent. The 15 control
words (`search`, `filter`, `close`, `sort`, `reset`, `more`, `count`, `show`,
`loading`, `error`, `retry`, `fallback`, `invalidRange`, `min`, `max`) reach it
through four routes:

- server lists: `X::words()` → filter definition → `config.labels`
  (`filter-server.js`);
- browser lists: `labelKey` in `web/listen/*.js` → `MQL_T()` → `web/texte*.js`;
- the set list: `Sets::words()['klient']` → `data-set-texte` →
  `sets-filter.js`;
- the map finder: a dictionary of its own in `web/karten-aufgabenfilter.js`,
  which also writes the theme names a second time.

Since 05.12.2026 all of them may leave a control word out: `filter-texte.js`
answers it. A list keeps only what it really says differently — its count, its
search placeholder, a narrower reset word. The same text must not be copied into
a second script. The table moves into `i18n/<lang>.json` when that catalogue
exists; `tools/sprachinventur.py` and `tests/test_sprachinventur.py` count the
copies, and merging them is [open work](../todos/sprachen.md).

## Reproducible tests

### Entity contract

`docs/datenraum/lotro-datenraum-entitaeten.json` is the one source for the
shape of each entity: row fields, filter groups, permitted relations,
progress and the status of each list.

- `component`: the list uses the common filter component.
- `direct`: at most five entries, direct rendering.
- `open`: known gap with reason; `tests/test_relationen_audit.py` checks that
  it actually lies above the threshold in the real data.

The list row carries only identity and classification (symbol, name, profession/kind,
level or crafting knowledge) and itself leads to the detail. Ingredients, sources, values and
further data belong exclusively on the detail page;
`tests/test_entitaeten_vertrag.py` fixes that.

### Relational lists on detail pages

For every relational list on a detail page the same global threshold applies:

- **0 up to and including 5 entries:** direct list, without filter component.
- **From 6 entries:** common filter component with the same result rendering
  as on the associated standard list; on detail pages it uses the full
  content width.
- The search row uses this full width. The search field grows flexibly, without
  a minimum width, so that the search button does not run off screen. The
  result bar may wrap individual controls; but it may neither
  exceed the filter container nor create a horizontal page overflow.
  On mobile devices wraps within the result bar are allowed.

The relation itself remains fixed context and cannot be removed by „Zurücksetzen“.
The threshold is defined in the PHP page model as
`FilterRegeln::MAX_DIREKTLISTE` and is taken over by the
relation renderer.

Local item search (no build/upload, binds only to loopback):

```bash
python3 tools/filter_vorschau.py --port 8924
```

Address: `http://127.0.0.1:8924/gegenstaende.html?lang=de` (also en/fr).
The preview replaces the old page controller with `gegenstaende-filter.js` exclusively on the local HTTP call.
Game categories, names and search data come from the existing item index,
not from fixtures.
Item links currently open the public detail page.

```bash
node tests/test_filterzustand.js
node tests/test_filteradapter.js
NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_filter_consistency.js
NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_item_filter_preview.js
```

The browser run starts and ends its own HTTP fixture server and
isolated Chromium contexts. It touches neither real character progress nor
hosting or preview processes of other sessions. Playwright is loaded from the
existing installation; no new npm build is needed.

Checked: DE/EN/FR × client/server × ten viewport widths
(360/390/430/768/900/901/1000/1001/1280/1440), checkbox OR, range validation,
chips, reset, reload, explicitly empty search address before memory, separate
area keys, dialog/focus trap/Escape/history, landscape orientation,
ten consecutive updates without double bindings, error responses,
invalid model/wrong area, competing requests, teardown/remount
and server-side search without JavaScript. Screenshots lie by default
under `~/.cache/llb-filter-browser-tests`, configurable via
`LLB_FILTER_ARTIFACTS`; no image artefacts in the repository.

## Remaining acceptance

- Expansion of the acceptance of the real references: complete filter combinations,
  same-member predicate, pagination, origin of the level values and detail back paths.
- Personal availability rules together with import/backup integration.
- Real device check with iOS Safari, on-screen keyboard and safe area.
- Screen reader check, 200 % zoom and complete detail back paths/scroll restore.

Fixture acceptance is explicitly no acceptance of these not yet migrated
production pages and no proof of a physical iOS test.

### Re-check of the real local item search

Corrected after a user screenshot: search field and counter/sorting lie in
separate flexible rows; tree nodes show checkbox and expanding without
double label; empty child lists create no expander.
Result rows again contain symbol, rarity colour and metadata.
Counters are formatted language-appropriately. The new real index browser run checks
DE/EN/FR at 390/768/901/1280/1440 px, sorting field in the visible area,
missing horizontal overflow, row components and mobile selection.
Desktop and mobile screenshots were additionally checked visually.

### Binding content grid, implemented locally

`filter-ui.css` now defines instead of individual marker/margin corrections:

- 280/300 px filter column, 24 px column gutter and a common upper edge of
  filter groups and result list. Result bar/chips/errors lie on the
  result column, search still on the full content width.
- Filter row: 16 px arrow, 16 px checkbox, flexible text, 7ch result number,
  each 8 px spacing. SVG arrows replace text characters/native markers.
  Group headings and flat options use the same axes.
- 16 px indent per sub-level, unchanged right number edge; group headings
  and single-line options are centred in their row. With wrapped
  labels checkbox and expand arrow remain on the **first text line**.
  Desktop at least 32 px, mobile at least 44 px row height. Maps
  12 px inside and between each other.
- Result row: 32 px symbol column, 12 px text spacing, identical edge for
  title/metadata and continuous dividing lines; pagination in the result container.

The real browser run additionally measures checkbox/text/number alignments between
category and rarity, arrow/checkbox centrelines, artificially multi-line
labels, result text axes and common container edges (tolerance 1 CSS px).
This grid meanwhile applies to all migrated pages documented below.

## Regular PHP references

`tests/browser_filter_php.js` checks item search and sets in DE/EN/FR,
390/901/1440 px, set selection/reload, dialog and no-JS search with real data.
The local test run is green; besides, 198 Python tests in the current state.
At that time the sets kept their server-side predicate and the GET forms. The
server adapter reads structured form fields plus `data-filter-total`,
instead of parsing counters from translated texts. On migrated roots
the old sets.js controller ends before binding listeners.

The current local PHP server on port 8927 uses an isolated
Composer autoloader under `~/.cache/llb-php/filter-vendor-r4d4wh8c` and data
under `~/.cache/llb-php/phpdata`; existing shared vendor files remained
unchanged. Local addresses: `/de/gegenstandssuche/` and `/de/set/`.

### The sets filter in the browser (22.11.2026)

The set list moved from the server adapter to the client adapter: the
suitability of a set depends on the imported character, which never leaves the
browser (`web/sets-filter.js`, data `web/sets-<sprache>.js` from
`tools/build_sets_client.py`). The same GET form stays as the answer without
JavaScript and for search engines; the root carries `data-set-browser` instead
of `data-filter-schema`, so `filter-server.js` and `sets.js` no longer mount
there. PHP keeps `eig` only for `noindex` and the canonical address and does not
judge it. Details: `docs/fachbereiche/sets.md`, `docs/oberflaeche/eignung.md`.

While preparing the next wave, Factions::query was corrected: the
method now receives the already loaded faction rows for the permitted
geography values. The faction page is meanwhile migrated as well (see below).

## Local rollout: server catalogues and crafting

The reference phase above is meanwhile extended: `filter-server.js` reads
the existing GET forms of sets, quest givers, landmarks, factions
and instances. Geography remains region → landscape; nested options
can refer to the domain-separate landscape group via `groupId`.
The crafting category tree uses the same mechanism for three levels
(bucket → base type → category, see below).
Thereby the previous AND/OR predicates remain in the PHP. Sorting,
number ranges, proof checkbox and pagination remain normal GET parameters.
On migrated lists neither sets.js nor auftraggeber.js runs as a second
filter controller. Quest giver details use their previous progress logic.

### Nested options and their own groups (22.11.2026)

`filter-ui.js` draws `option.children` as a branch for every kind; a child may
name another group via `groupId`, so each level stores its value in the group
that owns it (geography: region → landscape → area, crafting: bucket → base
type → category). `filterzustand` resolves a group's values through those nested
options as well, so validation and chips keep an area selection that lives
below its region. A `heading` node groups children without a value of its own
(the landmark area groups) and is not selectable. Two additions came with the
crafting tree:

- `chips()` uses `option.chipLabel` when present. A tree shows only the leaf
  qualifier („Gilde“) because the parent names the base type; the chip still
  names the full category („Leichte Rüstung (Gilde)“).
- A branch opens itself when it or a value below it is selected, so a fresh
  link shows where its selection sits. A branch the user opened or closed keeps
  that state; the auto-open only applies while no state is known for it.

`handwerk-filter.js` manages exactly one active filter instance for professions,
recipes and resources. Tabs and URL remain on switch/reload;
search texts are separate per tab. Profession/level/scope can be taken over.
Since 23.11.2026 the crafting page renders both lists through the shared table
(`web/listen/handwerk.js` for columns and sort keys); contextual recipe lists
on item pages keep the shared row. Old filter/tab listeners are not registered
on the migrated page.
The profession overview is a public catalogue without an import; with proven
profession data the scope can be limited to own professions.

Materials come from all mandatory/optional recipe ingredients and are
deduplicated by item ID. Uses keep all profession/level references;
profession and level must be met by the same use. Production links
come from result IDs of the recipes. Explicit resource occurrences are own
resource records with real map references, NOT linked to items by name.
Unknown item origin remains unknown. Geography filter hits
direct resource occurrences, no guessed processing chains.

Positive recipe knowledge from old imports remains visible and filterable.
A negative crafting knowledge filter is available only with explicit complete recipe proof;
this rebuild itself creates no such proof. Importer and
backup format were not silently converted for that.

New acceptance: `tests/browser_filter_rollout.js` checks 21 real language/page
or tab combinations: all five requested areas in DE/EN/FR,
desktop/mobile, selection/reset/reload, server back/forward, geography child selection,
server forms without JS as well as synthetic legacy recipe state without invented
negative states. Additional reference tests and 60 fixture viewport combinations
remain. Currently 198 Python and 13 Node test files green.

Screenshots of the real pages lie under `~/.cache/llb-filter-browser-tests/`.
No upload, no push and no physical iOS/screen reader test takes place.
The complete original crafting data pipeline/importer extension is
a separate expansion, not claimed as done by the filter integration.

## Re-check: empty groups and find areas

Empty option groups are hidden after facet evaluation. Selected
zero hits remain visible/removable. Opening states are held independently
of the DOM so that after the return of a hidden group not
all previously open groups are unintentionally closed.

Find areas in the material tab form region → landscape → named find spot.
Page.php delivers for that exclusively the already existing language-correct
game map hierarchy (ID, parent, tier, name) as safe JSON. Grouping
happens via the map ID and parent chain proven in the resource index; a missing
assignment is explicitly named instead of guessed. Region/landscape/find spot
remain separate filter groups with a common nested UI.

Recipe categories are in the checked `CraftingUICategory.xml` a flat enum
with code/name, without parent field. The existing recipe export carries per recipe
exactly one such category and one profession. Do not output an overarching
category hierarchy as game data. The profession filter already narrows the offered
categories via facets.

`tests/browser_filter_refinements.js` checks DE/EN/FR: vanished empty
armour type for weapon sets, kept active zero selection, nested
find areas, landscape selection, reload and mobile view.

### A group that loads its payload on request (08.12.2026)

The item search's value payload (`gegenstand-filterwerte.js`, 5,8 MB raw,
~1,1 MB gzip) was the largest script of the site and loaded on every visit,
although the **Werte** group starts folded. A group may now carry
`lazyLoad` and `lazyLabel`: `filter-ui.js` renders one button inside the group
instead of options and calls the function only when a player presses it. A
group with `lazyLoad` is not hidden for having no options.

`web/gegenstaende-filter.js` fills the group in place after the file arrives:
it sets `statData`/`statKeys`, fills the options of **Werte** and **Weitere
Werte**, removes `lazyLoad` and calls the mounted controller's `reload()`. The
panel (and the phone dialog) therefore stays open; the filter is not rebuilt.
An address or a remembered state that already selects a value loads the file
before the first paint, otherwise the selection would be dropped:
`MQL_LADE_FILTERWERTE()` in `web/sprache.js` loads once and is shared.

Measured on `/de/gegenstandssuche/`: 16.039 KB → 10.257 KB and one request
fewer at 1280 and 390 px; the group answers 13 common and 21 further values,
and `?werte=AGILITY` narrows 80.758 to 15.509 items. `tests/messung_assets.js`
holds the new ceiling.

## Planned: progressive loading of the server lists

The paginated catalogue lists still show a page pager. Their move to automatic
loading of the next page – the server filter model, the sets client and the
vendor/barter source groups, and the plain alphabetical indexes – is planned
in [`../todos/listen-nachladen.md`](../todos/listen-nachladen.md). No code is
part of that step yet.
