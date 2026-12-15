#!/usr/bin/env python3
"""Travel network from the neutral client export: stables, routes, travel skills.

Source: `lotro-data/travel.json` (the client's nodes, destinations, routes and
travel NPCs), `skills.json` with `skill-effects.json` (a travel skill's effect
names "Travel to X") and `areas.json` (the localized area names). The zone of a
counter still comes from Companion's `travelNPCs.xml`, because it is resolved
from the counter's position through the client's landblocks.

Nothing is guessed: names, costs, levels and requirements come from the game
data.

Output: one compact JSON per language in the website's `daten/` folder.

    python3 tools/travel_export.py --ziel daten
"""
import argparse
import json
import os
import re
from pathlib import Path

SPRACHEN = ('de', 'en', 'fr')
SCHNELL = re.compile(r'\s*[-–]\s*(Swift Travel|Swift|Schnelle Reise|Schnell)$', re.I)
ZUSATZ = re.compile(r'\s*[-–]\s*(Schiffsreise|Boat|Trajet maritime)$', re.I)


DATEN_NEUTRAL = Path('/Users/adrian/Developer/Lotro/lotro-data')
KATALOG = Path(os.environ.get('LLB_CATALOGUE',
                              Path.home() / '.cache' / 'llb-catalogue'))
AREAS = DATEN_NEUTRAL / 'full-dat-en-de-fr-2026-11-03/areas.json'


def lies(pfad):
    return Path(pfad).read_text(encoding='utf-8')


def lade_neutral(pfad):
    return json.loads(Path(pfad).read_text(encoding='utf-8'))


def labels(lore, sprache, name):
    """id -> localised text; missing files are not an error (older builds)."""
    pfad = Path(lore) / 'labels' / sprache / (name + '.xml')
    if not pfad.is_file():
        return {}
    return {m.group(1): m.group(2) for m in re.finditer(
        r'<label key="(\d+)" value="([^"]*)"', lies(pfad))}


def ziele(daten):
    """Every travel destination: id, names per language, swift flag."""
    return {str(entry['id']): {'id': str(entry['id']),
                               'name': (entry['name'] or {}).get('en') or '',
                               'namen': {sprache: ((entry['name'] or {}).get(sprache) or '')
                                         for sprache in SPRACHEN},
                               'schnell': bool(entry['swift'])}
            for entry in daten['destinations'].values()}


def knoten(daten, ziel_map):
    """Stable nodes with their main location and the routes they sell."""
    aus = {}
    for kid, node in daten['nodes'].items():
        haupt = str(node['home']) if node.get('home') else None
        aus[kid] = {'id': kid, 'haupt': haupt,
                    'name': ziel_map.get(haupt, {}).get('name', ''),
                    'orte': [{'id': str(oid),
                              'name': ziel_map.get(str(oid), {}).get('name', '')}
                             for oid in node.get('locations') or []]}
    return aus


def basis_ort(name):
    """Return a stable-place name without its travel-mode suffix."""
    return SCHNELL.sub('', ZUSATZ.sub('', name or '')).strip().casefold()


def vertreter_fuer(knoten_map, positionen, netz=()):
    """Merge the counters that share one place, never two different ones.

    The game has distinct travel nodes at identical coordinates. In particular,
    a "Neighbourhood Stable-master" can share a position with a town stable but
    has a different route list, and it is registered at several places at once.
    Coordinates alone are therefore not identity: a network node never merges.
    """
    netz = set(netz)
    vertreter = {kid: kid for kid in knoten_map}

    def wurzel(kid):
        while vertreter[kid] != kid:
            vertreter[kid] = vertreter[vertreter[kid]]
            kid = vertreter[kid]
        return kid

    # First merge co-located normal/swift/boat variants with the same base name.
    gruppen = {}
    for kid in knoten_map:
        if kid in netz:
            continue
        pos = positionen.get(kid)
        if not pos:
            continue
        basis = basis_ort(knoten_map[kid].get('name'))
        if not basis:
            continue
        schluessel = (round(pos['lon'], 2), round(pos['lat'], 2), basis)
        if schluessel in gruppen:
            vertreter[kid] = wurzel(gruppen[schluessel])
        else:
            gruppen[schluessel] = kid

    # The same named place can have slightly different coordinates between
    # normal and swift variants. Merge only that same place within the old bound.
    anker = []
    for kid in knoten_map:
        if kid in netz:
            continue
        pos = positionen.get(kid)
        basis = basis_ort(knoten_map[kid].get('name'))
        if not pos or not basis:
            continue
        for andere_basis, lon, lat, anderer in anker:
            if (basis == andere_basis and abs(lon - pos['lon']) <= 0.5
                    and abs(lat - pos['lat']) <= 0.5):
                vertreter[kid] = wurzel(anderer)
                break
        else:
            anker.append((basis, pos['lon'], pos['lat'], wurzel(kid)))

    return {kid: wurzel(kid) for kid in knoten_map}


