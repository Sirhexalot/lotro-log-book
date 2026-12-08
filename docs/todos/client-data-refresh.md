# Client data refresh: adoption checks

The 22 November patch was exported separately under
`~/.cache/llb-data-update-20261122-verified/` using `tools/update_data.py`.
The active catalogue and game plugin were not updated. Of that run only
`~/.cache/llb-data-update-20261122-raw/diff.json` survives today; the exported
records and `catalogue/` were deleted after the recipes and items were adopted.

## Adopted on 25.11.2026: recipes and items

Two families are published; the catalogue (quests, deeds, positions) is not.

- **Recipes** from `recipes/recipes.json` of the export, filtered by the four
  withheld IDs below into `~/.cache/llb-adopt-20261122/recipes.json`:
  `build_rezepte.py --sprache <de|en|fr> --quelle <filtered> --ziel web`.
  7 924 → 7 926 recipes in every language, i.e. exactly `7007764C` and
  `700777B8`. 50 German rows changed, mostly the result-item names that follow
  from the item export (e.g. „Teak-Brett" → „Teakbrett").
- **Items** from `items/items.json` of the export:
  `LLB_REZEPTE_EXPORT=<filtered> LLB_ITEM_EXPORT=<export>/items/items.json
  python3 build_items.py` (the two environment variables were added for this
  run; the defaults still point at the 06.11./08.11. exports). 22 records
  changed, 10 of them German names — the `n.de` corrections from `diff.json`.
  The four result items of the withheld recipes (`70076B37`, `70076B3E`,
  `70076B42`, `70076B58`) were removed again, so no German-only item page
  appears.
- `tools/build_php_data.py --sprache alle` rebuilt the whole PHP data
  (18 041 files); the release was uploaded as the `daten` component (1 113
  files, 189.6 MB) and checked live: the two recipes answer 200 in DE/EN/FR,
  the withheld recipe and the withheld title 404, `70070BD9` shows „Teakbrett".

## Catalogue: quests, deeds and the 13 objective coordinates

The plugin catalogues are regenerated from the same export, but into a scratch
directory — the plugin checkout stays untouched:

    cd lotro-dat-exporter && python3 -m llb.catalogue \
      --export ~/.cache/llb-data-update-20261122-verified/catalogue \
      --enums <source-exporter>/enums/enum-names.json \
      --lore "<Companion>/app/data/lore" \
      --landblocks "<Companion>/app/data/lore/landblocks.xml" \
      --did-positions <source-exporter>/did-positions-2026-11-03/positions.jsonl \
      --placed-entities <source-exporter>/placed-2026-11-03/raw.jsonl \
      --npcs <source-exporter>/npcs-2026-11-03 \
      --rewards ~/.cache/llb-data-update-20261122-verified/rewards/rewards.json \
      --output ~/.cache/llb-adopt-20261122/lua2

The three auxiliary families (positions, placed entities, NPCs) are the 03.11
snapshot: the 22.11 run did not export them, and the client DATs are unchanged
since 22.11, so a re-export would give the same rows. Without them the deeds
lose `h`, `lat`, `lon`, `map`, `rw`, `species`, `step` and `territory` — the
first attempt produced a 3.8 MB `Deeds_de.lua` instead of 6.8 MB and was
discarded.

The only field the build cannot fill is `map`, the MoorMap map number for the
plugin's "Show in MoorMap" button: MoorMap is not installed, so the numbers are
not derivable. The website does not use them; a plugin release would have to
merge them from the previous `Data/` files.

`build_daten.py --sprache <de|en|fr> [--art taten] --katalog <scratch>/Quests_<sprache>.lua`
then writes `web/daten-*.js`. Measured against the live state: 74 quests and 13
deeds change in German, 23 quests and 11 deeds in English and French. The 13
reviewed records are all among them and change in `t`, the objective positions
(e.g. `700715A7` moves from -63.09507 to -63.09576 on map 268454945).

`~/.cache/llb-php-candidate-92vrxog0/` (the 22.11 candidate with its
`review.json`) was deleted on 25.11. as superseded; the evidence for the 13
records now lives in `diff.json` (`locations`) and in this file.
- The remaining checkboxes below (withheld recipes and title, Golwen mission,
  Rhûn labels, source families not covered) are unchanged.

- [x] Read the four result IDs and the Nan Ogol reward title directly from
  the updated DATs. A targeted DE/EN/FR export and separate EN and FR runs
  confirm that the decoder returns only German names for these IDs. The
  four result IDs are absent from the Companion `items.xml` input that
  defines the scope of the full item export; they are not absent from the DATs.
- [ ] Keep recipes `70076B3C`, `70076B49`, `70076B4A`, `70076B52` and title
  `70075B12` out of the all-language candidate pending verified EN/FR names.
  The banquet (`70076B52`) also uses the other three affected results as
  ingredients. For `7007764C` and `700777B8`, the result and every exported
  ingredient have names in all three languages and exist in the current item
  model.
