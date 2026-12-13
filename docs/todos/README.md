# Open work orders

This folder is the binding location for open, technically
feasible work orders of the website repository.

Currently open are:

- [`aufgabenstatus-manuell.md`](aufgabenstatus-manuell.md) – tick off quests and deeds
  manually; a matching Companion import overwrites the manual
  entries.
- [`entitaetenvertrag-abgleich.md`](entitaetenvertrag-abgleich.md) –
  reconcile the entity contract per entity and UI appearance against code and tests.
- [`flaechen-auftraggeber-landmarke.md`](flaechen-auftraggeber-landmarke.md) –
  frame quest giver and landmark sections with the shared surface.
- [`gebietsansicht-gemeinsam.md`](gebietsansicht-gemeinsam.md) – shared
  area view for map and overviews.
- [`gegenstandsseite-quellgruppen.md`](gegenstandsseite-quellgruppen.md) –
  order source groups on item pages.
- [`gegenstandsseiten-woher-wofuer.md`](gegenstandsseiten-woher-wofuer.md) –
  extend item pages with sources and uses.
- [`klassen-voelker-filter.md`](klassen-voelker-filter.md) – extend class/race profiles
  with verified quest, deed and equipment filters.
- [`release-komponenten.md`](release-komponenten.md) – separate releases and uploads by
  component.

Decision papers that are not website work orders in themselves:

- [`shader-und-highres.md`](shader-und-highres.md) – what the live ground PoC
  shows against bake and radar, what `client_highres.dat` adds (with numbers),
  which shaders the client carries and whether they can be taken over; options
  A/B/C with a recommendation.
- [`scene-calibration.md`](scene-calibration.md) – what the 29 game screenshots
  (night and day, Bree and Tinnudir) prove about sun, ambient, fog and gamma,
  which night profile key fits in RGB steps, and the lantern point-light evidence.
- [`objekte-umbau.md`](objekte-umbau.md) – the object layer rebuilt: LOD per
  instance, visibility separate from it, generated tree far cards, staged
  loading and one shared pool, with the measured triangle, load-time and GPU
  numbers per region and the decisions behind them.
- [`boden-diagnose-2026-12-13.md`](boden-diagnose-2026-12-13.md) – read-only
  findings on the client's terrain renderer: shaders, material templates and the
  selector, the rectangular raster and the object layer, with open questions and
  the evidence paths.
- [`atlas-stand-2026-12-13.md`](atlas-stand-2026-12-13.md) – the verified state
  of the 3D atlas: ground reader, light, sun angle, water, second house colour,
  decal export, the stand on 8840, the open tiled raster, the vegetation rules and
  the queue.

A plan under `~/.opencode/plan/` is only a working draft. As soon as a
work order counts as a project TODO, the authoritative version lies here. Completed
TODOs are moved to `docs/archiv/`, not deleted.
