#!/usr/bin/env python3
"""Crafting resources (ore, wood, scholar finds) as map points.

Sources: the neutral resource markers (`lotro-data/resource-markers.json`, the
client's own resource node records and placements, category 50) and the neutral
geography (`lotro-data/geo-areas.json`). One marker per possible node at one
spot; a spot carries two to six variants (normal/rich, sometimes two
professions), so the same place shows up several times.

Writes one small file per language and one file per map:

    web/vorkommen-<lang>.js   window.MQL_VORKOMMEN = {k: [[key, name], …],
                                                      m: [[map, [[type, count], …]], …]}
    web/vorkommen/<map>.js    window.MQL_VORKOMMEN_KARTE = [[lat, lon, [type, …]], …]

The points are language-neutral; only the names differ, hence one directory for
all languages. Numbers are the possible spots, never a promise that a node is
standing there right now.

Usage:
    python3 build_vorkommen.py                 # all three languages, web/
    python3 build_vorkommen.py --marker /path/to/resource-markers.json
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

HIER = Path(__file__).resolve().parent
BASIS = Path.home() / 'Developer/Lotro'
STANDARD_LORE = Path('/Users/adrian/Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore')
STANDARD_MARKER = BASIS / 'lotro-data' / 'resource-markers.json'
STANDARD_GEBIETE = BASIS / 'lotro-data' / 'geo-areas.json'
sys.path.insert(0, str(BASIS / 'MagicQuestLog/tools'))
from game_maps import GameMaps  # noqa: E402
from build_daten import STANDARD_KARTEN  # noqa: E402

SPRACHEN = ('de', 'en', 'fr')
# Item id -> gathering family, taken from the same export the item pages use.
ITEMS = HIER / 'daten' / 'items.json'
# Which map filter the spot belongs to: the profession that gathers it.
BERUFE = {'PROSPECTOR': 'erz', 'FORESTER': 'holz', 'SCHOLAR': 'gelehrte', 'COOK': 'anbau'}


def berufe(marker):
    """Node id -> profession, tier and English name.

    The marker export classifies each resource node from the client's own
    record; the profession is a record id that `professions` resolves.
    """
    berufsnamen = marker['professions']
    aus = {}
    for kennung, eintrag in marker['kinds'].items():
        beruf = ((berufsnamen.get('%08X' % eintrag['profession']) or {}).get('en') or '').upper()
        aus[str(int(kennung, 16))] = (beruf, eintrag['tier'],
                                      eintrag['name'].get('en', ''))
    return aus


def namen(marker, sprache):
    """Node id -> localised name, as the client prints it."""
    aus = {}
    for kennung, eintrag in marker['kinds'].items():
        name = eintrag['name'].get(sprache) or eintrag['name'].get('en')
        if name:
            aus[str(int(kennung, 16))] = name
    return aus


def zonen(gebiete):
    """Zone id -> its English name, areas and rooms alike."""
    aus = {k: (v['name'].get('en') or '') for k, v in gebiete['areas'].items()}
    aus.update({k: (v['name'].get('en') or '') for k, v in gebiete['dungeons'].items()})
    return aus


def berufsnamen(sprache):
    """Profession names for the search context, from the site's reference file."""
    datei = HIER / 'web' / 'referenz.js'
    if not datei.is_file():
        return {}
    text = datei.read_text(encoding='utf-8')
    marke = 'window.MQL_REFERENZ = '
    daten = json.JSONDecoder().raw_decode(text[text.index(marke) + len(marke):])[0]
    aus = {}
    for schluessel, eintrag in (daten.get('berufe') or {}).items():
        aus[schluessel] = ((eintrag.get('n') or {}).get(sprache)
                           or (eintrag.get('n') or {}).get('en') or schluessel)
    return aus


def zonen_namen(gebiete, sprache):
    """Zone id -> localised name, areas and rooms alike."""
    aus = {}
    for teil in ('areas', 'dungeons'):
        for kennung, eintrag in gebiete[teil].items():
            name = (eintrag['name'] or {}).get(sprache) or (eintrag['name'] or {}).get('en')
            if name:
                aus[kennung] = name
    return aus


