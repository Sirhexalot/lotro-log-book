# The catalogue for developers

What LOTRO Log Book contains, how the entries are identified, which relations
are already resolved, and how to get the data out today. Written for plugin
authors and tool builders, not for players.

Measured on 05.12.2026 against the built German catalogue and the live site.
The structure and the counts live in [entity-model.md](entity-model.md); the
architecture behind them in the [arc42](../arc42/README.md).

## 1. What this is, and what it is not

The catalogue is a **read-only dataset about the game**, built from an export of
the client's own data files plus the map, geography and label data of LOTRO
Companion. It is prepared for display and search: entries are normalised,
translated into German, English and French, given stable identifiers, and their
references to each other are resolved during the build.

It is **not** an API with a version contract. There is no promise that a field
name stays the same between releases, no deprecation policy and no rate
guarantee. Everything below describes a state; if something must stay stable for
a consumer, that has to be agreed and then written down here.

It is **not** a character database either. Progress is imported locally in the
browser and never stored server-side, so no endpoint here knows what a player
has completed.

## 2. The entities

`Key` is the internal identifier used in the data files and in the URL segment
(`/de/aufgabe/…`). Counts are one language; the other two carry the same objects
with translated display text.

| Entity | Key | Count | ID form | Example page |
|---|---|---|---|---|
| Quest | `q` | 15,118 | 8 hex digits | `/de/aufgabe/700005C0/` |
| Deed | `d` | 5,461 | 8 hex digits | `/de/tat/…` |
| Item | `i` | 76,983 | 8 hex digits | `/de/gegenstand/70052A0F/` |
| Recipe | `recipe` | 7,926 | 8 hex digits | `/de/rezept/…` |
| Profession | `p` | 10 | stable key | `/de/beruf/WOODWORKER/` (redirects to crafting) |
| Set | `set` | 2,223 | 8 hex digits | `/de/set/…` |
| Title | `title` | 3,095 | 8 hex digits | `/de/titel/…` |
| Virtue | `virtue` | 20 | 8 hex digits | `/de/tugend/…` |
| Faction | `f` | 114 | 8 hex digits | `/de/fraktion/…` |
| Quest giver | `giver` | 5,067 | 8 hex digits | `/de/auftraggeber/…` |
| Vendor | `vendor` | 2,285 | 8 hex digits | `/de/haendler/…` |
| Barter list | `barter` | 3,383 | 8 hex digits | `/de/tausch/…` |
| Landmark | `l` | 2,809 | 8 hex digits | `/de/landmarke/…` |
| Resource occurrence | `vorkommen` | 158 kinds | 8 hex digits | `/de/vorkommen/…` |
| Instance | `instance` | 167 | 8 hex digits | `/de/instanz/…` |
| Boss | `boss` | 52 | index row | `/de/boss/` |
| Area | `area` | 220 | decimal map ID | `/de/gebiet/…` |
| Region | `region` | 6 | decimal map ID | `/de/region/…` |
| Class | `class` | 12 | stable key | `/de/klassen/?klasse=Hunter` |

Two counts need their limit stated. The 220 areas are the parchment maps the
catalogue can address, not every interior map in the client. The 20 virtues are
the ones the client exposes as reward-bearing virtues, not the whole virtue
system.

Beyond the entity rows there are **relation rows** that exist for themselves:

- **Barter goods** (`barterware`, 358): cost items that have no page of their
  own but appear as the price in a barter list.
- **Travel network**: 390 stable masters, 5,220 legs and 289 travel skills,
  reachable through the planner and through the `plan_travel` tool.

## 3. Identity

- **IDs are stable and language-independent.** Quests, deeds, items, recipes,
  sets, titles, vendors, quest givers, landmarks and barter lists use the client's
  own eight-digit uppercase hex spelling. Lowercase is answered with a 301 to the
  uppercase form, never with a 404.
- **Maps use decimal IDs** in their own space (`/de/gebiet/268437554/`). An area
  and a region are the same data space, separated by tier.
- **Professions use stable keys** (`WOODWORKER`, `FORESTER`), because the game
  itself identifies them that way.
- **A name is never a key.** Item names become a link only when exactly one entry
  matches; ambiguous names stay text.
- **Shards are storage, not identity.** PHP-side records are bucketed by
  `md5(ID)[:2]`. The bucket tells you which file to open; it says nothing about
  the entry.

## 4. Relations: what is stored and what is computed

All listed references are already joined in the catalogue. The distinction
matters, because the second kind is a derivation and can be wrong in a way the
first cannot.

**Stored in the source data, taken as given**

- quest/deed prerequisites (`v`, `vo`, alternatives in `e`)
- rewards (`rw`): items, titles, virtues, traits, emotes, with quantity where the
  source carries one
- objective items and objective counts
- recipe ingredients, optional ingredients and results, with their roles
- set membership
- landmark targets (which quests or deeds detect a landmark)
- faction reputation sources
- map path of an entry (`fk`)

**Computed during the build**

- `required_by`: the inverse of the prerequisite field
- area and region membership of quests, deeds and — transitively — items
- title and virtue source lists
- vendor and barter grouping per item
- map placement of a position (deepest named map whose frame holds it)

**Not relations, even when they look like it**

- two entries with the same quest giver name
- two entries in the same area (context, not a game prerequisite)
- a map path and a quest giver position (the path is navigation; the position is
  a coordinate)

The full table with counts sits in [entity-model.md](entity-model.md).

## 5. How to get the data today

Four ways. None of them requires a login.

### 5.1 The pages

Every entry has a server-rendered page in all three languages, under
`https://llb.sirhexalot.de/{de|en|fr}/{segment}/{id}/`. Complete for search
engines, readable without JavaScript. That is the reference for what an entry
contains, but not a machine format.

