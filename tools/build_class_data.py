#!/usr/bin/env python3
"""Build class/race profiles and compact filtered catalogues from the neutral client export."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path.home() / 'Developer/Lotro/lotro-data'
WEB = ROOT / 'web'
LANGS = ('de', 'en', 'fr')


# The client files races by a numeric code; these are the game's own key names
# for the eight playable races (the same words the catalogue uses elsewhere).
RACE_KEYS = {
    23: 'man', 65: 'elf', 73: 'dwarf', 81: 'hobbit',
    114: 'beorning', 117: 'highelf', 120: 'stoutaxedwarf', 125: 'riverhobbit',
}
# The client's own race order, which the class profiles list their races in.
RACE_ORDER = ('man', 'elf', 'dwarf', 'hobbit', 'beorning', 'highelf',
              'stoutaxedwarf', 'riverhobbit')


def build(classes_path: Path = DATA / 'classes.json',
          class_enums_path: Path = DATA / 'class-enums.json',
          races_path: Path = DATA / 'races-raw.json',
          enums_path: Path = DATA / 'enums' / 'enum-names.json') -> dict:
    neutral_classes = json.loads(classes_path.read_text(encoding='utf-8'))['classes']
    neutral_races = json.loads(races_path.read_text(encoding='utf-8'))['races']
    species = json.loads(enums_path.read_text(encoding='utf-8')).get('Species') or {}
    neutral_enums = json.loads(class_enums_path.read_text(encoding='utf-8'))
    enum_labels = {}
    for enum, key in (('ArmourType', 'armour_type'), ('WeaponType', 'weapon_type')):
        entries = neutral_enums.get(key) or []
        enum_labels[enum] = {
            lang: {entry['key']: (entry.get('names') or {}).get(lang) or entry['key']
                   for entry in entries} for lang in LANGS
        }
        enum_labels[enum]['codes'] = {entry['key']: str(entry['code']) for entry in entries}
    classes = {}
    for entry in neutral_classes:
        key = entry.get('key', '')
        if not key:
            continue
        classes[key] = {
            'names': {lang: (entry.get('name') or {}).get(lang) or key for lang in LANGS},
            'races': [],
            'armour': [{'type': row['type'], 'level': int(row['level'] or 1)}
                       for row in entry.get('armour') or []],
            'weapons': [{'type': row['type'], 'level': int(row['level'] or 1)}
                        for row in entry.get('weapons') or []],
        }
    class_by_code = {entry.get('code'): entry.get('key')
                     for entry in neutral_classes if entry.get('code')}
    races = {}
    for entry in sorted(neutral_races.values(),
                        key=lambda row: RACE_ORDER.index(
                            RACE_KEYS.get(int(row.get('code') or 0), 'man'))):
        key = RACE_KEYS.get(int(entry.get('code') or 0))
        if not key:
            continue
        names = species.get(str(entry.get('code'))) or {}
        races[key] = {
            'names': {lang: re.sub(r'\[[^\]]*\]', '', names.get(lang) or key).strip()
                      for lang in LANGS},
            'classes': [class_by_code[code] for code in entry.get('classes') or []
                        if class_by_code.get(code)],
        }
        for class_key in races[key]['classes']:
            if class_key in classes:
                classes[class_key]['races'].append(key)
    if not classes or not races:
        raise SystemExit('Client class/race data was empty')
    return {'classes': classes, 'races': races, 'enums': enum_labels}


def catalogue_rows(path: Path, variable: str) -> list:
    """Read an existing generated catalogue without importing its JS."""
    text = path.read_text(encoding='utf-8')
    marker = re.search(rf'window\.{re.escape(variable)}\s*=\s*', text)
    if marker is None:
        raise SystemExit(f'Missing {variable} in {path}')
    return json.JSONDecoder().raw_decode(text[marker.end():])[0]


_REQUIREMENTS: dict[str, dict] = {}


def class_code_keys() -> dict[str, str]:
    classes = json.loads((DATA / 'classes.json').read_text(encoding='utf-8'))['classes']
    return {str(entry.get('code')): entry.get('key')
            for entry in classes if entry.get('code') and entry.get('key')}


CLASS_CODE_KEYS = class_code_keys()


def requirements(path: Path) -> dict[str, dict]:
    """Record id -> class and race requirement, from the neutral client dump.

    The requirement names are the game's stable keys (`Hunter`, `man`), joined
    with `;` in the order the client lists them.
    """
    if str(path) in _REQUIREMENTS:
        return _REQUIREMENTS[str(path)]
    classes = json.loads((DATA / 'classes.json').read_text(encoding='utf-8'))['classes']
    class_keys = {str(entry.get('code')): entry.get('key')
                  for entry in classes if entry.get('code') and entry.get('key')}
    found = {}
    for record in json.loads(path.read_text(encoding='utf-8')):
        blob = (record.get('properties') or {}).get('DefaultPermissionBlobStruct') or {}
        row = {}
        keys = [class_keys.get(str(code)) for code in
                blob.get('Usage_RequiredClassList') or []]
        keys = [key for key in keys if key]
        if keys:
            row['requiredClass'] = ';'.join(keys)
        races = [RACE_KEYS.get(int(code)) for code in
                 blob.get('Usage_RequiredRaces') or []]
        races = [race for race in races if race]
        if races:
            row['requiredRace'] = ';'.join(races)
        if isinstance(blob.get('Usage_MinLevel'), int) and blob['Usage_MinLevel'] > 1:
            row['minLevel'] = blob['Usage_MinLevel']
        # The client defaults a quest without a level to 1 (as its own export does).
        level = (record.get('properties') or {}).get('Quest_ChallengeLevel')
        row['level'] = int(level) if isinstance(level, int) else 1
        found[record['id']] = row
    _REQUIREMENTS[str(path)] = found
    return found


def catalogue_data(lang: str) -> dict:
    """Build compact, localized catalogues with their explicit class/race rules."""
    quest_rows = catalogue_rows(WEB / f'daten-{lang}.js', 'MQL_QUESTS')
    deed_rows = catalogue_rows(WEB / f'daten-taten-{lang}.js', 'MQL_QUESTS')
    base = DATA / 'full-dat-en-de-fr-2026-11-03'
    quests = requirements(base / 'quests.json')
    deeds = requirements(base / 'deeds.json')
    deed_rules = json.loads((DATA / 'deed-requirements.json').read_text(encoding='utf-8'))['deeds']
    for deed, row in deed_rules.items():
        entry = deeds.setdefault(deed, {})
        if row.get('class'):
            entry['requiredClass'] = CLASS_CODE_KEYS.get(str(row['class']), '')
        if row.get('race'):
            entry['requiredRace'] = RACE_KEYS.get(int(row['race']), '')
    def optional_name(value):
        text = str(value or '').strip()
        return '' if text.lower() in ('other', 'none', 'unknown') else text

    def compact(rows, source):
        found = []
        for row in rows:
            raw = source.get(row['i'])
            if raw is None:
                continue
            # The class page promises the level shown in its own column. For
            # quests and deeds that is the catalogue level `l`, not the
            # prerequisite `minLevel` from the client XML: the latter kept
            # level-130 deeds in a level-123 list.
            try:
                level = int(float(row.get('l') or 0))
            except (TypeError, ValueError):
                level = 0
            if level <= 0:
                try:
                    level = int(float(raw.get('minLevel') or raw.get('level') or 0))
                except (TypeError, ValueError):
                    level = 0
            if level < 0:
                level = 0
            rewards = sorted({str(reward[0]) for reward in row.get('rw') or []
                              if reward and reward[0]})
            try:
                points = int(row.get('lp') or 0)
            except (TypeError, ValueError):
                points = 0
            flags = [key for key in ('dy', 'rp', 'ix', 'ls') if row.get(key)]
            if row.get('gr') == 1:
                flags.append('gr1')
            elif row.get('gr') == 2:
                flags.append('gr2')
            places = []
            for index, labels in enumerate(row.get('geo') or []):
                labels = list(labels or [])
                keys = row.get('gek') or []
                key_path = list(keys[index]) if index < len(keys) and keys[index] else []
                region = optional_name(labels[0] if len(labels) > 0 else '')
                zone = optional_name(labels[1] if len(labels) > 1 else '')
                area = optional_name(labels[2] if len(labels) > 2 else '')
                if not (region or zone or area):
                    continue
                places.append({
                    'region': region, 'zone': zone, 'area': area,
                    'region_key': key_path[0] if len(key_path) > 0 else '',
                    'zone_key': key_path[1] if len(key_path) > 1 else '',
                    'area_key': key_path[2] if len(key_path) > 2 else '',
                })
            region_name = places[0]['region'] if places else optional_name(row.get('r'))
            zone_name = places[0]['zone'] if places else optional_name(row.get('z'))
            if not zone_name and places and places[0].get('area'):
                zone_name = places[0]['area']
            found.append([row['i'], row['n'], level,
                          raw.get('requiredClass', ''), raw.get('requiredRace', ''),
                          region_name, zone_name,
                          flags, rewards, points, places])
        return found
    return {'quests': compact(quest_rows, quests), 'deeds': compact(deed_rows, deeds)}


def schreib_proficiency(profile: dict | None = None) -> None:
    """Klassen-Proficiencys ohne Sprache: Rüstungs- und Waffenart mit Lernstufe.

    Die Eignungsprüfung im Browser braucht beides, um zu unterscheiden, ob ein
    Gegenstand nur so aussieht, als passe er, oder ob die Klasse ihn wirklich
    führen darf (ein Hunter trägt keine schwere Rüstung und keine Schilde).
    """
    profile = profile or build()
    tabelle = {
        key: {'a': {eintrag['type']: eintrag['level'] for eintrag in cls['armour']},
              'w': {eintrag['type']: eintrag['level'] for eintrag in cls['weapons']}}
        for key, cls in profile['classes'].items()
    }
    (WEB / 'klassen-proficiency.js').write_text(
        '/* Generated from the LOTRO client lore. Do not edit by hand. */\n'
        f'window.MQL_KLASSEN_PROFICIENCY={json.dumps(tabelle, ensure_ascii=False, separators=(",", ":"))};\n',
        encoding='utf-8',
    )


def write() -> None:
    # One parse for all three languages and the neutral proficiency table.
    profile = build()
    for lang in LANGS:
        (WEB / f'klassen-{lang}.js').write_text(
            '/* Generated from the LOTRO client lore. */\n'
            f'window.MQL_KLASSEN={json.dumps(profile, ensure_ascii=False, separators=(",", ":"))};\n',
            encoding='utf-8',
        )
        catalogues = catalogue_data(lang)
        (WEB / f'klassen-katalog-{lang}.js').write_text(
            '/* Generated from the LOTRO client lore and localized web catalogues. */\n'
            f'window.MQL_KLASSEN_KATALOG={json.dumps(catalogues, ensure_ascii=False, separators=(",", ":"))};\n',
            encoding='utf-8',
        )
    # Sprachneutral: der Gegenstandskatalog spricht die Typ-Schlüssel des
    # Clients (HEAVY, BOW …), eine Tabelle genügt für alle drei Sprachen.
    schreib_proficiency(profile)


if __name__ == '__main__':
    write()
