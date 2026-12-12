#!/usr/bin/env python3
"""Barter lists (profiles) with their vendors, costs and rewarded goods.

Source is the neutral vendor catalogue
(`python3 exporters/export_barter.py`, then
`python3 -m llb.catalogue.vendors`): the `vendors` map for the
vendor rows and places, the `barter` section for the profiles, their offers and
the price-item names. The same file builds the "what for" of a cost item: the
offers in which it is spent, plus the evidenced sources of that cost (quests,
disenchanting, chests, other barter).

One input stays the website's own: `daten/items.json` is the site's item
namespace. It decides which item has a page (the `in_catalogue` routing), which
cleaned name and level a row shows, and which quests or deeds hand the cost item
out. The neutral `items.json` has no page notion and no reward sources yet, so
it is used only where the item export itself is needed (the raw name fallback).

Writes `daten/tauschwaren.json`.
"""
from __future__ import annotations

import json
import os
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))
from barter_bedingungen import bedingungen, fraktionen  # noqa: E402
from itemnamen import sauberer_name  # noqa: E402
from platzhalter import ist_platzhalter  # noqa: E402

KATALOG = Path(os.environ.get('LLB_CATALOGUE', Path.home() / '.cache/llb-catalogue'))
VENDORS = KATALOG / 'vendors.json'
ITEMS = ROOT / 'daten/items.json'
VOLL = KATALOG / 'items.json'
ZERLEGUNG = ROOT / 'daten/zerlegung.json'
BEHAELTER = ROOT / 'daten/behaelter.json'
ZIEL = ROOT / 'daten/tauschwaren.json'


def lade(pfad: Path, default=None):
    if not pfad.is_file():
        return default
    return json.loads(pfad.read_text(encoding='utf-8'))


def baue() -> dict:
    neutral = lade(VENDORS, {}) or {}
    haendler = neutral.get('vendors') or {}
    barter = neutral.get('barter') or {}
    # "DNT - Ikorban Heavy Armour" is a developer placeholder, not a list a
    # player can read. Dropped before the offers and costs are built, so no
    # cost item keeps an offer into a list that no longer has a page.
    profile_daten = {pid: profile for pid, profile in (barter.get('profiles') or {}).items()
                     if not ist_platzhalter(profile.get('name'))}
    barter_haendler = barter.get('vendors') or {}
    items = (lade(ITEMS, {}) or {}).get('items') or {}
    voll = lade(VOLL, {}) or {}
    voll = voll.get('items') or voll
    zerlegung = (lade(ZERLEGUNG, {}) or {}).get('results') or {}
    behaelter = (lade(BEHAELTER, {}) or {}).get('behaelter') or {}

    fraktion_rows = fraktionen()
    namen = dict(barter.get('names') or {})
    for vid, eintrag in items.items():
        namen.setdefault(vid, eintrag.get('n') or {})

    def name(iid: str) -> dict:
        roh = namen.get(iid) or {}
        if roh:
            return {sprache: sauberer_name(
                roh.get(sprache) or roh.get('en') or roh.get('de'), sprache) or iid
                    for sprache in ('de', 'en', 'fr')}
        e = voll.get(iid) or {}
        return {sprache: sauberer_name((e.get('name') or {}).get(sprache), sprache) or iid
                for sprache in ('de', 'en', 'fr')}

    def preiszeile(row: list) -> dict:
        """One price row: a fixed quantity, or a curve with no single number.

        A curve price is ``[item, null, table]`` in the neutral catalogue; the
        page says "price rises with level" instead of a guessed quantity.
        """
        iid = row[0]
        return {'i': iid, 'qty': row[1] if len(row) > 1 else None, 'name': name(iid)}

    # profile -> vendors that offer it. A vendor shows a profile only when at
    # least one of its offers gives an item the site can present; that is the
    # same filter the vendor pages use.
    profile_vendors = defaultdict(list)
    for vid in sorted(set(barter_haendler) & set(haendler)):
        gesehen = set()
        for pid in barter_haendler[vid]:
            if pid in gesehen:
                continue
            offers_ = (profile_daten.get(pid) or {}).get('offers') or []
            if not any(iid in items for offer in offers_ for iid, _menge in offer.get('receive') or []):
                continue
            gesehen.add(pid)
            profile_vendors[pid].append(vid)

    # cost item -> offers in which it is spent
    cost_offers = defaultdict(list)
    for pid, profile in profile_daten.items():
        for offer in profile.get('offers') or []:
            for row in offer.get('give') or []:
                cost_offers[row[0]].append({
                    'profile': pid,
                    'give': [preiszeile(preis) for preis in offer.get('give') or []],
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
    for pid, profile in profile_daten.items():
        vendors = profile_vendors.get(pid) or []
        if not vendors:
            continue
        offers = []
        goods, levels = [], []
        for offer in profile.get('offers') or []:
            give = [preiszeile(preis) for preis in offer.get('give') or []]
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
            places = vendor.get('places') or []
            vendor_rows.append({
                'id': vid,
                'name': (vendor.get('name') or {}),
                'places': len(places),
                'area': ((places[0].get('place') if places else None) or {}),
            })
        profiles[pid] = {
            'id': pid,
            'name': profile.get('name') or {},
            'vendors': vendor_rows,
            'offers': offers,
            'goods': sorted(set(goods)),
            'min_level': min(levels) if levels else None,
            'max_level': max(levels) if levels else None,
            # What the list itself requires (faction and tier, minimum level,
            # world-event condition) - an empty object for a list that states
            # nothing, so no page shows an invented requirement.
            'requires': bedingungen(profile.get('requires'), fraktion_rows),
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
