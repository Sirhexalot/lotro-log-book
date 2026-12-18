"""Crafting resources (Vorkommen) as list and detail pages.

A resource is a node kind from the client's resource table ("Eichenzweige",
"Silbererz"). The points live in `web/vorkommen/<map>.js`, one file per map;
the area counts come from `web/vorkommen-<language>.js`. The detail page only
references the map and the type index, the browser loads the points and draws
them on a canvas over the large game or terrain picture.

Writes `vorkommen-index-<language>.js` and the `page-vorkommen` shards through
`tools/build_php_data.py`.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

try:
    from .sortierung import schluessel
except ImportError:
    from sortierung import schluessel
try:
    from adler_abdeckung import gebiet_fuer_karte
except ImportError:
    from tools.adler_abdeckung import gebiet_fuer_karte

from build_katalogseiten import route

BERUF_LABEL = {
    'PROSPECTOR': {'de': 'Schürfer', 'en': 'Prospector', 'fr': 'Prospecteur'},
    'FORESTER': {'de': 'Förster', 'en': 'Forester', 'fr': 'Forestier'},
    'SCHOLAR': {'de': 'Gelehrter', 'en': 'Scholar', 'fr': 'Érudit'},
    'COOK': {'de': 'Koch', 'en': 'Cook', 'fr': 'Cuisinier'},
}
TIER_LABEL = {'de': 'Stufe', 'en': 'Tier', 'fr': 'Palier'}


def stufen_namen(web: Path, lang: str) -> dict[str, str]:
    """Tier number -> the game's own tier name, from the recipe rows.

    The crafting page shows Lehrling, Geselle … for the same numbers; the
    resource pages must use exactly that wording instead of inventing one.
    """
    pfad = web / ('rezepte-%s.js' % lang)
    if not pfad.is_file():
        return {}
    try:
        rows = lies(pfad, 'window.MQL_REZEPTE').get('r') or []
    except (ValueError, json.JSONDecodeError):
        return {}
    namen = {}
    for row in rows:
        if len(row) > 11:
            nummer, name = str(row[11]), str(row[4] or '')
            if name and nummer not in namen:
                namen[nummer] = name
    return namen


def lies(pfad: Path, variable: str):
    text = pfad.read_text(encoding='utf-8')
    return json.loads(text[text.index(variable) + len(variable):]
                      .split('=', 1)[1].strip().rstrip(';'))


def punkte(pfad: Path) -> list:
    text = pfad.read_text(encoding='utf-8')
    return json.loads(text[text.index('['):text.rindex(';')])


def _label(value: dict | None, lang: str) -> str:
    return ((value or {}).get(lang) or (value or {}).get('en')
            or (value or {}).get('de') or '')


def baue(daten: dict, lang: str, maps: dict, web: Path,
         gelaende_version: str, app_url) -> tuple[dict, dict]:
    """Return (index rows, detail pages) for one language."""
    stufen = stufen_namen(web, lang)
    k = daten.get('k') or []
    g = daten.get('g') or []
    m = daten.get('m') or []
    gebiete = {str(row[0]): row for row in g}

    # type index -> map -> unique positions
    karten = {str(row.get('idx')): row for row in maps.values()
              if row.get('bild') and row.get('north') is not None}
    pro_typ = defaultdict(lambda: defaultdict(dict))
    for map_id in sorted(karten):
        datei = web / 'vorkommen' / ('%s.js' % map_id)
        if not datei.is_file():
            continue
        for lat, lon, typen in punkte(datei):
            for nummer in typen:
                pro_typ[int(nummer)][map_id][(lat, lon)] = True

    # type index -> area rows and spot count
    pro_gebiet = defaultdict(list)
    for zone, zaehlungen in m:
        for nummer, anzahl in zaehlungen:
            pro_gebiet[int(nummer)].append((str(zone), int(anzahl)))
    anzahl_gebiet = defaultdict(list)
    for zone, _zaehlungen in m:
        eintrag = gebiete.get(str(zone))
        if eintrag:
            anzahl_gebiet[str(zone)] = eintrag

    index = []
    seiten = {}
    for nummer, row in enumerate(k):
        if len(row) < 4:
            continue
        ident, name, beruf, tier = (list(row) + ['', '', '', ''])[:4]
        name = (name or '').strip()
        if not name:
            continue
        typen = pro_typ.get(nummer) or {}
        if not typen:
            # 22 kinds have no recorded placement; the list stays on what a
            # player can find, without an invented point.
            continue
        spots = max(sum(anzahl for _zone, anzahl in pro_gebiet.get(nummer) or []),
                    sum(len(stellen) for stellen in typen.values()))
        beruf_label = (BERUF_LABEL.get(beruf) or {}).get(lang) or beruf
        tier_nummer = int(tier or 0)
        tier_label = stufen.get(str(tier_nummer)) or '%s %s' % (TIER_LABEL[lang], tier_nummer)
        map_rows = []
        for map_id in typen:
            eintrag = karten.get(map_id) or {}
            map_name = str(eintrag.get('name') or '')
            bild = str(eintrag.get('bild') or '')
            spiel = '/karten/%s/%s' % (lang, Path(bild).with_suffix('.webp').name)
            gelaende = ('/gelaende/%s/gross/%s.webp' % (gelaende_version, map_id)
                        if gelaende_version else '')
            region = str(eintrag.get('region') or '')
            adler_row = gebiet_fuer_karte(map_id)
            map_rows.append({
                'id': map_id,
                'adler_key': (adler_row or {}).get('area') or '',
                'name': map_name or map_id,
                'region': region,
                'count': len(typen[map_id]),
                'typ': nummer,
                'art_id': str(ident),
                'spiel': spiel,
                'gelaende': gelaende,
                'frame': [eintrag.get('north'), eintrag.get('west'),
                          eintrag.get('south'), eintrag.get('east')],
                'map_url': app_url(lang, 'karte', vorkarte=map_id, vorkommen=str(ident)),
            })
        map_rows.sort(key=lambda item: (schluessel(item['region']), schluessel(item['name'])))
        area_rows = []
        for zone, anzahl in pro_gebiet.get(nummer) or []:
            g = anzahl_gebiet.get(zone) or gebiete.get(zone)
            if not g:
                continue
            map_id = str(g[2]) if len(g) > 2 else ''
            area_rows.append({
                'id': zone,
                'name': str(g[1] or ''),
                'count': anzahl,
                'map': map_id,
                'map_name': next((item['name'] for item in map_rows if item['id'] == map_id), ''),
                'map_url': next((item['map_url'] for item in map_rows if item['id'] == map_id), ''),
            })
        area_rows.sort(key=lambda item: (schluessel(item['name']), item['id']))
        for item in map_rows:
            item['areas'] = [area['name'] for area in area_rows
                             if area['map'] == item['id'] and area['name']]
        area_names = []
        for item in area_rows:
            if item['name'] and item['name'] not in area_names:
                area_names.append(item['name'])
        row_index = {
            'id': '%08X' % (int(ident) & 0xffffffff),
            'name': name,
            'profession': beruf,
            'profession_label': beruf_label,
            'tier': tier_nummer,
            'tier_label': tier_label,
            'spots': spots,
            'maps': len(map_rows),
            'areas': area_names,
            'search': ' '.join([name, beruf_label, tier_label] + area_names
                               + [item['name'] for item in map_rows]).casefold(),
            'url': route(lang, 'vorkommen', '%08X' % (int(ident) & 0xffffffff)),
        }
        index.append(row_index)
        seiten[row_index['id']] = {
            'id': row_index['id'],
            'name': name,
            'profession': beruf,
            'profession_label': beruf_label,
            'tier': row_index['tier'],
            'tier_label': tier_label,
            'spots': spots,
            'maps': map_rows,
            'areas': area_rows,
            'seo': {'title': '%s – %s' % (name, 'Vorkommen' if lang == 'de'
                                            else 'Resources' if lang == 'en' else 'Ressources'),
                    'description': '%s: %s Vorkommen auf %s Karten in %s Gebieten.'
                                   % (name, spots, len(map_rows), len(area_names))},
        }
    index.sort(key=lambda row: (schluessel(row['name']), row['id']))
    return {'schema': 1, 'lang': lang, 'vorkommen': index,
            'labels': {'profession': {key: _label(value, lang)
                                      for key, value in BERUF_LABEL.items()},
                       'tier': {str(number): stufen.get(str(number)) or str(number)
                                for number in range(1, 17)}}}, seiten
