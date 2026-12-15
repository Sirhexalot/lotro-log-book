"""Read the neutral catalogue (`catalogue.json`) for the web build.

The website used to load the plugin's Lua files through `lupa`. Both consumers
now read the same `catalogue.json`, which the builder writes from the DAT
export: quests, deeds and the area tree. The plugin's short keys (`n`, `vl`)
exist only for the client file and stay out of the catalogue; this module maps
the readable fields onto the compact shape the rest of `build_daten.py`
already uses, so the output of the web build does not change.

Hidden test and developer entries (`"hidden": true`) are dropped here, exactly
like the Lua writer drops them: the decision is stored in the data, the
consumers apply it. Names that are developer placeholders ("TBD - …", "DNT - …")
are dropped as well; the catalogue has no flag for every one of them, so the
shared rule in `platzhalter.py` applies here too.
"""
from __future__ import annotations

import json
from pathlib import Path

SCHEMA = 3
SUPPORTED_SCHEMAS = (3,)
POINT_KEYS = {'map_id': 'gm', 'moormap': 'map', 'latitude': 'lat', 'longitude': 'lon'}
REWARD_LETTERS = {'item': 'i', 'choice': 'c', 'title': 't', 'virtue': 'v',
                  'trait': 'tr', 'emote': 'e'}


def load(directory):
    directory = Path(directory)
    catalogue = json.loads((directory / 'catalogue.json').read_text(encoding='utf-8'))
    if catalogue.get('schema') not in SUPPORTED_SCHEMAS:
        raise SystemExit('unsupported catalogue schema in %s: %r'
                         % (directory, catalogue.get('schema')))
    details = {}
    for locale, name in (catalogue.get('detail_files') or {}).items():
        details[locale] = json.loads((directory / name).read_text(encoding='utf-8'))['entries']
    return catalogue, details


def point(point):
    return {POINT_KEYS.get(key, key): value for key, value in point.items()}


def steps(value):
    return [{'i': step['index'], 'n': list(step['text']),
             'g': [{key: goal[readable] for readable, key in
                    (('text', 't'), ('condition', 'k'), ('count', 'c')) if readable in goal}
                   for goal in step['goals']]}
            for step in value]


def rewards(value):
    out = []
    for entry in value:
        letter = REWARD_LETTERS[entry['kind']]
        if entry['kind'] in ('item', 'choice'):
            row = [letter, entry['name'], entry['quality'], entry['level']]
            if entry['kind'] == 'item':
                row.append(entry['count'])
            row.append(entry['bound'])
            row.append(entry['item_id'])
            out.append(row)
        else:
            out.append([letter, entry['name']])
    return out


def detail(value):
    out = {'d': value.get('description', ''),
           's': steps(value.get('steps') or []),
           't': [point(item) for item in value.get('targets') or []]}
    if 'rewards' in value:
        out['rw'] = rewards(value['rewards'])
    if 'hunting_hints' in value:
        out['h'] = [point(item) for item in value['hunting_hints']]
    if 'quest_hints' in value:
        out['hz'] = [point(item) for item in value['quest_hints']]
    return out


def record(entry):
    """A catalogue entry -> the compact record shape the web build expects."""
    out = {'id': entry['id'], 'name': entry['name'],
           'l': entry['level'] if entry['level'] is not None else '',
           'p': [{'k': part['key'], 'n': part['label']} for part in entry['path']]}
    simple = (('replaced_by', 'replaced_by'), ('monster_play', 'mp'),
              ('step_count', 'sc'), ('scaling', 'ls'),
              ('next_quest', 'nq'), ('repeatable', 'rp'), ('daily_reset', 'dy'),
              ('time_limit', 'tl'), ('fellowship', 'gr'), ('instance', 'ix'),
              ('lotro_points', 'lp'), ('giver', 'g'), ('requires_quests', 'v'),
              ('requires_any', 'vo'), ('min_level', 'vl'), ('requires_other', 'vb'),
              ('session_play', 'x'), ('mutually_exclusive', 'ex'))
    for readable, short in simple:
        if readable not in entry:
            continue
        value = entry[readable]
        if readable in ('monster_play', 'scaling', 'requires_other', 'session_play'):
            out[short] = 1
        else:
            out[short] = value
    # A list-only technical entry (no playable task) stays a real boolean:
    # `one_time()` checks `is True`, `relevant()` checks `=== true`.
    if entry.get('technical'):
        out['technical'] = True
    for key in ('shareable', 'raid', 'contains_instance_quest',
                'can_bestow_inside_instance', 'show_raid_in_journal', 'auto_share'):
        if entry.get(key):
            out[key] = True
    cost = entry.get('pay_to_repeat_cost')
    if isinstance(cost, int) and not isinstance(cost, bool) and cost > 0:
        out['pay_to_repeat_cost'] = cost
    if 'giver_position' in entry:
        out['gt'] = point(entry['giver_position'])
    if 'reputation' in entry:
        out['rf'] = [entry['reputation']['faction_id'], entry['reputation']['tier']]
    if 'previous_quests' in entry:
        out['pq'] = list(entry['previous_quests'])
    # Explicit structure fields from the neutral catalogue (language-neutral).
    # `build_daten.py` resolves the place keys through `area_tree` and maps the
    # deed type to the localized label; the raw fields stay available here.
    for key in ('regions', 'zones', 'areas', 'place_sources',
                'type', 'class', 'deed_filter', 'deed_tab', 'deed_group',
                'category_id', 'topic', 'origin', 'event', 'world_event_ids'):
        if key in entry and entry[key] is not None:
            out[key] = entry[key]
    # Catalogue schema 3: epic chain/station membership travels unchanged.
    if entry.get('epic'):
        out['epic'] = entry['epic']
    return out


