"""Access requirements of a barter list, as the client states them.

A barter profile (class 1943) carries `DefaultPermissionBlobStruct` next to its
offers: the faction with its reputation tier, a minimum character level and
world-event conditions. `exporters/export_barter.py` reads them into
`barter-raw.json` as `requires`, the neutral catalogue keeps them on the
profile, and this module turns them into the names and labels a page shows.

Only evidenced values pass: a faction the catalogue does not know, a tier
without a label or a world event whose only text is a developer note is left
out instead of guessed. The tier labels are the client's own standing names
(`daten/fraktionen.json`, "Verbündeter", "Ally", "Allié").
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRAKTIONEN = ROOT / 'daten/fraktionen.json'
LANGUAGES = ('de', 'en', 'fr')

_FRAKTIONEN = None


def fraktionen(pfad: Path | None = None) -> dict:
    """The faction rows with their names and tier labels, read once per run."""
    global _FRAKTIONEN
    if pfad is not None:
        datei = Path(pfad)
    else:
        datei = FRAKTIONEN
    if _FRAKTIONEN is None or (pfad is not None):
        rows = {}
        if datei.is_file():
            rows = json.loads(datei.read_text(encoding='utf-8')).get('fraktionen') or {}
        if pfad is None:
            _FRAKTIONEN = rows
        return rows
    return _FRAKTIONEN


def _texts(row: dict, keys=('de', 'en', 'fr')) -> dict:
    return {lang: row.get(lang) or row.get('en') or row.get('de') or '' for lang in keys}


def bedingungen(requires: dict | None, fraktionen_rows: dict) -> dict:
    """A profile's requirements in all three languages, evidence only.

    Returns ``{}`` when nothing is stated or nothing resolves; the page then
    shows no requirements block at all rather than an empty or guessed line.
    """
    requires = requires or {}
    result = {}
    faction = requires.get('faction') or {}
    ident = faction.get('id')
    if ident:
        entry = fraktionen_rows.get(ident) or {}
        name = _texts(entry.get('name') or {})
        # A requirement that comes back already resolved (the site data is
        # resolved once when it is written) keeps its own names. This makes the
        # function safe to run twice, so a generator and a view model may both
        # resolve without losing the client's sentences.
        if not any(name.values()):
            name = _texts(faction.get('name') or {})
        if any(name.values()):
            row = {'id': ident, 'name': name}
            tier = faction.get('tier')
            if tier is not None:
                row['tier'] = int(tier)
                label = (entry.get('tiers') or {}).get(str(tier)) or {}
                if not label:
                    label = faction.get('tier_label') or {}
                if label:
                    row['tier_label'] = _texts(label)
            result['faction'] = row
    level = requires.get('min_level')
    if level:
        result['min_level'] = int(level)
    events, seen = [], set()
    for condition in requires.get('events') or []:
        # Raw shape: the sentence sits under `text`. Resolved shape: the
        # sentence is already the language map. Both must survive.
        if isinstance(condition, dict) and any(condition.get(lang) for lang in LANGUAGES):
            text = _texts(condition)
        else:
            text = _texts(condition.get('text') or {})
        # The client's own sentence, never the world-event record: its
        # description is a developer note ("DNT - ...").
        if not any(text.values()):
            continue
        key = tuple(text[lang] for lang in LANGUAGES)
        if key in seen:
            continue
        seen.add(key)
        events.append(text)
    if events:
        result['events'] = events
    return result


def fuer_seite(requires: dict | None, lang: str, fraktionen_rows: dict | None = None) -> dict:
    """The requirements of one profile in one language, ready for the template.

    ``faction`` carries the faction page path, ``events`` the client's sentences
    in this language. Empty when nothing is stated.
    """
    from build_katalogseiten import route

    rows = fraktionen_rows if fraktionen_rows is not None else fraktionen()
    roh = bedingungen(requires, rows)
    result = {}
    faction = roh.get('faction')
    if faction:
        result['faction'] = {
            'name': faction['name'].get(lang) or faction['name'].get('en') or '',
            'tier': faction.get('tier'),
            'tier_label': (faction.get('tier_label') or {}).get(lang) or '',
            'url': route(lang, 'f', faction['id']),
        }
    if roh.get('min_level'):
        result['min_level'] = roh['min_level']
    events = [(row.get(lang) or row.get('en') or row.get('de') or '')
              for row in roh.get('events') or []]
    events = [row for row in events if row]
    if events:
        result['events'] = events
    return result
