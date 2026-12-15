# Readable map-selection addresses

The map application keeps its ordinary language route as the canonical page
(for example `/de/karte/`). A selected map is an application state and uses a
localized readable path such as `/de/karte/cardolan/`; it is not a separate
catalogue page. The router serves a path through the map application only when
its localized slug matches the generated map data (`karten-start-<lang>.js`).
A duplicate slug receives the map ID as a suffix. An unknown map slug is a
real HTTP 404 with `X-Robots-Tag: noindex`, not a successful map overview.
Valid selected-map paths keep the base application route as their canonical.
Legacy `#map-<id>` addresses continue to resolve.

Selection uses `history.pushState`, so it does not reload the page and browser
back/forward replays the selected map. Existing query parameters remain in
place. The normal map list and map data remain the authority; no map variants
are added to catalogues or sitemaps. The app shell's canonical points to the
base application route for valid selections; `noindex` is reserved for unknown
slugs, which answer 404.

Map navigation pushes `llb_virtual_page_view` with `page_path` and
`page_title`. In the published Google Tag Manager container `GTM-TRC8BF95`
(version 3, 30 November 2026), the custom-event trigger
`CE – llb_virtual_page_view` fires `GA4 – Kartenwechsel page_view`. The tag
sends `page_view` to `G-M92ZKWDP9Z`, with `page_location` from `{{Page URL}}`
and `page_title` from the version 2 data-layer variable `DLV – page_title`
(key `page_title`). The container is managed in GTM, outside this repository.

The 30 November 2026 live check selected Cardolan and Breeland from
`/de/karte/`. Each click sent one GA4 `page_view` with the full selected-map
URL and the map name as its title. Google returned HTTP 204 for both hits.
The history-change event was visible in the data layer and did not send a
second `page_view`.

Checks: `tests/test_router.py` covers valid localized routes, unknown slugs,
duplicate names and UTF-8. Browser checks should exercise direct/legacy entry
and history without loading or sending analytics.

The map list, its topic filter and the detail pane are described in
[`kartenfilter.md`](kartenfilter.md).
