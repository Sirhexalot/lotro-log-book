#!/usr/bin/env python3
"""Evidenced map associations for the schema-2 region → zone → area tree.

The client's area tree has territories without a single map tile of their own.
The map overview must not invent an image for them and must not leave an empty
image area. This module resolves only evidenced map associations:

1. A zone or area whose localized name matches exactly one game map name (all
   three languages, optional territory prefix, leading article ignored) gets
   that map.
2. A zone whose client territory is named by ``map-definitions.json`` areas
   gets the maps that contain areas of that territory. A unique map becomes
   the zone's own map; several maps stay a list of sub-maps. Maps that are the
   named own map of another zone are not borrowed as sub-maps of a territory
   that merely contains one incidental area of them.
3. The two broad Rohan territories Eastemnet and Westemnet cover the map cards
   of the existing presentation groups ``east-rohan`` and ``west-rohan``
   (including their named sub-maps). The reference configuration records this
   explicit mapping.

Maps from ``referenz/gebietsansicht.json`` that are merged into another card
(``map_overrides.merge_into``) are represented by their target card. Only maps
present in ``daten/karten.json`` are returned. Every returned id can therefore
be opened by the map application; every association is checked by
``tests/test_zonenkarten.py`` against the neutral map and area definitions.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOTRO_DATA = Path(os.environ.get(
    'LOTRO_DATA') or (ROOT.parent / 'lotro-data'))
MAP_DEFINITIONS = LOTRO_DATA / 'map-definitions.json'
GEO_AREAS = LOTRO_DATA / 'geo-areas.json'
KARTEN_FILE = ROOT / 'daten' / 'karten.json'
CONFIG_FILE = ROOT / 'referenz' / 'gebietsansicht.json'

LANGS = ('de', 'en', 'fr')
ARTICLES = ('the', 'les', 'la', 'le', 'die', 'der', 'das',
            'el', 'il', 'lo', 'los', 'las')
# Explicit evidence for the broad Rohan territories whose map cards live in the
# existing presentation groups. The group maps and their sub-maps cover the
# territories; the lead's audit of 15.12.2026 names the same cards.
ZONE_GROUPS = {
    'zone:Rohan - Eastemnet': 'east-rohan',
    'zone:Rohan - Westemnet': 'west-rohan',
}

# Theme-only client zones belong to their topic branch (theme:festivals /
# "Weitere Inhalte"), not to the geographic landscape tree or overview cards.
GEOGRAPHY_EXCLUDED_ZONE_KEYS = frozenset({'zone:Festival Grounds'})


def excluded_zone_keys(geo) -> set:
    """Zone keys and descendants hidden from the geographic tree."""
    nodes = (geo or {}).get('nodes') or {}
    excluded = {key for key in GEOGRAPHY_EXCLUDED_ZONE_KEYS if key in nodes}
    changed = True
    while changed:
        changed = False
        for key, node in nodes.items():
            if key not in excluded and node.get('parent') in excluded:
                excluded.add(key)
                changed = True
    return excluded


def excluded_zones(geo, mappings=None) -> list:
    """Excluded theme zones with their labels, keys and maps for the browser."""
    nodes = (geo or {}).get('nodes') or {}
    excluded = excluded_zone_keys(geo)
    out = []
    for key in sorted(excluded):
        node = nodes.get(key)
        if not node or node.get('level') != 1:
            continue
        row = {
            'key': key,
            'labels': dict(node.get('labels') or {}),
            'keys': sorted(child for child in excluded
                           if child == key or (nodes.get(child) or {}).get('parent') == key),
        }
        mapping = (mappings or {}).get(key) or {}
        maps = sorted(set(
            ([int(mapping['map'])] if mapping.get('map') is not None else [])
            + [int(value) for value in mapping.get('maps') or []]))
        if maps:
            row['maps'] = maps
        out.append(row)
    return out


def normalize_name(text) -> str:
    """Lowercase, accent-free name without punctuation and leading article."""
    text = unicodedata.normalize('NFKD', str(text or ''))
    text = ''.join(char for char in text if not unicodedata.combining(char))
    text = re.sub(r'[^a-z0-9]+', ' ', text.lower()).strip()
    words = text.split()
    while words and words[0] in ARTICLES:
        words = words[1:]
    return ' '.join(words)


def clean_map_name(name) -> str:
    """Remove client markup ("[fp]") and MoorMap image suffixes."""
    name = re.sub(r'\[[a-z]{1,3}\]', '', str(name or ''))
    name = re.sub(r'\s*,\s*0x[0-9A-Fa-f].*$', '', name)
    return name.strip()


def _read_json(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))


def _map_names(available, mdef_by_id, karten_names, catalogue):
    """Localized map names in DE/EN/FR for the available game maps."""
    area_names = (catalogue or {}).get('area_names') or {}

    def from_area_names(english):
        key = str(english or '').lower().strip()
        bare = re.sub(r'^the ', '', key)
        for name, labels in area_names.items():
            other = str(name or '').lower().strip()
            if other == key or re.sub(r'^the ', '', other) == bare:
                return labels
        return None

    result = {}
    for ident in available:
        source = (mdef_by_id.get(ident) or {}).get('name') or {}
        fallback = karten_names.get(ident) or ''
        labels = from_area_names(fallback) or {}
        names = {}
        for lang in LANGS:
            name = clean_map_name(source.get(lang) or source.get('en') or '')
            if not name:
                name = clean_map_name(labels.get(lang) or labels.get('en')
                                      or fallback)
            names[lang] = name
        result[ident] = names
    return result


def assignments(geo, *, catalogue=None, include_excluded=False,
                karten_file=KARTEN_FILE,
                map_definitions_file=MAP_DEFINITIONS,
                geo_areas_file=GEO_AREAS,
                config_file=CONFIG_FILE):
    """Map associations for visible schema-2 area-tree nodes.

    ``geo`` is the result of ``catalogue_reader.geography()`` and
    ``catalogue`` the loaded ``catalogue.json`` (for localized area names).
    The return value maps node keys to ``{'map': id}`` (one evidenced own map)
    or ``{'maps': [ids...], 'cover': id}`` (several evidenced maps with the
    first as the card's main landscape image). Theme-only zones such as
    Festival Grounds are omitted. Nodes without any evidenced map are omitted.
    """
    if not geo or not geo.get('nodes'):
        return {}
    if not (karten_file.is_file() and map_definitions_file.is_file()
            and geo_areas_file.is_file() and config_file.is_file()):
        return {}

    karten = _read_json(karten_file)
    available = {int(row['idx']) for row in karten}
    karten_names = {int(row['idx']): row.get('name') or '' for row in karten}
    children = defaultdict(list)
    for row in karten:
        children[int(row.get('eltern') or 0)].append(int(row['idx']))
    config = _read_json(config_file)
    merge = {}
    for raw_id, override in (config.get('map_overrides') or {}).items():
        target = override.get('merge_into')
        if target is not None and int(raw_id) in available \
                and int(target) in available:
            merge[int(raw_id)] = int(target)

    def canonical(ident):
        return merge.get(int(ident), int(ident))

    def descendants(ident):
        found, stack = [], [int(ident)]
        while stack:
            current = stack.pop()
            if current in found:
                continue
            found.append(current)
            stack.extend(children.get(current, ()))
        return found

    mdef_by_id = {int(row['id']): row for row in _read_json(
        map_definitions_file).get('maps', [])}
    geo_areas_doc = _read_json(geo_areas_file)
    areas_doc = geo_areas_doc.get('areas') or {}
    territories_doc = geo_areas_doc.get('territories') or {}
    map_names = _map_names(available, mdef_by_id, karten_names, catalogue)

    # Localized map names -> ids. A display prefix before ':' and a leading
    # article are ignored so "Ost-Rohan: Die Steppe" matches "Die Steppe".
    by_name = defaultdict(set)
    for ident, names in map_names.items():
        for name in names.values():
            for variant in (name, name.split(':')[-1].strip()):
                key = normalize_name(variant)
                if key:
                    by_name[key].add(ident)

    territory_by_name = {}
    for territory in territories_doc.values():
        labels = territory.get('name') or {}
        for lang in LANGS:
            key = normalize_name(labels.get(lang) or '')
            if key:
                territory_by_name[key] = labels.get('en') or ''

    map_territories = defaultdict(Counter)
    for ident in available:
        source = mdef_by_id.get(ident) or {}
        for area_id in source.get('areas') or []:
            area = areas_doc.get(str(area_id))
            if not area:
                continue
            territory = territories_doc.get(str(area.get('territory')))
            if territory:
                name = (territory.get('name') or {}).get('en')
                if name:
                    map_territories[ident][name] += 1

    def name_hits(node):
        labels = node.get('labels') or {}
        hits = set()
        for lang in LANGS:
            hits |= by_name.get(normalize_name(labels.get(lang)), set())
        return {canonical(ident) for ident in hits if canonical(ident) in available}

    def territories_of(node):
        labels = node.get('labels') or {}
        found = set()
        for lang in LANGS:
            key = normalize_name(labels.get(lang))
            if key in territory_by_name:
                found.add(territory_by_name[key])
        return found

    nodes = geo['nodes']
    excluded = excluded_zone_keys(geo)
    zones = {key: node for key, node in nodes.items()
             if node.get('level') == 1 and (include_excluded or key not in excluded)}
    areas = {key: node for key, node in nodes.items()
             if node.get('level') == 2 and (include_excluded or key not in excluded)}
    groups = {group['id']: group for group in config.get('groups', [])}

    own_zone = {}
    for key, node in zones.items():
        if key in ZONE_GROUPS:
            continue
        hits = name_hits(node)
        if len(hits) == 1:
            own_zone[key] = next(iter(hits))
    owned_maps = set(own_zone.values())

    def territory_maps(node, exclude_owned=True):
        territories = territories_of(node)
        if not territories:
            return set()
        found = set()
        for ident, counts in map_territories.items():
            if not any(counts.get(territory) for territory in territories):
                continue
            target = canonical(ident)
            if target not in available:
                continue
            if exclude_owned and target in owned_maps:
                continue
            found.add(target)
        return found

    # A territory that appears on exactly one map gets that map as its own
    # tile (e.g. Heledhris, Parth Rhavas, Adagím, Azanulbizar).
    for key, node in zones.items():
        if key in ZONE_GROUPS or key in own_zone:
            continue
        candidates = territory_maps(node)
        if len(candidates) == 1:
            own_zone[key] = next(iter(candidates))
            owned_maps.add(own_zone[key])

    area_maps = {}
    for key, node in areas.items():
        hits = name_hits(node)
        if hits:
            area_maps[key] = sorted(hits)

    result = {}
    for key, node in zones.items():
        if key in own_zone:
            result[key] = {'map': own_zone[key]}
            continue
        if key in ZONE_GROUPS:
            group = groups.get(ZONE_GROUPS[key])
            maps = set()
            if group:
                for raw_id in group.get('maps') or []:
                    for child in descendants(int(raw_id)):
                        target = canonical(child)
                        if child in available and target in available:
                            maps.add(target)
        else:
            maps = set(territory_maps(node))
            for child_key in node.get('children') or []:
                if child_key in area_maps:
                    maps.update(area_maps[child_key])
        maps = sorted(ident for ident in maps if ident in available)
        if maps:
            # The main landscape card is the first evidenced map in the sorted
            # list (lowest map id); the remaining maps stay explicit sub-links.
            result[key] = {'maps': maps, 'cover': maps[0]}

    for key, node in areas.items():
        if key not in area_maps:
            continue
        hits = area_maps[key]
        if len(hits) == 1:
            result[key] = {'map': hits[0]}
        else:
            result[key] = {'maps': hits}
    if not include_excluded:
        for key in excluded:
            result.pop(key, None)
    return result
