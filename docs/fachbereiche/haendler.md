# Vendors and barter vendors

A vendor is an NPC where one gets something. Two sources provide the
entries, and both belong in the same catalogue:

| Kind | Source | Count |
|---|---|---|
| Vendor (sells) | `vendor-items-2026-11-08/vendor-items.json` | 1.199 |
| Vendor and barter vendor | the same file, additionally in the client barter export | 269 |
| Barter vendor (barter only) | the client barter export, no entry in the vendor export | 817 |

Together 2.285 entries in `daten/haendler.json`. Their offers (price → goods)
come from the neutral barter export (`barters.xml` only as a fallback): 42.635
offers at 3.468 profiles, with prices named in DE/EN/FR from the client. A price
that rises with the level keeps its curve and is shown as "price rises with
level" instead of a wrong number. `build_haendler.py` writes
them, `tools/vendor_viewmodel.py` and `php/src/Vendors.php` make pages out of
them under `/de/haendler/<ID>/`, `/en/vendor/`, `/fr/marchand/`.

**The test server is no source (02.12.2026):** Every client ships the
Bullroarer test areas — the Eyes and Guard Tavern („Gasthaus Zum Wachsamen
Auge“) and the areas „Test“ and „Mount Test Area“ — but only the test server
opens them. Its NPCs are developer and test characters that sell endgame gear
for test currencies. `tools/zonen.py` names their client ids in `TESTORTE`
(one area, two tavern rooms, two test areas; `geoAreas.xml`/`dungeons.xml`) and
`anreichern()` marks a place that resolves to one of them. `build_haendler.py`,
`build_auftraggeber.py` and `tools/build_landmarken.py` drop marked places. A
copy of a real NPC keeps its page and loses only the tavern place (Orion, the
metalsmith, **Relikt von Umbar**); a QA NPC without another place disappears
(Edgecase, Squidtank), because `TESTHAENDLER` names them. A barter row whose
counter has no catalogue page is not shown on the item page
(`tools/php_viewmodel.py`). The ids are language-neutral, so the rule holds in
DE/EN/FR. Test: `tests/test_haendler_spielwelt.py`.

## Identifiers

Page addresses require **eight hex characters**; `Catalogue::isValidId` accepts
nothing else for vendors. The item export writes the NPC identifier
decimal (`1879175294`), the labels file keys it the same way. `build_haendler.py`
therefore converts once into `%08X` (`7001F07E`) and remembers the decimal
form only for the label match. `php_viewmodel.py` does the same conversion
before it links a barter row to a vendor page.

## What a page shows

- Name in DE/EN/FR from `lore/labels/<sprache>/npc.xml`.
- Type: „Händler“, „Tauschhändler“ or „Händler und Tauschhändler“.
- **The same NPC on its quest-giver page (09.12.2026).** When the game ID has a
  quest-giver page, the page links „Vergibt Aufgaben“. The join is the ID, never
  the name (442 vendors). An occupation title comes from the NPC identity and
  therefore shows without the export's `[mn]` name tags ("Gastwirt", not
  "Gastwirt[mn]"); a pure barterer keeps an empty occupation when the client
  states none. Namesakes stay separate pages and appear in their own
  cross-reference list with occupation, place, vendor type and stock count.
- **Only a regular placement is a place (09.12.2026).** `build_haendler.py` keeps
  a recorded place only when the NPC identity proves it as a landscape
  placement outside an instance; a place recorded only in a content-layer
  variant drops out, and a vendor without a regular place keeps none (40
  vendors, 118 places). The rule and its source are in
  [`npc-identitaeten.md`](npc-identitaeten.md); layers are never shown or
  filtered. 2,193 of 2,293 vendors keep at least one place.
- **One place, no tabs (26.11.2026):** a vendor with exactly one place shows its
  details left and that place right in the shared 7/5 overview grid; the stock
  follows full width below. The details are the shared fact grid (occupation,
  vendor type, stock count) under the heading „Händlerangaben“. Only two or more
  places keep the **two tabs** „Wo“ and „Was“ with their counts (places, goods),
  from the shared tab component (`components/reiter.twig`, `reiter.css`,
  `reiter.js`); the bar is labelled „Händlerangaben“ and names the tab group, not
  the vendor. Bar and panels are siblings so that `reiter.css` can frame the
  panel; no page carries tab or panel styling of its own. A vendor with only one
  of the two sections shows no tab bar and frames that section with `llb-flaeche`
  instead.
