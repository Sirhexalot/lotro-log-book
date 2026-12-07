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
