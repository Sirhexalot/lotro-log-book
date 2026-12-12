# Operations

- **Check and build locally:** [Project guide](../../AGENTS.md#build-preview-and-tests)
- **A client patch becomes published data:** [Client data run](datenlauf.md) – the gated run from the client archives to the catalogue, the website and the plugin, with its stop conditions and the two scheduled tasks
- **What stays in `~/.cache`:** [Cache state](cache-stand.md) – the published catalogue build, its hashes and inputs, the release folders, and what was deleted as a reproducible trace
- **Check every published address:** `python3 tools/pruefe_entitaeten.py` requests all addresses from `phpdata/sitemaps.json` against the local preview and requires 200 (about 20 minutes; report in `~/.cache/llb-status-fehler.txt`)
- **Compare against the published site:** `tools/filter_vergleich.py` (filters of the catalogue pages), `tools/filter_vergleich_finder.py` (the five finder pages, needs Playwright) and `tools/relation_vergleich.py` (relations on sample detail pages) read both sides and report what only one has; counts differ whenever the preview is newer, groups and options must not
- **Upload a release:** [Publishing a release](upload.md) – components, the confirmed server state,
  and how to get a whole component up quickly with parallel connections
- **Publish:** [binding approval and upload rules](../../AGENTS.md#publication-privacy-and-rights)
- **Understand deployment:** [arc42 distribution view](../arc42/07-deployment-view.md) with artefacts, target paths, cache and open infrastructure details
- **Check titles and search engine descriptions:** [SEO rules](seo.md)
- **Sitemap `<lastmod>` policy and change tracking:** [Sitemap dates](sitemaps.md)
- **Daily report by mail:** [top ten entities of the month](tagesbericht.md) –
  `php/cron/report.php`, set up in the konsoleH cron manager

The original PHP switchover is documented in the [archive](../archiv/php-umbau.md). Its command sequence is not a guide for a regular release.

- [Daily MCP usage report](mcp-bericht.md)
