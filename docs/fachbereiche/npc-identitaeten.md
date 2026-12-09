# NPC identities

One identity per NPC, joined by its game ID. The quest-giver and the vendor
page of the same NPC refer to each other; a namesake stays a page of its own.
Status as of 09.12.2026. No page of its own is built: the identity enriches the
two existing page types and adds no filter, no service list and no map layer.

## Source

`npcs.json` from the neutral catalogue (`cd ../lotro-dat-exporter && python3 -m
llb.catalogue.all --output ~/.cache/llb-catalogue`, written by
`llb.catalogue.npcs`). It names every NPC the client knows, the services its
record states, the quests it hands out or takes part in, and every placement
with its region, landblock, area and content layer. The export of 08.12.2026
(DAT exporter commit `42cde1e`) holds **17,544 entries** — 16,919 NPCs and 625
quest bestowers that are not NPCs (bulletin boards, creatures, quest objects) —
with 59,758 placements, 50,827 of them in content layers.

`tools/build_npc_identitaeten.py` turns that export into
`daten/npc-identitaeten.json` (generated, not versioned). One entry carries the
localized name, occupation, greeting, gender and description where the client
has them, the client class, the `NPC_IsInanimate` flag, the roles, the quests it
gives and takes part in, and its regular places.

Two facts are not in the neutral export, because the catalogue keeps only what a
page shows: the inanimate flag and the description live in the property set of
the record. The full record of the `npcs-2026-11-03` raw export supplies them
(`--merkmale`, the same client data from an older export). When the neutral export
carries both, that read goes away. Kinds currently: 4,547 persons, 505 objects,
196 creatures, 47 without a proven kind for the 5,295 quest givers.

## Which placement is a regular one

The rule uses the export's own fields, never a name or a coordinate:

| Field | Meaning | Regular place |
| --- | --- | --- |
| `instance` | a copy inside an instance | no — it repeats a place of the open world |
| `layer < 0x10000000` | a landscape layer (0, 1, 2) | yes |
| `layer >= 0x10000000` | a content-layer variant of the same area | no |

The client stores the ordinary landscapes under the small layer ids 0, 1 and 2
and marks a variant of the same area with the `0x10000000` bit: the "King's
Gondor" state of South Ithilien, North Ithilien, Lower Lebennin and Westfold,
housing copies, a battle version of a town. Only a landscape placement becomes
a regular place. An NPC whose placement exists only in such a variant has **no
regular place** and therefore no regular pin; that affects 158 quest givers and
40 vendors.

**Layers are not shown and not offered as a filter.** No page names a layer, no
list filters by one, and no map switch exists for one. The data keeps the raw
id for the rule above; the visitor never sees it.

Two rows with the same coordinates of one NPC are one place — the client may
record the same point in the world and in a landscape layer. One NPC with
several proven regular places keeps several pins (a travelling NPC, two shops).
On the map the point is identified inside its map: a landscape by its
coordinates, an interior by its exported pin, so one room pin twice stays one
dot while two rooms keep two dots.

Two different regular coordinates of the same NPC on one map stay **two visible
dots**, even when they lie within a few pixels: the map's dot stack
(`zeichneHaendler` in `web/app.js`) only bundles different NPCs at one spot and
never merges a second point of the same game ID. The place is then pushed apart
like any overlapping marker. Proof: the vault-keeper `7006F4D8`
(„Vermögensverwahrerin“, An Shêru, map `268454941`) has two regular places
0.6 px apart; the map shows two dots, and the control map `268437716` still
shows one stack for six different vendors
(`tests/browser_npc_pins.js`).

## Roles and quests

| Field | Meaning | Page |
| --- | --- | --- |
| `roles` | services the record states: `quest_giver`, `vendor`, `barterer`, `stable_master`, `vault`, `shared_storage`, `wardrobe`, `trainer` | data; the quest-giver and vendor pages name the role that leads to the other page |
| `gives` | quests the NPC hands out (a `bestow*` role) | the quest-giver page, list „Aufgaben dieses Auftraggebers“ |
| `part_of` | quests it only takes part in (`npctalk`, `npccomment`, `npcitemcollection`, `detect`) | the quest-giver page, folded block „Beteiligt an …“ with a spoiler note |

A quest that appears with a giving and a taking-part role counts as given and
never as participation. The site's quest→giver link stays the quest-side
bestower role of the quest export, so a quest page keeps linking the NPC the
game names first. A participation quest without a catalogue entry is dropped
instead of linking a 404.

The roles are data, not a feature: no service filter, no banker or trainer
list and no general NPC page is part of this step.

## What the pages show

- **Quest-giver page:** the roles chip line keeps kind, occupation, level and
  quest count. A link „Auch als Händler“ opens the vendor page of the **same
  game ID** (442 givers). The given quests stay the page's main list; a folded,
  spoiler-protected block names the quests the NPC only takes part in (2,652
  givers, 4,985 rows). Namesakes keep the cross-reference list, now with kind,
  occupation, place and level range, so two pages of one name are told apart.
- **Vendor page:** a link „Vergibt Aufgaben“ opens the quest-giver page of the
  same game ID (442 vendors). The occupation title comes from the NPC export and
  therefore shows without the export's `[mn]` name tags. Namesakes get the same
  cross-reference list with occupation, place, vendor type and stock count.
- No URL changes. Every vendor address stays; the quest-giver set only grows by
  NPCs the older name source could not name (181 per language). The 45 bestowers
  that are not in the NPC export keep their names from
  `quest-giver-names.json`.

## Example: Karlo Schwarzhain

`70000002` (DE Karlo Schwarzhain, EN Carlo Blagrove, FR Carlo Noirbosquet) is
Gastwirt in the „Adler und Kind“ in the Shire. His identity states the roles
`quest_giver` and `vendor`, one given quest (`70000003`, „Gasthaus „Adler und
Kind““) and three quests he only takes part in. Both pages exist today; each
links the other, and the quest-giver page separates the one quest it hands out
from the three it is part of.

## Files

| File | Task |
| --- | --- |
| `tools/build_npc_identitaeten.py` | identity from the neutral NPC export; the regular-place rule |
| `daten/npc-identitaeten.json` | generated identity (not versioned) |
| `build_auftraggeber.py` | quest givers: names, roles, places, participation |
| `build_haendler.py` | vendors: regular places, occupation title without name tags |
| `tools/giver_viewmodel.py`, `tools/vendor_viewmodel.py` | partner link, participation rows, namesakes |
| `php/templates/givers/detail.twig`, `php/templates/vendors/detail.twig` | the visible links and blocks |
| `tools/build_haendler_karte.py` | one dot per point and map context |

Checks:

```bash
python3 tools/build_npc_identitaeten.py
python3 build_auftraggeber.py
python3 build_haendler.py
python3 tools/build_haendler_karte.py
python3 -m unittest tests.test_npc_identitaeten tests.test_auftraggeber \
  tests.test_giver_viewmodel tests.test_haendler_karte -v
NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_npc_pins.js \
  http://127.0.0.1:8817
```

## Limits

- 878 identities have their placement only in a content-layer variant and get
  no regular place. That is the adopted rule, not a data gap; a later step could
  show such places as non-pin notes if the author wants them.
- The inanimate flag and the description still come from the older full raw
  export; the neutral NPC export does not carry the property set.
- A namesake without kind, occupation, place or a different level (three
  identical quest objects named „Tyrvi“) is only told apart by its own page.
  The catalogue has nothing else to tell them apart, and the site does not
  invent one.