# Daily MCP usage report

`php/cron/mcp-bericht.php` evaluates one day of `llb_mcp_nutzung` and sends a
mail to `llb@sirhexalot.de`. The table holds one aggregate row per (UTC day,
tool, language, type, active filter names, result): totals only, never a search
text, a filter value, an address or character state.

## What the mail contains

- Subject: `LOTRO Log Book · MCP-Nutzung am YYYY-MM-DD`
- Calls, hits, calls without hits (and their share), errors
- Tables per tool, result, language, entry type and set filters
- Seven-day trend per day and tool
- Plain-text alternative; a closing note names what is stored

`--trocken` prints instead of sending, `--html` prints only the HTML,
`--tag=YYYY-MM-DD` reads another day, `--tage=14` another trend length. Every
run writes `phptmp/llb-mcp-bericht.json`; failures go to
`phptmp/llb-mcp-bericht.log` and exit 1.

## Two ways to run it

1. **Own cron job** in konsoleH (Settings → Cronjob Manager), like the entity
   report: interpreter `/usr/bin/php84`, script
   `/usr/www/users/<konto>/mm/php/cron/mcp-bericht.php`, schedule `0 9 * * *`.
2. **Without a second cron job:** the existing 08:00 `php/cron/report.php` also
   writes `phptmp/llb-mcp-bericht.json`. The OpenChamber task **LOTRO
   MCP-Nutzung morgens 09:05** reads that file over FTPS, compares it with the
   previous day and reports totals, empty-result rate, errors and new filter
   patterns. It changes no repository or server file except its own state under
   `~/.cache/llb-mcp-bericht.json`.

The database table is created by hand (`deploy/mcp-nutzung-schema.sql`). A
missing table or an unreachable database costs the count and the report, never
the endpoint.
