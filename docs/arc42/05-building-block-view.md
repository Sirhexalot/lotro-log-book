# 5. Building block view

The entity and relation model with its diagram and its measured
quantities is kept in [docs/datenraum/entity-model.md](../datenraum/entity-model.md).

### 5.1 Data and build layer

- **Game and export data:** lie outside the normal PHP request and are processed by Python tools.
- **Web catalogues:** `build_daten.py` produces localised quest/deed files; further generators create items, recipes, travel, faction, landmark and instance data, among other things.
- **PHP data builder:** `tools/build_php_data.py` produces the localised inventory intended for PHP under `phpdata/`, including entity shards, page models, list models, indices and sitemap data.
- **Page models:** `tools/php_viewmodel.py` computes presentation data and links during the build so that PHP does not scan the whole catalogue for every page.

### 5.2 PHP application

| Building block | Responsibility |
|---|---|
| `php/public/index.php` | HTTP entry point, error status, API endpoint, legacy redirects, routing, sitemap output and dispatch |
| `php/public/router.php` | Development server router: serve existing files directly, otherwise hand over to the front controller |
| `Router` | Canonical paths, list/detail resolution, language paths, ID spelling, redirects and 404 |
| `Catalogue`, `Sprache` | Language codes, segment/URL tables, labels and selection for paths without a language |
| `Data` | Read-only JSON access to entity, page, list, filter and application indices |
| `Page` | Shared view contexts and rendering for app, list and entity pages |
| `Sets`, `Givers`, `Vendors`, `Landmarks`, `Factions`, `Titles`, `Instances`, `Adventures` | Domain-specific list/detail views; permitted filters and pagination for server-side browsers |
| `RelatedLists`, `FilterRegeln` | Resolving the detail page relations and the shared presentation threshold between direct list and filter |
| `Shell`, `View`, `Escape` | Shared HTML shell, Twig configuration, tracking/asset metadata and HTML escaping |
| `Sitemap` | XML output of the build URL lists |
| `Statistics` | Non-catalogue, file-based aggregate counters for the API endpoint |
| `php/templates/` | Twig templates by app, entity, list and domain browser family |

There are no persistent repository classes for a database server and no server-side authentication of the catalogue. Business logic is distributed across build view models, PHP list adapters, browser modules and templates; this division of responsibilities matters for changes.

### 5.3 Browser application

- `web/app.js` and associated styles/modules control quest and deed maps as well as area and progress views.
- Separate browser modules implement, among other things, the adventure overview, travel planner, item search, crafting, filters, character progress import and character management.
- `web/companion.js` reads imported Companion files in the browser; `web/speicher.js` manages several local characters.
- `localStorage` is additionally used for language, filter states, map/view options and further local operating preferences.

The functional browser areas and their main modules are:

| Area | Entry point / main modules | Data form or purpose |
|---|---|---|
| Quest and deed map | `app.js`, `karten-aufgabenfilter.js`, `karten-start-*.js`, `karten-kurz-*.js`, `karten-daten/` | Map tree and start metadata; separate quest/deed shards, detail shards (`detail-map-*`, `detail-region-*`) and details on opening |
| Quest and deed finder | `finden.js`, `karten-aufgabenfilter.js`, `karten-tatenfilter.js` | One surface, two typed addresses (`/de/finden/`, `/de/finden/taten/`); quest facets unchanged, deed facets only evidenced |
| Item search | `gegenstaende.js`, `gegenstaende-filter.js`, `gegenstaende-*.js` | Complete compact item search index |
| Crafting | `handwerk.js`, `handwerk-filter.js`, `rohstoffe.js`, `zutaten.js`, `rezepte-*.js`, `referenz.js` | Professions, recipes, crafting knowledge, ingredients and resource occurrences |
| Character progress import | `companion.js`, `spielstand.js`, `speicher.js` | Companion files, progress of several characters, local backup, progress dashboard |
| Adventures | `abenteuer.js`, `abenteuer-logik.js`, `abenteuer-karte.js`, `abenteuer-*.js` | Content blocks, area assignment, map and client-side progress |
| Travel | `reise.js`, `reise-*.js` | Stations, connections and travel skills from prepared data |
| Reputation | `ruf.js`, `ruf-quellen-*.js`, `referenz.js` | Reputation sources and locally imported character reputation |
| Rewards and titles | `belohnungen.js`, `suche.js`, `taten-index.js`, `titles/list.twig` and supplementary modules | Source/catalogue search; title index is provided server-side |
| Entity lists on detail pages | `entitaeten-listen.js`, `filter-server.js`, `filter-ui.js`, `filteradapter.js`, `filterzustand.js`, `filtergedaechtnis.js` | Shared filter/sort/page model for relational lists |
| Terrain | `gelaende.js`, `gelaende.css`, `tools/build_gelaende.py` | Tile manifest and client-side loading of the terrain tiles |
| Shared shell | `menue.js`, `familienmenue.js`, `sprache.js`, `sprachwahl.js`, `status.js`, `statistik.js`, `texte*.js`, `gemeinsam.css` | Navigation, language, status/statistics message, localised texts and shared styling |

This is the module assignment of the central entry points, not a claim that every helper module is listed individually.

### Domain data pipelines

The following paths are separate generator runs; not every one is executed automatically in the correct order by a single orchestrator. Inputs in iCloud/Companion/plugin paths are external and are not versioned by the website repository.

