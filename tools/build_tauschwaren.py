#!/usr/bin/env python3
"""Barter lists (profiles) with their vendors, costs and rewarded goods.

Source is `daten/tausch.json` (from `barters.xml`), joined with the vendor
places of `daten/haendler.json`. The same file builds the "what for" of a cost
item: the offers in which it is spent, plus the evidenced sources of that cost
(quests, disenchanting, chests, other barter).

Writes `daten/tauschwaren.json`.
"""
from __future__ import annotations

import json
import os
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAUSCH = ROOT / 'daten/tausch.json'
HAENDLER = ROOT / 'daten/haendler.json'
ITEMS = ROOT / 'daten/items.json'
KATALOG = Path(os.environ.get('LLB_CATALOGUE', Path.home() / '.cache/llb-catalogue'))
VOLL = KATALOG / 'items.json'
ZERLEGUNG = ROOT / 'daten/zerlegung.json'
BEHAELTER = ROOT / 'daten/behaelter.json'
ZIEL = ROOT / 'daten/tauschwaren.json'


def lade(pfad: Path, default=None):
    if not pfad.is_file():
        return default
    return json.loads(pfad.read_text(encoding='utf-8'))


def baue() -> dict:
    tausch = lade(TAUSCH, {})
    haendler = lade(HAENDLER, {}).get('vendors') or {}
    items = (lade(ITEMS, {}) or {}).get('items') or {}
    voll = lade(VOLL, {}) or {}
    voll = voll.get('items') or voll
    zerlegung = (lade(ZERLEGUNG, {}) or {}).get('results') or {}
    behaelter = (lade(BEHAELTER, {}) or {}).get('behaelter') or {}

    namen = dict(tausch.get('names') or {})
    for vid, eintrag in items.items():
        namen.setdefault(vid, eintrag.get('n') or {})

    def name(iid: str) -> dict:
        roh = namen.get(iid) or {}
        if roh:
            return {sprache: roh.get(sprache) or roh.get('en') or roh.get('de') or iid
                    for sprache in ('de', 'en', 'fr')}
        e = voll.get(iid) or {}
        return {sprache: ((e.get('name') or {}).get(sprache) or iid)
                for sprache in ('de', 'en', 'fr')}

    # profile -> vendors that offer it
    profile_vendors = defaultdict(list)
    for vid, vendor in haendler.items():
        gesehen = set()
        for offer in vendor.get('offers') or []:
            pid = offer.get('profile')
            if pid and pid not in gesehen:
                gesehen.add(pid)
                profile_vendors[pid].append(vid)

    # cost item -> offers in which it is spent
    cost_offers = defaultdict(list)
    for pid, profile in (tausch.get('profiles') or {}).items():
        for offer in profile.get('offers') or []:
            for cid, _menge in offer.get('give') or []:
                cost_offers[cid].append({
                    'profile': pid,
                    'give': [{'i': iid, 'qty': int(qty), 'name': name(iid)}
                             for iid, qty in offer.get('give') or []],
                    'receive': [{'i': iid, 'qty': int(qty), 'name': name(iid)}
                                for iid, qty in offer.get('receive') or []],
                })

    # cost item -> chests that yield it
    chest_rows = defaultdict(list)
    for bid, chest in behaelter.items():
        for row in chest.get('items') or []:
            if row.get('i'):
                chest_rows[row['i']].append({
                    'id': bid,
                    'name': chest.get('name') or {},
                    'area': chest.get('area_name') or {},
                    'tier': row.get('tier') or chest.get('tier') or '',
                    'qty': row.get('qty') or 1,
                    'p': row.get('p'),
                })

    profiles = {}
    for pid, profile in (tausch.get('profiles') or {}).items():
        vendors = profile_vendors.get(pid) or []
        if not vendors:
            continue
        offers = []
        goods, levels = [], []
        for offer in profile.get('offers') or []:
            give = [{'i': cid, 'qty': int(qty), 'name': name(cid)}
                    for cid, qty in offer.get('give') or []]
            receive = []
            for iid, qty in offer.get('receive') or []:
                eintrag = items.get(iid) or {}
                stufe = int(eintrag.get('ml') or eintrag.get('l') or 0)
                receive.append({'i': iid, 'qty': int(qty), 'name': name(iid),
                                'l': stufe})
                goods.append(iid)
                if stufe:
                    levels.append(stufe)
            offers.append({'give': give, 'receive': receive})
        vendor_rows = []
        for vid in vendors:
            vendor = haendler.get(vid) or {}
            vendor_rows.append({
                'id': vid,
                'name': (vendor.get('name') or {}),
                'places': len(vendor.get('places') or []),
                'area': ((vendor.get('places') or [{}])[0].get('ort') or {}),
            })
        profiles[pid] = {
            'id': pid,
            'name': profile.get('name') or {},
            'vendors': vendor_rows,
            'offers': offers,
            'goods': sorted(set(goods)),
            'min_level': min(levels) if levels else None,
            'max_level': max(levels) if levels else None,
        }

    costs = {}
    for cid, offers in cost_offers.items():
        e = items.get(cid) or {}
        v = voll.get(cid) or {}
        quests = [row for row in (e.get('quellen') or []) if row and row[0] in ('q', 'd')]
        chests = chest_rows.get(cid) or []
        # The same chest yields the item in several tiers; keep the rows as
        # they are, the page groups them by chest and tier.
        costs[cid] = {
            'id': cid,
            'name': name(cid),
            'icon': v.get('icon') or e.get('ic'),
            'quality': v.get('quality') or e.get('q') or '',
            'description': v.get('description') or {},
            'in_catalogue': cid in items,
            'offers': offers,
            'offer_count': len(offers),
            'sources': {
                'quests': quests,
                'disenchant': zerlegung.get(cid),
                'chests': chests,
            },
        }

    return {'schema': 1, 'profiles': profiles, 'costs': costs}


def main() -> int:
    payload = baue()
    ZIEL.write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8')
    print('Tauschlisten: %d, Kostengegenstände: %d' % (len(payload['profiles']), len(payload['costs'])))
    print('geschrieben: %s' % ZIEL)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
