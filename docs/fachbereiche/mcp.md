# MCP endpoint (read-only catalogue lookup)

**Status 26.11.2026.** The endpoint `POST /mcp` lets an AI agent look up the
catalogue without loading pages. It is read-only, stateless and public; it is
not required for a visitor and has no effect on the website.

## Shape

- Transport: MCP over stateless Streamable HTTP, one JSON-RPC 2.0 request per
  POST. The response is a JSON body, never an SSE stream. `GET /mcp` answers
  `405` with `Allow: POST`; `OPTIONS` answers `204`.
- Protocol versions: `2025-06-18`, `2025-03-26`, `2024-11-05`. An unknown
  `MCP-Protocol-Version` header is taken as a hint, not refused: `initialize`
  negotiates down to the newest supported version and the response names it in
  that header. claude.ai's connector check sends a newer revision before it
  negotiates and used to read the `400` as "sign-in required"; a client that
  names an unknown version in `initialize` gets the newest supported one.
- Methods: `initialize`, `ping`, `tools/list`, `tools/call`, and the
  `notifications/*` messages (accepted with `202`). There is no session and no
  server-initiated stream, so `Mcp-Session-Id` is never set.
- Limits: request body at most 64 KB, `limit` 1–25 (default 10), `offset`
  0–200, 60 requests per address and minute (`429` with `Retry-After: 60`).

## Tools

`search_catalog`
: Finds entries by name (several words must all match), optional type, level
  range, area and reward. Without a type it searches quests, deeds and items.
  Results carry `id`, `type`, `name`, `context`, `level`, `min_level` and the
  absolute page URL. Names, context and giver/profession tokens are matched
  with case and accent folding (`Wurm`, `Hügel`, `Bog`). `reward` narrows
  quests and deeds to those whose reward list names a matching award; the
  result then carries `reward_matches` with the matching names. Reward words
  match at a word start with a common inflection suffix: `Bogen` finds
  `Bogens`, `bow` does not find `Bowl`. In German a term also matches the end
  of a compound, because the noun stands last: `Bogen` finds `Jagdbogen`.
  The reward text is in the search language, so `Bogen` needs `language=de`;
  without a language the endpoint derives it from `Accept-Language`, and an
  English default then finds no German reward.
