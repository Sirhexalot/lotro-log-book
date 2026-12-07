#!/usr/bin/env python3
"""Quest givers (Auftraggeber) from the client export, with quests and places.

Reads dependencies only; nothing is written into the game or the plugin.

Sources, all from the neutral client export and the game definitions:

* ``full-dat-*/quests.json`` – every quest's ``Quest_BestowalRoles``; one quest
  can name several givers, and a quest that names none keeps no giver here.
* the NPC export (``npcs-*/raw.jsonl``) – name per language, gender (from the
  name's `[m]`/`[f]` tag), occupation title, greeting, description and the
  entity class that tells a person from a creature or a quest item.
* ``did-positions`` – where a placed entity stands in the client's geo state.

Every position keeps its region; a map id is only attached when the game's own
map tree contains the point. No position is moved to make it fit a map, and a
name is never invented: an entity without a name in all three languages is left
out and counted in the audit.

    python3 build_auftraggeber.py
    python3 build_auftraggeber.py --still
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from tools.sortierung import schluessel

from itemnamen import sauberer_name

ROOT = Path(__file__).resolve().parent
LORE = Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore'
EXPORT = Path('/Users/adrian/Developer/Lotro/lotro-data')
NPC_RAW = EXPORT / 'npcs-2026-11-03/raw.jsonl'
GIVER_NAMES = EXPORT / 'quest-giver-names.json'
POSITIONS = EXPORT / 'did-positions-2026-11-03/positions.jsonl'
FULL_QUESTS = EXPORT / 'full-dat-en-de-fr-2026-11-03/quests.json'
DATEN = ROOT / 'daten'
LANGS = ('de', 'en', 'fr')

# Entity classes in the client export. Anything else stays "unknown" and is
# shown without a type claim.
CLASS_KIND = {1724: 'person', 5785: 'person', 1723: 'creature', 796: 'object'}
SPOT_LIMIT = 0.3          # map units; a larger difference is another place
MAX_PLACES = 8            # a travelling NPC keeps eight clusters at most
LEVEL_RANGE = re.compile(r'^\s*\d{1,3}\s*[-–]\s*\d{1,3}\b')


def identifier(value) -> str:
    number = int(value)
    if not 0 < number <= 0xffffffff:
        raise ValueError('Invalid game ID: %s' % value)
    return '%08X' % number


def clean(value, lang: str) -> str:
    """Readable source text; empty when the export left a template behind."""
    raw = str(value or '')
    if '%s' in raw or '${' in raw or 'key:' in raw:
        return ''
    text = sauberer_name(raw, lang)
    if not text or '%s' in text or '${' in text or 'key:' in text:
        return ''
    return text


def kind_of(raw: dict) -> str:
    kind = CLASS_KIND.get(raw.get('class_index'), 'unknown')
    # An inanimate record of the NPC class is a placed object (bulletin
    # boards, for example), not a person.
    if kind == 'person' and (raw.get('properties') or {}).get('NPC_IsInanimate') == 1:
        return 'object'
    return kind


def quest_links(catalogue: set[str]) -> tuple[dict, dict, Counter]:
    """Quest → all bestowing entities, and quest → first one (its map point)."""
    links: dict[str, list[str]] = {}
    stats = Counter()
    for quest in json.loads(FULL_QUESTS.read_text(encoding='utf-8')):
        ident = quest.get('id')
        if ident not in catalogue:
            stats['quest_not_in_catalogue'] += 1
            continue
        properties = quest.get('properties') or {}
        # A bestower is the dispenser role at objective 0 with action 6 ("Bestow").
        ids = [identifier(role['QuestDispenser_NPC'])
               for role in properties.get('Quest_RoleArray') or []
               if isinstance(role, dict)
               and role.get('Quest_ObjectiveIndex') == 0
               and role.get('QuestDispenser_Action') == 6
               and role.get('QuestDispenser_NPC')]
        if not ids:
            ids = [identifier(role['QuestDispenser_NPC'])
                   for role in properties.get('Quest_BestowalRoles') or []
                   if isinstance(role, dict) and role.get('QuestDispenser_NPC')]
        if ids:
            links[ident] = list(dict.fromkeys(ids))
    primary = {quest: ids[0] for quest, ids in links.items()}
    return links, primary, stats


def giver_records() -> dict[str, dict]:
    """Names, class, title and gender of every bestowing entity."""
    if not GIVER_NAMES.is_file():
        return {}
    return json.loads(GIVER_NAMES.read_text(encoding='utf-8'))['givers']


def npc_records() -> dict:
    """The raw NPC export, keyed by the hex identifier."""
    raw = {}
    if NPC_RAW.is_file():
        with NPC_RAW.open(encoding='utf-8') as handle:
            for line in handle:
                row = json.loads(line)
                raw[row['id']] = row
    return raw


def gender_of(record: dict) -> str | None:
    """The client marks a gender in the name tag (`Carlo Blagrove[mn]`).

    Only NPC records carry one; a creature or object keeps none.
    """
    if record.get('class_index') != 1724:
        return None
    value = (((record.get('properties') or {}).get('Name') or {}).get('value')) or ''
    match = re.search(r'\[([^\]]*)\]', str(value))
    if not match:
        return None
    tag = match.group(1).lower()
    if 'm' in tag:
        return 'MALE'
    if 'f' in tag:
        return 'FEMALE'
    return None


def places_of(did: str, points: dict, maps) -> tuple[list[dict], Counter]:
    """Cluster one entity's game positions and attach a map where one exists."""
    stats = Counter()
    groups: list[dict] = []
    for region, lat, lon, bx, by, cell in sorted(points.get(did, ())):
        for group in groups:
            if group['region'] == region and abs(group['lat'] - lat) <= SPOT_LIMIT \
                    and abs(group['lon'] - lon) <= SPOT_LIMIT:
                count = group['count']
                group['lat'] = (group['lat'] * count + lat) / (count + 1)
                group['lon'] = (group['lon'] * count + lon) / (count + 1)
                group['count'] = count + 1
                break
        else:
            # The block of the first point stands for the cluster: positions
            # that close together share their landblock in the client's data.
            groups.append({'region': region, 'lat': lat, 'lon': lon, 'count': 1,
                           'block': [region, bx, by, cell]})
    spots = []
    for group in groups:
        lat, lon = round(group['lat'], 5), round(group['lon'], 5)
        map_id = maps.attribute(lat, lon, group['region'])
        stats['positions_on_map' if map_id is not None else 'positions_without_map'] += 1
        spots.append({'region': group['region'], 'lat': lat, 'lon': lon, 'map': map_id,
                      'block': group['block']})
    if not spots:
        stats['without_position'] += 1
    spots.sort(key=lambda spot: (spot['map'] is None, spot['map'] or 0,
                                 spot['region'], spot['lat'], spot['lon']))
    if len(spots) > MAX_PLACES:
        stats['places_cut'] += len(spots) - MAX_PLACES
        spots = spots[:MAX_PLACES]
    return spots, stats


