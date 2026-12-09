# Mounts

Catalogue of the collectible mounts the client knows, with the Collections
panel joined. Menu: **Erfolge → Reittiere** (`/de/reittier/`, EN `/en/mount/`,
FR `/fr/monture/`). Detail pages use the same segment and a stable eight-digit
id, e.g. `/de/reittier/7001B4B0/`.

## Data

`../lotro-dat-exporter` publishes `mounts.json`: one entry per collectible, its
DE/EN/FR name, description and source sentence, the game icon, the panel flags
and the rider-size variants. `tools/build_reittiere.py` joins
`collections.json` by piece id and writes `daten/reittiere.json`:

- `name`, `description`, `source` in three languages, cleaned like item names;
- `hidden` (the Collections panel does not list it), `store` (sold in the LOTRO
  Store), `icon`;
- `variants` (horse, pony) with their own names and icon;
- `sets`: every collection that contains a variant, with the titles it awards.

On the 08.12.2026 client: **335 mounts**, 293 visible in the panel, 79 with a
store entry, **51 in a collection**. Horse and pony are one mount, never two
rows: the second name is the alternative name.

## Pages

`tools/mount_viewmodel.py` builds the page models and the list index; PHP reads
them, it never walks the catalogue.

- The **list** filters through the shared filter model (`FilterModel`,
  `web/filter-server.js`): search by any name or collection, property “mit
  Shop-Eintrag” / “Teil einer Sammlung”, and the switch “Ausgeblendete
  einbeziehen”. Hidden mounts are out by default. 30 per page, sorted by name;
  a row names the other rider size and the collection.
- The **detail page** prints the game icon, the alternative name, the source
  sentence, the description when the client has one, and the collection with
  its title. A hidden mount says so. No acquisition detail is derived from a
  name, and no quest/vendor link is guessed from the source sentence.
- The game icons are skill icons: `exporters/export_item_icons.py --kind mounts`
  writes them into `../lotro-data/item-icons/`, `build_icons.py` copies the
  needed ones to `web/bild/items/`.
- Central search type letter **m** (`build_suche.py`, `web/suche.js`), so a
  mount name and its pony name both find the page.

## Build order

```sh
python3 tools/build_reittiere.py
python3 build_icons.py
python3 build_suche.py --sprache de   # en, fr (lupa environment)
python3 tools/build_php_data.py --sprache alle --ziel ~/.cache/llb-php/phpdata
```

`web/bild/` and `daten/*.json` are generated and not versioned.

## Limits

- The source sentence is a client sentence, not an offer: “mit Shop-Eintrag”
  says the panel flags a store entry, never that the mount is on sale.
- A source that names a quest, deed or vendor stays text. A link needs an
  unambiguous id; the catalogue export does not carry one for these sentences.
- A collection has no page of its own yet; its name and title stand on the
  mount page.
- Character ownership is not part of the catalogue; it would need the local
  Companion import.

## Checks

`tests/test_reittiere.py` (join, alternative name, collection dedupe, index
counts, search) and the entity contract
(`docs/datenraum/lotro-datenraum-entitaeten.json`, `kind: mount`). Browser walk:
`tests/browser_entitaeten_matrix.js` covers the matrix entry.
