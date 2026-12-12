"""Render-ready vendor pages."""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import seo
try:
    from .sortierung import schluessel
except ImportError:
    from sortierung import schluessel
try:
    import texte_i18n
except ImportError:
    from . import texte_i18n
from build_katalogseiten import route
from giver_viewmodel import _place_view, area_of, chain_of, place_label, region_of
from barter_bedingungen import fuer_seite


def preiswort(lang: str) -> str:
    """The word a price gets that has no single number: it rises with a level."""
    return texte_i18n.texte(lang, 'vendors')['price_scales']

SEGMENT = {'de': 'haendler', 'en': 'vendor', 'fr': 'marchand'}

# Mindeststufen der Ware: ein Händler hat Ware „ab Stufe X“. Die Zahl steht im
# Gegenstandsbestand; fehlt sie, bleibt der Händler ohne Angabe.
MIT_STUFE = Path(__file__).resolve().parents[1] / 'daten' / 'items.json'
_STUFEN = None
_INNENKARTEN_UMGEBUNGEN = None


def interior_exteriors() -> dict[str, list[int]]:
    """Interior basemap IDs with an evidenced TO_DUNGEON exterior map."""
    global _INNENKARTEN_UMGEBUNGEN
    if _INNENKARTEN_UMGEBUNGEN is None:
        _INNENKARTEN_UMGEBUNGEN = {}
        datei = Path(__file__).resolve().parents[1] / 'web' / 'kartenebenen-de.js'
        if datei.is_file():
            try:
                text = datei.read_text(encoding='utf-8')
                daten = json.loads(text.split('=', 1)[1].rsplit(';', 1)[0])
                _INNENKARTEN_UMGEBUNGEN = {
                    str(raum): [int(row[0]) for row in eltern]
                    for raum, eltern in (daten.get('u') or {}).items()
                    if eltern
                }
            except (IndexError, ValueError, TypeError, json.JSONDecodeError):
                _INNENKARTEN_UMGEBUNGEN = {}
    return _INNENKARTEN_UMGEBUNGEN


def item_min_levels() -> dict:
    """Gegenstand → Mindeststufe (Tragevoraussetzung), einmal je Lauf gelesen."""
    global _STUFEN
    if _STUFEN is None:
        _STUFEN = {}
        if MIT_STUFE.is_file():
            for ident, eintrag in json.loads(MIT_STUFE.read_text(encoding='utf-8'))['items'].items():
                stufe = int(eintrag.get('ml') or 0)
                if stufe > 0:
                    _STUFEN[str(ident).upper()] = stufe
    return _STUFEN


def vendor_url(lang: str, ident: str) -> str:
    return '/%s/%s/%s/' % (lang, SEGMENT[lang], ident)


def _label(maps, spot):
    area = area_of(maps, spot.get('map'))
    if area:
        return maps.get(str(area), {}).get('name') or ''
    region = region_of(maps, spot.get('map'), spot.get('region'))
    return maps.get(str(region), {}).get('name') if region else ''


def angebote(vendor: dict, lang: str, items: dict, source: dict) -> list:
    """Die Tauschangebote eines Händlers, nach Tauschliste gruppiert.

    Ein Profil ist die Tauschliste (etwa „Ruf“ oder „Essenzen“); sie steht als
    Überschrift über ihren Zeilen. Der Preis sind Währungen, die keine eigene
    Seite haben: sie werden benannt, nicht verlinkt.
    """
    roh = vendor.get('offers') or []
    if not roh:
        return []
    namen = source.get('barterNames') or {}
    profile = source.get('barterProfiles') or {}
    requires = source.get('barterRequires') or {}
    gruppen = {}
    for eintrag in roh:
        ware = []
        for item_id, menge in eintrag.get('receive') or []:
            item = items.get(item_id)
            if not item:
                continue
            ware.append({'id': item_id, 'name': item.get('name') or item_id,
                         'url': route(lang, 'i', item_id), 'qty': menge})
        if not ware:
            continue
        preis = []
        wort = preiswort(lang)
        for row in eintrag.get('give') or []:
            item_id = row[0]
            menge = row[1] if len(row) > 1 else None
            texte = namen.get(item_id) or {}
            preis.append({'text': texte.get(lang) or texte.get('en') or item_id,
                          'qty': menge,
                          # A curve price carries no single number: the page
                          # says that it rises with the level instead.
                          'curve': len(row) > 2 and menge is None,
                          'scales': wort,
                          'url': route(lang, 'i', item_id) if item_id in items else None})
        name = (profile.get(eintrag.get('profile')) or {}).get(lang) or ''
        gruppe = gruppen.setdefault(name, {'profile': name, 'rows': [],
                                           'requires': [], '_seen': set()})
        gruppe['rows'].append({'give': preis, 'receive': ware})
        # The list's requirements belong to the counter, not to the offer.
        # Two profiles of the same name share a group; the same requirement
        # stands once.
        bedarf = fuer_seite(requires.get(eintrag.get('profile')), lang)
        if bedarf:
            kennung = json.dumps(bedarf, sort_keys=True, ensure_ascii=False)
            if kennung not in gruppe['_seen']:
                gruppe['_seen'].add(kennung)
                gruppe['requires'].append(bedarf)
    for gruppe in gruppen.values():
        gruppe.pop('_seen', None)
        gruppe['rows'].sort(key=lambda row: (schluessel(str(row['receive'][0]['name'])),
                                             row['receive'][0]['id']))
    return sorted(gruppen.values(),
                  key=lambda row: (row['profile'] == '', schluessel(row['profile'])))