- `resource` is the crafting node kind ("Eichenzweige"), not the crafted
  material ("Eichenholz"). `search_catalog` with `type=resource` returns name,
  profession, crafting tier, maps and the page URL; `get_entry` adds the areas
  with their spot counts and the map links. Only the 158 kinds with recorded
  spots are indexed; the catalogue has no respawn times or harvesting
  mechanics.
  A `vendor` is also found by its stock (the item names of its page), and a
  `quest-giver` by its area or by one of its quests. Both are searched through
  the same `query` and `area` parameters. An item carries the landscapes of its
  gathering spots in `context` (e.g. `Mordor › Gorgoroth`), so `area=Gorgoroth`
  finds a raw material as well.
  `class` narrows quests, deeds and items to one character class and accepts
  the key or any of its three names (`Hunter`, `Jäger`, `Chasseur`). It returns
  class quests, the class deeds that grant traits and class-restricted gear; an
  unknown class fails with the list of known ones.

  A vendor carries its type word ("Tauschhändler", "barter vendor", "marchand
  d'échange"), so `type=vendor, query=Tauschhändler` finds the barter vendors
  and the place filter narrows them to one landscape.
  Recipes are filtered by `profession` (`WOODWORKER`, `FORESTER` or their names
  `Drechsler`, `Förster`) and `tier` (a number or its label, `4` or
  `Virtuose`); a crafting question without `type` searches recipes only. The
  keys come from `mcp-recipes.json`.
  Sets take the `class` filter and a level range (the lowest required level of
  a piece, from `mcp-sets.json`). Instances take `cluster`, `players` (group
  size) and `max_duration` (minutes, from `mcp-instances.json`). Areas take a
  level range that matches when quests of that band exist there, from
  `mcp-areas.json` (the adventure catalogue's band). A vendor's level is the
  level its stock starts at (`ml_min`).

  Items are filtered by `category` (`LEGENDARY_WEAPON`, `WEAPON`, `ARMOUR`,
  `JEWELLERY`, `ESSENCE`, `ITEM` or their names), `item_type` (`BOW`, `SWORD`,
  `LIGHT` …) and `slot` (`HEAD`, `CHEST`, `FEET` …); all three need
  `type=item`. "Legendary bows" is `category=LEGENDARY_WEAPON` with
  `item_type=BOW`, "helmets" is `category=ARMOUR` with `slot=HEAD`. The keys
  come from `mcp-item-categories.json`, written from the item search data.
  The `initialize` instructions say that the catalogue documents no game
  mechanics and that "Tausch" in an item's sections is its barter list.

  `profession` is an entry type too: `get_entry` with `type=profession` and
  `id=FORESTER` returns the client's profession text, the tiers with their
  recipe counts and samples, and the link to the filtered crafting page;
  `search_catalog type=profession` lists the ten. The text comes from
  `crafting.xml` and its labels via `tools/build_berufe_guides.py`.

  `class` is also an entry type: `search_catalog` with `type=class` lists the
  twelve classes, `get_entry` with `type=class` and `id=Hunter` returns the
  client's own class text, the three specializations with their descriptions
  and trait names, races, armour and weapon types with their unlock level and
  how many quests, deeds and items the catalogue holds for it. The texts come
  from `daten/klassen-guide-<lang>.json`, built by
  `tools/build_klassen_guides.py` from the Companion lore (`classes.xml`,
  `traitTrees.xml`, `traits.xml` and their language labels), and reach the
  endpoint as `mcp-class-guide.json`. The data comes from the same class file
  that feeds the class page, so a client without a browser can answer a class
  question without opening it.

`plan_travel`
: Plans a route between two places over the stable-master network: the chain
  of legs, the fare, swift travel and the level, quest or reputation a leg
  needs. `from` and `to` take a station or place name or game coordinates
  (`28.2S 92.8W`). `avoid_swift` keeps normal rides only. Fewest legs win, the
  fare only breaks ties — the rule the website uses. Walking routes, durations
  and unlocked skills are not part of the catalogue; a coordinate further than
  ten units from a stable master is refused instead of routing from a station
  landscapes away. An ambiguous name lists its candidates with area and
  coordinates.

`get_entry`
: Reads one entry by stable ID with facts, description and the sections that
  belong to its type: quest giver, place, requirements, rewards and chain for a
  quest; rewards for a deed; values, source groups, usage and set for an item;
  ingredients and results for a recipe; places and quests for a giver; tiers and
  sources for a faction; and so on. Objectives and steps appear only with
  `include_objectives=true`, because they spoil the solution.

  An item's sections follow the groups of its page: **Aufgaben**, **Taten**,
  **Vorkommen**, **Herstellung**, **Händler**, **Tausch** and instance chests.
  A gathering row names the profession and tier, then the sub-areas with their
  number of spots and the region › landscape they belong to
  (`Förster · Stufe 13 — Mordor › Gorgoroth: Cirith Ungol (236), Parth Daenath (210)`).
  A vendor row carries the place chain. Five rows per group stay in the answer,
  the rest as `note` ("151 weitere") because the page holds them all. The quest
  and deed group replaces the old bare `sources` list, so no source appears
  twice; older page models still fall back to `sources` and `crafted_by`.

Both tools accept `language` (`de`, `en`, `fr`); without it the endpoint uses
the visitor language derived from `Accept-Language`, falling back to German.
The `initialize` answer carries short instructions for the model: use the
minimum level for items, never claim character progress, treat a named level
as a band of three levels around it instead of a lower bound, keep objectives
hidden, and answer with links — every mentioned entry gets its catalogue page
link, preferably as a markdown link, never a bare list of names. It also says
that `Vorkommen` names the gathering spots by region › landscape, and that a
missing `Woher` or `Vorkommen` section means "no evidenced source in the
catalogue" — not "the item does not exist" — and is never filled from other
websites. For class questions it names what the catalogue holds (class quests,
class deeds, class gear, the class profile page) and what it does not (skill
lists, trait trees, rotations, builds).

Type names are case-insensitive and accept a few aliases, because clients
shorten them: `giver`, `questgiver` and `quest_giver` mean `quest-giver`,
`zone` (the French page segment) means `area`. An unknown name still fails with
the list of types.

## Data

The endpoint reads one small index per language and type
(`phpdata/<lang>/mcp-<type>.json`, rows of
`[id, name, context, level, min_level, extra, rewards]`) and the same page
models as the website.
`tools/mcp_index.py` builds the index from the prepared shards; the call sits
at the end of every language in `tools/build_php_data.py`, so index and pages
cannot drift. Quest and deed contexts and extras use the explicit schema-2
region → zone → area paths, with the old map path only as a fallback for rows
without explicit geography. A missing index file only means an empty search
result, not an error. Item contexts come from
`phpdata/<lang>/mcp-item-areas.json`, written from the finished page models:
the chains of the gathering spots of every item.

| Type | Index source | Detail source |
|---|---|---|
| `quest` | `q` shards | `page-q` |
| `deed` | `d` shards | `page-d` |
| `quest`, `deed`, `item` | shards plus `mcp-item-areas.json` / `mcp-class.json` / `mcp-item-categories.json` | `page-q`, `page-d`, `page-i` |
| `recipe` | shards plus `mcp-recipes.json` | `page-recipe` |
| `plan_travel` | `mcp-travel.json` (nodes, legs, guide skills) | same |
| `set` | `set` shards plus `mcp-sets.json` | `page-set` |
| `instance` | `instances-index.json` plus `mcp-instances.json` | `instance-details.json` |
| `area` | map shards plus `mcp-areas.json` | `page-area` |
| `recipe` | `recipe` shards | `page-recipe` |
| `title`, `virtue` | `title`, `virtue` shards | `page-title`, `page-virtue` |
| `set` | `set` shards | `page-set` |
| `quest-giver`, `vendor` | `page-giver`, `page-vendor` (name, place, quests/stock, vendor type) | same |
| `faction`, `landmark` | `f`, `l` shards | `page-f`, `page-l` |
| `area`, `region` | map shards | `page-area`, `page-region` |
| `class` | `mcp-classes.json` | `mcp-class-profile.json`, `mcp-class-guide.json` |
| `profession` | `mcp-profession-index.json` | `mcp-professions.json` |
| `instance` | `instances-index.json` | `instance-details.json` |

Rules that hold in every answer: names come from the client in the requested
language; missing details stay absent instead of being invented; a deed
replaced by a duplicate answers with the new ID; character progress, account
data and raw game exports are not reachable.

## Public page

Agents and players reach the endpoint through one page, not through a menu
entry: `/de/im-chat/`, `/en/in-chat/`, `/fr/dans-le-chat/` (`chat` in
`Catalogue::APP`, `APP_SEGMENTS` and `alte_adressen.APP`). The three Twig
templates `app/chat-<lang>.twig` hold the wording:

- the Claude setup in three steps with the server address and a copy button;
- ChatGPT web setup with the public endpoint, no-auth choice, security warning,
  tool review, and a link to OpenAI's current help article; plan and workspace
  availability is explicitly left to OpenAI's account controls;
- a **KI verbinden** row above it: **Mit Claude verbinden** opens the documented
  claude.ai install link (`/customize/connectors?modal=add-custom-connector`,
  name and server URL prefilled, the user still confirms) and **Codex-Befehl
  kopieren** copies `codex mcp add` — Codex has no install link by design. The
  manual three-step path stays for Claude Desktop and older accounts;
- the copyable setup prompt for Claude Code and Codex, plus both terminal
  commands in a folded section;
- four example questions to copy: what a quest rewards, which quests fit the
  player's level, what a class can do, and how to travel from A to B. Every
  copyable prompt starts with **Nutze das LOTRO Log Book MCP** (EN "Use the
  LOTRO Log Book MCP", FR "Utilisez le MCP LOTRO Log Book"), so an assistant
  with several connected servers picks this one. A bullet list names recipes,
  sets, instances, legendary weapons and areas;
- an optional section for checking a local Companion export with its own
  two copyable prompts. The first asks what the player has already done, the
  second which set pieces are missing and wearable; both match by game ID and
  tell completed, started and not recorded apart. Not recorded never means the
  quest is open, and one sentence above the examples says what the catalogue
  answers alone and what the export adds;
- a feedback block below the examples: **Was soll die KI noch können?** It
  leads to the feedback form and names its own context (`data-art="chat"` on
  the body, `data-feedback-bezug` on the link), so a report arrives as
  "LOTRO Log Book im Chat" with the guide address instead of a bare page.

`web/chat.js` only adds the copy step (`data-kopiere`); without JavaScript every
text stays readable. `web/chat.css` holds the prompt boxes and the bordered
feedback block. `web/menue.js` reads the optional `data-feedback-bezug` before
falling back to `main h1`. The start page shows **Im Chat nachschlagen** in the
extras section after the news, alongside LOTRO Companion and Magic Quest Log.
It gives one example question and links to the guide, where players can set up
the MCP connection. Both footers link the guide next to Plugin.

## Release switch

`php/src/Feature.php` holds `KI_SEITEN`. While it is `false`:

- the three guide pages answer `404` (`Page::renderApp` returns null),
- the start-page block and both footer links stay hidden (`ki_sichtbar`),
- `llms.txt` has no MCP section (`build_seo`),
- the guide addresses stay out of `sitemap-seiten.xml` (`build_php_data`).

The MCP endpoint itself is independent of the switch and went live first for
the client test. `feature.py` reads the same constant for the generators;
`LLB_KI_SEITEN=1` overrides it on a developer machine only. Release 2 flipped
the constant; `build_release.py` also ships `llms.txt` now.

## Operation

- Route: the PHP block in `.htaccess` maps `^mcp/?$` to `/index.php`
  (`tools/umschalten.py`). The local preview needs no extra rule.
- Files: `php/src/Mcp.php` (protocol and tools), `php/src/Data.php`
  (`mcpIndex`), `php/public/index.php` (transport), `tools/mcp_index.py`.
- Usage counters: `php/src/McpNutzung.php` writes one aggregate row per (UTC
  day, tool, language, type, active filters, result) into `llb_mcp_nutzung`
  (`deploy/mcp-nutzung-schema.sql`, applied by hand like the page-view table).
  Stored are only the names of the filters that were set (`area,query,reward`),
  with no filter values in that table. The independent `llb_mcp_wert` table
  counts resolved catalogue IDs, known filter values and bounded numeric
  filters, one field at a time. `query` and `reward` remain name-only filters:
  no query text, raw header, address, address hash or character state enters
  either table. The write happens after the response (`fastcgi_finish_request`);
  a missing table or a dead database only costs the count.
- HTTP statistics: each request dispatched to the MCP handler counts towards
  one preferred-language bucket (`de`, `en`, `fr` or `unknown`). Each
  `initialize` also counts towards one known client family or `other`. These
  are request and handshake totals; reconnects count again, so they cannot
  measure unique users or attribute tool calls to a client.
- Rate limit: `phptmp/llb-mcp-rate.json` holds salted hashes of addresses for
  one minute. A write failure is ignored, so the catalogue never depends on it.
- Reading the counters (SQL by hand, no page):
  `SELECT werkzeug, ergebnis, SUM(zahl) FROM llb_mcp_nutzung WHERE tag = UTC_DATE() GROUP BY werkzeug, ergebnis;`
  shows tools and results of the day, `SELECT filterfeld, SUM(zahl) … GROUP BY filterfeld`
  shows which filters are used. "leer" rows name where the searches find nothing.
- Discovery: `llms.txt` (generated by `build_seo.py`) names the endpoint and all
  three tools, including the stable-master route planner and what it cannot
  answer.
- Checks: `tests/test_mcp.py` runs the real classes against synthetic data
  (protocol, search, level rule, spoiler rule, types, index builder).
  `tests/test_chat_seite.py` pins the three page addresses and their material.
  `tests/browser_chat.js` checks copy buttons, menu, footer link and the start
  block in DE/EN/FR, dark and light, desktop and phone.
  `tests/test_seo.py` still pins `llms.txt` and `robots.txt`.

## Open points

- No client check yet; a real MCP client must be connected once.
- Items have no area in the index, so `area` does not narrow to items.
- No usage page; the counter file is read by hand.
