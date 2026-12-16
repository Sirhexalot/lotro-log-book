# Catalogue enrichment on existing pages (16.12.2026)

The neutral schema-3 catalogue (16.12.2026 build) carries four additional
families: mission templates, encounter templates, reputation modifiers, task
records and the curated warband family. The website consumes them as facts of
the existing entities; it does not create new entity lists, IDs or areas.

## Missions and encounter facts

The catalogue files are `missions.json` (415 records, 412 visible after
`hidden` filtering) and `encounters.json` (1,579 templates, 11 hidden). All
412 visible mission records point to a visible quest through `quest`; the
website attaches their facts to that quest. All 167 rows of `instances.json`
match exactly one visible finder encounter by client ID. The four further
visible finder templates in `encounters.json` are not part of the explicit
finder selection in `instances.json` and stay out of the instance list.

- `build_daten.py` attaches `mission` to the quest record: localised
  description, scaling `levels`, `max_players`, `group_sizes`,
  `difficulty_tiers`, `delving_eligible`, `repeatable`, `daily_reset`,
  `requires` and the resolved monster `loot` rows.
- `tools/build_instanzen.py` attaches `encounter` to matching instance rows:
  `featured_instance` (weekly instance quests), `random_bestowal_quests` and
  `epic_quest`.
- The 412 mission quest pages show a **Mission** surface (`id="mission"`) with
  the differing mission description, facts and linked mission loot. The 167
  existing instance pages show the matching encounter quests in the facts grid
  (weekly instance, random quests, epic quest). Quest names are resolved only
  when the target is in the published quest catalogue.
- No new encounter list is built. `private_instance` templates remain where
  they already are (quest context), and the four non-selection templates stay
  out. Counts are never summed across template kinds; the finder still lists
  its 167 explicit rows.
- `build_karten_kurz.py` keeps the existing map payload unchanged; mission and
  task facts travel in `daten/quests-<lang>.json` and `web/daten-<lang>.js`
  for the PHP page models.

## Reputation modifiers on faction pages

`reputation-modifiers.json` contains 69 modifiers linked to 69 factions, with
221 tier steps in total. All 69 linked factions already exist in the site's
112-faction stock. `tools/build_fraktionen.py` reads `factions` and
`modifiers` and adds a `modifier` object per faction (localised name and
description, `vip_exclusive`, numeric tier steps). It reads the catalogue
directory from `--katalog` or `LLB_CATALOGUE`.

The faction page keeps its existing tier ladder and reputation sources
unchanged and adds a separate **Rufbonus** block (`id="rufbonus"`) with the
modifier name, description, the VIP-exclusive note and the tier bonuses
(`Stufe 6: +17,5 %`, English `Tier 6: +17.5%`, French
`Palier 6 : +17,5 %`). The client's `high_water_property` is not shown and no
reputation point threshold is derived.

## Task board data on quest pages

`tasks.json` contains 551 records, all quest records in the catalogue. The
existing quest data drops the 11 hidden/placeholder tasks, leaving 540 visible
task quests at their existing quest IDs and URLs. `build_daten.py` attaches a
compact localised `task` object by ID:

- `hand_in` (item id, count, localised name),
- `faction` (hex faction id, reputation tier, localised name),
- `max_times` (`-1` unlimited; a positive value is a limit; other negative
  sentinels are not interpreted),
- `level` when present,
- `objectives` extracted from the client's board objective block.

The existing quest page adds an **Aufgabenbrett** surface
(`id="aufgabenbrett"`) with the objective text, hand-in rows (linked only when
the item has a page), faction link, level and repeatability. `hand_in` items
without a catalogue page stay as plain text. The task-board topic filter now
recognises both the old localised category label and the neutral
`topic=task`/category 112, so all 540 visible tasks can be found through the
existing finder and map topic; there is still no separate task-board entity
list.

## Warband profiles on quest and deed pages

`warbands.json` has 84 curated warbands over 97 quests and 7 deeds. The
existing list index remains unchanged (104 rows: 97 quests, 7 deeds; no leader
name or group id in rows). `tools/kampfgruppen.py::profile()` resolves the
additional facts for existing quest/deed pages:

- localised `title`, `description`,
- `group` as localised labels (`Schlachtzug`, `Gemeinschaft`,
  `Kleine Gemeinschaft` and EN/FR counterparts),
- `loot` rows (item id, count, localised name) with item-page links where the
  item exists,
- localised `path` resolved from the catalogue area tree, and `places` as
  coordinates,
- `repeatable`, `daily_reset`, `retry_seconds` (shown as a formatted
  cooldown), `min_level`, `reputation` and the existing quest/deed links.

`tools/build_php_data.py::warband_seiten()` adds `profile` next to the
existing `kuratiert` data; `kuratiert()` keeps its previous return shape.
Quest pages show the profile in a **Kampfgruppe** surface
(`id="kampfgruppe"`) before the context tabs, while the existing context row
(leader spoiler rule, daily reset, reputation, deed link) stays intact. Deed
pages keep their existing `warband_quests` links. Descriptions, loot and
cooldown are omitted when the client states them absent; nothing is invented.

## Checks

`tests/test_datenanreicherung.py` checks the built web data, the PHP page
models and raw PHP rendering for the new surfaces in German (the underlying
builders are language-neutral; the templates use the same keys in DE/EN/FR).
`tests/test_instanz_seite.py` covers the encounter blocks synthetically,
`tests/test_questfinder.js` covers task-board recognition with `topic=task`
without the old section label and `tests/test_filterbereiche.py` covers the
`tb` row flag. Existing instance, faction, warband and quest tests remain the
regression guard for the unchanged lists and URLs.
