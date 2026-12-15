"""Zones that are not landscapes because every visible quest there is an event.

A zone can be evidenced by the client (for example ``zone:Festival Grounds`` via
``quest_category:114``) and still not be a landscape: its grounds host festival
quests, all of them ``topic=event``. Such a zone stays in the region for
finding, but it gets no landscape or area tile and no area entry in lists.
"""
from __future__ import annotations


def _sichtbar(entry):
    if entry.get('hidden'):
        return False
    try:
        from platzhalter import ist_platzhalter
    except ImportError:
        from tools.platzhalter import ist_platzhalter
    return not ist_platzhalter(entry.get('name') or '')


def aus_katalog(catalogue, sprache='en'):
    """Event-only zone keys of the neutral catalogue, e.g. ``zone:Festival Grounds``."""
    entries = (catalogue.get('quests') or {}).get(sprache) or []
    by_zone = {}
    for entry in entries:
        if not _sichtbar(entry):
            continue
        topic = entry.get('topic')
        for zone in entry.get('zones') or []:
            by_zone.setdefault(zone, set()).add(topic)
    return {zone for zone, topics in by_zone.items() if topics == {'event'}}


def aus_zeilen(rows):
    """Event-only localized zone labels (``zon``) of visible web quest rows."""
    if isinstance(rows, dict):
        rows = rows.values()
    by_zone = {}
    for row in rows:
        topic = row.get('topic')
        for zone in row.get('zon') or []:
            if zone:
                by_zone.setdefault(zone, set()).add(topic)
    return {zone for zone, topics in by_zone.items() if topics == {'event'}}
