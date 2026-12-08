# CSS coverage (08.12.2026)

`web/` holds 40 stylesheets, 1.287 class selectors, 302.8 KB raw. Some of it is
left over from the static era. This measurement names the candidates instead of
deleting on a hunch.

## The tour

`tests/browser_css_abdeckung.js` opens 49 pages and drives the states a plain
page view does not show: a landscape and quest on the map, the epic view, the
open map filter and layer switches, a filter in the finder, rewards, the item
tree, the category tree in crafting, a planned route, a chosen class, instance
tabs, set, vendor, quest-giver, landmark, faction, area and recipe details, the
gallery in both themes, the advisor and the progress page with a synthetic
character.

After every step it collects the classes present in the DOM and compares the
union with the class selectors of the stylesheets.

```bash
python3 tools/lokalserver.py &
NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_css_abdeckung.js --pruefen
NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_css_abdeckung.js --schreiben
```

## Result

| | |
|---|---|
| pages visited | 49 |
| classes in the DOM | 738 |
| class selectors in CSS | 1.287 |
| never seen | 496 (39 %) |
| never seen and mentioned nowhere | **82** |

The last row is the useful one. A class that the tour did not render can still
be used by a state the tour missed; a class that appears in no template, page
script and static page at all is a candidate. The report checks three things
before it calls a name unreferenced:

- the exact token must be absent from `php/templates/**/*.twig`, `web/*.js`
  (generated data files excluded) and `web/*.html`;
- no prefix of the name may occur with a trailing dash (`bl-art-` for
  `bl-art-g`), because such names are built by concatenation;
- the tour must have completed every step; a failed step aborts `--pruefen`
  instead of reporting false findings.

Examples of the 82: `belohnungen.css` (`bl-art-g`, `bl-ergebnis-kopf`,
`bl-meta`), `auftraggeber.css` (`giver-count`, `giver-kopf`, `giver-symbol`),
`katalog.css` (`katalog-filter`, `katalog-wahl`), `style.css`
(`bl-details`, `bl-gegenstaende`, `bedienung`) and the light-mode duplicates in
`theme-light.css`. Several of them are older markup that a component replaced.

## What it cannot see

- **Element selectors.** `body`, `table a` or `[data-ort]` never appear in a
  class list. A stylesheet that only holds such rules would look completely
  unused.
- **States the tour misses.** A missing interaction (an error branch, a
  dialog, a second tab) hides its classes. That is why the tour is explicit
  about its steps and why 39 % is a starting point, not a verdict.
- **Unreachable pages.** `chat.css` belongs to the chat probe with its private
  credentials; `tailwind-pilot.css` is an input file and
  `bausteine-tailwind.css` a build result. All three are excluded by name.

## The ratchet

`tests/css-abdeckung-baseline.json` records the unseen classes per file.
`--pruefen` fails when a class is unseen that the baseline does not know — new
CSS nobody renders, or an interaction the tour lost. Seen classes drop out, so
the set may only shrink. `tests/test_css_abdeckung.py` keeps the baseline
honest: every entry must still exist in its file, the total may not exceed the
recorded 496.

## Deleting a rule

1. Take one file, read the candidates, and confirm with `grep` across
   `php/templates`, `web/*.js` and `web/*.html`. A name built as
   `'prefix-' + value` is not dead.
2. Delete the rule and check the page that owns the file in dark and light.
3. Run the tour with `--schreiben`, commit CSS and baseline together.
4. The release gate still runs; a rule that mattered shows up as a visual
   difference or a broken layout.

The duplicated declarations found on the way belong to the same pass: `.q1`
… `.q5` stand in four files, `.gs-zeile`/`.gs-name` in three, `.mql-row-icon`
in five.

The first removal pass covered `belohnungen.css`, `auftraggeber.css`,
`katalog.css` and `style.css`. It removed rules for 46 unreferenced classes;
the browser tour then found 1,233 class selectors, 449 unseen selectors and
36 candidates without a source reference. The map JavaScript builds `tiefe4`
from `'tiefe'` plus a depth number, so that class stays even though the
reference check does not recognize this pattern.