def punkte(marker, spiel, bekannt, names):
    """Every placement: zone, map, position, node id.

    Every marker carries its region: the game files its placements per region,
    and two regions share the same coordinates, so the region cannot be guessed
    from the numbers alone. Frames of neighbouring maps overlap (Pelennor /
    South Ithilien), so a zone whose name matches a map wins when that map holds
    the point — that is where the game draws the zone.
    """
    gleich = defaultdict(list)
    for kennung, karte in spiel.maps.items():
        name = (karte['name'] or '').strip().lower()
        if karte['bounds'] and name:
            gleich[name].append(kennung)
    aus = []
    verloren = defaultdict(int)
    for region, _block_x, _block_y, lon, lat, did, category, zone in marker['markers']:
        if category != 50:
            continue
        lat, lon = round(lat, 3), round(lon, 3)
        karte = spiel.attribute(lat, lon, region)
        eigen = (names.get(str(zone)) or '').strip().lower()
        for kandidat in (gleich.get(eigen, []) if eigen else []):
            if spiel.contains(spiel.maps[kandidat], lat, lon):
                karte = kandidat
                break
        if karte is None or karte not in bekannt:
            verloren[region] += 1
            continue
        aus.append((str(zone), karte, lat, lon, str(did)))
    return aus, verloren


