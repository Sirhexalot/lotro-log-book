#!/usr/bin/env python3
"""Chests and their loot, tied to the place where they stand.

Source is the client's ``containers.xml`` (the chest itself), ``loots.xml``
(the trophy and filtered tables behind it) and the position export. A chest is
shipped as an item, so its name is localized from ``labels/<lang>/items.xml``;
its position resolves through the same landblocks as vendors and quest givers.

The site uses this for the "where from" of barter currencies: the Token of
Resolution sits in the chests of Agoroth and Woe of the Willow, not in the
Remmorchant chests.

Writes ``daten/behaelter.json``.
"""
from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from zonen import LORE, bloecke, ort, zonen  # noqa: E402
from build_instanz_beute import gewicht, lade_graph, lade_namen  # noqa: E402

ZIEL = ROOT / 'daten/behaelter.json'
EXPORT = Path('/Users/adrian/Documents/07_Hobbys/Lotro/Companion-Test/source-exporter')
POSITIONS = EXPORT / 'did-positions-2026-11-03/positions.jsonl'
SPRACHEN = ('de', 'en', 'fr')


def kennung(roh) -> str:
    try:
        return '%08X' % (int(roh) & 0xffffffff)
    except (TypeError, ValueError):
        return ''


def chance(eintrag, gesamt: float) -> float:
    if eintrag.get('dropFrequency') is not None:
        return float(eintrag.get('dropFrequency') or 0)
    return (gewicht(eintrag) / gesamt) if gesamt else 0.0


def loese(graph: dict, kind: str, kennung_id: str, faktor: float = 1.0,
          tiefe: int = 0, pfad: frozenset = frozenset(), tier: str = '') -> list[dict]:
    """Rows of (item, quantity, chance) for one table.

    Unlike the instance-chest resolver this keeps the quantity and the
    difficulty a filtered table entry requires. A zero quantity means "not
    stated"; the caller treats it as one.
    """
    knoten = graph.get((kind, kennung_id))
    if knoten is None or tiefe > 8 or (kind, kennung_id) in pfad:
        return []
    pfad = pfad | {(kind, kennung_id)}
    if knoten.tag == 'itemsTable':
        gesamt = sum(gewicht(e) for e in knoten) or 1.0
        rows = []
        for e in knoten:
            if e.get('itemId'):
                rows.append({'i': kennung(e.get('itemId')),
                             'qty': int(e.get('quantity') or 1),
                             'p': round(faktor * chance(e, gesamt), 4),
                             'tier': (e.get('requiredDifficulty') or tier).strip()})
        return rows
    if knoten.tag not in ('trophyList', 'treasureList', 'weightedTreasureTable',
                          'filteredTrophyTable'):
        return []
    gesamt = sum(gewicht(e) for e in knoten) or 1.0
    rows = []
    for e in knoten:
        eigen_tier = (e.get('requiredDifficulty') or tier or '').strip()
        # A filtered table names alternatives, not a weighted pool: exactly the
        # entry whose class or difficulty matches applies, so it is certain.
        anteil = 1.0 if knoten.tag == 'filteredTrophyTable' else chance(e, gesamt)
        if e.get('itemId'):
            rows.append({'i': kennung(e.get('itemId')),
                         'qty': int(e.get('quantity') or 1),
                         'p': round(faktor * anteil, 4),
                         'tier': eigen_tier})
            continue
        unter_kind = ('itemsTable' if e.get('treasureGroupProfileId')
                      else 'trophyList' if e.get('trophyListId')
                      else 'weightedTreasureTable' if e.get('weightedTreasureTableId')
                      else '')
        unter_id = (e.get('treasureGroupProfileId') or e.get('trophyListId')
                    or e.get('weightedTreasureTableId'))
        if not unter_kind or not unter_id:
            continue
        for row in loese(graph, unter_kind, unter_id,
                         faktor * anteil, tiefe + 1, pfad, eigen_tier):
            rows.append(row)
    return rows


def positions(ids: set[str]) -> dict[str, dict]:
    """Block and cell of the given chest ids."""
    gefunden = {}
    with POSITIONS.open(encoding='utf-8') as strom:
        for zeile in strom:
            eintrag = json.loads(zeile)
            did = eintrag.get('did')
            if did in ids:
                gefunden[did] = eintrag
    return gefunden


def baue() -> dict:
    graph = lade_graph(LORE / 'loots.xml')
    namen = {sprache: lade_namen(LORE / 'labels' / sprache / 'items.xml', sprache)
             for sprache in SPRACHEN}
    container = list(ET.parse(LORE / 'containers.xml').getroot().iter('container'))
    ids = {kennung(c.get('id')) for c in container}
    orte_roh = positions(ids)
    karte = bloecke(LORE)
    zonen_namen = zonen(LORE)
    seiten = {}
    for c in container:
        ident = kennung(c.get('id'))
        rows = []
        # A filtered table with difficulty rows describes the scaling tiers;
        # its base barter list would double the guaranteed amount, so it is
        # used only when no tier row names the same item.
        filtered = loese(graph, 'filteredTrophyTable', c.get('filteredTrophyTableId') or '')
        barter = loese(graph, 'trophyList', c.get('barterTrophyListId') or '')
        tiers = {row['i'] for row in filtered if row['tier']}
        rows.extend(filtered)
        rows.extend(row for row in barter
                    if not (row['i'] in tiers and not row['tier']))
        if not rows:
            continue
        # The chest's own name is localized; the English name carries the tier.
        name = {sprache: namen[sprache].get(str(int(c.get('id'))), '') for sprache in SPRACHEN}
        roh = c.get('name') or ''
        tier = ''
        treffer = re.search(r'Tier\s*([0-9]+(?:\+)?)', roh, re.I)
        if treffer:
            tier = treffer.group(1)
        position = orte_roh.get(ident) or {}
        area = 0
        if position:
            block = karte.get((position.get('region'), position.get('block_x'),
                               position.get('block_y')))
            if block:
                area, _dungeon = ort(block, int(str(position.get('cell') or '0'), 16))
        area_name = {}
        zonen_eintrag = zonen_namen.get(area) if area else None
        if zonen_eintrag:
            area_name = zonen_eintrag.get('name') or {}
        seiten[ident] = {
            'id': ident,
            'name': {sprache: name[sprache] or roh for sprache in SPRACHEN},
            'tier': tier,
            'area': area,
            'area_name': area_name,
            'items': rows,
        }
    return {'schema': 1, 'behaelter': seiten}


def main() -> int:
    payload = baue()
    ZIEL.write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8')
    print('Behälter: %d' % len(payload['behaelter']))
    print('geschrieben: %s' % ZIEL)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