| Data area | Evidenced main path | Handover to PHP / browser |
|---|---|---|
| Quests | DAT export → `llb.catalogue` (lotro-dat-exporter) → `build_daten.py` → `web/daten-<sprache>.js`; additional features via `tools/build_questmerkmale.py` | Quest catalogue as PHP page model, map/finder data and search/filter rows |
| Deeds | DAT export → `llb.catalogue.all` (lotro-dat-exporter) → `tools/build_taten_daten.py` → `build_daten.py --art taten` → `web/daten-taten-<sprache>.js` | Deed pages, deed index, map/filter data; duplicate mapping separately as `ersetzt`/redirect data |
| Maps/geography | Game map and geography data, including the game map rules used from the plugin repo → map table and `web/daten-<sprache>.js` | `maps.json`, map tree, names, frames, `fk` path and view model map links |
| Items | Client items → `build_items.py` → `daten/items.json`; supplementary details/types/sets and complete name export → `build_gegenstaende.py`, `build_gegenstandssuche.py`, `itemnamen.py` | Item entities, item pages, filter labels and localised search files |
| Rewards | Quest/deed rewards plus title/virtue/item inventory → `build_belohnungen.py` | Browser reward files and source/filter information; PHP builds its relation from the catalogue data |
| Recipes and professions | Recipe export → `build_rezepte.py`; professions from `referenz.js`/`build_referenz.py` | Recipe entities, ingredient and result relationships, profession groupings |
| Sets | Set/item definitions → `build_sets.py` → `daten/sets.json`; `tools/set_viewmodel.py` resolves item pages and members for display | Set pages, set index, set members/bonuses as well as back-reference from items to sets |
| Quest givers | Client quest giver/position data → `build_auftraggeber.py` → `daten/auftraggeber.json`; `tools/giver_viewmodel.py` joins quest inventory and map tree | Quest giver details and filter index with quests, locations and area context |
| Vendors | `build_haendler.py` creates `daten/haendler.json` from item/vendor sources | Vendor details and `vendors-index.json`, goods lists and cartographic locations |
| Factions and reputation sources | DAT class 1889 → `tools/build_fraktionen.py`; rank names from `referenz.js`, sources from `web/ruf-quellen-<sprache>.js` | Faction pages, filter index and browser reputation view |
| Landmarks | DAT landmarks, position export (world position first, content levels only with an unambiguous map) and `locations.json` → `tools/build_landmarken.py` | Landmark pages, target links and `landmarks-index.json` |
| Instances | neutral catalogue `instances.json` (finder selection, templates, quest, description, duration) → `tools/build_instanzen.py`; quest geography only as a supplement | Instance filter index; explicit finder selection, level/group/difficulty values |
| Adventures | `referenz/inhaltspakete.json`, map tree and quest inventory → `tools/build_abenteuer.py` / `catalogues()` | Language catalogue in `phpdata/<sprache>/abenteuer.json` and `web/abenteuer-<sprache>.js` |
| Barter | `daten/tausch.json` (prices and exchange lists) joined with vendor places → `tools/build_tauschwaren.py` → `tools/barter_viewmodel.py` | Barter list pages, barter goods pages, `barter-index.json` and the item page's exchange rows |
| Progress dashboard | `web/fortschritt-*` sources and the catalogue totals → `tools/build_release.py` / `tools/build_php_data.py` | `fortschritt-index-<sprache>.js`, `fortschritt-zahlen-<sprache>.js`, `phpdata/<sprache>/page-fortschritt*`; tiles, region rings and level bands |
| Resource occurrences | Client/lore resources → `build_vorkommen.py` → `tools/vorkommen_viewmodel.py` | List and detail pages per node kind (`/de/vorkommen/`), map sheets with points, browser data loadable per map, MCP type `resource`; item pages use this assignment |
| Landmark map view | Landmarks and quest/deed detection conditions → `tools/build_php_data.py::write_landmark_map_shards()` | Per-map point and `landmarkDetection` reference shards under `web/landmarken-karte/` |
| Map notes | `build_notizen.py` and icon preparation `build_notizsymbole.py` | Browser map layer for vendors, stable masters, mailboxes and further note types |
| Terrain | Client DAT → `lotro-dat-exporter/exporters/export_terrain.py` → `tools/build_gelaende.py` | versioned manifest and tile pyramid; if missing, game maps remain the fallback level |
| Translation/labels | `tools/build_php_labels.py` for the server words; `tools/build_texte.py` writes `i18n/<sprache>.json`, the catalogue of the site's own wording | `phpdata/labels.json` and `i18n/*.json`, read by `Catalogue`, `Shell`, `php/src/Texte.php` and the generated browser assets |
| Sitemap/SEO | `tools/build_php_data.py` collects actual page URLs; `build_seo.py` creates base files and previews | `sitemaps.json`, robots.txt and sitemaps rendered as XML at request time |

`build_daten.py`, `build_katalogseiten.py` and `baue_website.py` additionally preserve earlier or static build paths. These must not be confused with the PHP release. In its own docstring, `tools/build_app_templates.py` is expressly a **one-off migration tool**, not an ongoing build step. Sources: the respective generators in the table and `tools/build_php_data.py`.

### PHP data artefacts and read models

`tools/build_php_data.py` does not write a single monolithic catalogue. The central format consists of:

| Path/file group | Keying | Reader and purpose |
|---|---|---|
| `manifest.json` | build schema, languages, kinds and count per language | build/compatibility overview; no domain relation |
| `<sprache>/<art>/<shard>.json` | `entities[ID]`, bucket `md5(ID)[:2]` | `Data::entity()` for raw/list entities such as `q`, `d`, `i`, `recipe`, `set`, `giver`, `vendor`, `area`, `region` |
| `<sprache>/page-<art>/<shard>.json` | `entities[ID]` | `Data::page()` for Twig-ready detail models |
| `page-list/<shard>.json` | `pages[kanonischer Sprachpfad]` | `Data::listPage()` for type indices, sublists and pagination |
| `filter-q`, `filter-d`, `filter-i` | compact filter row by ID | `RelatedLists` and relational lists; no complete description text |
| `<sprache>/maps.json` | map table by map ID | map names and map paths |
| `*-index.json` | one compact row per entry or filter dimension | server-side browsers for quest givers, vendors, landmarks, factions, titles and instances |
| `<sprache>/sets-index.json`, `filter-items.json` | set/item facets | set and item lists |
| `<sprache>/deed-redirects.json` | old deed ID → current ID | canonical redirect of replaced duplicates |
| `<sprache>/zutaten-ohne.json` | item IDs without an evidenced source answer | disables empty source controls in recipe/crafting views |
| `<sprache>/abenteuer.json` | adventure blocks, areas, quests | adventure page; browser counterpart is additionally written under `web/` |
| `sitemaps.json` | sitemap index and canonical URL lists | `Sitemap::index()` and `Sitemap::section()` |
| `labels.json` | localised words, segments, families, icons and app metadata | `Catalogue`, `Shell` and templates |

The exact payload schema varies by kind and is determined by the writers in `tools/build_php_data.py` as well as by the readers `Data`, `RelatedLists` and domain classes. `manifest.json` does not document every field of a record and is not a JSON schema validator.

### 5.4 Data model: shape and identity

The data model is **not a relational database schema**. There are no SQL tables or foreign key checks at runtime. The authoritative records come from exports and generators; `tools/build_php_data.py` stores localised JSON entities, page models, indices and relation rows from them. PHP only reads these files. Relations are represented, depending on the case, as IDs in the source record, as ID lists resolved during the build, or as condensed display/filter values.

