"""Mount pages and the list index for the PHP site.

The catalogue already joins the rider sizes into one collectible mount and
names the client icon. This module decides what a mount page prints: the game
icon, the alternative name, the source sentence, the description when the
client has one and the collection sets with their titles. Names and texts are
cleaned by the generator; nothing is translated here.
"""
from __future__ import annotations

import sys
from pathlib import Path

HIER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIER))

import seo  # noqa: E402
import texte_i18n  # noqa: E402

SPRACHEN = ('de', 'en', 'fr')
SEGMENT = {'de': 'reittier', 'en': 'mount', 'fr': 'monture'}


def worte(lang: str) -> dict:
    return texte_i18n.texte(lang, 'mounts')


def _wert(record: dict, key: str, lang: str):
    wert = (record or {}).get(key) or {}
    return wert.get(lang) or wert.get('en') or wert.get('de')


def mount_view(lang: str, entry: dict) -> dict:
    w = worte(lang)
    name = _wert(entry, 'name', lang) or ''
    varianten = []
    for variante in entry.get('variants') or []:
        varianten.append({'name': _wert(variante, 'name', lang),
                          'size': variante.get('size')})
    alternativ = [v['name'] for v in varianten if v['name'] and v['name'] != name]
    beschreibung = _wert(entry, 'description', lang)
    quelle = _wert(entry, 'source', lang)

    sammlungen, gesehen = [], set()
    for sammlung in entry.get('sets') or []:
        sname = _wert(sammlung, 'name', lang) or ''
        if not sname or sname in gesehen:
            continue
        gesehen.add(sname)
        titel = []
        for titel_eintrag in sammlung.get('titles') or []:
            text = _wert(titel_eintrag, 'name', lang) or titel_eintrag.get(lang)
            if text and text not in titel:
                titel.append(text)
        sammlungen.append({'name': sname, 'titles': titel})

    return {
        'kind': 'mount',
        'id': entry['id'],
        'name': name,
        'icon': 'reittier',
        'symbol': entry.get('icon'),
        'variants': varianten,
        'alternative': alternativ,
        'description': beschreibung,
        'source': quelle,
        'store': bool(entry.get('store')),
        'hidden': bool(entry.get('hidden')),
        'collections': sammlungen,
        'seo': {
            'title': seo.title(name, w['seo_kind']),
            'description': seo.desc(
                w['seo_intro'].format(name=name),
                quelle or '',
                w['seo_collection'] if sammlungen else '',
            ),
        },
    }


def mount_index(lang: str, entries: dict) -> dict:
    """One compact row per mount for the filter browser.

    The search text carries the alternative rider size and the collection
    names, so a player who knows only the pony's name or the set finds the
    mount they mean.
    """
    rows = []
    for ident, entry in entries.items():
        name = _wert(entry, 'name', lang) or ''
        if not name:
            continue
        alternativ = [_wert(variante, 'name', lang) for variante in entry.get('variants') or []
                      if _wert(variante, 'name', lang) and _wert(variante, 'name', lang) != name]
        sammlungen = []
        for sammlung in entry.get('sets') or []:
            sname = _wert(sammlung, 'name', lang)
            if sname and sname not in sammlungen:
                sammlungen.append(sname)
        rows.append({
            'id': ident,
            'name': name,
            'alt': alternativ,
            'collections': sammlungen,
            'store': bool(entry.get('store')),
            'hidden': bool(entry.get('hidden')),
            'icon': entry.get('icon'),
            'search': ' '.join([name, *alternativ, *sammlungen]).casefold(),
        })
    rows.sort(key=lambda row: (row['name'].casefold(), row['id']))
    return {
        'schema': 1,
        'lang': lang,
        'counts': {
            'total': len(rows),
            'visible': sum(1 for row in rows if not row['hidden']),
            'store': sum(1 for row in rows if row['store']),
            'collection': sum(1 for row in rows if row['collections']),
        },
        'mounts': rows,
    }
