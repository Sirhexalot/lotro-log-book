# Milestones as their own output

A list of every milestone with coordinates and its area. Requested because a
player asked for exactly that list.

Status: **not started**. To be built after the current strand; the analysis
below is done and the numbers are measured.

## What a milestone is

A milestone is a **world object**, not a travel skill and not a part of the
travel system. The "return to X" skill belongs to the travel system, not to the
object. There is no evidenced relation between a milestone and a stable-master.

Correction of 07.12.2026: an earlier draft proposed a `milestone → station`
edge with a distance attribute. That was an invention, not a statement of the
game, and is withdrawn.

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

The distance figures are **proximity only**. They say that most stones stand
near a stable-master, not that the game links the two.

## Proposal

1. `milestones-<lang>.json` with one record per stone:
   `{id, position: {lon, lat}, area}` for all 351 markers of class 804.
2. `nearest_node` is optional and only orientation for the reader: a name and a
   distance in the record, explicitly **not** a relation and **not** an edge.
   Leave it out entirely when a clean data file without a derived field is
   preferred.
3. **No `at_station` edge.** No `attributes.distance`. No milestone-to-travel
   relation of any kind.
4. Skill → station only on an exact name match (61 of 289); the other 228 stay
   unresolved and are not guessed.

LOTRO Companion has no equivalent: `Milestone` appears there only as a map
category in `MarkerUtils`/`MarkerClassifier`, without a link to travel.

## Boundaries

- Coordinates and area are the whole evidence. A stone without a resolvable
  area keeps the field empty.
- Proximity is good enough for a hint (318 of 351 within 2 units) and too weak
  for a relation.
- Skill names match exactly or not at all; region names are no evidence for a
  node.

## Open questions

- Should `nearest_node` be part of the file as orientation, or stay out?
- Does the list need the travel skills at all, or only position and area?