The builder knows the following catalogue kinds (internal identifiers): `q` quest, `d` deed, `i` item, `recipe` recipe, `p` profession, `title` title, `virtue` virtue, `set` set, `giver` quest giver, `vendor` vendor, `barter` barter list, `barterware` barter goods, `vorkommen` resource occurrence, `instance` instance, `f` faction, `l` landmark, `area` area and `region` region. Bosses and classes are application indices (`bosses-index.json`, `mcp-class*.json`) without their own entity shards. The complete generation can be traced in `language_data()`, `main()` and the view model functions of `tools/build_php_data.py` and `tools/php_viewmodel.py`.

IDs are usually held as strings and interpreted by their source type. Quest/deed/item IDs come from the catalogue data; map IDs come from the map table. Profession keys are stable keys. Area and region share the map data space but are stored in separate entity kinds according to `tier` (`map_kind()`). The shard is **not a domain key**: `md5(ID)[:2]` only determines which file a record is in. Language versions of the PHP data have the same domain IDs but localised names and output texts.

### 5.5 Entities and domain relationships

The table names the essential entities produced in the code and the evidenced relationships. "Direct" means that a source field or generator record explicitly carries the link. "Derived" means that the website build computes it from such statements. Such labels do not claim that the source relationship in the game has the same semantics as a website navigation.

| Entity / relationship | Source and key | Relationship in the website data model | Status and boundary |
|---|---|---|---|
| Quest (`q`) | `MQL_QUESTS`, identifier `i` | `pq` predecessor, `nq` next entry, `v` all prerequisites, `vo` alternative prerequisites, `e` excluding alternatives; `vl` level statement and `vb` additional prerequisite remain facts on the entry. | These fields are resolved in `build_relations()` only against existing quest IDs in the same quest inventory. Cross-references to deeds from the shared achievable space are therefore not automatically part of these quest page relations. |
| Deed (`d`) | `MQL_QUESTS` from the deed catalogue, identifier `i` | The same relation generation as for quests: predecessor, next entry, prerequisite, alternative, exclusion and back-reference to deeds that require it. Context list additionally by shared area or kind. | Sequence/prerequisite relations are source-field based; "same kind" and "same area" are derived context groups, not game prerequisites. Duplicate redirects are stored separately as old ID → current ID. |
| Quest ↔ quest giver (`q` ↔ `giver`) | `build_auftraggeber.py` creates `daten/auftraggeber.json`; `giver_viewmodel.py` joins its quest IDs with the quest inventory. | A quest giver has a list of assigned quests; quest detail can receive a quest giver link via `QUEST_GIVERS`. | The assignment follows the quest giver data source. Missing IDs, or IDs not present in the catalogue, are not emitted as a valid catalogue page when the linked views are generated. Multiple quest giver/location relationships are preserved in the index; the quest page link may use one selected quest giver. |
| Quest/deed ↔ item (`q,d` ↔ `i`) | `rw` (reward) in quest/deed sources; `quellen` in the item record. | Reward lists link items as far as an unambiguous ID exists; item pages group acquisition sources by quests or deeds. The assignment of item pages to map areas is computed from the `fk` paths of the sources. | An ID is stronger than a name. Name resolution via `item_link()` is linked only for exactly one match; ambiguous names remain unlinked. Map membership is derived and means "a source is maintained in this map path", not necessarily the find spot or target position of the item. |
| Item ↔ recipe (`i` ↔ `recipe`) | Recipe fields for ingredients, optional ingredients and results; normalised lists `zutat`, `verwendung`, `herstellung` or `rezepte` in the source data. Recipe ID is `row[10]`; item ID comes from the item source. | `recipe_view()` presents ingredients/optional ingredients as recipe → item. `item_view()` builds separate lists `used_in` (item as ingredient) and `crafted_by` (recipe creates the item). Critical and normal success can carry their own roles and quantities. | The directions are domain-different and are not merged into one generic recipe edge. Unresolvable or missing item pages can appear as text without a detail URL. |
| Item ↔ set (`i` ↔ `set`) | `daten/sets.json`, item details and set view model; set ID as its own key. | An item can point to a set; the set page lists defined members and bonuses. Item pages show the set block with members. | Set members are the set definition and not automatically a "similar item" relation. A set member without a matching catalogue page can be shown as text without a link. |
| Item ↔ item (name variants) | Cleaned name in the output language. | `ItemContext.variant_choices()` labels the selection with the evidenced minimum level, where needed with item level and rarity, and marks the displayed ID. Without distinguishable details no placeholder links appear. | Derived name equality, no proven game equivalence or set membership; each entry keeps its own stable ID. |
| Item ↔ vendor / barter source (`i` ↔ `vendor`) | Vendor data from `daten/haendler.json`; item record contains vendor/barter sources. | The item page shows vendors and barter sources; the vendor detail supplies its goods offer. `RelatedLists` resolves vendor lists via the vendor index and barter rows from the page model. | Vendor IDs and barter sources are different relationship types. A vendor assignment does not imply availability for every character or at all times. |
| Quest/deed ↔ area/region (`q,d` ↔ `area,region`) | `fk` map path in the quest/deed record; map tree with `idx`, `eltern`, `tier`. | Records are assigned to the maps contained in `fk`. `members_index()` collects quests and deeds per map; regions aggregate their sub-areas in the view. | `fk` is a map/navigation path, not necessarily an exact quest position. Map membership and geographical parentage are separate relationships. Unnamed maps can be omitted from presentation or assigned to a named map context. |
| Item ↔ area/region (`i` ↔ `area,region`) | `item.quellen` refers to quests/deeds; their `fk` supplies map paths. | `members_index()` derives item membership transitively from the map paths of the sources. | Derived twice over; no direct location position of the item. The map shows an inherited source assignment here. |
| Reward ↔ item/title/virtue (`q,d` → `i,title,virtue`) | Reward tuple `rw` with type, name, quantity and—if supplied—stable target ID. | Quest/deed pages group fixed and selectable items as well as titles, virtues, traits and emotes. Item pages are linked when an ID is present; name-only resolutions are not linked when ambiguous. Title/virtue source pages rest on the dedicated title/virtue generators and are not automatically the same data edge for every reward tuple. | `rw` is a reward statement, not a guarantee of character availability. Selectable rewards and fixed rewards are marked differently; amounts/quantities are only output when source data carries them. |
| Area ↔ region / sub-area | Map source, key `idx`, parent field `eltern`, classification via `tier`. | `area_view()` forms children from the parent field; `map_kind()` distinguishes regions and areas. | Map tree relationship from map data. A region collects its content in the view via its children; that does not necessarily create a direct `fk` edge from every child to the region. |
| Landmark ↔ quest/deed (`l` ↔ `q,d`) | `daten/landmarken.json`: `targets`, supplemented by known catalogue IDs. | Landmark detail resolves targets to existing quests or deeds. | `targets` designates assigned game objectives from the landmark generator. That is not the same as proof that the quest is completed exactly at the landmark position. |
| Faction ↔ reputation source (`f` ↔ `q,d,i`) | `daten/fraktionen.json`, localised `sources`; origin from reputation source data. | The faction page groups sources by type and shows evidenced level/strength/location. `write_faction_index()` counts quests/deeds and derives regions/areas from their `fk`. | A reputation source is an explicit data assignment; spatial facets of the faction index are transitive from the sources. Not every source has a catalogue page or a clickable URL. |
| Title/virtue ↔ source (`title,virtue` ↔ `q,d`) | Title/virtue record contains localised source rows. | `honor_view()` builds source rows and links them only if the source ID exists in the matching quest/deed inventory; otherwise a link to the application map can be made. | The source list is a generator-side assignment; map/region additions are display information, not a separate confirmed geo edge. |
| Profession ↔ recipe (`p` ↔ `recipe`) | Profession identifier `row[9]` in the recipe record; recipe inventory. | `profession_view()` groups recipes per profession by level/tier. In `language_data()` only professions with at least one existing recipe are output as a catalogue kind. | A grouped list relationship from the recipe field, not its own profession-to-item relationship. |
| Vendor ↔ item (`vendor` ↔ `i`) | Vendor item export, grouped in reverse by vendor; exclusively items that exist in the website item inventory. | Vendor details list goods; item detail carries the vendor link. Vendor locations come from position data, coordinates are assigned to a map via `GameMaps` as far as the frame fits. | The location can be known at region level without a precise map/pin. A goods offer proves neither price nor availability for a character. Vendors and barter vendors are distinguishable in the type field. |
| Instance ↔ finder/quest context | Neutral catalogue `instances.json`: finder selection and private encounter templates, quest reference, description and duration. | `tools/build_instanzen.py` reads the catalogue and takes level/group/difficulty from it; area can come from the associated quest `fk`. | The selectable finder list is the domain base set, not every DAT template. Quest reference and geography are optional context details and do not determine the difficulty/level values. |
| Adventure ↔ area ↔ quest | Editorial content block definition `referenz/inhaltspakete.json`, map parent tree, quest `fk`. | Map roots and excluded subtrees assign at most one content block to each map. A non-repeatable quest is assigned to the deepest assigned map entry; P10/P90 level ranges are computed and expressly derived. | The map package assignment is editorially maintained; the package level band is editorial, the area range statistically derived. Filter conditions exclude repetitions, sessions, instances, dailies and technical entries. |
| Profession/recipe/item ↔ resource occurrence | Resource classification in the recipe/item inventory plus occurrence data generated per map. | `item_view()` joins item with resource occurrence type, profession, level and evidenced gathering places; the crafting page groups by profession/level and leads from the area selection into the map. | Resource points designate possible gathering types at a location, not the guaranteed concrete item, quantity or respawn time. |

