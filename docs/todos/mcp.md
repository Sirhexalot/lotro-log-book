# TODO: MCP endpoint

**Project:** LOTRO Log Book, website only
**Status as of:** 4 December 2026
**Status:** release 4 published on 03.12.2026 (guide, start block, footer link,
`llms.txt`, feedback block, connect row and the item source answers with
places and landscapes live); ChatGPT setup guidance in DE/EN/FR and the
complete MCP tool list in `llms.txt` published on 04.12.2026; Claude Code and
Codex test still open
**Reference:** [`docs/fachbereiche/mcp.md`](../fachbereiche/mcp.md)

Plugin, game installation and character progress stay untouched. The endpoint
is read-only and serves the public catalogue only.

## Done locally

- [x] `POST /mcp`: stateless Streamable HTTP, JSON-RPC 2.0, protocol versions
      2025-06-18 / 2025-03-26 / 2024-11-05, no session, `GET` → 405.
- [x] Tools `search_catalog` and `get_entry` with type, level, area, language
      and pagination; objectives only with `include_objectives=true`.
- [x] Per-kind index `phpdata/<lang>/mcp-<type>.json` from the prepared shards;
      built at the end of every language in `tools/build_php_data.py` and
      rebuildable with `tools/mcp_index.py`.
- [x] Body limit, `limit`/`offset` clamps, per-address rate limit.
- [x] Daily usage counters in `llb_mcp_nutzung` (day, tool, language, type,
      filter names, result) without values, address or query text; schema in
      `deploy/mcp-nutzung-schema.sql`.
- [x] Daily counts of confirmed filter values, entry IDs, HTTP language buckets
      and client families on `initialize` in `llb_mcp_wert`. No free text or
      source identifiers; 365 UTC days of value counts.
- [x] Apply `deploy/mcp-werte-schema.sql` on the host (confirmed by the operator).
- [x] Deploy the MCP counters and expanded report; verify live initialization,
      search and entry lookup.
- [ ] Confirm the first scheduled live email and its new counts.
- [x] `^mcp/?$` in the PHP rewrite block (`tools/umschalten.py`).
- [x] `llms.txt` names the endpoint; release guard checks `Mcp.php` and the
      index files.
- [x] `llms.txt` describes all three tools, including `plan_travel`, and states
      that walking routes, travel times and character unlock state are not
      available.
- [x] `tests/test_mcp.py` covers protocol, search, level rule, spoiler rule,
      reward filter, entry types and the index builder.
- [x] Public page `/de/im-chat/`, `/en/in-chat/`, `/fr/dans-le-chat/` with
      copyable address, setup prompt, both terminal commands, example question
      and the optional Companion export prompt.
- [x] Added localized ChatGPT web setup steps (endpoint, no authentication,
      safety notice and tool review), with availability caveat and link to
      OpenAI's current help article.
- [x] Published the localized ChatGPT steps and refreshed `llms.txt`; targeted
      live checks passed for all three guides, `llms.txt`, and the MCP tool list.
- [x] Start-page block **Dein KI-Gefährte für Mittelerde** in DE/EN/FR before
      the news list, plus the page link in both footers.
- [x] `tests/test_chat_seite.py` pins addresses, texts, copy material, start
      block and footer links; `tests/browser_chat.js` checks the real page in
      three languages, two designs and on the phone.

## Open

- [x] Release 1 published on 26.11.2026: `programm` and `daten` uploaded
      (8.005 files), `^mcp/?$` in `.htaccess`, Twig cache rebuilt. Live:
      `POST /mcp` answers, the three guide pages answer 404, the start block and
      footer link stay hidden, `sitemap-seiten.xml` has no guide address.
- [x] Client test in OpenCode: setup via `opencode mcp`, bow search, and the
      character-level question answered from the Companion export (Feldobar,
      level 123; 29 catalogue hits, none recorded as completed in the export).
      The test exposed the missing progress prompt, now on the guide page.
- [x] Released on 03.12.2026 together with the website data build: full build,
      377.578 addresses checked, live gate passed; the MCP answers item sources
      with places, landscapes and vendors, and `area=` finds raw materials.
