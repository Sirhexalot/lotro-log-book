#!/usr/bin/env python3
"""Build the per-kind search index the MCP endpoint reads.

The website search loads one large index in the browser. An MCP client asks
for one kind at a time (or the three common ones), so the same rows are split
into small files under ``phpdata/<lang>/``:

    mcp-<kind>.json  ->  {"rows": [[id, name, context, level, min_level, extra, rewards], ...]}

Rows come from the prepared shards of ``tools/build_php_data.py``, not from a
second read of the sources, so the endpoint cannot drift from the pages. The
function :func:`baue` is called at the end of every language in that builder;
the command line rebuilds the files for an existing data directory.

    python3 tools/mcp_index.py --ziel "$HOME/.cache/llb-php/phpdata" --sprache alle
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from sortierung import schluessel

SPRACHEN = ('de', 'en', 'fr')

# Shard folder -> public type name used by the MCP tools.
KINDS = {
    'q': 'quest',
    'd': 'deed',
    'i': 'item',
    'recipe': 'recipe',
    'title': 'title',
    'virtue': 'virtue',
    'set': 'set',
    'giver': 'quest-giver',
    'vendor': 'vendor',
    'vorkommen': 'resource',
    'f': 'faction',
    'l': 'landmark',
    'area': 'area',
    'region': 'region',
}


def _entities(folder: Path, kind: str) -> dict:
    out: dict = {}
    directory = folder / kind
    if not directory.is_dir():
        return out
    for file in sorted(directory.glob('*.json')):
        try:
            data = json.loads(file.read_text(encoding='utf-8'))
        except json.JSONDecodeError:
            continue
        out.update(data.get('entities') or {})
    return out


def _rewards(row: dict) -> str:
    """Names of the rewards a quest or deed gives, for the reward filter."""
    names = []
    for reward in row.get('rw') or []:
        if isinstance(reward, list) and len(reward) > 1 and reward[1]:
            names.append(str(reward[1]))
    return ' | '.join(names)


def _level(value) -> int | None:
    if value is None or value == '':
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _place_context(row: dict, separator: str = ' › ') -> str:
    paths = []
    for labels in row.get('geo') or []:
        parts = [str(part) for part in (labels or []) if part]
        if parts and parts not in paths:
            paths.append(parts)
    if paths:
        return ' · '.join(' › '.join(path) for path in paths)
    return separator.join(part for part in (row.get('f') or []) if part)


def _quest(entries: dict) -> list:
    rows = []
    for ident, row in entries.items():
        name = (row.get('n') or '').strip()
        if not name:
            continue
        context = _place_context(row)
        geo_labels = [str(part) for labels in (row.get('geo') or []) for part in (labels or []) if part]
        extra = ' '.join(dict.fromkeys(str(part) for part in (
            [row.get('g'), row.get('r')] +
            list(row.get('reg') or []) + list(row.get('zon') or []) + list(row.get('are') or []) +
            geo_labels
        ) if part))
        rows.append([ident, name, context, _level(row.get('l')), None, extra, _rewards(row)])
    return rows


def _deed(entries: dict) -> list:
    rows = []
    for ident, row in entries.items():
        name = (row.get('n') or '').strip()
        if not name:
            continue
        context = _place_context(row, ' · ')
        geo_labels = [str(part) for labels in (row.get('geo') or []) for part in (labels or []) if part]
        extra = ' '.join(dict.fromkeys(str(part) for part in (
            list(row.get('reg') or []) + list(row.get('zon') or []) + list(row.get('are') or []) +
            geo_labels
        ) if part))
        rows.append([ident, name, context, _level(row.get('l')), None, extra, _rewards(row)])
    return rows


def _item(entries: dict, areas: dict | None = None) -> list:
    rows = []
    areas = areas or {}
    for ident, row in entries.items():
        name = (row.get('name') or '').strip()
        if not name:
            continue
        rows.append([ident, name, str(areas.get(ident) or ''), _level(row.get('l')),
                     _level(row.get('ml')), '', ''])
    return rows


def _recipe(entries: dict) -> list:
    rows = []
    for ident, row in entries.items():
        if not isinstance(row, list) or len(row) < 6:
            continue
        name = (row[0] or '').strip()
        if not name:
            continue
        context = ' · '.join(part for part in (row[3], row[5]) if part)
        rows.append([ident, name, context, _level(row[2]), None, '', ''])
    return rows


def _context(row: dict, keys: tuple) -> str:
    parts = []
    for key in keys:
        value = row.get(key)
        if isinstance(value, (list, tuple)):
            parts.extend(str(part) for part in value if part)
        elif value:
            parts.append(str(value))
    return ' · '.join(parts)


def _simple(entries: dict, context_keys: tuple = ()) -> list:
    rows = []
    for ident, row in entries.items():
        name = (row.get('name') or '').strip()
        if not name:
            continue
        context = _context(row, context_keys)
        rows.append([ident, name, context, None, None, '', ''])
    return rows


def _area(folder: Path) -> list:
    """Areas carry the level band their quests cover."""
    bands = {}
    path = folder / 'mcp-areas.json'
    if path.is_file():
        try:
            bands = (json.loads(path.read_text(encoding='utf-8')).get('areas') or {})
        except json.JSONDecodeError:
            bands = {}
    rows = []
    for ident, row in _entities(folder, 'area').items():
        name = (row.get('name') or '').strip()
        if not name:
            continue
        band = bands.get(str(ident)) or []
        level = _level(band[0]) if band else None
        rows.append([ident, name, row.get('region') or '', level, None, '', ''])
    return rows


def _set(folder: Path) -> list:
    """Sets carry the lowest required level of their pieces."""
    path = folder / 'mcp-sets.json'
    levels = {}
    if path.is_file():
        try:
            levels = (json.loads(path.read_text(encoding='utf-8')).get('sets') or {})
        except json.JSONDecodeError:
            levels = {}
    rows = []
    for ident, row in _entities(folder, 'set').items():
        name = (row.get('name') or '').strip()
        if not name:
            continue
        level = levels.get(str(ident)) or []
        rows.append([ident, name, '', _level(level[1]) if len(level) > 1 else None,
                     None, '', ''])
    return rows


def _resource(folder: Path) -> list:
    """Crafting resources with profession, tier and the number of spots."""
    path = folder / 'vorkommen-index.json'
    if not path.is_file():
        return []
    try:
        rows = json.loads(path.read_text(encoding='utf-8')).get('vorkommen') or []
    except json.JSONDecodeError:
        return []
    out = []
    for row in rows:
        name = (row.get('name') or '').strip()
        if not name:
            continue
        areas = ' · '.join(row.get('areas') or [])
        context = '%s · %s · %s Karten' % (
            row.get('profession_label') or row.get('profession') or '',
            row.get('tier_label') or row.get('tier') or '', row.get('maps') or 0)
        out.append([row.get('id'), name, context, _level(row.get('tier')), None,
                    ' · '.join(part for part in (areas, '%s Vorkommen' % (row.get('spots') or 0))
                               if part), ''])
    return out


def _landmark(entries: dict) -> list:
    rows = []
    for ident, row in entries.items():
        name = (row.get('name') or '').strip()
        if not name:
            continue
        parts = [row.get('ort') or '']
        parts += [part.get('name') or '' for part in row.get('kette') or []]
        context = ' · '.join(part for part in parts if part)
        rows.append([ident, name, context, None, None, '', ''])
    return rows


def _vendor(folder: Path) -> list:
    """Vendors are searchable by name, place and stock.

    The shard holds only id and name; the page model knows the items and the
    barter profiles. A player asks "who sells this?", so the stock belongs in
    the search text. The place chain answers "which vendor in Bree?".
    """
    rows = []
    pages = _entities(folder, 'page-vendor')
    simple = {row[0]: row for row in _simple(_entities(folder, 'vendor'))}
    stock_level = {}
    vendors_path = folder / 'vendors-index.json'
    if vendors_path.is_file():
        try:
            for row in json.loads(vendors_path.read_text(encoding='utf-8')).get('vendors') or []:
                if row.get('id') and row.get('ml_min') is not None:
                    stock_level[str(row['id'])] = _level(row.get('ml_min'))
        except json.JSONDecodeError:
            stock_level = {}
    for ident, row in pages.items():
        name = (row.get('name') or '').strip()
        if not name:
            continue
        places = []
        stock = []
        label = {'de': {'vendor': 'Händler', 'barter': 'Tauschhändler',
                        'both': 'Händler und Tauschhändler'},
                 'en': {'vendor': 'Vendor', 'barter': 'Barter vendor',
                        'both': 'Vendor and barter vendor'},
                 'fr': {'vendor': 'Marchand', 'barter': 'Marchand d’échange',
                        'both': 'Marchand et marchand d’échange'}}.get(folder.name, {}).get(
                            str(row.get('type') or 'vendor'), '')
        if label:
            stock.append(label)
        for place in row.get('places') or []:
            chain = [part.get('name') for part in place.get('chain') or [] if part.get('name')]
            if chain:
                places.append(' › '.join(chain))
            elif place.get('ort'):
                places.append(str(place['ort']))
        for item in row.get('items') or []:
            if item.get('name'):
                stock.append(str(item['name']))
        for offer in row.get('offers') or []:
            if offer.get('profile'):
                stock.append(str(offer['profile']))
            for line in offer.get('rows') or []:
                stock.extend(str(part.get('name') or part.get('text') or '')
                             for part in line.get('receive') or [] if part)
                stock.extend(str(part.get('text') or '') for part in line.get('give') or [] if part)
        context = ' · '.join(dict.fromkeys(places))
        extra = ' '.join(dict.fromkeys(part for part in stock if part))
        rows.append([ident, name, context, stock_level.get(str(ident)), None, extra, ''])
    for ident, row in simple.items():
        if ident not in pages:
            rows.append(row)
    return rows


def _giver(folder: Path) -> list:
    """Quest givers are searchable by name, area and the quests they give."""
    rows = []
    pages = _entities(folder, 'page-giver')
    simple = {row[0]: row for row in _simple(_entities(folder, 'giver'))}
    for ident, row in pages.items():
        name = (row.get('name') or '').strip()
        if not name:
            continue
        places = []
        for place in row.get('places') or []:
            chain = [part.get('name') for part in place.get('chain') or [] if part.get('name')]
            if chain:
                places.append(' › '.join(chain))
            elif place.get('ort'):
                places.append(str(place['ort']))
        quests = [str(quest.get('name')) for quest in row.get('quests') or []
                  if quest.get('name')]
        rows.append([ident, name, ' · '.join(dict.fromkeys(places)), None, None,
                     ' '.join(dict.fromkeys(quests)), ''])
    for ident, row in simple.items():
        if ident not in pages:
            rows.append(row)
    return rows


def _instance(folder: Path) -> list:
    path = folder / 'instances-index.json'
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except json.JSONDecodeError:
        return []
    rows = []
    for row in data.get('instances') or []:
        name = (row.get('name') or '').strip()
        if not name:
            continue
        context = row.get('cluster') or ''
        rows.append([str(row.get('id')), name, context, _level(row.get('level')), None,
                     row.get('search') or '', ''])
    return rows


def baue(ziel: Path, sprache: str) -> int:
    """Write every ``mcp-*.json`` of one language; return the row count."""
    folder = ziel / sprache
    if not folder.is_dir():
        return 0
    # Optional: the landscapes in which a raw material occurs. Written by
    # tools/build_php_data.py from the finished page models; a checkout without
    # the file keeps the items searchable by name only.
    item_areas = {}
    areas_file = folder / 'mcp-item-areas.json'
    if areas_file.is_file():
        try:
            item_areas = (json.loads(areas_file.read_text(encoding='utf-8'))
                          .get('areas') or {})
        except json.JSONDecodeError:
            item_areas = {}
    rows_by_kind = {
        'quest': _quest(_entities(folder, 'q')),
        'deed': _deed(_entities(folder, 'd')),
        'item': _item(_entities(folder, 'i'), item_areas),
        'recipe': _recipe(_entities(folder, 'recipe')),
        'title': _simple(_entities(folder, 'title')),
        'virtue': _simple(_entities(folder, 'virtue')),
        'set': _set(folder),
        'quest-giver': _giver(folder),
        'vendor': _vendor(folder),
        'resource': _resource(folder),
        'faction': _simple(_entities(folder, 'f')),
        'landmark': _landmark(_entities(folder, 'l')),
        'area': _area(folder),
        'region': _simple(_entities(folder, 'region')),
        'instance': _instance(folder),
    }
    total = 0
    for kind, rows in rows_by_kind.items():
        rows.sort(key=lambda row: (schluessel(row[1]), row[0]))
        (folder / ('mcp-%s.json' % kind)).write_text(
            json.dumps({'rows': rows}, ensure_ascii=False, separators=(',', ':')),
            encoding='utf-8')
        total += len(rows)
    return total


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    default = Path.home() / '.cache' / 'llb-php' / 'phpdata'
    parser.add_argument('--ziel', type=Path, default=default)
    parser.add_argument('--sprache', choices=(*SPRACHEN, 'alle'), default='alle')
    options = parser.parse_args()
    for lang in SPRACHEN if options.sprache == 'alle' else (options.sprache,):
        count = baue(options.ziel, lang)
        print('%s: %d Einträge' % (lang, count))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
