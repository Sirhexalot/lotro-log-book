# Milestones as their own output

A list of every milestone with coordinates, its area and the stable-master it
belongs to. Requested because a player asked for exactly that list.

Status: **not started**. To be built after the current strand; the analysis
below is done and the numbers are measured.

## Evidence (German build 2026-12-07)

| Finding | Value |
|---|---|
| Milestone markers (class 804, marker category 55) | 351 |
| Markers with coordinates and a landblock | 351 |
| Markers with an area name via `landblock-areas.json` + export `areas.json` | 351 / 351 |
| Markers within 2 coordinate units of a stable-master | 318 / 351 |
| Median distance to that stable-master | 0.19 |
| Travel skills total | 289 (95 return, 77 guide, 71 muster, 46 other) |
| Travel skills whose name matches a travel node exactly | 61 |
| Remaining skill names (regions such as "Bree", "The Shire") | 228 |

The spatial assignment works: 318 of 351 stones sit close enough to one
stable-master to be assigned without guessing. The skill names mostly describe
regions, not nodes, so only an exact match may become a relation.

## Proposal

1. `milestones-<lang>.json` with one record per stone:
   `{id, position: {lon, lat}, area, nearest_node: {id, name, distance}}`
   for all 351 markers.
2. Edge `milestone → station`, kind `at_station`, attributes `{distance}` —
   only where the distance is below 2 units.
3. Skill → station only on an exact name match; the other 228 stay listed as
   unresolved, not guessed.
4. LOTRO Companion has no equivalent: `Milestone` appears there only as a map
   category in `MarkerUtils`/`MarkerClassifier`, without a link to travel.

## Boundaries

- **Spatial assignment stops at 2 units.** Beyond that the nearest
  stable-master may belong to another settlement; the stone keeps its position
  and area but gets no `at_station` edge.
- **Skill names match exactly or not at all.** Region names are no evidence for
  a node; the 228 unresolved skills remain an open, optional curation, not a
  requirement for the milestone list.
- The area name comes from the client's landblock tables, not from a map pin; a
  stone without a resolvable area keeps the field empty.

## Open questions

- Does the list need the travel skill per stone at all, or only stone →
  stable-master?
- Should unresolved skills appear on the station page as "named after this
  region" without a link, or stay out entirely?
