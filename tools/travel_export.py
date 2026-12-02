#!/usr/bin/env python3
"""Travel network from the client's lore data: stables, routes, travel skills.

Source: the DAT-derived lore files shipped with LOTRO Companion
(`app/data/lore/travels.xml`, `travelNPCs.xml`, `skills.xml` plus the
per-language label files). Nothing is guessed: names, costs, levels and
requirements come from the game data; the German/French names come from the
label files of the same build.

Output: one compact JSON per language in the website's `daten/` folder.

    python3 travel_export.py --lore "…/app/data/lore" --ziel ../../../lotro-log-book/daten
"""
import argparse
import json
import re
from pathlib import Path

SPRACHEN = ('de', 'en', 'fr')
SCHNELL = re.compile(r'\s*[-–]\s*(Swift Travel|Swift|Schnelle Reise|Schnell)$', re.I)
ZUSATZ = re.compile(r'\s*[-–]\s*(Schiffsreise|Boat|Trajet maritime)$', re.I)


def lies(pfad):
    return Path(pfad).read_text(encoding='utf-8')


def labels(lore, sprache, name):
    """id -> localised text; missing files are not an error (older builds)."""
    pfad = Path(lore) / 'labels' / sprache / (name + '.xml')
    if not pfad.is_file():
        return {}
    return {m.group(1): m.group(2) for m in re.finditer(
        r'<label key="(\d+)" value="([^"]*)"', lies(pfad))}


def ziele(text):
    """Every travel destination: id, English name, swift flag."""
    return {m.group(1): {'id': m.group(1), 'name': m.group(2), 'schnell': bool(m.group(3))}
            for m in re.finditer(r'<destination id="(\d+)" name="([^"]*)"( audit)?( swift="true")?/>', text)}


def knoten(text):
    """Stable nodes with their main location and the routes they sell."""
    aus = {}
    for block in re.finditer(r'<node id="(\d+)">(.*?)</node>', text, re.S):
        kid, inner = block.group(1), block.group(2)
        haupt = re.search(r'<mainLocation id="(\d+)" name="([^"]*)"', inner)
        orte = re.findall(r'<location id="(\d+)" name="([^"]*)"', inner)
        aus[kid] = {'id': kid, 'haupt': haupt.group(1) if haupt else None,
                    'name': haupt.group(2) if haupt else '',
                    'orte': [{'id': i, 'name': n} for i, n in orte]}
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


def strecken(text, ziel_map):
    """Routes grouped by node.

    The data splits a route in two places: inside the node it carries the price,
    outside it carries destination, mode, level, requirements and the segments.
    The route id joins both halves.
    """
    preise = {}
    for block in re.finditer(r'<node id="(\d+)">(.*?)</node>', text, re.S):
        kid, inner = block.group(1), block.group(2)
        for r in re.finditer(r'<route\b([^>]*?)/>', inner):
            attrs = dict(re.findall(r'(\w+)="([^"]*)"', r.group(1)))
            if 'id' in attrs:
                preise[attrs['id']] = (kid, int(attrs['cost']) if attrs.get('cost') else None)

    ohne_knoten = re.sub(r'<node id="\d+">.*?</node>', '', text, flags=re.S)
    ergebnis = {}
    for m in re.finditer(r'<route\b([^>]*)>(.*?)</route>', ohne_knoten, re.S):
        attrs = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
        rid = attrs.get('id')
        if rid not in preise:
            continue
        kid, kosten = preise[rid]
        dauer = sum(float(a) for a in re.findall(r'delay="([\d.]+)"', m.group(2)) or [])
        ziel = attrs.get('destinationID')
        if not ziel:
            treffer = [z['id'] for z in ziel_map.values() if z['name'] == attrs.get('name', '')]
            ziel = treffer[0] if len(treffer) == 1 else None
        ergebnis.setdefault(kid, []).append({
            'ziel': ziel,
            'name': attrs.get('name', ''),
            'kosten': kosten,
            'stufe': int(attrs['minLevel']) if attrs.get('minLevel') else None,
            'quest': (attrs.get('requiredQuest') or '').split(';')[0] or None,
            'ruf': attrs.get('requiredFaction') or None,
            'art': attrs.get('mode') or None,
            'segmente': len(re.findall(r'<routeAction\b', m.group(2))),
            'dauer': round(dauer, 1) if dauer else None,
        })
    return ergebnis


def orte(lore):
    """Where every travel NPC stands: node -> list of places.

    A counter is not bound to one spot. The neighbourhood stable-master, for
    example, is registered at the housing entrances of several regions, so a
    node keeps every position, not just the first one.
    """
    text = lies(Path(lore) / 'travelNPCs.xml')
    aus = {}
    for block in re.finditer(r'<travelNPC\b([^>]*)>(.*?)</travelNPC>', text, re.S):
        attrs = dict(re.findall(r'(\w+)="([^"]*)"', block.group(1)))
        pos = re.search(r'<position region="(\d+)" longitude="([-\d.]+)" latitude="([-\d.]+)"'
                        r'(?: zoneID="(\d+)")?', block.group(2))
        kid = attrs.get('nodeId')
        if not kid or not pos:
            continue
        aus.setdefault(kid, []).append({
            'lon': float(pos.group(2)), 'lat': float(pos.group(3)),
            'region': pos.group(1), 'zone': pos.group(4),
            # The name is resolved per language from labels/<sprache>/npc.xml.
            'npc': {'id': attrs.get('id'), 'en': attrs.get('name') or ''},
            'entdeckt': attrs.get('mustBeDiscovered') != 'true',
            'faktor': float(attrs.get('sellFactor') or 1.0)})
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


