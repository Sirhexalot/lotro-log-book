#!/usr/bin/env python3
"""Build the website's vendor entities from the neutral vendor catalogue.

The derivation lives in the exporter:
`python3 exporters/export_barter.py --output ~/.cache/llb-catalogue/barter-raw.json`
`python3 -m llb.catalogue.vendors --output ~/.cache/llb-catalogue`
resolves names, stock, places (landblock room or area, chain, room picture) and
the barter offers into `vendors.json`. This script only formats them for the
site: it filters the stock and the bartered goods to the items that have a page
(`daten/items.json`), sets the vendor type and writes `daten/haendler.json`
unchanged in shape.

    python3 build_haendler.py [--ziel daten/haendler.json]
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
KATALOG = Path(os.environ.get('LLB_CATALOGUE', Path.home() / '.cache/llb-catalogue'))
VENDORS = KATALOG / 'vendors.json'
# The site's item namespace: which item has a page, a search row and an icon.
ITEMS = ROOT / 'daten/items.json'
LANGS = ('de', 'en', 'fr')


def places(rows) -> list[dict]:
    """Neutral places in the shape the site's map and place component read."""
    out = []
    for spot in rows:
        place = {'lat': spot['latitude'], 'lon': spot['longitude'],
                 'block': spot['block'], 'map': spot.get('map_id')}
        if 'region' in spot:
            place['region'] = spot['region']
        if 'place' in spot:
            place['ort'] = spot['place']
        if 'chain' in spot:
            place['kette'] = [{'id': part['id'], 'tier': part['tier'], 'name': part['name'],
                               'map': part.get('map_id'), 'maptier': part.get('map_tier')}
                              for part in spot['chain']]
        if 'room_picture' in spot:
            place['bild'] = spot['room_picture']
            place['pin_x'] = (spot.get('pin') or {}).get('x')
            place['pin_y'] = (spot.get('pin') or {}).get('y')
        out.append(place)
    return out


def offers(rows, public_items: set) -> list[dict]:
    """The offers as the page shows them: only goods the site can name.

    An offer without a showable good says nothing a player could act on, so it
    drops out. The costs stay as the game has them.
    """
    out = []
    for offer in rows:
        goods = [[item, quantity] for item, quantity in offer.get('receive') or []
                 if item in public_items]
        if not goods:
            continue
        out.append({'profile': offer['profile'],
                    'give': offer.get('give') or [],
                    'receive': goods})
    out.sort(key=lambda row: (row['profile'], [item for item, _ in row['receive']]))
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--still', action='store_true')
    parser.add_argument('--ziel', type=Path, default=None,
                        help='Zieldatei (Vorgabe: daten/haendler.json)')
    args = parser.parse_args()
    if not VENDORS.is_file():
        raise SystemExit('MISSING %s (python3 -m llb.catalogue.vendors)' % VENDORS)
    neutral = json.loads(VENDORS.read_text(encoding='utf-8'))
    public_items = set(json.loads(ITEMS.read_text(encoding='utf-8'))['items'])
    barter = neutral.get('barter') or {}
    barter_vendors = barter.get('vendors') or {}
    profiles = barter.get('profiles') or {}

    def profile_offers(profile_id):
        return [{'profile': profile_id,
                 'give': offer.get('give') or [],
                 'receive': offer.get('receive') or []}
                for offer in (profiles.get(profile_id) or {}).get('offers') or []]

    # The offers belong to the barter source, not to a vendor page: a barterer
    # without a page still names the profile its goods are shown under.
    all_offers = {ident: offers([row for profile_id in profile_ids
                                 for row in profile_offers(profile_id)], public_items)
                  for ident, profile_ids in barter_vendors.items()}
    used_profiles = {offer['profile'] for rows in all_offers.values() for offer in rows}

    output = {}
    for ident, vendor in neutral['vendors'].items():
        spots = places(vendor['places'])
        stock = sorted({item for item in vendor.get('stock') or [] if item in public_items})
        rows = all_offers.get(ident) or []
        goods = sorted({item for offer in rows for item, _ in offer['receive']})
        if vendor['type'] == 'barter':
            # A pure barterer has no vendor entry in the client: only the NPC
            # labels carry its localized name. Without a showable good there is
            # nothing to present, so it stays out of the site.
            if not goods:
                continue
            output[ident] = {
                'id': ident,
                'name': vendor['name'],
                'type': 'barter',
                # No localized occupation in the client; empty instead of English.
                'title': {lang: '' for lang in LANGS},
                'places': spots,
                'items': goods,
                'offers': rows,
            }
            continue
        output[ident] = {
            'id': ident,
            'name': vendor['name'],
            'type': 'both' if ident in barter_vendors else 'vendor',
            'title': vendor['title'],
            'places': spots,
            # `items` stays the sum of sale and barter, so counters and filters
            # do not change.
            'items': sorted(set(stock) | set(goods)),
            'sold': stock,
        }
        if rows:
            output[ident]['offers'] = rows
            output[ident]['type'] = 'both'

    payload = {'schema': 1, 'vendors': output}
    if profiles or barter.get('names'):
        payload['barterProfiles'] = {ident: (profiles.get(ident) or {}).get('name') or {}
                                     for ident in used_profiles}
        payload['barterNames'] = barter.get('names') or {}
    ziel = getattr(args, 'ziel', None) or (ROOT / 'daten/haendler.json')
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(
        json.dumps(payload, ensure_ascii=False, separators=(',', ':'), sort_keys=True),
        encoding='utf-8')
    if not args.still:
        print('Händler:', len(output),
              'mit Standort:', sum(bool(row['places']) for row in output.values()),
              'mit Karte:', sum(any(place['map'] is not None for place in row['places'])
                                for row in output.values()),
              'mit Raum:', sum(any(place.get('ort') for place in row['places'])
                               for row in output.values()),
              'mit Gebietskette:',
              sum(any(place.get('kette') for place in row['places']) for row in output.values()),
              'mit Web-Items:', sum(bool(row['items']) for row in output.values()),
              'davon Tauschhändler:', sum(row['type'] == 'barter' for row in output.values()),
              'mit Angeboten:', sum(bool(row.get('offers')) for row in output.values()))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
