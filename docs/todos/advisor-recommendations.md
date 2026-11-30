# Character advisor recommendations

## Current slice

- [x] Validate the advisor with a fresh local Companion import.
- [x] Add on-demand equipment candidates for a selected gear slot. Candidates use the imported class, race and level, the client's slot mapping and the existing item-requirement rules.
- [x] Compare item level only as an initial signal; label the limitation and do not claim that a candidate is a definite upgrade.
- [x] Keep the full item catalogue lazy-loaded until the player asks for candidates.
- [x] Compare the stats (30.11.2026): candidates are split into “better in every stat” and “other stats in exchange”; the item level stays the gate and the tie-breaker. Values come from `tools/build_ratwerte.py` (`web/gegenstand-werte.js`, labels in `web/gegenstand-wertarten-<sprache>.js`), loaded only when candidates are requested. The Companion import and the exporter use the same symbolic stat keys, so both sides need no mapping table.
- [x] Set check (30.11.2026): a folded block in the gear panel names the sets the character wears (piece count, bonus tiers reached, next bonus) and, on a button, the sets among the suggestions plus a “better set?” list. Data from `tools/build_rat_sets.py` (`web/rat-sets.js`, generated and ignored by git), loaded only when the block is opened. Only sets with at least two catalogue members and names without client markers are kept; a bonus stat without a label is not shown. “Fits” is stated, not scored: wearable, pieces above the worn effective level, bonus threshold reached, and the bonus names one of the character’s three strongest offensive stats from the import.
- [ ] Verify the candidate list on the real local character in German, English and French.
- [ ] Verify the set check on a real character that wears actual set pieces; the local import (Feldobar) wears “Helden” gear outside every set, so only the “no set” wording was seen live.

## Remaining work

- [ ] **Compute scaled values at the effective item level (30.11.2026).** The import writes stats in hundredths (41.900 agility = 419; `wertAnzeige()` divides), and the catalogue holds the values of the item's **stated** level. In game, an item with its own curve applies its **effective** level (base 192 → ≈400 at character level 123), so import and catalogue still differ for those pieces. Ship the per-stat progressions (`stats.xml` + `progressions.xml`) with the stat export so the browser can interpolate a candidate's stats at its effective level (`MQL_SKALIERUNG`). Until then those candidates stay uncompared and the worn item is only compared when both sources agree within 1.5×.
- [ ] Verify the comparison on a real import after that: feet and ears already produce plausible deltas (e.g. „Stiefel des Helden“ +603 Rüstung, +2.217 Ausweichen, −971 Kritischer Treffer), curve slots stay at item level.
- [ ] Tracerries (socketed “Muster”) are not compared; a legendary item keeps the reforge hint.
- [ ] A candidate that loses in every stat does not appear at all. Decide whether such items deserve a muted third list instead of silence.
- [ ] Replace the placeholder “Continue playing” panel with progress-based suggestions from the imported quest/deed state and the existing epic, deed and quest-finder catalogues.
- [ ] Keep missing journal entries neutral; do not infer that a quest is available or unfinished from absence alone.
- [ ] Test each recommendation surface with synthetic imports, in all three languages and on mobile.

All character data and recommendation calculations remain in the browser. Never include a real character export in generated or published data.
