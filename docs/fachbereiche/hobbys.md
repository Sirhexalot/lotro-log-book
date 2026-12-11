# Hobby find areas and the hobby pages

Status 11.12.2026. Data basis: client patch of 09.12.2026 (catalogue build
2026-12-09). The item side is built and released with the next website release;
the two hobby pages are planned, not built yet.

## Data

`tools/build_hobbys.py` reads `~/.cache/llb-catalogue/hobbies.json` (from
`llb.catalogue.hobbies`) plus `catalogue.json` (area tree) and
`daten/karten.json` and writes `daten/hobbys.json`:

- `hobbys`: the two hobbies with name, description, minimum level, icon and the
  five titles with the proficiency each needs;
- `item_sources`: 580 items, each with the areas the client's find profile
  offers it in and the proficiency window (`min`/`max`);
- every area gets a link only when its localized name matches exactly one entry
  of our area tree; the link then goes to the map of that entry or, when the
  entry has no own map, up its parents (70 of 80 names resolve this way; two are
  ambiguous, four unknown, four without a map and stay text).

The area link is resolved against our own tree on purpose: the client's
`Area_Region` holds only five coarse region records and would add almost
nothing. The four hobby tools (rod, birding kit and their "Basics" guides) carry
no find profile and stay out.

`build_items.py` adds the 580 items to the item set with name, quality and item
level from the neutral item catalogue, because no reward, vendor or recipe
names them.

## Item page

The item page's „Woher" carries one group **Hobby** with a row per area:
area name (linked where resolved), hobby name and `Fertigkeit min–max`. The
counter and the tabs are unchanged. Source: `ItemContext.hobbys` from
`daten/hobbys.json`, group in `tools/php_viewmodel.item_view`.

## Open

- Hobby list `/de/hobbys/` and detail pages `/de/hobby/<ID>/` (DE/EN/FR), menu
  under *Erfolge*, sitemaps and the six new addresses.
- Tasks hand-in as a second item source group (551 tasks, 549 items) — the rows
  have no page and stay text.