- „Wo“ shows **one** map for the picked place and a compact list of every known
  place (region › area, coordinates, map and route links); picking a row swaps
  map and pin. Nine places no longer mean nine stacked map pictures. A row
  without a map image is a statement, not a button: it carries no pointer and no
  hover, because there is nothing to swap. The same holds for a vendor with only
  **one** picture (507 of them): that picture is already on screen, so the row
  stays plain instead of looking clickable (23.11.2026).
- „Was“: the sold goods with the shared item filter, then the barter table.
  Barter rows use the catalogue row (icon, name, price and quality, item level)
  and reuse the filter UI with **level range, quality, barter list** and search.
  The offers arrive as compact rows (goods id, list, price, amount); name,
  level, quality and icon come from the item index the page already loads, so
  1,188 offers stay around 40 KB.

### Every sold good stands on the page (11.12.2026)

`build_haendler.py` used to keep only those sold goods that have an item page
(`daten/items.json`); a vendor's page therefore counted 2 goods where the client
names 6 (Adela Topper `7001F05B` and Aessoneth `70016BEB` sell the same six
rations, of which only two have a page). A vendor reference alone does not
create an item page in `build_items.py` — a good only a vendor sells stays
outside the finder — so the page has to carry the rest by name.

- The stock now keeps **every** good the client names. A good without a page
  gets its client name, item level and wear requirement in `soldGoods` in
  `daten/haendler.json`, cleaned with `itemnamen.sauberer_name` from the neutral
  `items.json` (7.067 goods at 1.393 vendors). `tools/vendor_viewmodel.py`
  writes the row with `url: null`, and `php/templates/vendors/detail.twig`
  renders it as a plain row: same `gs-zeile` grid, name and level, no link. The
  heading counts every row, so the page names 6 goods for those two vendors.
- The shared item filter reads the item index, which knows only goods with a
  page. It therefore mounts **only when every sold good has a page**; otherwise
  the page keeps the complete plain list instead of silently dropping rows.
- `ml_min`/`ml_levels` of the list index take the wear requirement from
  `soldGoods` where the item page is missing, so "Ware ab Stufe" also covers
  those goods.

### Buys items (11.12.2026)

The client marks a vendor that buys goods from the player with
`Vendor_BuysItems == 1` (1.337 of 17.560 NPC records). The neutral vendor
catalogue carries no such field, and the value is not derivable from a stock or
a barter offer.

- `tools/build_npc_identitaeten.py` reads the flag from the newest full
  `npcs-<date>/raw.jsonl` (the same property set that supplies the inanimate
  flag) and stores `buys: true` in `daten/npc-identitaeten.json` (1.295 NPCs;
  `--kaufquelle` overrides the file, `LLB_NPCS_RAW` the environment).
- `build_haendler.py` copies it to the vendor entry, `vendor_viewmodel.py`
  exposes `buys`, and the page prints the note row „Kauft Gegenstände an.“ /
  „Buys items.“ / „Achète des objets.“ (`vendors.buys` in `i18n/`).
- An absent property says nothing: the line is left out rather than shown as
  „no“. The flag is never derived from the stock or the barter offers.

- Without JavaScript the first 50 offers remain readable, with a note that the
  filter needs JavaScript.
- **The list filters goods by level range** (`from`/`to`): a vendor stays when at
  least one of its goods has a minimum level inside the band. The explicit range
  wins over the „Ware für meine Stufe“ shortcut. The list sorts by name or by
  stock level (`sort=stufe`, lowest goods level first, vendors without one last).
- **The list filter has two groups only.** „Normale Händler“ contains every
  vendor that sells (1.469), „Tauschhändler“ every vendor that barters (1.088);
  a vendor that does both is counted in both. There is no third category –
  it said nothing about what the page offers.
