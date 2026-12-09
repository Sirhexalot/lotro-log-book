# Entity detail pages

One skeleton for every entity detail page, one width, one component per
building block. The binding list of sections per entity lives in the
[entity contract](../datenraum/lotro-datenraum-entitaeten.json) under
`detailseiten`; this file explains the rules behind it.

## Rule

**Every entity detail page uses the header's shell width and the same five
zones. Its sections come from shared building blocks; a page never builds its
own place block, reward row, objectives fold or fact grid.**

## Width

- `--huelle` in `web/gemeinsam.css` is the one container width: 100 %, from
  768/992/1200/1400 px 720/960/1140/1320 px. The header uses it on every page.
- Entity pages carry `entity-detail-layout` (or `katalog-detailraster`) and
  therefore run over the full shell width; `.katalog-inhalt article { max-width:
  960px }` applies only to text pages.
- Reading text keeps its measure: `.katalog-detailraster .katalog-text` stops at
  68 characters. Sections, tables and relation lists use the full width.
- No section sets its own page width. A value table may limit its column inside
  the grid, never the page frame.

## Zones

| Zone | Content | Building block |
|---|---|---|
| Kopf | Type, symbol, name, way back to the list | `entity/_header.twig` |
| Lage | Chips, progress, level range | `entity/_progress.twig`, `.katalog-chip` |
| Inhalt | Description, facts, values, rewards, objectives; the place beside it | `flaeche`, `fakten`, `belohnungen`, `ziele`, `ort` |
| Beziehungen | Sources, uses, related entries — as tabs only from two areas | `reiter`, `entitaeten-listen.js` |
| Abschluss | Actions: map, crafting list, back | `.llb-aktionen`, `.llb-knopf` |

A zone without data disappears completely. No empty heading, no placeholder
line, no reserved column.

## Block spacing

**A block gives the gap below itself; the next one adds none** (09.12.2026).
`web/katalog.css` owns the rule for every entity detail page, not the single
page:

| Between | Gap |
|---|---|
| two blocks (surfaces, facts, lists, actions) | 16 px (`--llb-block-abstand`) |
| two head parts (title, chips, meta line, filter link, type line) | 8 px |
| a tab bar and its own panel | 0 px (the bar overlaps by one pixel) |
| two blocks inside a stack of the reading column or the detail grid | 16 px (`row-gap`) |

Consequences that keep the rhythm without per-page work:

- A hidden or missing block leaves no gap behind, because the gap belongs to
  the block that exists.
- A container ends exactly once: its boxes carry no margin, `row-gap` keeps the
  stack, and the container's own 16 px closes the block. A 7/5 split and a
  phone stack therefore end at the same distance from what follows.
- A heading opens its block: `h2` inside a section has no top margin, and the
  divider of a relation list sits in the gap, not on top of the next heading.
- The last head part keeps 16 px to the content below it; only a head part that
  is followed by another head part closes with 8 px (`:has(+ …)`).
- Components do not ship their own vertical margins on a detail page
  (`karte.css`'s 12 px, `auftraggeber.css`'s 4 px). The layout rule wins, so a
  page never has to repeat it.

`tests/browser_abstaende.js` measures the rendered boxes of every entity detail
page at 1280 and 390 px and fails on any distance outside 8/16/0 px.
`tests/test_abstaende.py` still guards the declared values against the spacing
scale.

A section's surface is `components/flaeche.twig`:
`flaeche.flaeche(titel, inhalt, ebene, klasse, kennung)`. Twig has no `{% call %}`
tag, so the content is built with `{% set inhalt %}…{% endset %}` and passed as
one argument. A page that writes `<section class="llb-flaeche">` inline gets the
same look from `flaeche.css`; the macro is the shorter form.

## Page shapes

The contract carries the binding order; this table says in one line what a page
shows. Every page starts with the head and ends with its way back to the list.

