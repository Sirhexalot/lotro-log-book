# Chest sets: what is built, what is open

**Status as of:** 02.12.2026. **Status:** set page and instance page built;
item pages and the map layer open.

The chain chest → loot table → item is described in
[`../fachbereiche/truhen.md`](../fachbereiche/truhen.md). This file keeps only
the work items.

## Built

- `tools/lootgraph.py`: one resolver for the loot graph, with the conditions of
  a filtered table (`requiredClass` as a semicolon list, `requiredDifficulty`,
  race, level cap, world event) and the `weightedTreasureTableId` link.
- `tools/build_truhen.py` → `daten/beute-truhen.json`: 172 chests in 44
  instances, 1,412 equipment set pieces of 264 sets.
- Set page: block **Woher die Teile kommen** with chests, barter, vendors,
  quests and crafting per kind and number of pieces; the card's chest row names
  instance, tier, class and chance.
- Instance page: block **Sets aus den Truhen**, folded, one entry per chest
  series with its tiers and one line per class with its sets and chance.
- `itemnamen.sauberer_setname()`: set names without the exporter's `/n`,
  `[p]` and „Höchststufe“ markers; set titles are clean now.
- Tests: `tests/test_truhen.py`, `tests/test_instanz_seite.py`,
  `tests/test_sets_seite.py`.

## Open

1. **Item pages.** A set piece's own page still names only the chests its
   barter **cost** drops from. It should name its own chests (instance, tier,
   class, chance) — the data is there, the group label `source_chests` already
   exists in `php_viewmodel.item_view()`.
2. **Map layer.** Chest markers are already drawn behind the map switch
   **Truhen** (`tools/build_kartenebenen.py`, category 72). With the container
   behind each `did`, a chest dot could name the sets it yields instead of only
   its kind name.
3. **Instances without sets.** 123 of 167 instances keep only the flat loot list
   from `instanceLoots.xml`: their chests yield gear that belongs to no set
   (the Anvil of Winterstith, for example) or only tracerys. If those pages are
   to name gear too, the rule has to change from "set pieces" to "equipment of
   the chest's own item level" — and that needs a decision, because the scaled
   tables name hundreds of variants.
4. **Classless fallback tables.** Three chests in Remmorchant list class sets
   only through the class-neutral scaled table at 0,05 %. They stand as one
   "Alle Klassen" line with up to 30 sets; splitting that line by the set's own
   class requirement would read better.