def main():
    optionen = argparse.ArgumentParser(description=__doc__,
                                       formatter_class=argparse.RawDescriptionHelpFormatter)
    optionen.add_argument('--marker', type=Path, default=STANDARD_MARKER)
    optionen.add_argument('--gebiete', type=Path, default=STANDARD_GEBIETE)
    optionen.add_argument('--lore', type=Path, default=STANDARD_LORE,
                          help='map definitions, still read from the Companion data')
    optionen.add_argument('--ziel', type=Path, default=HIER / 'web')
    optionen.add_argument('--karten', type=Path, default=Path(STANDARD_KARTEN))
    args = optionen.parse_args()

    marker = json.loads(args.marker.read_text(encoding='utf-8'))
    geo = json.loads(args.gebiete.read_text(encoding='utf-8'))
    spiel = GameMaps(args.lore)
    bekannt = {int(karte['idx']) for karte in json.loads(args.karten.read_text(encoding='utf-8'))}

    tabelle = berufe(marker)
    orte, verloren = punkte(marker, spiel, bekannt, zonen(geo))

    # One index per node id, shared by every language and every map file. The
    # game's resource table also lists kinds our placements never show (the
    # cook's field crops, a few scholar plants); they stay in the list and read
    # "no spots recorded" instead of being dropped silently.
    ids = sorted({eintrag[4] for eintrag in orte} | set(tabelle))
    index = {kennung: nummer for nummer, kennung in enumerate(ids)}

    # The map layer works per map; the crafting page lists the game's own areas
    # ("Chetwood", "Imênki Waste"), because a map is not a place a player names.
    karten = defaultdict(lambda: defaultdict(set))   # map -> (lat, lon) -> {type}
    zone_stellen = defaultdict(lambda: defaultdict(set))  # zone -> (lat, lon) -> {type}
    zone_karte = defaultdict(lambda: defaultdict(int))    # zone -> map -> spots
    for zone, karte, lat, lon, kennung in orte:
        nummer = index[kennung]
        karten[karte][(lat, lon)].add(nummer)
        zone_stellen[zone][(lat, lon)].add(nummer)
        zone_karte[zone][karte] += 1
    # Count spots, not variants: one place with "rich" and "normal" is one find.
    pro_zone = defaultdict(lambda: defaultdict(int))
    for zone, stellen in zone_stellen.items():
        for typen in stellen.values():
            for nummer in typen:
                pro_zone[zone][nummer] += 1

    ziel = args.ziel
    # Plain JSON next to the app's script files: the catalogue build reads JSON,
    # the map page loads the same content as window.MQL_*.
    rohdaten = ziel.parent / 'daten' / 'vorkommen'
    rohdaten.mkdir(parents=True, exist_ok=True)
    ordner = ziel / 'vorkommen'
    if ordner.exists():
        for alt in ordner.glob('*.js'):
            alt.unlink()
    ordner.mkdir(exist_ok=True)
    for karte, stellen in karten.items():
        liste = sorted([lat, lon, sorted(typen)] for (lat, lon), typen in stellen.items())
        text = json.dumps(liste, separators=(',', ':'), ensure_ascii=False)
        (ordner / ('%s.js' % karte)).write_text(
            '/* Written by build_vorkommen.py. */\nwindow.MQL_VORKOMMEN_KARTE = %s;\n' % text,
            encoding='utf-8')
        (rohdaten / ('%s.json' % karte)).write_text(text, encoding='utf-8')

    mit_stellen = {nummer for zaehlungen in pro_zone.values() for nummer in zaehlungen}
    zonen_englisch = zonen(geo)
    for sprache in SPRACHEN:
        texte = namen(marker, sprache)
        gegenden = zonen_namen(geo, sprache)
        kopf = []
        for kennung in ids:
            beruf, stufe, englisch = tabelle.get(kennung, ('', 0, kennung))
            name = texte.get(kennung) or englisch or kennung
            kopf.append([kennung, name, beruf, stufe])
        gebiete = []
        for zone in pro_zone:
            name = gegenden.get(zone) or zonen_englisch.get(zone, '')
            if not name or name.startswith(('TBD', 'NAME_ME', 'Landmark Test')):
                continue
            haupt = max(zone_karte[zone].items(), key=lambda paar: paar[1])[0]
            gebiete.append([zone, name, haupt])
        gebiete.sort(key=lambda eintrag: eintrag[1].lower())
        # The item export records which gathering family an item belongs to
        # (`vor`). Sharing it here keeps the crafting list from guessing by
        # name, exactly like the item pages.
        zuordnung = {}
        if ITEMS.is_file():
            for iid, eintrag in json.loads(ITEMS.read_text(encoding='utf-8')).get('items', {}).items():
                if eintrag.get('vor'):
                    zuordnung[str(iid)] = [list(spalte) for spalte in eintrag['vor']]
        inhalt = {'k': kopf,
                  'g': gebiete,
                  'm': [[zone, sorted(pro_zone[zone].items())] for zone, _n, _k in gebiete],
                  'zu': zuordnung}
        text = json.dumps(inhalt, separators=(',', ':'), ensure_ascii=False)
        # Ready-to-merge rows for the central search index (build_suche.py):
        # kind, id, name, context, level. The id is the page address, so it
        # travels as eight-digit uppercase hex, not as the client's decimal.
        fach = berufsnamen(sprache)
        suche = [['o', '%08X' % (int(kennung) & 0xffffffff), kopf[nummer][1],
                  '%s · Stufe %s' % (fach.get(kopf[nummer][2], kopf[nummer][2]),
                                     kopf[nummer][3]),
                  kopf[nummer][3]] for nummer, kennung in enumerate(ids)
                 if nummer in mit_stellen and kopf[nummer][1].strip()]
        (rohdaten / ('suche-vorkommen-%s.json' % sprache)).write_text(
            json.dumps(suche, separators=(',', ':'), ensure_ascii=False), encoding='utf-8')
        (ziel / ('vorkommen-%s.js' % sprache)).write_text(
            '/* Written by build_vorkommen.py. */\nwindow.MQL_VORKOMMEN = %s;\n' % text,
            encoding='utf-8')
        (rohdaten / ('vorkommen-%s.json' % sprache)).write_text(text, encoding='utf-8')
        print('%s: %d Sorten, %d Gebiete, %d Karten, %d Stellen'
              % (sprache, len(kopf), len(gebiete), len(karten), len(orte)))
    if verloren:
        print('ohne Karte:', sum(verloren.values()), dict(sorted(verloren.items())))


if __name__ == '__main__':
    main()