### 5.2 The static data files

These are the files the site itself loads. They are publicly served, no header,
no token. Measured sizes, German, 05.12.2026:

| File | Size | Content |
|---|---|---|
| `daten-de.js` | 23.1 MB | quests with path, level, flags, prerequisites, quest giver, steps, rewards, description |
| `daten-taten-de.js` | 4.0 MB | deeds, same shape |
| `gegenstaende-de.js` | 9.4 MB | compact item index for the item search (77,061 rows; a few more than the catalogue pages, because some items exist only as loot or props) |
| `rezepte-de.js` | 5.0 MB | recipes with ingredients, results, category and level |
| `suche-de.js` | 7.7 MB | search index over all entity types |
| `karten-start-de.js` | 2.4 MB | map tree, area counts, map IDs |
| `reise-de.js` | 1.1 MB | 390 stations, 5,220 legs, 289 skills |
| `karten-daten/aufgaben/<lang>/map-<id>.js` | 205 shards | quest entries per map, loaded on demand |
| `karten-daten/aufgaben/<lang>/detail-map-<id>.js` | 205 shards | description, steps and full objectives for one map |
| `karten-daten/taten/<lang>/map-<id>.js` | 140 shards | deed entries per map, with `detail-map-<id>.js` alongside |
| `vorkommen/<map>.js` | shards | resource occurrence points for one map |
| `kartenebenen/<map>-<ebene>.js` | shards | map layers: plants, enemies, chests, finds, people |
| `erkennung/<lang>/<3hex>.js` | 4,096 shards | all 152,087 named client items, for identifying a worn item |

The JS wrapper is thin: the files are JavaScript object literals, so any parser
that understands `key = {…};` reads them. They are **not** documented as a
format, and they change with the site's own needs.

### 5.3 The MCP endpoint

`POST https://llb.sirhexalot.de/mcp` — JSON-RPC 2.0, stateless, read-only, no
authentication. Three tools:

| Tool | Answers |
|---|---|
| `search_catalog` | query, type, area, reward, class, level band, profession, tier, item category, slot |
| `get_entry` | one entry by type and ID, in a chosen language, with objectives only on request |
| `plan_travel` | route between stable masters with fare, swift travel and per-leg requirements |

The tool schemas describe every parameter; a client that can read
`tools/list` needs no separate documentation. Names are returned in the language
you pass as `language` (`de`, `en`, `fr`).

Two things it deliberately does not know: how game systems work, and what a
character has done. A progress question can only be answered against a local
Companion export, which never leaves the client.

### 5.4 The neutral catalogue (build input)

`catalogue.json` is the source both the plugin and this site are built from. It
is not served to players yet; it is the documented interface for tooling:

| File | Content |
|---|---|
| `catalogue.json` | `schema: 1`, quests and deeds per language, area tree, source hashes, counts |
| `catalogue-details-<lang>.json` | description, steps, targets, rewards per entry (one file per language) |
| `edges-<lang>.json` | projection of the finished fields: `prerequisite`, `reward`, `located_in` (closed vocabulary, one direction, each edge names its `source`) |

Field names are readable (`name`, `level`, `requires_quests`); the plugin's short
keys exist only in its Lua output. Test and developer content stays in the data
with `hidden: true` and a reason instead of being dropped. The complete schema,
the edge vocabulary and the build commands are in
[`../../MagicQuestLog/docs/catalogue-format.md`](../../MagicQuestLog/docs/catalogue-format.md).

## 6. Limits

- **No version contract.** Field names, file names and file sizes can change
  between builds. If a consumer needs stability, it must be defined.
- **No Lua packages.** There is no per-entity Lua download. The plugin's own
  catalogue is built and shipped separately.
- **`phpdata/` is not public.** The prepared page models and indices behind the
  site are blocked (HTTP 403). Only the files listed above and `/mcp` are
  reachable.
- **Game text is not ours.** Quest and item texts belong to their rights holders.
  The catalogue is data *about* the game; the generators can be run against your
  own client installation.
- **No player state on the server.** Nothing here knows a character's progress,
  inventory or crafting knowledge.
- **Incomplete by design.** A missing link means the source had none, the target
  is outside the catalogue, or the builder does not emit that relation type. It
  does not prove the relation does not exist in the game.

## 7. Building it yourself

The generators live in this repository and read data that is not part of it:

| Input | Where it comes from |
|---|---|
| quests, deeds, areas, landmarks | DAT export (`lotro-data`) |
| maps, landblocks, labels, travel | LOTRO Companion lore data |
| deed catalogue | shared generator in the MagicQuestLog repository |

`tools/build_php_data.py` is the step that produces the PHP read models; the
browser files are produced by the individual generators (`build_daten.py`,
`build_gegenstandssuche.py`, `build_rezepte.py`, `build_reise.py`, …) and copied
by `tools/build_release.py`.

A checkout alone is therefore **not** enough to rebuild the catalogue: the
external exports and the generator versions are part of the result. That is why
counts in this document name their date.

## 8. Glossary

| Term | Meaning here |
|---|---|
| **Entry** | One catalogue object with a stable ID, e.g. one quest |
| **Shard** | Part file containing entries, bucketed by `md5(ID)[:2]` |
| **Stored relation** | Reference that exists in the source data |
| **Derived relation** | Reference computed during the build from source fields |
| **Map path** | The navigation hierarchy an entry carries (`fk`); not a position |
| **Barter list** | One vendor's exchange offer: goods against costs |
| **Resource occurrence** | A place where a crafting resource can spawn; not a guarantee |
| **MCP** | Model Context Protocol endpoint exposing the catalogue as tools |