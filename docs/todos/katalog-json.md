# Catalogue JSON: one format for plugin and website

Status 05.12.2026. The full plan is `~/.opencode/plan/lotro-katalog-json.md`; this
file is the project checklist. It covers the neutral catalogue and the move to
all entities.

## Done and green

- Phase 0: reference frozen at `~/.cache/llb-catalogue-reference` (SHA-256 per
  file), field comparison tool `MagicQuestLog/tools/compare_catalogue.py`.
- Phase 1: builder writes `catalogue.json`, `catalogue-details-<lang>.json` and
  `edges-<lang>.json`; `Quests_*.lua`, `Deeds_*.lua`, `QuestDetails_*.lua` and
  `manifest.json` are byte-identical (fields and bytes).
- Phase 2: `build_daten.py` reads the catalogue, no lupa; `web/daten-<lang>.js`
  and `web/daten-taten-<lang>.js` are identical for DE/EN/FR against the old Lua
  pipeline.
- Hidden test/developer content stays in the data (`hidden: true`, reason) and
  is filtered by both writers; 483 filtered + 91 placeholder quests, 6
  placeholder deeds.
- Edge vocabulary fixed at 15 kinds; the builder emits `prerequisite`, `reward`,
  `located_in` (64,381 edges per language).
- DAT exports moved from iCloud to `~/Developer/Lotro/lotro-data`; scripts use
  `MQL_DATA` or the new default. iCloud stays an untouched archive.

## Done: package (Phase 3)

`lotro-dat-exporter` is a package (`lotro_dat_exporter`, `pyproject.toml`). The
builder, `game_maps`, `deed_locations`, `overrides.json` and the Lua writer moved
there; the plugin and website call the module as a CLI
(`python3 -m lotro_dat_exporter.catalogue`, with the repository as working
directory) and exchange only files. The plugin's old builder files are deleted.

Still duplicated on purpose: `MagicQuestLog/tools/game_maps.py` (the website's
map tree imports it until the class/area/region stage). A test in the exporter
(`tests/test_game_maps_sync.py`) fails if the two copies drift.

## Then: full coverage, relation density first

item → recipe → vendor/barter → set → instance/boss/loot → landmark →
title/virtue → faction → resource → travel → class/area/region.

Per entity, identical every time:

1. adapter in `lotro-dat-exporter/catalogue/<entity>.py`, reading today's inputs;
2. one row per output field in `docs/sources.md` (source property, stored or
   derived);
3. byte-equality test against today's output (`Quests_/Deeds_<lang>.lua`,
   `web/daten-<lang>.js`, `phpdata`);
4. only then delete the old generator path.

Re-home, do not rewrite. The semantics already exist in the generators.

Blocking detail found while wiring the edges: `dropped_in` (instance loot) needs
the chest/loot data that today lives in the website repo (`build_truhen.py`,
`beute-truhen.json`). It must become an exporter input before instance/boss/loot
can emit edges.

## Final deliverable: ER diagram (after the last entity)

- `lotro-dat-exporter/docs/erd.md`, linked from `catalogue.schema.md`.
- Mermaid `erDiagram`, **generated from the schema and the edge vocabulary**, not
  hand-drawn, so it cannot drift.
- All 15 edge kinds appear. An entity without evidenced edges still appears, but
  without invented lines.
- Cardinalities only where evidenced: `||--o{` for "occurs", no invented minima
  or maxima (see `entity-model.md`: "No cardinality contract").
- Check both render paths: GitHub Mermaid and `lotro-log-book/tools/build_doc_pdf.py`.

## Open data question

`rewards-stats-2026-11-06` (newer) adds stat fields, four extra frames and four
other German item names. The catalogue pins the base `rewards-2026-11-06` for
byte equality; adopting the stats export is a data decision of its own.
