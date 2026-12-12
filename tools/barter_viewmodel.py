"""Render-ready barter lists (profiles) and their cost items."""
from __future__ import annotations

from build_katalogseiten import route
from giver_viewmodel import area_of, region_of
from itemnamen import sauberer_name
from barter_bedingungen import fuer_seite

try:
    import texte_i18n
except ImportError:
    from . import texte_i18n


def preiswort(lang: str) -> str:
    """The word a price gets that has no single number: it rises with a level."""
    return texte_i18n.texte(lang, 'barter')['price_scales']


SEGMENT = {'de': 'tausch', 'en': 'barter', 'fr': 'troc'}
WARE_SEGMENT = {'de': 'tauschware', 'en': 'barter-good', 'fr': 'marchandise-troc'}


def barter_url(lang: str, ident: str) -> str:
    return '/%s/%s/%s/' % (lang, SEGMENT[lang], ident)


def ware_url(lang: str, ident: str) -> str:
    return '/%s/%s/%s/' % (lang, WARE_SEGMENT[lang], ident)


def _vendor_row(vendor: dict, maps: dict, lang: str) -> dict:
    places = vendor.get('places') or []
    area = ''
    region = ''
    area_id = None
    region_id = None
    if places:
        spot = places[0]
        area_id = area_of(maps, spot.get('map'))
        region_id = region_of(maps, spot.get('map'), spot.get('region'))
        area = (maps.get(str(area_id), {}) or {}).get('name', '') if area_id else ''
        region = (maps.get(str(region_id), {}) or {}).get('name', '') if region_id else ''
    name = (vendor.get('name') or {}).get(lang) or (vendor.get('name') or {}).get('en') or ''
    return {'id': vendor.get('id'), 'name': name, 'area': area, 'region': region,
            'area_id': area_id, 'region_id': region_id,
            'url': '/%s/%s/%s/' % (lang, 'haendler' if lang == 'de'
                                   else 'vendor' if lang == 'en' else 'marchand',
                                   vendor.get('id'))}


def barter_index(daten: dict, lang: str, haendler: dict, maps: dict) -> dict:
    rows = []
    regions = {}
    areas = {}
    area_region = {}
    for ident, profile in (daten.get('profiles') or {}).items():
        vendors = []
        for vid in profile.get('vendors') or []:
            vendor = haendler.get(vid.get('id')) or {}
            row = _vendor_row(vendor, maps, lang) if vendor else {
                'id': vid.get('id'),
                'name': (vid.get('name') or {}).get(lang, ''),
                'area': '', 'region': '', 'area_id': None, 'region_id': None,
                'url': '/%s/%s/%s/' % (lang, 'haendler' if lang == 'de'
                                       else 'vendor' if lang == 'en' else 'marchand',
                                       vid.get('id')),
            }
            vendors.append(row)
        places = []
        for vendor in vendors:
            area_id = vendor.get('area_id')
            region_id = vendor.get('region_id')
            if area_id:
                areas[area_id] = vendor['area']
                if region_id:
                    regions[region_id] = vendor['region']
                    area_region[area_id] = region_id
                places.append([region_id, area_id])
        name = _profilname(profile, ident, lang, vendors)
        search = ' '.join([name] + [v['name'] for v in vendors]).casefold()
        rows.append({
            'id': ident,
            'name': name,
            'search': search,
            'vendors': vendors,
            'regions': sorted({p[0] for p in places if p[0]}),
            'areas': sorted({p[1] for p in places if p[1]}),
            'count': len(profile.get('offers') or []),
            'ml_min': profile.get('min_level'),
            'ml_max': profile.get('max_level'),
        })
    rows.sort(key=lambda row: (row['name'].casefold(), row['id']))
    return {'schema': 1, 'lang': lang,
            'labels': {'region': regions, 'area': areas, 'area_region': area_region},
            'profiles': rows}


def _profilname(profile: dict, ident: str, lang: str, vendors: list[dict]) -> str:
    roh = (profile.get('name') or {}).get(lang) or (profile.get('name') or {}).get('en') or ''
    name = sauberer_name(roh, lang).strip() if roh else ''
    if name and name != ident:
        return name
    vendor = (vendors[0].get('name') if vendors else '') or ''
    if not vendor:
        return ident
    return {'de': 'Tauschliste bei %s', 'en': 'Barter list at %s',
            'fr': 'Liste de troc chez %s'}[lang] % vendor


def _link(lang: str, iid: str, catalogue: set[str]) -> str:
    return route(lang, 'i', iid) if iid in catalogue else ware_url(lang, iid)