**Shared record fields of quests and deeds:** `i` ID, `n` name, `g` quest giver name, `gt` quest giver location, `t` objectives, `s` steps, `rw` rewards, `v/vo/vl/vb` prerequisites, `rf` reputation source, `fk` map/navigation path, `x` session play and `e` excluding alternatives. `h` (enemy locations) and `hz` (locations of linked quests) are not interchangeable substitutes for a confirmed target position. The short keys are source format, not a globally typed schema. Evidence: `AGENTS.md` data sources as well as usage in `tools/php_viewmodel.py` and `tools/build_php_data.py`.

**Cardinality and direction:** `pq`, `v`, `vo`, `e`, rewards, map paths and source lists are multi-valued; `nq` is a single optional reference in the record. The build relation `required_by` is the inverse of `v` (not of `vo`). Recipe ↔ item is domain many-to-many and role-bearing (normal/optional ingredient, normal/critical result); quantities and roles belong to the edge. Set ↔ item and quest/deed ↔ area are likewise multiple assignments. The quest giver name `g` alone, by contrast, is a text fact and not a stable quest giver ID; `gt` is a location text/value and not synonymous with the map position. The PHP view models preserve these differences where the source supplies them.

### 5.6 Distinguishing stored relation, derived edge and presentation

The following distinction applies to interpretation:

1. **Source fact:** fields such as quest IDs in `pq`, `v`, `vo`, `e`; `fk` map paths; recipe ingredients/results; set members; landmark `targets`; faction `sources`. The website code receives or processes this source data. A source fact initially evidences exactly the stated assignment, not game rules beyond it.
2. **Build-derived relation:** `build_relations()` forms inverse quest prerequisites (`required_by`) and resolves IDs to names. `members_index()` derives area membership of items via their sources. Faction/title/landmark filter indices derive regions or hit counts from sources or targets. These values are reproducible derivations, not independent source records.
3. **Navigation or filter context:** quests/deeds with the same quest giver or rounded coordinate point as well as deeds of the same type or area appear as a connection. Shared `fk` path values control lists and filters. These groupings serve orientation; they are not a prerequisite, direct quest chain or unambiguous coordinate.
4. **Presentation link:** `php_viewmodel.py` and `RelatedLists.php` create clickable links from record IDs or already existing canonical URLs. A visible link is not always a standalone foreign key; it can be missing when an ID cannot be resolved or arise only in the view model when a name is unambiguous.

PHP does not hold the long relation lists completely in the page model: the view models often store only IDs such as `related_quests`, `related_deeds`, `related_used_in` and `related_crafted_by`. From these, `RelatedLists::forPage()` determines the shard types, loads only requested rows and fetches quest/deed/item hits from `filter-q`, `filter-d`, `filter-i` or recipe shards. Page list and detail models are thereby separate read models; JSON shards are a delivery format, not a canonical relational database.

### 5.7 Data model boundaries and key rules

If a base weapon or armour value is missing from the detail data and from the prepared item record, the PHP data build supplements the evidenced value from the complete export of **the same ID**. Damage types from this export require a client label. Attribute bonuses are not derived from base values or taken over from name variants.

