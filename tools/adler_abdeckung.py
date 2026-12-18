#!/usr/bin/env python3
"""Which level-2 areas of the catalogue does the Adler viewer cover?

The Adler viewer (`../lotro-log-book-eagle`) exports its selectable areas in
`assets/stream/gebiete-neu.json` (read-only). This tool compares that list
with the visible region → zone → area tree of the website
(`web/areatree-<lang>.js`) and writes the browser-ready coverage list:

    web/adler-gebiete.json
    web/adler-gebiete.js

Only complete, non-event, uniquely matched level-2 areas enter the list, and a
map ID is only resolved when it points to exactly one such area:

* complete: labels in DE/EN/FR, map ID, frame, block window and cache region;
* non-event: Festival Grounds and the areas the areatree excludes as event;
* uniquely covered: the same key in all three areatree files as a level-2 node
  with the same parent zone, the same label (whitespace-normalised) and the
  same client IDs;
* map IDs: a level-2 areatree node with an exact map link wins (so the game
  map for Bree is Bree, not one of the other Bree-land areas sharing its map
  ID); without such a node an Adler map ID counts only when one covered area
  owns it. Shared overview maps and event maps stay unresolved.

    python3 tools/adler_abdeckung.py               Dateien schreiben + Bericht
    python3 tools/adler_abdeckung.py --pruefen     nur prüfen (Exit 1 bei Drift)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'
QUELLE = ROOT.parent / 'lotro-log-book-eagle' / 'assets' / 'stream' / 'gebiete-neu.json'
ZIEL_JSON = WEB / 'adler-gebiete.json'
ZIEL_JS = WEB / 'adler-gebiete.js'
LANGS = ('de', 'en', 'fr')


def _norm(text) -> str:
    return re.sub(r'\s+', ' ', str(text or '').replace('\xa0', ' ')).strip()


def _js_obj(path: Path, variable: str) -> dict:
    text = path.read_text(encoding='utf-8')
    mark = 'window.' + variable
    start = text.index(mark)
    body = text[start:].split('=', 1)[1].strip().rstrip(';')
    return json.loads(body)


def _areatree(web: Path, lang: str) -> dict:
    return _js_obj(web / ('areatree-%s.js' % lang), 'MQL_AREATREE')


def _complete(area: dict) -> bool:
    labels = area.get('labels') or {}
    if not all(str(labels.get(lang) or '').strip() for lang in LANGS):
        return False
    if not area.get('map_id'):
        return False
    if not area.get('cache_region'):
        return False
    frame = area.get('frame') or {}
    try:
        if not (float(frame['east']) > float(frame['west'])
                and float(frame['north']) > float(frame['south'])):
            return False
    except (KeyError, TypeError, ValueError):
        return False
    window = area.get('block_window') or {}
    try:
        if not (int(window['bx_max']) >= int(window['bx_min'])
                and int(window['by_max']) >= int(window['by_min'])):
            return False
    except (KeyError, TypeError, ValueError):
        return False
    return True


def erzeuge(quelle: Path = QUELLE, web: Path = WEB) -> dict:
    """Build the coverage document from the Adler export and the areatree."""
    source = json.loads(quelle.read_text(encoding='utf-8'))
    trees = {lang: _areatree(web, lang) for lang in LANGS}
    nodes = {lang: trees[lang].get('nodes') or {} for lang in LANGS}

    event_keys = set()
    for zone in trees['de'].get('excluded_zones') or []:
        event_keys.update(zone.get('keys') or [])
    event_zones = {'zone:Festival Grounds'}

    regions_checked = len(source.get('regions') or [])
    zones_checked = 0
    areas_checked = 0
    gaps = {'event': [], 'incomplete': [], 'ambiguous': [], 'maps_ambiguous': {}}
    covered: dict[str, dict] = {}

    for region in source.get('regions') or []:
        region_key = region.get('key') or ''
        for zone in region.get('zones') or []:
            zones_checked += 1
            zone_key = zone.get('key') or ''
            for area in zone.get('areas') or []:
                areas_checked += 1
                key = area.get('key') or ''
                if zone_key in event_zones or key in event_keys or key.startswith('area:Festival Grounds:'):
                    gaps['event'].append(key)
                    continue
                if not _complete(area):
                    gaps['incomplete'].append(key)
                    continue
                matched = True
                for lang in LANGS:
                    node = nodes[lang].get(key)
                    if (not node or node.get('level') != 2
                            or node.get('parent') != zone_key
                            or _norm(node.get('label')) != _norm((area.get('labels') or {}).get(lang))
                            or sorted(node.get('client_ids') or []) != sorted(area.get('client_ids') or [])):
                        matched = False
                        break
                if not matched:
                    gaps['ambiguous'].append(key)
                    continue
                covered[key] = {
                    'region': region_key,
                    'area': key,
                    'zone': zone_key,
                    'map': str(area.get('map_id')),
                }

    # Which level-2 areatree nodes name a game map exactly?
    exact_nodes: dict[str, dict[str, set]] = {lang: defaultdict(set) for lang in LANGS}
    all_level2_maps: dict[str, set] = defaultdict(set)
    for lang in LANGS:
        for key, node in nodes[lang].items():
            if not isinstance(node, dict) or node.get('level') != 2:
                continue
            maps = set()
            if node.get('map') is not None:
                maps.add(str(node['map']))
            for map_id in node.get('maps') or []:
                maps.add(str(map_id))
            for map_id in maps:
                exact_nodes[lang][map_id].add(key)
                all_level2_maps[map_id].add(key)

    by_adler_map: dict[str, list[str]] = defaultdict(list)
    for key, row in covered.items():
        by_adler_map[row['map']].append(key)

    maps: dict[str, dict] = {}
    all_map_ids = sorted(set(exact_nodes['de']) | set(by_adler_map) | set(all_level2_maps))
    for map_id in all_map_ids:
        exact_sets = [exact_nodes[lang].get(map_id, set()) for lang in LANGS]
        exact = set().union(*exact_sets)
        if exact:
            if len(exact) == 1:
                key = next(iter(exact))
                if key in covered:
                    info = covered[key]
                    maps[map_id] = {
                        'region': info['region'],
                        'area': info['area'],
                        'key': key,
                        'source': 'areatree',
                    }
                    continue
            # Several level-2 nodes claim this map (or the single one is not
            # covered): ambiguous, never fall back to a different area by map.
            gaps['maps_ambiguous'][map_id] = sorted(exact)
            continue
        adler = sorted(by_adler_map.get(map_id) or [])
        if len(adler) == 1:
            info = covered[adler[0]]
            maps[map_id] = {
                'region': info['region'],
                'area': info['area'],
                'key': adler[0],
                'source': 'unique',
            }
        elif len(adler) > 1:
            gaps['maps_ambiguous'][map_id] = adler

    # Keep the document deterministic and small.
    areas_out = {key: covered[key] for key in sorted(covered)}
    maps_out = {key: maps[key] for key in sorted(maps, key=lambda value: (not value.isdigit(), value))}
    return {
        'schema': 1,
        'quelle': 'lotro-log-book-eagle/assets/stream/gebiete-neu.json',
        'generated_for_date': source.get('generated_for_date') or '',
        'counts': {
            'regions': regions_checked,
            'zones': zones_checked,
            'areas_checked': areas_checked,
            'areas_covered': len(areas_out),
            'areas_event': len(gaps['event']),
            'areas_incomplete': len(gaps['incomplete']),
            'areas_ambiguous': len(gaps['ambiguous']),
            'maps': len(maps_out),
            'maps_ambiguous': len(gaps['maps_ambiguous']),
        },
        'areas': areas_out,
        'maps': maps_out,
        'gaps': {
            'event': sorted(gaps['event']),
            'incomplete': sorted(gaps['incomplete']),
            'ambiguous': sorted(gaps['ambiguous']),
            'maps_ambiguous': {key: gaps['maps_ambiguous'][key]
                               for key in sorted(gaps['maps_ambiguous'])},
        },
    }


def _json_text(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, separators=(',', ':'), sort_keys=False) + '\n'


def _js_text(doc: dict) -> str:
    return ('/* Generated by tools/adler_abdeckung.py. Do not edit. */\n'
            'window.MQL_ADLER_GEBIETE = '
            + json.dumps(doc, ensure_ascii=False, separators=(',', ':')) + ';\n')


def bericht(doc: dict) -> str:
    c = doc['counts']
    zeilen = [
        'Adler-Abdeckung: %d Regionen, %d Zonen, %d Areas geprüft' % (
            c['regions'], c['zones'], c['areas_checked']),
        '  abgedeckt: %d | Event: %d | unvollständig: %d | mehrdeutig: %d' % (
            c['areas_covered'], c['areas_event'], c['areas_incomplete'], c['areas_ambiguous']),
        '  Karten-IDs eindeutig: %d | mehrdeutig: %d' % (c['maps'], c['maps_ambiguous']),
    ]
    if doc['gaps']['incomplete']:
        zeilen.append('  Lücken unvollständig: ' + ', '.join(doc['gaps']['incomplete']))
    if doc['gaps']['ambiguous']:
        zeilen.append('  Lücken mehrdeutig: ' + ', '.join(doc['gaps']['ambiguous']))
    if doc['gaps']['event']:
        zeilen.append('  Event (ausgeschlossen): ' + ', '.join(doc['gaps']['event']))
    if doc['gaps']['maps_ambiguous']:
        zeilen.append('  Lücken mehrdeutige/Übersichts-Karten-IDs: '
                      + ', '.join(doc['gaps']['maps_ambiguous']))
    return '\n'.join(zeilen)


def lade_abdeckung(web: Path = WEB) -> dict:
    """Read the generated coverage document, with a clear error if missing."""
    path = Path(web) / 'adler-gebiete.json'
    if not path.is_file():
        return {'schema': 0, 'areas': {}, 'maps': {}}
    return json.loads(path.read_text(encoding='utf-8'))


def gebiet_fuer_karte(map_id, web: Path = WEB) -> dict | None:
    """Resolved Adler area for a game map ID, or None when ambiguous/unknown."""
    if map_id is None:
        return None
    return (lade_abdeckung(web).get('maps') or {}).get(str(map_id))


def gebiet_fuer_area(area_key: str, web: Path = WEB) -> dict | None:
    if not area_key:
        return None
    return (lade_abdeckung(web).get('areas') or {}).get(str(area_key))


def karte_aus_ort(ort: dict | None) -> str | None:
    """Map ID of a place row from an explicit field, picture or map URL."""
    if not isinstance(ort, dict):
        return None
    for field in ('map', 'map_id', 'karte'):
        value = ort.get(field)
        if value is not None and re.fullmatch(r'\d+', str(value)):
            return str(value)
    image = str(ort.get('image') or '')
    match = re.match(r'^(\d+)\.(?:png|webp|jpg|jpeg)$', image, re.I)
    if match:
        return match.group(1)
    url = str(ort.get('map_url') or '')
    match = re.search(r'[?&]vorkarte=(\d+)', url)
    if match:
        return match.group(1)
    match = re.search(r'/gebiet/(\d+)/?$', url)
    if match:
        return match.group(1)
    return None


def adler_fuer_ort(ort: dict | None, web: Path = WEB) -> dict | None:
    """Covered area row for a place component row, without building a URL."""
    if not isinstance(ort, dict):
        return None
    key = ort.get('adler_key')
    if isinstance(key, str) and key:
        return gebiet_fuer_area(key, web)
    map_id = karte_aus_ort(ort)
    return gebiet_fuer_karte(map_id, web) if map_id else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--pruefen', action='store_true',
                        help='nur prüfen, ob web/adler-gebiete.* aktuell sind')
    options = parser.parse_args()
    if not QUELLE.is_file():
        print('MISSING: %s' % QUELLE, file=sys.stderr)
        return 2
    doc = erzeuge()
    json_text = _json_text(doc)
    js_text = _js_text(doc)
    if options.pruefen:
        ok = True
        for path, text in ((ZIEL_JSON, json_text), (ZIEL_JS, js_text)):
            if not path.is_file() or path.read_text(encoding='utf-8') != text:
                print('veraltet: %s (python3 tools/adler_abdeckung.py)' % path.relative_to(ROOT),
                      file=sys.stderr)
                ok = False
        print(bericht(doc))
        return 0 if ok else 1
    ZIEL_JSON.write_text(json_text, encoding='utf-8')
    ZIEL_JS.write_text(js_text, encoding='utf-8')
    print(bericht(doc))
    print('geschrieben: %s, %s' % (ZIEL_JSON.relative_to(ROOT), ZIEL_JS.relative_to(ROOT)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
