#!/usr/bin/env python3
"""Instance finder entries from the neutral catalogue.

The catalogue's `instances.json` already carries the finder selection: name in
three languages, cluster, type, player limit, group sizes, levels, difficulty
values, the assigned quests, the description and the duration. This builder
adds the site's kind classification and the area of the associated quest from
the site's quest data, plus the matching encounter facts from the catalogue's
`encounters.json` when that file sits next to `instances.json` (weekly
instance, random quests, epic quest). Hidden templates stay out.

    python3 tools/build_instanzen.py
    python3 tools/build_instanzen.py --katalog ~/.cache/llb-catalogue/instances.json

Output is `daten/instanzen.json`.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIER))
from itemnamen import sauberer_name  # noqa: E402

DATEN = HIER / 'daten'
SPRACHEN = ('de', 'en', 'fr')
KATALOG = Path(os.environ.get('LLB_CATALOGUE',
                              Path.home() / '.cache/llb-catalogue')) / 'instances.json'


def lade_katalog() -> dict:
    """Level, map path and area names are equal in every language, so German is
    enough for the join."""
    quelle = DATEN / 'quests-de.json'
    if not quelle.is_file():
        raise SystemExit('MISSING: %s (build_daten.py)' % quelle)
    daten = json.loads(quelle.read_text(encoding='utf-8'))
    return {eintrag['i']: eintrag for eintrag in (daten.get('quests') or daten)}


def _begegnung(encounters: dict, ident: str) -> dict:
    """Encounter facts of one finder instance; hidden templates stay out."""
    row = encounters.get(ident) if isinstance(encounters, dict) else None
    if not isinstance(row, dict) or row.get('hidden'):
        return {}
    facts = {}
    featured = row.get('featured_instance')
    if isinstance(featured, dict):
        featured = {key: str(value) for key, value in featured.items()
                    if key in ('cap_quest', 'non_cap_quest') and value}
        if featured:
            facts['featured_instance'] = featured
    random_quests = []
    for group in row.get('random_bestowal_quests') or []:
        quests = [str(quest) for quest in (group.get('quests') or []) if quest]
        if quests:
            random_quests.append({'count': group.get('count') or 1, 'quests': quests})
    if random_quests:
        facts['random_bestowal_quests'] = random_quests
    epic = row.get('epic_quest')
    if isinstance(epic, dict) and epic.get('quest'):
        facts['epic_quest'] = {'quest': str(epic['quest'])}
        if epic.get('objective') is not None:
            facts['epic_quest']['objective'] = epic['objective']
    return facts


def baue(katalog: Path, quest_katalog: dict | None = None,
         encounters_path: Path | None = None) -> dict:
    katalog = Path(katalog)
    if not katalog.is_file():
        raise SystemExit('MISSING: %s (llb.catalogue.instances)' % katalog)
    if encounters_path is None:
        encounters_path = katalog.parent / 'encounters.json'
    encounters = {}
    if encounters_path and Path(encounters_path).is_file():
        encounters = (json.loads(Path(encounters_path).read_text(encoding='utf-8'))
                      .get('encounters') or {})
    quests = quest_katalog if quest_katalog is not None else lade_katalog()
    seiten = {}
    for definition in json.loads(katalog.read_text(encoding='utf-8'))['instances']:
        ident = definition['id']
        name = definition.get('name') or {}
        if not name.get('de') and not name.get('en'):
            continue
        # The finder type decides the kind; an instance for twelve or more is a
        # raid. Same rule as before, now from the catalogue fields.
        art = ('schlacht' if definition.get('picker') == 'epic_battle' else
               {3: 'scharmuetzel', 4: 'instanz', 6: 'team'}.get(
                   definition.get('type'), 'sonst'))
        sizes = definition.get('group_sizes') or []
        if art == 'instanz' and sizes and min(sizes) >= 12:
            art = 'schlachtzug'
        namen = {sprache: sauberer_name(name.get(sprache) or '', sprache)
                 for sprache in SPRACHEN}
        quest = definition.get('quest')
        record = quests.get(quest) if quest else None
        fk = (record or {}).get('fk') or []
        levels = definition.get('levels') or [None, None]
        cluster_id = definition.get('cluster_id')
        encounter = _begegnung(encounters, ident)
        seiten[ident] = {
            'id': ident,
            'name': namen,
            'type': art,
            'players': definition.get('max_players'),
            'group_sizes': sizes,
            'difficulties': definition.get('difficulties') or [],
            'cluster_id': int(cluster_id) if cluster_id is not None else None,
            'cluster': definition.get('cluster') or {},
            'group_id': definition.get('group'),
            'group': definition.get('group_label') or {},
            'quest': quest,
            'quests': definition.get('quests') or [],
            'level': levels[0],
            'level_max': levels[1] if len(levels) > 1 else None,
            'region': int(fk[0]) if fk else None,
            'area': int(fk[1]) if len(fk) > 1 else (int(fk[0]) if fk else None),
            'path': [str(teil) for teil in (record or {}).get('f') or []],
            'description': definition.get('description') or {sprache: ''
                                                             for sprache in SPRACHEN},
            'duration_minutes': definition.get('duration_minutes'),
            **({'encounter': encounter} if encounter else {}),
        }
    return {'schema': 2, 'instanzen': seiten,
            'zaehler': {'gesamt': len(seiten),
                        'mit_stufe': sum(1 for s in seiten.values() if s['level']),
                        'mit_gebiet': sum(1 for s in seiten.values() if s['area']),
                        'mit_spielerzahl': sum(1 for s in seiten.values() if s['players']) }}


def main() -> int:
    zerleger = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    zerleger.add_argument('--katalog', type=Path, default=KATALOG)
    zerleger.add_argument('--begegnungen', type=Path, default=None,
                          help='encounters.json; default next to --katalog')
    zerleger.add_argument('--ziel', type=Path, default=DATEN / 'instanzen.json')
    optionen = zerleger.parse_args()
    daten = baue(optionen.katalog, encounters_path=optionen.begegnungen)
    optionen.ziel.write_text(json.dumps(daten, ensure_ascii=False, separators=(',', ':')),
                             encoding='utf-8')
    z = daten['zaehler']
    print('instanzen: %d, mit Stufe %d, mit Gebiet %d, mit Spielerzahl %d'
          % (z['gesamt'], z['mit_stufe'], z['mit_gebiet'], z['mit_spielerzahl']))
    print('geschrieben: %s' % optionen.ziel)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