- **No name keys as a substitute for IDs:** A name is display and search text. Item names become an item URL only when `ViewBuilder.item_link()` finds exactly one matching item.
- **A map name is display text, not an identity:** The name is derived from the language label, child prefix, English name or the assigned areas. Two maps may carry the same name; the map ID remains the key.
- **The navigation hierarchy is a projection:** `web/gebiete-<sprache>.js` groups quest labels and map IDs. It is neither the geography hierarchy from `geoAreas.xml` nor the map hierarchy from `parchmentMaps.xml`; region comes from `f[0]`, not from the map region code.
- **Area filters are a further projection of the same labels:** Quest and deed filters derive region/area from the respective catalogue data. A rename can merge area options and their counters but, without a change to `f[0]`, must change neither regions nor region totals. Quest and deed counters are checked separately from their filter indices.
- **No implicit completeness:** An edge that was not generated can mean that the source does not contain it, that the target is missing from the website catalogue, or that the builder in question does not output this relationship type. A missing link does not prove that the relationship does not exist in the game.
- **No character relations in the catalogue model:** Character progress from Companion is browser data and is not stored in `phpdata` as a catalogue foreign key.
- **Completed data instead of runtime join:** The PHP read format is separated by language and data type. The build phase can join several complete inventories; a single request reads individual record shards and prepared indices.
- **Indices are projections:** `givers-index.json`, `vendors-index.json`, `landmarks-index.json`, `factions-index.json`, `titles-index.json`, `instances-index.json` and page models contain subsets and aggregated values optimised for lists. They do not each replace the complete source record.

Evidence: `tools/build_php_data.py` (`build_relations`, `language_data`, the `members_index` call, shard/index writers), `tools/php_viewmodel.py`, `tools/related_filter_data.py`, `php/src/Data.php`, `php/src/RelatedLists.php`. The existing entity manifest `docs/datenraum/lotro-datenraum-entitaeten.json` is an alignment artefact for lists, filters and UI contracts; it does not on its own describe all source data or all edges.

### 5.8 Further data models of the browser applications

Not every website function is an entity edge in the PHP catalogue. The following data spaces are kept separately and must not be read into the core model:

| Data space | Identity and relationships | Boundary |
|---|---|---|
| Map metadata | Map ID, parent map, region code/tier, coordinate frame, image and assigned areas | Map ID and map position are not automatically a quest target or landmark; the map name is derived, not an identity |
| Map navigation (`web/gebiete-<sprache>.js`) | Labels from `f`, maps from `fk`, ID-based naming/display assignment via `referenz/gebietsansicht.json` | Display projection; names 17 unnamed maps after their assigned DAT areas and merges six Helm's Deep variants under one landscape; mixes territories, areas and map groups, is not a geography hierarchy |
| Region-and-area filter | Region/area and facet counters per quest or deed index | its own projection of the catalogue labels; area options can merge on renaming, region groups remain stable while `f[0]` is unchanged |
| Map start/compact/detail data | compact metadata for the first view; quest/deed IDs per area; full record on selection | UI loading levels of the same catalogue data, no additional domain entities |
| Travel | Stable master/travel nodes, directed or typed routes and travel skills in exported travel data | Route and travel skill do not prove that a particular character has unlocked the connection; no invented route line or travel time |
| Resource occurrences | Gathering type, area/map and resource occurrence point/count values | The point is a possible resource, not one specific item that certainly lies there |
| Map notes | Note/object code, name, map ID and position | Presentation layer; not automatically a catalogue entry or a quest |
| Terrain tiles | client version in the manifest, tile coordinate and image | raster representation with coverage; no standalone game map/quest entity |
| Character progress | local character record, imported quest/deed/reputation/crafting states | browser state; no server or PHP catalogue relationship |

Evidence: `tools/build_karten_kurz.py`, `build_reise.py`, `build_vorkommen.py`, `build_notizen.py`, `tools/build_gelaende.py`, `web/speicher.js`, `web/companion.js`.

### 5.9 Concrete presentation and filter matrix by entity and place of occurrence

This matrix describes the **present code**, not a target state. "List row" means the visible result unit; fields that expressly serve only as search/filter or counter are not row fields. The shared threshold for relational detail lists is five: up to and including five the server-side list remains visible, from six a filter is mounted—as far as it is implemented for the relation. Which component applies, however, depends on the relation type.

#### Public indices and application browsers