def build(catalogue: set[str], maps, known_maps: set[int],
          quest_points: dict[str, list],
          quest_names: dict[str, dict[str, str]] | None = None) -> tuple[dict, dict]:
    quest_names = quest_names or {}
    links, primary, count = quest_links(catalogue)
    raw = npc_records()
    known_givers = giver_records()

    giver_quests: dict[str, list[str]] = defaultdict(list)
    for quest, ids in links.items():
        for entity in ids:
            giver_quests[entity].append(quest)

    points: dict[str, set] = defaultdict(set)
    if POSITIONS.is_file():
        with POSITIONS.open(encoding='utf-8') as handle:
            for line in handle:
                row = json.loads(line)
                if row.get('did') in giver_quests and row.get('instance') == 0 \
                        and row.get('latitude') is not None and row.get('longitude') is not None:
                    points[row['did']].add((int(row.get('region') or 0),
                                            float(row['latitude']), float(row['longitude']),
                                            int(row.get('block_x') or 0),
                                            int(row.get('block_y') or 0),
                                            int(str(row.get('cell') or '0'), 16)))

    givers: dict[str, dict] = {}
    problems = []
    for entity in sorted(giver_quests):
        decimal = str(int(entity, 16))
        record = raw.get(entity, {})
        props = record.get('properties') or {}
        fallback = known_givers.get(entity) or {}
        raw_name = (props.get('Name') or {}).get('texts') or {}
        if not raw_name:
            # Only a real NPC record may stand in for the old NPC label file;
            # quest objects and creatures without a record stay unnamed.
            if fallback.get('class') in (1724, 5785):
                raw_name = fallback.get('name') or {}
        translated = {}
        for lang in LANGS:
            value = clean(raw_name.get(lang), lang)
            if not value:
                # A quest object without a record name still appears on its
                # quests, and those carry the giver's name in every language.
                for quest in giver_quests[entity]:
                    value = clean((quest_names.get(lang) or {}).get(quest), lang)
                    if value:
                        break
            translated[lang] = value
        missing = [lang for lang, value in translated.items() if not value]
        if missing:
            count['without_name'] += 1
            problems.append({'kind': 'missing_name', 'id': entity, 'detail': ','.join(missing)})
            continue
        if any(LEVEL_RANGE.match(value) for value in translated.values()):
            # Bulletin boards whose only recorded name is a level span. A row
            # with that name helps nobody, and no better name exists.
            count['level_range_bestower'] += 1
            problems.append({'kind': 'level_range_bestower', 'id': entity,
                             'detail': translated['de']})
            continue

        title_texts = (props.get('OccupationTitle') or {}).get('texts') or {}
        if not title_texts:
            title_texts = fallback.get('title') or {}
        title = {lang: clean(title_texts.get(lang), lang) for lang in LANGS}
        if not all(title.values()):
            if any(title.values()):
                count['title_incomplete'] += 1
            title = {}

        greeting, description = {}, {}
        if isinstance(props.get('NPC_ActionPicker_GreetingString'), dict):
            greeting = {lang: clean((props['NPC_ActionPicker_GreetingString'].get('texts') or {}).get(lang), lang)
                        for lang in LANGS}
            if not all(greeting.values()) or len(greeting['de']) > 360:
                greeting = {}
        if isinstance(props.get('Description'), dict):
            description = {lang: clean((props['Description'].get('texts') or {}).get(lang), lang)
                           for lang in LANGS}
            if not all(description.values()) or len(description['de']) > 700:
                description = {}

        gender = gender_of(record) or fallback.get('gender')
        spots, spot_stats = places_of(entity, points, maps)
        count.update(spot_stats)
        for spot in spots:
            if spot['map'] is not None and spot['map'] not in known_maps:
                count['unnamed_map'] += 1
                problems.append({'kind': 'map_not_in_catalogue', 'id': entity,
                                 'detail': str(spot['map'])})
                spot['map'] = None

        quests = sorted(set(giver_quests[entity]))
        for spot in spots:
            spot['quest'] = None

        givers[entity] = {
            'id': entity,
            'name': translated,
            **({'title': title} if title else {}),
            'kind': kind_of(record),
            **({'gender': gender} if gender else {}),
            **({'greeting': greeting} if greeting else {}),
            **({'description': description} if description else {}),
            'places': spots,
            'quests': quests,
        }

    # A map link can name a quest only when that quest's own giver point is
    # this entity and sits in the same place. An unnamed bestower cannot carry
    # the link, so the first named one stands in.
    named = {quest: next((ident for ident in ids if ident in givers), None)
             for quest, ids in links.items()}
    for entity, row in givers.items():
        for spot in row['places']:
            if spot['map'] is None:
                continue
            for quest in row['quests']:
                point = quest_points.get(quest)
                if not point or named.get(quest) != entity or point[0] != spot['map']:
                    continue
                if abs(point[1] - spot['lat']) <= 0.25 and abs(point[2] - spot['lon']) <= 0.25:
                    spot['quest'] = quest
                    break

    count['quests_with_giver'] = len(links)
    count['quest_links'] = sum(len(ids) for ids in links.values())
    count['givers'] = len(givers)
    count['givers_with_title'] = sum(1 for row in givers.values() if row.get('title'))
    count['givers_with_greeting'] = sum(1 for row in givers.values() if row.get('greeting'))
    sys.path.insert(0, str(ROOT / 'tools'))
    from zonen import anreichern
    anreichern([(int(ident, 16), spot) for ident, row in givers.items()
                for spot in row['places']])
    # Places in the client's test areas are no live content: the tavern copy of
    # a real NPC goes, and a giver who stands only there keeps no place.
    for row in givers.values():
        row['places'] = [spot for spot in row['places'] if not spot.get('testort')]
    count['givers_with_place'] = sum(1 for row in givers.values() if row['places'])
    count['givers_with_map'] = sum(1 for row in givers.values()
                                   if any(spot['map'] is not None for spot in row['places']))
    count['givers_with_ort'] = sum(1 for row in givers.values()
                                   if any(spot.get('ort') for spot in row['places']))
    count['places_with_bild'] = sum(1 for row in givers.values()
                                    for spot in row['places'] if spot.get('bild'))
    count['givers_with_description'] = sum(1 for row in givers.values() if row.get('description'))
    count['multiple_givers'] = sum(1 for ids in links.values() if len(ids) > 1)
    count['kinds'] = dict(Counter(row['kind'] for row in givers.values()))
    # A quest page links to the giver the game names first, and only when that
    # entity has a page of its own.
    quest_giver = {quest: ident for quest, ident in named.items() if ident is not None}
    return ({'schema': 1, 'givers': givers, 'quest_giver': quest_giver},
            {'schema': 1, 'counts': dict(count),
             'problems': sorted(problems, key=lambda row: (row['kind'], row['id']))})


