# Optional map layers

Plants, animals, enemies and findable things as map layers in the quest and
deed view. They sit in the map's filter panel, start switched
off and change nothing about the quest or deed list, its counters or the
progress filter.

## Client content layers are no map layer

The placements of the client carry a content layer. It is **not** a map layer
and never appears as one: no switch, no filter, no name on a page. Only a
landscape placement becomes a regular point; a placement recorded only in a
content-layer variant or in an instance copy yields no regular pin. The rule,
the fields behind it and the NPC identity that applies it are in
[npc-identitaeten.md](npc-identitaeten.md).

## What the player sees

The map's filter panel (`Filter` in the map bar) has **one** collapsible group
and the layer switches below it:

| Row | Source category | Content |
| --- | --- | --- |
| Kartenzeichen (group) | map notes (`MapNote_Type`) | the remaining 21 map signs (the game's 25 filter entries, 23 with points; 55/57 moved to their own switches) |
| Pflanzen | 77 | wild plants and field crops |
| Tiere | 78 | animals |
| Gegner | 71 | enemies |
| Truhen | 72 | chests and other containers |
| Funde | 72 | bundles, corpses, relics, crystals and other finds |
| Innenkarten | `TO_DUNGEON` links | entrances to interior maps |
| Personen (rooms only) | 70 | NPCs inside a room |
| Marksteine | class 804, travel link 3 | milestones of the world |
| Jäger-Lagerfeuerstätten | class 804, travel link 12 | hunter camp sites of the world |

Only the remaining 21 map signs are folded away, because only they are a long
list. A layer is one row with checkbox, colour and its number of points on the
current map; a group around a single switch would hide it instead of shortening
the panel. The two travel-point kinds are their own switches below the group
and never appear as map signs. A map without any layer points hides the rows
and their note entirely.
**Personen** never appears on a landscape map: there it would only repeat quest
givers and vendors. Inside a room it is the opposite — the NPCs are what a
player looks for, so the same layer id is offered there only.

Category 72 is divided by marker kind: names that identify a chest or
container in the client labels go under **Truhen**; everything else
stays under **Funde**. The split uses the stable marker identity across the
German, English and French client labels. A marker kind without a recognised
container name defaults to **Funde**.

Category 73 (levers, supplies, tracks, barrels, mission props) is **not** a
layer: it is a grab bag a player cannot name, and it mixes quest props with
gatherable plants. Category 70 (NPCs) stays out because it overlaps the quest
giver and vendor data.

Loaded layers draw as small coloured squares above the game map and above the
terrain view. **Marksteine** and **Jäger-Lagerfeuerstätten** keep a second cue
besides their colour: a diamond (stone blue) and a triangle (ember orange), also
in the switch and the tooltip, so the two kinds stay apart for colour-blind
visitors. They are sized like map markers, not specks: at the standard zoom the
outline measures about **24 × 24 px** (diamond) and **26 × 24 px** (triangle),
with a **20 × 20 px** and **22 × 20 px** fill; the 18-px quest dots, 24-px
interior entrances and 26-px stacked quest dots are the reference. Their hit
radius is **22 px**, so the whole symbol opens the tooltip; the other layers
keep their 18-px radius. The filter row and the tooltip swatch stay compact. Spots that share a 5-pixel screen cell
become one dot, so a
landscape with 11.000 enemy markers stays readable at overview zoom; the
tooltip names the kinds and says how many places are grouped there. The legend
gets **one** entry for all active layers, carrying their colours: one entry per
layer pushed the bar into new lines.

### Milestones and hunter camp sites

Two own switches read the neutral `milestones.json`
(`~/.cache/llb-catalogue/milestones.json`, written by
`llb.catalogue.milestones` from the class-804 records and their placements;
exporter `export_milestones.py`). The raw export stays untouched. Only a world
placement becomes a regular pin: `layer == 0` and an outdoor cell. A position
that exists only in a content layer belongs to one game phase, and an interior
coordinate has no landscape frame, so both stay out; the client's map
definitions decide the map, never an ID. On 09.12.2026 that leaves **269
milestones on 130 maps** and **112 camp sites on 62 maps** out of 351 and 129
placements: 92 placements sit in content layers, 4 are interior coordinates and
3 have no map frame. The raw counts are coverage, not a target.

The old map signs **Markstein** (55) and **Lager** (57) no longer exist as
Kartenzeichen: the group keeps the remaining 21 signs, and the two switches are
the only controls for these places. The old note data had **343 milestones and
126 camp sites**. Of those, 269/112 are world placements (the two switches) and
74/14 are **content-layer (layer 1) placements of the same objects**, not
additional world places; they stay out of regular pins and remain in the raw
data. The old label "Lager"/"Camp-site"/"Campement" was only the enum name:
every point was named "Lagerfeuerstätte"/"Camp Site Fire"/"Feu de camp", so no
ordinary-camp switch is evidenced. At load, a stored `mql.notizen` choice for
55/57 is carried to `mql.ebenen.marksteine`/`lagerfeuer` once, and only when the
new key is absent — an explicit `false` wins — after which the old keys are
removed. **Alle Zeichen** and **Zeichen löschen** act on the remaining 21 signs
only and never change the two travel-point layers. The switch count names the
layer's own points; the tooltip names the game's own word (DE/EN/FR) and the
world coordinate. Both switches start off and are stored with the other layers
in `mql.ebenen`; no list, counter or progress filter changes.

Interior entrances use the link's `from` coordinate on the most precise game
map whose frame contains it. They use the same large, clickable marker style as
quests. Clicking one shows the localized destination map in the map stage; a
**Karte der Umgebung** link returns to the exterior map containing that exact
entrance. When several entrances overlap, the marker first offers the available
destinations. `tools/hole_innenkarten.py`
exports every basemap named by a `TO_DUNGEON` link in all three languages, and
the release check requires those images to be present.
A dot is a possible place from the game data, never a live object: no respawn
timer, no guaranteed loot, no current NPC presence.

Vendor detail pages can also open a room map directly when the client's room
picture and pin prove the vendor's position there. The vendor is marked even
while the optional **Händler** switch is off; that switch starts off and adds
the other vendors only for room maps with pinned vendor rows. Room maps without
such rows do not offer an empty switch. The direct address uses
`?innenkarte=<room-id>&haendler=<vendor-id>&umgebung=<area map>`.

The way back is the **area the landblock puts the room in**, not the first
entrance of the shared basemap. One room picture serves taverns in several
regions ("Adler und Kind" stands in the Shire and in Khûd Zagin), and the
`TO_DUNGEON` index of the basemap names only one of them, so its first entry
would answer with another continent. An entrance that lies inside the place's
own chain stays the more precise answer. A room without a chain keeps no way
back rather than borrowing the map on screen.

A room the client has no picture of cannot be opened at all; such a place shows
its room name, its chain and its coordinates instead. Its name still has to be
resolvable, because the picture is not the only door: `r` in the language file
names every room whose picture is exported, while `k` only carries marker kinds
and entrance targets.

### Layers inside a room

Opening a room map offers a second row of switches below its header: **Personen**,
**Gegner**, **Truhen**, **Funde**, **Pflanzen** and **Tiere**, in that order and
only when the room has points for that layer. All start off and are remembered
like the landscape layers. The points draw on the room picture itself; a click
names the kinds and how many stand in one spot, never a world coordinate.
The header carries the way back, the room name, a close button and the vendor
switch; on a phone the name moves to its own line instead of shrinking.
Measured on 26.11.2026: 1.020 rooms with points, 51.228 enemies, 5.799 people,
825 chests, 626 other finds, 113 animals and 14 plants.

Marker positions inside a room use the room's own coordinate frame and are
stored as pin percentages of the exported picture. They are **never** drawn on a
landscape map: before this rule, 4.082 enemy markers and 575 NPC markers of
interiors landed on world maps at meaningless positions. Markers outside the
cropped picture (1.682 on 26.11.2026) are dropped instead of being moved.

## Data

Generator: `tools/build_kartenebenen.py`. It reads the neutral marker table
and the client's own map definitions:

- `lotro-data/map-markers.json` — position, region, category, DID and parent
  zone of every client marker, with the localised name per kind
  (`export_map_markers.py`). The region travels with the marker; it cannot be
  guessed from the numbers because two regions share the coordinate space.
- `lotro-data/map-definitions.json` (with `MagicQuestLog/tools/game_maps.py`) —
  map tree, frames, links, the room frames and the `TO_DUNGEON` entrances.
- `~/.cache/llb-catalogue/milestones.json` — the neutral class-804 catalogue
  (`llb.catalogue.milestones`): kind, DE/EN/FR name and every placement with
  region, cell, coordinate and content layer. The two own switches read it;
  the raw export in `lotro-data` stays an input and is not changed.
  `LLB_CATALOGUE` selects the catalogue folder, and since the 2026-12-15
  build `dungeons.json` from the same folder supplies the required trait of
  an interior (`requires.name`); its cleaned localized name is written as
  `d`: room id → trait name in `web/kartenebenen-<lang>.js`. The interior map
  header then adds `Erfordert: <Trait>` / `Requires: <Trait>` /
  `Requiert : <Trait>` (`app.ebene_innenkarte_erfordert`). Rooms without a
  recorded trait stay without that line. Build of 15.12.2026: 117 room
  requirements; 3,825,297 points on 1,237 maps with 22,292 kinds, 1,089 rooms
  with picture and name.
- `tools/zonen.py` — which room a marker's `parentZoneId` belongs to and where
  its point sits on the picture, from the same neutral room frames.

The **Kartenzeichen** group is written by `build_notizen.py` into
`web/notizen-<lang>.js`. Its `FILTER` deliberately omits 55/57; the remaining
21 signs are the same note set as before minus those 469 rows. The local preview
was rebuilt from the same `placed` export and `did-positions-2026-12-08`: all
other note rows are unchanged.

Output, all generated and outside the repository (`.gitignore`):

| File | Content |
| --- | --- |
| `web/kartenebenen-<lang>.js` | layer list `e`, kind names `k`, per map the point numbers `m`, interior-to-exterior links `u`, room map ids `i`, room names `r`, required trait names `d` |
| `web/kartenebenen-uebersicht.js` | the landscape map numbers only, without the 22.000 kind names (10 KB) |
| `web/kartenebenen/<map>-<layer>.js` | the points of one layer on one map |
| `daten/kartenebenen/` | the same points as plain JSON |

The overview is what the landscape filter panel loads; the names come only when
a dot is opened, and a layer's points only when that layer is switched on for
the current map. So a visitor who wants animals never downloads the enemies of a
landscape. Room counts stay in the language file the interior view already
loads, so the landscape overview does not grow with 1.020 rooms. Measured on
06.12.2026: 1.236 maps (205 landscapes, 1.031 rooms), 3.824.926 points, 22.294
kinds; the largest single file is 1,6 MB (`268454004-gegner.js`, 209 KB gzip),
the overview 10 KB.

The category-72 split contains 50.743 chest/container points and 202.769 other
find points. The interior layer adds 1.412 entrances.

Since 06.12.2026 the marker and name sources are the neutral table. Against the
previous XML output the deck differs by ~420 of 3.8 million points: 298 enemy
markers fewer (the client's current profile resolution), 134 more interior
entrances (the client has more door notes than Companion's export) and a few
chest, animal and room points. Everything else is byte-identical.

### Plants are not a second resource layer

Category 50 (crafting resources) already has its own layer
(`build_vorkommen.py`, switch **Vorkommen**). A plant marker within 0,05
coordinate units of a recorded crafting spot is dropped, so the same place
never appears twice. 51.025 plant markers fell away that way; the rest are
plants and crops the resource layer does not name.

### What is deliberately not included

- **NPCs (category 70) on landscape maps** — the largest overlap with quest
  givers and vendors, and the least useful as a landscape layer. Inside a room
  they are offered as **Personen**, where that overlap does not exist.
- **Interactive props (category 73)** — supplies, memories, checkpoints,
  barrels and mission objects. Not nameable as one layer and partly mixed with
  plants and mailboxes.
- **Map links other than `TO_DUNGEON`.** They are navigation between map areas,
  not interior entrances. Patrol routes also lack evidenced route geometry.
- **Patrol routes.** No evidenced route geometry exists in the data.

## Build order

```bash
python3 tools/build_kartenebenen.py          # web/kartenebenen* , daten/kartenebenen/
python3 tools/build_release.py --ziel "$HOME/.cache/llb-release"
```

`build_kartenebenen.py` names only rooms whose picture is on disk
(`webp/<lang>/<room>.webp`), so `tools/hole_innenkarten.py` and `baue_webp.py`
run before it when the exported pictures changed; the output line
`Räume mit Bild und Namen` counts them. It stops when
`~/.cache/llb-catalogue/milestones.json` is missing; the catalogue run in the
exporter produces it before the layer build.

`tools/build_release.py::pruefen()` refuses a release without the overview, the
three language files and the `kartenebenen/` folder; `baue_website.py` copies
and version-stamps the same files. Both `web/index.html` and
`php/templates/app/karte.twig` carry the layer container and the legend entry —
the map page is served by PHP, the static build uses the HTML page.

## Checks

- `tests/test_kartenebenen.py` — same layer and kind order in DE/EN/FR, the
  container/find split, every
  map from the overview has its layer files with the stated number of points,
  the overview keeps room maps out, landscape points stay inside their frame,
  room points are pin percentages, every room with a picture has a name in all
  three languages, no plant repeats a crafting spot, texts exist three times,
  layers start off. The milestone/camp-site check names both kinds in all three
  languages, keeps their points inside the map frame, never in a room, and
  compares them with the neutral catalogue: every drawn spot is a world
  placement (`layer == 0`, outdoor cell), none comes from a content layer or an
  interior coordinate. A separate check keeps the Kartenzeichen data at 21
  categories and confirms that no note point with code 55 or 57 remains.
- `tests/test_vorkommen.py` — the resource layer stays untouched.
- Browser check against the local preview (`tests/browser_kartenebenen.js`):
  only `Kartenzeichen` is a group and it is closed on open, the seven layer rows
  on Ered Luin name their number, the panel stays below 380 px, switching a
  layer draws the canvas and writes the choice to `mql.ebenen`. It also opens a
  pinned vendor room directly in DE/EN/FR, verifies the selected marker, the
  off-by-default vendor switch and the exterior return link, including phone
  widths, and checks the room layer switches: only proven layers appear, none is
  on, a dot draws and names its kind without a world coordinate, and a room
  without points keeps no bar.
- `tests/browser_marksteine.js` — Dunland carries both kinds. The check confirms
  that Kartenzeichen has 21 rows and no 55/57, opens Marksteine alone, then
  camp sites as well, names a dot's kind and world coordinate, measures the
  fill at 20 × 20 and 22 × 20 CSS px, and switches both off again. It repeats
  label, count, drawing, storage and the absence of horizontal overflow in
  DE/EN/FR on the phone and in the light design. It also covers a relaunch,
  the collective **Alle Zeichen**/**Zeichen löschen** actions (which leave both
  travel-point switches untouched), the one-time migration of stored 55/57
  values (explicit `false` wins; old keys removed), and an old generated
  `notizen-de.js` with 55/57 injected: no old row and no old marker appear.

## Limits

Marker counts are raw source rows after grouping by map, layer, kind and
rounded coordinate; they are not unique places, not live objects and not a
measure of how full a map feels. `Gegner` dominates with 1.931.818 points, most
of them wildlife and camp guards; in rooms the same names describe the enemies
that stand there. A layer is a help to look something up, not a promise that it
is still there.
