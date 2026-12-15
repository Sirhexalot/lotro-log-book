"""Housing overview for the PHP site.

The common data file `daten/housing.json` carries all three languages; this
module resolves one language for `phpdata/<lang>/housing-index.json`. Only
evidenced values are emitted; missing fields stay absent.
"""
from __future__ import annotations

import sys
from pathlib import Path

HIER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIER))
import texte_i18n  # noqa: E402

SPRACHEN = ('de', 'en', 'fr')


def _wert(wert, lang: str) -> str:
    if not isinstance(wert, dict):
        return ''
    return str(wert.get(lang) or wert.get('en') or wert.get('de') or '').strip()


def housing_index(lang: str, source: dict) -> dict:
    w = texte_i18n.texte(lang, 'housing')
    rows = []
    for sid, stelle in (source.get('homesteads') or {}).items():
        name = _wert(stelle.get('name'), lang)
        if not name:
            continue
        haeuser = []
        for haus in stelle.get('houses') or []:
            adresse = _wert(haus.get('address'), lang)
            if not adresse:
                continue
            eintrag = {
                'id': haus.get('id') or '',
                'address': adresse,
                'type': _wert(haus.get('type'), lang),
                'description': _wert(haus.get('description'), lang),
                'characteristics': [text for text in
                                    (_wert(merkmal, lang)
                                     for merkmal in haus.get('characteristics') or [])
                                    if text],
                'premium': bool(haus.get('premium')),
                'kinship': bool(haus.get('kinship')),
            }
            haeuser.append(eintrag)
        schwelle = stelle.get('occupancy_threshold')
        schwelle_text = ''
        if isinstance(schwelle, (int, float)) and not isinstance(schwelle, bool):
            schwelle_text = '%d %%' % round(schwelle * 100)
        rows.append({
            'id': sid,
            'name': name,
            'house_plots': stelle.get('house_plots'),
            'initial_instances': stelle.get('initial_instances'),
            'rollout_step': stelle.get('rollout_step'),
            'occupancy_threshold': stelle.get('occupancy_threshold'),
            'occupancy_text': schwelle_text,
            'houses': haeuser,
            'house_count': len(haeuser),
        })
    return {
        'schema': 1,
        'lang': lang,
        'title': w.get('title') or '',
        'intro': w.get('intro') or '',
        'rows': rows,
        'counts': {'homesteads': len(rows),
                   'houses': sum(row['house_count'] for row in rows)},
    }
