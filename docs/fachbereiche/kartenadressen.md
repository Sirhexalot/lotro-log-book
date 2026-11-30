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

For analytics, map navigation pushes one `llb_virtual_page_view` data-layer
event carrying `page_path` and `page_title`. This repository does not contain
the GTM container configuration, so it cannot establish whether a GTM History
Change trigger already emits GA4 page views or whether this event is mapped to
GA4. Do not map the event or enable history-based page views until the
container configuration has been checked: either can otherwise create
duplicates. No synthetic analytics event is sent by the local tests.

Checks: `tests/test_router.py` covers valid localized routes, unknown slugs,
duplicate names. Browser checks should exercise direct/legacy entry
and history without loading or sending analytics.