def placeholder_ids(catalogue, kind) -> set:
    """Ids whose name is a developer marker in any language.

    The catalogue hides its own `hidden_reason: placeholder` entries (DNT,
    HIDING CONTENT) but carries names such as "TBD - Switchstate Evil A" as
    ordinary records. One page serves DE/EN/FR, so one marker hides the entry
    in all of them.
    """
    from platzhalter import ist_platzhalter
    ids = set()
    for entries in (catalogue.get(kind) or {}).values():
        for entry in entries:
            if ist_platzhalter(entry.get('name')):
                ids.add(entry['id'])
    return ids


def records(catalogue, details, locale, art):
    """Visible records plus the already merged details (quests and deeds)."""
    kind = 'deeds' if art == 'taten' else 'quests'
    detail_entries = details.get(locale, {})
    markers = placeholder_ids(catalogue, kind)
    out = []
    for entry in catalogue[kind][locale]:
        if entry.get('hidden') or entry['id'] in markers:
            continue
        item = record(entry)
        item.update(detail(detail_entries.get(entry['id'], {})))
        out.append(item)
    return out


def area_names(catalogue):
    """English area name -> localized names, as the map naming expects it."""
    return catalogue.get('area_names') or {}


# --- geography (catalogue schema 2) -----------------------------------

def resolve_area_key(key, aliases):
    """Resolve a stored region/zone/area key through `area_aliases`.

    Aliases can form a chain in a future catalogue; a cycle or an unknown key
    stays as it is instead of looping. Key parsing never splits on ':'.
    """
    key = str(key or '')
    aliases = aliases or {}
    seen = set()
    while key in aliases and key not in seen:
        seen.add(key)
        key = str(aliases[key])
    return key


def load_areas(directory):
    """Read the optional `areas.json` next to `catalogue.json`.

    `areas.json` is its own schema 1 document (`kind: "areas"`). Older
    catalogue builds do not have it; callers get an empty mapping then.
    """
    path = Path(directory) / 'areas.json'
    if not path.is_file():
        return {'areas': {}, 'regions': {}, 'territories': {}, 'counts': {}}
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('schema') != 1:
        raise SystemExit('unsupported areas schema in %s: %r'
                         % (directory, data.get('schema')))
    return data


def geography(catalogue, areas_document=None):
    """Canonical, visible geography for the website.

    The tree is built from `area_tree` and follows each node's `parent` field;
    keys are never split on ':' (a zone key may contain a colon itself). Hidden
    nodes and their descendants are filtered, aliases resolve to canonical
    nodes. `areas.json` fills client id lookups and duplicate rows without
    inventing tree nodes.
    """
    raw_nodes = {entry['key']: dict(entry)
                 for entry in (catalogue.get('area_tree') or [])}
    aliases = dict(catalogue.get('area_aliases') or {})

    hidden = set()
    for key, entry in raw_nodes.items():
        if entry.get('hidden'):
            hidden.add(key)
    changed = True
    while changed:
        changed = False
        for key, entry in raw_nodes.items():
            parent = entry.get('parent')
            if key not in hidden and parent in hidden:
                hidden.add(key)
                changed = True

    nodes = {}
    for key, entry in raw_nodes.items():
        canonical = resolve_area_key(key, aliases)
        if canonical in hidden or canonical not in raw_nodes or canonical in nodes:
            continue
        source = raw_nodes[canonical]
        parent = source.get('parent')
        if parent:
            parent = resolve_area_key(parent, aliases)
            if parent in hidden:
                continue
        labels = {lang: str(label).replace('\xa0', ' ')
                  for lang, label in (source.get('labels') or {}).items()}
        node = {
            'key': canonical,
            'labels': labels,
            'parent': parent,
        }
        for extra in ('client_ids', 'icon'):
            if source.get(extra):
                node[extra] = source[extra]
        nodes[canonical] = node

    # Derive the level from the parent chain, never from the key text.
    levels = {}
    for key in nodes:
        level, cursor, seen = 0, nodes[key].get('parent'), set()
        while cursor and cursor in nodes and cursor not in seen:
            seen.add(cursor)
            level += 1
            cursor = nodes[cursor].get('parent')
        levels[key] = level
        nodes[key]['level'] = level
        nodes[key]['children'] = []

    for key, node in nodes.items():
        parent = node.get('parent')
        if parent in nodes:
            nodes[parent]['children'].append(key)
    # Keep the catalogue's stable order inside each parent.
    order = {entry['key']: index for index, entry in enumerate(catalogue.get('area_tree') or [])}
    for node in nodes.values():
        node['children'].sort(key=lambda child: order.get(child, 0))

    clients = {}
    raw_clients = ((areas_document or {}).get('areas') or {})
    for client_id, row in raw_clients.items():
        target = row.get('tree_key')
        target = resolve_area_key(target, aliases) if target else None
        visible = not row.get('hidden') and row.get('status') != 'hidden' \
            and target in nodes
        copy = dict(row)
        copy['tree_key'] = target if visible else None
        copy['visible'] = visible
        if row.get('duplicate_of'):
            copy['duplicate_of'] = resolve_area_key(row['duplicate_of'], aliases)
        if row.get('zone'):
            copy['zone'] = resolve_area_key(row['zone'], aliases)
        clients[str(client_id)] = copy

    return {
        'aliases': aliases,
        'raw_keys': list(raw_nodes),
        'hidden_keys': sorted(hidden),
        'nodes': nodes,
        'levels': levels,
        'order': [key for key in raw_nodes if key in nodes],
        'clients': clients,
        'regions': (areas_document or {}).get('regions') or {},
        'territories': (areas_document or {}).get('territories') or {},
        'counts': (areas_document or {}).get('counts') or {},
    }
