#!/usr/bin/env python3
"""When a legendary item can be reforged — the client's own table.

The client stores the curve "character level → item level" as progression
1879422471; the highest legendary item level is the game's current cap. A
level-123 hunter at item level 415 cannot reforge before level 126 (item level
449); that is the answer the advisor needs instead of a list of unrelated items.

Both inputs are neutral: the curve comes from `lotro-data/progressions.json`
(an array progression), the cap is the constant the game ships with. LOTRO
Companion writes it into `game.xml` from a hard-coded builder value, so there is
no client record to read; the constant stays here, named, instead of a hidden
fallback.

    python3 tools/build_umschmieden.py
"""
import json
import os
from pathlib import Path

HIER = Path(__file__).resolve().parents[1]
WEB = HIER / 'web'
LOTRO_DATA = Path(os.environ.get('MQL_DATA', Path.home() / 'Developer' / 'Lotro' / 'lotro-data'))
PROGRESSIONS = LOTRO_DATA / 'progressions.json'
PROGRESSION = '1879422471'
# Highest legendary item level (Companion's game.xml: maxLegendaryItemLevel).
HOECHSTE_GEGENSTANDSSTUFE = 570


def stufen() -> dict:
    if not PROGRESSIONS.is_file():
        raise SystemExit('MISSING %s' % PROGRESSIONS)
    daten = json.loads(PROGRESSIONS.read_text(encoding='utf-8'))
    key = '%08X' % int(PROGRESSION)
    if (daten.get('kinds') or {}).get(key) != 'array':
        raise SystemExit('Progression %s fehlt als Array-Kurve' % PROGRESSION)
    punkte = (daten.get('progressions') or {}).get(key) or []
    if not punkte:
        raise SystemExit('Progression %s fehlt' % PROGRESSION)
    # Nur die Stufen mitnehmen, auf denen die Gegenstandsstufe wirklich steigt.
    steigend, letzte = [], None
    for level, gegenstandsstufe in punkte:
        stufe = int(gegenstandsstufe)
        if stufe != letzte:
            steigend.append([int(level), min(stufe, HOECHSTE_GEGENSTANDSSTUFE)])
            letzte = stufe
    return {'max': HOECHSTE_GEGENSTANDSSTUFE, 'stufen': steigend}


def schreibe(daten: dict, ziel: Path | None = None) -> Path:
    ziel = ziel or WEB
    ziel.mkdir(parents=True, exist_ok=True)
    pfad = ziel / 'umschmieden.js'
    pfad.write_text(
        '/* Written by build_umschmieden.py. Do not edit by hand. */\n'
        'window.MQL_UMSCHMIEDEN = %s;\n'
        % json.dumps(daten, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    return pfad


def main() -> int:
    daten = stufen()
    pfad = schreibe(daten)
    print('Umschmieden: %d Stufen, höchste Gegenstandsstufe %d, %d Bytes'
          % (len(daten['stufen']), daten['max'], pfad.stat().st_size))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
