#!/usr/bin/env python3
"""Build the page view models that Twig renders.

Every decision that needs the whole catalogue — is this target a real page,
which icon belongs to this reward, which map shows that coordinate — is made
here, once. PHP then reads one shard and renders; it never walks the catalogue
for a single page.

The rules are ported from `build_aufgaben.py`; `tests/test_php_parity.py`
compares the rendered result with the static page of the same entity.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from build_katalogseiten import WORDS, route, escape  # noqa: E402
from giver_viewmodel import giver_url  # noqa: E402
from vendor_viewmodel import vendor_url  # noqa: E402
from platzhalter import ist_platzhalter  # noqa: E402
try:
    from adler_abdeckung import adler_fuer_ort, karte_aus_ort  # noqa: E402
except ImportError:
    from tools.adler_abdeckung import adler_fuer_ort, karte_aus_ort  # noqa: E402
import seo  # noqa: E402
from tools.sortierung import schluessel  # noqa: E402
try:
    import texte_i18n  # noqa: E402
except ImportError:
    from tools import texte_i18n  # noqa: E402


def klarer_name(text) -> str:
    text = str(text or '').replace('\\q', '"')
    text = re.sub(r'\[[A-Za-z]{1,4}\]', '', text)
    return re.sub(r'\s{2,}', ' ', text).strip()


# Application pages: language in the path, same segments as Catalogue.php.
APP_SEGMENTS = {
    'de': {'start': '', 'karte': 'karte', 'taten': 'karte/taten',
           'gegenstandssuche': 'gegenstandssuche', 'handwerk': 'handwerk/rezepte',
           'reise': 'reise', 'ruf': 'ruf', 'belohnungen': 'belohnungen',
           'spielstand': 'spielstand', 'companion': 'companion', 'plugin': 'plugin',
            'suche': 'suche', 'givers': 'auftraggeber', 'vendors': 'haendler', 'landmarks': 'landmarke', 'factions': 'fraktion', 'instances': 'instanz',
             'bosses': 'boss', 'chat': 'im-chat', 'adler': 'adler', 'mounts': 'reittier', 'kampfgruppen': 'kampfgruppen', 'finden': 'finden', 'finden-taten': 'finden/taten', 'housing': 'haus'},
    'en': {'start': '', 'karte': 'map', 'taten': 'map/deeds',
           'gegenstandssuche': 'item-search', 'handwerk': 'crafting/recipes',
           'reise': 'travel', 'ruf': 'reputation', 'belohnungen': 'rewards',
           'spielstand': 'progress', 'companion': 'companion', 'plugin': 'plugin',
            'suche': 'search', 'givers': 'quest-giver', 'vendors': 'vendor', 'landmarks': 'landmark', 'factions': 'faction', 'instances': 'instance',
             'bosses': 'bosses', 'chat': 'in-chat', 'adler': 'eagle', 'mounts': 'mount', 'kampfgruppen': 'warbands', 'finden': 'find', 'finden-taten': 'find/deeds', 'housing': 'housing'},
    'fr': {'start': '', 'karte': 'carte', 'taten': 'carte/prouesses',
           'gegenstandssuche': 'recherche-objets', 'handwerk': 'artisanat/recettes',
           'reise': 'voyage', 'ruf': 'reputation', 'belohnungen': 'recompenses',
           'spielstand': 'progression', 'companion': 'companion', 'plugin': 'plugin',
            'suche': 'recherche', 'givers': 'donneur-de-quete', 'vendors': 'marchand', 'landmarks': 'site', 'factions': 'faction', 'instances': 'instance',
             'bosses': 'bosses', 'chat': 'dans-le-chat', 'adler': 'eagle', 'mounts': 'monture', 'kampfgruppen': 'troupes-de-guerre', 'finden': 'trouver', 'finden-taten': 'trouver/prouesses', 'housing': 'maison'},
}


def app_url(lang: str, page: str, **params) -> str:
    """Public address of an application page, with optional parameters."""
    segment = APP_SEGMENTS[lang][page]
    url = '/' + lang + '/' + (segment + '/' if segment else '')
    return url + ('?' + urlencode(params) if params else '')


def vendor_key(raw) -> str:
    """Vendor ids are decimal in the item export and eight hex digits here."""
    text = str(raw or '').strip()
    return '%08X' % (int(text) & 0xffffffff) if text.isdigit() else text.upper()


def vendor_source_places(pages: dict | None, mit_bild: bool = True) -> dict:
    """Each vendor's places as a source shows them.

    The vendor page already resolved every place from the client's landblocks:
    name, chain, coordinates, picture, pin and both links. A source on an item
    page shows the same places through the same place component - one place as
    a block, several as the picker - so "Wo" answers the question there instead
    of sending the visitor on a detour. Nothing is merged: the vendor page shows
    every recorded position, and a source that hid one of them would answer the
    question differently.

    `mit_bild=False` leaves the picture fields out. A recipe's source list stays
    compact and renders no picture, so its pages carry no unused map data.
    """
    out = {}
    for ident, page in (pages or {}).items():
        rows = []
        for place in page.get('places') or []:
            chain = [teil['name'] for teil in place.get('chain') or [] if teil.get('name')]
            row = {'ort': place.get('ort') or None, 'chain': chain,
                   'coords': place.get('coords') or '',
                   'map_url': place.get('map_url'),
                   'travel_url': place.get('travel_url')}
            map_id = karte_aus_ort(place)
            if map_id:
                row['map'] = map_id
            treffer = adler_fuer_ort(place)
            if treffer:
                row['adler_key'] = treffer['area']
            if mit_bild:
                row.update({'map_name': place.get('map_name') or None,
                            'image': place.get('image') or None,
                            'pin_x': place.get('pin_x'),
                            'pin_y': place.get('pin_y')})
            rows.append(row)
        if rows:
            out[ident] = rows
    return out


def beruf_url(lang: str, key: str | None = None) -> str:
    """Profession addresses are 301s to the crafting page: link that directly.

    `/de/beruf/COOK/` answers 301 to `/de/handwerk/rezepte/?beruf=COOK`, and
    the recipe page reads that parameter, so the canonical address is the
    filtered crafting page.
    """
    return app_url(lang, 'handwerk', **({'beruf': key} if key else {}))


def sauber(text) -> str:
    text = re.sub(r'\[[A-Za-z]{1,4}\]', '', str(text or ''))
    return text.strip().casefold()


def symbol(icon, gross=False):
    """Client symbol as an <img>; missing symbols leave nothing behind."""
    if not icon:
        return ''
    size = 32 if gross else 22
    return ('<img class="symbol%s" src="/bild/items/%s.webp" alt="" width="%d" height="%d" '
            'decoding="async">' % (' symbol-gross' if gross else '', icon, size, size))


def coords(lat, lon) -> str:
    return '%.1f°%s, %.1f°%s' % (abs(lat), 'S' if lat < 0 else 'N',
                                 abs(lon), 'W' if lon < 0 else 'E')


def geo_paths(record) -> list[list[str]]:
    """Explicit region → zone → area label paths of a web record."""
    if isinstance(record.get('geo'), list) and record.get('geo'):
        out = []
        for labels in record.get('geo') or []:
            parts = [str(part) for part in (labels or []) if part]
            if parts and parts not in out:
                out.append(parts)
        if out:
            return out
    if isinstance(record.get('gpl'), list) and record.get('gpl'):
        out = []
        for pair in record.get('gpl') or []:
            parts = [str(part) for part in (pair or []) if part]
            if parts and parts not in out:
                out.append(parts)
        if out:
            return out
    f = [str(part) for part in (record.get('f') or []) if part]
    if f:
        return [f]
    fallback = [part for part in (record.get('r'), record.get('z'), record.get('u')) if part]
    return [fallback] if fallback else []


def geo_text(record, separator=' › ') -> str:
    paths = geo_paths(record)
    return separator.join(paths[0]) if paths else ''


class ViewBuilder:
    """Language-wide helpers shared by every entity page type."""

    def __init__(self, lang, model, maps):
        self.lang = lang
        self.w = WORDS[lang]
        self.model = model
        self.maps = {str(key): value for key, value in maps.items()}
        self.quests = {q['i']: q for q in model['quests']}
        self.deeds = {d['i']: d for d in model['deeds']}
        self.items = model['items']
        self.recipes = {row[10]: row for row in model['recipes']}
        self.professions = model['professions']
        self.titles = model['titles']
        self.virtues = model['virtues']
        self.by_name = {}
        for ident, item in self.items.items():
            for name in (item.get('n') or {}).values():
                if name:
                    self.by_name.setdefault(sauber(name), set()).add(ident)

    def name_of(self, kind, value):
        """Display name of a record, the same way the generator picks it."""
        if kind in ('i', 'title', 'virtue'):
            return value.get('name') or klarer_name(
                (value.get('n') or {}).get(self.lang) or (value.get('n') or {}).get('en') or '')
        if kind == 'recipe':
            return value[0]
        if kind == 'p':
            return ((value.get('n') or {}).get(self.lang)
                    or (value.get('n') or {}).get('en') or value.get('id') or '')
        if kind in ('area', 'region', 'f', 'l'):
            return value.get('name') or ''
        return value.get('n') or ''

    # --- links ---------------------------------------------------------
    def item_link(self, name, label=None):
        ids = self.by_name.get(sauber(name), set())
        if len(ids) != 1:
            return None
        ident = next(iter(ids))
        return {'url': route(self.lang, 'i', ident),
                'text': label if label is not None else name}

    def quest_link(self, ident):
        other = self.quests.get(ident)
        if not other:
            return None
        return {'url': route(self.lang, 'q', ident), 'text': other['n']}

    def map_link(self, map_id, name):
        entry = self.maps.get(str(map_id))
        if (not entry or
                re.fullmatch(r'(?:Karte|Map|Carte)\s+\d+', entry.get('name') or '', re.IGNORECASE)):
            return None
        kind = 'region' if entry.get('tier') == 1 else 'area'
        return {'url': route(self.lang, kind, str(map_id)), 'text': name}

    def map_link_for_label(self, label, level='region'):
        """Link a catalogue place name when exactly one game map carries it."""
        matches = []
        for key, entry in self.maps.items():
            if (entry.get('name') or '') != label:
                continue
            is_region = entry.get('tier') == 1
            if (level == 'region') != is_region:
                continue
            link = self.map_link(key, label)
            if link and all(item['url'] != link['url'] for item in matches):
                matches.append(link)
        return matches[0] if len(matches) == 1 else None



def _prozent_text(wert, lang):
    """Client float (0.175) as a localized percentage number (17,5)."""
    try:
        zahl = round(float(wert) * 100, 4)
    except (TypeError, ValueError):
        return ''
    text = ('%.4f' % zahl).rstrip('0').rstrip('.')
    if text in ('', '-0'):
        text = '0'
    return text.replace('.', ',') if lang in ('de', 'fr') else text


def _dauer_text(sekunden, lang):
    try:
        wert = int(sekunden)
    except (TypeError, ValueError):
        return ''
    if wert <= 0:
        return ''
    if wert % 3600 == 0:
        stunden = wert // 3600
        return (texte_i18n.text(lang, 'word.hour_one') if stunden == 1
                else texte_i18n.text(lang, 'word.hours_n') % stunden)
    if wert % 60 == 0:
        minuten = wert // 60
        return (texte_i18n.text(lang, 'detail.minutes_one') if minuten == 1
                else texte_i18n.text(lang, 'detail.minutes_n') % minuten)
    return texte_i18n.text(lang, 'detail.seconds_n') % wert


def _warband_profil_view(builder, profile):
    if not isinstance(profile, dict):
        return None
    w, lang = builder.w, builder.lang
    facts = []
    if profile.get('group'):
        facts.append({'label': texte_i18n.text(lang, 'detail.group'),
                      'text': ' · '.join(profile['group'])})
    if profile.get('repeatable'):
        facts.append({'label': texte_i18n.text(lang, 'detail.repeatable'),
                      'text': w.get('yes', 'Ja')})
    if profile.get('daily'):
        facts.append({'label': w.get('daily', 'Täglich'), 'text': w.get('yes', 'Ja')})
    if profile.get('retry_seconds'):
        facts.append({'label': w.get('cooldown', 'Abklingzeit'),
                      'text': _dauer_text(profile['retry_seconds'], lang)})
    if profile.get('min_level'):
        facts.append({'label': w.get('min_level', 'Benötigt Stufe'),
                      'text': str(profile['min_level'])})
    if profile.get('path'):
        facts.append({'label': texte_i18n.text(lang, 'detail.path'),
                      'text': ' › '.join(profile['path'])})
    if profile.get('places'):
        orte = [coords(ort['lat'], ort['lon']) for ort in profile['places']
                if ort.get('lat') is not None and ort.get('lon') is not None]
        if orte:
            facts.append({'label': texte_i18n.text(lang, 'detail.places'),
                          'text': ' · '.join(orte)})
    ruf = profile.get('reputation') or {}
    if ruf.get('name'):
        ruf_id = str(ruf.get('id') or '')
        link = route(lang, 'f', ruf_id) if ruf_id else None
        if link and ruf_id not in getattr(builder, 'factions', {}):
            link = None
        text = '%s (%s %s)' % (ruf['name'], w.get('level', 'Stufe'), ruf.get('tier'))
        facts.append({'label': w.get('reputation', 'Ruf'),
                      'text': text, **({'url': link} if link else {})})
    loot = []
    for row in profile.get('loot') or []:
        item_id = str(row.get('item') or '').upper()
        hat_seite = item_id in builder.items
        loot.append({
            'name': row.get('name') or item_id,
            'count': row.get('count') or 0,
            'choice': bool(row.get('choice')),
            'url': route(lang, 'i', item_id) if hat_seite else None,
        })
    return {
        'title': profile.get('title') or profile.get('name') or '',
        'name': profile.get('name') or '',
        'description': profile.get('description') or '',
        'facts': facts,
        'loot': loot,
        'loot_label': texte_i18n.text(lang, 'detail.loot'),
    }


def _mission_view(builder, quest):
    mission = quest.get('mission')
    if not isinstance(mission, dict):
        return None
    w, lang = builder.w, builder.lang
    facts = []
    if mission.get('levels'):
        werte = [str(x) for x in mission['levels'] if x is not None]
        if werte:
            facts.append({'label': texte_i18n.text(lang, 'detail.level_range'),
                          'text': ('–'.join(werte) if len(werte) > 1 else werte[0])})
    if mission.get('group_sizes'):
        facts.append({'label': texte_i18n.text(lang, 'detail.group_sizes'),
                      'text': ' / '.join(str(x) for x in mission['group_sizes'])})
    if mission.get('max_players') is not None:
        facts.append({'label': texte_i18n.text(lang, 'detail.max_players'),
                      'text': str(mission['max_players'])})
    if mission.get('difficulty_tiers'):
        facts.append({'label': texte_i18n.text(lang, 'detail.difficulty'),
                      'text': ' / '.join('T%s' % x for x in mission['difficulty_tiers'])})
    if mission.get('delving_eligible'):
        facts.append({'label': texte_i18n.text(lang, 'detail.delving_eligible'),
                      'text': w.get('yes', 'Ja')})
    if mission.get('repeatable'):
        facts.append({'label': texte_i18n.text(lang, 'detail.repeatable'),
                      'text': w.get('yes', 'Ja')})
    if mission.get('daily_reset'):
        facts.append({'label': w.get('daily', 'Täglich'), 'text': w.get('yes', 'Ja')})
    requires = mission.get('requires') or {}
    req = []
    if requires.get('min_level'):
        req.append('%s %s' % (w.get('min_level', 'Benötigt Stufe'), requires['min_level']))
    if requires.get('max_level'):
        req.append(texte_i18n.text(lang, 'detail.max_level') % requires['max_level'])
    if req:
        facts.append({'label': texte_i18n.text(lang, 'detail.requirements'),
                      'text': ' · '.join(req)})
    loot = []
    for row in mission.get('loot') or []:
        item_id = str(row.get('item') or '').upper()
        item_name = row.get('name') or item_id
        prob = row.get('probability')
        extra = ''
        if prob is not None:
            extra = '%s%%' % (str(prob).replace('.', ',') if lang in ('de', 'fr') else str(prob))
        loot.append({
            'name': item_name,
            'probability': extra,
            'url': route(lang, 'i', item_id) if item_id in builder.items else None,
        })
    description = mission.get('description') or ''
    if description.strip() == (quest.get('d') or '').strip():
        description = ''
    return {'description': description, 'facts': facts, 'loot': loot,
            'loot_label': texte_i18n.text(lang, 'detail.loot')}


def _task_view(builder, quest):
    task = quest.get('task')
    if not isinstance(task, dict):
        return None
    w, lang = builder.w, builder.lang
    facts = []
    hand_in = []
    for row in task.get('hand_in') or []:
        item_id = str(row.get('id') or '').upper()
        name = row.get('name') or item_id
        count = row.get('count') or 0
        text = ('%s × %s' % (count, name) if count and count > 1 else name)
        hand_in.append({
            'text': text,
            'url': route(lang, 'i', item_id) if item_id in builder.items else None,
        })
    if hand_in:
        facts.append({'label': texte_i18n.text(lang, 'detail.hand_in'), 'items': hand_in})
    faction = task.get('faction') or {}
    if faction.get('name'):
        fid = str(faction.get('id') or '').upper()
        link = route(lang, 'f', fid) if fid in getattr(builder, 'factions', {}) else None
        text = faction['name']
        if faction.get('tier') is not None:
            text += ' (%s %s)' % (w.get('level', 'Stufe'), faction['tier'])
        row = {'label': texte_i18n.text(lang, 'detail.faction'), 'text': text}
        if link:
            row['url'] = link
        facts.append(row)
    if task.get('level') is not None:
        facts.append({'label': w.get('level', 'Stufe'), 'text': str(task['level'])})
    times = task.get('max_times')
    if times == -1:
        facts.append({'label': texte_i18n.text(lang, 'detail.repeatable'),
                      'text': texte_i18n.text(lang, 'detail.unlimited')})
    elif isinstance(times, int) and times > 0:
        facts.append({'label': texte_i18n.text(lang, 'detail.repeatable'),
                      'text': texte_i18n.text(lang, 'detail.max_times') % times})
    objectives = task.get('objectives') or []
    return {'facts': facts, 'objectives': list(objectives)}


def warband_context(w, lang, quest, warband):
    """Zeile "Kampfgruppe" für den Zusammenhang einer Aufgabe.

    Der Anführer steht bevorzugt als Name der kuratierten Familie (der
    Anführer der Gruppe, nicht der Gegnertitel der Kante); nennt der sichtbare
    Titel ihn nicht oder fehlt die Familie, bleibt die Kante die Rückfallebene.
    Tagesreset und Ruf der Familie sind weitere Einträge derselben Zeile.
    Der Anführer steht nur offen, wenn der sichtbare Titel ihn schon nennt —
    sonst bliebe er eine neue Spoiler-Aussage vor den aufgeklappten Zielen.
    """
    if not warband:
        return []
    eintrag = (warband.get('quests') or {}).get(quest['i']) or {}
    familie = (((warband.get('kuratiert') or {}).get('quests') or {})
               .get(quest['i']) or {})
    if not eintrag and not familie:
        return []
    titel = quest.get('n') or ''
    teile = []
    leiter = familie.get('leiter') or ''
    if leiter and warband['nennt'](titel, leiter):
        teile.append({'url': None,
                      'text': '%s %s' % (w['warband_leader'], leiter)})
    else:
        for gegner in eintrag.get('ziele') or []:
            titel_mob = (warband.get('mobs') or {}).get(gegner) or {}
            name = titel_mob.get(lang) or titel_mob.get('en') or ''
            if name and warband['nennt'](titel, name):
                teile.append({'url': None,
                              'text': '%s %s' % (w['warband_leader'], name)})
                break
    if familie.get('taeglich'):
        teile.append({'url': None, 'text': w['daily']})
    ruf = familie.get('ruf') or {}
    if ruf.get('name'):
        teile.append({'url': None,
                      'text': '%s: %s (%s %s)' % (w['reputation'], ruf['name'],
                                                  w['level'], ruf['stufe'])})
    for tat in eintrag.get('taten') or []:
        name = (warband.get('namen') or {}).get(tat)
        if name:
            teile.append({'url': route(lang, 'd', tat),
                          'text': '%s %s' % (w['warband_deed'], name)})
    return teile

def quest_view(builder: ViewBuilder, quest: dict, givers: list | None = None,
               warband: dict | None = None) -> dict:
    """Everything a quest page prints, already resolved.

    `givers` is the complete list of evidenced bestowers for this quest
    ({'url', 'text'} each), built once per language by `giver_quest_map`.
    """
    w, lang = builder.w, builder.lang
    rel = quest.get('rel') or {}

    chips = []
    if quest.get('l'):
        chips.append('%s %s%s' % (w['level'], quest['l'], ' *' if quest.get('ls') else ''))
    pfad_text = geo_text(quest)
    if pfad_text:
        chips.append(pfad_text)
    elif quest.get('f'):
        chips.append(' › '.join(quest['f']))
    if quest.get('g'):
        chips.append(quest['g'])
    if quest.get('s'):
        chips.append('%s %s' % (len(quest['s']), w['steps_label']))
    if quest.get('rw'):
        chips.append('%s %s' % (len(quest['rw']), w['rewards']))
    if quest.get('dy'):
        chips.append(w['daily'])
    if quest.get('rp') == -1:
        chips.append(w['repeat'])
    if quest.get('lp'):
        chips.append('%s %s' % (w['points'], quest['lp']))

    area_trail = []
    fk = quest.get('fk') or []
    geo_pfade = geo_paths(quest)
    if quest.get('geo') and geo_pfade:
        for index, name in enumerate(geo_pfade[0]):
            level = 'region' if index == 0 else 'area'
            link = builder.map_link_for_label(name, level)
            area_trail.append({'text': name, 'url': link['url'] if link else None})
    else:
        for index, name in enumerate(quest.get('f') or []):
            link = None
            if index < len(fk):
                link = builder.map_link(fk[index], name)
            area_trail.append({'text': name, 'url': link['url'] if link else None})

    place = None
    spot = quest.get('gt')
    goals = quest.get('t') or []
    if spot or goals:
        travel_point = spot or (goals[0] if goals else None)
        travel = ''
        if travel_point:
            travel = app_url(lang, 'reise', nach='%.1f%s %.1f%s' % (
                abs(travel_point[1]), 'S' if travel_point[1] < 0 else 'N',
                abs(travel_point[2]), 'W' if travel_point[2] < 0 else 'E'))
        place = {
            'image': None, 'pin_x': None, 'pin_y': None,
            'coords': None, 'points': len(goals) if len(goals) > 1 else 0,
            'map_name': None, 'map_url': None,
            'area_url': None,
            'occurrences_url': None,
            'map_link': app_url(lang, 'karte', id=quest['i']),
            'travel_url': travel,
        }
        if spot:
            map_entry = builder.maps.get(str(spot[0]))
            place['map'] = str(spot[0])
            treffer = adler_fuer_ort({'map': spot[0]})
            if treffer:
                place['adler_key'] = treffer['area']
            place['coords'] = coords(spot[1], spot[2])
            if map_entry and all(map_entry.get(k) is not None
                                 for k in ('north', 'south', 'west', 'east')):
                width = map_entry['east'] - map_entry['west']
                height = map_entry['north'] - map_entry['south']
                if width > 0 and height > 0:
                    place['image'] = map_entry.get('bild')
                    place['pin_x'] = round(min(100.0, max(0.0, (spot[2] - map_entry['west']) / width * 100)), 1)
                    place['pin_y'] = round(min(100.0, max(0.0, (map_entry['north'] - spot[1]) / height * 100)), 1)
            if map_entry:
                place['map_name'] = map_entry.get('name')
                place['map_url'] = app_url(lang, 'karte', id=quest['i'])
                place['area_url'] = route(lang, 'area', spot[0])
                place['occurrences_url'] = app_url(lang, 'karte', vorkarte=spot[0])

    requirements = {'level': quest.get('vl'), 'all': [], 'one': [], 'extra': bool(quest.get('vb'))}
    facts = []
    for key in ('shareable', 'raid', 'contains_instance_quest',
                'can_bestow_inside_instance', 'show_raid_in_journal', 'auto_share'):
        if quest.get(key) and w.get(key):
            facts.append({'label': w[key], 'text': w['yes']})
    if quest.get('pay_to_repeat_cost') and w.get('pay_to_repeat_cost'):
        facts.append({'label': w['pay_to_repeat_cost'],
                      'text': str(quest['pay_to_repeat_cost'])})
    for entry in rel.get('requires') or []:
        requirements['all'].append({'url': route(lang, 'q', entry['id']), 'text': entry['name']})
    for entry in rel.get('requires_one') or []:
        requirements['one'].append({'url': route(lang, 'q', entry['id']), 'text': entry['name']})

    groups = []
    def gabe(reward):
        art, name = reward[0], reward[1]
        ident = reward[6] if len(reward) > 6 else ''
        amount = reward[4] if len(reward) > 4 else 0
        link = None
        icon = None
        if art in ('i', 'c'):
            entry = builder.items.get(ident) or {}
            icon = entry.get('ic')
            if ident:
                if ident in builder.items:
                    link = {'url': route(lang, 'i', ident), 'text': name}
            else:
                link = builder.item_link(name)
        if link is None:
            link = {'url': None, 'text': name}
        if amount and amount > 1:
            return {'icon': icon,
                    'symbol': None if art in ('i', 'c') else {'t': 'titel', 'v': 'tugend'}.get(art, 'titel'),
                    'url': link['url'], 'text': link['text'], 'qty': int(amount),
                    'eignung': eignung_daten(entry) if art in ('i', 'c') else {}}
        return {'icon': icon, 'symbol': None if art in ('i', 'c') else
                {'t': 'titel', 'v': 'tugend'}.get(art, 'titel'),
                'url': link['url'], 'text': link['text'], 'qty': 0,
                'eignung': eignung_daten(entry) if art in ('i', 'c') else {}}

    fixed = [r for r in quest.get('rw', []) if r[0] == 'i']
    choice = [r for r in quest.get('rw', []) if r[0] == 'c']
    marks = [r for r in quest.get('rw', []) if r[0] not in ('i', 'c')]
    if fixed:
        groups.append({'label': w['sure'], 'items': [gabe(r) for r in fixed]})
    if choice:
        groups.append({'label': w['choice'], 'items': [gabe(r) for r in choice]})
    for art, label in (('t', w.get('titlelabel')), ('v', w.get('virtuelabel')),
                       ('tr', w.get('trait')), ('e', w.get('emote'))):
        group = [r for r in marks if r[0] == art]
        if group:
            groups.append({'label': label or w['rewards'], 'items': [gabe(r) for r in group]})

    required_by = [{'url': route(lang, 'q', entry['id']), 'text': entry['name']}
                   for entry in rel.get('required_by') or []]

    context = []
    for entry in rel.get('previous') or []:
        context.append({'label': w['previous'],
                        'items': [{'url': route(lang, 'q', entry['id']), 'text': entry['name']}],
                        'separator': ' · '})
    for entry in rel.get('next') or []:
        context.append({'label': w['next'],
                        'items': [{'url': route(lang, 'q', entry['id']), 'text': entry['name']}],
                        'separator': ' · '})
    excludes = [{'url': route(lang, 'q', entry['id']), 'text': entry['name']}
                for entry in rel.get('excludes') or []]
    if excludes:
        context.append({'label': w['excludes'], 'items': excludes, 'separator': ' · '})
    if quest.get('g') and rel.get('same_giver'):
        context.append({'label': w['same_giver_label'],
                        'items': [{'url': None,
                                   'text': '%d %s %s' % (rel['same_giver'], w['qlist'], quest['g'])}],
                        'separator': ' · '})
    if rel.get('same_place'):
        context.append({'label': w['same_place_label'],
                        'items': [{'url': None, 'text': '%d %s' % (rel['same_place'], w['qlist'])}],
                        'separator': ' · '})
    gruppe = warband_context(w, lang, quest, warband)
    if gruppe:
        context.append({'label': w['warband'], 'items': gruppe, 'separator': ' · '})
    warband_profil = None
    if warband:
        warband_profil = _warband_profil_view(
            builder,
            ((warband.get('profile') or {}).get('quests') or {}).get(quest['i']))
    middle = (len(context) + 1) // 2
    context_columns = [column for column in (context[:middle], context[middle:]) if column]

    steps = []
    for step in quest.get('s') or []:
        steps.append({'paragraphs': [str(par) for par in step[1]],
                      'objectives': [str(goal[0]) for goal in step[2]]})

    # Ein Text für alle Seiten dieser Art, gebaut aus den Werten, die die
    # Seite ohnehin zeigt (tools/seo.py).
    seo_block = seo.quest(
        lang, name=quest['n'], area=pfad_text or ' › '.join(quest.get('f') or []),
        level=quest.get('l') or '', giver=quest.get('g') or '',
        steps=len(quest.get('s') or []), rewards=len(quest.get('rw') or []))

    crumb_maps = []
    for map_id in fk:
        entry = builder.maps.get(str(map_id))
        name = (entry or {}).get('name') or ''
        # "Karte 268…" is a technical file name, not a place.
        if not name or re.fullmatch(r'Karte \d+', name):
            continue
        link = builder.map_link(map_id, name)
        if link:
            crumb_maps.append(link)

    return {
        'kind': 'q',
        'id': quest['i'],
        'name': quest['n'],
        'icon': 'aufgabe',
        'chips': chips,
        'description': quest.get('d') or '',
        'place': place,
        'giver': ({'url': giver_url(lang, quest['gi']) if quest.get('gi')
                   else app_url(lang, 'suche', q=quest['g']),
                   'text': quest['g']} if quest.get('g') else None),
        # Every evidenced giver, not only the first: the client records all
        # bestowers of a quest and the page names them all.
        'givers': (givers or []) if givers is not None else [],
        'area_trail': area_trail,
        'requirements': requirements,
        'facts': facts,
        'reward_groups': groups,
        # The relation "Wird vorausgesetzt von" is a list in the context
        # section, never part of the rewards. Only IDs travel; the renderer
        # resolves names from the relation shards.
        'related_quests': [entry['url'].strip('/').split('/')[-1] for entry in required_by],
        'related_label': w['required_by'],
        'context_columns': context_columns,
        'steps': steps,
        'mission': _mission_view(builder, quest),
        'task': _task_view(builder, quest),
        'warband_profile': warband_profil,
        'crumb_maps': crumb_maps,
        'seo': seo_block,
    }


def quote_plus(text: str) -> str:
    return urlencode({'q': text})[2:]


# --- deeds -------------------------------------------------------------

# A deed without a type keeps an honest "other deed" instead of a guessed label.
OTHER_DEED = {'de': 'Weitere Tat', 'en': 'Other deed', 'fr': 'Autre prouesse'}
_PSEUDO_DEED = {'Weitere Inhalte', 'Ohne Gebiet', 'More content', 'No region',
                'Autres contenus', 'Sans région'}


def clean_area(deed) -> list:
    return [part for part in deed.get('f') or []
            if part and part not in _PSEUDO_DEED
            and not re.fullmatch(r'(?:Karte|Map|Carte) [0-9]+', str(part))]


def deed_gruppen(deed) -> list:
    """Explicit place groups as [(region, [zones...]), ...]."""
    if 'gpl' in deed or 'reg' in deed or 'zon' in deed:
        groups, order = {}, []
        for pair in deed.get('gpl') or []:
            if not pair:
                continue
            region = pair[0] if len(pair) > 0 else ''
            zone = pair[1] if len(pair) > 1 else ''
            if not region and not zone:
                continue
            if region not in groups:
                groups[region] = []
                order.append(region)
            if zone and zone not in groups[region]:
                groups[region].append(zone)
        if not order:
            for region in deed.get('reg') or []:
                if region:
                    groups[region] = []
                    order.append(region)
        if not order:
            zones = [zone for zone in (deed.get('zon') or []) if zone]
            if zones:
                groups[''] = zones
                order = ['']
        return [(region, groups[region]) for region in order]
    area = clean_area(deed)
    if not area:
        return []
    if len(area) == 1:
        return [(area[0], [])]
    return [(area[0], [area[1]])]


def deed_gebiet_teile(deed, trenner=' · ') -> list:
    geo = deed.get('geo')
    if isinstance(geo, list) and geo:
        groups, order = {}, []
        for labels in geo:
            labels = list(labels or [])
            if not labels or not labels[0]:
                continue
            region = labels[0]
            zone = labels[1] if len(labels) > 1 and labels[1] else ''
            area = labels[2] if len(labels) > 2 and labels[2] else ''
            if region not in groups:
                groups[region] = {'zones': [], 'areas': {}}
                order.append(region)
            zones = groups[region]['zones']
            if zone and zone not in zones:
                zones.append(zone)
            if zone and area:
                areas = groups[region]['areas'].setdefault(zone, [])
                if area not in areas:
                    areas.append(area)
        if order:
            parts = []
            for region in order:
                zones = groups[region]['zones']
                if not zones:
                    parts.append(region)
                    continue
                zone_texte = []
                for zone in zones:
                    areas = groups[region]['areas'].get(zone) or []
                    zone_texte.append(zone + (' (' + ', '.join(areas) + ')' if areas else ''))
                parts.append('%s%s%s' % (region, trenner, ', '.join(zone_texte)))
            return parts
    parts = []
    for region, zones in deed_gruppen(deed):
        if region and zones:
            parts.append('%s%s%s' % (region, trenner, ', '.join(zones)))
        elif region:
            parts.append(region)
        elif zones:
            parts.append(', '.join(zones))
    return parts


def deed_gebiet_text(deed, verbinder=' · ') -> str:
    return verbinder.join(deed_gebiet_teile(deed, verbinder))


def deed_zonen(deed) -> list:
    """Zone names of a deed; legacy records fall back to their cleaned map path."""
    if 'gpl' in deed or 'reg' in deed or 'zon' in deed:
        return [zone for zone in (deed.get('zon') or []) if zone]
    schwerpunkt = clean_area(deed)
    return [schwerpunkt[-1]] if schwerpunkt else []


def deed_index(model) -> dict:
    """Area and category neighbours, resolved once for the whole language."""
    by_area, by_art = {}, {}
    for deed in model['deeds']:
        for zone in deed_zonen(deed):
            by_area.setdefault(zone, []).append(deed)
        if deed.get('a'):
            by_art.setdefault(deed['a'], []).append(deed)
    return {'by_area': by_area, 'by_art': by_art}


def deed_view(builder: ViewBuilder, deed: dict, index: dict, categories: dict | None = None,
              warband: dict | None = None) -> dict:
    w, lang = builder.w, builder.lang
    area = clean_area(deed)
    kind = deed.get('type') or OTHER_DEED[lang]
    gebiet_teile = deed_gebiet_teile(deed, ' · ')
    gebiet_text = ' · '.join(gebiet_teile)

    chips = []
    if deed.get('l'):
        chips.append('%s %s' % (w['level'], deed['l']))
    for teil in gebiet_teile:
        chips.append(teil)
    chips.append(kind)
    if deed.get('s'):
        chips.append(w['steps_one'] if len(deed['s']) == 1 else w['steps_count'] % len(deed['s']))
    if deed.get('rw'):
        chips.append(w['rewards_one'] if len(deed['rw']) == 1 else w['rewards_count'] % len(deed['rw']))
    if deed.get('lp'):
        chips.append('%s %s' % (w['points'], deed['lp']))

    def gabe(art, name, amount=0, ident=''):
        if art in ('i', 'c'):
            item_id = str(ident).upper() if ident else None
            if item_id is None:
                link = builder.item_link(name)
                item_id = None
            entry = builder.items.get(item_id) if item_id else None
            return {'kind': 'item', 'icon': (entry or {}).get('ic'),
                    'url': route(lang, 'i', item_id) if entry else None,
                    'text': name, 'qty': int(amount) if amount and amount > 1 else 0,
                    'eignung': eignung_daten(entry)}
        if art == 't':
            return {'kind': 'title', 'label': w['titlelabel'], 'text': name}
        if art == 'v':
            return {'kind': 'virtue', 'label': w['virtuelabel'], 'text': name}
        label = {'tr': w['trait'], 'e': w['emote']}.get(art, w['rewards'])
        return {'kind': 'plain', 'label': label, 'text': name}

    fixed, choice = [], []
    for reward in deed.get('rw') or []:
        art, name = reward[0], reward[1]
        amount = reward[4] if len(reward) > 4 else 0
        ident = reward[6] if len(reward) > 6 else ''
        (choice if art == 'c' else fixed).append(gabe(art, name, amount, ident))
    if deed.get('lp'):
        fixed.append({'kind': 'plain', 'label': w['points'], 'text': str(deed['lp'])})

    points = deed.get('t') or []
    maps = sorted({str(point[0]) for point in points})
    place = None
    if points:
        place = {'images': [], 'hint': None}
        if len(maps) == 1:
            map_entry = builder.maps.get(maps[0])
            if len(points) == 1 and map_entry and all(
                    map_entry.get(k) is not None for k in ('north', 'south', 'west', 'east')):
                width = map_entry['east'] - map_entry['west']
                height = map_entry['north'] - map_entry['south']
                if width > 0 and height > 0:
                    lat, lon = points[0][1], points[0][2]
                    place['images'].append({
                        'map': maps[0],
                        'pin_x': round(min(100.0, max(0.0, (lon - map_entry['west']) / width * 100)), 1),
                        'pin_y': round(min(100.0, max(0.0, (map_entry['north'] - lat) / height * 100)), 1),
                    })
            if len(points) == 1:
                place['hint'] = coords(points[0][1], points[0][2])
            else:
                place['hint'] = w['points_count'].replace('%s', str(len(points)))
        else:
            place['hint'] = '%s · %s' % (w['points_count'].replace('%s', str(len(points))),
                                         w['maps_count'].replace('%s', str(len(maps))))

    facts = [{'label': w['deed_type'], 'text': kind}]
    if deed.get('vl'):
        facts.append({'label': w['min_level'], 'text': deed['vl']})
    if deed.get('a'):
        facts.append({'label': w['category'], 'text': deed['a']})
    if gebiet_teile:
        facts.append({'label': w['area_label'], 'text': gebiet_text})

    gesehen_area = set()
    more_area = []
    for zone in deed_zonen(deed):
        for d in index['by_area'].get(zone, []):
            if d['i'] != deed['i'] and d['i'] not in gesehen_area:
                gesehen_area.add(d['i'])
                more_area.append(d)
    more_kind = []
    if deed.get('a') and deed['a'] != 'Allgemein':
        more_kind = [d for d in index['by_art'].get(deed['a'], []) if d['i'] != deed['i']]

    steps = [{'paragraphs': [str(par) for par in step[1]],
              'objectives': [str(goal[0]) for goal in step[2]]}
             for step in deed.get('s') or []]

    # Dieselbe Regel wie bei den Aufgaben: Name, Fakten, Nutzen.
    seo_block = seo.deed(
        lang, name=deed['n'], area=deed_gebiet_text(deed, ' › '), kind=kind,
        level=deed.get('l') or '', steps=len(deed.get('s') or []))

    crumb_maps = []
    for map_id in deed.get('fk') or []:
        entry = builder.maps.get(str(map_id))
        name = (entry or {}).get('name') or ''
        if not name or re.fullmatch(r'Karte \d+', name):
            continue
        link = builder.map_link(map_id, name)
        if link:
            crumb_maps.append(link)

    # Context deeds of the same area and of the same kind, deduplicated and
    # complete. The relation component renders and filters them; a capped
    # eight-entry excerpt hid up to 633 related deeds.
    # Only IDs travel in the page model; the renderer resolves names from the
    # relation shards. Full text here would add hundreds of megabytes.
    # The two groups travel separately so the page can offer them as tabs;
    # a deed that stands in both lists counts under the area only.
    area_ids = [entry['i'] for entry in
                sorted(more_area, key=lambda e: e['n'].lower())]
    gesehen = set(area_ids)
    kind_ids = [entry['i'] for entry in
                sorted(more_kind, key=lambda e: e['n'].lower())
                if entry['i'] not in gesehen]

    warband_quests = []
    if warband:
        for quest_id in (warband.get('deeds') or {}).get(deed['i'], {}).get('quests') or []:
            name = (warband.get('namen') or {}).get(quest_id)
            if name:
                warband_quests.append({'url': route(lang, 'q', quest_id), 'text': name})
    warband_profil = None
    if warband:
        warband_profil = _warband_profil_view(
            builder,
            ((warband.get('profile') or {}).get('deeds') or {}).get(deed['i']))

    return {
        'kind': 'd',
        'id': deed['i'],
        'name': deed['n'],
        'icon': 'tat',
        'warband_quests': warband_quests,
        'warband_label': w['warbands'],
        'warband_profile': warband_profil,
        'chips': chips,
        'description': deed.get('d') or '',
        'map_link': app_url(lang, 'taten', id=deed['i']),
        'place': place,
        'facts': facts,
        'rewards_fixed': fixed,
        'rewards_choice': choice,
        'related_area': area_ids,
        'related_kind': kind_ids,
        'related_area_label': {'de': 'Gleiches Gebiet', 'en': 'Same area',
                               'fr': 'Même zone'}[lang],
        'related_kind_label': {'de': 'Gleiche Kategorie', 'en': 'Same category',
                               'fr': 'Même catégorie'}[lang],
        'related_label': {'de': 'Zusammenhang', 'en': 'Context', 'fr': 'Contexte'}[lang],
        'steps': steps,
        'crumb_maps': crumb_maps,
        'seo': seo_block,
    }


# --- titles and virtues ------------------------------------------------

def honor_view(builder: ViewBuilder, art: str, entry: dict) -> dict:
    """Title or virtue page: what it is and which deeds award it."""
    w, lang = builder.w, builder.lang
    name = entry.get('name') or ''
    # The index falls back to English when the language's own award row is
    # missing (a name that only the English export spells alike); the page
    # follows that so it never hides a source the list already counts.
    rows = (entry.get('q') or {}).get(lang) or (entry.get('q') or {}).get('en') or []
    sources = []
    for row in rows:
        kind, qid, qname = row[0], row[1], row[2]
        zone = row[3] if len(row) > 3 else ''
        region = row[4] if len(row) > 4 else ''
        sort = row[5] if len(row) > 5 else ''
        extra = ' · '.join(part for part in (sort, region, zone) if part)
        reference = None
        stufe = ''
        if kind == 'q':
            reference = route(lang, 'q', qid) if qid in builder.quests else app_url(lang, 'karte', id=qid)
            stufe = (builder.quests.get(qid) or {}).get('l') or ''
        elif kind == 'd':
            reference = route(lang, 'd', qid) if qid in builder.deeds else app_url(lang, 'taten', id=qid)
            stufe = (builder.deeds.get(qid) or {}).get('l') or ''
        # The kind keeps the two source lists apart; the level lets the row
        # read like every other result row.
        sources.append({'url': reference, 'text': qname, 'extra': extra,
                        'kind': kind, 'level': stufe})
    from titelarten import label as titelart
    arten = [titelart(kind, lang) for kind in (entry.get('k') or [])]
    vorlagen = entry.get('tpl') or {}
    vorlage = (vorlagen.get(lang) or vorlagen.get('en')
               or vorlagen.get('de') or '') if isinstance(vorlagen, dict) else ''
    rang_text = vorlage or name
    page = {
        'kind': art,
        'id': entry.get('i') or entry.get('id') or '',
        'name': name,
        'icon': 'titel' if art == 'title' else 'tugend',
        'categories': [wert for wert in arten if wert],
        'sources': sources,
        'ranked': bool(re.search(r'\bRANK\b|\bNAME\b|\bSURNAME\b', rang_text)),
        'seo': seo.honor(lang, name=name, art=art, sources=sources),
    }
    if art == 'title':
        if entry.get('pl') in ('before', 'after'):
            page['placement'] = entry['pl']
        if vorlage:
            page['template'] = vorlage
    else:
        beschreibung = entry.get('d') or {}
        if isinstance(beschreibung, dict):
            text = (beschreibung.get(lang) or beschreibung.get('en')
                    or beschreibung.get('de') or '')
            if text:
                page['description'] = text
        if entry.get('mr') is not None:
            page['max_rank'] = entry['mr']
        if entry.get('ml') is not None:
            page['min_level'] = entry['ml']
        if entry.get('ic') is not None:
            page['symbol'] = entry['ic']
    return page


# --- Fraktionen und Landmarken -----------------------------------------

def faction_view(builder: ViewBuilder, entry: dict) -> dict:
    """Faction page: description, tier ladder and what earns reputation.

    The import already knows each character's standing; the page itself stays
    static and names only the sources, so it reads the same with and without a
    game state.
    """
    w, lang = builder.w, builder.lang
    name = entry.get('name') or ''
    unten = int(entry.get('min') or 1)
    oben = int(entry.get('max') or unten)
    tiers = entry.get('tiers') or {}
    stufen = []
    for nummer in range(unten, oben + 1):
        # A step whose export name is a developer marker is not in `tiers` at
        # all, so it leaves no row here. The remaining steps keep their own
        # number: a gap in the ladder is intended, never a renumbering.
        if tiers and str(nummer) not in tiers:
            continue
        label = (tiers.get(str(nummer)) or {}).get(lang) or ''
        stufen.append({'nr': nummer, 'name': label})

    gruppen: dict[str, dict] = {}
    for quelle in entry.get('sources') or []:
        art, ident = quelle.get('kind'), quelle.get('id')
        # In ruf-quellen-<sprache>.js is q a quest and t a DEED, not a title.
        if art in ('q', 't') and ident in builder.quests:
            ziel = route(lang, 'q', ident)
        elif art in ('t', 'd') and ident in builder.deeds:
            ziel = route(lang, 'd', ident)
        elif art == 'i' and ident in builder.items:
            ziel = route(lang, 'i', ident)
        else:
            ziel = None
        gruppe = gruppen.setdefault('q' if art == 'q' else 't', {'kind': art, 'entries': []})
        stufe = quelle.get('level') or 0
        staerke = quelle.get('strength') or 0
        gruppe['entries'].append({
            'url': ziel, 'text': quelle.get('name') or '',
            'extra': quelle.get('place') or '',
            'level': stufe if 0 < stufe < 1000 else None,
            'strength': staerke if 1 <= staerke <= 6 else None,
            'bar': '▮' * staerke if 1 <= staerke <= 6 else '',
        })

    modifier = entry.get('modifier') or {}
    modifier_view = None
    if isinstance(modifier, dict) and modifier.get('tiers'):
        stufen_bonus = []
        for row in modifier.get('tiers') or []:
            if not isinstance(row, dict):
                continue
            bonus = _prozent_text(row.get('modifier'), lang)
            if not bonus:
                continue
            stufen_bonus.append({
                'tier': row.get('tier'),
                'bonus': bonus,
                'text': texte_i18n.text(lang, 'detail.bonus_tier')
                        % (row.get('tier'), bonus),
            })
        if stufen_bonus:
            modifier_view = {
                'name': (modifier.get('name') or {}).get(lang)
                        or (modifier.get('name') or {}).get('en') or '',
                'description': (modifier.get('desc') or {}).get(lang)
                               or (modifier.get('desc') or {}).get('en') or '',
                'vip_exclusive': bool(modifier.get('vip_exclusive')),
                'tiers': stufen_bonus,
            }
    return {
        'kind': 'f',
        'id': entry.get('id') or '',
        'name': name,
        'icon': 'fraktion',
        'description': entry.get('desc') or '',
        'paragraphs': [absatz.strip() for absatz in (entry.get('desc') or '').split('\n\n')
                       if absatz.strip()],
        'tiers': stufen,
        'start': entry.get('start'),
        'modifier': modifier_view,
        'groups': [gruppen[key] for key in ('q', 't') if key in gruppen],
        'total': sum(len(gruppe['entries']) for gruppe in gruppen.values()),
        'stand_url': app_url(lang, 'ruf'),
        'seo': seo.faction(lang, name=name, tiers=len(stufen),
                           sources=sum(len(gruppe['entries']) for gruppe in gruppen.values())),
    }


def landmark_view(builder: ViewBuilder, entry: dict) -> dict:
    """Landmark page: the spot on its map and the quests that lead there."""
    w, lang = builder.w, builder.lang
    name = entry.get('name') or ''
    karte = builder.maps.get(str(entry.get('map')))
    ort = {'image': None, 'pin_x': None, 'pin_y': None,
           'map_name': None, 'map_url': None, 'region': None, 'coords': None}
    if karte:
        ort['map_name'] = karte.get('name')
        ort['map'] = str(entry.get('map'))
        treffer = adler_fuer_ort({'map': entry.get('map')})
        if treffer:
            ort['adler_key'] = treffer['area']
        ort['image'] = karte.get('bild')
        map_page = builder.map_link(entry.get('map'), karte.get('name') or '')
        ort['map_url'] = map_page['url'] if map_page else None
        eltern = builder.maps.get(str(karte.get('eltern')))
        if eltern:
            ort['region'] = builder.map_link(eltern.get('idx'), eltern.get('name') or '')
        if entry.get('lat') is not None and entry.get('lon') is not None:
            breite = karte['east'] - karte['west']
            hoehe = karte['north'] - karte['south']
            if breite > 0 and hoehe > 0:
                ort['pin_x'] = round(min(100.0, max(0.0, (entry['lon'] - karte['west']) / breite * 100)), 1)
                ort['pin_y'] = round(min(100.0, max(0.0, (karte['north'] - entry['lat']) / hoehe * 100)), 1)
                ort['coords'] = coords(entry['lat'], entry['lon'])

    # Landblock room/area names are authoritative for places without a
    # landscape map. Keep the existing map hierarchy for landscape places.
    place_name = ((entry.get('ort') or {}).get(lang)
                  if isinstance(entry.get('ort'), dict) else entry.get('ort'))
    if entry.get('map') is not None:
        place_name = None
    chain = []
    if entry.get('map') is None:
        for part in entry.get('kette') or []:
            names = part.get('name') or {}
            text = names.get(lang) if isinstance(names, dict) else names
            text = text or ''
            if not text:
                continue
            map_id = part.get('map')
            linked = builder.map_link(map_id, text) if map_id else None
            chain.append({
                'text': text,
                'url': linked['url'] if linked else None,
            })
        if entry.get('bild'):
            ort['image'] = entry['bild']
            ort['pin_x'] = entry.get('pin_x')
            ort['pin_y'] = entry.get('pin_y')
        if entry.get('lat') is not None and entry.get('lon') is not None:
            ort['coords'] = coords(entry['lat'], entry['lon'])
        ort['map_name'] = None
        ort['map_url'] = None

    ziele = []
    for ident in entry.get('targets') or []:
        if ident in builder.quests:
            quest = builder.quests[ident]
            ziele.append({'url': route(lang, 'q', ident), 'text': quest['n'], 'art': 'q',
                          'level': quest.get('l') or ''})
        elif ident in builder.deeds:
            deed = builder.deeds[ident]
            ziele.append({'url': route(lang, 'd', ident), 'text': deed['n'], 'art': 'd',
                          'level': deed.get('l') or ''})

    # A landmark page also carries the other landmarks on its assigned map.
    # The browser loads this map-focused view lazily, so the page model stays
    # small and no coordinates are copied into every landmark shard.
    map_view = None
    if karte and entry.get('map'):
        bounds = [karte.get('north'), karte.get('west'),
                  karte.get('south'), karte.get('east')]
        if (all(value is not None for value in bounds)
                and float(bounds[0]) != float(bounds[2])
                and float(bounds[1]) != float(bounds[3])):
            siblings = []
            for other_id, other in getattr(builder, 'landmarks', {}).items():
                if str(other.get('map') or '') != str(entry.get('map')):
                    continue
                if other.get('lat') is None or other.get('lon') is None:
                    continue
                siblings.append({
                    'id': other_id,
                    'url': route(lang, 'l', other_id),
                    'name': ((other.get('name') or {}).get(lang)
                             if isinstance(other.get('name'), dict) else other.get('name', '')),
                    'x': round((float(other['lon']) - float(bounds[1]))
                               / (float(bounds[3]) - float(bounds[1])) * 100, 3),
                    'y': round((float(bounds[0]) - float(other['lat']))
                               / (float(bounds[0]) - float(bounds[2])) * 100, 3),
                })
            if siblings:
                map_view = {
                    'id': str(entry['map']),
                    'name': karte.get('name') or '',
                    'image': (str(Path(karte.get('bild') or '').with_suffix('.webp').name)
                              if karte.get('bild') else ''),
                    'terrain': ('/gelaende/%s/gross/%s.webp'
                                % (getattr(builder, 'terrain_version', ''), entry['map'])
                                if (getattr(builder, 'terrain_version', '')
                                    and (getattr(builder, 'terrain_root', Path())
                                         / getattr(builder, 'terrain_version', '')
                                         / 'gross' / (str(entry['map']) + '.webp')).is_file())
                                else ''),
                    'bounds': bounds,
                    'points': sorted(siblings, key=lambda row: (row['name'].casefold(), row['id'])),
                }

    placements = []
    seen_places = set()
    for platz in entry.get('placements') or []:
        if platz.get('lat') is None or platz.get('lon') is None:
            continue
        schluessel = (platz.get('map'), round(float(platz['lat']), 5),
                      round(float(platz['lon']), 5))
        if schluessel in seen_places:
            continue
        seen_places.add(schluessel)
        karte_p = builder.maps.get(str(platz.get('map'))) if platz.get('map') is not None else None
        map_name = (karte_p or {}).get('name') or None
        map_link_p = builder.map_link(platz.get('map'), map_name or '') if karte_p else None
        placements.append({
            'coords': coords(float(platz['lat']), float(platz['lon'])),
            'map_name': map_name,
            'map_url': map_link_p['url'] if map_link_p else None,
        })

    return {
        'kind': 'l',
        'id': entry.get('id') or '',
        'name': name,
        'icon': 'landmarke',
        'place': ort,
        'place_name': place_name,
        'place_chain': chain,
        'placements': placements,
        'placement_count': len(placements),
        'landmark_map': map_view,
        'quests': ziele,
        # Open the map at this area, not at the overview: `vorkarte` is the
        # map id the app already understands (it preselects the area).
        'map_link': (
            app_url(lang, 'karte', vorkarte=entry['map'],
                    punkt='%.5f,%.5f' % (entry['lat'], entry['lon']), name=name)
            if entry.get('map') and entry.get('lat') is not None and entry.get('lon') is not None
            else app_url(lang, 'karte', vorkarte=entry['map'])
            if entry.get('map') else None),
        'seo': seo.landmark(lang, name=name, area=ort.get('map_name') or '',
                            region=(ort.get('region') or {}).get('text') or '',
                            quests=len(ziele)),
    }


# --- recipes -----------------------------------------------------------

def dauer_abklingzeit(seconds, w):
    """Seconds as typed days and hours for a recipe cooldown.

    The catalogue values are whole hours (18 h, 2 d 18 h, 6 d 18 h). Any
    value that does not divide into hours stays a plain second count instead
    of being rounded into an invented duration.
    """
    try:
        seconds = int(seconds)
    except (TypeError, ValueError):
        return None
    if seconds <= 0:
        return None
    if seconds % 3600:
        return '%s s' % seconds
    tage, stunden = divmod(seconds // 3600, 24)
    teile = []
    if tage:
        teile.append(w['day_one'] if tage == 1 else w['days_n'] % tage)
    if stunden:
        teile.append(w['hour_one'] if stunden == 1 else w['hours_n'] % stunden)
    return ' '.join(teile)


def recipe_view(builder: ViewBuilder, row: list, ohne_herkunft=None,
                sources=None, vendor_names=None, vendor_ids=None,
                vendor_places=None) -> dict:
    """One recipe page. `ohne_herkunft` names item ids whose page answers
    neither "Vorkommen" nor "Woher"; their ingredient link carries no toggle.

    `sources` is the recipe's own provenance (vendor, barter). It belongs to
    this page, not to every item the recipe can produce. `row[20]` carries all
    result variants the client lists for the recipe.
    """
    w, lang = builder.w, builder.lang
    profession = row[9]
    entry = builder.professions.get(profession) or {}
    profession_name = ((entry.get('n') or {}).get(lang)
                       or (entry.get('n') or {}).get('en') or profession)
    leer = ohne_herkunft or set()

    def part(item_part, optional=False):
        name = item_part[0]
        amount = item_part[1]
        icon_index, id_index = (3, 4) if optional else (2, 3)
        icon = item_part[icon_index] if len(item_part) > icon_index else None
        identifier = item_part[id_index] if len(item_part) > id_index else None
        link = builder.item_link(name)
        return {'icon': icon, 'amount': amount, 'text': name,
                'herkunft': str(identifier) not in leer if identifier else True,
                'url': route(lang, 'i', identifier) if identifier and identifier in builder.items
                else (link['url'] if link else None)}

    ingredients = [part(entry) for entry in row[6]]
    optional = []
    for entry in row[7]:
        item = part(entry, optional=True)
        if len(entry) > 2 and entry[2]:
            item['chance'] = round(entry[2] * 100, 2)
        optional.append(item)

    results = []
    for variant in (row[20] if len(row) > 20 and row[20] else []):
        if not variant or not variant[0] or variant[0] not in builder.items:
            continue
        results.append({'id': variant[0], 'name': variant[1],
                        'level': variant[2] or None,
                        'symbol': variant[3] if len(variant) > 3 else None,
                        'eignung': eignung_daten(builder.items.get(variant[0])),
                        'url': route(lang, 'i', variant[0])})
    if not results:
        for ident in (row[18] if len(row) > 18 else None,
                      row[19] if len(row) > 19 else None):
            if ident and ident in builder.items:
                results.append({'id': ident,
                                'name': builder_name(builder, builder.items[ident]),
                                'level': builder.items[ident].get('l') or None,
                                'eignung': eignung_daten(builder.items.get(ident)),
                                'symbol': row[16] if ident == row[18] else row[17],
                                'url': route(lang, 'i', ident)})

    def vendor_key(raw):
        text = str(raw or '').strip()
        return '%08X' % (int(text) & 0xffffffff) if text.isdigit() else text.upper()
    provenance = []
    vendor_entries = []
    barter_entries = []
    barter_sources = []
    names = vendor_names or {}
    known = vendor_ids or set()
    for source in sources or []:
        ident = vendor_key(source.get('id'))
        vendor = names.get(ident) or {}
        source_name = (vendor.get(lang) or vendor.get('en') or vendor.get('de')
                       or source.get('name') or ident)
        # Placeholder counter or placeholder barter list: no source row.
        if ist_platzhalter(source_name) or ist_platzhalter(source.get('gebiet')):
            continue
        url = vendor_url(lang, ident) if ident in known else ''
        places = (vendor_places or {}).get(ident, [])
        provenance.append({
            'id': ident,
            'name': source_name,
            'label': w['source_vendors'] if source.get('art') == 'haendler'
                     else w['source_barters'],
            'url': url,
            'map_places': places,
        })
        if source.get('art') == 'haendler':
            vendor_entries.append({'id': ident, 'text': source_name,
                                   'url': url, 'map_places': places})
        else:
            # A barter source is its own group: the two lists ask different
            # questions and the shared filter adapters differ, so they stay
            # apart exactly as on an item page.
            barter_entries.append({'id': ident, 'name': source_name,
                                   'text': source_name,
                                   'extra': source.get('gebiet') or '',
                                   'url': url, 'map_places': places})
            barter_sources.append({'id': ident, 'name': source_name,
                                   'area': source.get('gebiet') or ''})
    # Up to five sources the page lists them directly (with "Wo"); from six
    # the shared filter list takes over, as on every other relation list.
    source_groups = []
    if vendor_entries:
        source_groups.append({'label': w['source_vendors'], 'art': 'vendor',
                              'entries': vendor_entries})
    if barter_entries:
        source_groups.append({'label': w['source_barters'], 'art': 'barter',
                              'entries': barter_entries})

    return {
        'kind': 'recipe',
        'id': row[10],
        'name': row[0],
        'icon': 'rezept',
        'symbol': row[16] if len(row) > 16 else None,
        'profession': {'url': beruf_url(lang, profession), 'text': profession_name},
        'profession_key': profession,
        'tier': row[4],
        'category': row[5],
        'level': row[2] or None,
        'ingredients': ingredients,
        'optional': optional,
        'results': results,
        'sources': provenance,
        'source_groups': source_groups,
        'barter_sources': barter_sources,
        'critical': row[8] or '',
        'critical_id': row[19] if len(row) > 19 and row[19] else None,
        'critical_symbol': row[17] if len(row) > 17 else None,
        'chance': row[12] if len(row) > 12 and row[12] else None,
        # The generator prints the stored float as-is ("7.0 s").
        'time': str(row[13]) if len(row) > 13 and row[13] else None,
        # 2026-12-15 catalogue fields; None on an older web data stand.
        'xp': row[22] if len(row) > 22 and row[22] is not None else None,
        'guild': row[23] if len(row) > 23 and row[23] is not None else None,
        'one_time': row[24] if len(row) > 24 and row[24] is not None else None,
        'facility': row[25] if len(row) > 25 and row[25] else None,
        'cooldown': (row[26] if len(row) > 26 and row[26] is not None else None),
        'cooldown_text': (dauer_abklingzeit(row[26], w)
                          if len(row) > 26 and row[26] is not None else None),
        'craft_url': app_url(lang, 'handwerk'),
        'crumb_profession': {'text': profession_name, 'url': beruf_url(lang, profession)},
        'seo': seo.recipe(lang, name=row[0], profession=profession_name,
                          tier=row[4] or '', level=row[2] or '',
                          ingredients=len(ingredients)),
    }


# --- areas, regions and professions ------------------------------------

PAGE_SIZE = 200


def members_index(builder: ViewBuilder, model: dict) -> dict:
    """Entities per map, for the area pages.

    Items belong to a map through the quest or deed that awards them, exactly
    as the static generator derived it.
    """
    members = {kind: {} for kind in ('q', 'd', 'i')}
    for kind, rows in (('q', builder.quests), ('d', builder.deeds)):
        for ident, entry in rows.items():
            for map_id in set(entry.get('fk') or []):
                members[kind].setdefault(map_id, []).append((ident, entry))
    for ident, item in builder.items.items():
        map_ids = set()
        for source in item.get('quellen') or []:
            entry = (builder.quests if source[0] == 'q' else builder.deeds).get(source[1])
            if entry:
                map_ids.update(entry.get('fk') or [])
        for map_id in map_ids:
            members['i'].setdefault(map_id, []).append((ident, item))
    return members


def area_view(builder: ViewBuilder, entry: dict, kind: str, members: dict) -> dict:
    w, lang = builder.w, builder.lang
    ident = str(entry.get('idx'))
    body_children = [(str(m.get('idx')), m) for m in builder.maps.values()
                     if m.get('eltern') == entry.get('idx')]
    parent = builder.maps.get(str(entry.get('eltern'))) if entry.get('eltern') else None

    parent_link = None
    if parent:
        parent_link = builder.map_link(parent.get('idx'), parent.get('name') or '')

    sections = []
    # Full member lists for the interactive tabs; the page carries them once so
    # the browser filters the whole area, not only the rendered excerpt.
    komplett = {}
    for member_kind in ('q', 'd', 'i'):
        rows = members[member_kind].get(entry.get('idx')) or members[member_kind].get(ident) or []
        rows = sorted(rows, key=lambda row: schluessel(builder.name_of(member_kind, row[1])))
        komplett[member_kind] = [[str(row[0]), builder.name_of(member_kind, row[1]),
                                  row[1].get('ic') if member_kind == 'i' else None]
                                 for row in rows]
        if not rows:
            continue
        sections.append({
            'kind': member_kind,
            'title': w[member_kind + 'list'],
            'count': len(rows),
            'entries': [{'url': route(lang, member_kind, row[0]),
                         'text': builder.name_of(member_kind, row[1]),
                         # Item rows carry the client symbol, like every list.
                         'icon': row[1].get('ic') if member_kind == 'i' else None}
                        for row in rows[:PAGE_SIZE]],
            'excerpt': len(rows) > PAGE_SIZE,
        })

    counts = {row['kind']: row['count'] for row in sections}
    if kind == 'region':
        # Eine Region trägt keine eigenen Listen; die Gebiete darunter tun es.
        for member_kind in ('q', 'd', 'i'):
            if member_kind in counts:
                continue
            counts[member_kind] = sum(
                len(members[member_kind].get(child.get('idx'))
                    or members[member_kind].get(str(child.get('idx'))) or [])
                for _child_id, child in body_children)
    seo_block = (seo.region(lang, name=entry.get('name') or '',
                            areas=len(body_children), quests=counts.get('q', 0),
                            deeds=counts.get('d', 0))
                 if kind == 'region' else
                 seo.area(lang, name=entry.get('name') or '',
                          parent=(parent_link or {}).get('text') or '',
                          quests=counts.get('q', 0), deeds=counts.get('d', 0),
                          items=counts.get('i', 0)))

    return {
        'kind': kind,
        'id': ident,
        'name': entry.get('name') or '',
        'icon': 'region' if kind == 'region' else 'gebiet',
        # The map of this area at the top of the page, and the button below it
        # opens the map app with this area preselected.
        'image': entry.get('bild') or None,
        'map_url': app_url(lang, 'karte', vorkarte=ident),
        'parent': parent_link,
        'children': [{'url': route(lang, 'area', key), 'text': value.get('name') or ''}
                     for key, value in sorted(body_children, key=lambda row: schluessel(row[1].get('name') or ''))],
        'children_title': w['arealist'],
        'sections': sections,
        'members': komplett,
        'seo': seo_block,
    }


def profession_view(builder: ViewBuilder, key: str, entry: dict, recipes: list,
                    guide: dict | None = None) -> dict:
    w, lang = builder.w, builder.lang
    tiers = sorted({row[11] for _ident, row in recipes})
    groups = []
    for tier in tiers:
        group = [(ident, row) for ident, row in recipes if row[11] == tier]
        groups.append({
            'title': group[0][1][4],
            'entries': [{'url': route(lang, 'recipe', ident), 'text': row[0]}
                        for ident, row in sorted(group, key=lambda row: schluessel(row[1][0]))],
        })
    levels = [row[2] for _ident, row in recipes if row[2]]
    seo_block = seo.profession(lang, name=entry.get('name') or key, recipes=len(recipes),
                               low=min(levels) if levels else '',
                               high=max(levels) if levels else '')
    guide = guide or {}
    tier_line = ', '.join('%s (%d)' % (tier.get('name') or tier.get('nr'), tier.get('count') or 0)
                          for tier in guide.get('tiers') or [])
    return {
        'kind': 'p',
        'id': key,
        'name': entry.get('name') or key,
        'icon': 'beruf',
        'craft_url': beruf_url(lang, key),
        'description': guide.get('description') or '',
        'recipes': guide.get('recipes') or 0,
        'tier_line': tier_line,
        'groups': groups,
        'seo': seo_block,
    }


# --- items -------------------------------------------------------------

QUALITY_BY_KEY = {1: 'LEGENDARY', 2: 'RARE', 3: 'INCOMPARABLE', 4: 'UNCOMMON', 5: 'COMMON'}
QUALITY_NUMBER = {'COMMON': 1, 'UNCOMMON': 2, 'RARE': 3, 'INCOMPARABLE': 4, 'LEGENDARY': 5}


def tausch_index(daten: dict | None) -> dict:
    """Ware → ihre Tauschzeilen (Händler, Liste, Preis).

    Liest `daten/tauschwaren.json`: ein Profil nennt seine Händler, die
    Angebote tragen den Preis als Zeilen mit Name und Menge. Ein Kurvenpreis
    hat keine Menge (`qty: null`); die Seite schreibt dann „steigt mit Stufe“.
    """
    if not daten:
        return {}
    index = {}
    for pid, profile in (daten.get('profiles') or {}).items():
        vendors = [row.get('id') for row in profile.get('vendors') or [] if row.get('id')]
        for angebot in profile.get('offers') or []:
            give = angebot.get('give') or []
            for ware in angebot.get('receive') or []:
                for vendor_id in vendors:
                    index.setdefault(ware.get('i'), []).append({
                        'vendor': str(vendor_id).upper(),
                        'profile': pid,
                        'give': give,
                        'menge': ware.get('qty'),
                    })
    return index


class ItemContext:
    """Everything the item pages need beyond the item record itself."""

    def __init__(self, builder: ViewBuilder, details: dict, sets: dict, labels: dict,
                 typen: dict, vorkommen: dict, boni: dict, boni_labels: dict,
                 referenz: dict, full: dict | None = None, damage_types: dict | None = None,
                 vendor_ids: set | None = None, tausch: dict | None = None,
                 vendor_names: dict | None = None, barter: dict | None = None,
                 skalierung: dict | None = None, werte_tabelle: dict | None = None,
                 catalog_sources: dict | None = None,
                 variant_groups: dict | None = None,
                 hobbys: dict | None = None):
        self.builder = builder
        self.details = details
        self.sets = sets
        self.labels = labels
        self.typen = typen
        self.vorkommen = vorkommen
        self.boni = boni
        self.boni_labels = boni_labels
        self.referenz = referenz
        self.full = full or {}
        self.damage_types = damage_types or {}
        # Only an id with a vendor page may become a link on an item page.
        self.vendor_ids = {str(v).upper() for v in (vendor_ids or ())}
        self.vendor_names = {str(k).upper(): v for k, v in (vendor_names or {}).items()}
        self.catalog_sources = catalog_sources or {}
        # Hobby find areas: item id -> rows from tools/build_hobbys.py.
        self.hobbys = (hobbys or {}).get('item_sources') or {}
        self.hobby_names = {entry.get('key'): entry.get('name')
                            for entry in ((hobbys or {}).get('hobbys') or {}).values()}
        self.variant_members = {}
        for representative, members in (variant_groups or {}).items():
            available = sorted({str(member).upper() for member in members
                                if str(member).upper() in builder.items})
            if len(available) > 1:
                for member in available:
                    self.variant_members[member] = available
        # Tauschpreise stehen in daten/tauschwaren.json; sie gehören zur Ware,
        # nicht zur Liste, deshalb ein Index Ware → Zeilen.
        self.tausch = tausch_index(tausch)
        self.barter = barter or {}
        # Resource kinds with a recorded spot get a detail page.
        gesehen = set()
        for _zone, zaehlungen in (vorkommen or {}).get('m') or []:
            for nummer, _anzahl in zaehlungen:
                if 0 <= int(nummer) < len(vorkommen.get('k') or []):
                    gesehen.add(str(vorkommen['k'][int(nummer)][0]))
        self.vorkommen_ids = {'%08X' % (int(art) & 0xffffffff) for art in gesehen}
        self.tausch_profiles = (tausch or {}).get('profiles') or {}
        # Für den Vergleich auf der Gegenstandsseite: die Skalierungskurve des
        # Stücks (Charakterstufe → Gegenstandsstufe) und die Wertekurven.
        self.skalierung = {str(k): v for k, v in (skalierung or {}).items()}
        self.werte_tabelle = werte_tabelle or {}
        self.by_name = {}
        for ident, item in builder.items.items():
            name = sauber(builder_name(builder, item))
            if name:
                self.by_name.setdefault(name, []).append((ident, item))
        self.orte, self.index, self.resource_names = self._resource_places()

    def _resource_places(self):
        areas = {str(row[0]): row for row in self.vorkommen.get('g') or []}
        places = {}
        for area_id, pairs in self.vorkommen.get('m') or []:
            area = areas.get(str(area_id))
            if not area:
                continue
            for pair in pairs:
                if not pair:
                    continue
                places.setdefault(str(pair[0]), []).append(
                    [area[1], area[2], pair[1] if len(pair) > 1 else 0,
                     self._map_chain(area[2])])
        # The place table keys its pairs by the position in 'k', zero-based.
        # Numbering from one shifted every item's places to the next family.
        index = {str(row[0]): number for number, row in enumerate(self.vorkommen.get('k') or [])}
        names = {str(row[0]): row[1] for row in self.vorkommen.get('k') or []}
        return places, index, names

    def _map_chain(self, map_id) -> str:
        """Region and landscape of a map, walked up the client's map parents.

        A gathering spot names only its sub-area ("Flutfelsen"). The parent
        chain of the map adds the wider area a player knows ("Rhovanion ›
        Quellen des Langflut"), so the MCP can answer "in which region?" from
        the catalogue instead of guessing.
        """
        parts = []
        seen = set()
        current = self.builder.maps.get(str(map_id))
        while current and str(current.get('idx')) not in seen:
            seen.add(str(current.get('idx')))
            tier = int(current.get('tier') or 0)
            name = current.get('name') or ''
            if name and tier in (1, 2):
                parts.append((tier, name))
            current = self.builder.maps.get(str(current.get('eltern')))
        parts.sort()
        names = [name for _, name in parts]
        if len(names) > 1 and names[0] == names[1]:
            names = names[:1]
        return ' › '.join(names)

    def profession_name(self, key):
        entry = (self.referenz.get('berufe') or {}).get(key) or {}
        names = entry.get('n') or {}
        return names.get(self.builder.lang) or names.get('en') or key or ''

    def label(self, section, key):
        return ((self.typen.get(section) or {}).get(self.builder.lang) or {}).get(key, key or '')

    def stat_name(self, stat_id):
        entry = (self.labels.get(self.builder.lang) or {}).get(str(stat_id))
        if isinstance(entry, list) and entry:
            return str(entry[0]), bool(entry[1])
        return str(stat_id), False

    def quality(self, item, details):
        value = (details or {}).get('quality') or item.get('q')
        if isinstance(value, int):
            value = QUALITY_BY_KEY.get(value)
        return value or ''

    def variants(self, item, ident):
        members = self.variant_members.get(str(ident).upper())
        if members is not None:
            return [(other, self.builder.items[other]) for other in members
                    if other != str(ident).upper()]
        name = sauber(builder_name(self.builder, item))
        return [(other, entry) for other, entry in self.by_name.get(name, [])
                if other != ident]

    def item_facts(self, ident, item, details):
        raw = self.full.get(ident) or {}
        return (details.get('minLevel') or raw.get('min_level') or None,
                details.get('level') or raw.get('item_level') or item.get('l') or None,
                self.quality(item, details) or raw.get('quality') or '')

    def item_values(self, ident, item, details):
        raw = self.full.get(ident) or {}
        values = item.get('w') or {}
        fields = {'armour': 'armour', 'dps': 'dps', 'damage': 'max_damage', 'speed': 'weapon_speed'}
        result = {key: details.get(key) or values.get(key) or raw.get(source)
                  for key, source in fields.items()}
        damage_type = details.get('damageType') or values.get('damageType')
        result['damageType'] = self.damage_types.get(damage_type, damage_type) if damage_type else (
            self.damage_types.get(raw.get('damage_type')))
        return result

    def skalierung_index(self, ident: str) -> int:
        """Die Kurve, die die Charakterstufe auf die Gegenstandsstufe abbildet."""
        try:
            return int(self.skalierung.get(str(ident), -1))
        except (TypeError, ValueError):
            return -1

    def skalierungskurven(self, ident: str) -> list:
        """Die Wertekurven eines skalierbaren Stücks, samt ihrer Progressionen.

        `daten/gegenstand-werte.json` nennt je Gegenstand Wertindex und
        Progressionsindex; erst `keys` und `progressions` machen daraus die
        Namen und Daten, die der Browser auf der Charakterstufe auswertet.
        """
        if not self.werte_tabelle:
            return []
        kurven = (self.werte_tabelle.get('stat_curves') or {}).get(str(ident)) or []
        keys = self.werte_tabelle.get('keys') or []
        daten = self.werte_tabelle.get('progressions') or []
        ergebnis = []
        for wert_index, kurven_index in kurven:
            if not (0 <= wert_index < len(keys)) or not (0 <= kurven_index < len(daten)):
                return []
            ergebnis.append([keys[wert_index], daten[kurven_index]])
        return ergebnis

    def variant_choices(self, ident, item):
        w, lang = self.builder.w, self.builder.lang
        candidates = self.variants(item, ident)
        if not candidates:
            return []
        candidates.append((ident, item))
        groups = {}
        for other, entry in candidates:
            minimum, level, quality = self.item_facts(other, entry, self.details.get(other) or {})
            quality = self.label('quality', quality)
            parts = [f"{w['min_level']} {minimum}" if minimum else '',
                     f"{w['item_level']} {level}" if level else '', quality]
            parts = [part for part in parts if part]
            if parts:
                groups.setdefault(parts[0], []).append((other, minimum, level, parts))
        by_label = {}
        for group in groups.values():
            for other, minimum, level, parts in group:
                label = ' · '.join(parts) if len(group) > 1 else parts[0]
                by_label.setdefault(label, []).append((other, minimum, level))
        choices = []
        for label, group in by_label.items():
            if len(group) != 1:
                continue  # The name and every displayable fact are indistinguishable.
            other, minimum, level = group[0]
            choices.append((minimum or level or 0, level or 0, {'label': label,
                            'url': route(lang, 'i', other), 'active': other == ident}))
        # A single labelled choice does not make a useful variant picker.
        if len(choices) < 2:
            return []
        return [choice for _, _, choice in sorted(choices, key=lambda row: (row[0], row[1], row[2]['url']))]


def eignung_daten(item: dict | None) -> dict:
    """Trager-Voraussetzungen für das Datenattribut an Gabe und Chip.

    Leer, wenn der Gegenstand keine Mindeststufe kennt: dann gibt es nichts zu
    beurteilen und der Browser färbt nicht.
    """
    item = item or {}
    try:
        minimum = int(item.get('ml') or 0)
    except (TypeError, ValueError):
        minimum = 0
    if minimum <= 0:
        return {}
    return {'min': minimum, 'klasse': item.get('rk') or '',
            'volk': item.get('rr') or '', 'armour': item.get('at') or '',
            'waffe': item.get('wt') or '', 'extra': 1 if item.get('ex') else 0,
            'scalable': 1 if item.get('sc') else 0}


def builder_name(builder: ViewBuilder, item: dict) -> str:
    names = item.get('n') or {}
    if item.get('instanztruhe_neu'):
        from itemnamen import sauberer_name
        return sauberer_name(names.get(builder.lang), builder.lang)
    return klarer_name(names.get(builder.lang) or names.get('en') or '')


def item_view(builder: ViewBuilder, ctx: ItemContext, ident: str, item: dict,
              vendor_places: dict | None = None) -> dict:
    w, lang = builder.w, builder.lang
    details = ctx.details.get(ident) or {}
    name = builder_name(builder, item)

    eyebrow = ' · '.join(part for part in (
        ctx.label('slot', (details or {}).get('slot') or item.get('slot') or ''),
        ctx.label('armour' if (details or {}).get('kind') == 'a' else 'weapon',
                  (details or {}).get('subtype') or item.get('sub') or '')) if part)

    chips = []
    min_level, item_level, quality = ctx.item_facts(ident, item, details)
    if quality:
        chips.append({'cls': 'q%d' % QUALITY_NUMBER.get(quality, 0), 'text': ctx.label('quality', quality)})
    if min_level:
        # The chip carries its requirements so the browser can colour it for the
        # imported character: level, class, race, armour/weapon type, further
        # condition, scaling. Without a character nothing is coloured.
        chips.append({'cls': '', 'text': '%s %s' % (w['min_level'], min_level),
                      'eignung': {'min': min_level, 'klasse': item.get('rk') or '',
                                  'volk': item.get('rr') or '',
                                  'armour': item.get('at') or '',
                                  'waffe': item.get('wt') or '',
                                  'extra': 1 if item.get('ex') else 0,
                                  'scalable': 1 if (item.get('sc') or
                                                    (details or {}).get('scalable')) else 0}})
    if item_level and (item_level != min_level or item.get('instanztruhe_neu')):
        chips.append({'cls': '', 'text': '%s %s' % (w['item_level'], item_level)})
    binding = (details or {}).get('binding')
    binding_mode = item.get('bm')
    if binding_mode == 'BOUND_TO_ACCOUNT_ON_ACQUIRE':
        chips.append({'cls': '', 'text': w['bound_account']})
    elif binding_mode == 'BIND_ON_ACQUIRE' or (binding_mode is None and binding == 1):
        chips.append({'cls': '', 'text': w['bound_acquire']})
    elif binding_mode == 'BIND_ON_EQUIP' or (binding_mode is None and binding == 2):
        chips.append({'cls': '', 'text': w['bound_equip']})
    elif binding_mode and binding_mode not in ('NONE',):
        chips.append({'cls': '', 'text': w['binding_unknown']})
    if (details or {}).get('scalable'):
        chips.append({'cls': '', 'text': w['scalable']})
    if (details or {}).get('unique'):
        chips.append({'cls': '', 'text': w['unique']})
    if (details or {}).get('essenceSlots'):
        chips.append({'cls': '', 'text': '%s %s' % (w['essence_slots'], details['essenceSlots'])})

    values = ctx.item_values(ident, item, details)
    armour, dps, damage, speed, damage_type = (values[key] for key in
        ('armour', 'dps', 'damage', 'speed', 'damageType'))
    boni_paare = [(str(schluessel), wert)
                  for schluessel, wert in ((ctx.boni.get(ident) or {}).get('stats') or [])
                  if isinstance(wert, (int, float)) and wert]
    # Die Rüstung folgt der Companion-Auswertung: Import, Ratgeber und der
    # Vergleich auf dieser Seite zeigen dann dieselbe Zahl. Die ältere
    # Ausrüstungsdatei weicht bei 9.262 Stücken um 1 ab.
    for schluessel, wert in boni_paare:
        if schluessel == 'ARMOUR':
            armour = wert
            break
    def zahl(value):
        if isinstance(value, float):
            text = f'{value:.2f}'.rstrip('0').rstrip('.')
            return text.replace('.', ',') if lang in ('de', 'fr') else text
        return str(value)

    basic, seen = [], set()
    if dps:
        basic.append({'label': 'DPS', 'value': zahl(dps)})
    if damage:
        basic.append({'label': w['damage'], 'value': zahl(damage)})
    if speed:
        basic.append({'label': w['speed'], 'value': zahl(speed)})
    if damage_type:
        basic.append({'label': w['damage_type'], 'value': zahl(damage_type)})
    bonuses = []
    for stat_id, value in (details or {}).get('stats') or []:
        if not value:
            continue
        label, percent = ctx.stat_name(stat_id)
        seen.add(label.casefold())
        # The generator prints a leading sign only for plain numbers.
        text = ('%s %%' % value) if percent else (
            ('+' + str(value)) if isinstance(value, (int, float)) and value
            else ('–' if value is None else str(value)))
        bonuses.append({'label': label, 'display': text})
    for key, value in boni_paare:
        if key == 'ARMOUR':
            continue
        # Stat bonus names come from the bonus export; unknown keys stay raw.
        label = ctx.boni_labels.get(key) or key
        if label.casefold() in seen:
            continue
        seen.add(label.casefold())
        text = ('+' + str(value)) if isinstance(value, (int, float)) and value else (
            '–' if value is None else str(value))
        bonuses.append({'label': label, 'display': text})
    scale = (details or {}).get('scale')
    # Werte skalierbarer Stücke stehen im Katalog auf ihrer Höchststufe. Ohne
    # diesen Hinweis liest ein Stufe-123-Charakter 525 und 765 DPS als seine Werte.
    values_note = None
    if (details or {}).get('scalable') and item.get('l'):
        if ctx.skalierung_index(ident) >= 0:
            # Das Stück wächst mit der Stufe; die Werte oben gelten nur für die
            # genannte Gegenstandsstufe, nicht für die des Charakters.
            values_note = {
                'de': 'Werte auf Gegenstandsstufe %s.',
                'en': 'Stats at item level %s.',
                'fr': 'Valeurs au niveau d’objet %s.',
            }[lang] % item['l']
        else:
            # Ohne Client-Kurve bleibt die genannte Stufe die einzige Grundlage.
            values_note = {
                'de': 'Werte auf Höchststufe: Gegenstandsstufe %s.',
                'en': 'Stats at maximum level: item level %s.',
                'fr': 'Valeurs au niveau maximal : niveau d’objet %s.',
            }[lang] % item['l']

    resources = []
    for entry in item.get('vor') or []:
        art_id, res_name, profession, tier = entry
        res_name = ctx.resource_names.get(str(art_id), res_name)
        key = (str(res_name), str(profession), tier)
        if key in [tuple(row['key']) for row in resources]:
            continue
        parts = [ctx.profession_name(profession), '%s %s' % (w['level'], tier) if tier else '']
        places = sorted(ctx.orte.get(str(ctx.index.get(str(art_id))), []), key=lambda row: -(row[2] or 0))
        if not places:
            # "Vorkommen" answers where a resource can be gathered. Without a
            # recorded spot the row answers nothing, so the section stays away
            # instead of listing a resource with an empty place line.
            continue
        res_key = '%08X' % (int(art_id) & 0xffffffff)
        resources.append({
            'key': list(key),
            'name': res_name,
            'url': route(lang, 'vorkommen', res_key) if res_key in ctx.vorkommen_ids else '',
            'meta': ' · '.join(part for part in parts if part),
            'places': [{'url': app_url(lang, 'karte', vorkommen=art_id, vorkarte=place[1]),
                        'name': place[0], 'count': place[2],
                        'chain': place[3] if len(place) > 3 else ''} for place in places[:6]],
        })

    sources = []
    for row in item.get('quellen') or []:
        kind, qid, qname = row[0], row[1], row[2]
        # A quest or deed whose name is a developer marker has no page, so it
        # is no source row either. Its id stays in items.json, which is built
        # from the client export and does not know the rule.
        if ist_platzhalter(qname):
            continue
        zone = row[3] if len(row) > 3 else ''
        region = row[4] if len(row) > 4 else ''
        if (kind == 'q' and qid in builder.quests) or (kind == 'd' and qid in builder.deeds) \
                or (kind == 'i' and qid in builder.items):
            reference = route(lang, kind, qid)
        elif kind == 'd':
            reference = app_url(lang, 'taten', id=qid)
        else:
            reference = app_url(lang, 'karte', id=qid)
        task = (builder.quests if kind == 'q' else builder.deeds if kind == 'd' else {}).get(qid) or {}
        sources.append({'url': reference, 'text': qname,
                        'extra': ' › '.join(part for part in (region, zone) if part),
                        'kind': kind, 'level': str(task.get('l') or '')})

    result_links = item.get('herstellung') or []
    if not result_links:
        result_links = [{'recipe': rid, 'role': 'regular_result'}
                        for rid in item.get('rezepte') or []]
    result_links = [entry for entry in result_links if entry.get('recipe') in builder.recipes]
    rezept_ids = [entry['recipe'] for entry in result_links]
    rezept_zeilen = [builder.recipes[rid] for rid in rezept_ids]
    crafted_by = []
    for relation, row in zip(result_links, rezept_zeilen):
        rid = relation['recipe']
        # Identity and classification only. Ingredients and the exact variant
        # belong to the recipe page, never to the list row.
        teile = [row[0], row[3], row[5]]
        if row[2]:
            teile.append('%s %s' % (w['level'], row[2]))
        label = ' · '.join(str(teil) for teil in teile if teil)
        role_label = w['critical_result'] if relation.get('role') == 'critical_result' else w['regular_result']
        relation_result = str(relation.get('result') or '').upper()
        normal_id = relation_result or (row[18] if len(row) > 18 and row[18] else None)
        critical_id = relation_result or (row[19] if len(row) > 19 and row[19] else None)

        def result_info(result_id):
            result_item = builder.items.get(result_id) if result_id else None
            if not result_item:
                return None
            result_name = builder_name(builder, result_item)
            result_quality = ctx.quality(result_item, ctx.details.get(result_id) or {})
            return {
                'id': result_id,
                'name': result_name,
                'url': route(lang, 'i', result_id),
                'quality': ctx.label('quality', result_quality) if result_quality else None,
                'level': result_item.get('l') or None,
            }

        normal_info = result_info(normal_id)
        critical_info = result_info(critical_id)
        crafted_by.append({'url': route(lang, 'recipe', rid),
                           'text': label, 'role': role_label,
                           'quantity': relation.get('quantity'),
                           'recipe_level': row[2] or None,
                           'profession': row[3] or None,
                           'tier': row[4] or None,
                           'category': row[5] or None,
                           'result': critical_info if relation.get('role') == 'critical_result'
                            else normal_info,
                            'other_result': normal_info if relation.get('role') == 'critical_result'
                            else critical_info})
    known_recipe_ids = {
        entry['url'].rstrip('/').split('/')[-1].upper()
        for entry in crafted_by if entry.get('url')
    }
    for rid in (ctx.catalog_sources.get('recipe', {}).get(ident) or {}):
        if rid in known_recipe_ids or rid not in builder.recipes:
            continue
        row = builder.recipes[rid]
        parts = [row[0], row[3], row[5]]
        if row[2]:
            parts.append('%s %s' % (w['level'], row[2]))
        crafted_by.append({
            'url': route(lang, 'recipe', rid),
            'text': ' · '.join(str(part) for part in parts if part),
            'role': w['regular_result'],
            'recipe_level': row[2] or None,
            'profession': row[3] or None,
            'tier': row[4] or None,
            'category': row[5] or None,
        })
    use_links = item.get('verwendung') or []
    if not use_links:
        use_links = [{'recipe': rid, 'role': 'ingredient'}
                     for rid in item.get('zutat') or []]
    use_links = [entry for entry in use_links if entry.get('recipe') in builder.recipes]
    used_in = []
    for relation in use_links:
        rid = relation['recipe']
        used_in.append({
            'url': route(lang, 'recipe', rid),
            'text': builder.recipes[rid][0],
            'role': (w['optional_ingredient']
                     if relation.get('role') == 'optional_ingredient'
                     else w['normal_ingredient']),
            'quantity': relation.get('quantity'),
        })

    variants = ctx.variant_choices(ident, item)

    where_groups = []
    for kind, label in (('q', w['source_quests']), ('d', w['source_deeds'])):
        entries = [entry for entry in sources if entry.get('kind') == kind]
        if entries:
            where_groups.append({'label': label, 'entries': entries, 'filter': 'tasks',
                                 'source_kind': kind})
    if resources:
        where_groups.append({
            'label': w['source_resources'], 'filter': None,
            'entries': [{'text': entry['name'], 'extra': entry.get('meta'),
                         'url': entry.get('url') or '', 'places': entry['places']}
                        for entry in resources],
        })
    if crafted_by:
        where_groups.append({'label': w['source_crafting'], 'entries': crafted_by,
                             'filter': 'recipes'})
    hobby_source = (getattr(ctx, 'hobbys', {}) or {}).get(ident)
    if hobby_source:
        hobby_entries = []
        for row in hobby_source.get('regions') or []:
            hobby_name = ((ctx.hobby_names or {}).get(row.get('hobby')) or {}).get(lang) or ''
            window = ''
            if row.get('min') is not None and row.get('max') is not None:
                window = '%s %s–%s' % (w['proficiency'], row['min'], row['max'])
            teile = [hobby_name, window]
            gebiet = row.get('gebiet')
            if isinstance(gebiet, dict):
                gebiet = gebiet.get(lang) or gebiet.get('en') or gebiet.get('de')
            hobby_entries.append({'text': gebiet or '',
                                  'extra': ' · '.join(teil for teil in teile if teil),
                                  'url': row.get('url') or ''})
        if hobby_entries:
            where_groups.append({'label': w['source_hobby'], 'filter': None,
                                 'entries': hobby_entries})
    vendor_entries = []
    for vendor in item.get('haendler') or []:
        names = vendor.get('name') or {}
        # A trader whose name is a developer marker has no page and no row.
        if ist_platzhalter(names):
            continue
        vendor_id = vendor.get('id')
        # The item export writes vendor keys in their eight-digit hex spelling
        # already (barter rows below write decimal ids). Reading a hex key as a
        # decimal number silently lost the places of every vendor whose key
        # happens to contain no letter, e.g. 70000002 or 70000087.
        vendor_ident = str(vendor_id or '').strip().upper()
        vendor_entries.append({'id': vendor_ident,
                               'text': names.get(lang) or names.get('en')
                               or names.get('de') or vendor_id,
                               'url': vendor_url(lang, vendor_ident)
                               if vendor_ident in ctx.vendor_ids else '',
                               'map_places': (vendor_places or {}).get(vendor_ident, [])})
    if vendor_entries:
        where_groups.append({'label': w['source_vendors'], 'filter': None,
                             'vendor_filter': True, 'entries': vendor_entries})
    # The catalogue edge index supplements the legacy export without changing
    # its rows. Only IDs absent from that source group are added.
    known_vendor_sources = {str(entry.get('id') or '').upper()
                            for entry in vendor_entries}
    for vendor_id in (ctx.catalog_sources.get('vendor', {}).get(ident) or {}):
        if vendor_id in known_vendor_sources:
            continue
        names = ctx.vendor_names.get(vendor_id) or {}
        if ist_platzhalter(names):
            continue
        vendor_name = (names.get(lang) or names.get('en') or names.get('de')
                       or vendor_id)
        vendor_entries.append({
            'id': vendor_id, 'text': vendor_name,
            'url': vendor_url(lang, vendor_id) if vendor_id in ctx.vendor_ids else '',
            'map_places': (vendor_places or {}).get(vendor_id, []),
        })
    if vendor_entries and not any(group.get('vendor_filter') and
                                  not group.get('barter_filter')
                                  for group in where_groups):
        where_groups.append({'label': w['source_vendors'], 'filter': None,
                             'vendor_filter': True, 'entries': vendor_entries})
    barter_entries = []
    for source in item.get('tausch') or []:
        haendler = vendor_key(source.get('id'))
        # A barter counter without a catalogue page is no source we show: the
        # beta test hub has none (see `nur_spielwelt` in build_haendler.py).
        if ctx.vendor_ids and haendler not in ctx.vendor_ids:
            continue
        # "TBD" as the counter or "DNT - Ikorban …" as the list name is a
        # developer marker, not an offer a player can find.
        if ist_platzhalter(source.get('area')) or ist_platzhalter(
                ctx.vendor_names.get(haendler)):
            continue
        # Der Preis steht in daten/tauschwaren.json; die Zeile in items.json
        # kennt nur den Händler. Ohne Preisdaten bleibt der englische Listenname.
        zeilen = [row for row in (ctx.tausch.get(ident) or [])
                  if row['vendor'] == haendler]
        offers = []
        wort = texte_i18n.texte(lang, 'barter')['price_scales']
        for row in zeilen:
            profile = (ctx.tausch_profiles.get(row['profile']) or {}).get('name') or {}
            costs = []
            for teil in row['give']:
                cost_id = teil.get('i')
                costs.append({
                    'id': cost_id,
                    'name': (teil.get('name') or {}).get(lang) or cost_id,
                    'quantity': teil.get('qty'),
                    'curve': teil.get('qty') is None,
                    'scales': wort,
                    'url': route(lang, 'i', cost_id) if cost_id in builder.items else '',
                })
            offers.append({
                'profile': profile.get(lang) or '',
                'label': {'de': 'Du gibst', 'en': 'You give',
                          'fr': 'Vous donnez'}[lang],
                'costs': costs,
            })
        extra = source.get('area') or ''
        # Der Händlername kommt aus der Händlerdatei; die Tauschzeile trägt ihn
        # nur englisch, wie der Client ihn schreibt. Nicht `name` nennen: das
        # ist der Gegenstandsname der Seite.
        haendler_name = ((ctx.vendor_names.get(haendler) or {}).get(lang)
                         or source.get('name') or haendler)
        barter_entries.append({
            'id': haendler,
            'name': haendler_name,
            'title': source.get('title'),
            'area': source.get('area'),
            'barter_offers': offers,
            'text': haendler_name,
            'extra': extra,
            'url': vendor_url(lang, haendler) if haendler in ctx.vendor_ids else '',
            'map_places': (vendor_places or {}).get(haendler, []),
        })
    if barter_entries:
        where_groups.append({'label': w['source_barters'], 'filter': None,
                             'vendor_filter': True, 'barter_filter': True,
                             'entries': barter_entries})
    container_sources = ctx.catalog_sources.get('container', {}).get(ident) or {}
    if container_sources:
        existing_names = {}
        for group in where_groups:
            if group.get('label') != w['source_chests']:
                continue
            for entry in group.get('entries') or []:
                if entry.get('text'):
                    existing_names.setdefault(entry['text'], entry)
        entries = []
        for container_id, source in container_sources.items():
            container_name = source.get('name') or ''
            if not container_name:
                continue
            if container_name in existing_names:
                existing = existing_names[container_name]
                existing.setdefault('source_ids', []).append(container_id)
                continue
            extra = (('%s %s' % (w['level'], source['tier']))
                     if source.get('tier') else '')
            entries.append({'id': container_id, 'source_ids': [container_id],
                            'text': container_name,
                            'extra': extra, 'url': ''})
        if entries:
            chest_group = next((group for group in where_groups
                                if group.get('label') == w['source_chests']), None)
            if chest_group:
                chest_group.setdefault('entries', []).extend(entries)
                chest_group['filter'] = 'containers'
            else:
                where_groups.append({'label': w['source_chests'],
                                     'filter': 'containers',
                                     'entries': entries})
    cost = ((ctx.barter or {}).get('costs') or {}).get(ident)
    if cost:
        src = cost.get('sources') or {}
        dis = src.get('disenchant')
        if dis:
            mengen = dis.get('quantities') or {}
            menge = max(mengen, key=mengen.get) if mengen else ''
            stueck = {'de': 'Gegenstände', 'en': 'items', 'fr': 'objets'}[lang]
            where_groups.append({
                'label': w['source_disenchant'], 'filter': None,
                'entries': [{'text': w['source_disenchant'],
                             'extra': '%s %s · %s×' % (dis.get('rows') or 0, stueck, menge)}],
            })
        chests = src.get('chests') or []
        if chests:
            rows, seen = [], {}
            for chest in chests:
                key = ((chest.get('name') or {}).get(lang),
                       (chest.get('area') or {}).get(lang),
                       chest.get('tier') or '')
                if key in seen:
                    continue
                seen[key] = True
                teile = [key[1]] if key[1] else []
                if key[2]:
                    teile.append(key[2])
                if chest.get('qty'):
                    teile.append('%s×' % chest['qty'])
                rows.append({'text': key[0] or w['source_chests'],
                             'extra': ' · '.join(teile)})
            # A chest list longer than a dozen rows is noise on an item page
            # (Motes drop from almost every instance chest); the barter-good
            # page carries the full list where it is the subject.
            if len(rows) <= 12:
                where_groups.append({'label': w['source_chests'], 'filter': None,
                                     'entries': rows})

    # One place belongs into the page overview, not under a source row: the
    # visitor sees where to get the item right next to its values. Only a place
    # the component can actually show counts (picture or map); a recorded
    # position without either would be no place block. Two or more places stay
    # with their source row, which offers the picker.
    cost_extra = 0
    if cost:
        cost_src = cost.get('sources') or {}
        if cost_src.get('disenchant'):
            cost_extra += 1
        cost_extra += len(cost_src.get('chests') or [])
    single_place = None
    place_rows = []
    for group in where_groups:
        if not group.get('vendor_filter'):
            continue
        for entry in group.get('entries') or []:
            for place in entry.get('map_places') or []:
                if not (place.get('map_url') or place.get('image')):
                    continue
                key = (place.get('map_url') or '', place.get('image') or '',
                       place.get('coords') or '', place.get('ort') or '')
                place_rows.append((key, place, entry))
    places_unique = {}
    for key, place, _entry in place_rows:
        places_unique.setdefault(key, place)
    if len(places_unique) == 1:
        owners = []
        for _key, _place, entry in place_rows:
            owner_name = entry.get('text') or ''
            if owner_name and owner_name not in owners:
                owners.append(owner_name)
            entry['place_aussen'] = True
        single_place = {'place': next(iter(places_unique.values())),
                        'titel': ' · '.join(owners)}

    set_block = None
    set_id = (details or {}).get('set')
    set_data = ctx.sets.get(str(set_id or ''))
    if set_data:
        names = set_data.get('name') or {}
        set_name = names.get(lang) or names.get('en') or names.get('de') or ''
        level = set_data.get('level') or 0
        top = set_data.get('maxLevel') or 0
        head = set_name
        if level:
            head += ' · %s %s%s' % (w['level'], level, ('–%s' % top) if top and top != level else '')
        # Stable item IDs let set members link directly to their item pages.
        members = []
        for iid in set_data.get('items') or []:
            if iid in builder.items:
                members.append({'url': route(lang, 'i', iid), 'text': builder_name(builder, builder.items[iid])})
            elif iid in ctx.details:
                other = ctx.details[iid].get('name') or {}
                text = other.get(lang) or other.get('en') or other.get('de') or ''
                if text:
                    members.append({'url': None, 'text': text})
        set_bonuses = []
        for amount, stats in set_data.get('bonuses') or []:
            values = []
            for stat_id, value in stats:
                label, percent = ctx.stat_name(stat_id)
                values.append('%s %s%s' % (label, value, ' %' if percent else ''))
            set_bonuses.append({'amount': amount, 'text': ', '.join(values)})
        set_block = {'head': head, 'members': members, 'bonuses': set_bonuses}

    description = (details or {}).get('description')
    if isinstance(description, dict):
        description = description.get(lang) or description.get('en') or description.get('de')
    if not description:
        # Gegenstände ohne Ausrüstungsdatensatz (etwa Tauschware) bringen ihre
        # Beschreibung aus dem vollständigen Export mit; ohne sie wäre die Seite leer.
        beschreibung = item.get('besch')
        if isinstance(beschreibung, dict):
            description = (beschreibung.get(lang) or beschreibung.get('en')
                           or beschreibung.get('de'))
    if not description and item.get('instanztruhe_neu'):
        description = ((ctx.full.get(ident) or {}).get('description') or {}).get(lang)
    description = (description or '').strip()

    category = ((details or {}).get('category') or item.get('kat') or '').upper()
    slot = (details or {}).get('slot') or item.get('slot') or ''
    browse = None
    if category in ('ARMOUR', 'WEAPON') and slot:
        browse = {'url': app_url(lang, 'gegenstandssuche', kat=category, platz=slot),
                  'text': w['browse_link'], 'note': w['browse_text']}

    # Der Vergleich mit dem getragenen Stück rechnet im Browser. Die Seite
    # liefert dafür nur, was ohnehin auf ihr steht: Platz, Gegenstandsstufe und
    # die Werte in Spielschreibweise – ohne Charakterdaten, ohne neue Anfrage.
    vergleich = None
    if slot and (boni_paare or dps):
        werte = {schluessel: wert for schluessel, wert in boni_paare}
        try:
            dps_zahl = float(dps or 0)
        except (TypeError, ValueError):
            dps_zahl = 0
        if dps_zahl > 0:
            werte['DPS'] = round(dps_zahl, 1)
        if werte:
            vergleich = {
                'slot': slot,
                # Die Werte gelten für die Stufe, die der Export nennt.
                'stufe': ((ctx.boni.get(ident) or {}).get('item_level')
                          or item_level or item.get('l') or 0),
                'skaliert': 1 if (item.get('sc') or (details or {}).get('scalable')) else 0,
                'skalierung': ctx.skalierung_index(ident),
                'werte': werte,
            }
            if vergleich['skaliert'] and vergleich['skalierung'] >= 0:
                kurven = ctx.skalierungskurven(ident)
                if kurven:
                    vergleich['kurven'] = kurven

    item_class = item.get('icl') or {}
    item_class_label = ''
    if isinstance(item_class, dict):
        item_class_label = (item_class.get(lang) or item_class.get('en')
                            or item_class.get('de') or '')
    elif isinstance(item_class, str):
        item_class_label = item_class
    value_text = ''
    value_copper = item.get('val')
    if isinstance(value_copper, int) and not isinstance(value_copper, bool) and value_copper > 0:
        gold, rest = divmod(value_copper, 10000)
        silver, copper = divmod(rest, 100)
        teile = []
        if gold:
            teile.append('%s %s' % (gold, w['gold']))
        if silver:
            teile.append('%s %s' % (silver, w['silver']))
        if copper:
            teile.append('%s %s' % (copper, w['copper']))
        value_text = ' '.join(teile)
    item_facts = []
    if item_class_label:
        item_facts.append({'label': w['item_class'], 'text': item_class_label})
    if value_text:
        item_facts.append({'label': w['value'], 'text': value_text})

    quality_text = ctx.label('quality', quality) if quality else ''
    seo_block = seo.item(
        lang, name=name, quality=quality_text, category=eyebrow,
        level=min_level or item.get('l') or '',
        source=('%s, %s' % (sources[0]['text'], sources[0]['extra'])
                if sources and sources[0].get('extra') else
                (sources[0]['text'] if sources else '')))

    return {
        'kind': 'i',
        'id': ident,
        'name': name,
        'icon': None,
        'symbol': item.get('ic'),
        'eyebrow': eyebrow,
        'head_class': ('q%d' % QUALITY_NUMBER.get(quality, 0)) if quality else '',
        'chips': chips,
        'item_facts': item_facts,
        'description': description,
        'armour': armour,
        'slot': slot,
        'vergleich': vergleich,
        # The generator emits the values section when it has any value or a
        # raw scale record, even if that record renders no text (10 pages).
        'has_values': bool(armour or basic or bonuses or scale),
        'values': basic,
        'values_note': values_note,
        'bonuses': bonuses,
        'scale': scale[0] if scale and scale[0] else None,
        'resources': resources,
        'sources': sources,
        'vendor': bool(vendor_entries),
        'barter_sources': [
            {'id': entry.get('id'), 'name': entry.get('name'),
             'title': entry.get('title'), 'area': entry.get('area')}
            for entry in barter_entries
        ],
        'crafted_by': crafted_by,
        'used_in': used_in,
        # Two directions, two relation types: recipes that produce this item
        # and recipes that consume it. Merging them told the wrong story.
        'related_crafted_by': [entry['url'].strip('/').split('/')[-1] for entry in crafted_by],
        'related_used_in': [entry['url'].strip('/').split('/')[-1] for entry in used_in],
        'where_from_count': sum(len(group.get('entries') or []) for group in where_groups),
        'used_for_count': len(used_in),
        'has_where_from': bool(where_groups),
        # Der Reiter „Woher“ zeigt nur, was nicht Tausch ist. Ein Stück, das
        # ausschließlich am Tauschhändler hängt, hat keinen leeren Woher-Reiter.
        'has_where_other': any(not group.get('barter_filter') for group in where_groups),
        'has_used_for': bool(used_in),
        'where_groups': where_groups,
        'single_place': single_place,
        'task_filter': {},
        'variants': variants,
        'has_overview': bool(description or armour or basic or bonuses or scale or
                             variants or set_block or (details or {}).get('requiredClass')),
        'set': set_block,
        'required_class': (details or {}).get('requiredClass'),
        'browse': browse,
        'seo': seo_block,
    }


# --- lists and overview pages ------------------------------------------

PAGE_SIZE = 200


def page_route(lang: str, kind: str, number: int = 1) -> str:
    base = route(lang, kind)
    return base if number == 1 else base + 'seite/%d/' % number


def _katalog():
    """Constants of the static generator, imported once."""
    global _KATALOG
    if _KATALOG is None:
        import build_katalogseiten
        _KATALOG = build_katalogseiten
    return _KATALOG


_KATALOG = None


def _entries(builder: ViewBuilder, kind: str, rows: list) -> list:
    out = []
    for ident, value in rows:
        ziel = beruf_url(builder.lang, ident) if kind == 'p' else route(builder.lang, kind, ident)
        out.append({'url': ziel,
                    'text': builder.name_of(kind, value),
                    'icon': value.get('ic') if kind == 'i' else None})
    return out


def _sorted(builder: ViewBuilder, kind: str, rows) -> list:
    return sorted(rows, key=lambda row: schluessel(builder.name_of(kind, row[1])))


def _nav(w, lang: str, kind: str, number: int, seiten: int, base: dict | None = None) -> dict:
    """Pagination line, exactly as the generator writes it."""
    ziel = (lambda n: base[lang] if n == 1 else base[lang] + 'seite/%d/' % n) if base \
        else (lambda n: page_route(lang, kind, n))
    return {
        'prev': ziel(number - 1) if number > 1 else None,
        'next': ziel(number + 1) if number < seiten else None,
        'label': '%s %d / %d' % (w['page'], number, seiten),
    }


def list_pages(builder: ViewBuilder, model: dict, data: dict) -> dict:
    """Every overview page of one language, keyed by its path without language.

    Keys are relative to the language folder, e.g. "aufgabe/",
    "aufgabe/seite/2/", "gegenstand/ruestung/selten/". The router only looks
    the request path up; it does not rebuild the catalogue structure.
    """
    w, lang = builder.w, builder.lang
    katalog = _katalog()
    pilot = bool(model.get('pilot'))
    intro = w['pilot'] if pilot else w['overview']
    # A type index says what it lists; the catalogue-wide blurb stays the fallback.
    intros = {kind: w.get('list_intro_' + kind, intro) for kind in ('q', 'd', 'area', 'region', 'recipe', 'virtue')}
    pages = {}

    # Plain type indexes, 200 entries per page. Item browse pages use the
    # prepared item index inside the existing search application.
    # 'p' (professions) has no list: every profession address is a 301 to
    # the crafting page, so no page, no navigation and no sitemap entry.
    # 'l' (landmarks) has its own filter browser as an application page, the
    # same split as the quest givers.
    # 'title' has its own filter browser under the same segment; its pages
    # would shadow it, so only the detail pages stay catalogue pages.
    for kind in ('q', 'd', 'area', 'region', 'recipe', 'virtue'):
        source = {'q': builder.quests, 'd': builder.deeds, 'i': builder.items,
                  'area': data['area'], 'region': data['region'], 'p': data['p'],

                  'recipe': {ident: row for ident, row in data['recipe'].items()},
                  'title': data['title'], 'virtue': data['virtue']}[kind]
        rows = _sorted(builder, kind, list(source.items()))
        seiten = max(1, (len(rows) + PAGE_SIZE - 1) // PAGE_SIZE)
        for number in range(1, seiten + 1):
            teil = rows[(number - 1) * PAGE_SIZE:number * PAGE_SIZE]
            titel = w[kind + 'list'] + (' – %s %d' % (w['page'], number) if number > 1 else '')
            payload = {
                'kind': kind,
                'page': number,
                'title': titel,
                'canonical': page_route(lang, kind, number),
                'intro': intros[kind],
                'seo': seo.listpage(lang, label=w[kind + 'list'], page=number,
                                    pages=seiten, entries=len(teil), kind=kind),
                'alternates': {o: page_route(o, kind, number) for o in ('de', 'en', 'fr')},
                'language_urls': {o: page_route(o, kind, number) for o in ('de', 'en', 'fr')},
                'entries': _entries(builder, kind, teil),
                'nav': _nav(w, lang, kind, number, seiten),
                'symbol': None,
            }
            key = w[kind] + '/' + ('' if number == 1 else 'seite/%d/' % number)
            pages[key] = payload

    # Craft overview and the catalogue hub.
    pages[w['craft'] + '/'] = {
        'kind': 'craft', 'page': 1, 'title': w['craftlist'],
        'seo': seo.listpage(lang, label=w['craftlist'], page=1, pages=1,
                            entries=0, kind='craft'),
        'canonical': route(lang, 'craft'),
        'alternates': {o: route(o, 'craft') for o in ('de', 'en', 'fr')},
        'language_urls': {o: route(o, 'craft') for o in ('de', 'en', 'fr')},
        'entries': [], 'nav': None, 'symbol': None, 'intro': intro,
        'sections': [{'title': w['plist'],
                      'entries': _entries(builder, 'p', _sorted(builder, 'p', list(data['p'].items())))}],
        'links': [], 'foot_link': {'url': route(lang, 'recipe'), 'text': w['recipelist']},
    }
    hub = []
    for kind in ('q', 'd', 'i', 'area', 'region', 'p', 'recipe', 'craft', 'f', 'l'):
        label = w['craftlist'] if kind == 'craft' else w[kind + 'list']
        url = (app_url(lang, 'gegenstandssuche') if kind == 'i'
               else beruf_url(lang) if kind == 'p' else route(lang, kind))
        hub.append({'url': url, 'text': label})
    pages[w['catalog'] + '/'] = {
        'kind': 'catalog', 'page': 1, 'title': w['cataloglabel'],
        'seo': seo.listpage(lang, label=w['cataloglabel'], page=1, pages=1,
                            entries=len(hub), kind='catalog'),
        'canonical': route(lang, 'catalog'),
        'alternates': {o: route(o, 'catalog') for o in ('de', 'en', 'fr')},
        'language_urls': {o: route(o, 'catalog') for o in ('de', 'en', 'fr')},
        'entries': [], 'nav': None, 'symbol': None, 'intro': intro,
        'sections': [], 'links': hub,
    }
    return pages
