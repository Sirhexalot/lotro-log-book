# SEO and analytics review — November 2026

**Scope:** `https://llb.sirhexalot.de/`\
**Current snapshot:** 29 November 2026, with final-requested Search Console data through 26 November\
**Original collection:** 25 November 2026, with Search Console data through 22 November\
**Purpose:** evidence-led review of indexing, technical SEO, performance, and traffic opportunities. This report is an audit, not approval to change hosting or publish a release.

## Current snapshot — 29 November 2026

Google Web Search visibility fell across both the canonical and legacy hosts in the latest matched week. The old recipe still appears as Google's canonical in its stored inspection record, while the destination is absent from that record and has no reported search impressions in the matched weeks. Its live redirect and destination metadata work. Separately, GA4 shows fewer sessions after a two-day peak in the baseline, but more sessions attributed to Google organic and ChatGPT. These movements call for a focused migration and discovery review; the available data do not identify a single cause.

### Google Web Search: matched weeks and current leaders

Search Console property: `sc-domain:sirhexalot.de`. The domain row uses property aggregation; the host rows use page aggregation with a `page` regex anchored on the exact host (HTTP and HTTPS). Property impressions and page impressions use different deduplication rules. The host rows are neither a partition of the property impressions nor a way to calculate their shares; the domain also includes the bare host and any other matching subdomains.

| GSC scope | 13–19 Nov: clicks / impressions · CTR · position | 20–26 Nov: clicks / impressions · CTR · position | Impression change |
|---|---:|---:|---:|
| Domain property | 25 / 1,778 · 1.41% · 14.59 | 0 / 194 · 0.00% · 24.52 | −89.1% |
| Exact `llb.sirhexalot.de` host | 8 / 200 · 4.00% · 25.37 | 0 / 44 · 0.00% · 22.95 | −78.0% |
| Exact legacy `www.sirhexalot.de` host | 17 / 1,838 · 0.92% · 13.10 | 0 / 146 · 0.00% · 25.45 | −92.1% |

These are equal Friday–Thursday windows, with all seven dates returned in each series. GSC dates are Pacific time. The standard MCP reporting window ends three days before collection; both the daily series and the `dataState=final` comparison ended on 26 November. That verifies the dates and the observed zero clicks in the later week, without guaranteeing completeness or saying anything about 27–29 November. The property series already fell from 669 and 700 impressions on 13–14 November to 172, 133, then 45 on 15–17 November; 20–26 November stayed at 16–41 daily. The matched decline is sensitive to the two early peaks and persisted beyond them in this series. Google's [November core update](https://status.search.google.com/incidents/WLxcJyC6jMWMfryxsKMc) ran 10–24 November and overlaps the measured fall; the [24 November notice](https://status.search.google.com/incidents/AXrqxXXdtSjj3672ux7X) preannounced a December rollout and does not document a November start. Timing alone cannot distinguish ranking changes, changing demand or result mix, and host consolidation.