def reise_skills(lore, sprache, stationen_en=None):
    """Travel skills (guides, musters, returns, milestones) with class and target."""
    text = lies(Path(lore) / 'skills.xml')
    namen = labels(lore, sprache, 'skills')
    englisch = labels(lore, 'en', 'skills')
    aus = []
    for m in re.finditer(r'<travelSkill identifier="(\d+)" name="([^"]*)"[^>]*>(.*?)</travelSkill>',
                         text, re.S):
        sid, name, body = m.groups()
        effekt = re.search(r'<effect id="(\d+)" name="([^"]*)"', body)
        ziel = None
        if effekt:
            ziel = re.sub(r'^.*?Travel to ', '', effekt.group(2))
        art = ('guide' if re.match(r'Guide ', englisch.get(sid, name)) else
               'muster' if re.match(r'Muster', englisch.get(sid, name)) else
               'milestone' if 'Milestone' in englisch.get(sid, name) else
               'return' if re.match(r'Return ', englisch.get(sid, name)) else 'other')
        knoten = None
        if ziel and stationen_en:
            knoten = stationen_en.get(ziel.strip().casefold())
        aus.append({'id': sid, 'n': namen.get(sid, englisch.get(sid, name)),
                    'en': englisch.get(sid, name), 'art': art, 'ziel': ziel,
                    'knoten': knoten,
                    'effekt': effekt.group(1) if effekt else None})
    return aus


def baue(lore, ziel_ordner):
    ziel_ordner = Path(ziel_ordner)
    ziel_ordner.mkdir(parents=True, exist_ok=True)
    text = lies(Path(lore) / 'travels.xml')
    ziel_map = ziele(text)
    knoten_map = knoten(text)
    strecken_map = strecken(text, ziel_map)
    orte_map = orte(lore)
    netz = netzknoten(orte_map)
    positionen = haefen(orte_map)
    gebiete = labels(lore, 'de', 'geoAreas')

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
    englische_namen = labels(lore, 'en', 'travelsWeb')
    englische_stationen = {}
    for kid, k in knoten_map.items():
        if kid not in positionen:
            continue
        name = englische_namen.get(k['haupt'] or kid) or k['haupt']
        englische_stationen[name.casefold()] = vertreter[kid]
    for sprache in SPRACHEN:
        namen = labels(lore, sprache, 'travelsWeb')
        npc_namen = labels(lore, sprache, 'npc')
        skill_namen = labels(lore, sprache, 'skills')
        stationen = {}
        for kid, k in knoten_map.items():
            pos = positionen.get(kid)
            if not pos:
                continue
            merged = vertreter[kid]
            name = namen.get(k['haupt'] or kid) or k['haupt']
            eintrag = stationen.setdefault(merged, {
                'id': merged, 'n': name, 'lon': pos['lon'], 'lat': pos['lat'],
                'zone': pos['zone'], 'gebiet': gebiete.get(pos['zone'] or '', ''),
                'entdeckt': pos['entdeckt'], 'rabatt': pos['faktor'],
                'npcs': [], 'knoten': [], 'anbieter': [],
                'netz': merged in netz})
            eintrag['knoten'].append(kid)
            eintrag['netz'] = eintrag['netz'] or kid in netz
            for npc in pos['npcs']:
                npc_name = npc_namen.get(npc['id'], npc['en'])
                if npc_name and npc_name not in eintrag['npcs']:
                    eintrag['npcs'].append(npc_name)
            if all(a['k'] != kid for a in eintrag['anbieter']):
                npc = pos['anbieter']
                eintrag['anbieter'].append(
                    {'k': kid, 'n': npc_namen.get(npc['id'], npc['en'])})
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
                schnell = bool(ziel_map[s['ziel']]['schnell']) or bool(SCHNELL.search(s['name'] or ''))
                # One leg per counter: two counters at the same place may sell
                # the same destination at different prices.
                schluessel = (von, nach, schnell, kid)
                if schluessel in gesehen:
                    continue
                gesehen.add(schluessel)
                strecken_liste.append({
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
                    'anbieter': kid,
                })
        skills = []
        for sk in reise_skills(lore, sprache, englische_stationen):
            skills.append({'id': sk['id'], 'n': skill_namen.get(sk['id'], sk['n']),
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
    parser.add_argument('--lore', required=True, help='…/LOTRO Companion/app/data/lore')
    parser.add_argument('--ziel', required=True, help='folder for reise-<lang>.json')
    args = parser.parse_args()
    for sprache, zahlen in baue(args.lore, args.ziel).items():
        print(sprache, zahlen)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