def tauschdaten(offers: list) -> dict:
    """Die Angebote als kompakte Zeilen für den Browser-Filter.

    Eine Zeile ist [Ware, Listennummer, Preis, Menge]. Name, Stufe, Qualität
    und Icon holt der Browser aus dem Gegenstandsindex, den die Seite ohnehin
    lädt; damit bleibt die Nutzlast klein (1.188 Angebote ≈ 40 KB). Ein Preis,
    der mit der Stufe steigt, steht als Text da statt als erfundene Zahl.
    """
    listen, waren = [], []
    for gruppe in offers:
        nummer = len(listen)
        listen.append(gruppe['profile'])
        for row in gruppe['rows']:
            teile = []
            for teil in row['give']:
                if teil.get('curve'):
                    teile.append('%s (%s)' % (teil['text'], teil.get('scales') or ''))
                else:
                    teile.append('%d %s' % (teil['qty'], teil['text']))
            preis = ' + '.join(teile)
            for ware in row['receive']:
                waren.append([ware['id'], nummer, preis, ware['qty']])
    return {'listen': listen, 'waren': waren}


def vendor_pages(source: dict, lang: str, items: dict, maps: dict,
                 app_url, coords, words: dict,
                 region_ids: dict[int, int] | None = None,
                 giver_url=None, giver_ids: set | None = None) -> dict:
    """Render-ready vendor pages.

    `giver_url` is the address of the same NPC's quest-giver page, when one
    exists. The join uses the game ID only; a namesake stays a separate page.
    """
    pages = {}
    by_name = defaultdict(list)
    # Goods without a page: name, item level and wear requirement from the
    # neutral item export (`build_haendler.py` → `soldGoods`). They stand in the
    # list by name, without a link; only a good nobody can name drops out.
    ohne_seite = source.get('soldGoods') or {}
    for ident, vendor in source['vendors'].items():
        by_name[(vendor.get('name') or {}).get(lang, '')].append(ident)
    for ident, vendor in source['vendors'].items():
        rows = []
        # `sold` ist die Verkaufsseite. Neue Händlerdateien trennen sie von den
        # Tauschangeboten; alte Dateien ohne `sold` und ohne Angebote zeigen
        # wie bisher alle Waren, damit ein alter Datenstand nicht leer wird.
        if 'sold' in vendor:
            verkauft = vendor.get('sold') or []
        elif vendor.get('offers'):
            verkauft = []
        else:
            verkauft = vendor.get('items') or []
        for item_id in verkauft:
            item = items.get(item_id)
            if item:
                rows.append({
                    'id': item_id,
                    'name': item.get('name') or item_id,
                    'url': route(lang, 'i', item_id),
                    'level': item.get('l') or '',
                })
                continue
            gut = ohne_seite.get(item_id) or {}
            name = ((gut.get('n') or {}).get(lang)
                    or (gut.get('n') or {}).get('en')
                    or (gut.get('n') or {}).get('de'))
            if not name:
                continue
            rows.append({'id': item_id, 'name': name, 'url': None,
                         'level': gut.get('l') or ''})
        rows.sort(key=lambda row: (schluessel(str(row['name'])), row['id']))
        offers = angebote(vendor, lang, items, source)
        tausch = tauschdaten(offers)
        places = []
        for spot in vendor.get('places') or []:
            place = _place_view(spot, lang, maps, app_url, coords)
            # The place comes from the client's landblocks (`build_haendler.py`).
            # Where a landscape map exists, its chain stays the place name - the
            # map is what a player can open. Without one, the landblock names the
            # room or the area ("Gasthaus „Zum Wachsamen Auge“", "Breeland").
            kette = spot.get('kette') or []
            place['ort'] = None
            if spot.get('map') is None:
                place['ort'] = (spot.get('ort') or {}).get(lang) or None
                if kette:
                    place['chain'] = []
                    for teil in kette:
                        name = (teil['name'] or {}).get(lang)
                        if not name:
                            continue
                        ziel = teil.get('map')
                        map_record = maps.get(str(ziel), {}) if ziel else {}
                        map_tier = teil.get('maptier') or map_record.get('tier')
                        place['chain'].append({
                            'id': teil['id'], 'tier': teil['tier'], 'name': name,
                            'url': route(lang, 'region' if map_tier == 1 else 'area',
                                         str(ziel)) if ziel and map_tier else '',
                        })
                    # The landblock names the area, not the map. Without a map
                    # id the place's own map tree still carries the evidenced
                    # chain with ids, so its links are not lost.
                    if spot.get('map') is not None and not any(p.get('url') for p in place['chain']):
                        baum = chain_of(maps, spot['map'])
                        if baum:
                            place['chain'] = [
                                {'id': teil['id'], 'tier': teil['tier'], 'name': teil['name'],
                                 'url': route(lang, 'region' if teil['tier'] == 1 else 'area',
                                              str(teil['id']))}
                                for teil in baum]
            if spot.get('map') is not None:
                # A place with a landscape map: the chain a player can open
                # comes from the map tree, so every part links to its page.
                baum = chain_of(maps, spot['map'])
                if baum:
                    place['chain'] = [
                        {'id': teil['id'], 'tier': teil['tier'], 'name': teil['name'],
                         'url': route(lang, 'region' if teil['tier'] == 1 else 'area',
                                      str(teil['id']))}
                        for teil in baum]
            if spot.get('map') is None:
                # A room with its own picture: the page shows it with the pin.
                place['image'] = spot.get('bild') or None
                place['pin_x'] = spot.get('pin_x')
                place['pin_y'] = spot.get('pin_y')
            if spot.get('map') is not None and place['map_url']:
                # "Show on map" jumps to the map and names the vendor there; the
                # map app draws the marker from that parameter.
                place['map_url'] = app_url(lang, 'karte', vorkarte=spot['map'],
                                           haendler=ident)
            elif (spot.get('map') is None and spot.get('bild') and
                  spot.get('pin_x') is not None and spot.get('pin_y') is not None):
                # A room image with a client-verified pin opens the same
                # interior view directly. The way back is the area the client's
                # landblock puts the room in: one room basemap serves taverns in
                # several regions ("Adler und Kind" stands in the Shire and in
                # Khûd Zagin), and the entrance index names only one of them.
                # An entrance that really lies in this place's own chain stays
                # the more precise answer.
                room_id = Path(spot['bild']).stem
                kette_karten = [int(teil['map']) for teil in spot.get('kette') or []
                                if teil.get('map')]
                passend = [karte for karte in interior_exteriors().get(room_id, [])
                           if karte in kette_karten]
                umgebung = passend[0] if passend else (kette_karten[-1] if kette_karten else 0)
                ziele = {'innenkarte': room_id, 'haendler': ident}
                if umgebung:
                    ziele['umgebung'] = umgebung
                place['map_url'] = app_url(lang, 'karte', **ziele)
                place['travel_url'] = None
            else:
                place['travel_url'] = None
            # Without a landblock area, the recorded region stays as the only
            # honest statement about the place.
            if not place['chain'] and spot.get('map') is None:
                number = spot.get('region')
                region_id = None
                if region_ids and number is not None:
                    try:
                        region_id = region_ids.get(int(number))
                    except (TypeError, ValueError):
                        pass
                if region_id is None:
                    region_id = region_of(maps, None, number)
                region = maps.get(str(region_id)) if region_id is not None else None
                if region and region.get('name'):
                    place['chain'] = [{
                        'id': region_id,
                        'name': region['name'],
                        'tier': 1,
                        'url': route(lang, 'region', str(region_id)),
                    }]
            places.append(place)
        name = (vendor.get('name') or {}).get(lang) or (vendor.get('name') or {}).get('en') or ident
        pages[ident] = {
            'id': ident, 'name': name,
            'type': vendor.get('type', 'vendor'),
            'title': (vendor.get('title') or {}).get(lang) or None,
            # Evidenced service flag from the client (`Vendor_BuysItems`); the
            # page shows it only when it stands here.
            'buys': bool(vendor.get('buys')),
            'places': places, 'items': rows, 'total': len(rows),
            'offers': offers,
            'offer_total': sum(len(gruppe['rows']) for gruppe in offers),
            'tausch': tausch,
            'seo': {'title': name, 'description': name},
            'same_name': [
                {'id': other, 'url': vendor_url(lang, other),
                 'place': _label(maps, (source['vendors'][other].get('places') or [{}])[0]),
                 'type': source['vendors'][other].get('type', 'vendor'),
                 'title': (source['vendors'][other].get('title') or {}).get(lang) or '',
                 'count': len(source['vendors'][other].get('items') or [])}
                for other in by_name[name] if other != ident
            ],
            'same_name_url': app_url(lang, 'vendors', q=name),
        }
        if giver_url and ident in (giver_ids or ()):
            pages[ident]['partner'] = {'kind': 'giver', 'url': giver_url(ident)}
    return pages