def strecken(daten, ziel_map):
    """Routes grouped by selling node, with the price and sellers.

    The 2026-12-15 catalogue names every selling node explicitly in
    ``sold_by`` and the travel NPCs in ``masters``. A route sold at several
    counters becomes one entry per counter, so the planner never assigns it
    to only the last node. Older data without the top-level ``routes`` table
    falls back to the per-node route lists.
    """
    def eintrag(route):
        ziel = route.get('destination')
        if not ziel:
            treffer = [z['id'] for z in ziel_map.values()
                       if z['name'] == (route.get('name') or {}).get('en')]
            ziel = treffer[0] if len(treffer) == 1 else None
        return {
            'ziel': str(ziel) if ziel else None,
            'name': (route.get('name') or {}).get('en') or '',
            'kosten': route.get('cost'),
            'stufe': route.get('min_level'),
            'quest': (route.get('required_quest') or '').split(';')[0] or None,
            'ruf': route.get('required_faction') or None,
            'art': route.get('mode') or None,
            'segmente': route.get('segments') or 0,
            'dauer': None,
            # 2026-12-15 catalogue: explicit flags from the destination.
            'schnell': route.get('swift') if 'swift' in route else None,
            'papier': (route.get('paper_items')
                       if 'paper_items' in route else None),
            'verkauft': [str(x) for x in route.get('sold_by') or []],
            'meister': [str(x) for x in route.get('masters') or []],
        }

    ergebnis = {}
    verkauf = daten.get('routes')
    if isinstance(verkauf, dict) and verkauf:
        for route in verkauf.values():
            seller = [str(x) for x in route.get('sold_by') or []]
            for kid in seller:
                ergebnis.setdefault(kid, []).append(eintrag(route))
        return ergebnis
    for kid, node in daten['nodes'].items():
        for route in node.get('routes') or []:
            ergebnis.setdefault(kid, []).append(eintrag(route))
    return ergebnis

def orte(daten):
    """Where every travel NPC stands: node -> list of places.

    A counter is not bound to one spot. The neighbourhood stable-master, for
    example, is registered at the housing entrances of several regions, so a
    node keeps every position, not just the first one. The zone of a position
    comes from the client's landblock table, as the game resolves it.
    """
    aus = {}
    for ident, npc in daten['npcs'].items():
        kid = str(npc.get('node'))
        # Companion writes one position per counter: the world position. A
        # counter that also appears on a content layer keeps the world one.
        positionen = npc.get('positions') or []
        world = [entry for entry in positionen
                 if entry.get('layer') in (0, None) and not entry.get('instance')]
        for position in (world or positionen)[:1]:
            aus.setdefault(kid, []).append({
                'lon': float(position['longitude']),
                'lat': float(position['latitude']),
                'region': str(position.get('region')),
                'zone': str(position.get('zone')) if position.get('zone') else None,
                'npc': {'id': ident, 'en': (npc['name'] or {}).get('en') or '',
                        'namen': {sprache: ((npc['name'] or {}).get(sprache) or '')
                                  for sprache in SPRACHEN}},
                'entdeckt': not npc.get('must_be_discovered'),
                'faktor': float(npc.get('sell_factor') or 1.0)})
    return aus


def gleich(ort_a, ort_b, grenze=0.5):
    """Two records describe the same spot within the game's coordinate jitter."""
    return (abs(ort_a['lon'] - ort_b['lon']) <= grenze
            and abs(ort_a['lat'] - ort_b['lat']) <= grenze)


def netzknoten(orte_map, grenze=0.5):
    """Nodes whose NPCs stand at more than one place.

    Such a counter is registered at every entrance of its network (housing,
    festival grounds). Its route list cannot be tied to a single coordinate,
    so it must not be merged into whatever place its first NPC names.
    """
    aus = set()
    for kid, liste in orte_map.items():
        erster = liste[0]
        if any(not gleich(erster, ort, grenze) for ort in liste[1:]):
            aus.add(kid)
    return aus


def haefen(orte_map):
    """One place per node, with the NPCs standing there."""
    aus = {}
    for kid, liste in orte_map.items():
        erst = liste[0]
        npcs = []
        for ort in liste:
            if gleich(erst, ort) and all(n['id'] != ort['npc']['id'] for n in npcs):
                npcs.append(ort['npc'])
        aus[kid] = {'lon': erst['lon'], 'lat': erst['lat'], 'zone': erst['zone'],
                    'npcs': npcs, 'anbieter': erst['npc'],
                    'entdeckt': erst['entdeckt'], 'faktor': erst['faktor']}
    return aus