def barter_pages(daten: dict, lang: str, haendler: dict, maps: dict,
                 catalogue: set[str], words: dict) -> dict:
    pages = {}
    for ident, profile in (daten.get('profiles') or {}).items():
        vendors = []
        for vid in profile.get('vendors') or []:
            vendor = haendler.get(vid.get('id')) or {}
            if vendor:
                vendors.append(_vendor_row(vendor, maps, lang))
            else:
                vendors.append({'id': vid.get('id'),
                                'name': (vid.get('name') or {}).get(lang, ''),
                                'area': '', 'region': ''})
        offers = []
        costs, goods = {}, {}
        for offer in profile.get('offers') or []:
            give = []
            for row in offer.get('give') or []:
                give.append({
                    'id': row['i'],
                    'text': sauberer_name((row.get('name') or {}).get(lang) or row['i'], lang),
                    'qty': row.get('qty'),
                    'curve': row.get('qty') is None,
                    'scales': preiswort(lang),
                    'url': _link(lang, row['i'], catalogue),
                })
                costs[row['i']] = give[-1]
            receive = []
            for row in offer.get('receive') or []:
                receive.append({
                    'id': row['i'],
                    'text': sauberer_name((row.get('name') or {}).get(lang) or row['i'], lang),
                    'qty': row.get('qty') or 1,
                    'level': row.get('l') or None,
                    'url': route(lang, 'i', row['i']) if row['i'] in catalogue else '',
                })
                goods[row['i']] = receive[-1]
            offers.append({'give': give, 'receive': receive})
        name = _profilname(profile, ident, lang, vendors)
        pages[ident] = {
            'id': ident,
            'name': name,
            'vendors': vendors,
            'offers': offers,
            # The list's own access requirements (faction and tier, minimum
            # level, event). The client states them on the profile, not on a
            # single offer; empty for a list that states none.
            'requires': fuer_seite(profile.get('requires'), lang),
            'total': len(offers),
            'costs': sorted(costs.values(), key=lambda row: row['text'].casefold()),
            'goods': sorted(goods.values(), key=lambda row: row['text'].casefold()),
            'seo': {'title': name, 'description': name},
        }
    return pages


def ware_pages(daten: dict, lang: str, catalogue: set[str], words: dict) -> dict:
    pages = {}
    for ident, cost in (daten.get('costs') or {}).items():
        if cost.get('in_catalogue'):
            continue
        offers = []
        for offer in cost.get('offers') or []:
            profile = (daten.get('profiles') or {}).get(offer.get('profile')) or {}
            vendors = profile.get('vendors') or []
            vendor = vendors[0] if vendors else {}
            receive = []
            for row in offer.get('receive') or []:
                iid = row['i']
                receive.append({'id': iid, 'qty': row.get('qty') or 1,
                                'text': sauberer_name((row.get('name') or {}).get(lang) or iid, lang),
                                'url': route(lang, 'i', iid) if iid in catalogue else ''})
            give = []
            for row in offer.get('give') or []:
                iid = row['i']
                give.append({'id': iid, 'qty': row.get('qty'),
                             'curve': row.get('qty') is None,
                             'scales': preiswort(lang),
                             'text': sauberer_name((row.get('name') or {}).get(lang) or iid, lang),
                             'url': _link(lang, iid, catalogue)})
            offers.append({'profile': offer.get('profile'),
                           'profile_name': _profilname(profile, offer.get('profile') or '',
                                                       lang, profile.get('vendors') or []),
                           'profile_url': barter_url(lang, offer.get('profile')),
                           'vendor': (vendor.get('name') or {}).get(lang, ''),
                           'vendor_url': '/%s/%s/%s/' % (
                               lang, 'haendler' if lang == 'de' else 'vendor' if lang == 'en' else 'marchand',
                               vendor.get('id')),
                           'receive': receive, 'give': give})
        sources = cost.get('sources') or {}
        disenchant = sources.get('disenchant') or None
        if disenchant:
            mengen = sorted(((int(menge), anzahl) for menge, anzahl
                             in (disenchant.get('quantities') or {}).items()),
                            key=lambda row: -row[1])
            disenchant = dict(disenchant)
            disenchant['top'] = [{'menge': menge, 'anzahl': anzahl}
                                 for menge, anzahl in mengen[:4]]
        quests = []
        for row in sources.get('quests') or []:
            kind, qid, qname, area, region = (list(row) + ['', '', '', '', ''])[:5]
            quests.append({'url': route(lang, kind, qid), 'name': qname,
                           'area': area, 'region': region})
        quests.sort(key=lambda row: row['name'].casefold())
        chest_groups = {}
        for row in sources.get('chests') or []:
            key = ((row.get('name') or {}).get(lang) or '',
                   (row.get('area') or {}).get(lang) or '',
                   row.get('tier') or '')
            gruppe = chest_groups.setdefault(key, {'name': key[0], 'area': key[1],
                                                   'tier': key[2], 'qty': 0,
                                                   'chances': []})
            chance = row.get('p')
            if chance is None or chance >= 1:
                gruppe['qty'] += row.get('qty') or 1
            else:
                gruppe['chances'].append(round(float(chance) * 100))
        chests = []
        for gruppe in chest_groups.values():
            gruppe['chances'] = sorted(set(gruppe['chances']), reverse=True)
            chests.append(gruppe)
        chests.sort(key=lambda row: (row['name'].casefold(), row['tier'], -row['qty']))
        name = sauberer_name((cost.get('name') or {}).get(lang) or ident, lang)
        pages[ident] = {
            'id': ident,
            'name': name,
            'icon': cost.get('icon'),
            'quality': cost.get('quality') or '',
            'description': (cost.get('description') or {}).get(lang) or '',
            'offers': offers,
            'offer_total': len(offers),
            'quests': quests,
            'disenchant': disenchant,
            'chests': chests,
            'seo': {'title': name, 'description': name},
        }
    return pages
