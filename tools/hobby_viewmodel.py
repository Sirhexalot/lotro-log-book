"""Hobby pages and the list index for the PHP site.

The data comes from `daten/hobbys.json` (`tools/build_hobbys.py`): the two
hobbies with their titles and the item find areas. This module decides what a
page prints; it translates nothing.
"""
from __future__ import annotations

import sys
from pathlib import Path

HIER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIER))

import seo  # noqa: E402
import texte_i18n  # noqa: E402

SPRACHEN = ('de', 'en', 'fr')
SEGMENT = {'de': 'hobby', 'en': 'hobby', 'fr': 'passe-temps'}


def worte(lang: str) -> dict:
    return texte_i18n.texte(lang, 'hobbys')


def _wert(record: dict, key: str, lang: str):
    wert = (record or {}).get(key) or {}
    return wert.get(lang) or wert.get('en') or wert.get('de')


def _fenster(zeile: dict, lang: str) -> str:
    if zeile.get('min') is None or zeile.get('max') is None:
        return ''
    return '%s %s–%s' % (texte_i18n.texte(lang, 'word').get('proficiency', ''),
                         zeile['min'], zeile['max'])


def hobby_view(lang: str, ident: str, entry: dict, quellen: dict) -> dict:
    w = worte(lang)
    name = _wert(entry, 'name', lang) or ''
    beschreibung = _wert(entry, 'description', lang)
    titel = []
    for titel_eintrag in entry.get('titles') or []:
        text = _wert(titel_eintrag, 'name', lang)
        if text:
            titel.append({'name': text, 'proficiency': titel_eintrag.get('proficiency')})

    gebiete = [{'text': _wert(region, 'names', lang), 'url': region.get('url') or '',
                'items': region.get('items') or 0}
               for region in entry.get('regions') or []]
    # One pass builds the server list and the browser filter rows from the same
    # data, so a filtered list says exactly what the page says without JS.
    # The facet reads the same keys the rows carry: the map id where the area
    # resolved to one, its English name otherwise. Taken from the rows, not
    # from the area list, so no option starts without a count.
    labels_region = {}
    for item_id in entry.get('items') or []:
        for zeile in (quellen.get(item_id) or {}).get('regions') or []:
            if zeile.get('hobby') != entry.get('key'):
                continue
            namen = zeile.get('gebiet') or {}
            schluessel = zeile.get('karte') or ('text:' + (namen.get('en') or ''))
            if schluessel not in labels_region:
                labels_region[schluessel] = (namen.get(lang) or namen.get('en')
                                             or namen.get('de') or '')

    gegenstaende, filter_zeilen = [], []
    for item_id in entry.get('items') or []:
        quelle = quellen.get(item_id) or {}
        item_name = _wert(quelle, 'name', lang)
        if not item_name:
            continue
        zeilen = [zeile for zeile in quelle.get('regions') or []
                  if zeile.get('hobby') == entry.get('key')]
        teile, schluessel, gebietsnamen = [], [], []
        for zeile in zeilen:
            namen = zeile.get('gebiet') or {}
            key = zeile.get('karte') or ('text:' + (namen.get('en') or ''))
            if key not in schluessel:
                schluessel.append(key)
            if namen.get(lang) and namen.get(lang) not in gebietsnamen:
                gebietsnamen.append(namen.get(lang))
        for zeile in zeilen[:3]:
            stueck = _wert(zeile, 'gebiet', lang) or ''
            fenster = _fenster(zeile, lang)
            if stueck and fenster:
                stueck = '%s (%s)' % (stueck, fenster)
            teile.append(stueck)
        meta = ' · '.join(teil for teil in teile if teil)
        url = '/%s/%s/%s/' % (lang, 'gegenstand' if lang == 'de'
                              else 'item' if lang == 'en' else 'objet', item_id)
        gegenstaende.append({'name': item_name, 'url': url, 'meta': meta})
        filter_zeilen.append({'n': item_name, 'u': url, 'm': meta,
                              'r': schluessel, 'g': gebietsnamen})
    gegenstaende.sort(key=lambda row: row['name'].lower())
    t = texte_i18n.texte(lang, 'hobbys')
    filter_daten = {'id': ident, 'total': len(filter_zeilen), 'rows': filter_zeilen,
                    'labels': {'region': labels_region, 'search': t.get('search', ''),
                               'count': t.get('count', '%s'), 'empty': t.get('empty', ''),
                               'invalidRange': t.get('invalidRange', ''),
                               'group': t.get('region', '')}}
    return {
        'filter': filter_daten,
        'kind': 'hobby',
        'id': entry['id'],
        'name': name,
        'icon': 'hobby',
        'symbol': entry.get('icon'),
        'description': beschreibung,
        'min_level': entry.get('min_level'),
        'titles': titel,
        'regions': gebiete,
        'items': gegenstaende,
        'item_count': len(gegenstaende),
        'seo': {
            'title': seo.title(name, w['seo_kind']),
            'description': seo.desc(w['seo_intro'].format(name=name),
                                    beschreibung or ''),
        },
    }


def hobby_index(lang: str, hobbys: dict, quellen: dict) -> dict:
    w = worte(lang)
    zeilen = []
    for ident, entry in sorted(hobbys.items()):
        seite = hobby_view(lang, ident, entry, quellen)
        zeilen.append({'id': ident, 'name': seite['name'],
                       'description': seite['description'] or '',
                       'regions': len(seite['regions']),
                       'items': seite['item_count'],
                       'url': '/%s/%s/%s/' % (lang, SEGMENT[lang], ident)})
    return {'schema': 1, 'kind': 'hobby-index', 'count': len(zeilen),
            'title': w['title'], 'intro': w['intro'], 'hobbys': zeilen}