def reise_skills(sprache, stationen_en=None):
    """Travel skills (guides, musters, returns, milestones) with class and target.

    The effect name carries the destination ("Hunter Travel to Thorin's Hall");
    it links a skill to the station of that name.
    """
    daten = lade_neutral(DATEN_NEUTRAL / 'skills.json')['skills']
    effekte = {eintrag['id']: eintrag for eintrag in
               lade_neutral(DATEN_NEUTRAL / 'skill-effects.json')['effects'].values()}
    aus = []
    for skill in daten:
        if skill.get('kind') != 'travel':
            continue
        sid = str(skill['id'])
        englisch = (skill['name'] or {}).get('en') or ''
        effekt = next((eid for eid in skill.get('effects') or []), None)
        effekt_name = (effekte.get(effekt, {}).get('name') or {}).get('en') if effekt else None
        ziel = re.sub(r'^.*?Travel to ', '', effekt_name) if effekt_name else None
        art = ('guide' if re.match(r'Guide ', englisch) else
               'muster' if re.match(r'Muster', englisch) else
               'milestone' if 'Milestone' in englisch else
               'return' if re.match(r'Return ', englisch) else 'other')
        knoten = None
        if ziel and stationen_en:
            knoten = stationen_en.get(ziel.strip().casefold())
        aus.append({'id': sid, 'n': (skill['name'] or {}).get(sprache) or englisch,
                    'en': englisch, 'art': art, 'ziel': ziel, 'knoten': knoten,
                    'effekt': str(effekt) if effekt else None})
    return aus


