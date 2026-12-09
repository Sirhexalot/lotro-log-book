#!/usr/bin/env python3
"""Mounts from the neutral catalogue, with the sets they belong to.

One entry per collectible mount: name, description and source sentence in
DE/EN/FR, the rider-size variants, the game icon, the collection flag and the
titles its sets award. The catalogue already groups the two rider sizes into
one mount; this builder only joins the Collections panel and cleans the names.

    python3 tools/build_reittiere.py
    python3 tools/build_reittiere.py --katalog ~/.cache/llb-catalogue

Output is `daten/reittiere.json`.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIER))
from itemnamen import sauberer_name  # noqa: E402

DATEN = HIER / 'daten'
SPRACHEN = ('de', 'en', 'fr')
KATALOG = Path.home() / '.cache/llb-catalogue'


def kennung(ident) -> str:
    return '%08X' % (int(ident) & 0xffffffff)


def namen(wert) -> dict:
    wert = wert or {}
    return {sprache: sauberer_name(wert.get(sprache) or '', sprache) or None
            for sprache in SPRACHEN}


def baue(katalog: Path) -> dict:
    katalog = Path(katalog)
    mounts_datei = katalog / 'mounts.json'
    collections_datei = katalog / 'collections.json'
    for datei in (mounts_datei, collections_datei):
        if not datei.is_file():
            raise SystemExit('MISSING: %s (llb.catalogue.mounts/collections)' % datei)
    roh = json.loads(mounts_datei.read_text(encoding='utf-8'))['mounts']
    sammlungen = json.loads(collections_datei.read_text(encoding='utf-8'))['collections']

    # One set lists the skill ids of its pieces; the horse record carries the
    # same ids as its variants. That join is the only relation a set needs.
    teil_zu_mount: dict[int, str] = {}
    for eintrag in roh:
        for variante in eintrag.get('variants') or []:
            teil_zu_mount[int(variante['id'])] = kennung(eintrag['id'])
    sets_je_mount: dict[str, list] = {}
    for sammlung in sammlungen:
        eintrag = {
            'id': kennung(sammlung['id']),
            'name': namen(sammlung.get('name')),
            'tab': sammlung.get('tab'),
            'titles': [{sprache: sauberer_name(titel.get(sprache) or '', sprache)
                        for sprache in SPRACHEN}
                       for titel in sammlung.get('titles') or []],
        }
        ziele = {teil_zu_mount.get(int(teil)) for teil in sammlung.get('pieces') or []}
        for ziel in ziele - {None}:
            sets_je_mount.setdefault(ziel, []).append(eintrag)

    seiten = {}
    for eintrag in roh:
        ident = kennung(eintrag['id'])
        name = namen(eintrag.get('name'))
        if not name['de'] and not name['en']:
            continue
        varianten = []
        for variante in eintrag.get('variants') or []:
            varianten.append({
                'id': kennung(variante['id']),
                'name': namen(variante.get('name')),
                'size': variante.get('size'),
                'icon': variante.get('icon'),
            })
        seiten[ident] = {
            'id': ident,
            'name': name,
            'description': namen(eintrag.get('description')),
            'source': namen(eintrag.get('source')),
            'hidden': bool(eintrag.get('hidden')),
            'store': bool(eintrag.get('store')),
            'icon': eintrag.get('icon'),
            'variants': varianten,
            'sets': sets_je_mount.get(ident, []),
        }
    zaehler = {
        'gesamt': len(seiten),
        'sichtbar': sum(1 for s in seiten.values() if not s['hidden']),
        'shop': sum(1 for s in seiten.values() if s['store']),
        'in_sammlung': sum(1 for s in seiten.values() if s['sets']),
    }
    return {'schema': 1, 'reittiere': seiten, 'zaehler': zaehler}


def main() -> int:
    zerleger = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    zerleger.add_argument('--katalog', type=Path, default=KATALOG)
    zerleger.add_argument('--ziel', type=Path, default=DATEN / 'reittiere.json')
    optionen = zerleger.parse_args()
    daten = baue(optionen.katalog)
    optionen.ziel.write_text(json.dumps(daten, ensure_ascii=False, separators=(',', ':')),
                             encoding='utf-8')
    z = daten['zaehler']
    print('reittiere: %d (%d sichtbar, %d im Shop, %d in einer Sammlung)'
          % (z['gesamt'], z['sichtbar'], z['shop'], z['in_sammlung']))
    print('geschrieben: %s' % optionen.ziel)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
