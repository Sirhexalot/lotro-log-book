# Barter lists and barter goods

**Status as of:** 02.12.2026. **Status:** built (data, list, detail, cost
pages and item-page sources).

A barter list is one counter's exchange list ("Remmorchant armour: hunter &
warden"). The catalogue knows **3,383** such lists that stand at a vendor page,
with **42,612 offers** and **3,063 different cost items** (source:
`barters.xml` via `daten/tausch.json`).

## Pages

| Page | Address |
|---|---|
| All barter lists | `/de/tausch/`, `/en/barter/`, `/fr/troc/` |
| One list | `/de/tausch/<profile ID>/` etc. |
| A cost item without an item page | `/de/tauschware/<ID>/`, `/en/barter-good/<ID>/`, `/fr/marchandise-troc/<ID>/` |

The menu entry **Tauschwaren** stands under *Gegenstände*. The list reuses the
shared filter model and table: search, region/landscape, goods-from level and
sorting by name or number of offers, 30 rows per page. A detail page shows the
vendors and every offer as *goods ← costs*, with links to the item pages.

## Cost items

A cost item is every item a barter list asks for. **2,705** of them already
have an item page; **358** do not (mostly barter currencies such as the Token
of Resolution). Those get the slim page above. The page answers two questions:

- **Wofür** – every offer in which the item is spent, with the other costs and
  the vendor.
- **Woher** – evidenced sources: quests and deeds, disenchanting and chests.

Sources come from three generators:

| Source | Generator | Data |
|---|---|---|
| Quests and deeds | `build_items.py` | `daten/items.json`, row `quellen` |
| Disenchanting | `tools/build_zerlegung.py` | `daten/zerlegung.json` |
| Chests | `tools/build_behaelter.py` | `daten/behaelter.json` |

`tools/build_tauschwaren.py` joins them into `daten/tauschwaren.json`;
`tools/barter_viewmodel.py` writes the index and page models, and
`tools/build_php_data.py` stores them as `barter-index.json`, `page-barter/`
and `page-barterware/`.

## Chests and tiers

A chest is a container in `containers.json`. Its position resolves through the
client's landblocks to the instance or landscape where it stands. The Token of
Resolution is a useful proof:

- **Agoroth, the Narrowdelve**: Chest of the Storm (Tier 2, 3+), Chest of the
  Raven (Tier 3+), Chest of the Ashen (Tier 3+).
- **Woe of the Willow**: Bombadil's Gift (Tier 2, 3+), Hoary Willow Chest
  (Tier 3+).
- Guaranteed quantities from the difficulty rows: **6** at tier 3, **10** at
  tier 4, **14** at tier 5, plus three independent chances (70/50/25 %).

A filtered trophy table names alternatives (class or difficulty), not a
weighted pool, so each matching entry counts as certain. A base barter list is
dropped for an item that already has difficulty rows; otherwise the guaranteed
amount would be counted twice.

## Rules

- Only lists at a catalogue vendor become a page. 87 profiles without a vendor
  in the export stay out.
- Profile names are cleaned like item names (`sauberer_name`): client
  placeholders such as `${PLAYERNAME:…}` never reach the page.
- A cost page shows only evidenced sources. A missing source is left out
  instead of guessed.
- Item pages of cost items show the same disenchanting and chest groups; the
  list page links back to the barter list.

Tests: `tests/test_tauschwaren.py`; browser checks cover the list, filters and
the two detail shapes.
