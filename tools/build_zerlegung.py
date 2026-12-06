#!/usr/bin/env python3
"""What disenchanting yields, grouped by the resulting item.

Source is the neutral client export ``lotro-data/disenchantments.json``. A row
names the item that is disenchanted, the result and the quantity. The site only
needs the reverse question ("where does this currency come from?"), so the
generator keeps one summary per result and loses no row: count, quantity
distribution and the number of different source items.

Writes ``daten/zerlegung.json``.
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATEN = Path('/Users/adrian/Developer/Lotro/lotro-data')
QUELLE = DATEN / 'disenchantments.json'
ZIEL = ROOT / 'daten/zerlegung.json'


def kennung(roh) -> str:
    try:
        return '%08X' % (int(roh) & 0xffffffff)
    except (TypeError, ValueError):
        return ''


def baue(quelle: Path = QUELLE) -> dict:
    if not quelle.is_file():
        raise SystemExit('MISSING: %s (neutral disenchantment export)' % quelle)
    zahlen: dict[str, Counter] = defaultdict(Counter)
    quellen: dict[str, set] = defaultdict(set)
    namen: dict[str, str] = {}
    gesamt = 0
    for zeile in json.loads(quelle.read_text(encoding='utf-8'))['entries']:
        if not zeile.get('result'):
            continue
        quelle_id = kennung(zeile.get('source'))
        ziel = kennung(zeile.get('result'))
        if not quelle_id or not ziel:
            continue
        menge = int(zeile.get('quantity') or 1)
        zahlen[ziel][menge] += 1
        quellen[ziel].add(quelle_id)
        name = ((zeile.get('result_name') or {}).get('en') or '').strip()
        if name and ziel not in namen:
            namen[ziel] = name
        gesamt += 1
    results = {}
    for ziel, mengen in zahlen.items():
        results[ziel] = {
            'rows': sum(mengen.values()),
            'sources': len(quellen[ziel]),
            'quantities': {str(menge): anzahl for menge, anzahl in sorted(mengen.items())},
            'name': namen.get(ziel, ''),
        }
    return {'schema': 1, 'rows': gesamt, 'results': results}


def main() -> int:
    payload = baue()
    ZIEL.write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8')
    print('Zerlegung: %d Zeilen, %d Ergebnisse' % (payload['rows'], len(payload['results'])))
    print('geschrieben: %s' % ZIEL)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
