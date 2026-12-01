# TODO: MCP endpoint

**Project:** LOTRO Log Book, website only
**Status as of:** 26 November 2026
**Status:** release 3 published on 26.11.2026 (guide, start block, footer link,
`llms.txt` and the guide's feedback block live); Claude Code and Codex test
still open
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
- [x] `^mcp/?$` in the PHP rewrite block (`tools/umschalten.py`).
- [x] `llms.txt` names the endpoint; release guard checks `Mcp.php` and the
      index files.
- [x] `tests/test_mcp.py` covers protocol, search, level rule, spoiler rule,
      reward filter, entry types and the index builder.
- [x] Public page `/de/im-chat/`, `/en/in-chat/`, `/fr/dans-le-chat/` with
      copyable address, setup prompt, both terminal commands, example question
      and the optional Companion export prompt.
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
- [ ] Release the item sources together with the website data release, once the
      open chats (sets, terrain) are finished: `php/src/Mcp.php`, the `page-i`
      shards, `mcp-item.json` and `mcp-item-areas.json` in one build. Uploading
      the current data alone would also publish their unfinished set pages.
- [ ] Answer the same questions in Claude Code and Codex.
- [x] Daily review: `php/cron/mcp-bericht.php` (09:00 mail + JSON) and the
      OpenChamber task **LOTRO MCP-Nutzung morgens 09:05**; the 08:00 entity
      report also writes `phptmp/llb-mcp-bericht.json`.
- [ ] Read the first day of counters in `llb_mcp_nutzung`.
- [x] Feedback block on the guide (26.11.2026): **Was soll die KI noch können?**
      leads to the feedback form with its own context ("LOTRO Log Book im Chat");
      live in DE/EN/FR, checked by `tests/browser_chat.js`.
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