- [x] Build recipe-only candidate data for DE/EN/FR in
  `~/.cache/llb-recipe-audit.Pqqz1e/` with the four unresolved recipes
  excluded. Verify that both remaining new recipes are present and all
  their item targets have page models in each language. Rendered recipe
  pages and links still need to be checked in the full candidate build.
- [x] Review the map diff against the old web model and the DAT position records.
  The test candidate changes only the objective coordinates of 12 quests and
  one deed: two Kighân quests (`700715A7`, `70073DAD`), seven variants of
  „Aus der Asche erhebt sich die Tugend“ (`700749BE`–`700749C4`), three Nan Ogol
  quests (`700761A0`, `70077611`, `700776EE`) and „Schätze des Agarnaith“
  (`7004ADE6`). The objective/condition IDs, target IDs, game regions and map
  bounds support the changes. The map frames and hierarchy stay untouched.
- [ ] Keep the existing public position for the Golwen mission (`70075E88`):
  the changed DAT record is a named mission hotspot without a target ID;
  there is no independent evidence for placing it on the public map.
  Keep `Rhûn` on the four affected German maps (`268455274`, `268455278`,
  `268455280`, `268455287`): `Äußeres Mordor` is evidenced for area `70074545`,
  not for the region labels of those maps. Raw position changes that do not
  resolve to a verified public objective pin are not imported.
- [ ] Refresh or explicitly retain the source families not covered by this
  pass, including factions, NPCs/vendors, chest loot, resources, travel and
  map art. No raw-export count establishes that these are unchanged.
- [x] Build the isolated DE/EN/FR PHP candidate in
  `~/.cache/llb-php-candidate-92vrxog0/`. The search and recipe indexes contain
  exactly the two approved additions, and the map shards agree with the
  PHP objective data on all 13 patched records in every language.
  `review.json` lists the affected IDs, before/after coordinates, and evidence.
  The active data, map hierarchy, and withheld recipes/title stay unchanged.
- [x] Verify rendered pages on that candidate in DE/EN/FR: global search →
  crafting list → recipe page, all 36 ingredient/result link checks (HTTP 200)
  and the link from each result back to its recipe. All four withheld recipe
  IDs and the withheld title return 404 in each language. The epic files are
  byte-identical to the active files; volumes, books, chapter details and map
  markers work on desktop and mobile in all three languages. The full German
  epic browser regression and 15 update/item model tests passed.
- [ ] Review the isolated candidate before replacing the active data.
  Publication is separate and requires an explicit request.

## 02.12.2026 patch: sampled check, no new content

The Wednesday patch (client exe 02.12. 18:43, DATs 02.12. 19:05) is a graphics
patch. Against the archived sizes of the 22.11. snapshot only two archives
grew: `client_highres_aux_3.datx` (+17.8 MB) and `client_mesh_aux_1.datx`
(+3.1 MB). `client_gamelogic.dat`, `client_general.dat` and all three language
archives kept their exact size, so no new quest, deed, item or label text was
added. The shipped `delta-lotro-dat-utils-11.13.jar` (build of 01.11., the
version the Companion repos pin) still opens the new archives, DAT pack
version 112; `delta-lotro-dat-utils` is not published on Maven Central.

Sampled export on 04.12.2026, scripts in
`~/Developer/Lotro/lotro-data`:

    export_sources.py --ids ~/.cache/llb-probe-20261204-ids.txt \
      --languages de en fr --output ~/.cache/llb-probe-20261204
    export_items.py --limit 40 --languages de en fr \
      --output ~/.cache/llb-probe-items-20261204

- 933 records (633 quests, 300 deeds), sampled from the published catalogue
  plus every record the 22.11. diff flagged in a description, compared field by
  field with `full-dat-en-de-fr-2026-11-03`: **9 differ, and all 9 carry
  exactly the fields the 22.11. run reported** (German `Quest_Description`,
  two quest-logic records). Nothing beyond the 22.11. diff.
- 40 items compared with `items-2026-11-08/items.json`: **0 differences**.
- The remaining visible gap is therefore the unadopted 22.11. catalogue, not a
  new patch. No data update was run; the withheld recipes, the withheld title
  and the catalogue decision stay open.

## 07.12.2026: stale inventory, items and one recipe

The comparison against the published site (`tools/filter_vergleich.py`,
`tools/filter_vergleich_finder.py`, `tools/relation_vergleich.py`) found four
portrait frames without a page and one recipe that live still serves. Cause was
the export's `inventory.tsv` from 03.11.: the client now holds 482 archive
entries that the inventory did not know (among them the frames `70077BDB` to
`70077BDE`, class 796, and the recipe `7007764C`).