| Entity | Place of occurrence and concrete row | Search/filter | Sorting, scope and link/fallback |
|---|---|---|---|
| **Quest (`q`)** | `/de/aufgabe/` etc.: generic alphabetical catalogue list from `entity/list.twig`, link text name, optional icon; paginated by page. Quest finder: icon, name, level, region/area and status; result link to the canonical quest page. Map: quest row with name, level/classification and status control; detail values only after selection. | Public quest finder: text search over name, ID, quest giver and area; topic, class, origin, region/area, features, level range and—only with imported status evidence—progress. In embedded quest relation lists the existing quest rows are filtered; there only groups that actually exist are selectable per relation. | Finder alphabetical or level ascending, name/ID as stable tie-break; 30 initially, „Weitere anzeigen“. Deed/quest index has 200 per page as a server list. Entries without a location remain findable; no map/no pin is derived from the name. |
| **Deed (`d`)** | `/de/tat/`: the alphabetical server list stays hidden in the HTML; from the first render the filter index is visible; filter hits show icon, name, deed type, level, area and imported status. Map: deed row in deed mode. Detail pages show type chips, description, map/location, facts and fixed/selectable rewards. | Deed index: type, reward types (points/virtue/title/item, as far as present in the inventory), region/area, level range and features, plus search. The detail „Zusammenhang“ uses the deed filter configuration and its fixed parent context. | Index: name, then ID; 50 initially, then „Weitere anzeigen“ in the client-side index; crawlable server list 200 per page. No detail page for a non-existent/replaced ID; an old duplicate ID is redirected canonically. |
| **Item (`i`)** | Item search: icon, name, category, rarity, type/slot/class/kind, a positive item level value and the minimum level when it differs; the whole row links to the item detail. Catalogue index `/de/gegenstand/`: plain alphabetical name list with optional icon and reference to the search. Reward browser: item name, reward type, level. Set/vendor/recipe/quest details show the item only in the matching relation. | Item search: text, client category tree with sub-branches suited to each category, rarity, item level range and minimum level range. Several branches of the same top-level category are OR; a branch in another category replaces the previous category. Facets are counted without their own filter group, selected and existing values remain visible. No character filters. URL stores search, branches, rarity, both level ranges and sorting. | Item search: name or item level, then name/ID; 50 hits and „Weitere anzeigen“. Without an item image the icon slot is hidden, not replaced by a foreign image. The catalogue index is its own simple link list and does not have the same facets as the search. |
| **Recipe (`recipe`)** | Crafting → recipes: table of recipe rows; name leads to the recipe detail page, crafting knowledge is shown as status, ingredients not in the hit row. Profession detail: recipes in level sections, alphabetical name links. Item detail: separate lists „Wofür“ (item as ingredient) and „Herstellung“ (recipe creates item); the row shows the recipe name plus profession/level, result role if present. | Crafting: profession, level/tier, category, crafting knowledge; „eigene Berufe“ only with character data. Text search can match recipe name, ID and ingredient name. Filter status allows „gelernt“ only with positive import information and „nicht gelernt“ only with a complete recipe record. The context list „Wofür“ has search and role selection (normal/optional ingredient) with more than five entries; „Herstellung“ uses recipe filters, but separately. | Crafting: name, tier or item level; 50 and further hits. Profession detail groups by tier/level. Missing recipe status remains unknown, not "unlearned". Ingredients, quantities, optional ingredients and success results are on the recipe detail; unresolved items remain text instead of a wrong link. |
| **Profession (`p`)** | Only the crafting tab „Berufe“ as a public browser; a profession is not a normal detail entity. Hits show the profession name and—as far as a character import exists—tier as well as evidenced progress/XP per tier. Recipe detail links the profession back into the crafting list. | Crafting → professions: profession search and multiple selection of profession; with a character, own profession state, otherwise no personal progress filter. | Alphabetical, 50 and further hits; no standalone profession detail page. Non-existent progress values are omitted. An old profession address leads to the crafting application. |
| **Set (`set`)** | Set browser: set name and compact meta from evidenced class/armour types; opens the set detail. Set detail: set pieces as tiles with icon, name, item chips and, if applicable, class/value details; below them set bonuses with threshold/effect. | Search over set and member names; class, equipment type, armour type, required character level from/to. All active item filters must be met by the **same available set piece**. | Name, then ID; 30 per page. Facets count according to the remaining conditions, the selected value remains visible. Members without an item page are merged per identical name into one counted, unlinked row; missing values/bonuses are not invented. |
| **Quest giver (`giver`)** | Browser: name and meta from up to three areas/regions, type and quest count; clickable hits lead to the detail. Detail: name, type/title, existing description, collapsed greeting, location maps/coordinates and quest list with progress. | Search, region→landscape tree, quest giver type, quest level range and features. From six quests additionally progress/„Erledigte ausblenden“; level and feature must belong to the same quest. | Name/ID or level ascending, name on a tie; 30 per page. Quest list links only existing catalogue IDs; missing description/greeting/locations are omitted. Neutral icon instead of an NPC portrait. |
| **Vendor (`vendor`)** | Browser: name and meta from location names plus goods count; hit to the vendor detail page. Detail: name/title/type, all evidenced places with map/pin/coordinates/location chain, then goods offer with item link where available. | Browser: search, region→landscape tree, type (normal/barter/both), furthermore evidenced item level range as far as offered in the list implementation. In item details, vendor offers are filtered with more than five via the vendor relation component (search, location, type). Barter sources are a separate group, not mixed with vendor IDs. | Browser: name, then ID; 30 per page. Relation entries without a canonical vendor URL are not output as a vendor link. A location without a matching map frame remains textual/at region level instead of an invented pin; an offer does not evidence a price. |
| **Title (`title`)** | Title browser: title name, origin type (quest/deed) and source count; title detail: source list with clickable quest name/deed name if a URL exists, optional additional text. | Browser: search, origin (quest/deed), deed type, region and landscape. Locations are derived from the source quests/deeds, not title positions. | Name, then ID; 30 per page. Sources without a catalogue target remain text or receive the intended map link as far as present; an origin without sources is not invented as "no origin". |
| **Virtue (`virtue`)** | No standalone public filter list in the current PHP browser. Virtue detail shows virtue name and sources; virtues can also appear as a reward in quest/deed details and in reward data. | Detail sources can be extended via shared quest/deed filters; no separate virtue facet browser. The reward browser filters items exclusively. | Linking only when the source ID can be resolved; otherwise the source designation remains without a wrong catalogue link. |
| **Faction (`f`)** | Faction browser: faction name and up to three location names derived from reputation sources. Detail: description texts, rank order/levels and reputation source groups „Aufgaben“/„Taten“; character reputation is not written into the catalogue. | Browser: search, region→landscape and boolean „mit Rufquellen“. | Name, then ID; 30 per page. Sources without a page target are not linked; a missing reputation source remains empty or is shown in the detail as its own source status, no region is guessed from the faction name. |
| **Landmark (`l`)** | Browser: landmark name and geographical classification; no result header and no quest count in the row. Detail: if position/map exists, image with pin, coordinates/map/region link and „Auf der Karte öffnen“, then the quest list. | Browser: search, region→landscape and „Mit Aufgaben“. | Name, then ID; 30 per page. Without a position no location graphic/pin; without a landscape a separate „Ohne Landschaft“ branch. Target quests are only linked if they exist in the quest inventory. |
| **Area (`area`)** | Area detail: name, map, link to the map application, parent region, direct sub-areas and content tabs with counter for quests, deeds and items. A row in the region/adventure context shows the area name and, if applicable, region/progress. | Detail content: same filter adapters as the respective entity (quest/deed/item), but limited to immutable area membership. Progress only with an imported character. | Alphabetical in sub-areas; relation table follows the fixed order quest → deed → item. Up to 5 direct links, from 6 filter with search/facets/sorting/page limit per entity. If map or members are missing, no placeholder record is created. |
| **Region (`region`)** | Region detail: name/map, sub-areas and the same content groups via their aggregated members; region/adventure views show name, map point or progress ring/level fit only with an evidenced position and character basis. | Content filter corresponds to quest/deed/item; parent region is fixed context. Adventure area selection follows its own access/level/progress rules, not the PHP detail filter. | Alphabetically sorted sub-areas, members within the relation according to the matching adapter. Without an import, personal progress remains empty/neutral; a missing map link creates no estimated point. |
| **Instance (finder entry, no catalogue detail entity)** | The instance browser shows name, cluster/group and evidenced metadata; an opening quest is not automatically presupposed as a link. No instance detail page. | Search, cluster, type, overlapping level range, group size and difficulty/tier. | Cluster, group, name, ID; 200 per page. The level filter excludes entries without a level range. Only the explicit game selection is included; personal unlocking/availability is not claimed. |

The **class profile** (`/de/klassen/`) is a character view, not an entity browser: the level above the three tabs is the only level control on that page. Items are gated by minimum level (not item level), quests and deeds by their displayed level (fallback: prerequisite); its filter panels carry no level range, and the default sorting is descending. Rules and wording: [Class profile](../oberflaeche/klassenprofil.md).

**Recipe results and sources (22.11.2026):** A recipe can produce several named results. `build_rezepte.py` carries all variants, `build_items.py` links every variant to the recipe, and the recipe page lists the variants and the recipe's own vendor/barter sources. The item page names the recipe; it no longer presents the recipe's source as an item source.

#### Relation lists on detail pages: concrete components and exceptions

