# Landmark map view

**Status as of:** 15.12.2026. **Status:** implemented in the PHP landmark
detail pages and rebuilt against the published 2026-12-15 catalogue.

Each landmark page with a landscape map now includes a map of every catalogue
landmark assigned to that same map. It reuses the map frame and point
coordinates from `daten/landmarken.json`; mapless rooms and landmarks without
an evidenced map remain outside the overlay. The list below the map links each
point to its own landmark page.

The 2026-12-15 catalogue carries all 6,000 `placements` over 2,761 landmarks
(5,956 after the 36 developer-marker entries are dropped). `tools/build_landmarken.py`
reads them through `--katalog`/`LLB_CATALOGUE`; the primary place and pins keep
the old world-layer rule, and every recorded placement is kept as `placements`
with its coordinates and, when a map frame holds it, its map id and pin. The landmark page shows a
`Platzierungen` list when more than one distinct placement exists; no link is
invented for a placement outside every known map frame.

Names the client keeps as developer markers (`TBD`, `DNT`, `HIDING CONTENT`)
are no landmarks. `tools/build_landmarken.py` drops them through
`tools/platzhalter.py` before page models, lists and map shards are built, so
such an entry has no page and no pin (`AGENTS.md`, 11.12.2026).

The view uses the same game-map / terrain choice as the resource detail pages,
stored in `mql.vorkommenansicht`. If the terrain preview is unavailable, that
choice is disabled. Map shards are generated per map and language under
`web/landmarken-karte/` by `write_landmark_map_shards()` in
`tools/build_php_data.py` and are released as data.

## Personal discovery evidence

The map shard joins `landmarkDetection` conditions in the Companion lore for
quests and deeds to stable landmark IDs. The browser evaluates those references
against the active character's local imported `quests`, `deeds` and `laufend`
fields in `localStorage`; no character data is sent to PHP.

A completed quest or deed is evidence only when its objective requires all its
conditions. An optional landmark condition is counted only when its condition
is explicitly complete in the running objective state. A point without a
positive match is labelled **“No evidence in the import”**, not undiscovered:
the export has no general landmark-discovery list, and many landmarks have no
quest or deed detection condition at all. The distinction is shown only when a
character is imported.

Map images and terrain previews use the existing client-exported assets. No
third-party or estimated coordinates are added.

## Checks

- `tests/test_fraktionen_landmarken.py`: point projection and page links.
- `tests/test_release_components.py`: shard files are included in the data
  component.
- `node --check web/landmarken-detail.js`.