- Location and map only if `did-positions` knows a position.
- **Place from the landblocks (23.11.2026).** Every position in the geo export
  carries a landblock (region, block X, block Y) and a cell. `landblocks.xml`
  names the area of every block and a dungeon for some blocks and cells, so a
  position resolves without guessing: 1,645 places have no landscape map and
  1,539 of them get a room ("Gasthaus „Zum Wachsamen Auge“") or an area name from
  the client. The chain above it comes from `geoAreas.xml`
  (`Eriador › Breeland`), so the place is smaller than a region without
  inventing a landscape. A chain part links only when its English client name
  resolves uniquely to a catalogue map; a leading article may differ, and the
  route uses the matched map's own tier. A GeoArea ID is never used as a public
  map URL. 106 positions stay unnamed: the client's placeholder
  "Unexplored Territory" names nothing, and such a place keeps the recorded
  region only.
  Such a place keeps neither a map link nor a travel link: its coordinates are
  interior ones, and the travel planner used to route them to the nearest
  stable-master anywhere (1.2S 50.7E landed at Hrimbarg in the Misty Mountains).
  Where a landscape map exists, its chain stays the place name — the map is what
  a player can open.
- **The room's picture:** a dungeon names its basemap (`dungeons.xml`), and the
  basemap's frame holds the position — then the page shows that interior map with
  the pin, exactly like a landscape (1,271 places). `tools/hole_innenkarten.py`
  exports exactly the needed pictures in DE/EN/FR from the client and crops each
  to its drawn part (the client's interiors are 10–30 % floor plan on a black
  canvas); the crop is recorded in `daten/innenkarten.json`, and
  `tools/zonen.py` moves the frame onto the cut-out, so the pin still lands
  correctly. `baue_webp.py` writes the WebP files, and
  `tools/build_release.py::pruefen()` refuses a release whose `karten/<sprache>/`
  lacks one of them.
- A place with a map frame links `?vorkarte=<map>&haendler=<ID>`: the map opens
  and marks that vendor. The map's own vendor layer (`Händler`, off by default)
  draws every vendor of the shown map from `web/haendler-karte-<sprache>.js`
  (3,943 points over 360 maps, built by `tools/build_haendler_karte.py`). The dot
  is a gold square so it never reads as a quest status; hovering names vendor
  and kind, a click opens the page. A dot stack bundles **different** vendors at
  one spot; two proven regular places of the same NPC stay two dots, also when
  they lie only a few pixels apart (09.12.2026, `tests/browser_npc_pins.js`).
- **A room with a pin opens as a room** (26.11.2026): the place links
  `?innenkarte=<room>&haendler=<ID>&umgebung=<area map>`. The map app draws the
  room picture, marks the vendor and offers **Karte der Umgebung**. The way back
  is the map of the area the client's landblock puts the room in, never the first
  entrance of the shared basemap: one room picture serves taverns in several
  regions ("Adler und Kind" stands in the Shire and in Khûd Zagin), and the
  `TO_DUNGEON` index names only one of them. An entrance that lies inside this
  place's own chain stays the more precise answer. A room whose picture the
  client does not have (374 places) keeps the room name, the chain and the
  coordinates and gets no map action at all.
- **The vendor's place on an item page (26.11.2026):** exactly **one** place
  moves into the page overview next to the item's values — description across
  the width, values left, place right — and the source row keeps only the
  vendor's name and link, so the map is not shown twice. **Two or more** places
  stay under their source row as the shared picker, picture and pin included, so
  "where do I get this?" is answered on the item page instead of sending the
  visitor on a detour. The map action opens the map with that vendor marked.
  From six vendors the shared filter list takes over and the row leads to the
  vendor page, so a long list does not repeat a place component per row. Places
  without a map are left out of that block. A recipe keeps its compact **Wo**
  without a map: one recipe can name a dozen sources, and a map per source would
  take over its page. `vendor_source_places()` therefore carries picture and pin
  for both; only the item page renders them.
- **Vendor keys are hex, not decimal (26.11.2026):** the item export already
  writes `haendler[].id` in its eight-digit hex spelling, while a barter row
  writes the decimal id. Reading a hex key such as `70000002` (Karlo) or
  `70000087` (Sindri) as a decimal number silently dropped the places of 291
  vendors on item pages — and with them every interior link of those vendors.
  Barter rows keep the decimal conversion through `vendor_key()`.
