"""Compact, build-time source rows derived from the catalogue edge files."""
from __future__ import annotations

import json
from pathlib import Path


def _iter_array(path: Path, field: str):
    """Yield objects from a top-level JSON array without retaining the array."""
    decoder = json.JSONDecoder()
    marker = json.dumps(field) + ':'
    with path.open(encoding='utf-8') as stream:
        buffer = ''
        while marker not in buffer:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                raise ValueError(f'{field!r} is missing from {path}')
            buffer += chunk
        buffer = buffer[buffer.index(marker) + len(marker):]
        buffer = buffer.lstrip()
        if not buffer.startswith('['):
            raise ValueError(f'{field!r} is not an array in {path}')
        buffer = buffer[1:]
        while True:
            buffer = buffer.lstrip()
            while buffer.startswith(','):
                buffer = buffer[1:].lstrip()
            if not buffer:
                buffer = stream.read(1024 * 1024)
                continue
            if buffer.startswith(']'):
                return
            try:
                value, end = decoder.raw_decode(buffer)
            except json.JSONDecodeError:
                chunk = stream.read(1024 * 1024)
                if not chunk:
                    raise
                buffer += chunk
                continue
            yield value
            buffer = buffer[end:]


def _object_values(path: Path, field: str):
    """Yield (key, value) pairs from a top-level object field, one value at a time."""
    decoder = json.JSONDecoder()
    marker = json.dumps(field) + ':'
    with path.open(encoding='utf-8') as stream:
        buffer = ''
        while marker not in buffer:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                raise ValueError(f'{field!r} is missing from {path}')
            buffer += chunk
        buffer = buffer[buffer.index(marker) + len(marker):].lstrip()
        if not buffer.startswith('{'):
            raise ValueError(f'{field!r} is not an object in {path}')
        buffer = buffer[1:]
        while True:
            buffer = buffer.lstrip()
            while buffer.startswith(','):
                buffer = buffer[1:].lstrip()
            if not buffer:
                buffer = stream.read(1024 * 1024)
                continue
            if buffer.startswith('}'):
                return
            try:
                key, end = decoder.raw_decode(buffer)
            except json.JSONDecodeError:
                buffer += stream.read(1024 * 1024)
                continue
            buffer = buffer[end:].lstrip()
            while not buffer.startswith(':'):
                buffer += stream.read(1024 * 1024)
            buffer = buffer[1:].lstrip()
            while True:
                try:
                    value, end = decoder.raw_decode(buffer)
                    break
                except json.JSONDecodeError:
                    buffer += stream.read(1024 * 1024)
            yield str(key), value
            buffer = buffer[end:]


def item_source_edges(catalogue: Path, language: str, item_ids: set[str],
                      vendor_ids: set[str], recipe_ids: set[str],
                      quest_ids: set[str], deed_ids: set[str],
                      container_ids: set[str] | None = None) -> dict:
    """Return item->source IDs/names; callers decide URLs from published IDs."""
    catalogue = Path(catalogue)
    result = {kind: {} for kind in ('vendor', 'container', 'task', 'recipe')}

    def add(kind, item_id, source_id, row):
        if item_id in item_ids:
            result[kind].setdefault(item_id, {})[source_id] = row

    vendor_edges = json.loads((catalogue / 'vendor-edges.json').read_text(encoding='utf-8'))
    for edge in vendor_edges['edges']:
        kind = edge.get('kind')
        # A barter edge lacks the offer profile and costs required for a
        # truthful barter row; those continue to come from the richer site data.
        if kind != 'sold_by':
            continue
        item, source = edge.get('from') or {}, edge.get('to') or {}
        if item.get('type') == 'item' and source.get('type') == 'vendor':
            iid, sid = str(item.get('id', '')).upper(), str(source.get('id', '')).upper()
            if sid in vendor_ids:
                add('vendor', iid, sid, {'id': sid})

    # Container edges include general loot tables, fields and level-up packs.
    # Only containers independently evidenced as instance chests are eligible.
    container_ids = {str(ident).upper() for ident in (container_ids or set())}
    for edge in _iter_array(catalogue / 'container-edges.json', 'edges'):
        if edge.get('kind') != 'dropped_in':
            continue
        item, source = edge.get('from') or {}, edge.get('to') or {}
        if item.get('type') == 'item' and source.get('type') == 'container':
            iid, sid = str(item.get('id', '')).upper(), str(source.get('id', '')).upper()
            if sid in container_ids:
                add('container', iid, sid, {'id': sid})

    containers_path = catalogue / 'containers.json'
    container_names = {}
    wanted = {source_id for rows in result['container'].values() for source_id in rows}
    for container_id, record in _object_values(containers_path, 'containers'):
        if container_id not in wanted:
            continue
        names = record.get('name') or {}
        container_names[container_id] = {
            'name': names.get(language) or names.get('en') or names.get('de') or '',
            'tier': record.get('tier') or '',
        }
    for rows in result['container'].values():
        for container_id, row in rows.items():
            row.update(container_names.get(container_id) or {})

    for edge_file, edge_kind in ((catalogue / f'edges-{language}.json', 'reward'),
                                 (catalogue / 'recipe-edges.json', 'result')):
        data = json.loads(edge_file.read_text(encoding='utf-8'))
        for edge in data['edges']:
            if edge.get('kind') != edge_kind:
                continue
            left, right = edge.get('from') or {}, edge.get('to') or {}
            if left.get('type') == 'quest' and right.get('type') == 'item':
                iid, sid, stype, allowed = (str(right.get('id', '')).upper(),
                                            str(left.get('id', '')).upper(),
                                            'task', quest_ids)
            elif left.get('type') == 'deed' and right.get('type') == 'item':
                iid, sid, stype, allowed = (str(right.get('id', '')).upper(),
                                            str(left.get('id', '')).upper(),
                                            'task', deed_ids)
            elif left.get('type') == 'recipe' and right.get('type') == 'item':
                iid, sid, stype, allowed = (str(right.get('id', '')).upper(),
                                            str(left.get('id', '')).upper(),
                                            'recipe', recipe_ids)
            else:
                continue
            if sid in allowed:
                add(stype, iid, sid, {'id': sid, 'attributes': edge.get('attributes') or {}})
    return result
