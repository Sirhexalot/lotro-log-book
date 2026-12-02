#!/usr/bin/env python3
"""Instance chests and the set pieces they yield, per class and difficulty.

Source is the client's own data:

- ``containers.xml`` - the chest. It names up to four loot tables: the main
  filtered table (one entry per class), two further filtered tables and a
  trophy, treasure or weighted table. Its name is localized from
  ``labels/<lang>/items.xml`` because a chest is shipped as an item.
- ``loots.xml`` - the tables behind those ids (``tools/lootgraph.py``).
- ``maps/markers/markers-<region>-<x>-<y>.xml`` - marker category 72 carries
  the container id in its ``did`` field, so every chest has a place. Its
  ``parentZoneId`` names the room, and that room is one of the contained
  landblocks of exactly the instances named below.
- ``daten/instanzen.json`` + ``daten/instanzen-roh.jsonl`` - the instance and
  the landblocks it contains; ``landblocks.xml`` names the area of a block.

Only **set pieces** are kept (``daten/sets.json``): a chest's raw table holds
the same gear at every item level, so an unfiltered list would name thousands
of rows and bury the reward. The set is what a player farms a chest for; the
set page names the chest per piece, the instance page names the sets per chest.

Written to ``daten/beute-truhen.json`` (local, like every ``daten/*.json``):

    {"schema": 2, "klassen": {...}, "truhen": {...}, "instanzen": {...}}

Run:

    python3 tools/build_truhen.py
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lootgraph import (ARTEN, WEITERE, kennung, klassen, lade_graph,  # noqa: E402
                       lade_namen, loese, quelle, stufe)
from zonen import LORE, bloecke  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATEN = ROOT / 'daten'
ZIEL = DATEN / 'beute-truhen.json'


def reihe(name: str) -> str:
    """Chest name without its tier suffix, so one series stands together."""
    return re.sub(r'\s*[-–]\s*Tier\s*\d+\s*\+?\s*$', '', name or '', flags=re.I).strip()

# Container attributes that carry equipment, with the client table behind them.
TABELLEN = (
    ('filteredTrophyTableId', 'filteredTrophyTable'),
    ('filteredTrophyTableId2', 'filteredTrophyTable'),
    ('filteredTrophyTableId3', 'filteredTrophyTable'),
    ('trophyListId', 'trophyList'),
    ('treasureListId', 'treasureList'),
    ('weightedTreasureTableId', 'weightedTreasureTable'),
)


def zahl(roh) -> int:
    try:
        return int(roh)
    except (TypeError, ValueError):
        return 0


def marker_ordner(verzeichnis: Path | None = None) -> Path:
    """The newest of the exported marker folders."""
    if verzeichnis is not None:
        return Path(verzeichnis) / 'maps' / 'markers'
    kandidaten = [pfad for pfad in (LORE / 'maps' / 'markers', WEITERE / 'maps' / 'markers')
                  if pfad.is_dir()]
    if not kandidaten:
        raise SystemExit('MISSING: maps/markers (Companion lore dump)')
    return max(kandidaten, key=lambda pfad: pfad.stat().st_mtime)


def marker_zonen(verzeichnis: Path | None = None) -> dict[str, str]:
    """Container id -> parent zone of its chest marker (category 72)."""
    zonen = {}
    for datei in sorted(marker_ordner(verzeichnis).glob('markers-*.xml')):
        for row in ET.parse(datei).getroot():
            if row.get('category') != '72':
                continue
            did = row.get('did') or ''
            zone = row.get('parentZoneId') or ''
            if did and zone:
                zonen.setdefault(did, zone)
    return zonen


def instanz_zonen() -> dict[str, set[str]]:
    """Instance id -> the area and dungeon ids of its landblocks."""
    seiten = json.loads((DATEN / 'instanzen.json').read_text(encoding='utf-8'))['instanzen']
    roh = {}
    pfad = DATEN / 'instanzen-roh.jsonl'
    if pfad.is_file():
        for zeile in pfad.read_text(encoding='utf-8').splitlines():
            eintrag = json.loads(zeile)
            roh[eintrag['id']] = eintrag
    bloecke_ = bloecke(LORE)
    ergebnis = {}
    for ident in seiten:
        eintrag = roh.get(ident) or {}
        zonen = set()
        for vektor in ((eintrag.get('properties') or {})
                       .get('PrivateEncounterTemplate_ContainedLandBlockArray') or []):
            try:
                teile = dict(stueck.split('=') for stueck in vektor['display'].split(','))
                block = (int(float(teile['x'])), int(float(teile['y'])) // 8,
                         int(float(teile['z'])) // 8)
            except (KeyError, ValueError):
                continue
            gefunden = bloecke_.get(block) or {}
            for feld in ('area', 'dungeon'):
                wert = gefunden.get(feld)
                if wert:
                    zonen.add(str(wert))
        if zonen:
            ergebnis[ident] = zonen
    return ergebnis


def pool_rows(graph: dict, kind: str, tabelle: str, tier: str,
              spielbar: list[str], sets: set[str]) -> dict[str, dict]:
    """Set-piece rows per class; ``""`` holds what every class gets on top."""
    knoten = graph.get((kind, tabelle))
    klassenfilter = knoten is not None and any(
        (e.get('requiredClass') or '').strip() for e in knoten)
    kandidaten = ([''] + spielbar) if klassenfilter else ['']
    ergebnis = {}
    for key in kandidaten:
        for row in loese(graph, kind, tabelle, klasse=key or None, tier=tier or None):
            if row['i'] not in sets:
                continue
            ziel = ergebnis.setdefault(key, {}).setdefault(
                row['i'], {'i': row['i'], 'p': 0.0, 'qty': row['qty']})
            ziel['p'] = round(min(1.0, ziel['p'] + row['p']), 5)
            ziel['qty'] = max(ziel['qty'], row['qty'])
    return {key: sorted(rows.values(), key=lambda row: (-row['p'], row['i']))
            for key, rows in ergebnis.items() if rows}


def baue(verzeichnis: Path | None = None) -> dict:
    graph = lade_graph(quelle('loots.xml', verzeichnis))
    klassen_daten = klassen(verzeichnis)
    spielbar = sorted(klassen_daten)
    sets = json.loads((DATEN / 'sets.json').read_text(encoding='utf-8'))['sets']
    # Equipment sets only: the client files traceries and essences as sets too,
    # and those flood a chest with hundreds of entries that are not the gear a
    # player farms the instance for.
    teile = {m['id'] for s in sets.values() for m in s['members']
             if m.get('category') in ('ARMOUR', 'WEAPON', 'JEWELLERY')}
    namen = {art: lade_namen(quelle('labels/%s/items.xml' % art, verzeichnis), art)
             for art in ARTEN}

    orte = marker_zonen(verzeichnis)
    zone_instanz = {}
    for ident, ids in instanz_zonen().items():
        for zone in ids:
            zone_instanz.setdefault(zone, []).append(ident)

    truhen = {}
    seiten = defaultdict(list)
    for c in ET.parse(quelle('containers.xml', verzeichnis)).getroot().iter('container'):
        ident = kennung(c.get('id'))
        zone = orte.get(str(zahl(c.get('id'))))
        if not zone or zone not in zone_instanz:
            continue
        name = c.get('name') or ''
        stufe_wert, stufe_plus = stufe(name)
        klassen_rows = {}
        for attr, kind in TABELLEN:
            tabelle = c.get(attr)
            if not tabelle:
                continue
            for key, rows in pool_rows(graph, kind, tabelle, stufe_wert,
                                       spielbar, teile).items():
                gesammelt = {row['i']: row for row in klassen_rows.get(key) or []}
                for row in rows:
                    alt = gesammelt.get(row['i'])
                    if alt:
                        alt['p'] = round(min(1.0, alt['p'] + row['p']), 5)
                        alt['qty'] = max(alt['qty'], row['qty'])
                    else:
                        gesammelt[row['i']] = dict(row)
                klassen_rows[key] = sorted(gesammelt.values(),
                                           key=lambda row: (-row['p'], row['i']))
        if not klassen_rows:
            continue
        truhen[ident] = {
            'n': name,
            'reihe': reihe(name),
            'tier': stufe_wert,
            'tier_plus': stufe_plus,
            'namen': {art: (namen[art].get(str(zahl(c.get('id')))) or '') for art in ARTEN},
            'klassen': klassen_rows,
        }
        for instanz in zone_instanz[zone]:
            seiten[instanz].append(ident)
    return {
        'schema': 2,
        'truhen': truhen,
        'instanzen': {key: sorted(value) for key, value in sorted(seiten.items())},
        'klassen': {key: wert['namen'] | {'name': wert['name']}
                    for key, wert in klassen_daten.items()},
    }


def main() -> int:
    zerleger = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    zerleger.add_argument('--quelle', type=Path, default=None,
                          help='lore directory; default: the newer of the known dumps')
    zerleger.add_argument('--ziel', type=Path, default=ZIEL)
    optionen = zerleger.parse_args()
    daten = baue(optionen.quelle)
    optionen.ziel.write_text(json.dumps(daten, ensure_ascii=False, separators=(',', ':')),
                             encoding='utf-8')
    gegenstaende = {row['i'] for truhe in daten['truhen'].values()
                    for rows in truhe['klassen'].values() for row in rows}
    print('Truhen: %d, Instanzen: %d, Set-Teile: %d, Größe: %.1f MB'
          % (len(daten['truhen']), len(daten['instanzen']), len(gegenstaende),
             optionen.ziel.stat().st_size / 1048576))
    print('geschrieben: %s' % optionen.ziel)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
