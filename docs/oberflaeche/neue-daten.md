# What the website can do with the new catalogue data

## Purpose and data status

This concept identifies player-facing uses for the neutral LOTRO catalogue. It
proposes no implementation and does not change the entity contract. The
catalogue build this document is checked against is `2026-12-07` (39 files),
published at
[Sirhexalot/lotro-data-catalogue](https://github.com/Sirhexalot/lotro-data-catalogue).
The inventory below is that build's snapshot; a later build will differ. What
the site already does with it is listed under "Status" below.

The catalogue contains **2,182,536 edges in 18 kinds**:

| Edge kind | Count |
|---|---:|
| `dropped_in` | 1,601,101 |
| `requires_level` | 149,703 |
| `bartered_for` | 103,111 |
| `sold_by` | 91,818 |
| `same_as` | 62,447 (13,321 groups) |
| `located_in` | 33,407 |
| `requires_class` | 32,522 |
| `ingredient` | 29,038 |
| `reward` | 23,201 |
| `result` | 12,491 |
| `member_of` | 11,159 |
| `bestowed_by` | 10,498 |
| `prerequisite` | 7,979 |
| `requires` | 4,598 |
| `grants` | 3,450 |
| `follows` | 3,417 |
| `detects` | 2,430 |
| `part_of` | 166 |

Other relevant entity counts are 15,118 quests, 5,528 deeds, 152,196 items,
7,930 recipes, 2,293 vendors, 5,736 chests, 167 instances (including quest,
description and duration), 2,809 landmarks, 2,223 sets, 3,146 titles, 3,929
traits and 20 virtues. Of the items, 151,086 appear in at least one edge;
101,438 have an acquisition source (vendor, barter, chest, quest or deed
reward, recipe result) and 50,758 have none — most of them internal records
that are not published as pages. Of the titles, 2,539 have an evidenced source
through `grants`.

The site already has item detail pages with source, resource-occurrence,
crafting and barter sections; a set menu and pages; an instance finder; landmark
pages; and title and virtue reward coverage. The item detail model is prepared
in `tools/php_viewmodel.py` and rendered in `php/templates/entity/item.twig`.
Set pages use `tools/build_sets_client.py` and `php/templates/sets/`. Instance
catalogue data are already consumed by `tools/build_instanzen.py`, which writes
`daten/instanzen.json`; list and detail pages are in
`php/templates/instances/`. These are extensions of existing surfaces, not
proposals for pages that do not exist.

## Opportunity summary

| Building block | Data basis | Player benefit | Effort | Risk |
|---|---|---|:---:|---|
| Complete item provenance | `sold_by` 91,818; `bartered_for` 103,082; `dropped_in` 1,601,101; `reward` 23,201; `result` 12,482. 150,639/152,088 items have at least one source; 1,449 have none. | See evidenced ways to obtain an item in one place, without presenting missing evidence as proof of unavailability. | L | High: duplicate paths, edge direction/semantics, and apparent completeness |
| Item variants | `same_as` 60,364 edges / 12,396 groups | Find equivalent item forms without confusing them with sources or set membership. | M | Medium-high: group semantics and display-language coverage |
| Chest evidence on item pages | `dropped_in` 1,601,101; 5,736 chests; 42,566 items in at most five chests | See the one or few chests an item comes from, linked to the instance | S–M | Medium: threshold is a display rule, not a data claim |
| Reverse links | `grants` 3,450; `ingredient` 29,008; `result` 12,482 | Follow a title, virtue, recipe or chest reward back to the quests, recipes and containers that connect to it. | M | Medium-high: edge direction, missing target pages and grouping |
| Instance enrichment and clusters | 167 instances; `quest`, description and duration fields; `part_of` 166 | Understand an instance's associated quest and duration, and browse coherent instance groups. | M | Medium: assignment quality and hierarchy meaning |
| Class and level item filters | `requires_class` 32,504; `requires_level` 149,595 | Narrow items to a class and usable level range, including explicitly identified Monster Play classes. | M | High: requirement semantics, level versus item level, Monster Play |

Effort estimates cover catalogue adaptation, page models, indexing, user-facing
copy and verification across DE/EN/FR. They are relative estimates, not
implementation commitments.

## Status (08.12.2026)

All six building blocks are in the site. The table says where each one lives
and where the implementation deliberately differs from the proposal.

| Building block | State | Where | Deviation from the proposal |
|---|:---:|---|---|
| 1 Complete item provenance | done | Item page groups built in `tools/php_viewmodel.py`, rendered by `php/templates/entity/item.twig` and `_item_group.twig`; edges via `tools/item_source_edges.py` | The honest note for items without evidence is shown (`word.item_no_source`), not omitted |
| 2 Item variants | done | Display groups `item-variants-<lang>.json`, block `word.variants` in `item.twig` | Groups are per-language display names, not raw `same_as` groups; `same_as` stays an ER fact |
| 3 Chest evidence | done, narrower | `instance_chests` group in `_item_group.twig` | Only the 172 verified instance chests; no five-chest threshold rule, no chest page |
| 4 Reverse navigation | done | `title.twig` (sources by quests and deeds), `virtue.twig` (sources), `recipe.twig` (ingredients, results), item page "Hergestellt durch" | A target without a page keeps its name and gets no link |
| 5 Instance fields and clusters | done | `tools/build_instanzen.py`, `php/src/Instances.php` (duration fact and range filter), `php/templates/instances/detail.twig` (cluster, siblings) | `part_of` is not used as a second hierarchy; cluster and group come from the builder's own fields |
| 7 Missions, encounter facts, tasks, warbands, reputation bonuses | done, local | `build_daten.py`, `tools/build_instanzen.py`, `tools/build_fraktionen.py`, `tools/kampfgruppen.py`, `tools/php_viewmodel.py`, existing quest/deed/faction/instance templates | Facts stay on existing entity pages; no new entity list or URL; hidden/template records stay out |
| 6 Class and level filters | done, not yet published | Item search groups "Spielerklasse" (12) and "Monster-Play" (7), minimum-level range; payload from `tools/build_gegenstandssuche.py` | Monster Play sits in its own filter group beside the player classes |

The published site still lacks block 6; it arrives with the next upload. The
other five are live.

## 1. Complete item provenance

### What the player sees

The existing item page keeps the current source surfaces and adds catalogue
evidence to them. Possible German labels include **„Woher“**, **„Hergestellt
durch“**, **„Bei Händlern“**, **„Als Tauschware“** and **„In Truhen“**. Each row
links to the corresponding existing quest, recipe, vendor, barter list, chest
or instance page when that destination exists. An item without any source edge
must not be described as unobtainable: it can say **„Für diesen Gegenstand ist
hier keine Quelle aufgeführt.“** That is an honest statement about the
catalogue's evidence, not the game.

The 1,449 items without source edges should remain reachable in search and on
their item pages. Do not silently drop them or show a fabricated empty source
row.

### Data and technical connection

Build the source groups from `sold_by`, `bartered_for`, `dropped_in`, `reward`
and `result`, resolving their endpoints against the catalogue's entity files.
The existing item model already separates ordinary sources, barter sources,
crafting relations and source counts in `tools/php_viewmodel.py`; its panels
are rendered by `php/templates/entity/item.twig` and source rows by
`php/templates/entity/_item_group.twig`. Preserve those group distinctions
rather than flattening every edge into one list.

The proposed pipeline is catalogue adapter → compact, localized source index
or per-item source shard → item page model. The shard should contain only the
rows needed for a requested item page, not the full edge graph in each page
model. Build it once with the catalogue data; request-time graph scans are out
of scope. Use the existing page routes and link only where a target has a
published page.

**Effort: L. Risk: high.** Edge direction and duplicates must be normalized
without implying a stronger claim than the source provides. The `result` edge
can identify production relationships, while the site already distinguishes
recipes that produce an item from recipes that consume it. A missing edge is
not proof that no in-game source exists.

## 2. Variants from `same_as`

### What the player sees

The item page's existing **„Varianten“** block can list all evidenced
equivalents in a `same_as` group, using localized names and links where a page
exists. The current item template already renders `page.variants` as a
dedicated block (`php/templates/entity/item.twig`); this proposal is to
populate it from the neutral catalogue's complete relation groups, not to
invent a second variant presentation.

### Data and technical connection

`same_as` contains 60,364 edges grouped into 12,396 groups. The build should
normalize each group to stable item IDs, remove the current item from its own
display rows, deduplicate members, and resolve names from the localized item
catalogue. A compact per-item variant index or shard should feed the existing
`variants` field in `tools/php_viewmodel.py`; `php/templates/entity/item.twig`
already handles active item and link rendering.

**Effort: M. Risk: medium-high.** Confirm the catalogue's exact `same_as`
semantics before displaying every group as interchangeable. Variants must not
be presented as acquisition sources, set pieces or stat-equivalent gear.
Groups with missing localized names or no detail page need an explicit
fallback policy; do not make a broken link.

## 3. Chest evidence on item pages, specific drops only

### What the player sees

An item page adds a chest row only when the item's origin is specific: at most
five chests contain it. The row names the chest and its instance when
evidenced, in German for example **„In Truhen: Feste Morthil – Kiste der
Wächter"**, and links to the instance page. Items that lie in dozens of generic
world chests get no chest row; a list of 376 chests says nothing a player can
act on. There is no separate chest page.

### Numbers behind the threshold

| Items | Chests that contain them |
|---:|---|
| 15,554 | exactly one |
| 42,566 | at most five |
| 53,102 | at most twenty |
| 3,399 | more than one hundred (up to 376) |

The threshold of five keeps 42,566 items with an actionable answer and drops
the generic tail. The class-specific chances stay where they already live: in
the chest section of the instance page, which shows set pieces per class with
`tools/build_truhen.py`. The item row adds the reverse link, not a second
chance calculation.

### Data and technical connection

`dropped_in` (1,601,101 edges) joins the chest records of `containers.json` and
the instance of each chest from the map markers. Build a per-item chest list at
build time (item id -> chest ids, keeping only items with at most five),
resolve chest and instance names and routes there, and ship only those rows in
the item page model. No request-time scan of the 1.6 million edges, and no
all-chest contents in an item model.

**Effort: S–M. Risk: medium.** The threshold is a display decision, not a data
claim: the page states where the catalogue evidences the item, never that it
cannot drop elsewhere. Chests without a published instance keep their name
unlinked.

## 4. Reverse navigation for titles, virtues, recipes and chests

### What the player sees

Where evidence exists, a title page can show **„Verliehen durch“**, a virtue
page **„Quellen“**, and a recipe page **„Verwendet in“** or **„Erzeugt durch“**,
with rows leading to quests, deeds, recipes or chests as appropriate. A chest
page can link to its contents and instance. These are navigational links, not
claims that an entry is currently available to a particular character.

### Data and technical connection

Build reverse lookups for `grants`, `ingredient` and `result`. The site already
has title and virtue entity models and pages (`tools/php_viewmodel.py`,
`php/templates/entity/title.twig`, `php/templates/entity/virtue.twig`), and
recipe models/pages (`tools/php_viewmodel.py`, `php/templates/entity/recipe.twig`).
The existing recipe page already exposes ingredients, results and sources;
the proposal is to complete reverse links from catalogue edges and connect
them to the same page relationships.

The `grants` edge accounts for an evidenced source for 2,539 of 3,146 titles;
the remaining titles should not receive a guessed source. Produce reverse
indexes as build artifacts and expose only the compact IDs needed by each
detail page. Resolve localized row names and published routes at page-model
build time. For large relation sets, use the site's existing relation-list
threshold and filter behavior rather than embedding an unbounded list; rules
are in `docs/oberflaeche/entitaeten-listen.md`.

**Effort: M. Risk: medium-high.** Verify edge orientation for each relation and
whether a relation means authored award, recipe output, or ingredient use.
Some targets may not have a public page. Do not create links to non-existent
routes or imply that a title with no `grants` edge has no source in the game.

## 5. Instance fields and cluster overviews

### What the player sees

Instance detail pages can show the catalogue's associated quest, description
and duration, using the existing fact and description surfaces. German examples
include **„Dauer: 30 Minuten“** and **„Zugehörige Aufgabe“**. A cluster
overview can group the existing finder entries under their evidenced cluster
and provide a count and links, without replacing the searchable instance
finder.

### Data and technical connection

This is the most directly prepared opportunity. `tools/build_instanzen.py`
already reads `instances.json`, including `quest`, `description` and
`duration_minutes`, joins the associated quest's area, and writes
`daten/instanzen.json`. `php/templates/instances/detail.twig` displays the
instance detail model, and the finder is rendered from the existing instance
list model in `php/templates/instances/list.twig`. The next concept step is to
verify that the prepared values reach those page models and are rendered
consistently, not to add a parallel instance data pipeline.

The 166 `part_of` edges could support cluster/group navigation only after
their endpoint meaning is confirmed against the `group` and `cluster` fields
already written by the builder. Build a reverse index by cluster/group for
overview counts and route lists. Keep instance-to-quest joins and localized
description selection in the model layer, not in Twig.

**Effort: M. Risk: medium.** Verify whether a `part_of` relation denotes the
same grouping as the existing cluster/group fields. An associated quest must
not be described as an unlock prerequisite unless a separate prerequisite
relation proves that. Omit duration when missing or non-positive; never fill
it from a guessed runtime.

## 6. Class and level filters for items, including Monster Play

### What the player sees

The item finder can add **„Klasse“** and a minimum-level range, with
class-appropriate choices such as **„Jäger“** and **„Monster-Play-Klasse“**
only where the catalogue explicitly identifies those categories. The filter
should use the game's class names and keep item level distinct from minimum
required level, consistent with the existing item-search rules.

### Data and technical connection

The catalogue supplies 32,504 `requires_class` and 149,595 `requires_level`
edges. The existing item search already reads minimum level and class
requirements from the neutral `lotro-data/items-meta.json` and joins them
through `tools/build_gegenstandssuche.py`; the project guidance documents its
current filters and semantics in `AGENTS.md` under “Item search”. The browser
payload is generated by `tools/build_gegenstandssuche.py` and consumed by
`web/gegenstaende-<sprache>.js` and the item search application
`php/templates/app/gegenstandssuche.twig`.

Compare catalogue requirements with the current item model before adding
controls. Normalize requirement edges to stable class keys and minimum-level
values in the build, then include those fields in the existing item index and
filter payload. Do not add a per-request scan of requirement edges. Monster
Play belongs in the filter only if the catalogue provides an explicit,
reliable class classification; do not infer it from names or class labels.

**Effort: M. Risk: high.** The site distinguishes item strength from wear
requirement, and an item can have additional restrictions. Preserve unknown
or extra conditions as unknown rather than turning them into a false match.
Confirm whether `requires_level` means minimum character level for every
endpoint type and whether Monster Play classes use the same class namespace.

## What we deliberately will not do

- **No graph explorer over all edges.** The catalogue is a source for
  player-facing pages and navigation, not a general-purpose graph UI.
- **No individual drop chances on item pages.** A chest's conditional,
  class-specific and potentially tiered tables need their own context. A
  flattened item row would imply a universal chance. The current site already
  presents chest chances in their chest/instance context
  (`php/templates/instances/detail.twig`).
- **No request-time traversal of the full graph.** In particular,
  `dropped_in` has 1,601,101 edges. Build reverse indexes and bounded shards.
- **No claim that missing evidence means unobtainable, undiscovered, or
  unavailable to the player's character.** The catalogue is not a personal
  progress record.
- **No invented destinations or translated game names.** Link only to
  evidenced, published pages and use localized names from the catalogue.

## Recommended order

1. **Instance fields and cluster overview (5):** the instance builder already
   consumes the catalogue fields, so first verify the end-to-end rendering and
   clarify `part_of` semantics with relatively limited risk.
2. **Class and level filters (6):** much of the site already has item
   requirement infrastructure; reconcile the new edge data with its established
   minimum-level and suitability rules before extending the finder.
3. **Reverse navigation (4):** build shared reverse indexes and validate edge
   direction, then expose small, useful links on existing entity pages.
4. **Complete item provenance (1):** reuse current source panels, but only
   after source semantics, missing-page handling and honest gaps are specified.
5. **Variants (2):** reuse the existing variants block after confirming
   `same_as` group semantics and localization coverage.
6. **Chest evidence on item pages (3):** last, and narrow on purpose — one row
   for the 42,566 items whose origin is at most five chests. No chest page, no
   chance calculation on the item page.

This order starts with the most prepared, bounded integrations, establishes
shared indexing and relation conventions, and leaves the 1.6-million-edge
chest surface until its performance and interpretation rules are settled.

## Decisions taken

The questions below were open when this concept was written; each is settled.
The outcome is part of the implementation named in "Status".

1. **Items without a source** show the explicit note „Für diesen Gegenstand ist
   hier keine Quelle aufgeführt." The section is not omitted, and the wording
   claims nothing about the game.
2. **`same_as` groups** are not shown as they are. The item page displays
   per-language variant names from `item-variants-<lang>.json`; the site's older
   name logic was replaced only once the coverage matched. Members without a
   localized name or a page keep their name without a link.
3. **Chests**: no chest page and no chances on the item page. Only the verified
   instance chests appear, each linked to its instance; the generic `dropped_in`
   tail is not shown.
5. **`part_of`** does not define a second hierarchy. Clusters and groups come
   from `cluster` and `group` as the instance builder writes them.
6. **Monster Play** is its own filter group with 7 classes, separate from the
   12 player classes; it is never inferred from a name.
7. **Reverse links** name a target that has no public page without linking it.
