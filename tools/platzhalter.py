"""Developer placeholders in game names, hidden instead of shown.

The client export keeps the developers' own markers in names: a landmark called
"TBD - Switchstate Evil A", a faction called "TBD High Elves", a barter list
called "DNT - Ikorban Heavy Armour". Such an entry is no content. It gets no
page, no list row and no link, and nothing is translated or replaced: the entry
is hidden exactly as the catalogue hides its `hidden_reason: placeholder` quests
and deeds.

A marker only counts as a word of its own, so ordinary game texts survive:
"Training Dummy" and "Test of Will" are real names. The entries that really are
placeholders carry TBD or DNT, which is why "Test" and "Dummy" alone are no
markers here.

The generators that turn names into pages ask this module, so one rule decides
in every family:

    from platzhalter import ist_platzhalter
    if ist_platzhalter(eintrag.get('name')):
        continue

`name` may be a string or the `{de, en, fr}` mapping; a placeholder in any
language hides the entry in all of them, because one page serves all three.
"""
from __future__ import annotations

import re

# TBD/DNT are the client's own markers; the rest are the spellings that appear
# in exports and in the project's data. `XXX` is always a marker, never a word.
MARKE = re.compile(
    r'(?i)(?<![\w])(?:TBD|DNT|PLACEHOLDER|TODO|XXX+)(?![\w])'
    r'|HIDING\s+CONTENT|DO\s+NOT\s+USE')


def _werte(namen):
    if isinstance(namen, dict):
        return namen.values()
    if isinstance(namen, (list, tuple, set)):
        return namen
    return (namen,)


def ist_platzhalter(namen) -> bool:
    """True when a name carries a developer marker in any language."""
    return any(MARKE.search(str(name))
               for name in _werte(namen) if name is not None)
