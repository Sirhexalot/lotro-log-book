#!/usr/bin/env python3
"""Named places for the travel planner's "Wo bin ich?" field.

The planner itself knows stable-masters only. A player typing a place – a ruin,
an inn, a camp – gets no answer from that list. This index resolves such names
to a position; the page then takes the nearest stable-master exactly as it does
for a pasted coordinate.

Only places with a landscape map are kept: an interior position has no route in
the game, and the catalogue follows the same rule for map actions. Regions and
areas stay out – they own a frame, not a point.

Output: one compact script per language, loaded by the page only when a search
finds no stable-master.

    python3 tools/build_reise_orte.py
"""
import json
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HIER))

from itemnamen import sauberer_name
DATEN = HIER / 'daten'
WEB = HIER / 'web'
SPRACHEN = ('de', 'en', 'fr')

# Types as the page shows them: 0 = landmark, 1 = named place of a quest giver.
LANDMARKE = 0
ORT = 1


def lies(pfad):
    return json.loads(Path(pfad).read_text(encoding='utf-8'))


def name_aus(eintrag, sprache):
    """The localised name, or nothing. No name, no entry."""
    namen = eintrag.get('name') or {}
    if isinstance(namen, str):
        return namen.strip()
    return (namen.get(sprache) or '').strip()


def sammle(sprache):
    orte = {}

    def merke(name, lat, lon, art):
        # The client export leaves its markup in the strings (`\\q` quotes,
        # `[n]` tags); the catalogue cleans them the same way.
        name = sauberer_name(name, sprache)
        if not name or len(name) < 2 or lat is None or lon is None:
            return
        schluessel = (name.casefold(), round(float(lat), 2), round(float(lon), 2), art)
        orte.setdefault(schluessel, [name, round(float(lat), 2), round(float(lon), 2), art])

    for eintrag in lies(DATEN / 'landmarken.json')['landmarken'].values():
        # `map` is only set where the client shows the place on a landscape map.
        if not eintrag.get('map'):
            continue
        merke(name_aus(eintrag, sprache), eintrag.get('lat'), eintrag.get('lon'), LANDMARKE)

    for giver in lies(DATEN / 'auftraggeber.json')['givers'].values():
        for ort in giver.get('places', []):
            if not ort.get('map') or ort.get('lat') is None:
                continue
            merke(name_aus({'name': ort.get('ort')}, sprache),
                  ort.get('lat'), ort.get('lon'), ORT)

    return sorted(orte.values(), key=lambda e: (e[0].casefold(), e[2], e[1], e[3]))


def baue():
    zahlen = {}
    for sprache in SPRACHEN:
        orte = sammle(sprache)
        inhalt = {'sprache': sprache, 'orte': orte, 'zahl': len(orte)}
        text = json.dumps(inhalt, ensure_ascii=False, separators=(',', ':'))
        (WEB / ('reise-orte-%s.js' % sprache)).write_text(
            '/* Written by tools/build_reise_orte.py. Do not edit. */\n'
            'window.MQL_REISE_ORTE = %s;\n' % text, encoding='utf-8')
        zahlen[sprache] = {'orte': len(orte), 'kb': round(len(text.encode('utf-8')) / 1024)}
    return zahlen


def main():
    for sprache, zahlen in baue().items():
        print(sprache, zahlen)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
