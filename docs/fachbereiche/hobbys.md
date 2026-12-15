# Hobby find areas and the hobby pages

Status 15.12.2026. Data basis: published catalogue build 2026-12-15 (client
patch of 09.12.2026); the hobby fields are unchanged and the data run was
repeated against the new catalogue. Item sources and both hobby pages are built
and tested.

## Data

`tools/build_hobbys.py` reads `hobbies.json` from the neutral catalogue
(`LLB_CATALOGUE`, default `~/.cache/llb-catalogue`) plus `catalogue.json` (area
tree) and `daten/karten.json` and writes `daten/hobbys.json`. The published
build of 15 December 2026 keeps the same two hobbies, 580 items and 80 areas;
the builder follows `LLB_CATALOGUE` like the other catalogue readers:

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

## Pages

- List `/de/hobby/` · EN `/en/hobby/` · FR `/fr/passe-temps/` (no filters: two
  entries), menu under *Erfolge*. Template `hobbys/list.twig`, class
  `php/src/Hobbys.php`, index `hobby-index.json`.
- Detail `/de/hobby/<ID>/`: name, description, minimum level, the five titles
  with the proficiency each needs, the find areas with item counts and the item
  list with area and proficiency window. Template `entity/hobby.twig`, page
  models `page-hobby/` plus the entity shards the router checks.
- From six items the list carries the shared filter (`FilterRegeln`,
  `related_direct_list_max`): search, the **Fundgebiet** facet with counts and
  block loading of 30. The facet replaces the find area list above the items —
  the areas appear once, with their item counts, and the option keys are the
  ones the rows carry (map id where the area resolved, English name otherwise). The rows ship with the page (`#hobby-filter-data`), so
  no request is made; `web/hobbys-filter.js` mounts the component and the
  server-rendered list stays the no-JavaScript answer. The component loads at
  the end of the body, so the script waits for `MQL_FILTER_UI` instead of
  relying on the defer order.
- Sitemaps: three addresses per language (list + two hobbies).
- The list and detail pages carry the same shell, breadcrumb and language
  switch as every other page; the detail page is a catalogue page, so it keeps
  its stable client id.

## Open

- Tasks hand-in as a second item source group (551 tasks, 549 items) — the rows
  have no page and stay text.
