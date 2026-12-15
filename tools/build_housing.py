#!/usr/bin/env python3
"""Housing records from the neutral catalogue.

Reads `housing.json` from the published catalogue (`LLB_CATALOGUE`, default
`~/.cache/llb-catalogue`). The 2026-12-15 build adds localised
`characteristic_traits` to 225 houses and the template fields
`house_plots`, `initial_instances`, `rollout_step` and `occupancy_threshold`
to every homestead. Developer test templates and their houses are not live
content and stay out, like the client's test areas for other entities.

Output: `daten/housing.json`, consumed by `tools/build_php_data.py` ->
`phpdata/<lang>/housing-index.json`.

    python3 tools/build_housing.py
    python3 tools/build_housing.py --katalog ~/.cache/llb-catalogue
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parents[1]
DATEN = HIER / 'daten'
SPRACHEN = ('de', 'en', 'fr')
KATALOG = Path(os.environ.get('LLB_CATALOGUE', Path.home() / '.cache' / 'llb-catalogue'))

sys.path.insert(0, str(HIER / 'tools'))
from platzhalter import ist_platzhalter  # noqa: E402

# The template names are the developers' test records ("Estate Test Template",
# "Kinship Keep Prototype"); their houses are test lots. They are not live
# neighbourhoods a player can visit, so they get no entry.
TESTVORLAGEN = {'700244DB', '70059A0C'}


def _text(wert) -> dict:
    if not isinstance(wert, dict):
        return {}
    out = {}
    for sprache in SPRACHEN:
        text = str(wert.get(sprache) or '').strip()
        if text:
            out[sprache] = text
    return out


def _name(wert) -> dict:
    return _text(wert)


def baue(katalog: Path) -> dict:
    quelle = Path(katalog) / 'housing.json'
    if not quelle.is_file():
        raise SystemExit('MISSING: %s (neutral housing catalogue)' % quelle)
    roh = json.loads(quelle.read_text(encoding='utf-8'))
    haeuser = roh.get('houses') or {}
    vorlagen = roh.get('homesteads') or {}

    sieden = {}
    for sid, vorlage in vorlagen.items():
        if sid in TESTVORLAGEN:
            continue
        name = _name(vorlage.get('name'))
        if not name or ist_platzhalter(name):
            continue
        eintrag = {
            'id': sid,
            'name': name,
            'house_plots': vorlage.get('house_plots'),
            'initial_instances': vorlage.get('initial_instances'),
            'rollout_step': vorlage.get('rollout_step'),
            'occupancy_threshold': vorlage.get('occupancy_threshold'),
            'houses': [],
        }
        sieden[sid] = eintrag

    for hid, haus in haeuser.items():
        vorlage_id = (haus.get('homestead') or {}).get('id')
        if vorlage_id is None:
            continue
        sid = '%08X' % int(vorlage_id)
        if sid not in sieden:
            continue
        adresse = _name(haus.get('address'))
        if not adresse or ist_platzhalter(adresse):
            continue
        merkmale = []
        for merkmal in haus.get('characteristic_traits') or []:
            text = _name((merkmal or {}).get('name'))
            if text and not ist_platzhalter(text) and text not in merkmale:
                merkmale.append(text)
        typ = _name((haus.get('type') or {}).get('name'))
        beschreibung = _name(haus.get('description'))
        eintrag = {
            'id': hid,
            'address': adresse,
            'type': typ,
            'description': beschreibung,
            'characteristics': merkmale,
        }
        if haus.get('premium'):
            eintrag['premium'] = True
        if haus.get('kinship'):
            eintrag['kinship'] = True
        if haus.get('value_tier') is not None:
            eintrag['value_tier'] = haus.get('value_tier')
        sieden[sid]['houses'].append(eintrag)

    for eintrag in sieden.values():
        eintrag['houses'].sort(key=lambda row: ((row['address'].get('en')
                                                  or row['address'].get('de')
                                                  or row['address'].get('fr') or ''),
                                                 row['id']))

    reihenfolge = sorted(
        sieden, key=lambda sid: ((sieden[sid]['name'].get('en')
                                  or sieden[sid]['name'].get('de')
                                  or sieden[sid]['name'].get('fr') or ''), sid))
    geordnet = {sid: sieden[sid] for sid in reihenfolge}
    return {
        'schema': 1,
        'counts': {
            'homesteads': len(geordnet),
            'houses': sum(len(row['houses']) for row in geordnet.values()),
            'test_templates': len(TESTVORLAGEN),
            'catalogue_homesteads': len(vorlagen),
            'catalogue_houses': len(haeuser),
        },
        'homesteads': geordnet,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--katalog', type=Path, default=KATALOG)
    parser.add_argument('--ziel', type=Path, default=DATEN / 'housing.json')
    optionen = parser.parse_args()
    payload = baue(optionen.katalog)
    optionen.ziel.parent.mkdir(parents=True, exist_ok=True)
    optionen.ziel.write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                             encoding='utf-8')
    z = payload['counts']
    print('housing: %d homesteads, %d houses (%d test templates omitted, catalogue %d/%d)'
          % (z['homesteads'], z['houses'], z['test_templates'],
             z['catalogue_homesteads'], z['catalogue_houses']))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
