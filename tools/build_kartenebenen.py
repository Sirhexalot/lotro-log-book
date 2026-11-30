#!/usr/bin/env python3
"""Wild plants, animals, enemies, finds and interior entrances as map layers.

Source: the client's own map markers (`maps/markers/markers-<region>-<x>-<y>.xml`)
with their localised names from `maps/labels/<lang>/markers.xml`. Only the
categories a player can use as a map layer are read:

    77  wild plants        -> pflanzen
    78  animals            -> tiere
    71  enemies            -> gegner
    72  chests/finds       -> truhen or funde, by marker kind
    70  NPCs               -> personen (inside rooms only)
    TO_DUNGEON map links   -> innenkarten

Markers inside a room use the room's own coordinate frame (`dungeons.xml` names
its basemap) and are stored as pin percentages, so they land on the exported
room picture. They never appear on a world map: interior coordinates share no
space with a landscape frame.

Crafting resources (category 50) are **not** repeated here: that layer already
exists (`build_vorkommen.py`). A plant marker standing on a known resource spot
is dropped, so "Pflanzen" and "Vorkommen" never show the same place twice.

Every layer starts switched off. The files are per map and load on demand:

    web/kartenebenen-<lang>.js   window.MQL_EBENEN = {e, k, m}
    web/kartenebenen/<map>-<layer>.js  window.MQL_EBENEN_KARTE = [[lat, lon, kind], …]

A row names a *possible* place from the game data, never a live object: an
enemy marker is not a spawn timer, a chest marker is not a guarantee of loot.

Usage:
    python3 tools/build_kartenebenen.py
    python3 tools/build_kartenebenen.py --lore /path/to/lore
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

HIER = Path(__file__).resolve().parent
REPO = HIER.parent
STANDARD_LORE = Path(
    '/Users/adrian/Applications/LOTRO-Companion-Test/'
    'LotRO Companion/app/data/lore'
)
SPRACHEN = ('de', 'en', 'fr')
# Marker category -> layer id. Order is the order in the filter panel.
# Category 73 ("interactive props": supplies, memories, checkpoints, barrels)
# is deliberately absent: it is a grab bag of quest props, not a layer a player
# can name. Category 70 (NPCs) overlaps the quest-giver and vendor data.
EBENEN = (
    (77, 'pflanzen'), (78, 'tiere'), (71, 'gegner'),
    (72, 'truhen'), (72, 'funde'), (-1, 'innenkarten'),
    (70, 'personen'),
)
# What a landscape layer accepts. NPCs (70) are a room layer: on a world map
# they would only repeat quest givers and vendors.
WELT_KATEGORIEN = {71, 72, 77, 78}
RAUM_KATEGORIEN = WELT_KATEGORIEN | {70}
EBENE_NUMMER = {
    kennung: nummer for nummer, (kennung, _) in enumerate(EBENEN)
    if kennung != 72
}
TRUHEN_NUMMER = next(i for i, (_, ebene) in enumerate(EBENEN) if ebene == 'truhen')
FUNDE_NUMMER = next(i for i, (_, ebene) in enumerate(EBENEN) if ebene == 'funde')
INNENKARTEN_NUMMER = next(i for i, (_, ebene) in enumerate(EBENEN) if ebene == 'innenkarten')
# Use the client's localised marker names to split category 72. Unknown and
# non-container names stay under "Funde"; the patterns describe actual
# containers in each language and are matched on stable DIDs.
TRUHEN_MUSTER = {
    'de': re.compile(r'truhe|kiste|schatulle|kassette|koffer|vorratskiste', re.I),
    'en': re.compile(r'chest|coffer|strongbox|casket|crate|locker|box|\bcache\b', re.I),
    'fr': re.compile(r'coffre|coffret|cassette|caisse|casier|bo[iî]te|\bcache\b', re.I),
}
# Placeholder names that name nothing a player would look for.
PLATZHALTER = re.compile(r'^(test\b|tbd\b|turnin counter$|name_me)', re.I)
MARKE = re.compile(r'\[[a-z]{1,3}\]')
# A plant this close to a recorded crafting spot is that spot, not a second one.
VORKOMMEN_ABSTAND = 0.05

for kandidat in (
    HIER.parents[1] / 'MagicQuestLog' / 'tools',
    HIER.parent / 'MagicQuestLog' / 'tools',
    Path('/Users/adrian/Documents/07_Hobbys/Lotro/MagicQuestLog/tools'),
):
    if (kandidat / 'game_maps.py').is_file():
        sys.path.insert(0, str(kandidat))
        break

from game_maps import GameMaps  # noqa: E402

from zonen import enthaelt as raum_enthaelt  # noqa: E402
from zonen import innenkarten as innenraeume  # noqa: E402
from zonen import ortsname  # noqa: E402
from zonen import pin as raum_pin  # noqa: E402


def raumname(spiel: GameMaps, kennung: int, sprache: str) -> str:
    """The client's room name, cleaned like every other place name.

    Room labels carry `\\q` and line breaks; the site writes typographic quotes
    per language, so a room opened from a vendor page reads like its place.
    """
    name = spiel.name(kennung, sprache) if kennung in spiel.interior else ''
    return ortsname(name, sprache) or name


def sauber(text: str) -> str:
    return MARKE.sub('', text or '').replace('\\q', '"').strip()


def truhen_art(did: int, beschriftung: dict[str, dict[int, str]]) -> bool:
    """Whether this marker kind is explicitly named as a chest/container."""
    return any(
        TRUHEN_MUSTER[sprache].search(beschriftung[sprache].get(did, ''))
        for sprache in TRUHEN_MUSTER
    )


def namen(lore: Path, sprache: str) -> dict[int, str]:
    datei = lore / 'maps' / 'labels' / sprache / 'markers.xml'
    if not datei.is_file():
        return {}
    aus = {}
    for _, knoten in ET.iterparse(datei, events=('end',)):
        if knoten.tag == 'label' and knoten.get('key', '').isdigit():
            aus[int(knoten.get('key'))] = sauber(knoten.get('value') or '')
        knoten.clear()
    return aus


def marker(lore: Path):
    """Every usable marker of the selected categories, one row per source entry."""
    for datei in sorted((lore / 'maps' / 'markers').glob('markers-*.xml')):
        teile = datei.name.split('-')
        if len(teile) < 4 or not teile[1].isdigit():
            continue
        region = int(teile[1])
        with datei.open(encoding='utf-8') as quelle:
            for zeile in quelle:
                if 'category="' not in zeile:
                    continue
                treffer = re.search(
                    r'label="([^"]*)" category="(\d+)" did="(\d+)" parentZoneId="(\d+)" '
                    r'longitude="([-\d.]+)" latitude="([-\d.]+)"', zeile)
                if not treffer:
                    continue
                kategorie = int(treffer.group(2))
                if kategorie not in RAUM_KATEGORIEN:
                    continue
                yield {
                    'region': region,
                    'category': kategorie,
                    'did': int(treffer.group(3)),
                    'zone': int(treffer.group(4)),
                    'lon': float(treffer.group(5)),
                    'lat': float(treffer.group(6)),
                    'label': sauber(treffer.group(1)),
                }


def vorkommen_stellen(ziel: Path) -> dict[int, set[tuple[float, float]]]:
    """Known crafting spots per map, rounded like the plant markers below.

    Without them the plant layer would repeat the resource layer. That must not
    happen silently, so a missing export stops the run instead of producing
    doubled points."""
    aus: dict[int, set[tuple[float, float]]] = defaultdict(set)
    ordner = ziel.parent / 'daten' / 'vorkommen'
    dateien = sorted(ordner.glob('*.json'))
    if not dateien:
        raise SystemExit('MISSING: %s (run build_vorkommen.py first: plants must not '
                         'repeat the resource layer)' % ordner)
    for datei in dateien:
        try:
            kennung = int(datei.stem)
            punkte = json.loads(datei.read_text(encoding='utf-8'))
        except (ValueError, json.JSONDecodeError):
            continue
        for punkt in punkte:
            aus[kennung].add((round(punkt[0] / VORKOMMEN_ABSTAND), round(punkt[1] / VORKOMMEN_ABSTAND)))
    return aus


def innenkarten_uebergaenge(lore: Path, spiel: GameMaps):
    """Yield proven TO_DUNGEON entrances on their world-map coordinate frame."""
    for _, knoten in ET.iterparse(lore / 'maps' / 'links.xml', events=('end',)):
        if knoten.tag == 'link':
            attrs = dict(knoten.attrib)
            try:
                zone, ziel = int(attrs['parentId']), int(attrs['target'])
                lon, lat = map(float, attrs['from'].split('/'))
            except (KeyError, ValueError):
                knoten.clear()
                continue
            if attrs.get('type') == 'TO_DUNGEON' and ziel in spiel.interior:
                # Map-link parent IDs are not consistently geoArea IDs in the
                # client export. Resolve only against real map frames holding
                # this endpoint, preferring the deepest/most precise frame.
                hits = [m for m in spiel.maps.values()
                        if m['bounds'] and spiel.contains(m, lat, lon)]
                hits.sort(key=lambda m: (
                    -spiel.depth(m['id']),
                    abs(lon - (m['west'] + m['east']) / 2) / max(1, m['east'] - m['west']),
                    m['id'],
                ))
                karte = hits[0]['id'] if hits else None
                if karte is not None:
                    yield karte, lat, lon, ziel
        knoten.clear()


def main() -> int:
    optionen = argparse.ArgumentParser(description=__doc__,
                                       formatter_class=argparse.RawDescriptionHelpFormatter)
    optionen.add_argument('--lore', type=Path, default=STANDARD_LORE)
    optionen.add_argument('--ziel', type=Path, default=REPO / 'web')
    args = optionen.parse_args()

    spiel = GameMaps(args.lore)
    beschriftung = {sprache: namen(args.lore, sprache) for sprache in SPRACHEN}
    bekannt = set(spiel.maps)
    vork = vorkommen_stellen(args.ziel)
    raeume = innenraeume(args.lore)

    # One language-neutral kind index: the DID is the stable identity, the name
    # differs per language. Sorted, so every language file lists the same order.
    ids: set[int] = set()
    roh = []
    raum_roh = []
    verworfen = defaultdict(int)
    for eintrag in marker(args.lore):
        raum = raeume.get(eintrag['zone'])
        if raum:
            if not raum_enthaelt(raum, eintrag['lat'], eintrag['lon']):
                verworfen['ausserhalb_raum'] += 1
                continue
            karte = raum['map']
        else:
            if eintrag['category'] not in WELT_KATEGORIEN:
                continue
            karte = spiel.attribute(eintrag['lat'], eintrag['lon'], eintrag['region'])
            if karte is None or karte not in bekannt:
                verworfen['ohne_karte'] += 1
                continue
        if eintrag['category'] == 77 and (
                (round(eintrag['lat'] / VORKOMMEN_ABSTAND), round(eintrag['lon'] / VORKOMMEN_ABSTAND))
                in vork.get(karte, ())):
            verworfen['ist_vorkommen'] += 1
            continue
        did = eintrag['did']
        deutsch = beschriftung['de'].get(did) or eintrag['label']
        if not deutsch or PLATZHALTER.match(deutsch):
            verworfen['ohne_namen'] += 1
            continue
        if eintrag['category'] == 72:
            ebene = TRUHEN_NUMMER if truhen_art(did, beschriftung) else FUNDE_NUMMER
        else:
            ebene = EBENE_NUMMER[eintrag['category']]
        ids.add(did)
        if raum:
            # The room picture is 4:3 and may be cropped; the pin uses its frame.
            x, y = raum_pin(raum, eintrag['lat'], eintrag['lon'])
            raum_roh.append((karte, ebene, did, round(x, 2), round(y, 2)))
        else:
            roh.append((karte, ebene, did,
                        round(eintrag['lat'], 2), round(eintrag['lon'], 2)))

    uebersetzte_karten = {sprache: spiel.names(sprache) for sprache in SPRACHEN}
    uebergaenge = []
    umgebungen: dict[int, set[int]] = defaultdict(set)
    for karte, lat, lon, ziel in innenkarten_uebergaenge(args.lore, spiel):
        uebergaenge.append((karte, INNENKARTEN_NUMMER, ziel, round(lat, 2), round(lon, 2)))
        umgebungen[ziel].add(karte)

    ids.update(row[2] for row in uebergaenge)
    sortiert = sorted(ids)
    index = {kennung: nummer for nummer, kennung in enumerate(sortiert)}

    # One row per (map, layer, kind, spot). The same spot with the same kind
    # appears in several source rows; a player sees one point, not five.
    # Kept per map *and* layer: a visitor who only wants animals never loads
    # the enemy data of a whole landscape.
    karten: dict[tuple[int, int], set[tuple]] = defaultdict(set)
    for karte, ebene, did, lat, lon in roh + uebergaenge:
        karten[(karte, ebene)].add((lat, lon, index[did]))
    # Room points carry pin percentages instead of degrees: their picture is
    # 4:3 and cropped, and no world frame could place them.
    raeume_punkte: dict[tuple[int, int], set[tuple]] = defaultdict(set)
    for karte, ebene, did, x, y in raum_roh:
        raeume_punkte[(karte, ebene)].add((x, y, index[did]))

    ordner = args.ziel / 'kartenebenen'
    rohdaten = args.ziel.parent / 'daten' / 'kartenebenen'
    for alt in ordner.glob('*.js'):
        alt.unlink()
    ordner.mkdir(parents=True, exist_ok=True)
    rohdaten.mkdir(parents=True, exist_ok=True)
    for alt in rohdaten.glob('*.json'):
        alt.unlink()

    je_karte: dict[int, list] = defaultdict(list)
    je_ebene = defaultdict(int)
    for (karte, ebene), stellen in list(karten.items()) + list(raeume_punkte.items()):
        liste = sorted([x, y, art] for x, y, art in stellen)
        text = json.dumps(liste, separators=(',', ':'), ensure_ascii=False)
        name = '%s-%s' % (karte, EBENEN[ebene][1])
        (ordner / ('%s.js' % name)).write_text(
            '/* Written by build_kartenebenen.py. */\nwindow.MQL_EBENEN_KARTE = %s;\n' % text,
            encoding='utf-8')
        (rohdaten / ('%s.json' % name)).write_text(text, encoding='utf-8')
        je_karte[karte].append([ebene, len(liste)])
        je_ebene[ebene] += len(liste)

    for sprache in SPRACHEN:
        bilder = args.ziel.parent / 'webp' / sprache
        kopf = [[kennung, raumname(spiel, kennung, sprache) if kennung in spiel.interior
                 else beschriftung[sprache].get(kennung)
                 or beschriftung['en'].get(kennung)
                 or beschriftung['de'].get(kennung) or str(kennung)]
                for kennung in sortiert]
        inhalt = {
            'e': [[kennung, ebene] for kennung, ebene in EBENEN],
            'k': kopf,
            'm': sorted([karte, sorted(paare)] for karte, paare in je_karte.items()),
            # Room maps: their rows are pin percentages, not degrees. The map
            # app uses this list for direct room links and the interior layers.
            'i': sorted({karte for karte, _ in raeume_punkte}),
            # Interior map -> exterior maps with an evidenced TO_DUNGEON link.
            # Kept localised for the direct room-map links from entity pages.
            'u': {
                str(ziel): [[karte, spiel.name(karte, sprache)]
                            for karte in sorted(karten)]
                for ziel, karten in sorted(umgebungen.items())
            },
            # Room id -> room name, for every room whose picture is exported.
            # A page can link a room directly even when no TO_DUNGEON entrance
            # leads there; the layer names above only cover marker kinds and
            # entrance targets, so those rooms would open without a title.
            # A room without a picture file is not offered: a link to a missing
            # image is worse than no link.
            'r': {
                str(raum): raumname(spiel, raum, sprache)
                for raum in sorted({eintrag['map'] for eintrag in raeume.values()})
                if raum in spiel.interior and (bilder / ('%d.webp' % raum)).is_file()
            },
        }
        text = json.dumps(inhalt, ensure_ascii=False, separators=(',', ':'))
        raum_namen = len(inhalt['r'])
        (args.ziel / ('kartenebenen-%s.js' % sprache)).write_text(
            '/* Written by build_kartenebenen.py. */\nwindow.MQL_EBENEN = %s;\n' % text,
            encoding='utf-8')

    # Which layers exist on which map, without the 20.000 kind names: the
    # filter panel opens with this small file, the names come with the layer.
    # Only landscapes belong here; the room counts travel with the language
    # file the interior view already loads.
    welt_karten = {karte for karte, _ in karten}
    uebersicht = {
        'e': [[kennung, ebene] for kennung, ebene in EBENEN],
        'm': sorted([karte, sorted(paare)] for karte, paare in je_karte.items()
                    if karte in welt_karten),
    }
    (args.ziel / 'kartenebenen-uebersicht.js').write_text(
        '/* Written by build_kartenebenen.py. */\nwindow.MQL_EBENEN_UEBERSICHT = %s;\n'
        % json.dumps(uebersicht, ensure_ascii=False, separators=(',', ':')),
        encoding='utf-8')

    print('Kartenebenen:', sum(je_ebene.values()), 'Punkte,',
          len(je_karte), 'Karten,', len(sortiert), 'Arten')
    print('Ohne Karte:', verworfen['ohne_karte'], '| ist Vorkommen:', verworfen['ist_vorkommen'],
          '| ohne brauchbaren Namen:', verworfen['ohne_namen'],
          '| außerhalb des Raums:', verworfen['ausserhalb_raum'])
    for nummer, (_kennung, ebene) in enumerate(EBENEN):
        print('  %-9s %7d Punkte' % (ebene, je_ebene[nummer]))
    # Only rooms whose picture exists are offered: a direct link to a missing
    # image is worse than no link. Run tools/hole_innenkarten.py and
    # baue_webp.py before this generator when the pictures changed.
    print('Räume mit Bild und Namen: %d' % raum_namen)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
