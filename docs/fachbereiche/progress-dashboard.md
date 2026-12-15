# Character progress dashboard

The progress page keeps the Companion import controls and adds a personal
dashboard above them when a character is active. The home page uses one map
hero with catalogue search and a map link in both states. With no character it
introduces the catalogue and links to the import; with an active character it
greets the player, leads to the dashboard and shows available progress. The
character switch remains the shared menu control.

Character data is read from `mql.charaktere` in the browser. It is not sent to
PHP or included in generated files. The dashboard's compact catalog index
(`fortschritt-index-<language>.js`) contains only quest/deed IDs, levels and
regions, the six region marks of the world map and the number of crafting
tiers per profession; `tools/build_php_data.py` generates it from the
localized catalogues. The full descriptions, objectives and rewards are not
copied into this index.

## What the page shows

- **Suggestions first**, directly under the character line: one card per topic
  with the next epic chapter, deeds with evidenced partial progress, reputation
  close to the next tier and recipes missing from a complete recipe import.
- **Four tiles** with the catalogue total next to the imported number:
  “3.176 von 15.118 · 21 %”, the same for deeds, landmarks and crafting tiers,
  each with a bar and a link to the matching list.
- **Regions**, default as a card list and switchable to the world map. The
  cards show region, share, bar and “done of catalogue”; the map places a ring
  on each of the six drawn regions at the position the game itself uses
  (`lotro-data/map-definitions.json`, the same source as the adventure overview). “Ohne
  Landschaft” is a card of its own, never a ring on the map. The chosen view
  and kind (quests/deeds) are stored in `mql.fortschritt.ansicht` and
  `mql.fortschritt.art`.
- **Level bands** 0–10, 11–20, … as bars with counts and shares; the band of
  the imported level is marked “deine Stufe”.
- **Crafting** one row per imported profession with one box per tier, filled
  for mastered tiers, and “14 / 17”.
- On the home page, compact tiles under the actions show imported quest and
  deed counts, mastered crafting tiers and positively evidenced landmarks.
  Quest, deed and crafting totals come from `fortschritt-zahlen-<language>.js`;
  the landmark tile shows only the count of verified discoveries. The compact
  **Nächste Schritte** strip (next epic quest, one deed, one reputation) loads
  after the first paint and stays hidden whenever the active character has no
  actionable suggestions.

Missing import categories are not presented as zero progress. A catalogue total
is context, not a claim that every entry is independently available to the
character.

## Recommendation data

`fortschritt-empfehlungen-<language>.js` contains compact deed condition
indexes, recipe names/professions/tiers and only reputation thresholds present
in the local Companion lore. It contains no character state. The browser loads
it together with `epik-<language>.js`, `epik-kapitel.js` and `referenz.js` after
the index, so the cards are visible without a click. The browser uses the active
import to suggest the first open epic chapter only when quest import is
complete, deeds with evidenced partial-condition progress, known reputation gaps
where both point thresholds are present, and recipes not in a complete recipe
import. Recipes carry their “Stufe” (the item level of the result): a recipe
above the character's level is not suggested, because the character cannot use
its result yet. Within the highest reachable crafting tier the most advanced
usable recipes come first. Unknown reputation points and incomplete imports do not become zeroes
or negative claims.

The epic suggestion follows the catalogue's schema-3 station model
(`web/epik-kapitel.js`, shared with the epic view):

- Each station is one story step. Any completed member (including a solo or
  group variant or an instance part) fulfils the station; a fulfilled station
  also marks its catalogue `implies` stations as fulfilled. Side entries never
  become stations and never count or fulfil a chain.
- Stations with `counts_progress: false` (prologues) are shown in the epic view
  but never count and never produce a suggestion.
- “Before the Shadow” is a separate starting epic (`start: true` on the chain /
  `start: 1` in `tools/build_epik.py`); the dashboard skips it unless the
  character already has progress in that chain.
- The suggestion names the earliest open counted station and links a
  representative member (a solo variant or chapter row first). It does not
  claim that the quest is currently acceptable.

## Landmarks

Landmark progress uses the same positive-evidence rule as the map detail view.
`landmarken-karte/index-<language>.js` contains each landmark's qualifying
quest/deed detection references. A completed required detection or a completed
condition in an in-progress entry counts as confirmed; absence of evidence is
not treated as undiscovered. The share uses only the landmarks that can be
evidenced at all (currently 1.793 of 2.809) as its denominator, so the number
does not suggest that the remaining places are undiscovered.

## Checks

`tests/browser_fortschritt_dashboard.js` covers the page states in all three
languages at desktop and mobile width; `tests/test_epik_kapitel.js` pins the
station status, variants, implications, progress count and starting-epic rule;
`tests/test_fortschritt_dashboard.py` pins the index contents (rows, region
positions, tier counts, all languages). The real-export check uses the local
Companion folder and does not upload it.