| Owner page | Relation/occurrence | Up to 5 entries | From 6 entries | Row and missing resolution |
|---|---|---|---|---|
| Quest | „Wird vorausgesetzt von“ as well as quests/deeds/items recognised from source URLs | direct links as no-JS output | quest/deed adapter with search, type/features, geography, level/status filter as far as present in the rows; element type determines the tab | Quests/deeds: icon, name, type/level, region/area, status; only existing IDs. Rewards themselves are a direct reward presentation, not a relation filter list. |
| Deed | „Zusammenhang“ (neighbours by source/area context) | direct links | quest/deed adapter of the respective type; context preserved on reset | Name plus matching type/location/level/progress metadata. Do not construct non-existent target pages as a URL. |
| Item | „Woher“ quests/deeds | direct source links | own quest/deed finder for large groups; filter context is the item and is preserved on reset | Entry can carry source type/addition; no filter on an unevidenced location. |
| Item | „Wofür“ (recipe as ingredient) | direct recipe links incl. evidenced role/quantity | **no** shared filter UI mount: local search text plus role selection normal/optional | Recipe name links to the recipe; role/quantity can stand in this relation. |
| Item | „Herstellung“ (recipe creates item) | direct recipe links | separate shared recipe filter, separate from „Wofür“ | Recipe row by profession/level; normal/critical result role remains distinguished. |
| Item | Vendors/barter sources | direct rows | Vendors: shared vendor component with search/location/type; barter: own group without location facets | Vendor link only with an existing ID. A barter row can remain unlinked and show title/area as additional text. |
| Item | further sources | direct display according to the source model | group-specific; a simple search filter if the template carries `group.filter` | Item template renders source/role/quantity details. That is not the same component for every group. |
| Recipe | Ingredients and optional ingredients | always direct ingredient lists, no 5/6 switch | unchanged direct list; automatic source control only if the item page has an evidenced source answer | Quantity, icon, optional share/chance; item link only with a resolved item page, otherwise text. |
| Recipe | Context/back relations | direct row | for relation type `recipe` the shared recipe component, if delivered as a related-list model | No mixing of normal and critical result edge; a missing item target remains unlinked. |
| Set | Set pieces and set bonuses | always set tiles/bonus sections, no filter switch | unchanged; missing pieces grouped by name, without item link | A piece shows icon/name, existing item chips/values/class and, if applicable, count; bonus only from the existing definition. |
| Quest giver | Quests of this quest giver | direct quest list | quest adapter with progress; additional display „erledigte ausblenden“ in the giver script | Quest name plus status; unavailable IDs omitted. Multiple quest giver assignments remain in the data model, quest detail can show one selected link. |
| Vendor | Goods offer | direct item links/text sentences | item adapter only if the group host and filter index exist; otherwise template direct list | Item name, in the matching context vendor/location; an unresolvable item is not output as an invented item link. |
| Title/virtue | Source list | direct source rows | shared quest/deed filter as soon as the relation model delivers the IDs | Source name and optional addition; link only with a valid quest/deed/map address. The template shows a missing URL expressly as unlinked text. |
| Faction | Reputation sources | grouped quest/deed lists | quest/deed adapter per source type; source type remains separate | Level/strength/location as source fact in the detail presentation, not as a progress claim of the visitor. |
| Landmark | Quests at the location | direct quest links | quest adapter | Only landmark `targets` that resolve to existing quests; no target means no quest list. |
| Area/region | Quests, deeds, items | direct links up to 5 per tab | separate adapter and tab per type; fixed area/region context cannot be deselected | Order q → d → i. Name/type/level/status/location by row adapter. Empty types are not displayed as fake rows. |

**Important alignment with the JSON entity contract:** The globally formulated threshold applies to relation lists, while individual lists are expressly `direct` (e.g. recipe ingredients and set pieces) or `component`. The lists explicitly marked `direct` are therefore not a deviation for their length alone. Confirmed differences are currently: item quest/deed sources are created in the template from 6 as a filter container, but `item-task-filter.js` mounts the filter only from 11; and the item list „Wofür“ uses a local search/role filter from 6 instead of the shared recipe list component with its sorting/pagination behaviour. Further field deviations and non-surface-specific contract details are collected as open check points in `docs/todos/entitaetenvertrag-abgleich.md`. Contract, implementation and tests must secure the same surface rule.

#### Shared behaviour of the filter surface

- Shared browser filters read the state from URL parameters; if no explicit selection is present, the stored state `mql.filter.<bereich>.<sprache>` can apply. The URL wins over memory. Reset removes the area state. Relation filters write type-prefixed parameters (`q.*`, `d.*`, `recipe.*` etc.) so that tabs and parent path remain independent.
- Multi-checkboxes within one group are generally OR; different filter groups act as AND. Region/area trees permit only valid paths; a selected landscape restricts to that landscape within the region. The facets count candidates under the respective other current conditions, and active/counted options remain visible.
- Browser filters sort locally, filter before the page window and deduplicate by stable ID. Client lists use „Weitere anzeigen“ and sort optionally by name/level; PHP domain browsers deliver a GET form and numbered pages. These are two different pagination models, not one shared page limit.
- The shared filter surface replaces its GET fallback only after successful loading; on failure, „Als Seite öffnen“/fallback remains visible. Mobile filters are opened as a dialog; desktop shows the filter column next to the hits. Filter chips also show the non-removable default value of a single selection as a state chip.
- Progress filters and status colours exist only for entities with importable status and evidenced import basis. A missing status is not interpreted as completed, open, available or 0 %.

The reward browser uses the same item row as the item search. For each contract entity, list and detail address are stored in `tests/entitaeten_matrix.json`; the browser test `tests/browser_entitaeten_matrix.js` checks them.

Evidence for this status matrix: `docs/datenraum/lotro-datenraum-entitaeten.json`, `php/templates/entity/`, `php/templates/{sets,givers,vendors,landmarks,titles,factions,instances}/`, `php/src/{RelatedLists,FilterRegeln,Sets,Givers,Vendors,Landmarks,Titles,Factions,Instances}.php`, `web/{entitaeten-listen,filter-ui,filteradapter,filterzustand,filtergedaechtnis,aufgaben-filter,gegenstaende-filter,handwerk-filter}.js`, `tests/test_entitaeten_vertrag.py`, `tests/browser_related_lists.js`.

### 5.10 Presentation grid, surfaces and row contract (status of 20.11.2026)

The surface is separated into three levels: shared tokens and grid in `web/gemeinsam.css`, components in `web/filter-ui.css`/`web/katalog.css`, page-related supplements in `web/{sets,gegenstaende,aufgabenfinder,entitaeten-listen,klassen,abenteuer}.css`.

