#!/usr/bin/env python3
"""What disenchanting yields, grouped by the resulting item.

Source is the client's ``disenchantments.xml``. A row names the item that is
disenchanted, the result and the quantity. The site only needs the reverse
question ("where does this currency come from?"), so the generator keeps one
summary per result and loses no row: count, quantity distribution and the
number of different source items.

Writes ``daten/zerlegung.json``.
"""
from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from zonen import LORE  # noqa: E402

ZIEL = ROOT / 'daten/zerlegung.json'


def kennung(roh) -> str:
    try:
        return '%08X' % (int(roh) & 0xffffffff)
    except (TypeError, ValueError):
        return ''


def baue(lore: Path = LORE) -> dict:
    datei = lore / 'disenchantments.xml'
    if not datei.is_file():
        raise SystemExit('MISSING: %s' % datei)
    zahlen: dict[str, Counter] = defaultdict(Counter)
    quellen: dict[str, set] = defaultdict(set)
    namen: dict[str, str] = {}
    gesamt = 0
    for zeile in ET.parse(datei).getroot().iter('disenchantment'):
        quelle = kennung(zeile.get('sourceItemId'))
        ziel = kennung(zeile.get('resultItemId'))
        if not quelle or not ziel:
            continue
        menge = int(zeile.get('quantity') or 1)
        zahlen[ziel][menge] += 1
        quellen[ziel].add(quelle)
        name = (zeile.get('name') or '').strip()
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
