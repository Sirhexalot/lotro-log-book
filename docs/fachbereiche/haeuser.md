# Houses and homesteads

Status 15.12.2026. Data basis: published catalogue build 2026-12-15 (client
patch of 09.12.2026).

## Data and page

`tools/build_housing.py` reads the neutral `housing.json`
(`LLB_CATALOGUE`, default `~/.cache/llb-catalogue`) and writes
`daten/housing.json` for all three languages. `tools/housing_viewmodel.py`
resolves one language into `phpdata/<lang>/housing-index.json`; the PHP class
`php/src/Housing.php` and template `php/templates/housing/list.twig` render the
page at `/de/haus/`, `/en/housing/` and `/fr/maison/`, linked from the *Welt*
menu and listed in `sitemap-seiten.xml`.

The page shows each settlement with the template fields from the catalogue:

- `house_plots`: house plots on the settlement template;
- `initial_instances`: initial neighbourhood instances;
- `rollout_step`: instances added per rollout step;
- `occupancy_threshold`: occupancy threshold shown as a percentage (for example
  `80 %`).

Under each settlement every house lists its address, type, localized
description and localized `characteristic_traits` (such as “Heim in Breeland”,
“Reist zu Eurem eigenen Haus”), plus premium and kinship flags where present.
Missing values are omitted; no price or neighbourhood count is derived.

The 2026-12-15 catalogue has 227 houses in 13 homestead templates. Two
catalogue templates are developer test records (`Estate Test Template`,
`Kinship Keep Prototype`) with three test lots; they are not live player
content and stay out, just like test areas for other entity pages. The built
data therefore contains **11 homesteads and 224 houses**; the omitted
catalogue totals remain in `counts` in `daten/housing.json`.

## Checks

- `tests/test_housing.py`: test templates stay out, all homestead template
  fields are present, traits are localized, all three language indices build
  and the page wiring exists.
- `tests/browser_haeuser.js`: page renders DE/EN/FR, menu entry and fields on
  desktop and mobile.
