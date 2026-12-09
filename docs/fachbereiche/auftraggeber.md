# Quest giver

Status as of 23.11.2026. **Published.** Overview and detail pages run in
DE/EN/FR, together with menu, central search, map links, tree filter and progress
from the imported character.

## Sources

All data comes from the client export and the game definitions. Nothing is
added from names, wiki or guesses.

| Item | Source |
| --- | --- |
| Who gives a quest | `full-dat-*/quests.json`, bestower role (`Quest_ObjectiveIndex` 0, `QuestDispenser_Action` 6); fallback `Quest_BestowalRoles` |
| Name, activity, greeting, description, gender, kind | the NPC identity `daten/npc-identitaeten.json` from the neutral NPC export (`npcs.json`), see [`npc-identitaeten.md`](npc-identitaeten.md); `lotro-data/quest-giver-names.json` only for the 45 bestowers the export does not list |
| Roles, participation | the same identity: `roles`, `part_of` |
| Location | the identity's regular places (landscape layer, no instance copy), map via `game_maps.GameMaps.attribute`, room/area via `tools/zonen.py` and the neutral landblock tables |
| Quests, level, features | existing web catalogue `daten/quests-<sprache>.json` |

The identity replaced the older raw NPC export and the separate positions file
on 09.12.2026. The quest-side bestower role stays the authoritative
quest→giver link; the identity adds names, roles and participation.

A location gets a map only if the game map lies in the own map stock.

Since 06.12.2026 the builder reads no Companion XML any more. Against the old
output it carries **5.114 instead of 5.067 givers** (47 real NPC records the
label file missed), 13.245 instead of 13.076 quest links, and four rows differ:
two givers gain a client occupation title, one gains a quest, one loses a spot
link because an unnamed bestower now yields to the named one. The quest→giver
link of 11.389 quests differs for 76 quests for the same reason. 81 quests now
name Ona Kay (`700467EE`), an NPC record the old giver file did not know.
Coordinates remain even without a map; they are neither shifted nor averaged
to „fit the map“.

For places without a landscape map, `zonen.py` adds the client room or area
name and its region/territory chain. A room picture is shown only when the
client has a basemap whose frame contains the position. Such interior places
have no map or travel action; their coordinates are not world-map coordinates.
Places with a landscape map keep the map-derived place chain. An interior
region/territory part links only when its English client name uniquely resolves
to a catalogue map; the public URL uses that map's ID and actual tier, never the
internal GeoArea ID. A leading article may differ between the client and map
name.

## Current data (09.12.2026)

The NPC identity brought names, roles and participation:

- **5,295 givers** (was 5,114), 11,607 quests with a giver, 13,245 assignments,
  821 quests with several givers.
- 4,821 with a regular place, 3,972 of them with a landscape map.
- 1,337 with an occupation, 1,530 with a greeting, 261 with a description.
- 2,652 givers take part in 4,985 quests without giving them.
- Kinds: 4,547 persons, 505 objects, 196 creatures, 47 without a proven kind
  (was 517). The 47 are bestowers outside the NPC export.
- 442 givers link their vendor page.
- 158 givers have their placement only in a content-layer variant and keep no
  regular place.
- The giver set grows by 181 addresses per language; no address is removed.

## Rules

- **Proven names only.** If the name is missing in one of the three languages,
  the entry is dropped and counted in the test report. 24 such IDs stay out.
- **Several quest givers per quest** remain (821 quests). The
  quest detail page links the first quest giver that the game names.
- **Technical quest boards** with a pure level span as name („21-30“,
  „151-160 Hamât Renewed“) get no page: 23 entries. The name alone
  would be worthless as a heading.
- **Locations are clustered**: points of a region within 0,3
  map units count as one place; at most eight places per quest giver.
  Several far-apart places remain separate.
- **No portraits.** For normal NPCs the verified export contains no
  finished image. The page shows a neutral symbol; no wiki or
  AI image is output as game appearance.
- **No invented biography.** The description appears only if the client
  itself provides one (261 entries, mostly quest items).
  Greetings stand collapsed and with a spoiler note.
- **No progress claim without import.** Without a character it says „Kein
  Charakter importiert – der Abschluss ist nicht bekannt.“ The counter names only
  the quests assigned with us, not all playable ones.
- **Giving is not taking part (09.12.2026).** The main list holds only the quests
  the NPC hands out. Quests it only takes part in stand in a folded block
  „Beteiligt an …“ with a spoiler note; they never enter the count, the
  progress or „Erledigte ausblenden“. A quest with a giving role never counts as
  participation.
- **The same NPC on its vendor page (09.12.2026).** When the ID has a vendor
  page, the page links „Auch als Händler“. The join is the game ID, never the
  name; a namesake stays a separate page and is told apart by occupation and
  place in the cross-reference list.
- **Only a landscape placement is a regular place (09.12.2026).** A placement
  recorded only in a content-layer variant or in an instance copy yields no
  regular place and no pin. Layers are not shown and not offered as a filter;
  the rule and its source are in [`npc-identitaeten.md`](npc-identitaeten.md).

## Addresses and filters

- List: `/de/auftraggeber/`, `/en/quest-giver/`, `/fr/donneur-de-quete/`
- Detail: append ID, e.g. `/de/auftraggeber/70000002/`
- Filter as GET parameter: `q`, `region[]`, `area[]`, `kind[]`, `tag[]`,
  `from`, `to`, `page`