def baue(lore, ziel_ordner):
    ziel_ordner = Path(ziel_ordner)
    ziel_ordner.mkdir(parents=True, exist_ok=True)
    travel_path = KATALOG / 'travel.json'
    if not travel_path.is_file():
        travel_path = DATEN_NEUTRAL / 'travel.json'
    daten = lade_neutral(travel_path)
    npcs = {str(ident): npc for ident, npc in (daten.get('npcs') or {}).items()}
    ziel_map = ziele(daten)
    knoten_map = knoten(daten, ziel_map)
    strecken_map = strecken(daten, ziel_map)
    orte_map = orte(daten)
    netz = netzknoten(orte_map)
    positionen = haefen(orte_map)
    gebiete = {str(int(str(eintrag['id']), 16)):
               (((eintrag.get('title') or {}).get('texts') or {}).get('de')
                or (eintrag.get('title') or {}).get('value') or '')
               for eintrag in lade_neutral(AREAS)}

    # Only counters that share one place are one station. Network counters and
    # distinct nodes at the same coordinate keep their own route lists.
    vertreter = vertreter_fuer(knoten_map, positionen, netz)

    # A destination names a place. A counter whose main location *is* that
    # destination owns it. A ticket name ("… - Swift Travel") is resolved by its
    # base place name, never by "the last record wins".
    haupt_zu_knoten = {}
    orte_zu_knoten = {}
    for kid, k in knoten_map.items():
        if kid not in positionen:
            continue
        if k['haupt']:
            haupt_zu_knoten.setdefault(k['haupt'], []).append(kid)
        for ort in k['orte']:
            orte_zu_knoten.setdefault(ort['id'], []).append(kid)
    ziel_zu_station = {}
    for zid in set(haupt_zu_knoten) | set(orte_zu_knoten):
        basis = basis_ort(ziel_map.get(zid, {}).get('name'))
        kandidaten = haupt_zu_knoten.get(zid)
        if not kandidaten:
            kandidaten = [k for k in orte_zu_knoten.get(zid, [])
                          if basis and basis_ort(knoten_map[k].get('name')) == basis]
        if not kandidaten:
            # A destination without a counter of its own that a network counter
            # serves is that network's place: housing areas and festival
            # grounds are reached at the neighbourhood stable-master.
            kandidaten = [k for k in orte_zu_knoten.get(zid, []) if k in netz]
        if not kandidaten and basis:
            # The plain and the swift ticket name the same place; the network
            # counter lists only one of the two spellings.
            kandidaten = [k for k in netz
                          if any(basis_ort(o['name']) == basis
                                 for o in knoten_map[k]['orte'])]
        if not kandidaten:
            continue
        kandidaten.sort(key=lambda k: (-len(strecken_map.get(k, [])), k))
        ziel_zu_station[zid] = vertreter[kandidaten[0]]

    zusammenfassung = {}
    englische_stationen = {}
    for kid, k in knoten_map.items():
        if kid not in positionen:
            continue
        englische_stationen[ziel_map.get(k['haupt'], {}).get('name', '').casefold()] = vertreter[kid]
    for sprache in SPRACHEN:
        stationen = {}
        for kid, k in knoten_map.items():
            pos = positionen.get(kid)
            if not pos:
                continue
            merged = vertreter[kid]
            name = (ziel_map.get(k['haupt'], {}).get('namen') or {}).get(sprache) or          ziel_map.get(k['haupt'], {}).get('name', '') or k['haupt']
            eintrag = stationen.setdefault(merged, {
                'id': merged, 'n': name, 'lon': pos['lon'], 'lat': pos['lat'],
                'zone': pos['zone'], 'gebiet': gebiete.get(pos['zone'] or '', ''),
                'entdeckt': pos['entdeckt'], 'rabatt': pos['faktor'],
                'npcs': [], 'knoten': [], 'anbieter': [],
                'netz': merged in netz})
            eintrag['knoten'].append(kid)
            eintrag['netz'] = eintrag['netz'] or kid in netz
            for npc in pos['npcs']:
                npc_name = (npc.get('namen') or {}).get(sprache) or npc['en']
                if npc_name and npc_name not in eintrag['npcs']:
                    eintrag['npcs'].append(npc_name)
            if all(a['k'] != kid for a in eintrag['anbieter']):
                npc = pos['anbieter']
                eintrag['anbieter'].append(
                    {'k': kid, 'n': (npc.get('namen') or {}).get(sprache) or npc['en']})
            if SCHNELL.search(eintrag['n'] or '') and not SCHNELL.search(name or ''):
                eintrag['n'] = name
            # A station whose only label is the swift variant keeps the plain name.
            eintrag['n'] = SCHNELL.sub('', eintrag['n'] or '') or eintrag['n']
        strecken_liste = []
        gesehen = set()
        for kid, liste in strecken_map.items():
            if kid not in positionen:
                continue
            von = vertreter[kid]
            for s in liste:
                if not s['ziel']:
                    continue
                nach = ziel_zu_station.get(s['ziel'])
                if not nach or nach not in stationen:
                    continue          # a destination without a place on the map
                if nach == von:
                    continue
                if s.get('schnell') is not None:
                    schnell = bool(s['schnell'])
                else:
                    schnell = (bool(ziel_map[s['ziel']]['schnell'])
                               or bool(SCHNELL.search(s['name'] or '')))
                # One leg per counter: two counters at the same place may sell
                # the same destination at different prices.
                schluessel = (von, nach, schnell, kid)
                if schluessel in gesehen:
                    continue
                gesehen.add(schluessel)
                # The route's `masters` name the NPCs at the selling nodes.
                # Keep only masters whose own node is this counter; a route
                # sold by several nodes therefore names the seller at this
                # station, not every seller everywhere.
                meister = []
                for mid in s.get('meister') or []:
                    npc = npcs.get(str(mid)) or {}
                    if str(npc.get('node') or '') != str(kid):
                        continue
                    nr = npc.get('name') or {}
                    name_npc = (nr.get(sprache) or nr.get('en')
                                or nr.get('de') or '').strip()
                    if name_npc and name_npc not in meister:
                        meister.append(name_npc)
                leg = {
                    'von': von,
                    'nach': nach,
                    'n': stationen[nach]['n'],
                    'schnell': schnell,
                    'kosten': s['kosten'],
                    'stufe': s['stufe'],
                    'quest': s['quest'],
                    'ruf': s['ruf'],
                    'art': s['art'],
                    'dauer': s['dauer'],
                    'papier': (bool(s.get('papier'))
                               if s.get('papier') is not None else None),
                    'anbieter': kid,
                }
                if meister:
                    leg['meister'] = meister
                strecken_liste.append(leg)
        skills = []
        for sk in reise_skills(sprache, englische_stationen):
            skills.append({'id': sk['id'], 'n': sk['n'],
                           'art': sk['art'], 'ziel': sk['ziel'], 'knoten': sk['knoten']})
        # A dock only sells boat trips; for "where is the next stable" that matters.
        for ort in stationen.values():
            arten = {s['art'] for s in strecken_liste if s['von'] == ort['id']}
            ort['wasser'] = bool(arten) and arten <= {'BOAT'}
        knoten_liste = sorted(stationen.values(), key=lambda k: k['n'])
        daten = {'sprache': sprache,
                 'knoten': knoten_liste,
                 'strecken': strecken_liste,
                 'skills': skills}
        (ziel_ordner / ('reise-%s.json' % sprache)).write_text(
            json.dumps(daten, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        zusammenfassung[sprache] = {'knoten': len(knoten_liste), 'strecken': len(strecken_liste),
                                    'skills': len(skills),
                                    'schnell': sum(1 for s in strecken_liste if s['schnell']),
                                    'mit_preis': sum(1 for s in strecken_liste if s['kosten'])}
    return zusammenfassung


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)

    parser.add_argument('--ziel', required=True, help='folder for reise-<lang>.json')
    args = parser.parse_args()
    for sprache, zahlen in baue(None, args.ziel).items():
        print(sprache, zahlen)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
