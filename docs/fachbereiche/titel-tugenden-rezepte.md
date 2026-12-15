# Title, virtue and recipe sources

Title and virtue pages take their quest/deed sources from the neutral
catalogue's `grants` edges. Title client IDs are grouped with the existing
`name_key` rule in `build_titel.py`; protected page IDs stay separate and
unprotected members follow that builder's existing selection rule. Only source
quests and deeds present in the published language catalogue are linked.
Virtues join edges directly by their stable ID. The page model resolves names,
area labels and canonical routes during the build.

The 7 December 2026 reconciliation found title-source gaps/surpluses of
0/11 (DE), 5/3 (EN) and 3/29 (FR); virtue sources matched in all three
languages. The page model now uses the edge-derived union, so those differences
are removed. The regression test checks 2,592 published title sources and 592
virtue sources per language.

Recipe ingredients, optional ingredients and result variants come from the
neutral recipe catalogue (`recipes.json`). The recipe integrity test compares
all three language payloads against that source; item pages do not gain a
reverse “used in” view.

## Catalogue build 15.12.2026

`build_titel.py` now reads titles from the published neutral catalogue
(`titles.json`; the old `lotro-data` export remains a fallback) and carries a
title's `placement` (`before`/`after`) when all merged names agree on it. Title
pages show the placement as a chip (`word.placement`); a title without a
consistent placement stays without that chip.

Virtues come from the neutral `virtues.json` as well and keep the new fields:
localized description, maximum rank, minimum level, icon and trait id. The
virtue page shows the description and the facts `Benötigt Stufe` and
`Höchstrang`; the icon joins `build_icons.py` and is rendered through the
shared entity header symbol. Old catalogues without these fields still build
the source lists without inventing values.

Recipes carry five additional fields in `web/rezepte-<lang>.js` and
`tools/php_viewmodel.recipe_view`: experience (`xp`), guild recipe (`guild`),
one-time recipe (`one_time`), facility/maker (`facility`) and cooldown
(`cooldown`, seconds from the client's cooldown table: 2,262 recipes with
64,800, 237,600 or 583,200 s). The recipe page lists them in its classification
block; booleans show `Ja`/`Nein`, missing values are omitted, and the cooldown
is formatted as whole days and hours (for example `2 Tage 18 Stunden`).
`build_titel.py` also carries each title's localized client `template` as
`tpl` when merged records agree; title pages show it as a `Titelvorlage` fact
and derive the ranked note from the template. The recipe tests
(`tests/test_katalog_20261215.py`) check the 27-column payload and all three
languages.
