# Stylesheets per page (08.12.2026)

Every catalogue page used to link the same 21 component files. A vendor list
rendered nothing of `sets.css`, `reiter.css` or `karte.css`, yet downloaded
them. Since 08.12.2026 `Shell::styles()` has two profiles:

| Profile | Pages | Files | gzip |
|---|---|---|---|
| `seite` (default) | detail pages, map app, everything else | 21 | 39.3 KB |
| `liste` | every result browser | 12 | 31.5 KB |

Measured on the local preview: a vendor list went from 132.4 KB raw / 38.7 KB
gzip to 114.5 KB raw / 31.5 KB gzip. Detail pages are unchanged.

## What a list does without

`flaeche.css` (surfaces), `fakten.css` (facts grid), `hinweis.css` (note rows),
`knopf.css` (buttons), `karte.css` (map image), `ort.css` (place block and
picker), `reiter.css` (tabs), `aufgabenfinder.css` (finder form) and
`instanzen.css`. A list page is fully server-rendered: its rows come from the
templates, its filters from `filter-ui.js` (which only builds `filter-*`
classes), its table heads from `treffer-tabelle.js` (`llb-tabelle`,
`llb-zahl`, `llb-sort-pfeil` — all in `tabelle.css`). Nothing on it can create
a surface, a note, a tab bar or a map, so those files stayed off.

Detail pages keep the full set: which of them a detail page needs depends on
the record (an item with a vendor place carries a map, one without does not),
and an entity page also receives its relation lists from JavaScript. Cutting
there would be a per-record guess.

## Two shells, one foundation

The catalogue layout prints `styles`; the app layout (`app/layout.twig`) links
its own four files and the page's `stile` block. The foundation now stands in
`gemeinsam.css`: box model, body margin, **and the page background and text
colour**. Until 08.12.2026 the background came from `gegenstaende.css`, which
only catalogue pages load — the local Tailwind pilot therefore had a dark
canvas (browser default) in dark mode and a white one in light mode. The
duplicate rules in `gegenstaende.css` are gone.

Two latent defects surfaced on the way:

- `/de/klassen/` used `.llb-flaeche` for its class guide but linked neither
  `flaeche.css` nor `katalog.css`; the guide was unstyled until a class was
  chosen. `flaeche.css` is linked now.
- `/de/belohnungen/` carried `class="belohnungen"`, whose last rules lived in
  the map app's `style.css`; both were dead. The class and the rules are gone.

## The check

`python3 tools/pruefe_css_seiten.py` renders the app pages, every list address
and a few detail addresses per entity kind of a running preview and reports a
class that the page uses and that is defined in a stylesheet the page does not
link. A class that no stylesheet defines is fine — that is a JavaScript hook.

```bash
python3 tools/lokalserver.py &                       # 127.0.0.1:8817
python3 tools/pruefe_css_seiten.py
python3 tools/pruefe_css_seiten.py --sprache fr
```

It checks class names, not selectors: a file whose rules match only elements
(`body`, `table`) would not be missed by the tool but could still matter. That
is why the foundation moved into `gemeinsam.css` instead of being assumed.

`tests/test_css_seiten.py` pins the two profiles, the nine files the list
profile drops, that every list class asks for its profile, that detail pages
keep the default set, and the checker's own verdict against a throwaway server
(one page with a class from an unlinked file must fail, one without must pass).

## Adding a page

- A new result browser calls `context(…, 'liste')` (or `styles('liste')` when
  its context only ever renders a list).
- A new detail page uses the default and links what its blocks need.
- Run the checker after adding a page; a finding names the file and the class.