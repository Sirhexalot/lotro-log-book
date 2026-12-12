#!/usr/bin/env python3
"""Build the website's vendor entities from the neutral vendor catalogue.

The derivation lives in the exporter:
`python3 exporters/export_barter.py --output ~/.cache/llb-catalogue/barter-raw.json`
`python3 -m llb.catalogue.vendors --output ~/.cache/llb-catalogue`
resolves names, stock, places (landblock room or area, chain, room picture) and
the barter offers into `vendors.json`. This script only formats them for the
site: it sets the vendor type, drops developer markers and keeps every good a
vendor sells. A good the site has a page for (`daten/items.json`) is linked
later; a good without one carries its client name and level in `soldGoods`, so
the page can still name it. The evidenced service flag "buys items"
(`Vendor_BuysItems`) comes from the NPC identity
(`tools/build_npc_identitaeten.py`) and is written as `buys` where the client
sets it. It writes `daten/haendler.json` unchanged in shape for old readers.

    python3 build_haendler.py [--ziel daten/haendler.json]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'tools'))
from platzhalter import ist_platzhalter  # noqa: E402
from itemnamen import sauberer_name  # noqa: E402
from barter_bedingungen import bedingungen, fraktionen  # noqa: E402

KATALOG = Path(os.environ.get('LLB_CATALOGUE', Path.home() / '.cache/llb-catalogue'))
VENDORS = KATALOG / 'vendors.json'
# The site's item namespace: which item has a page, a search row and an icon.
ITEMS = ROOT / 'daten/items.json'
# Every named client item. A vendor sells goods the site has no page for
# (rations, simple trade goods); the page names them from here.
ALLE_ITEMS = KATALOG / 'items.json'
# One identity per NPC, written by `tools/build_npc_identitaeten.py`. It
# decides which recorded place is a regular one: a content-layer variant or an
# instance copy is no regular pin. It also carries the evidenced service flags.
IDENTITAETEN = ROOT / 'daten/npc-identitaeten.json'
LANGS = ('de', 'en', 'fr')


def identitaeten(pfad: Path | None = None) -> dict:
    pfad = pfad or IDENTITAETEN
    if not pfad.is_file():
        raise SystemExit('MISSING %s (run python3 tools/build_npc_identitaeten.py first)'
                         % pfad)
    return json.loads(pfad.read_text(encoding='utf-8')).get('npcs') or {}


def warenkunde(ids) -> dict:
    """Sold goods without a page: name and levels from the neutral export.

    The page shows every good a vendor sells. A good without an item page keeps
    its client name and level here, so the page can name it without a link.
    """
    if not ids or not ALLE_ITEMS.is_file():
        return {}
    voll = json.loads(ALLE_ITEMS.read_text(encoding='utf-8')).get('items') or {}
    rows = {}
    for item in ids:
        eintrag = voll.get(item) or {}
        namen = {}
        for lang in LANGS:
            name = sauberer_name(((eintrag.get('name') or {}).get(lang) or ''), lang)
            if name:
                namen[lang] = name
        if not namen:
            continue
        rows[item] = {'n': namen,
                      'l': int(eintrag.get('item_level') or 0) or None,
                      'm': int(eintrag.get('min_level') or 0) or None}
    return rows


def regular_places(spots: list[dict], identity: dict | None) -> list[dict]:
    """Keep the places the NPC identity records as a regular placement.

    An NPC whose placement exists only in a content-layer variant has no
    regular place and keeps none: the rule is the identity's, not a guess about
    coordinates. Without an identity the recorded places stay as they are.
    """
    if identity is None:
        return spots
    keys = {(int(place['region']), round(float(place['lat']), 4),
             round(float(place['lon']), 4))
            for place in identity.get('places') or []}
    if not keys:
        return []
    return [spot for spot in spots
            if (int(spot['block'][0]), round(float(spot['lat']), 4),
                round(float(spot['lon']), 4)) in keys]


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
    parser.add_argument('--identitaeten', type=Path, default=None,
                        help='NPC-Identitäten (Vorgabe: daten/npc-identitaeten.json)')
    args = parser.parse_args()
    if not VENDORS.is_file():
        raise SystemExit('MISSING %s (python3 -m llb.catalogue.vendors)' % VENDORS)
    neutral = json.loads(VENDORS.read_text(encoding='utf-8'))
    identity = identitaeten(args.identitaeten)
    public_items = set(json.loads(ITEMS.read_text(encoding='utf-8'))['items'])
    # Every good that has no page needs its name from the full item export;
    # read those once, not per vendor.
    ohne_seite = sorted({item for vendor in neutral['vendors'].values()
                         for item in vendor.get('stock') or []
                         if item not in public_items})
    warenkunde_rows = warenkunde(ohne_seite)
    barter = neutral.get('barter') or {}
    barter_vendors = barter.get('vendors') or {}
    profiles = barter.get('profiles') or {}

    def profile_offers(profile_id):
        profile = profiles.get(profile_id) or {}
        # A list named "DNT - Ikorban Heavy Armour" is a developer marker; its
        # offers are not shown under a placeholder heading.
        if ist_platzhalter(profile.get('name')):
            return []
        return [{'profile': profile_id,
                 'give': offer.get('give') or [],
                 'receive': offer.get('receive') or []}
                for offer in profile.get('offers') or []]

    # The offers belong to the barter source, not to a vendor page: a barterer
    # without a page still names the profile its goods are shown under.
    all_offers = {ident: offers([row for profile_id in profile_ids
                                 for row in profile_offers(profile_id)], public_items)
                  for ident, profile_ids in barter_vendors.items()}
    used_profiles = {offer['profile'] for rows in all_offers.values() for offer in rows}

    output = {}
    without_place = 0
    for ident, vendor in neutral['vendors'].items():
        # "TBD" is a developer marker, not a trader a player can look up.
        if ist_platzhalter(vendor.get('name')):
            continue
        kennung = identity.get(ident)
        spots = regular_places(places(vendor['places']), kennung)
        if not spots and vendor['places']:
            without_place += 1
        # The occupation title of the NPC export is the same client text in
        # all three languages, without the export's `[mn]` name tags.
        title = {lang: (vendor.get('title') or {}).get(lang) or '' for lang in LANGS}
        if kennung and (kennung.get('title') or {}):
            title = {lang: (kennung['title'].get(lang) or title.get(lang) or '')
                     for lang in LANGS}
        # Every good the client lists for this vendor. A good the site has no
        # page for stays in the stock and gets its name from the full item
        # export; only a good nobody can name drops out.
        stock = sorted(item for item in set(vendor.get('stock') or [])
                       if item in public_items or item in warenkunde_rows)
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
                'title': title,
                'places': spots,
                'items': goods,
                'offers': rows,
            }
            if (kennung or {}).get('buys'):
                output[ident]['buys'] = True
            continue
        output[ident] = {
            'id': ident,
            'name': vendor['name'],
            'type': 'both' if ident in barter_vendors else 'vendor',
            'title': title,
            'places': spots,
            # `items` stays the sum of sale and barter, so counters and filters
            # keep one number per vendor.
            'items': sorted(set(stock) | set(goods)),
            'sold': stock,
        }
        if rows:
            output[ident]['offers'] = rows
            output[ident]['type'] = 'both'
        # The client's `Vendor_BuysItems == 1` through the NPC identity. Only an
        # evidenced flag is stored; an absent property says nothing.
        if (kennung or {}).get('buys'):
            output[ident]['buys'] = True

    payload = {'schema': 1, 'vendors': output}
    # Name and levels of the sold goods without a page, in one place: the pages
    # of every language read them from here.
    used_ohne_seite = sorted({item for row in output.values()
                              for item in row.get('sold') or []
                              if item in warenkunde_rows})
    if used_ohne_seite:
        payload['soldGoods'] = {item: warenkunde_rows[item] for item in used_ohne_seite}
    if profiles or barter.get('names'):
        payload['barterProfiles'] = {
            ident: (profiles.get(ident) or {}).get('name') or {}
            for ident in used_profiles
            if not ist_platzhalter((profiles.get(ident) or {}).get('name'))}
        payload['barterNames'] = barter.get('names') or {}
        # The requirements of a barter list sit on the profile: the client
        # gates the whole counter, not a single offer. Only what resolves is
        # stored, so a page shows nothing rather than a guess.
        fraktion_rows = fraktionen()
        payload['barterRequires'] = {
            ident: rows for ident in used_profiles
            if (rows := bedingungen((profiles.get(ident) or {}).get('requires'),
                                    fraktion_rows))}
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
              'mit Angeboten:', sum(bool(row.get('offers')) for row in output.values()),
              'mit Ankauf:', sum(bool(row.get('buys')) for row in output.values()),
              'Waren ohne Seite:', len(payload.get('soldGoods') or {}),
              'ohne regulären Standort:', without_place)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