- **Items re-exported** from a fresh inventory
  (`~/.cache/llb-inventory-2026-12-07.tsv`) through
  `exporters/export_item_meta.py` → `llb.catalogue.item_meta` →
  `exporters/export_items.py` into `lotro-data/items-2026-12-07/`: 152,196
  items instead of 152,088, the frames among them. The frames get no page: an
  item without a vendor, reward, recipe or resource stays out of the finder,
  the search and the pages (see "Data sources and limits"); they are however
  in the recognition base, so an imported frame can be identified again. Live
  still shows them from the older pipeline.
- **Deeds placed by the map tree:** 50 deeds and one quest sat in "Ohne Gebiet"
  only because their category names a place the client's area records do not
  carry (`March of the King`, `Yondershire`, `North Ithilien`, `Frostbluff`).
  `llb.catalogue.build` now falls back to the map tree and places them under
  their region; no entry lost a place and none moved. The 104 deeds filed under
  `Draugardh` stay without a place: that map belongs to client region 6 (Rhûn),
  which has no overview map, and its parent link to Mordor would file them in
  the wrong region. A first attempt did exactly that (Mordor grew by 132) and
  was withdrawn. The deed filter therefore still shows four Draugardh deeds
  without a place, and Mordor shows 354 instead of the 308 the published site
  counts — the difference is the 46 deeds that now have their evidenced region
  and had none before.
- **Recipes closed:** `exporters/export_recipes.py` no longer reads the
  Companion lore directory. Its tier and category labels come from
  `enums/enum-names.json` (`CraftTier`, `CraftingUICategory`, both tables added
  to the enum export) and its profession names from
  `professions-client.json`, cleaned of the client's grammar tags; the vocations
  get their names from `CraftVocation_Name`. Exported as
  `lotro-data/rezepte-2026-12-07`: 7,930 recipes, the 7,925 existing ones
  unchanged, five new Cook recipes of tier 16 („Luxuriöse Khemozêl-Mahlzeit"
  among them) and 15,047 items. The published site still counts 7,926 because
  it predates those four client recipes.
- **Reward rows closed:** the reward export from 06.11. predated the client
  update, so four quests lost the portrait frames they hand out. Re-exported as
  `lotro-data/rewards-2026-12-07` (6,905 reward items, +4) and read by the
  catalogue, the title build and the site's reward build; the list now shows
  6,568 entries like the published site, and the four frames have a page again
  because a quest hands them out. Two findings on the way: `build_belohnungen.py`
  defaulted to the plugin's shipped Lua, so a catalogue rebuild never reached
  the reward list (the default is the neutral catalogue now), and the catalogue
  build runs with `--no-lua`, which left that Lua stale in the cache — a Lua
  refresh was needed once.

## 08.12.2026: gate, catalogue inputs and build comparison

The automation of this work is prepared; the first run through it is still
supervised.

- `tools/datenlauf.py` holds the client archive state and decides whether a run
  is worth starting. Graphics-only patches (02.12. was one) stop it with a
  sentence instead of an hour of work. State: `~/.cache/llb-datenlauf/stand.json`,
  set once for the current client (patch 02.12.2026, catalogue 2026-12-07).
- `tools/katalog_diff.py` compares two finished catalogue builds, plain or
  gzipped. Checked against the published `2026-12-07` build: no differences, 5
  seconds for all eleven families.
- `llb.catalogue.all` takes `--data`/`--export` and resolves the newest dated
  directory per input family (export, NPCs, positions, placed entities, rewards,
  recipes, items, vendor stock, barter). A full rebuild from these inputs
  reproduced the active 2026-12-07 catalogue record for record.
- `docs/betrieb/datenlauf.md` is the ordered run sheet; the two OpenChamber tasks
  (18:00 reminder, 21:00 gated run) follow it.

Open in that sheet: the scoped `export_sources --ids` runs behind
`npcs-<date>/raw.jsonl` (vendor occupation titles) and `placed-<date>/raw.jsonl`
(deed hunting hints) have no archived id lists, so a patch keeps those fields at
the previous state until the lists are rebuilt from the inventory. Map pictures
and terrain stay a separate confirmed step.

## 08.12.2026: the first patch through the new sheet

Client patch of 08.12.2026 18:54. The run followed `docs/betrieb/datenlauf.md`
end to end for the first time; three things came up.

- `export_traits.py` still required `--libraries` (a leftover from the Java
  reader) and stopped the sheet at that line. The flag is optional now.
- The sheet missed `llb.catalogue.item_meta`: without it `export_items.py` reads
  the id list of the previous patch and writes 108 items fewer, all of them
  named in the diff as removed. The step is in the sheet now.
- `tools/katalog_diff.py` crashed while writing its markdown report
  (`for titel, _ in gewaehlt` on three-tuples). Fixed; the report was written.

The build itself is small: one new deed (Frame: Season of Anguish Frame), six
new titles (Nan Ogol, the Leidbringer/Benevolent lineage, the royal-court set),
262 items with new names or descriptions, 8 vendors with new places, 11 quests
with changed paths or daily flags. Published as `2026-12-08` in
lotro-data-catalogue; the website follows in its own step.
