# Character progress dashboard

The progress page keeps the Companion import controls and adds a personal
dashboard above them when a character is active. The home page preserves its
existing visitor hero when no character is selected; with an active character,
the hero is replaced by a compact four-part entry for quests, deeds, landmarks
and crafting. The character switch remains the shared menu control.

Character data is read from `mql.charaktere` in the browser. It is not sent to
PHP or included in generated files. The dashboard's compact catalog index
(`fortschritt-index-<language>.js`) contains only quest/deed IDs, levels and
regions; `tools/build_php_data.py` generates it from the localized catalogs.
The full descriptions, objectives and rewards are not copied into this index.

Quest and deed completion is shown as counts, grouped both by region and by
level bands: 0–10, then 11–20, 21–30, and so on. The regional groups also show
their level bands. Missing import categories are not presented as zero progress.
The catalog count is context, not a claim that every entry is independently
available to the character.

Personal suggestions are folded and loaded only when opened. Their separate
`fortschritt-empfehlungen-<language>.js` payload contains compact deed condition
indexes, recipe names/professions/tiers and only reputation thresholds present
in the local Companion lore. It contains no character state. The browser uses
the active import to suggest the first incomplete epic quest only when quest
import is complete, deeds with evidenced partial-condition progress, known
reputation gaps where both point thresholds are present, recipes not in a
complete recipe import, and the class profile for the imported class/race/level.
Unknown reputation points and incomplete imports do not become zeroes or
negative claims. This panel is intentionally on demand so the main dashboard
does not download recommendation data until a player opens it.

Landmark progress uses the same positive-evidence rule as the map detail view.
`landmarken-karte/index-<language>.js` contains each landmark's qualifying
quest/deed detection references. A completed required detection or a completed
condition in an in-progress entry counts as confirmed; absence of evidence is
not treated as undiscovered. The UI shows the number of confirmed discoveries,
never a completion ratio.

Crafting shows each imported profession, its latest recorded tier and the
number of mastered tiers. Recipe completeness remains in the crafting browser,
where the import metadata is available. The page is responsive and is
checked in all three languages with and without a character at desktop and
mobile widths. `tests/browser_fortschritt_dashboard.js` covers the page states;
the real-export check uses the local Companion folder and does not upload it.
