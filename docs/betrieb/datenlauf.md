# Client data run

The client data run takes a finished game patch from the client's data archives
to the three published places: the [data catalogue](https://github.com/Sirhexalot/lotro-data-catalogue),
the [LOTRO Log Book](https://llb.sirhexalot.de) and the Magic Quest Log plugin.
It runs only when the client actually carries new content, and it reports what
changed before anything is published.

Published stand: **2026-12-16**, schema-3 catalogue build `epic-2026-12-15`
(58 files, data date 2026-12-09), with mission, encounter, task, warband and
reputation-modifier families attached to existing pages. What stays in
`~/.cache` after that run: [cache state](cache-stand.md).

The website went live on 16.12.2026 from commit `63ab144`: build of 133.685
files and 3.672,7 MB under `~/.cache/llb-release/2026-12-16`, live version
`0776c8e4cb`, 133.678 manifest files. The release data came from the frozen
folder `~/.cache/llb-php/release-data-20261216` (`phpdata` core: 22.550 files,
67 sitemaps, 392.640 URLs) and carries the 31 new `detail.*` keys in DE/EN/FR.
The full address sweep before upload was omitted; pre-upload browser checks on
the complete release (`browser_epik.js`, `browser_karten_zahlen.js`) passed,
and targeted live checks confirmed the new sections in DE/EN/FR. The upload
used the parallel path of [upload.md](upload.md) directly (3.336 changed
files, 423,1 MB, eight connections, 3,7 min, 0 errors, per-file size check and
local progress file) in `daten` and `programm`; `assets` stayed unchanged. The
deployment state was then written once with the same merge and all 133.678
manifest files were verified by size on the server (0 missing, 0 different).
The Twig cache was replaced by renaming after a `Directory not empty` race.
The complete live gate passed (27 page, 36 entity, 99 list and 18 redirect
checks, 19 use cases, import, 7 visual references, inventory 392.640 URLs in
68 sitemaps with 0 deviations) and nothing was rolled back. Backups and the
previous manifest stay in `~/.cache/llb-php/release-2026-12-16-backup/`; the
15.12. release remains under `~/.cache/llb-release/current`. Content: mission
facts on 412 quests, task-board facts on 540 quests, reputation modifiers on
69 factions, curated warband profiles over 97 quests and 7 deeds, encounter
facts on 55 instance pages.

The previous release of 15.12.2026 (schema-3 catalogue commit `b662266`, 133.684
files and 3.666,9 MB, live version `7a803d343b`, 133.677 manifest files) used
the same parallel path (14.004 changed files, 2.247,7 MB, 23,7 min, 0 errors),
had all manifest files verified by size and passed the complete live gate
after refreshing three changed visual references; 392.640 URLs in 68 sitemaps.

The release of 14.12.2026 (132.813 files, 3.463,3 MB, live version
`8716ecaeed`, 392.640 URLs) used the same parallel path (6.679 changed files,
423,6 MB, eight connections, 5,5 min) and had its component state confirmed
the same way.

Status as of 11.12.2026. The gate, the catalogue build and the comparison are
built and tested; the export phase below is a reviewed command sheet and has not
yet been run end to end from it. Treat the first run as a supervised run.

## Why a run is not a cron job with a shell script

- The client must have finished downloading and writing. A run that reads the
  archives while the launcher writes them produces a mix of two states.
- A patch can break the DAT decoder. The run must stop, keep the published data
  and say so; there is no automatic rollback after an upload.
- Publishing the website takes the whole working tree, not only the data. A
  release with unrelated unfinished work in it is a bug, not a data run.
- The comparison needs judgement: a renamed German description is not a new
  quest, and a graphics-only patch changes no catalogue entry.

The run is therefore a scheduled OpenChamber session that follows this sheet.

## The two scheduled tasks

| Task | When | What it does |
|---|---|---|
| `LOTRO-Patch-Erinnerung` | daily 18:00 Europe/Berlin | Reminds the author to start the client and load the patch, and prints the archive state (`datenlauf.py stand`) |
| `LOTRO-Datenlauf` | daily 21:00 Europe/Berlin | Its check step runs `pruefen`; without new content no session starts at all |

The check step is `python3 tools/datenlauf.py pruefen` in this repository. Exit 0
starts the session, exit 1 skips it silently, exit 2 is a real error. Both tasks
run inside OpenChamber: with the app closed nothing fires, and a run that needs
a permission decision waits until the app is open again.

## State

`tools/datenlauf.py` compares name, size and modification time of
`client_*.dat*` against `~/.cache/llb-datenlauf/stand.json`, the state of the
last completed run.

```sh
python3 tools/datenlauf.py stand            # human summary
python3 tools/datenlauf.py pruefen          # exit 0 = run, 1 = nothing new
python3 tools/datenlauf.py stand --setzen --notiz "Katalog 2026-12-07"
```

The archives fall into three groups:

- **Inhaltsdaten** – `client_gamelogic.dat`, `client_general.dat`,
  `client_local_{English,DE,FR}.dat`: quests, deeds, items, recipes, vendors,
  texts.
- **Kartenbilder** – `client_map_*`, `client_cell_*`: map pictures and rooms.
- **Grafik** – everything else (`highres`, `mesh`, `sound`, `surface`, `anim`).

A graphics-only patch is reported and stops the run: 02.12.2026 was exactly
that. The grouping is a rule of thumb; the field-level source list is
`lotro-dat-exporter/docs/sources.md`.

## Step 0 – preflight

```sh
cd ~/Developer/Lotro/lotro-log-book
python3 tools/datenlauf.py stand        # says what changed
git status --short                      # nothing unfinished outside the data
```

Stop when the working tree carries unfinished work that the release would ship
(the release takes the whole tree). Stop when `pruefen` reports a client that is
still writing: run `stand` again after a few minutes.

Disk: about 3 GB for the export and 3 GB for the release build; keep 10 GB free.

## Step 1 – inventory and DAT exports

```sh
C="$HOME/Applications/Games/Der Herr der Ringe Online"
D="$HOME/Developer/Lotro/lotro-data"
X="$HOME/Developer/Lotro/lotro-dat-exporter"
RUN=2026-12-09                      # the patch date
```

The inventory is written first and read by nearly every exporter:

```sh
python3 "$X/tools/dat_inventory.py" --client "$C" --output "$D/inventory-$RUN.tsv"
```

Quests, deeds, areas, landmarks, positions:

```sh
mkdir -p "$D/did-positions-$RUN"
python3 "$X/exporters/export_sources.py" --client "$C" --discover \
    --languages en de fr --output "$D/full-dat-en-de-fr-$RUN"
cp "$D/inventory-$RUN.tsv" "$D/full-dat-en-de-fr-$RUN/inventory.tsv"
python3 "$X/exporters/export_positions.py" --client "$C" \
    --output "$D/did-positions-$RUN/positions.jsonl"
python3 "$X/exporters/export_quest_givers.py" --client "$C" \
    --quests "$D/full-dat-en-de-fr-$RUN/quests.json" \
    --output "$D/quest-giver-names.json"
```

Reference tables (they are inputs to every stage, not catalogue files):

```sh
python3 "$X/exporters/export_enums.py" --client "$C" --output "$D/enums/enum-names.json"
python3 "$X/exporters/export_landblocks.py" --client "$C" --output "$D/landblock-areas.json"
python3 "$X/exporters/export_landblock_rooms.py" --client "$C" --output "$D/landblock-rooms.json"
python3 "$X/exporters/export_map_definitions.py" --client "$C" --output "$D/map-definitions.json"
python3 "$X/exporters/export_deed_requirements.py" --client "$C" --output "$D/deed-requirements.json"
```

Item, recipe and reward exports, in this order (the items export reads the
neutral tables the stages before it produce):

```sh
python3 "$X/exporters/export_item_meta.py" --client "$C" --inventory "$D/inventory-$RUN.tsv" \
    --output "$D/items-raw.jsonl"
# items-meta.json is the id list and the metadata the item export reads; it
# comes from the raw dump, never from the previous patch.
( cd "$X" && python3 -m llb.catalogue.item_meta --source "$D/items-raw.jsonl" \
    --output "$D/items-meta.json" )
python3 "$X/exporters/export_item_sets.py" --client "$C" --output "$D/sets-raw.jsonl"
python3 "$X/exporters/export_stats.py" --client "$C" --output "$D/stats-raw.jsonl"
python3 "$X/exporters/export_progressions.py" --client "$C" --inventory "$D/inventory-$RUN.tsv" \
    --output "$D/progressions.json"
python3 -m llb.catalogue.stats --source "$D/stats-raw.jsonl" --output "$D/stats.json"
python3 -m llb.catalogue.item_sets --source "$D/sets-raw.jsonl" --stats "$D/stats.json" \
    --output "$D/item-sets.json"
python3 "$X/exporters/export_item_stats.py" --output "$D/item-stats.json"
python3 "$X/exporters/export_recipes.py" --client "$C" --inventory "$D/inventory-$RUN.tsv" \
    --enums "$D/enums/enum-names.json" --professions "$D/professions-client.json" \
    --languages de en fr --output "$D/rezepte-$RUN"
python3 "$X/exporters/export_professions.py" --source "$D/rezepte-$RUN/recipes.json" \
    --output "$D/professions-client.json"
python3 "$X/exporters/export_items.py" --client "$C" --inventory "$D/inventory-$RUN.tsv" \
    --languages de en fr --output "$D/items-$RUN"
python3 "$X/exporters/export_rewards.py" --client "$C" --export "$D/full-dat-en-de-fr-$RUN" \
    --labels "$HOME/Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore/labels" \
    --languages de en fr --output "$D/rewards-$RUN"
```

`export_professions.py` reads the recipe export, which in turn reads
`professions-client.json`. The first run after a patch therefore still uses the
previous profession file; the next one is correct. The difference is the
profession name text only.

Vendors, barter, chests, instances and the remaining families:

```sh
python3 "$X/exporters/export_barter.py" --client "$C" --inventory "$D/inventory-$RUN.tsv" \
    --output "$D/barter-raw.json"
python3 "$X/exporters/export_vendor_items.py" --client "$C" \
    --lore "$HOME/Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore" \
    --output "$D/vendor-items-$RUN"          # writes vendor-items.json inside
python3 "$X/exporters/export_containers.py" --client "$C" --inventory "$D/inventory-$RUN.tsv" \
    --output "$D/containers-raw.json"
python3 "$X/exporters/export_loot.py" --client "$C" --inventory "$D/inventory-$RUN.tsv" \
    --output "$D/loot-raw.json"
python3 "$X/exporters/export_instance_loots.py" --client "$C" --inventory "$D/inventory-$RUN.tsv" \
    --output "$D/instance-loots-raw.json"
python3 "$X/exporters/export_instance_finder.py" --client "$C" --inventory "$D/inventory-$RUN.tsv" \
    --output "$D/instance-finder.json"
python3 "$X/exporters/export_disenchantments.py" --client "$C" --inventory "$D/inventory-$RUN.tsv" \
    --output "$D/disenchantments-raw.json"
python3 "$X/exporters/export_mobs.py" --client "$C" --inventory "$D/inventory-$RUN.tsv" \
    --output "$D/mobs-raw.json"
python3 "$X/exporters/export_skills.py" --client "$C" --inventory "$D/inventory-$RUN.tsv" \
    --output "$D/skills-raw.json"
python3 "$X/exporters/export_traits.py" --client "$C" --inventory "$D/inventory-$RUN.tsv" \
    --output "$D/traits-raw.json"
python3 "$X/exporters/export_classes.py" --client "$C" --output "$D/classes-raw.json"
python3 "$X/exporters/export_effects.py" --client "$C" --sets "$D/sets-raw.jsonl" \
    --traits "$D/traits-raw.json" --output "$D/effects-raw.json"
python3 "$X/exporters/export_factions.py" --client "$C" --inventory "$D/inventory-$RUN.tsv" \
    --output "$D/factions-raw.json"
python3 "$X/exporters/export_titles.py" --client "$C" --inventory "$D/inventory-$RUN.tsv" \
    --output "$D/titles-raw.json"
python3 "$X/exporters/export_travels.py" --client "$C" --inventory "$D/inventory-$RUN.tsv" \
    --output "$D/travel-raw-$RUN"
cp "$D/travel-raw-$RUN/travel-raw.json" "$D/travel-raw.json"
python3 "$X/exporters/export_map_markers.py" --client "$C" --output "$D/map-markers.json"
python3 "$X/exporters/export_resource_markers.py" --client "$C" --output "$D/resource-markers.json"
```

The site assets that live beside the catalogue (`vendor-items`, icons, item
details, recipe sources) are regenerated by the builders in step 5, not here.

Known gaps in this step, deliberately not papered over:

- **Scoped exports.** `npcs-<date>/raw.jsonl` (occupation titles of vendors) and
  `placed-<date>/raw.jsonl` (deed hunting hints) come from
  `export_sources.py --ids <list>` runs whose id lists are not archived. Without
  them the affected fields stay at the previous patch; nothing else changes.
  Rebuilding them means deriving the ids from the inventory (NPC records for the
  titles, weenie records for the placements) and recording the command.
- **Map pictures.** `client_map_*`/`client_cell_*` changes need
  `hole_karten.py`, `tools/hole_innenkarten.py` and `tools/build_gelaende.py`;
  terrain tiles take hours and are their own confirmed step.
- **Companion files.** `export_rewards.py --labels` and
  `export_vendor_items.py --lore` read LOTRO Companion's lore directory. It is a
  reference input, not the build dependency the old pipeline had.

## Step 2 – the catalogue

```sh
cd ~/Developer/Lotro/lotro-dat-exporter
python3 -m llb.catalogue.all --data "$D" --export "$D/full-dat-en-de-fr-$RUN" --zeigen
python3 -m llb.catalogue.all --data "$D" --export "$D/full-dat-en-de-fr-$RUN" \
    --output "$HOME/.cache/llb-catalogue"
```

`--data` resolves the newest dated directory per input family, so no path in the
code needs editing. `--zeigen` prints what would be read. A full run takes about
1.5 minutes and writes 38 files (~670 MB). `--check` verifies sizes and hashes
against the manifest.

This directory is the one and only catalogue of the run. Every later step reads
it; no generator in step 5 builds it again.

## Step 2b – site assets that sit beside the catalogue

Three inputs are not part of the neutral catalogue but the website reads them,
so they follow the catalogue build:

```sh
python3 "$X/exporters/export_class_stats.py" --client "$C" --output "$D/class-stats.json"
python3 "$X/exporters/export_skill_effects.py" --client "$C" \
    --skills "$D/skills.json" --output "$D/skill-effects.json"
python3 "$X/exporters/export_item_details.py" \
    --items "$D/items-$RUN/items.json" --recipes "$D/rezepte-$RUN/recipes.json" \
    --vendors "$D/vendor-items-$RUN/vendor-items.json" \
    --output "$HOME/Developer/Lotro/lotro-log-book/daten/gegenstand-details.json"
```

`export_item_icons.py` is separate: 152,000 items share a few thousand icons, and
a patch rarely changes them. Run it only when item art changed.

## Step 3 – what changed

```sh
cd ~/Developer/Lotro/lotro-log-book
python3 tools/katalog_diff.py \
    --alt ~/Developer/Lotro/lotro-data-catalogue/<letzter Build> \
    --neu "$HOME/.cache/llb-catalogue" \
    --markdown "$HOME/.cache/llb-datenlauf/$RUN-diff.md" \
    --json "$HOME/.cache/llb-datenlauf/$RUN-diff.json"
```

Exit code 0 means something changed, 1 means the two builds agree. The report
counts added, removed and changed records per family, names the additions and
lists which fields moved. This is the answer to „was ist dazugekommen?" — the
raw `diff.json` of `tools/update_data.py` compares against a baseline of mixed
export dates and is no replacement.

If nothing but names moved, decide with the author whether the run publishes.

## Step 4 – the data catalogue

```sh
cd ~/Developer/Lotro/lotro-dat-exporter
python3 tools/pack_dataset.py --source "$HOME/.cache/llb-catalogue" --date "$RUN"
cd ../lotro-data-catalogue && git add -A && git commit -m "Build $RUN" && git push
```

The plugin reads this repository, so it must be pushed before step 6.

## Step 5 – the website

The generator chain follows `AGENTS.md` under *Build, preview and tests*; the
patched inputs are passed explicitly where a generator still pins a date (the
export for the recipe and reward builders, the reward export itself).

The neutral catalogue of step 2 is the only deed source. The language loop below
builds the deed data with `--art taten`; `tools/build_taten_daten.py` is not part
of the run. It used to rebuild the shared catalogue from inputs pinned to
03.11./07.12., and on 11.12.2026 it replaced the 09.12. build: 9.051 instead of
9.056 unique landscape quests, moved quest paths, a wrong epic assignment. The
script now writes no catalogue unless `--neu-bauen` is given, and then refuses
when the catalogue on disk is newer than the inputs it resolved.

For an isolated release, point `LLB_CATALOGUE` to the frozen neutral catalogue
for every stage, including the title and PHP builds. Generate the matching Lua
catalogues from the same export for the reward, reputation and search builders;
run Lua readers with `../MagicQuestLog/.venv/bin/python` (`lupa.lua51`). Pass an
empty or missing `--fortschritt` path to `build_daten.py`. When refreshing
`gegenstand-details.json`, pass the previously published equipment IDs with
`export_item_details.py --ids`: an unrestricted equipment export acts as a new
source in `build_items.py` and adds items without a documented way to obtain them.
Build PHP data and labels into the same isolated directory, using a copy of the
previous sitemap state, and point `LLB_DATA` at it for the tests.

**The Lua catalogues stand beside the neutral one, not inside it.** `build_referenz.py`
still reads `Quests_<sprache>.lua`, `Deeds_<sprache>.lua` and
`QuestDetails_<sprache>_<n>.lua` from the directory `LLB_CATALOGUE` names, but
the published catalogue repository ships no Lua. Since the schema-2 area
migration `build_belohnungen.py` and `build_suche.py` read the prepared web
rows (`daten/quests-<sprache>.json`, `daten/taten-<sprache>.json`) and
`catalogue-details-<sprache>.json`; the Lua reader remains only as a legacy
fallback. Write the Lua files from the same frozen catalogue into a directory of
their own and have the run point at an assembly that links both, so the frozen
catalogue stays untouched:

```sh
X="$HOME/Developer/Lotro/lotro-dat-exporter"
LUA="$HOME/.cache/llb-php/lua-$RUN"
FARM="$HOME/.cache/llb-php/datenlauf-lua-$RUN"
(cd "$X" && python3 -m llb.writers.lua_writer --catalogue "$KAT" --output "$LUA")
mkdir -p "$FARM"
ln -sf "$KAT"/*.json "$FARM"/
ln -sf "$LUA"/*.lua "$FARM"/
export LLB_CATALOGUE="$FARM"
```

The chain below builds the whole site data from that catalogue. `tools/build_texte.py`
keeps the wording catalogue `i18n/<sprache>.json` current (`--js` regenerates the
two browser assets when words changed); `tools/build_gegenstand_erkennung.py`
rebuilds the recognition base `daten/gegenstand-erkennung.json` and its shards
after `build_gegenstandssuche.py`, because the finder payload is one of its inputs;
`tools/build_php_labels.py` copies `labels.json` **and** `i18n/<sprache>.json`
into the PHP data directory, which `tests/test_texte_i18n.py` compares against
the repository.

```sh
cd ~/Developer/Lotro/lotro-log-book
python3 tools/build_texte.py --js
for s in de en fr; do
  python3 build_daten.py --sprache $s --katalog "$KAT" --fortschritt /nonexistent
  python3 build_daten.py --sprache $s --art taten --katalog "$KAT" --fortschritt /nonexistent
  python3 build_rezepte.py --sprache $s
  python3 build_belohnungen.py --sprache $s --katalog "$KAT" \
      --export "$D/full-dat-en-de-fr-$RUN" --rewards "$D/rewards-$RUN"
done
python3 build_titel.py
python3 build_items.py
python3 build_gegenstandssuche.py
python3 tools/build_gegenstand_erkennung.py
../MagicQuestLog/.venv/bin/python build_referenz.py
python3 build_notizen.py && python3 build_vorkommen.py
python3 build_suche.py --katalog "$KAT"
python3 tools/build_gebiete.py && python3 tools/build_epik.py
python3 tools/build_truhen.py && python3 tools/build_tauschwaren.py
python3 tools/build_npc_identitaeten.py && python3 build_auftraggeber.py
python3 tools/build_haendler.py && python3 tools/build_haendler_karte.py
python3 tools/build_landmarken.py --katalog "$KAT"
python3 tools/build_fraktionen.py && python3 tools/build_instanzen.py --katalog "$KAT/instances.json"
python3 tools/build_klassen_guides.py && python3 tools/build_class_data.py
python3 tools/build_ratwerte.py && python3 tools/build_rat_sets.py
python3 tools/build_reise_orte.py && python3 tools/travel_export.py --ziel daten && python3 build_reise.py
python3 tools/build_reittiere.py --katalog "$KAT"
python3 tools/build_hobbys.py --katalog "$KAT" && python3 tools/build_berufe_guides.py --katalog "$KAT"
python3 tools/build_housing.py --katalog "$KAT" && python3 build_icons.py
python3 tools/build_kartenebenen.py
python3 tools/build_php_data.py --ziel "$HOME/.cache/llb-php/phpdata" --sprache alle \
    --sitemap-state "$HOME/.cache/llb-php/sitemap-state.json.gz"
python3 tools/build_php_labels.py --ziel "$HOME/.cache/llb-php/phpdata/labels.json"
python3 tools/veroeffentlichen.py --ziel "$HOME/.cache/llb-release/current" \
    --daten "$HOME/.cache/llb-php/phpdata" --upload
```

The two checks that pin these steps: `python3 -m unittest tests.test_gegenstand_erkennung`
(finder payload ⊆ recognition base) and `LLB_PHP_DATA=… python3 -m unittest
tests.test_texte_i18n` (the PHP copy equals `i18n/`). Run them against the data
directory the run wrote, not against a stale `phpdata/`.

`veroeffentlichen.py` builds the release, uploads it, clears the Twig cache and
runs the live gate. It refuses to start without `--upload`. The full address run
(`--adresspruefung`) belongs to a run that moved catalogue data or routing, which
this one does.

Before the upload: start the local preview, look at one changed quest, item and
map in DE/EN/FR. The live gate runs after the upload, so a defect is public for
its duration; a target check is cheap.

## Step 6 – the plugin

```sh
cd ~/Developer/Lotro/MagicQuestLog
tools/rebuild-from-catalogue.command "$RUN"
ls -d plugin/MagicQuestLog/.mql-build-*        # leftovers double the archive
python3 tools/make_release.py
```

The archive lands in `dist/MagicQuestLog-<version>.zip`. Uploading it to
LOTROInterface (`downloads/editfile.php?id=1346`) is a web form with login and
staff approval; it stays a manual step. The description text for the upload is
`packaging/lotrointerface.bbcode`.

## Step 7 – close the run

```sh
cd ~/Developer/Lotro/lotro-log-book
python3 tools/datenlauf.py stand --setzen --notiz "Katalog $RUN"
```

Report to the author: the diff counts, what was published where, what stayed out
and why, and the state line. Only a run that reaches this point has consumed the
client state.

## Stop conditions

- The client changed while reading (`export_sources` and `update_data` refuse to
  mix states).
- A stage fails. Nothing is published; the published data stays as it is.
- The working tree carries unfinished work from another session.
- A generator refuses to write because a newer state is already on disk
  (`tools/build_taten_daten.py` with a catalogue newer than its inputs): keep the
  newer state and find out where it came from instead of forcing a rebuild.
- The diff is names only and the author says no.
- The release check refuses a missing file (`build_release.py::pruefen`).
- Any upload step fails: stop, report, do not retry blindly — the upload
  compares hashes and resumes, but a half release needs eyes.