- Region and landscape are map keys (stable game IDs), no names.
  The filter shows the landscapes under their region as a tree, like the
  item search. Unnamed maps („Karte 268450271“) are no landscape;
  such places keep only their region.
- Each result row names first the kind (person, creature, item or
  „Art nicht belegt“), so that entries with the same name and items are recognisable.
- Sorting via `sort=name` (default) or `sort=stufe`; „Stufe“ is the
  lowest quest, unknown levels stand last. The server sorts before
  the page split, so that paging and JavaScript-free use are correct.
- The filter state is remembered locally and restored on the
  parameterless call; back links from detail pages carry it along
  (`docs/oberflaeche/filter-sortierung.md`).
- Detail pages link under „Weitere Einträge mit diesem Namen“ the other
  game IDs of the same name with place and quest count. The entries remain
  separate because the game data proves no identity; from twelve a
  link points to the list filtered by name.
- Level and feature must be met by **the same quest**. A place
  is enough from any location of the quest giver.
- Facets count without their own filter group; selected zero hits remain
  visible. 30 entries per page.
- Checkboxes and level fields filter immediately (`sets.js` serves the common
  filter shell). Without JavaScript „Anwenden“ remains as fallback.
- Filtered lists carry `noindex,follow` and their own canonical URL.
  Language switching keeps the filters and starts on page 1.

## Structure

| File | Task |
| --- | --- |
| `tools/build_npc_identitaeten.py` | the NPC identity: roles, quests, regular places |
| `build_auftraggeber.py` | data basis and test report from the identity and the quest export |
| `tools/giver_viewmodel.py` | list index, detail pages, map traces, quest rows |
| `php/src/Givers.php` | filter logic, facets, pages, DE/EN/FR texts |
| `php/templates/givers/` | list and detail template |
| `web/auftraggeber.css` | header rendering and quest list |
| `web/auftraggeber.js` | progress, counters, „Erledigte ausblenden“ |

The menu entry sits in the family **Welt** (`Shell.php` and `menue.js`), the
central search has type `n` (`build_suche.py`, `suche.js`). The
quest detail page links via `gi` to the quest giver.

## Building

```bash
python3 tools/build_npc_identitaeten.py
python3 build_auftraggeber.py
python3 tools/build_php_data.py --ziel "$HOME/.cache/llb-php/phpdata"
../MagicQuestLog/.venv/bin/python build_suche.py --sprache de
# same for en and fr
```

`tools/build_php_data.py` requires `daten/auftraggeber.json`; if it is missing,
the build aborts with a note.

## Test record (10.11.2026)

- 5.067 quest givers, 11.567 quests with quest giver, 13.076 assignments
- 802 quests with several quest givers
- 4.896 with location, 4.284 of them with map; 920 positions without map
- 5 unnamed maps fly out of the landscape filter (20 entries, e.g. Aragorn);
  they keep their region
- 507 names occur several times (1.892 rows), 405 of them with the same name and
  place; cross-references instead of merging
- 1.335 with activity, 1.297 with greeting, 261 with description
- Kinds: 4.075 persons, 175 creatures, 347 items, 470 without proven kind
- 171 without any location, 187 without a complete name, 22 level boards
- Sitemaps: per language list plus 5.067 detail addresses

## Landblock places (23.11.2026)

The current data has 5,654 positions: 4,442 with a landscape map, 1,184
map-less positions with a client room/area name, and 920 interior pictures with
a pin. Only map-backed places offer map and travel actions. The data builder
retains `block` for the shared resolver; it writes `ort`, `kette`, and, when
the room frame contains the point, `bild`, `pin_x`, and `pin_y`. The same
interior image exporter serves vendors, quest givers and landmarks.

Tests:

```bash
python3 -m unittest tests.test_auftraggeber tests.test_giver_viewmodel \
  tests.test_givers_php tests.test_giver_catalogue -v
node tests/test_giver_controls.js
```

The complete Python suite keeps the known error in
`test_katalogseiten.test_one_public_address_per_entity` (expects the old
Apache block instead of the PHP block). Derive no green overall suite from that.

## Publication 10.11.2026

Release from `~/.cache/llb-release` (19.894 files, 798,4 MB): first 3.077
data files (196,6 MB), then 17 application/asset files (16,1 MB) via the
existing FTPS uploader. The `.htaccess` stayed unchanged; its
language rule also covers the new segments with a hyphen. No
character data in the release.

Live checked:

- Lists and detail pages in DE/EN/FR, tree filter with immediate filtering and
  kept open state, kind in every row, cross-references for the same
  name, map preview and mobile view without overflow.
- Menu entry under **Welt**, central search with its own group and back link
  from the quest detail page.
- Lower case and `.html` are canonicalised via 301; unknown IDs
  return 404, the giver index 403.
- All three sitemaps return 5.068 URLs each; the sitemap index names them.
- 5.067 giver rows in `suche-de.js`.

## Open points

- 47 bestowers have no proven kind because the NPC export does not contain them
  („explicit IDs only“).
- 920 positions lie in interiors or instances without their own map. They
  show coordinates, but no map excerpt.
- Portraits are still missing. Own rendering from the appearance data would be
  a separate project; foreign images remain excluded.
- Section „Auftraggeber in diesem Gebiet“ on the area pages is not yet
  built in.
