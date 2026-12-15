#!/usr/bin/env python3
"""Hobbies from the neutral catalogue, with the areas their items turn up in.

One entry per hobby (Fishing, Birding): name, description, minimum level, the
titles with the proficiency they need and the items it can yield. Every item
keeps the areas the client's find profiles name, with its proficiency window.

The area link is resolved against our own area tree: exactly one entry whose
localized names match the client's area name, then up its parents until a map
of the site carries that name. No landscape is guessed; an area without such a
match stays text.

    python3 tools/build_hobbys.py
    python3 tools/build_hobbys.py --katalog ~/.cache/llb-catalogue

Output is `daten/hobbys.json`.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIER))
from itemnamen import sauberer_name  # noqa: E402

DATEN = HIER / 'daten'
SPRACHEN = ('de', 'en', 'fr')
KATALOG = Path(os.environ.get('LLB_CATALOGUE', Path.home() / '.cache' / 'llb-catalogue'))


def kennung(ident) -> str:
    return '%08X' % (int(ident) & 0xFFFFFFFF)


def namen(wert) -> dict:
    wert = wert or {}
    return {sprache: sauberer_name(wert.get(sprache) or '', sprache) or None
            for sprache in SPRACHEN}


def karten() -> dict:
    """Map name -> map id, from the built map list."""
    pfad = DATEN / 'karten.json'
    if not pfad.is_file():
        return {}
    daten = json.loads(pfad.read_text(encoding='utf-8'))
    gefunden = {}

    def lauf(knoten):
        if isinstance(knoten, dict):
            if knoten.get('name') and knoten.get('id') is not None:
                gefunden.setdefault(knoten['name'], str(knoten['id']))
            for wert in knoten.values():
                lauf(wert)
        elif isinstance(knoten, list):
            for wert in knoten:
                lauf(wert)

    lauf(daten)
    return gefunden


def baum(katalog: Path):
    """The area tree and a label index (language, name) -> entries."""
    pfad = katalog / 'catalogue.json'
    if not pfad.is_file():
        return {}, {}
    daten = json.loads(pfad.read_text(encoding='utf-8'))
    eintraege = {eintrag['key']: eintrag for eintrag in daten.get('area_tree') or []}
    index = {}
    for eintrag in eintraege.values():
        for sprache, label in (eintrag.get('labels') or {}).items():
            index.setdefault((sprache, label), []).append(eintrag)
    return eintraege, index


def ziel(eintrag, eintraege, karte):
    """The nearest map that carries the entry's own or a parent's name."""
    aktuell, tiefe = eintrag, 0
    while aktuell and tiefe < 4:
        label = (aktuell.get('labels') or {}).get('en')
        if label in karte:
            return karte[label], tiefe
        aktuell = eintraege.get(aktuell.get('parent')) if aktuell.get('parent') else None
        tiefe += 1
    return None, None


def gebietslink(gebiet: dict, eintraege, index, karte) -> dict:
    """{'text', 'url', 'map'} for one client area name, without guessing."""
    labels = gebiet or {}
    treffer = None
    for sprache in ('en', 'de', 'fr'):
        name = labels.get(sprache)
        if not name:
            continue
        kandidaten = index.get((sprache, name)) or []
        if len(kandidaten) == 1:
            treffer = kandidaten[0]
            break
        if len(kandidaten) > 1:
            return {'names': dict(labels), 'url': None, 'map': None}
    if treffer is None:
        return {'names': dict(labels), 'url': None, 'map': None}
    karte_id, tiefe = ziel(treffer, eintraege, karte)
    return {'names': dict(labels),
            'url': '/de/gebiet/%s/' % karte_id if karte_id else None,
            'map': karte_id,
            'parent': tiefe or 0}


def baue(katalog: Path) -> dict:
    quelle = katalog / 'hobbies.json'
    if not quelle.is_file():
        raise SystemExit('MISSING %s (python3 -m llb.catalogue.all)' % quelle)
    roh = json.loads(quelle.read_text(encoding='utf-8'))
    eintraege, index = baum(katalog)
    karte = karten()

    item_namen = {}
    items_pfad = katalog / 'items.json'
    if items_pfad.is_file():
        for ident, eintrag in (json.loads(items_pfad.read_text(encoding='utf-8'))
                               .get('items') or {}).items():
            item_namen[ident] = namen(eintrag.get('name'))

    hobbys = {}
    item_quellen = {}
    for ident, eintrag in sorted((roh.get('hobbies') or {}).items()):
        name = namen(eintrag.get('name'))
        if not name.get('de'):
            continue
        hobbys[ident] = {
            'id': ident,
            'key': eintrag.get('key'),
            'name': name,
            'description': namen(eintrag.get('description')),
            'min_level': eintrag.get('min_level'),
            'icon': eintrag.get('icon'),
            'titles': [{'name': {sprache: (wert or '').lstrip(',-– ').strip()
                                 for sprache, wert in namen(titel.get('name')).items()},
                        'proficiency': titel.get('proficiency')}
                       for titel in eintrag.get('titles') or []],
        }
    for ident, eintrag in sorted((roh.get('item_sources') or {}).items()):
        zeilen = []
        gesehen = set()
        for zeile in eintrag.get('regions') or []:
            link = gebietslink(zeile.get('names'), eintraege, index, karte)
            schluessel = (zeile.get('hobby'),
                          (link.get('names') or {}).get('de'), zeile.get('min'),
                          zeile.get('max'))
            if schluessel in gesehen:
                continue
            gesehen.add(schluessel)
            zeilen.append({'hobby': zeile.get('hobby'),
                           'gebiet': link.get('names'),
                           'url': link.get('url'),
                           'karte': link.get('map'),
                           'min': zeile.get('min'),
                           'max': zeile.get('max')})
        if not zeilen:
            continue
        item_quellen[ident] = {'name': item_namen.get(ident),
                               'regions': zeilen}
        for zeile in zeilen:
            hobby = zeile.get('hobby')
            for key, hobby_eintrag in hobbys.items():
                if hobby_eintrag.get('key') != hobby:
                    continue
                hobby_eintrag.setdefault('items', []).append(ident)
    for hobby_eintrag in hobbys.values():
        hobby_eintrag['items'] = sorted(set(hobby_eintrag.get('items') or []))
        arten = {}
        for ident in hobby_eintrag['items']:
            for zeile in (item_quellen.get(ident) or {}).get('regions') or []:
                if zeile.get('hobby') != hobby_eintrag.get('key'):
                    continue
                gebiet = zeile.get('gebiet')
                marke = str((gebiet or {}).get('de')) if isinstance(gebiet, dict) else str(gebiet)
                arten.setdefault(marke, {'names': zeile.get('gebiet'),
                                         'url': zeile.get('url'), 'items': 0})
                arten[marke]['items'] += 1
        hobby_eintrag['regions'] = sorted(
            arten.values(), key=lambda row: (row.get('names') or {}).get('en') or '')

    return {
        'hobbys': hobbys,
        'item_sources': item_quellen,
        'counts': {'hobbys': len(hobbys),
                   'items': len(item_quellen),
                   'regions': len({(zeile['gebiet'] or {}).get('en')
                                   for eintrag in item_quellen.values()
                                   for zeile in eintrag['regions']}),
                   'linked': len({zeile['url'] for eintrag in item_quellen.values()
                                  for zeile in eintrag['regions'] if zeile.get('url')})},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--katalog', type=Path, default=KATALOG)
    parser.add_argument('--ziel', type=Path, default=DATEN / 'hobbys.json')
    args = parser.parse_args()
    if not args.katalog.is_dir():
        raise SystemExit('MISSING catalogue: %s' % args.katalog)
    ergebnis = baue(args.katalog)
    args.ziel.parent.mkdir(parents=True, exist_ok=True)
    args.ziel.write_text(json.dumps(ergebnis, ensure_ascii=False, indent=0) + '\n',
                         encoding='utf-8')
    zahlen = ergebnis['counts']
    print('Hobbys: %d, %d Gegenstände, %d Gebiete, %d verlinkt -> %s'
          % (zahlen['hobbys'], zahlen['items'], zahlen['regions'],
             zahlen['linked'], args.ziel))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