- [ ] Answer the same questions in Claude Code and Codex.
- [x] Daily review: `php/cron/mcp-bericht.php` (09:00 mail + JSON) and the
      OpenChamber task **LOTRO MCP-Nutzung morgens 09:05**; the 08:00 entity
      report also writes `phptmp/llb-mcp-bericht.json`.
- [ ] Read the first day of counters in `llb_mcp_nutzung`.
- [x] Connect row on the guide (03.12.2026): **Mit Claude verbinden** uses the
      documented claude.ai install link (prefilled custom connector dialog);
      **Codex-Befehl kopieren** copies `codex mcp add` because Codex has no
      install link. Live in DE/EN/FR, checked by `tests/browser_chat.js`.
- [x] Feedback block on the guide (26.11.2026): **Was soll die KI noch können?**
      leads to the feedback form with its own context ("LOTRO Log Book im Chat");
      live in DE/EN/FR, checked by `tests/browser_chat.js`.
- [x] Item names from labels (04.12.2026): `build_items.py` fills a missing
      EN/FR name from `lore/labels/<lang>/items.xml`, so four portrait frames
      that only arrived with a German name have pages in all languages.
- [x] Class guide text (04.12.2026): `tools/build_klassen_guides.py` reads
      `classes.xml`, `traitTrees.xml`, `traits.xml`, the branch enum and the
      de/en/fr labels from the Companion lore into
      `daten/klassen-guide-<lang>.json`; the class entry now carries the
      official class text and the three specializations with their traits.
- [x] Sets, instances, areas, vendors (04.12.2026): sets filter by class and
      piece level, instances by cluster/players/max_duration, areas by level
      band, vendors by the level their stock starts at.
- [x] Travel planner (04.12.2026): `plan_travel` with station and coordinate
      lookup, Dijkstra over 390 stations / 5.220 legs (fewest legs, fare breaks
      ties), fare, swift travel, requirements and guide skills, from
      `mcp-travel.json`.
- [x] Recipe filter (04.12.2026): `search_catalog` takes `profession` and
      `tier` (number or label) for recipes, from `mcp-recipes.json` (7.926
      recipes, 10 professions, tiers 0–16). Without `type` a crafting question
      searches recipes only.
- [x] Item category filter (04.12.2026): `search_catalog` takes `category`,
      `item_type` and `slot` for items, from `mcp-item-categories.json` (77.061 items
      per language, written from the item search data). "Legendary bows" is
      `type=item, category=LEGENDARY_WEAPON, item_type=BOW`.
- [x] Class entry (04.12.2026): `type=class` in `search_catalog` and `get_entry`
      (races, armour and weapon proficiencies with unlock levels, catalogue
      counts), built by `write_mcp_class_profile` into
      `mcp-classes.json`/`mcp-class-profile.json`. A client without a browser
      answers class questions without opening the class page.
- [x] Class filter, released 03.12.2026: `search_catalog` takes `class` (Hunter, Jäger,
      Chasseur) for quests, deeds and items; `mcp-class.json` per language maps
      25.420 entries from the quest theme path, the class catalogue and the item
      requirement. Instructions say what the catalogue lacks (skills, trait
      trees, builds) and point to `/de/klassen/?klasse=Hunter`.
- [x] Item sources (01.12.2026): `get_entry` passes the page's `where_groups`
      through (Vorkommen with profession, count and region › landscape, vendors
      with place chain, crafting, barter, instance chests), five rows per group
      plus "n weitere"; the quest/deed group replaces the old bare `sources`
      list. Items carry their gathering landscapes in `context`
      (`mcp-item-areas.json`), so `area=` finds raw materials.
- [x] Release 2: `Feature::KI_SEITEN = true`, sitemap and `llms.txt` rebuilt,
      guide, start block and footer link published.
- [x] Reward as a search filter (`reward`, for example "quests that award a
      bow", with word-start matching).
- [ ] Replace the `instructions` field's short guidance with a distributable
      skill once two real player questions were answered through a client.
- [ ] Area for items in the index.
- [x] `deploy/mcp-nutzung-schema.sql` applied to the live database
      (26.11.2026, by hand).
- [ ] Decide whether the counters get a small read-only view or stay an SQL
      query by hand.
