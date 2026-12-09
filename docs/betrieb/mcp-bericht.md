# Daily MCP usage report

`php/cron/mcp-bericht.php` evaluates one day of `llb_mcp_nutzung` and sends a
mail to `llb@sirhexalot.de`. The table holds one aggregate row per (UTC day,
tool, language, type, active filter names, result): totals only, never a search
text, a filter value, an address or character state.

`llb_mcp_wert` adds daily counts per confirmed catalogue value, plus fixed
language and client buckets. It stores one field per row, with no request or
visitor identifier. Free-text searches and reward terms are excluded.

## What the mail contains

- Subject: `LOTRO Log Book · MCP-Nutzung am YYYY-MM-DD`
- Calls, hits, calls without hits (and their share), errors
- Tables per tool, result, language, entry type and set filters
- HTTP requests by reported preferred language, `initialize` handshakes by
  reported client, and up to ten catalogue values per field
- Seven-day trend per day and tool
- Plain-text alternative; a closing note names what is stored

`--trocken` prints instead of sending, `--html` prints only the HTML,
`--tag=YYYY-MM-DD` reads another day, `--tage=14` another trend length. A normal
run writes `phptmp/llb-mcp-bericht.json`; failures go to
`phptmp/llb-mcp-bericht.log` and exit 1.

## Two ways to run it

1. **Own cron job** in konsoleH (Settings → Cronjob Manager), like the entity
   report: interpreter `/usr/bin/php84`, script
   `/usr/www/users/<konto>/mm/php/cron/mcp-bericht.php`, schedule `0 9 * * *`.
2. **Without a second cron job:** the existing 08:00 `php/cron/report.php`
   includes a compact section for the preceding UTC day in both versions of
   the page-view email. It shows request, tool-call and handshake totals,
   reported languages and clients, and selected top catalogue values.
   The job also writes `phptmp/llb-mcp-bericht.json` for automated evaluation.
   Dry runs print the email without writing the hand-off file.

Apply `deploy/mcp-nutzung-schema.sql` and `deploy/mcp-werte-schema.sql` by
hand in the same database. The regular jobs keep 365 UTC days in the value
table; dry runs do not prune it. The original totals remain available if the
new table is missing. Database failures never break the endpoint.

## Deployment record

On 2026-12-09 the operator confirmed the table import and the five MCP PHP
files were deployed as a programme-only update based on the published release
(`stand.js` `ac8667da52`). Catalogue data and assets were unchanged. All five
remote file hashes matched the staged files, and live `initialize`,
`search_catalog` and `get_entry` requests succeeded. Both email formats were
checked locally with MariaDB. The complete live gate passed, including six
visual references and the inventory of 389,560 URLs across 62 sitemaps.
Live database rows and the first scheduled email were not inspected during
deployment.
