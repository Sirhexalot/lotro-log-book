# Character advisor recommendations

## Current slice

- [x] Validate the advisor with a fresh local Companion import.
- [x] Add on-demand equipment candidates for a selected gear slot. Candidates use the imported class, race and level, the client's slot mapping and the existing item-requirement rules.
- [x] Compare item level only as an initial signal; label the limitation and do not claim that a candidate is a definite upgrade.
- [x] Keep the full item catalogue lazy-loaded until the player asks for candidates.
- [x] Compare the stats (30.11.2026): candidates are split into “better in every stat” and “other stats in exchange”; the item level stays the gate and the tie-breaker. Values come from `tools/build_ratwerte.py` (`web/gegenstand-werte.js`, labels in `web/gegenstand-wertarten-<sprache>.js`), loaded only when candidates are requested. The Companion import and the exporter use the same symbolic stat keys, so both sides need no mapping table.
- [x] Set check (30.11.2026): a folded block in the gear panel names the sets the character wears (piece count, bonus tiers reached, next bonus) and, on a button, the sets among the suggestions plus a “better set?” list. Data from `tools/build_rat_sets.py` (`web/rat-sets.js`, generated and ignored by git), loaded only when the block is opened. Only sets with at least two catalogue members and names without client markers are kept; a bonus stat without a label is not shown. “Fits” is stated, not scored: wearable, pieces above the worn effective level, bonus threshold reached, and the bonus names one of the character’s three strongest offensive stats from the import.
- [x] Direct slot comparison (30.11.2026): after requesting suggestions, a dropdown selects a comparable alternative and shows the worn item beside it with aligned stat rows and deltas. If the selected item belongs to a set, its actual pieces are shown below with worn/selected/missing states and the piece count before and after the choice; set data is loaded only when an alternative is selected. Player text and labels are localised in DE/EN/FR.
- [x] Item page comparison (01.12.2026): the item page shows the worn piece of the same slot beside the shown item — slot map, worn picker for two-piece slots, deltas, verdict, source line. Values come from the page model (symbolic keys, game units) and the import (hundredths, divided once); scalable items are evaluated at the client's effective item level, without a curve the stated values stay and the surface says so. Armour now follows the Companion export on the item page, so page, advisor and import share one basis. The rules live in `web/wertevergleich.js` and are used by both surfaces; hidden without an imported save; no character data reaches the server. Tests: `tests/browser_gegenstand_vergleich.js`, `tests/test_gegenstandsvergleich.py`.
- [x] Scaled stat comparison (30.11.2026): `tools/build_ratwerte.py` reads each catalogue item's stat-to-progression references from the installed client's `items.xml` and the matching curves from `progressions.xml`. The generated lazy-loaded value file stores numeric indexes to keep the payload compact; `web/ratgeber.js` evaluates array and linear-interpolation curves at the candidate's effective item level. A scalable candidate without a client curve remains incomparable. Verified with the Fell-padded Helm curve and the live browser comparison test.
- [x] Class main-stat priority (30.11.2026): `tools/build_ratwerte.py` derives each class's highest-contributing stat to physical or tactical mastery from Companion's `statContribs.xml`. A candidate that loses this stat cannot enter the upgrade list; it is kept only in the explicitly labelled trade list. All 12 classes are covered by the client file, including the Hunter's Agility priority.
- [ ] Verify the candidate list on the real local character in German, English and French.
- [ ] Verify the set check on a real character that wears actual set pieces; the local import (Feldobar) wears “Helden” gear outside every set, so only the “no set” wording was seen live.

## Remaining work

- [ ] Verify the comparison on a real Companion import containing scalable worn pieces. Synthetic browser coverage now evaluates candidate curves at the effective level; a real character round-trip is still outstanding.
- [ ] Tracerries (socketed “Muster”) are not compared; a legendary item keeps the reforge hint.
- [ ] A candidate that loses in every stat does not appear at all. Decide whether such items deserve a muted third list instead of silence.
- [ ] Replace the placeholder “Continue playing” panel with progress-based suggestions from the imported quest/deed state and the existing epic, deed and quest-finder catalogues.
- [ ] Keep missing journal entries neutral; do not infer that a quest is available or unfinished from absence alone.
- [ ] Test each recommendation surface with synthetic imports, in all three languages and on mobile.

All character data and recommendation calculations remain in the browser. Never include a real character export in generated or published data.
