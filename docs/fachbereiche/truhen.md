# Chests, their sets and where they stand

**Status as of:** 02.12.2026. **Status:** built — data, set page, instance page.

A chest is a client object with its own loot tables. The site used a fraction of
that: `instanceLoots.xml` (five tables, 63 instances, mostly bounties and stat
scrolls). The chest tables in the client's container records hold the gear, and
every chest has a place. Both together answer the question a player asks: *which set
drops where, for my class, at which difficulty?*

## 1. Sources

| Source | What it gives |
|---|---|
| `lotro-data/containers.json` (6,263 containers) | the chest and up to four loot tables; its name comes from `items-meta.json` because a chest is shipped as an item |
| `lotro-data/loot-tables.json` (25,007 tables, 21,816 with a lore counterpart) | the tables: items, weighted pools, and **filtered** tables whose entries name a class, a difficulty, a race or a level cap |
| `maps/markers/markers-<region>-<x>-<y>.xml` | marker category 72 carries the container id in `did` (253,849 of 253,852 markers resolve); `parentZoneId` names the room the chest stands in |
| `daten/instanzen.json`, `daten/instanzen-roh.jsonl`, `landblocks.xml` | the instance and the landblocks it contains; their `areaId`/`dungeonId` is that room |
| `daten/sets.json` | which items form a set |

The instance link needs no name comparison: chest → marker → room → instance.

## 2. Rules that decide the numbers

- `weight` is a share inside its own pool.
- `dropFrequency` is a chance per opening and overrides the weight; independent
  rolls may add up past 1.
- A `filteredTrophyTable` is **not** a weighted pool: its entries are
  alternatives. Exactly the matching entry applies, so its content is certain.
  `requiredClass` is a semicolon list (`Burglar;Hunter;Warden`); only the keys
  of `classes.xml` are playable (the client calls the Mariner `Corsair`).
- `requiredDifficulty` is the tier. A chest whose name names no tier cannot
  prove a tier-gated row, so that row does not apply.
- `requiredRace`, `requiredLevelCap` and `requiredWorldEvent` are carried as a
  condition and not evaluated.

## 3. What the data keeps

`tools/build_truhen.py` writes `daten/beute-truhen.json` (local, ~0.6 MB):

- **Equipment sets only.** The client files traceries and essences as sets too;
  a chest table then holds the same gear at every item level and names
  thousands of rows. Kept are pieces whose set member is armour, a weapon or
  jewellery — that is the gear a player farms an instance for.
- **Chests at an instance only.** A chest without a marker in one of an
  instance's rooms is not listed.
- Per chest: localized name, the series name without its tier, the tier, and
  the pieces per class (`""` = what every class gets on top).

Shape:

```json
{"schema": 2,
 "truhen": {"70056641": {"n": "Schatz der Spinnenkönigin (Stufe 3)",
                          "reihe": "…", "tier": "3", "tier_plus": false,
                          "namen": {"de": "…", "en": "…", "fr": "…"},
                          "klassen": {"Hunter": [{"i": "7005659F", "p": 0.05556, "qty": 1}]}}},
 "instanzen": {"7005489A": ["70056641", "…"]},
 "klassen": {"Hunter": {"de": "Jäger", "en": "Hunter", "fr": "Chasseur", "name": "Hunter"}}}
```

Counts (02.12.2026): 172 chests in 44 instances, 1,412 set pieces, 264 sets with
a chest source (235 of them at item level 400 or higher).

## 4. Pages

- **Set page** (`tools/set_viewmodel.py`, `sets/detail.twig`): the block
  **Woher die Teile kommen** names, per source kind, how many pieces come from
  where — chests (instance), barter, vendors, quests, crafting. The piece cards
  keep their exact rows; the chest row names the instance, the tier range, the
  class restriction and the chance. A group whose entries are chest names but
  which comes from a barter cost's sources is dropped: on a set card it would
  read as if the piece itself lay in those chests.
- **Instance page** (`build_php_data.py`, `instances/detail.twig`): the block
  **Sets aus den Truhen** folds one entry per chest series, naming the tiers it
  is used for and the number of distinct sets. Inside, one line per class with
  its sets and the chance. Identical content of one series (tier 3 to 5 sharing
  a table) becomes one entry instead of three, and twelve class entries with the
  same sets collapse into one line "Alle Klassen".
- Both blocks are `<details data-nosnippet>`: chest contents are spoilers, and
  the page stays readable without JavaScript.

## 5. Limits

- **Boss loot is not derived.** A chest name quotes the client ("Bratha Tasakhs
  Truhe"); no loot is concluded from an enemy's species.
- **World containers stay out** (fields, crates, the remaining chests of the
  container records). They hold generic tables; the barter currencies' chest
  sources are a separate build (`tools/build_behaelter.py`).
- **Non-set gear is not listed** on the instance page. Chests whose gear belongs
  to no set (the Anvil of Winterstith, for example) keep the older flat loot
  list from `instanceLoots.xml`.
- **Chances are per class.** They are never added up across classes.
- A room can belong to more than one instance (raid wings sharing blocks); the
  chest then appears on each of them.

## 6. Checks

`tests/test_truhen.py`: schema, every chest in a known instance and vice versa,
only set pieces with a chance between 0 and 1, class keys of `classes.xml`, the
tier in the chest name, and the case this section started from — the Tier-3
chest of Remmorchant yields 18 Hunter pieces of the three Hunter sets at 1/18.

Run:

```bash
python3 tools/build_truhen.py
python3 -m unittest tests.test_truhen
```