def vendor_index(source: dict, lang: str, maps: dict) -> dict:
    rows = []
    regions, areas, area_region = {}, {}, {}
    ohne_seite = source.get('soldGoods') or {}
    for ident, vendor in source['vendors'].items():
        places = []
        for spot in vendor.get('places') or []:
            pair = [region_of(maps, spot.get('map'), spot.get('region')),
                    area_of(maps, spot.get('map'))]
            if pair not in places:
                places.append(pair)
            if pair[0] is not None:
                regions[pair[0]] = maps.get(str(pair[0]), {}).get('name', '')
            if pair[1] is not None:
                areas[pair[1]] = maps.get(str(pair[1]), {}).get('name', '')
                if pair[0] is not None:
                    area_region[pair[1]] = pair[0]
        regions_for_vendor = sorted({pair[0] for pair in places if pair[0] is not None})
        areas_for_vendor = sorted({pair[1] for pair in places if pair[1] is not None})
        name = (vendor.get('name') or {}).get(lang, ident)
        title = (vendor.get('title') or {}).get(lang) or ''
        # Zwei Filterarten, nicht drei: ein Händler, der auch tauscht, gehört zu
        # beiden Gruppen und wird in beiden gezählt.
        typen = (['vendor', 'barter'] if vendor.get('type') == 'both'
                 else [vendor.get('type', 'vendor')])
        # „Ware ab Stufe“: die Tragevoraussetzung aus dem Gegenstandsbestand;
        # für Ware ohne Seite nennt sie der Verkaufseintrag.
        stufen = [stufe for stufe in
                  (item_min_levels().get(str(iid).upper())
                   or ((ohne_seite.get(iid) or {}).get('m') or 0)
                   for iid in vendor.get('items') or []) if stufe]
        rows.append({'id': ident, 'name': name, 'title': title,
                     'search': (name + ' ' + title).casefold(),
                     'type': vendor.get('type', 'vendor'), 'types': typen,
                     'regions': regions_for_vendor, 'areas': areas_for_vendor,
                     'places': places, 'count': len(vendor.get('items') or []),
                     # „ab Stufe“ für die Spalte und die belegten Stufen selbst
                     # für den Filter. Eine Spanne allein würde Händler mit
                     # Lücken fälschlich als passend zählen.
                     'ml_min': min(stufen) if stufen else None,
                     'ml_max': max(stufen) if stufen else None,
                     'ml_levels': sorted(set(stufen))})
    rows.sort(key=lambda row: (schluessel(row['name']), row['id']))
    vorhanden = {art for row in rows for art in row['types']}
    types = {art: art for art in ('vendor', 'barter') if art in vorhanden}
    return {'schema': 1, 'lang': lang,
            'labels': {'region': regions, 'area': areas, 'area_region': area_region,
                       'type': types},
            'vendors': rows}