**Grid and surfaces.** `--llb-raster` is a 12-column grid; `--llb-raster-abstand`, `--llb-flaechen-innen`, `--llb-flaechen-ton`, `--llb-flaechen-rand` and `--llb-flaechen-radius` form spacings and section surfaces. `.llb-raster` is the shared entry. Quest, deed and item details use a 7/5 grid for reading text and location preview; the location column fills its width without its own 320-px limit, the map image stays at 4:3 and at most the column width. If the location is missing, the column is omitted. Sections are surfaces with heading and inner spacing; „Woher“/„Wofür“ use the same full surface as a tab content even without tabs (`_detail_grid.twig`, `katalog.css`).

**Result rows.** Each list draws exactly one divider line per row; a container with its own border line and `.mql-row` with `border-top` must not overlap. `.mql-row` is a grid of hit, level and progress (two columns without progress, one without levels). Icon tile 64 px desktop/54 px mobile; icon flush left at the list edge. Column head labels have 8 px indent, the progress column ends flush right at the list edge. Level, progress and name start on the same top edge (`align-items:start`). Result names medium font weight, no permanent underline; additional info small. A column head is omitted when the list has no values for it. Designations stand in the head on desktop, at the value on mobile; several level types (recipes) keep their designation at the value.

**Filters.** `.filter-grid` uses the same 12-column grid: 3 columns filters, 9 columns results on desktop; below that single-column with a filter dialog. Range fields are real number fields with a dark colour scheme and light native spinners. Status filter at the top for quests/deeds: Alle, Nicht begonnen, Begonnen, Erledigt; additionally „Voraussetzungen erfüllt“ for quests with imported quest status. In the map list the filter button with count suffices; the selection opens below on desktop and as a dialog at the bottom on mobile. Progress is one field per entry, not additionally as a chip.

**Detail pages.** One skeleton for every entity: head (`_header.twig`) with type, 64/54-px icon and title, then the five zones kopf · lage · inhalt · beziehungen · abschluss. Every detail page uses the header's shell width (`--huelle`); reading text keeps its 68-character measure. Sections come from the shared building blocks (`flaeche`, `fakten`, `belohnungen`, `ziele`, `ort`, `karte`, `reiter`); the binding section list per entity stands under `detailseiten` in the entity contract, the rules in `docs/oberflaeche/entitaetsseiten.md`. Quests and deeds: description, facts, rewards, objectives (collapsed), place, relations. Items: description/values, variants/set, then „Woher“ and „Wofür“ as tabs with two areas. Recipe: classification, ingredients, results, sources. Set: piece count and suitability, pieces as result rows (rarity and level), bonuses by threshold. Title: title kind, its sources as result rows. Landmark: chips and place block, the quests there. Area and region: counts, map, region as fact, sub-areas, members as tabs. Instance: level, group size and difficulty as chips, geography in the fact grid, description, bosses and enemies folded beside the interior map, quests, rewards and loot as tabs. One place is a block, two or more are the picker with one map; a short source list keeps the compact „Wo“ without a map, a vendor source row and a filtered list carry none. Tabs appear only from two areas and ship hidden; relation lists keep the parent context and the 5/6 rule.

**Map detail column.** Head with type/title/54-px icon, labelled fact grid (level, quest giver, area, region, type, objectives, LOTRO points), exactly one progress field, then surfaces for description, „Was du tun sollst“, rewards, prerequisites, chain and „Wird vorausgesetzt von“. Links are recognisable as gold links with underline. Map points apply per step, not per objective; „Ziele auf der Karte ansehen“ shows the evidenced points. When the full data is loaded, the objects from the area shards are also supplemented so that description and steps do not remain empty.

**Overview navigation.** The overall map overview builds jump marks from the loaded area tree: regions, the Dunland group and „Weitere Inhalte“. East and West Rohan remain separate map groups under the one region mark Rohan, without their own jump marks. Under the group heads, maps are rendered with preview image and progress: Dunland with overview map and areas, East and West Rohan with their group maps. The maps use `kartenVorschau`/`gelaende.thumbnail` and load lazy like all others. This uses `MQL_GEBIETE`, `knotenFuerKarte` and the already loaded shards; no additional requests arise.

**Filter hierarchy.** The geography filter in the quest finder and map filter is built from the catalogue path `f` (region → area → sub-area) and thus corresponds to the map hierarchy. Four levels remain readable: 18 px indent per level, hanging indent for wrapped labels, a subtle guide line per branch and shortened group prefixes („Die Steppe“ instead of „Ost-Rohan: Die Steppe“). Paths carry `region`, `area` and optionally `teil` (cumulative sub-path). Selection on one level includes the sub-levels; facet counting uses the same `matches` rule. Example: Dunland-Überblick (505) → Dunland (361) → Galtrev/Tâl Methedras.

### 5.11 The MCP endpoint as read API

`POST /mcp` is a read-only, stateless JSON-RPC 2.0 endpoint (Streamable HTTP) and
the only programmatic interface besides the static browser data. It exposes three
tools:

| Tool | Responsibility | Read model |
|---|---|---|
| `search_catalog` | filter and search across entity types | `phpdata/<lang>/mcp-<type>.json` |
| `get_entry` | one entry by type and ID, with objectives only on request | page models plus the type index |
| `plan_travel` | shortest route between stable masters | `phpdata/<lang>/mcp-travel.json` |

**Building blocks.** The indices are written at the end of every language pass in
`tools/build_php_data.py` (`tools/mcp_index.py`, `write_mcp_*`); travel comes from
`daten/reise-<lang>.json`. The endpoint reads those files only: it holds no
session state, writes nothing into the catalogue, and needs no database. Result
limits, type aliases (`giver`, `zone`) and the language rules are part of
`php/src/Mcp.php`.

**Boundaries.** The endpoint is *not* a versioned API contract; see the risk in
[chapter 11](11-risks-and-technical-debt.md). It knows the catalogue, never a
character: progress questions are answered against a local Companion export on
the client side. Usage is counted per day as aggregate counters
(`php/src/McpNutzung.php`, table `llb_mcp_nutzung`: day, tool, language, type,
filter names, result). `llb_mcp_wert` adds independent daily counts of resolved
catalogue values, preferred HTTP language and handshake client family. Neither
table stores query text, raw headers or source identifiers. Handshakes can
repeat and do not measure unique users. The rate limit is a file under `phptmp/`.

**Publication.** The endpoint itself is not gated. The guide pages under
`/de/im-chat/`, `/en/in-chat/`, `/fr/dans-le-chat/`, the start-page block and the
footer links are hidden by `Feature::KI_SEITEN` until the client check is done.
