#!/usr/bin/env python3
"""Build one landscape navigation shared by the quest and the deed map.

The quest catalogue reaches down to sub-maps (Bree, Archet), the deed
catalogue mostly stops at the landscape. Taken alone, each tree showed a
different number of landscapes and map tabs, which made the deed overview look
like another product rather than the same world with other entries.

This tool merges the labels and map ids of both catalogues into one small list.
`app.js` fills missing landscapes and map tabs from it, so both views show the
same navigation; a landscape without entries simply counts zero.

    python3 tools/build_gebiete.py            # all three languages

Result: `web/gebiete-<sprache>.js` and the visible schema-2 area tree
`web/areatree-<sprache>.js` (with evidenced zone/area map associations), both
loaded by the map before `app.js`.
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.sortierung import schluessel

HIER = Path(__file__).resolve().parents[1]
SPRACHEN = ('de', 'en', 'fr')
sys.path.insert(0, str(HIER / 'tools'))
from gebietssicht import map_group_data, validate_configuration
from catalogue_reader import geography as katalog_geografie, load as katalog_laden, load_areas as katalog_flaechen
from zonenkarten import (assignments as kartenzuordnungen, excluded_zone_keys,
                         excluded_zones, normalize_name)


def lade_geografie(katalog):
    """Load catalogue schema-2 geography once for the tree and map associations."""
    katalog = Path(katalog)
    if not (katalog / 'catalogue.json').is_file():
        return None, None
    catalogue, _details = katalog_laden(katalog)
    areas_document = katalog_flaechen(katalog)
    return katalog_geografie(catalogue, areas_document), catalogue


def normalize_areatree(lang, katalog=None, *, geo=None, zuordnungen=None,
                       excluded_meta=None):
    """Visible region → zone → area tree plus clients, aliases and maps.

    `build_daten.py` runs before this tool. The catalogue directory comes from
    `--katalog` or `LLB_CATALOGUE` (default ~/.cache/llb-catalogue); a missing
    catalogue leaves an older schema-1 tree usable, while schema-2 hidden nodes,
    aliases, client rows and evidenced map associations are emitted only for
    visible entries.
    """
    if geo is None:
        if katalog is None:
            katalog = Path(os.environ.get(
                'LLB_CATALOGUE', Path.home() / '.cache' / 'llb-catalogue'))
        geo, catalogue = lade_geografie(katalog)
        if geo is None:
            return None
        if zuordnungen is None:
            alle = kartenzuordnungen(geo, catalogue=catalogue, include_excluded=True)
            ausgeschlossen = excluded_zone_keys(geo)
            zuordnungen = {key: value for key, value in alle.items()
                           if key not in ausgeschlossen}
            if excluded_meta is None:
                excluded_meta = excluded_zones(geo, alle)
    if not geo:
        return None
    zuordnungen = zuordnungen or {}
    excluded = excluded_zone_keys(geo)
    nodes = {}
    for key in geo.get('order') or []:
        if key in excluded:
            continue
        node = geo['nodes'][key]
        row = {
            'label': node['labels'].get(lang) or node['labels'].get('en') or '',
            'parent': node.get('parent') or '',
            'level': node.get('level', 0),
        }
        if node.get('client_ids'):
            row['client_ids'] = list(node['client_ids'])
        if node.get('icon'):
            row['icon'] = node['icon']
        if key in zuordnungen:
            row.update(zuordnungen[key])
        nodes[key] = row
    regions = []
    region_nodes = {}
    zone_nodes = {}
    area_items = {}
    for key in geo.get('order') or []:
        if key in excluded:
            continue
        node = geo['nodes'][key]
        if node.get('level') == 0:
            item = dict(nodes[key]); item['key'] = key; item['zones'] = []
            regions.append(item); region_nodes[key] = item
        elif node.get('level') == 1:
            item = dict(nodes[key]); item['key'] = key; item['areas'] = []
            zone_nodes[key] = item
        elif node.get('level') == 2:
            item = dict(nodes[key]); item['key'] = key
            area_items[key] = item
    # Attach after collecting: catalogue order lists area keys before zones.
    for key, item in zone_nodes.items():
        parent = region_nodes.get(item.get('parent'))
        if parent is not None:
            parent['zones'].append(item)
    for key, item in area_items.items():
        parent = zone_nodes.get(item.get('parent'))
        if parent is not None:
            parent['areas'].append(item)
    clients = {}
    for client_id, row in (geo.get('clients') or {}).items():
        if not row.get('visible') or row.get('tree_key') not in nodes:
            continue
        entry = {
            'name': {code: (row.get('name') or {}).get(code) or ''
                     for code in ('de', 'en', 'fr')},
            'tree_key': row.get('tree_key'),
            'zone': row.get('zone'),
            'icon': row.get('icon') or 0,
            'status': row.get('status') or '',
        }
        if row.get('duplicate_of'):
            entry['duplicate_of'] = row['duplicate_of']
        if row.get('merged_into'):
            entry['merged_into'] = row['merged_into']
        clients[str(client_id)] = entry
    return {
        'schema': 2,
        'lang': lang,
        'nodes': nodes,
        'regions': regions,
        'aliases': {old: new for old, new in (geo.get('aliases') or {}).items()
                    if new in nodes},
        'excluded_zones': excluded_meta if excluded_meta is not None else excluded_zones(geo),
        'clients': clients,
        'client_count': len(clients),
        'counts': {
            'regions': sum(1 for n in nodes.values() if n['level'] == 0),
            'zones': sum(1 for n in nodes.values() if n['level'] == 1),
            'areas': sum(1 for n in nodes.values() if n['level'] == 2),
        },
    }


def kataloge(sprache):
    for art in ('quests', 'taten'):
        pfad = HIER / 'daten' / ('%s-%s.json' % (art, sprache))
        if not pfad.is_file():
            continue
        yield art, json.loads(pfad.read_text())


def pfade_des_eintrags(eintrag):
    """Place paths of an entry: explicit catalogue fields plus old map tabs.

    Deeds carry `pl`/`pk` derived from regions/zones/areas; each path is one
    affected landscape/area tile (multi-zone deeds appear in every one). The
    old `f`/`fk` map path is still added when it carries map ids, because its
    sub-area map tabs belong to the shared navigation too; pseudo sections
    without a map id are skipped by the existing `karten[1]` rule.
    """
    gesehen = set()
    explizit = eintrag.get('pl')
    if isinstance(explizit, list) and explizit:
        karten_liste = eintrag.get('pk') or []
        for nummer, labels in enumerate(explizit):
            labels = labels or []
            karten = list(karten_liste[nummer]) if nummer < len(karten_liste) else []
            if len(karten) < len(labels):
                karten += [None] * (len(labels) - len(karten))
            schluessel = (tuple(labels), tuple(karten))
            if schluessel in gesehen:
                continue
            gesehen.add(schluessel)
            yield labels, karten, True
    labels = eintrag.get('f') or []
    karten = eintrag.get('fk') or []
    schluessel = (tuple(labels), tuple(karten))
    if schluessel not in gesehen:
        yield labels, list(karten), False


def lade_areatree(sprache):
    """Read the generated browser tree when a caller asks `sammle` standalone."""
    pfad = HIER / 'web' / ('areatree-%s.js' % sprache)
    if not pfad.is_file():
        return None
    text = pfad.read_text(encoding='utf-8')
    marke = 'window.MQL_AREATREE = '
    if marke not in text:
        return None
    try:
        return json.JSONDecoder().raw_decode(text[text.index(marke) + len(marke):])[0]
    except ValueError:
        return None


def wende_zonenkarten_an(liste, baum):
    """Align landscape tiles with the evidenced zone maps of the area tree.

    A zone with one evidenced map uses it as its card; a territory with several
    maps keeps its explicit zone tile (without an image area) and carries the
    map list on the tree node. Old paths never force a single tile for a
    multi-map territory.
    """
    if not baum:
        return liste
    excluded_names = {
        normalize_name(label)
        for zone in baum.get('excluded_zones') or []
        for label in (zone.get('labels') or {}).values()
    }
    excluded_maps = {
        int(map_id)
        for zone in baum.get('excluded_zones') or []
        for map_id in zone.get('maps') or []
    }
    zones = {}
    for region in baum.get('regions') or []:
        for zone in region.get('zones') or []:
            zones[(normalize_name(region.get('label')),
                   normalize_name(zone.get('label')))] = zone
    for region in liste:
        region['gebiete'] = [
            gebiet for gebiet in region['gebiete']
            if normalize_name(gebiet['name']) not in excluded_names
            and int(gebiet.get('karte') or 0) not in excluded_maps
        ]
        for gebiet in region['gebiete']:
            zone = zones.get((normalize_name(region['name']),
                              normalize_name(gebiet['name'])))
            if not zone:
                continue
            if zone.get('map') is not None:
                gebiet['karte'] = zone['map']
                gebiet.pop('zone', None)
                gebiet.pop('cover', None)
            elif zone.get('maps'):
                gebiet['karte'] = None
                gebiet['zone'] = True
                if zone.get('cover') is not None:
                    gebiet['cover'] = zone['cover']
                gebiet['maps'] = list(zone['maps'])
    liste[:] = [region for region in liste if region['gebiete']]
    return liste


def sammle(sprache, baum=None):
    regionen = {}
    for art, daten in kataloge(sprache):
        for eintrag in daten.get('quests', []):
            for labels, karten, explizit in pfade_des_eintrags(eintrag):
                # Both lists describe the same levels; without them there is no
                # landscape to file this entry under.
                if len(labels) < 2 or len(karten) < 2:
                    continue
                region = regionen.setdefault(labels[0], {})
                gebiet = region.setdefault(labels[1], {'karte': None, 'unter': {}, 'zone': False})
                if karten[1] and not gebiet['karte']:
                    gebiet['karte'] = karten[1]
                if explizit and not karten[1]:
                    gebiet['zone'] = True
                for nummer in range(2, min(len(labels), len(karten))):
                    if karten[nummer]:
                        gebiet['unter'].setdefault(karten[nummer], labels[nummer])
    liste = []
    for name in sorted(regionen, key=schluessel):
        gebiete = []
        for gebiet_name in sorted(regionen[name], key=schluessel):
            gebiet = regionen[name][gebiet_name]
            if not gebiet['karte'] and not gebiet['unter'] and not gebiet.get('zone'):
                continue
            eintrag = {
                'name': gebiet_name,
                'karte': gebiet['karte'],
                'unter': [[nummer, regionen[name][gebiet_name]['unter'][nummer]]
                          for nummer in sorted(regionen[name][gebiet_name]['unter'])],
            }
            if gebiet.get('zone'):
                eintrag['zone'] = True
            gebiete.append(eintrag)
        if gebiete:
            liste.append({'name': name, 'gebiete': gebiete})
    if baum is None:
        baum = lade_areatree(sprache)
    return wende_zonenkarten_an(liste, baum)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--katalog', type=Path,
                        default=Path(os.environ.get('LLB_CATALOGUE',
                                                    Path.home() / '.cache' / 'llb-catalogue')))
    optionen = parser.parse_args()
    validate_configuration()
    geo, catalogue = lade_geografie(optionen.katalog)
    alle = kartenzuordnungen(geo, catalogue=catalogue, include_excluded=True) if geo else {}
    ausgeschlossen = excluded_zone_keys(geo)
    zuordnungen = {key: value for key, value in alle.items() if key not in ausgeschlossen}
    excluded_meta = excluded_zones(geo, alle) if geo else []
    for sprache in SPRACHEN:
        baum = normalize_areatree(sprache, geo=geo, zuordnungen=zuordnungen,
                                  excluded_meta=excluded_meta)
        liste = sammle(sprache, baum if baum is not None else False)
        if not liste:
            raise SystemExit('Keine Katalogdaten für %s; zuerst build_daten.py laufen lassen' % sprache)
        if baum is not None:
            (HIER / 'web' / ('areatree-%s.js' % sprache)).write_text(
                '/* Generated by tools/build_gebiete.py. Do not edit. */\n'
                'window.MQL_AREATREE = '
                + json.dumps(baum, ensure_ascii=False, separators=(',', ':'))
                + ';\n', encoding='utf-8')
        ziel = HIER / 'web' / ('gebiete-%s.js' % sprache)
        ziel.write_text('/* Generated by tools/build_gebiete.py. Do not edit. */\n'
                        'window.MQL_GEBIETE = '
                        + json.dumps({'schema': 2, 'regionen': liste,
                                      'anzeige': map_group_data(sprache)},
                                     ensure_ascii=False, separators=(',', ':'))
                        + ';\n', encoding='utf-8')
        gebiete = sum(len(region['gebiete']) for region in liste)
        unter = sum(len(gebiet['unter']) for region in liste for gebiet in region['gebiete'])
        print('%s: %d Regionen, %d Landschaften, %d Untergebiete -> %s'
              % (sprache, len(liste), gebiete, unter, ziel.name))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
