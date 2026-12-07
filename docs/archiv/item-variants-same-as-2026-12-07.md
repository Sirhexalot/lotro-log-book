# Item variants: `same_as` comparison

Investigation on 2026-12-07 for concept component 5. The item detail page
continues to use the existing localized-name variant picker in
`tools/php_viewmodel.py`.

The comparison used `daten/items.json` as the website's page catalogue and
`~/.cache/llb-catalogue/item-edges.json` as the candidate relation. A legacy
group is the set of page IDs with the same cleaned, language-specific item
name; a `same_as` group is the representative and its outgoing edge members,
restricted to page IDs. Group comparison uses member pairs, so a group split
or merge is visible rather than being hidden by a representative choice.

| Language | Name groups | Name-group members | `same_as` groups with 2+ pages | `same_as` page members | Legacy pairs absent from `same_as` |
| --- | ---: | ---: | ---: | ---: | ---: |
| German | 6,330 | 34,687 | 5,577 | 33,003 | 3,269 |
| English | 5,905 | 33,740 | 5,577 | 33,003 | 1,752 |
| French | 6,236 | 34,557 | 5,577 | 33,003 | 3,212 |

After changing the catalogue key to `(first non-empty DE, EN, FR name,
category, slot)`, the same comparison reports 1,375 German, 663 English and
2,066 French legacy pairs still absent from `same_as` (the previous shortfalls
were 3,269, 1,752 and 3,212). Coverage improves, but is still below the current
name-based calculation in every language. The website therefore remains on its
existing calculation; switching would omit existing variant candidates. This
is a relation-coverage comparison, not a claim that names or item values
establish equivalence.

The source contains 12,396 `same_as` groups and 60,364 directed edges; including
the representatives, the groups contain 72,760 IDs. Its largest group has 218
members (representative `70010D4C`). None of those 218 IDs has an item detail
page in `daten/items.json`, so this largest group contributes no links or
variant block on the website. More generally, source-wide counts are not page
counts: members without an item detail page cannot be linked. The detail
template's existing variant block is unchanged.