The broader **30 October–26 November** domain window recorded **85 clicks, 5,094 impressions, 1.67% CTR and position 12.2**. This window overlaps the original review substantially and is not an independent growth comparison. Leading page rows by clicks included current-host [quest `70076116`](https://llb.sirhexalot.de/en/quest/70076116/) (9 clicks / 25 impressions), the old `www` English homepage (8 / 22), the old recipe (5 / 141), and current-host [quest `70075D80`](https://llb.sirhexalot.de/en/quest/70075D80/) (4 / 29). The current-host [Parth Rhavas area](https://llb.sirhexalot.de/en/area/268455278/) drew 2 / 84 at position 6.3; in the latest week it had 0 / 5, while the [English map](https://llb.sirhexalot.de/en/map/) had 0 / 8 at position 64.9. Visible 28-day queries included `lotro hunter of parth rhavas` (1 / 10), `lotro the rites of purification` (1 / 11) and `lotro the state of the expedition` (0 / 15). In the latest week, even visible domain queries such as `lotro bitter scenes in audaghaim` and `lotro lost lore of the north men` had just 3 impressions each and no clicks. Query reports omit anonymised queries and can return fewer rows than page or property reports. Low-volume rows do not justify a broad title-template rewrite.

### The legacy recipe in the −77% recommendation

The owner-provided recommendation names [the `www` recipe URL](https://www.sirhexalot.de/en/recipe/70077775/) and does not show its comparison dates. Exact URL filters on the explicit weeks above independently reproduce **66 → 15 impressions (−77.3%)**, **4 → 0 clicks**, and **position 5.0 → 6.7** on that address. This is consistent with the recommendation, but its date boundaries cannot be confirmed from the screenshot. Its visible exact-name query variants also weakened (`lotro pinch of purified delothlin powder`: 6 → 1 impressions; `pinch of purified delothlin powder lotro`: 4 → 1). The exact [destination](https://llb.sirhexalot.de/en/recipe/70077775/) reported **0 clicks and 0 impressions in both weeks**; the drop is not offset by any reported gain on the destination in these windows.

| Address | URL Inspection on 29 Nov | Live HTTP on 29 Nov |
|---|---|---|
| Legacy `www` | **Submitted and indexed**, last crawled **9 Nov 04:16 UTC**, before the documented 10 Nov redirect. Google canonical: old `www` URL; declared canonical: current `llb` URL. | One **301** to the corresponding HTTPS `llb` path; a test query string was also preserved. Bare-host HTTPS and `llb` HTTP variants also reached the destination in one redirect. |
| Canonical `llb` | **URL is unknown to Google**; no crawl date, fetched page or canonical returned. | **200**, self-canonical, DE/EN/FR hreflang, no meta or header `noindex`; exact recipe name, ingredients and related links in initial HTML. Listed in the English recipe sitemap, with `lastmod` 26 Nov. |

The stored legacy record predates the redirect, so it does not show Google recrawling the site as it is now. The evidence is consistent with incomplete migration consolidation for this pair; it does not establish that the redirect, snippet, core update, or a particular release caused the visibility loss. Keep the single-hop redirect and current recipe copy. Confirm crawlable links to the destination from the crafting hub and relevant product/ingredient pages, then track this pair with exact page filters and URL Inspection after recrawl. Escalate if fresh inspection still chooses the legacy address or the destination remains unknown after evidence of discovery.

### Index coverage, live inventory and targeted inspections

- **Owner's latest property overview screenshot:** **3,288 indexed**, **284,216 excluded**, and **no Core Web Vitals data**. This is the property overview; the historical **1,723** came from a sitemap-filtered report. These are different scopes and do not establish growth by subtraction or give an overall sitemap indexation rate.
- **Google Sitemaps API:** one submitted index (`/sitemap.xml`), submitted and last downloaded **25 November 2026 at 12:30 UTC**; not pending, zero errors and warnings, **340,932** API-reported submitted web URLs. The legacy API `indexed` field returned `0`; this deprecated field is not an indexation count. Neither the earlier UI's **289,060** recognised pages nor the current property overview is interchangeable with this field or with the live inventory.
- **Live XML on 29 November:** **365,203 entries in 52 child maps**, zero duplicate URLs or child-fetch errors, all entries on HTTPS `llb` with valid `lastmod`. The application map has 51 URLs, including all three chat guides; `/fr/objet/` was absent. **325,472** entries (89.1%) have `2026-11-26`; the remaining **39,731** have `2026-11-25`. Check a few representative entries against the previous page models and the persistent fingerprint inputs: a shared model change could explain the cluster, but a calendar date on the wire cannot prove that the main content changed on every URL. Do not reset dates wholesale. The differing crawl/sitemap timestamps and report definitions leave the count mismatch unresolved.

Eleven fresh, read-only inspection calls (ten distinct URLs; the canonical recipe was fetched twice successfully) plus transport retries were well below 2,000/day. In addition to the recipe pair:

| URLs | Stored Google evidence | Live implications |
|---|---|---|
| `/en/map/`, `/en/area/268455278/` | Submitted and indexed, self-canonical; crawled 22 Nov and 9 Nov respectively | Both live, serving their own canonicals; the map's indexing shows that its JavaScript dependency is not a universal indexing block. |
| `/de/aufgabe/`, `/de/belohnungen/` | Crawled, currently not indexed; crawled 10 Nov and 25 Nov respectively | Both live 200, self-canonical and without `noindex`. The quest list exposes 203 links in `<main>` but the rewards app exposes none and only 18 words there before JavaScript. Diagnose separately. |
| `/de/rezept/`, `/fr/recette/`, `/en/in-chat/` | Unknown to Google in these API replies | Live 200, self-canonical without `noindex`; both recipe lists expose 203 `<main>` links; the chat guide is new. For URLs also shown in older report screenshots, different observation times/reports do not resolve the discrepancy; retain both observations. |
| `/fr/objet/` | Stored “Excluded by ‘noindex’ tag”; last crawled 11 Nov; declared and Google canonical `/fr/recherche-objets/` | Now 301s to `/fr/recherche-objets/`, which returns 200 with self-canonical and no `noindex`. The historical claim that all five examples returned 200 must not be used as evidence of the current route. |

### GA4: acquisition, engagement and date verification

GA4 property `562966708`, exact `hostName = llb.sirhexalot.de`, property timezone **Europe/Berlin**. Use the same calendar dates as GSC for context; their midnight boundaries differ, and GA4 sessions are not GSC clicks. Date-only Data API requests returned all seven expected rows in each explicit range, matched the corresponding slices of a 14-day request, and matched a separate `9daysAgo`–`3daysAgo` request for 20–26 November on collection day. This verifies the current explicit-date requests; it does not retroactively fix inconsistent historical requests. Totals below come from separate reports without dimensions; source or daily row sums are not substituted for period totals.

| GA4 metric | 13–19 Nov | 20–26 Nov |
|---|---:|---:|
| Sessions | 830 | 441 (−46.9%) |
| Engaged sessions | 341 | 217 |
| Engagement rate | 41.1% | 49.2% (+8.1 percentage points) |
| Total users | 570 | 215 |
| Page/screen views | 2,263 | 1,445 |
| Average session duration | 4 min 23 s | 8 min 36 s |
| Key events reported | 0 | 0 |

The first week's daily sessions were **63, 51, 44, 289, 234, 86, 67**; the second week's were **48, 53, 58, 61, 60, 74, 87**. The baseline's 16–17 November peak accounts for 523 of 830 sessions, with 208 and 159 attributed to Direct on those two dates. This concentration limits the use of the week-over-week fall as a demand trend. The later week has a higher engaged fraction despite fewer engaged sessions, with lower volumes and a different source mix. Average duration is sensitive to that mix and long visits. No key events were reported; no conclusion about adoption or conversion follows from that. The hostname filter still admitted 14 sessions in the earlier week attributed to a loopback referrer (`127.0.0.1:8924`); flag this likely preview traffic before using the totals as a clean public baseline.

| Leading session source | 13–19 Nov | 20–26 Nov | Current engagement rate |
|---|---:|---:|---:|
| Direct | 498 | 238 | 41.6% |
| Google / organic | 42 | 58 | 63.8% |
| ChatGPT / AI Assistant | 25 | 36 | 61.1% |
| LOTROInterface / referral | 55 | 36 | 77.8% |
| Facebook (four observed host variants combined) | 146 | 41 | — |
| Reddit / Organic Social | 42 | 14 | 78.6% |
| LOTRO forums / referral | 4 | 10 | 50.0% |

Google/Bing Organic Search source rows together were 43 → 61; Google organic GA4 attribution rose even as reported GSC Web Search clicks fell. The daily GA4 source report returned seven non-zero Google organic rows in the later week (3, 8, 9, 7, 11, 12 and 8); the Organic Search landing report led with `/de` (14 sessions), `/en` (10), and `/de/spielstand` (8, seven engaged). Treat the mismatch as a **scope/measurement discrepancy to check**, not proof of misattribution or a valid clicks-to-sessions ratio; timezones, attribution and sessions versus result clicks matter. Repeat the same source, landing and GSC host checks over subsequent final weeks. The current sources report summed to 440, one below the 441 period total. Direct includes unclear attribution and does not prove direct navigation. No Consent Mode configuration was independently verified, and the figures do not measure all visitors.

In the latest matched week, GA4 page views were led by `/de/karte/` (226), `/en/map/` (149), `/de/` (99), `/en/progress/` (84), and `/en/` (79). Leading **landing** sessions were `/en/map` (73), `/de/karte` (70), and `/en` (60); `(not set)` accounted for 35. The progress and import pages had 14/15 and 12/13 engaged landing sessions, respectively, useful directional signals at small volume. The maps are both major entry routes and the most viewed pages. Prioritise map startup and preserve access from the language homepages; assess progress/import with a privacy-safe measurement of use only if a new measurement decision is made.

#### Focused AI referral follow-up

The separate focused check used the same property, exact hostname, and Berlin dates, and verified the `chatgpt.com` attribution against MCP. `chatgpt.com` / `ai-assistant` / `AI Assistant` is one set of sessions, counted once. **22–28 November:** **53 / 455 sessions (11.6%)**, compared with **21 / 818 (2.6%)** on **15–21 November**: **+152%** in observed ChatGPT sessions. The daily counts were **7, 3, 9, 9, 3, 10, 12** versus **1, 3, 4, 5, 3, 1, 4**. A direct Data API cross-check reproduced the counts and the dimensionless denominators. Date-only row sums were **456 / 821** (latest / baseline), and date plus acquisition dimensions summed to **460 / 821**; the metric is not additive across these reports. Shares use the dimensionless period totals.

The provisional 26–28 November subset was **25 / 203 (12.3%)** versus **8 / 168 (4.8%)** on **19–21 November**, the prior matching weekdays. Excluding the latest two days gives the matched GA4 weeks above: **36 / 441 (8.2%)** versus **25 / 830 (3.0%)**. The increase holds before the latest two days are included, but the sample is small and does not show that the chat-guide launch caused it. No other named AI referral sources were found in the focused source rows. These are observed website referrals, not assistant citations, Google AI Mode/Overviews impressions, or crawler activity. The local operational summary separately recorded **16 MCP calls on 26 Nov, 4 on 27 Nov, and 0 recorded on 28 Nov (UTC)**, with collection starting at launch on 26 November and no prior comparator. Neither these calls nor unlabelled Direct sessions are included in the observed AI referrals.

**GoatCounter correction:** the reported “100–120” has no confirmed unit or time basis. An earlier interpretation as a ten-day total was unsupported. The dashboard requires login; the public tracker snippet and a dashboard redirect do not establish the count. No GoatCounter-to-GA4/GSC share or discrepancy is inferred.

### Scoped technical and performance checks

- The root with English request language returned **302 → `/en/map/` → 200**, as designed. In sandboxed Chromium's mobile viewport the map had **114 raw vs 2,245 rendered words** and **10 vs 40 links**; `/en/` had **517 vs 648 words** and **43 vs 63 links**. The extraction is a diagnostic, not Google's render. Titles and canonicals agreed before and after rendering, neither route logged console errors in this check, and neither had JSON-LD. The representative entity pages already served titles, self-canonicals, language alternates and substantive facts in HTML; Parth Rhavas exposed 195 main-content links and the recipe exposed 9. The missing entity test was a real 404 with `noindex`. The map retained its documented `no-store` policy. Preserve the crawlable language catalogue and add static routes to the most important hubs where the map currently provides most discovery through JavaScript.
- Live `robots.txt` references the sitemap, allows ordinary search crawlers and names the eight project-denied crawlers. `llms.txt` now returns plain text with the site heading and public MCP guide links; all three guides return 200. The readiness probe found normal HTML rather than negotiated Markdown, and no evidence of browser WebMCP registration. The separate HTTP MCP endpoint is documented in `llms.txt`. These checks do not establish AI reach or a ranking benefit. No change to the current crawler policy or new schema type is justified by this sample. The Lighthouse Agentic Browsing fraction could not be obtained.
- The owner screenshot showed no CWV data. Fresh PSI and CrUX MCP calls timed out; the local equivalent had no PSI/CrUX API key and the keyless PSI request returned HTTP 429. There is no fresh PSI Lighthouse build or real-user p75 LCP/INP/CLS to report. The 25 November Lighthouse figures below are historical lab results; no change in field performance can be inferred.
- **Local mobile lab fallback:** three cold-cache runs per route in sandboxed Playwright Chromium **159.0.8154.6** (Pixel 7 emulation, 4× CPU slowdown, 150 ms added latency, 1.6 Mbps down, external requests and the statistics heartbeat blocked). The direct `/en/map/` LCP was **3.58–3.66 s**, consistently a [landscape card thumbnail](https://llb.sirhexalot.de/karten/en/thumb/268437615.webp); `/en/` was **0.90–0.94 s**, consistently the lead paragraph. Map navigation response start was 195–231 ms. A separate timing trace found the same lazy thumbnail on `/en/map/` and `/de/karte/`: its request started at **3.27 s** and **3.19 s**, after `karten-start-*.js` and `app.js`; transfer finished roughly 0.42 s later, immediately before LCP at **3.69 s** and **3.63 s**. Prioritise earlier discovery and inspect the script dependency before compressing the ~23 kB image. This harness is not PSI; its timings are not a before/after comparison with the historical run.

### Priorities from the current evidence

1. **Track migration and the search drop together.** Keep exact old/new recipe series beside `llb`/`www` host series for the next two complete weekday-matched weeks. Check Google's last crawl, canonical and visibility for the same two URLs. Check canonical internal references to the recipe and related entity pages. Do not change the redirect or recipe title based on the recommendation alone.
2. **Improve discovery of useful hub and entity pages.** Start with a small repeatable cohort of recipe/quest hub pages, high-value detail pages and the rewards app. Audit the server-visible path from language homes/catalogue hubs to them. Consider surfacing helpful links or a brief introduction in the rewards app's initial HTML; avoid changing a healthy crawlable recipe or quest list on the basis of one coverage label. Keep the existing sitemap index and preserve the inspection baseline; investigate the 26 November `lastmod` cluster and reconcile counts in the same GSC scope before drawing trends. No mass validation, submissions or catalogue pruning.
3. **Improve the initial mobile map experience.** Prioritise the direct `/en/map/` and `/de/karte/` routes because they are demonstrated GA4 entry points. Trace when the first above-fold landscape card becomes eligible to load and when its image paints. Test earlier discovery or priority for the measured card, limiting any new preloads to images actually shown above the fold. Recheck both direct routes and `/en/` under fixed conditions. Keep the root redirect decision separate. The old PageSpeed score is not a target in itself.
4. **Recheck acquisition and snippet intent after more data.** Use verified dates and separate period totals, build a documented baseline for Google organic and referrals, and inspect the 16–17 November GA4 peak and the loopback referrer. Parth Rhavas remains a narrow candidate to test an intent-led title only after checking the live result and collecting enough impressions; the current week is too small to infer a snippet defect. Track ChatGPT shares in matched GA4 windows independently of crawler or MCP usage.

### Current method and scope

Claude SEO **v2.6.3** (OpenCode runtime) was used for the bounded inline `seo-audit`/`seo-google` workflow, including `render_page.py --mode auto`, `render_page.py --mode always --viewport mobile --a11y-tree`, `agentic_check.py`, and `seo_updates.py`. The local Claude SEO `google_auth.py --check --json` reported tier −1. GSC `get_search_analytics` and `search_change_breakdown` ran through MCP; after the transport exited, the installed `gsc-cli` completed read-only `get-performance-overview`, `get-search-analytics`, `batch-url-inspection`, `list-sitemaps` and `sitemaps-get` calls. GA4 used the same Google connection via Data API `runReport` to control dimensions independently; the MCP tool's `gsc-cli ga4-traffic-sources` equivalent also reproduced the latest matched source rows for the explicit dates. Google Search Status Dashboard was checked directly for rollout dates; the installed ledger omitted the November ranking event. The live XML inventory parsed the sitemap index and its child files with `defusedxml` (two concurrent XML fetches); the route checks used bounded HTTP GETs. No catalogue-wide HTTP crawl, remote configuration changes, submissions or publishing were performed. The audit makes no composite SEO score because the sample and unavailable data would make it uninformative.

## Original review — 25–26 November 2026

The findings below are retained as the evidence available at the time, including the original 427-URL sample and the owner-provided screenshots. Use the dated snapshot above for current findings and priorities.

## Executive summary

The site has a coherent, language-separated sitemap architecture and working canonical/hreflang metadata on the checked pages. Google is discovering pages: Search Console recorded 5,006 impressions and 85 clicks in its latest 28-day window. The main measurable concern is mobile lab performance, especially a 5.3-second Largest Contentful Paint (LCP) in the latest PageSpeed run. Desktop scored well in that run.

The live sitemap index lists 365,197 URLs across 52 child sitemaps. Each URL now has a `lastmod` based on persistent per-URL content-hash tracking. The first baseline uses the documented 25 November 2026 data-release date; later dates change only when tracked rendered content changes. Search Console showed the sitemap index as successfully submitted and read on 25 November, with 289,060 recognized pages. That count does not match the live XML inventory and is not an indexation census.

CrUX has no field data for the checked homepage on either phone or desktop. Therefore, the PageSpeed numbers below are Lighthouse lab measurements, not real-user Core Web Vitals. A stratified Google URL Inspection sample completed for 427 URLs in 49 language/page-class strata. It found 13 indexed URLs, 35 reported as crawled but currently not indexed, 15 discovered but currently not indexed, and 364 URLs unknown to Google. The sample is diagnostic and is not a site-wide indexation estimate.

## 1. Indexing and sitemap evidence

### Sitemap inventory

- The live sitemap index contains **52 child sitemaps**: language and entity-class partitions plus the static-pages sitemap.
- A safe XML inventory of those child maps found **365,197 URL entries** in total. All URL entries have a valid `lastmod`.
- The existing partitioning makes a useful stratified inspection possible. The local inventory covers 17 entity classes across German, English and French, with items split into two maps.
- Search Console's sitemap screen showed the index submitted and last read on **25 November 2026**, with status **Successful**, **289,060 recognized pages**, and zero recognized videos. At the time of the audit inventory, the live XML contained **365,191 URL entries**; a later release added six entries, bringing the current total to **365,197**. The mismatch with Search Console remains unexplained and should not be treated as an indexation total.

### `lastmod`

The source data did not contain trustworthy per-URL modification dates, so build time and file modification time were not used as substitutes. The PHP sitemap path now fingerprints render-ready detail and list page models and persists per-canonical-URL hash/date state outside the repository. Unchanged pages retain their previous date; new or changed tracked pages receive the Berlin build date. The initial baseline is the documented 25 November 2026 data-release date. Application URLs and the set landing page have no dedicated page model and retain that baseline unless an operator explicitly supplies a date. Child sitemaps and the sitemap index expose the newest applicable date.

**Published and verified:** the 25 November release included the sitemap data and renderer. The deployed sitemap index had 52 child sitemaps; checks of the application sitemap and a 45,000-URL item sitemap confirmed valid `lastmod` on every checked entry. The complete release inventory reported 365,197 URLs and no deviations. This is metadata about tracked content, not evidence that adding `lastmod` improves crawling or indexing.

### URL Inspection sample

The stratified sample covered **427 URLs in 49 language/page-class strata**, with up to ten URLs per stratum. All 427 inspections completed; there were no failed API batches. The results were:

| Inspection outcome | URLs | Interpretation |
|---|---:|---|
| Indexed | 13 | Google returned an indexed/pass verdict |
| Crawled — currently not indexed | 35 | Google reports `Crawled - currently not indexed`; all 35 were fetchable and allowed by robots.txt |
| Discovered — currently not indexed | 15 | Google reports `Discovered - currently not indexed`; these have not yet been fetched |
| Unknown to Google | 364 | Google reports `URL is unknown to Google`; this is not an explicit exclusion verdict |

The tool reported **zero** sample URLs as robots-blocked, fetch-error, or canonical-issue. These are observations about this sample only. The 35 crawled-but-not-indexed URLs and 15 discovered-but-not-indexed URLs are concrete follow-up candidates; the 364 unknown URLs must not be counted as confirmed non-indexed pages. Search Analytics visibility is not used as an indexing proxy.

The table gives the complete result by sampled sitemap stratum. Each row is a small sample, not a population rate; the strata were sampled up to ten URLs each rather than weighted by their very different sitemap sizes.

| Language / sitemap class | Sampled | Indexed | Crawled, not indexed | Discovered, not indexed | Unknown to Google |
|---|---:|---:|---:|---:|---:|
| de/aufgabe | 10 | 0 | 1 | 0 | 9 |
| de/auftraggeber | 10 | 0 | 0 | 0 | 10 |
| de/fraktion | 10 | 0 | 0 | 0 | 10 |
| de/gebiet | 10 | 0 | 2 | 0 | 8 |
| de/gegenstand | 10 | 0 | 0 | 0 | 10 |
| de/haendler | 10 | 0 | 0 | 2 | 8 |
| de/handwerk | 1 | 0 | 0 | 1 | 0 |
| de/instanz | 10 | 0 | 0 | 4 | 6 |
| de/katalog | 1 | 0 | 0 | 0 | 1 |
| de/landmarke | 10 | 0 | 0 | 0 | 10 |
| de/region | 7 | 2 | 5 | 0 | 0 |
| de/rezept | 10 | 0 | 0 | 0 | 10 |
| de/set | 10 | 0 | 0 | 0 | 10 |
| de/tat | 10 | 0 | 0 | 0 | 10 |
| de/titel | 10 | 0 | 0 | 0 | 10 |
| de/tugend | 10 | 0 | 3 | 0 | 7 |
| en/area | 10 | 0 | 2 | 0 | 8 |
| en/catalogue | 1 | 0 | 0 | 0 | 1 |
| en/crafting | 1 | 0 | 0 | 1 | 0 |
| en/deed | 10 | 0 | 0 | 0 | 10 |
| en/faction | 10 | 0 | 2 | 0 | 8 |
| en/instance | 10 | 0 | 0 | 2 | 8 |
| en/item | 10 | 0 | 0 | 0 | 10 |
| en/landmark | 10 | 0 | 0 | 0 | 10 |
| en/quest | 10 | 0 | 1 | 0 | 9 |
| en/quest-giver | 10 | 0 | 1 | 0 | 9 |
| en/recipe | 10 | 0 | 4 | 0 | 6 |
| en/region | 7 | 4 | 3 | 0 | 0 |
| en/set | 10 | 0 | 0 | 0 | 10 |
| en/title | 10 | 0 | 0 | 0 | 10 |
| en/vendor | 10 | 0 | 0 | 1 | 9 |
| en/virtue | 10 | 0 | 2 | 0 | 8 |
| fr/artisanat | 1 | 0 | 0 | 0 | 1 |
| fr/catalogue | 1 | 0 | 1 | 0 | 0 |
| fr/donneur-de-quete | 10 | 0 | 0 | 0 | 10 |
| fr/ensemble | 10 | 0 | 0 | 0 | 10 |
| fr/faction | 10 | 0 | 0 | 0 | 10 |
| fr/instance | 10 | 0 | 0 | 3 | 7 |
| fr/marchand | 10 | 0 | 0 | 1 | 9 |
| fr/objet | 10 | 0 | 0 | 0 | 10 |
| fr/prouesse | 10 | 0 | 0 | 0 | 10 |
| fr/quete | 10 | 0 | 0 | 0 | 10 |
| fr/recette | 10 | 0 | 0 | 0 | 10 |
| fr/region | 7 | 6 | 1 | 0 | 0 |
| fr/site | 10 | 0 | 0 | 0 | 10 |
| fr/titre | 10 | 0 | 1 | 0 | 9 |
| fr/vertu | 10 | 0 | 0 | 0 | 10 |
| fr/zone | 10 | 0 | 1 | 0 | 9 |
| global/-seiten.xml | 10 | 1 | 5 | 0 | 4 |

### Search Console page-indexing overview

A later screenshot supplied by the site owner shows the Page indexing report filtered to `https://llb.sirhexalot.de/sitemap.xml`:

| Status | URLs |
|---|---:|
| Indexed | 1,723 |
| Not indexed | 281,482 |
| └ Found — currently not indexed | 276,697 |
| └ Crawled — currently not indexed | 4,773 |
| └ Duplicate — Google chose a different canonical | 12 |
| Server errors (5xx) | 0 |

The three listed exclusion reasons sum to the not-indexed total. The report shows validation as **not started** for those reasons. That status is not itself an error and does not mean validation is required: use validation after correcting a confirmed issue, not to ask Google to index every discovered URL. The largest category is “Found — currently not indexed”; the practical response is to prioritize important URLs and review internal discovery, distinct page value, and crawl demand, not to resubmit or validate the entire sitemap. The 4,773 crawled-but-not-indexed URLs deserve targeted review for usefulness, duplication, and search intent. Check the 12 canonical cases individually.

### Crawled-not-indexed growth and a failed validation (26 November 2026)

Two further owner screenshots show the same exclusion reason without the sitemap filter:

| Observation | Value |
|---|---:|
| Affected pages | 5,980 |
| Chart | near zero before 22 November, rising steeply to about 6,000 by 24–25 November |
| Validation | started 22 November, **failed** 24 November |
| Example URLs | `/de/rezept/`, `/fr/recette/`, `/fr/objet/`, `/de/aufgabe/`, `/de/belohnungen/`; all last crawled 25 November |

The examples are ordinary catalogue and application URLs. A direct check of five of them on 26 November returned HTTP 200 with a self-referencing canonical and no `noindex`, so robots, fetch and canonicalisation are not the obstacle. `https://llb.sirhexalot.de/de/belohnungen/` is an application page that ships about 7 kB of shell markup and loads its list client-side, so its crawled text is thin.

This curve is what the first broad crawl of a large catalogue looks like: Google began fetching widely around 22 November and keeps a growing backlog instead of admitting pages to the index. The figure is not comparable with the earlier sitemap-filtered screenshot (4,773), because that view was restricted to `/sitemap.xml`.

A failed validation is Google's verdict, not a technical error: it re-checked the URLs and still considered them not worth indexing. Re-running validation without a substantive change would fail the same way. The response is to improve what those pages offer and to keep crawl demand on the hubs that matter, not to validate the catalogue again. Two weeks of data from a three-week-old site are not evidence of a penalty, a block or a broken release.

The screenshot's indexed and not-indexed counts total 283,205, which differs from the sitemap screen's 289,060 recognized pages and the current XML inventory of 365,197 URLs. These are different Search Console report counts and may reflect different processing or coverage; the available evidence does not reconcile them. Do not calculate an overall sitemap indexation rate from these figures.

## 2. Search Console performance

Latest reported 28-day window: **26 October–22 November 2026**.

| Metric | Value |
|---|---:|
| Clicks | 85 |
| Impressions | 5,006 |
| CTR | 1.7% |
| Average position | 11.9 |

The 90-day request returned the same totals and date range, suggesting the currently available search data is concentrated in this recent window; it should not be interpreted as a measured full 90-day trend.

Some leading page rows are on `www.sirhexalot.de` or `sirhexalot.de`, alongside the canonical `llb.sirhexalot.de` host. A live request to the old `www` homepage resolved to the current canonical host. This is consistent with migration history, but the remaining old-host Search Console rows are worth monitoring until they disappear.

The rule-based CTR-opportunity report found many low-volume candidates. Its largest returned examples were:

- An English recipe page on the old `www` host: 138 impressions, 5 clicks, position 5.3, CTR 3.6%.
- An English area page on the current host: 83 impressions, 2 clicks, position 6.3, CTR 2.4%.
- Several English quest pages with roughly 37–62 impressions and no clicks.

These are inspection candidates, not guaranteed click gains. The tool's expected-click values use generic position-based CTR benchmarks and are estimates.

### Title and meta description spot-check

The live canonical pages all had a title, meta description, and self-referencing canonical. Google may rewrite snippets, so the HTML metadata below is not proof of the exact text users saw in search.

| Page | Live title and meta description | GSC evidence (26 Oct–22 Nov) | Assessment |
|---|---|---|---|
| [Pinch of Purified Delothlín Powder recipe](https://llb.sirhexalot.de/en/recipe/70077775/) | **Title:** “Pinch of Purified Delothlín Powder – Recipe – LOTRO Log Book”<br>**Description:** “Recipe: Pinch of Purified Delothlín Powder. Farmer, Sul Madásh. Level 151. 1 ingredient. Ingredients and critical crafting · Delothlín Crystal.” | Page row: 138 impressions, 5 clicks, position 5.3. The visible query rows include the exact recipe name and “Delothlín Crystal”; those rows total only 14 impressions, so they do not explain the full page total. The reported `www` URL redirects with 301 to this canonical URL. | Strong entity/query alignment in the title and useful recipe facts in the description. No copy change is justified from current evidence. Monitor the legacy-host row and redirect consolidation. |
| [Parth Rhavas area](https://llb.sirhexalot.de/en/area/268455278/) | **Title:** “Parth Rhavas – Area – LOTRO Log Book”<br>**Description:** “Area in Draugardh: Parth Rhavas. 106 quests, 5 deeds, 73 items. With map and quest givers.” | Page row: 83 impressions, 2 clicks, position 6.3. Visible queries include “lotro hunter of parth rhavas” (7 impressions, 1 click) and “lotro scouting parth rhavas” (4 impressions, no click); the visible query rows total 15 impressions. | The page ranks for quest/deed-intent searches, while its title says only “Area”. This is the clearest test candidate: try a title that names the useful contents, e.g. “Parth Rhavas Quests, Deeds & Map – LOTRO Log Book”, and a description that foregrounds browsing those entries. This is a hypothesis, not a confirmed title defect. |
| [The State of the Expedition quest](https://llb.sirhexalot.de/en/quest/70050B1B/) | **Title:** “The State of the Expedition – Quest – LOTRO Log Book”<br>**Description:** “Quest: The State of the Expedition. Rhovanion › Ered Mithrin, level 118. 3 steps. 1 reward. Objectives and the place on the map.” | Page row: 57 impressions, no clicks, position 5.9. Visible exact-name query variants total 20 impressions, with positions 4.0–5.7 and no clicks. | The title already matches the query wording. The small sample does not establish that the title or description is the cause; check the actual result and competing snippets before changing it. |
| [Marks of a Conspiracy quest](https://llb.sirhexalot.de/en/quest/7004E843/) and [Lost Lore of the Dwarf-holds: Ironfold](https://llb.sirhexalot.de/en/quest/70050265/) | Titles use the exact quest names followed by “Quest – LOTRO Log Book”; descriptions state location, level, steps, and rewards. | Respectively 37 and 62 page impressions, zero clicks, average positions 6.2 and 7.4. The visible name-query rows were only 2 and 18 impressions. | Both titles already contain the searched quest names. These are low-volume candidates to inspect, not evidence for a broad template rewrite. |

**Recommendation:** keep the recipe and quest title patterns for now. If testing one metadata change, start with the Parth Rhavas area page, whose query mix shows a plausible mismatch between “Area” wording and the quests/deeds people search for. Change only that page, then compare the same page/query group after an adequate observation period. Query-level totals can be lower than page totals because some queries are not exposed in Search Console.

The automated structural alert check did not flag traffic concentration or a high-impression page beyond position 10 at its configured thresholds. That is a narrow rule-based check, not evidence that no SEO issue exists.

## 3. GA4 analytics

The new site had been live for about three weeks at the time of review. Historical 90-day and explicit-date GA4 queries returned inconsistent windows, so they are not used as trend evidence. Relative 7-day windows, filtered to `llb.sirhexalot.de` in Europe/Berlin, provide the more reliable comparison available:

| Relative week | Sessions | New-user sessions | Returning-user sessions | Not set |
|---|---:|---:|---:|---:|
| 11–17 November | 832 | 534 | 239 | 59 |
| 18–24 November | 432 | 147 | 192 | 93 |

Sessions fell 48% between these two weeks. Two weeks of data from a recently launched site are not enough to establish a sustained decline. Returning-user share is a session classification, not a count of unique people; among sessions classified as new or returning, 57% in the latest week were returning. Their engagement rate was 71.9%.

In the latest week, top page views included `/de/karte/` (282), `/en/map/` (171), `/en/` (107), and `/en/progress/` (75). Leading source sessions included Direct (202), Google organic (47), Facebook `l.facebook.com` (47), LOTROInterface (44), ChatGPT (32), and Reddit (18). These are GA4 attributions, not a measure of citations or search visibility. No key events/conversions were observed.

GSC clicks and GA4 sessions are not directly comparable with the current filters and scopes. Keep the reports separate until hostname/property mapping and date boundaries are verified.

## 4. Technical SEO spot checks

The following were observed on 25 November:

- `/en/` and `/de/` return 200, each with a self-referencing canonical and reciprocal `de`, `en`, and `fr` hreflang links.
- The root request `/` resolves to `/en/map/`; its final page has a canonical to that map page and language alternatives to the German and French map pages. The project configuration documents the root-to-map redirect as intentional.
- The legacy `www` homepage resolves to the canonical host.
- Checked pages expose a title and meta description. The homepage/map pages had no JSON-LD block in the checked HTML.
- `robots.txt` is present and references the sitemap. Its disallow rules block several crawlers. The crawler-access audit reports 7 of 10 tested agents allowed, including `OAI-SearchBot`, `Claude-SearchBot`, `Claude-User` and `PerplexityBot`; it reports `GPTBot`, `ClaudeBot` and `Bytespider` disallowed. This matches the project's documented hosting/provider restrictions. At audit time `/llms.txt` returned 404; this is optional and is not an indexing defect. A curated file is now generated by `build_seo.py` as an agent-facing discovery aid, with language-specific public entry points. The community proposal does not affect Google Search rankings, and no ranking, traffic or citation gain is assumed.
- The map page sends `Cache-Control: no-cache, no-store, must-revalidate, max-age=0`, as intended by the project rules. The checked language homepages instead returned `Cache-Control: max-age=0`; confirm whether this difference is expected for the PHP route/cache setup.

These are spot checks, not a complete crawl of all 365,197 currently listed URLs. Canonical and hreflang consistency was not tested across every entity type or for every missing/alternate translation.

### Search Console crawl statistics

A Search Console crawl-statistics screenshot, last updated **23 November 2026**, reports **37,510 crawl requests**, **809 MiB** total download size, and **190 ms** average response time. The host breakdown is 27,414 requests to `llb.sirhexalot.de`, 10,023 to `www.sirhexalot.de`, and 73 to `sirhexalot.de`. The displayed chart spans 7–23 November: requests peak near the start of the plotted period and then fall to a much lower level. By response, 94% are HTTP 200 and 6% are permanent redirects (301); not-found, unreachable-page and 5xx responses are each shown as below 1%. Google reports **“No problems”** for all three hosts.

The 301 share and continued requests to `www` are consistent with Google still crawling legacy-host URLs during the migration, but the screenshot does not identify the redirected URLs or prove that every 301 is migration-related. Live checks already confirmed that the www homepage and recipe URL redirect to the canonical host; a further spot check on 25 November confirmed that the canonical host preserves representative paths and query strings for www URLs, and that the bare host redirects to the same canonical host. A checked old flat route required a second redirect on the canonical host to reach its current route.

Five supplementary URL Inspection checks on 25 November found:

| Legacy-host URL | Inspection result | Google canonical | Last crawl |
|---|---|---|---|
| `https://www.sirhexalot.de/` | Submitted and indexed | `https://www.sirhexalot.de/` | 8 Nov 2026 |
| `https://www.sirhexalot.de/en/recipe/70077775/` | Submitted and indexed | `https://www.sirhexalot.de/en/recipe/70077775/` (user canonical: `https://llb.sirhexalot.de/en/recipe/70077775/`) | 9 Nov 2026 |
| `https://www.sirhexalot.de/de/karte/` | Submitted and indexed | `https://www.sirhexalot.de/de/karte/` (user canonical: `https://llb.sirhexalot.de/de/karte/`) | 9 Nov 2026 |
| `https://www.sirhexalot.de/de/aufgabe/700005C0/` | URL unknown to Google | Not reported | Not reported |
| `https://www.sirhexalot.de/de/gegenstand/70052A0F/` | URL unknown to Google | Not reported | Not reported |

The two indexed results' last crawls predate the 10 November host redirect described in the project history, so they do not show Google having processed the current redirect; the two unknown URLs likewise do not establish a problem. This small, deliberately selected sample is diagnostic only and is not an estimate of all www URLs. Keep internal links and sitemap entries on the canonical host and monitor whether Google refreshes the stale legacy-host records. The low average response time and negligible displayed error shares are reassuring for this snapshot, not a guarantee for every URL or a measure of user-perceived page performance.

## 5. Performance and Core Web Vitals

CrUX reports **not enough data** for the homepage on both phone and desktop. No real-user p75 Core Web Vitals are available for this URL from the checked CrUX API response.

Latest PageSpeed Insights Lighthouse lab run:

| Strategy | Performance score | FCP | LCP | TBT | CLS |
|---|---:|---:|---:|---:|---:|
| Mobile | 78/100 | 1.1 s | 5.3 s | 190 ms | ~0 |
| Desktop | 91/100 | 0.3 s | 1.3 s | 190 ms | ~0 |

The mobile result is the priority: lab LCP is slow, while FCP, TBT and layout stability look substantially better. Lighthouse runs varied between repeated calls (mobile scores ranged from the mid-60s to high-70s and LCP stayed above five seconds), so treat a single score as directional and reproduce under a fixed environment before attributing cause.

PageSpeed listed unused CSS, unused JavaScript and redirects among its mobile opportunities. The root URL intentionally redirects to the map view, so test the final destination directly as well; do not remove the documented redirect without a product decision. The unused-code opportunities are candidates for measurement, not instructions to remove code globally from a large multi-page application.

## 6. Prioritised recommendations

### P1 — Diagnose the mobile LCP on the actual landing route

Run repeatable PSI/Lighthouse tests against both `/en/` and `/en/map/`, identify the actual LCP element, and inspect its image/font/resource priority and server response timing. Improve the specific critical resource rather than applying broad minification or removing shared code. Re-test several times and record the run conditions. Field validation will remain unavailable until CrUX has sufficient traffic.

### P1 — Follow up the sampled non-indexed URLs and reconcile sitemap counts

Review the 4,773 URLs shown as crawled but currently not indexed and the 12 alternate-canonical cases in the Search Console page-indexing report, beginning with a representative URL sample. Cross-check the previously inspected 35 crawled and 15 discovered sample URLs; do not extrapolate that equally stratified sample to all sitemap URLs. “Found — currently not indexed” accounts for 276,697 URLs in the screenshot, but is not a request to validate or inspect every URL. Separately investigate why Search Console showed 289,060 recognized pages while the contemporaneous XML inventory contained 365,191 URLs; do not infer indexability from the mismatch alone. The 5,980 crawled-not-indexed pages of 26 November and the validation that failed on 24 November belong to the same review; do not restart validation before a substantive change on those pages, and do not read the growth as a penalty.

### P2 — Maintain and validate sitemap change dates

The hash-based `lastmod` implementation is live. Preserve its state file across releases and do not reset dates from build or deployment time. The current initial baseline is a single documented release date, not historical per-page change evidence. Monitor sitemap parsing and Search Console without assuming the dates will increase crawl or indexation.

### P2 — Review the small number of CTR opportunities

Test a more intent-led title/description on the Parth Rhavas area page only, after checking its live search result. Keep the recipe and quest candidates under observation because their current titles closely match the visible query wording. Recheck page/query impressions and clicks after an appropriate observation window; generic CTR benchmarks are not forecasts.

### P3 — Monitor migration residue and analytics scope

Track old-host URLs appearing in GSC and the 10,023 crawl requests to `www.sirhexalot.de` in the 23 November crawl-statistics screenshot. Representative live redirects work; URL Inspection still shows two www URLs as indexed with November 8–9 crawls, before the host redirect, while two other inspected www URLs are unknown to Google. Monitor for Google to refresh the old records rather than treating these five URLs as representative of the whole host. For future click/session comparisons, either obtain compatible hostname/property coverage or keep GSC and GA4 results separate. The current helper correctly refuses a ratio because the filters do not match.

### P3 — Keep crawl-policy choices explicit

The denied training/data crawlers and allowed search/user-driven agents align with the current project policy. No robots change is recommended by this audit. Review `robots.txt` only if that policy changes; crawler allowances do not guarantee indexing or AI citations.

### P2 — Keep the curated `llms.txt` aligned with public entry points

`build_seo.py` now generates `/llms.txt` with the German, English and French public hubs; the large entity inventory remains in the XML sitemaps. This follows the community proposal at llmstxt.org and provides a compact discovery layer for agents that choose to use it. It is optional, does not affect Google Search, and is not evidence of future AI citations or traffic. After a release, verify that `/llms.txt` returns plain text, has its `# LOTRO Log Book` heading, and that its links resolve.

## Method and limitations

- Live XML, HTML, redirects and response headers were checked on 25 November 2026. The sitemap inventory used safe XML parsing and counted 365,197 URLs in 52 child sitemaps; the release inventory and sitemap-date checks were also verified after deployment. Search Console's displayed sitemap status, recognized-page count, page-indexing counts and crawl statistics were read from screenshots supplied by the site owner.
- Google URL Inspection ran against the domain property for 427 sampled sitemap URLs in batches of at most ten. All 427 completed with zero failed batches; outcomes are reported by language and sitemap class. Five supplementary legacy-host URLs were inspected separately on 25 November and are reported in the crawl-statistics section, not included in the 427-URL sitemap sample. Inspection results are point-in-time diagnostics and the sitemap sample is not weighted by population.
- Google Search Console uses the domain property `sc-domain:sirhexalot.de`. The reported 28-day window ends 22 November because Search Analytics data has a reporting delay.
- GA4 uses property `562966708`, hostname `llb.sirhexalot.de`. GA4 session counts are not directly interchangeable with GSC clicks.
- PageSpeed figures are Lighthouse lab results, not field data. CrUX had insufficient data for the checked homepage.
- Search Analytics is visibility evidence only; absence from a Search Analytics page/query report does not mean a URL is not indexed.
- No hosting configuration, robots policy, or sitemap submission was changed as part of the audit. A separate explicitly approved release on 25 November published the hash-based sitemap `lastmod` implementation; this report records that resulting live state. The `llms.txt` change in the current working tree has not been deployed.