- Arriving from a vendor page, the map opens as a **vendor view**: only that one
  vendor is drawn, the landscape's quest dots and list stay away, the list column
  names the vendor and the detail column offers "Händlerseite öffnen", the route
  and "Alle Aufgaben zeigen". Any area change or that button leaves the view.
  A **region overview** (tier 1, e.g. Eriador) does not count as a landscape: the
  map app cannot open it, and its wide frame catches interior coordinates
  ("DELETE ME!", "TBD - HITHAEGLIR …", Thorin's Hall at 92.7S), which would put a
  pin at the bottom edge of a continent map.
- **No** profession label for pure barter vendors: the client provides it
  only in English („Crafting“), and a German page invents no
  translation. The item entry under „Woher“ shows for the same reason
  only the name.
- **Item pages** put the same price into their „Tauschhändler“ group
  („kostet 500 Zeichen · Geringe Klassen-Gegenstände“) and take the vendor
  name from `daten/haendler.json` instead of the English client row.

## Limits

- Pure barter vendors have **no location** in the exports. The page remains
  without a map section instead of guessing a place.
- 40 vendors keep no place because their only recorded placement is a
  content-layer variant; that is the adopted regular-place rule, not a gap.
- A room name comes from a marker with the **same NPC id and the same
  coordinates**. Positions whose markers sit in several zones (the client reuses
  interior blocks) keep no name, and so do placeholder zones such as "Unexplored
  Territory". Neither is guessed.
- The room name says where a vendor stands, not where its entrance is; interiors
  have no landscape map, and their coordinates live in a shared interior space
  (the tavern's coordinates also fall inside the frame of Barad-dûr's dungeons,
  which is why interior maps were rejected as map views).
- There is no description for any vendor in the export.
- Conditions of a barter (class, faction, quest) are not carried yet: the class
  sits on 159 vendors, faction and quest conditions on the profiles. Prices
  and quantities are carried.
- The type „Händler und Tauschhändler“ is a statement about what the page
  shows, not a third filter category.

## Checks

`tests/test_haendler_waren.py` holds the two fixes above: the six goods of
Adela Topper and Aessoneth in DE/EN/FR (two linked, four as text, count 6), the
client property reader, the flag on a record with it and its absence on one
without, and the template guards for the note and the plain list. It reads the
built data and the neutral export where they exist and skips otherwise.
`tests/test_item_model.py` records: a barter vendor page exists in all
three languages, its identifier is eight characters, the item page links every
barter row, and the row does not repeat the English profession label.
The vendor list has two type filters (`type_filter_vendor`,
`type_filter_barter`); `tools/vendor_viewmodel.py` gives a vendor that both
sells and barters the types `vendor` and `barter`, so it appears in both.
`tests/browser_haendler.js` checks the detail page in DE/EN/FR: both tabs and
their counts for a vendor with several places, the place picker swapping the
map, the level and quality filters, a vendor and a pure barterer with one place
(no tabs, details left, place right), 390 px without overflow, and the 50-row
fallback without JavaScript. `tests/test_vendor_viewmodel.py` pins the location
cases (region without a map, named interior, map frame with the vendor
parameter, a room with its own area as the way back, and a room that only the
area names), `tests/test_npc_identitaeten.py` the identity, the regular-place
rule and that two places of one NPC keep two dots while one room pin twice
stays one dot, `tests/test_haendler_karte.py` the point rows and the room-name
cleanup (subtitle, client quotes, placeholder names),
`tests/browser_haendler_karte.js` the layer and the vendor view: the link from a
vendor page (that vendor only, no quest dots, back via "Alle Aufgaben zeigen"),
the switch, a stack of vendors on one spot, an interior place without map and
route links, the travel planner's answer to interior coordinates, and the
one-row tool bar on a phone.

## Ware ab Stufe (22.11.2026)

- `vendor_index()` schreibt je Händler `ml_min` (kleinste Mindeststufe seiner
  Ware), `ml_max` und `ml_levels` (die belegten Stufen). Grundlage ist
  `daten/items.json`; Händler ohne Ware oder ohne bekannte Stufe bleiben ohne
  Angabe. 1.898 von 2.287 Händlern haben eine Spanne.
- Die Liste zeigt „Ware ab Stufe X“ als eigene Spalte. Der Spaltenkopf ist
  `gw.stufe_heading`; die Zeile nutzt die Wertspalte von `_result_row.twig`.
- Der Von/Bis-Filter der Warenstufe steht im Filterfeld und filtert serverseitig.
- Am 23.11.2026 ist der **Verweis „Ware für meine Stufe“ entfallen** (samt
  `?stufe=`-Parameter und der zehnstufigen Sonderregel): er stand als zweite
  Zeile neben dem Weg zurück und las sich wie ein festgeklemmter Filter. Die
  Eignung eines Stücks beantwortet weiter der Eignungs-Chip, die Ware der
  Von/Bis-Filter und die Spalte „Ware ab Stufe“.