def search_rows(givers: dict, quests: dict, lang: str) -> dict:
    """One compact row per giver for the central search."""
    rows = []
    for entity, row in givers.items():
        zones = Counter()
        levels = []
        for ident in row['quests']:
            quest = quests.get(ident)
            if not quest:
                continue
            if quest.get('z'):
                zones[quest['z']] += 1
            try:
                levels.append(int(quest.get('l') or 0))
            except ValueError:
                pass
        context = zones.most_common(1)[0][0] if zones else ''
        level = min(levels) if levels else ''
        title = (row.get('title') or {}).get(lang, '')
        rows.append([entity, row['name'][lang], title, context, level])
    rows.sort(key=lambda entry: (schluessel(entry[1]), entry[0]))
    return {'schema': 1, 'lang': lang, 'rows': rows}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--still', action='store_true', help='keine Fortschrittszeilen')
    options = parser.parse_args()

    sys.path.insert(0, str(ROOT.parent / 'MagicQuestLog' / 'tools'))
    from game_maps import GameMaps

    catalogue = {quest['i'] for quest in
                 json.loads((DATEN / 'quests-de.json').read_text(encoding='utf-8'))['quests']}
    karten = json.loads((DATEN / 'karten.json').read_text(encoding='utf-8'))
    known_maps = {int(entry['idx']) for entry in karten}
    quests = {lang: {quest['i']: quest for quest in
                     json.loads((DATEN / ('quests-%s.json' % lang)).read_text(encoding='utf-8'))['quests']}
              for lang in LANGS}
    quest_points = {ident: quest.get('gt') for ident, quest in quests['de'].items()
                    if quest.get('gt')}

    quest_names = {lang: {ident: quest.get('g') for ident, quest in rows.items()
                          if quest.get('g')}
                   for lang, rows in quests.items()}
    source, audit = build(catalogue, GameMaps(LORE), known_maps, quest_points,
                          quest_names)
    (DATEN / 'auftraggeber.json').write_text(
        json.dumps(source, ensure_ascii=False, separators=(',', ':'), sort_keys=True),
        encoding='utf-8')
    (DATEN / 'auftraggeber-pruefung.json').write_text(
        json.dumps(audit, ensure_ascii=False, indent=1, sort_keys=True), encoding='utf-8')
    for lang in LANGS:
        payload = search_rows(source['givers'], quests[lang], lang)
        (DATEN / ('auftraggeber-suche-%s.json' % lang)).write_text(
            json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
            encoding='utf-8')

    if not options.still:
        counts = audit['counts']
        print(json.dumps({key: counts.get(key) for key in (
            'givers', 'quests_with_giver', 'quest_links', 'multiple_givers',
            'givers_with_place', 'givers_with_map', 'givers_with_title',
            'givers_with_greeting', 'givers_with_description', 'without_name',
            'level_range_bestower', 'positions_without_map', 'kinds')},
            ensure_ascii=False, indent=1))
        print('Probleme:', len(audit['problems']))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
