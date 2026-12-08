# Tailwind: decision paper (08.12.2026)

Question: should the catalogue front end move from hand-written component CSS
to Tailwind? The pilot at `/de/bausteine/tailwind/` answers half of it — it
shows that Tailwind *works* on our tokens — and this paper answers the rest:
what it would cost here.

## What the pilot showed

Seven blocks (surfaces, facts, buttons, tiles, table, chips, form) in about
90 lines of Twig with utility classes. The compiled stylesheet is 5.5 KB
minified, 1.6 KB gzip.

Three technical findings, all handled in the pilot and written up in
[`bausteine.md`](bausteine.md):

1. **Preflight is impossible.** `@import "tailwindcss"` resets the shell, so
   only `theme` and `utilities` are imported and the foundation stays in
   `gemeinsam.css`. That means two systems side by side, not a replacement.
2. **Token names collide.** `@theme { --text-titel: var(--text-titel) }`
   redefines the site token with itself and collapses to 16 px. The type sizes
   must be `@utility` rules that only read the token.
3. **The theme comes for free.** Every utility resolves to a CSS variable that
   flips with `data-theme`, so dark/light needs no second rule set. This is the
   strongest argument *for* utilities on this site.

## What the site actually loads

Measured on the local preview, gzip level 9, per page:

| Page | CSS files | raw | gzip |
|---|---|---|---|
| `/de/haendler/` (vendor list) | 21 | 132.4 KB | 38.7 KB |
| `/de/aufgabe/<id>/` (quest page) | 22 | 133.7 KB | 39.3 KB |
| `/de/bausteine/` (gallery) | 17 | 97.6 KB | 29.2 KB |
| `/de/bausteine/tailwind/` (pilot) | 6 | 62.2 KB | 16.9 KB |

`web/*.css` holds 40 files, 302.8 KB raw. The pilot page still loads the
shell CSS (`gemeinsam.css` alone is 11.4 KB gzip), so the pilot's own
contribution is the 1.6 KB above.

`Shell::styles()` links the same 21 component files on **every** application
page. A vendor list cannot use `sets.css`, `setkarte.css`, `instanzen.css`,
`vorkommen.css`, `aufgabenfinder.css`, `karte.css` or `reiter.css` — together
about 7 KB gzip. That is the size of the real lever, and it does not need
Tailwind.

## What a migration would touch

| Item | Count |
|---|---|
| `class="…"` attributes in `php/templates` | 1,496 in 72 files |
| Shared component partials | 12 |
| `class="…"` built in `web/*.js` | 47 |
| `classList.add/toggle` calls | 86 |
| class mentions in `web/app.js` (map app) | 233 |

The browser tests and `tests/test_entitaeten_vertrag.py` address the pages
through the component classes (`.llb-flaeche`, `.mql-row-icon`, …). A utility
migration rewrites markup, JS output and the tests that pin it, for no byte
saving: the utilities are generated from the same declarations the component
classes already carry.

Two further frictions:

- **Breakpoints.** Tailwind's defaults (640/768/1024/1280/1536) are not our
  scale (700/900/1000/1200/1400). They must be overridden in `@theme`, and
  `tests/test_breakpoints.py` would have to read the generated file as well.
- **Build step.** The pilot compiles with npm into `~/.cache/llb-tailwind` and
  writes an ignored file, which is fine for a local page. A real release would
  either check the compiled CSS in (review noise in every diff) or make Node
  part of the release pipeline — against the project rule that no npm build is
  required.

## Recommendation

**Do not migrate.** Keep the tokens and the component CSS.

Reasons, in order of weight:

1. The measured weight is not in the framework. Tailwind would replace one set
   of declarations with another of the same size; the 38.7 KB gzip comes from
   loading 21 files everywhere.
2. The spacing and type scale are already enforced — `tests/test_abstaende.py`
   holds the off-scale count at zero, `tests/test_typography.py` allows only
   token values. Utilities would add a second, unchecked vocabulary.
3. Dark/light already works through the same CSS variables; the pilot proved
   the tokens are well shaped, not that the framework is needed.
4. A migration touches 1,496 class lists, the JS-built markup and the tests
   that guarantee the shared building blocks, without a measurable gain.

## What to do instead

1. **Per-page CSS.** Split `Shell::styles()` into a base set (shell, surfaces,
   facts, tiles, buttons, notes, tables, filter UI, theme) plus the files a
   page actually renders. Target: a vendor list at about 31 KB gzip, a quest
   page at about 34 KB. Gate: a test that each page's `<link>` set covers every
   `llb-*` class in its template — the reverse of a missing-stylesheet bug.
2. **Coverage before deletion.** Measure used rules per file; the 40 files
   carry leftovers from the static era. Delete only what coverage proves.
3. **Keep the pilot.** It stays the second gallery page, local only, as the
   reference for how the tokens look in utilities if a new large feature ever
   wants them.

## Implemented (08.12.2026)

The first step of the recommendation is done: `Shell::styles()` has a `liste`
profile, and every result browser uses it. A vendor list now loads 12 files,
31.5 KB gzip instead of 38.7 KB; detail pages keep the full set. The check that
guards it, the foundation move and two latent defects it surfaced are in
[`seiten-css.md`](seiten-css.md). Rule coverage is still open.

## If the decision changes

Use Tailwind for **new** features only, never as a rewrite: the pilot's input
file, the `@utility` type sizes and the no-preflight rule stay as they are, the
page loads `gemeinsam.css` plus the compiled pilot file, and every new utility
class list is reviewed like component markup. The existing components are not
touched, so the tests keep their meaning.

## Checks

- `python3 tools/bausteine_tailwind.py` — rebuild the pilot CSS.
- `tests/test_bausteine.py` — the pilot route, the no-preflight import, the
  `@utility` sizes, the generated file's gitignore entry.
- `node tests/browser_bausteine.js` — both galleries, the pilot included.
- The byte figures above: re-measure with a one-off script if a page's CSS set
  changes; they are a snapshot of 08.12.2026.