| Entity | Page shows |
|---|---|
| Quest (`entity/quest.twig`) | Chips and progress · description · facts (where from) · rewards · objectives fold · place · related lists as tabs |
| Deed (`entity/deed.twig`) | as quest, related lists split by same area / same category |
| Item (`entity/item.twig`) | chips · description across the width · values left, the single place right · comparison with the worn piece (browser, imported save) · variants · set · sources and uses as tabs · item search |
| Recipe (`entity/recipe.twig`) | classification · ingredients · optional ingredients · results · sources |
| Set (`sets/detail.twig`) | piece count and suitability chip · pieces as result rows (rarity and level) · bonuses by threshold |
| Quest giver (`givers/detail.twig`) | description · greeting (folded) · places · quests · same-name entries |
| Vendor (`vendors/detail.twig`) | one place: vendor details left, place right, stock below · several places: "Wo"/"Was" as tabs |
| Title (`entity/title.twig`) | title kind as chips · sources as tabs (quests / deeds) · rank note |
| Landmark (`entity/landmarke.twig`) | map, region and quest count as chips · place block · quests here |
| Area, region (`entity/area.twig`) | count chips · map with action · parent and sub-areas · quests / deeds / items as tabs |
| Instance (`instances/detail.twig`) | level, group size and difficulty as chips · geography facts · description · bosses and enemies (folded) beside the interior map · quests / rewards / loot as tabs |

An **instance** page names no type of its own beyond the head: the finder's
entry is an instance, so a "type" chip would repeat the page kind. Its interior
map is an illustration, not a place cut — `karte.twig` gets `form="bild"` and the
picture keeps its own aspect ratio and pixel size instead of the 4:3 frame.

## Places

One component, one rule: **one place is a block, two or more are the picker.**
The form follows the count, never the page — a quest with one place and a
vendor with 61 both use `components/ort.twig`.

A **recipe's source list** stays compact: it names its places (name, chain,
coordinates, both actions) without a map, because a recipe can name a dozen
sources and a map per source would take over the page. An **item's vendor or
barter source** carries the full place component instead, under its row: one
place is the block, several are the picker — the same form as on the vendor page
(26.11.2026). A filtered source list carries no place block at all, and a place
without a map is left out.

**Exactly one place takes the overview** (26.11.2026): item and vendor pages put
it beside their details instead of into a tab or under a source row. The
description spans the full width, the values (item) or the vendor details stand
left, and the place stands right in the same 7/5 split quest and deed pages use;
below 768 px both stack in that order. The source row keeps the vendor's name
and link, so the map is not shown twice. Two or more places keep the tab or the
picker — the form follows the count, never the page.

## Item comparison

The item page hands the browser the slot, the item level and the values in a
`vergleich` payload; `web/gegenstand-vergleich.js` fills the hidden surface
`#item-vergleich` only when a save is imported. The table is the advisor's
direct comparison: the worn piece on the left, this item on the right, one row
per value with its difference. Catalogue values stay in game units; only
import values are divided by 100 (`MQL_WERTVERGLEICH.wertAnzeige`), exactly
once. A scalable item is evaluated at the item level the character's level maps
to (client curve); without a curve the stated values stay and the surface says
so. Armour follows the Companion export, so page, advisor and import share one
basis (the older equipment file differs by one for 9.262 pieces).

## Tabs

- A tab bar appears only with **at least two areas**. One area stays a surface
  with a heading; a bar with a single tab is not built.
- The bar and its panels are siblings, so `reiter.css` can frame the panel.
- The bar ships **hidden**: without JavaScript every area stays readable. The
  browser unhides it and hides the inactive panels.
- Relation lists that arrive as IDs let `web/entitaeten-listen.js` build the bar
  itself — same classes, same `MQL_REITER` behaviour. A list names its row
  adapter with `kind` when the tab key differs (the two deed groups `d_area`
  and `d_kind` both render as deeds).
- Only a page that renders the relation list ships the IDs (`#related-lists`):
  quest, deed, item, area and region. A title or landmark page names its quests
  and deeds itself, so it carries none and loads no relation scripts.

## No silent losses

A field of the page model is either shown or named in the contract as
deliberately not shown, with a reason. Today that is:

- recipe: `critical`, `critical_id`, `critical_symbol` — the critical result is
  the second variant in `results`, a separate field would repeat it.
- quest giver: `gender` — the client knows only `MALE`/`FEMALE`, no player text.
- set: `members[].card` values and bonuses — a piece's values belong to its item
  page; the set page names the piece and its classification, nothing else.

Breadcrumbs are built in `php/src/Shell.php::crumbs()` and already include the
evidenced map path (`crumb_maps`) for quests and deeds.

## Checks

- `tests/test_detailseiten_vertrag.py` — contract complete, components exist,
  every unbuilt section names its reason, entity pages use the shell width.
- `tests/browser_entitaeten_matrix.js` — row, icon, divider, head, tabs, no
  overflow on desktop and phone.
- `tests/browser_related_lists.js` — threshold 5/6 and the width of a relation
  list.
