#!/usr/bin/env python3
"""Diagnostic audit of map markers, links and dungeon-map coverage.

This diagnostic may read Companion files for comparison; it is not part of the
website build pipeline.

This is an inventory tool, not a website-data builder. It never edits web data.
By default it prints aggregate counts only; optional JSONL outputs preserve the
selected source records for later analysis.

Example:
    python3 tools/audit_kartenquellen.py
    python3 tools/audit_kartenquellen.py --marker-jsonl ~/.cache/llb-map-markers.jsonl
"""
from __future__ import annotations

import argparse
import html
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path
from typing import TextIO

ROOT = Path(__file__).resolve().parents[1]
STANDARD_LORE = Path(
    '/Users/adrian/Applications/LOTRO-Companion-Test/'
    'LotRO Companion/app/data/lore'
)
LANGUAGES = ('de', 'en', 'fr')
DEFAULT_CATEGORIES = (50, 70, 71, 72, 73, 74, 77, 78)
BUCKET_SIZE = 1.0

for candidate in (
    ROOT.parents[1] / 'MagicQuestLog' / 'tools',
    ROOT.parent / 'MagicQuestLog' / 'tools',
    Path('/Users/adrian/Developer/Lotro/MagicQuestLog/tools'),
):
    if (candidate / 'game_maps.py').is_file():
        sys.path.insert(0, str(candidate))
        break

from game_maps import GameMaps  # noqa: E402
from zonen import innenkarten  # noqa: E402


def number(value: str | None) -> float | None:
    """Parse a finite coordinate, preserving missing/invalid values as None."""
    try:
        result = float(value) if value is not None else None
    except (TypeError, ValueError):
        return None
    return result if result is not None and math.isfinite(result) else None


def load_labels(path: Path) -> dict[int, str]:
    if not path.is_file():
        return {}
    result = {}
    for _, node in ET.iterparse(path, events=('end',)):
        if node.tag == 'label' and node.get('key', '').isdigit():
            result[int(node.get('key'))] = html.unescape(node.get('value') or '')
        node.clear()
    return result


class MapIndex:
    """Fast equivalent of GameMaps.attribute for millions of marker rows."""

    def __init__(self, maps: GameMaps, bucket_size: float = BUCKET_SIZE):
        self.maps = maps
        self.bucket_size = bucket_size
        self.buckets: dict[tuple[int, int, int], list[dict]] = defaultdict(list)
        for entry in maps.maps.values():
            if not entry.get('bounds'):
                continue
            x0 = math.floor(entry['west'] / bucket_size)
            x1 = math.floor(entry['east'] / bucket_size)
            y0 = math.floor(entry['south'] / bucket_size)
            y1 = math.floor(entry['north'] / bucket_size)
            for x in range(x0, x1 + 1):
                for y in range(y0, y1 + 1):
                    self.buckets[(entry['region'], x, y)].append(entry)

    def attribute(self, lat: float, lon: float, region: int) -> int | None:
        x = math.floor(lon / self.bucket_size)
        y = math.floor(lat / self.bucket_size)
        hits = [
            entry for entry in self.buckets.get((region, x, y), ())
            if self.maps.contains(entry, lat, lon)
        ]
        if not hits:
            return None

        def off_centre(entry):
            half_width = (entry['east'] - entry['west']) / 2 or 1
            half_height = (entry['north'] - entry['south']) / 2 or 1
            return max(
                abs(lon - (entry['west'] + entry['east']) / 2) / half_width,
                abs(lat - (entry['south'] + entry['north']) / 2) / half_height,
            )

        hits.sort(key=lambda entry: (
            -self.maps.depth(entry['id']), off_centre(entry), entry['id']))
        return hits[0]['id']


def marker_map(
    parent_zone: int | None,
    latitude: float | None,
    longitude: float | None,
    region: int,
    map_index: MapIndex,
    interior_by_zone: dict[int, dict],
) -> tuple[int | None, str]:
    """Resolve an interior from its explicit zone before trying world geometry."""
    if parent_zone in interior_by_zone:
        room = interior_by_zone[parent_zone]
        if latitude is not None and longitude is not None:
            if room['south'] <= latitude <= room['north'] and room['west'] <= longitude <= room['east']:
                return room['map'], 'interior-frame'
        return None, 'interior-outside-frame'
    if latitude is None or longitude is None:
        return None, 'missing-coordinate'
    map_id = map_index.attribute(latitude, longitude, region)
    return (map_id, 'world-frame') if map_id is not None else (None, 'no-map-frame')


def marker_files(lore: Path):
    for path in sorted((lore / 'maps' / 'markers').glob('markers-*.xml')):
        match = re.match(r'markers-(\d+)-', path.name)
        if match:
            yield int(match.group(1)), path


def marker_rows(path: Path, region: int):
    for _, node in ET.iterparse(path, events=('end',)):
        if node.tag != 'marker':
            node.clear()
            continue
        attrs = dict(node.attrib)
        node.clear()
        try:
            category = int(attrs.get('category', ''))
        except ValueError:
            continue
        yield {
            'marker_id': attrs.get('id'),
            'category': category,
            'did': int(attrs['did']) if attrs.get('did', '').isdigit() else None,
            'label_source': html.unescape(attrs.get('label', '')),
            'parent_zone': int(attrs['parentZoneId'])
            if attrs.get('parentZoneId', '').isdigit() else None,
            'longitude': number(attrs.get('longitude')),
            'latitude': number(attrs.get('latitude')),
            'region': region,
        }


def map_rows(lore: Path):
    """Read every directed map link with its original attributes intact."""
    path = lore / 'maps' / 'links.xml'
    for _, node in ET.iterparse(path, events=('end',)):
        if node.tag == 'link':
            yield dict(node.attrib)
        node.clear()


def dungeon_rows(lore: Path, interior_by_zone: dict[int, dict]):
    path = lore / 'dungeons.xml'
    for _, node in ET.iterparse(path, events=('end',)):
        if node.tag != 'dungeon' or not node.get('id', '').isdigit():
            node.clear()
            continue
        ident = int(node.get('id'))
        record = {
            'id': ident,
            'name_source': html.unescape(node.get('name') or ''),
            'basemap_id': int(node.get('basemapId'))
            if node.get('basemapId', '').isdigit() else None,
            'map': interior_by_zone.get(ident),
        }
        node.clear()
        yield record


def geo_area_ids(lore: Path) -> set[int]:
    """IDs used by region, territory and area references in map links."""
    result = set()
    for _, node in ET.iterparse(lore / 'geoAreas.xml', events=('end',)):
        if node.tag in {'region', 'territory', 'area'} and node.get('id', '').isdigit():
            result.add(int(node.get('id')))
        node.clear()
    return result


def parse_pair(value: str | None) -> list[float] | None:
    """Parse the client's longitude/latitude pair without assuming its frame."""
    if not value:
        return None
    parts = value.split('/')
    if len(parts) != 2:
        return None
    lon, lat = number(parts[0]), number(parts[1])
    return [lon, lat] if lon is not None and lat is not None else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lore', type=Path, default=STANDARD_LORE)
    parser.add_argument(
        '--categories', default=','.join(map(str, DEFAULT_CATEGORIES)),
        help='comma-separated categories to include in detailed marker extraction',
    )
    parser.add_argument('--all-categories', action='store_true',
                        help='include every category in marker JSONL')
    parser.add_argument('--marker-jsonl', type=Path,
                        help='write selected marker records as JSON Lines')
    parser.add_argument('--link-jsonl', type=Path,
                        help='write map links as JSON Lines')
    parser.add_argument('--dungeon-jsonl', type=Path,
                        help='write dungeon-to-basemap records as JSON Lines')
    args = parser.parse_args()
    lore = args.lore
    if not (lore / 'dungeons.xml').is_file() or not (lore / 'maps' / 'links.xml').is_file():
        parser.error('lore folder is missing dungeons.xml or maps/links.xml')
    try:
        selected = set() if args.all_categories else {
            int(value) for value in args.categories.split(',') if value.strip()
        }
    except ValueError:
        parser.error('--categories must contain comma-separated integers')

    maps = GameMaps(map_file=Path.home() / 'Developer' / 'Lotro' / 'lotro-data'
                    / 'map-definitions.json')
    map_index = MapIndex(maps)
    interiors = innenkarten(ohne_zuschnitt=True)
    # Interior map IDs do not appear in the parchment/world-map tree.
    interior_by_zone = {
        zone: entry for zone, entry in interiors.items()
        if entry['map'] in maps.interior
    }
    labels = {
        language: load_labels(lore / 'maps' / 'labels' / language / 'markers.xml')
        for language in LANGUAGES
    }
    dungeon_labels = {
        language: load_labels(lore / 'labels' / language / 'dungeons.xml')
        for language in LANGUAGES
    }

    marker_out: TextIO | None = args.marker_jsonl.open('w', encoding='utf-8') if args.marker_jsonl else None
    link_out: TextIO | None = args.link_jsonl.open('w', encoding='utf-8') if args.link_jsonl else None
    dungeon_out: TextIO | None = args.dungeon_jsonl.open('w', encoding='utf-8') if args.dungeon_jsonl else None
    category_counts = Counter()
    extracted = Counter()
    map_modes: dict[int, Counter] = defaultdict(Counter)
    map_ids: dict[int, set[int]] = defaultdict(set)
    label_counts: dict[int, Counter] = defaultdict(Counter)
    missing_labels: dict[int, Counter] = defaultdict(Counter)
    examples: dict[int, list[str]] = defaultdict(list)
    marker_total = 0

    try:
        for region, path in marker_files(lore):
            for row in marker_rows(path, region):
                marker_total += 1
                category = row['category']
                category_counts[category] += 1
                if not args.all_categories and category not in selected:
                    continue
                extracted[category] += 1
                map_id, map_mode = marker_map(
                    row['parent_zone'], row['latitude'], row['longitude'],
                    region, map_index, interior_by_zone,
                )
                row['map_id'] = map_id
                row['map_resolution'] = map_mode
                if map_id is not None:
                    map_modes[category][map_mode] += 1
                    map_ids[category].add(map_id)
                else:
                    map_modes[category]['unresolved'] += 1
                did = row['did']
                for language in LANGUAGES:
                    name = labels[language].get(did) if did is not None else None
                    row.setdefault('names', {})[language] = name
                    if not name:
                        missing_labels[category][language] += 1
                preferred = row['names'].get('de') or row['names'].get('en') or row['label_source']
                label_counts[category][preferred] += 1
                if len(examples[category]) < 5 and preferred and preferred not in examples[category]:
                    examples[category].append(preferred)
                if marker_out:
                    marker_out.write(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n')
    finally:
        if marker_out:
            marker_out.close()

    map_ids_known = set(maps.maps) | set(maps.interior) | geo_area_ids(lore)
    link_types = Counter()
    link_total = 0
    link_dungeon = 0
    link_missing_endpoints = 0
    link_invalid_coordinates = 0
    link_examples = []
    try:
        for attrs in map_rows(lore):
            link_total += 1
            parent = int(attrs['parentId']) if attrs.get('parentId', '').isdigit() else None
            target = int(attrs['target']) if attrs.get('target', '').isdigit() else None
            kind = attrs.get('type') or '(no type)'
            link_types[kind] += 1
            if parent not in map_ids_known or target not in map_ids_known:
                link_missing_endpoints += 1
            if target in interior_by_zone or kind.upper() in {'TO_DUNGEON', 'FROM_DUNGEON'}:
                link_dungeon += 1
                if len(link_examples) < 12:
                    link_examples.append({
                        'parent': parent, 'target': target, 'type': kind,
                        'label': attrs.get('label'),
                        'from': parse_pair(attrs.get('from')),
                        'to': parse_pair(attrs.get('to')),
                    })
            if attrs.get('from') and parse_pair(attrs.get('from')) is None:
                link_invalid_coordinates += 1
            if attrs.get('to') and parse_pair(attrs.get('to')) is None:
                link_invalid_coordinates += 1
            if link_out:
                out = dict(attrs)
                out['from_pair'] = parse_pair(attrs.get('from'))
                out['to_pair'] = parse_pair(attrs.get('to'))
                out['parent_known'] = parent in map_ids_known
                out['target_known'] = target in map_ids_known
                out['target_is_interior'] = target in maps.interior if target is not None else False
                link_out.write(json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n')
    finally:
        if link_out:
            link_out.close()

    dungeon_total = 0
    dungeon_with_map = 0
    dungeon_missing_map = 0
    interior_map_ids = set()
    try:
        for row in dungeon_rows(lore, interior_by_zone):
            dungeon_total += 1
            if row['map']:
                dungeon_with_map += 1
                interior_map_ids.add(row['map']['map'])
                row['name'] = {
                    language: dungeon_labels[language].get(row['id']) or row['name_source']
                    for language in LANGUAGES
                }
                if dungeon_out:
                    dungeon_out.write(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n')
            else:
                dungeon_missing_map += 1
                row['name'] = {
                    language: dungeon_labels[language].get(row['id']) or row['name_source']
                    for language in LANGUAGES
                }
                if dungeon_out:
                    dungeon_out.write(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n')
    finally:
        if dungeon_out:
            dungeon_out.close()

    print('Kartenquellen-Audit (Client-Lore)')
    print(f'Marker-Rohdatensätze insgesamt: {marker_total:,}')
    print(f'Für Detailausgabe ausgewählte Kategorien: {sorted(extracted)}')
    print('Kategorie | Rohzeilen | Karten zugeordnet | Welt | Innen | ohne Karte | Karten-IDs')
    for category in sorted(category_counts):
        if not args.all_categories and category not in selected:
            print(f'{category:>9} | {category_counts[category]:>9,} | (nur gezählt)')
            continue
        modes = map_modes[category]
        print(
            f'{category:>9} | {category_counts[category]:>9,} | '
            f'{modes["world-frame"] + modes["interior-frame"]:>15,} | '
            f'{modes["world-frame"]:>4,} | {modes["interior-frame"]:>5,} | '
            f'{modes["unresolved"] + modes["interior-outside-frame"] + modes["missing-coordinate"]:>10,} | '
            f'{len(map_ids[category]):>10,}'
        )
        print(f'           DE/EN/FR ohne DID-Namen: '
              f'{missing_labels[category]["de"]:,}/'
              f'{missing_labels[category]["en"]:,}/'
              f'{missing_labels[category]["fr"]:,}')
        print(f'           Beispiele: {", ".join(examples[category]) or "—"}')
        common = label_counts[category].most_common(5)
        if common:
            print('           Häufige Namen: ' + '; '.join(
                f'{name} ({count:,})' for name, count in common))

    print()
    print(f'Kartenübergänge: {link_total:,}; Ziel/Start unbekannt: {link_missing_endpoints:,}; '
          f'Koordinaten unlesbar: {link_invalid_coordinates:,}')
    print(f'Übergänge mit Dungeon-/Innenkartenbezug: {link_dungeon:,}')
    for kind, count in link_types.most_common():
        print(f'  {kind}: {count:,}')
    if link_examples:
        print('Beispiele für Innenübergänge:')
        for example in link_examples:
            print('  ' + json.dumps(example, ensure_ascii=False))
    print()
    print(f'Dungeons: {dungeon_total:,}; mit zugeordneter Innenkarte und Kartenrahmen: '
          f'{dungeon_with_map:,}; ohne: {dungeon_missing_map:,}; '
          f'unterschiedliche Innenkarten: {len(interior_map_ids):,}')
    print('Hinweis: Markerzahlen sind Rohzeilen aus den Clientdateien, keine Zahl '
          'eindeutiger Orte oder aktuell vorhandener Objekte.')
    if args.marker_jsonl:
        print(f'Marker-Extrakt: {args.marker_jsonl}')
    if args.link_jsonl:
        print(f'Übergangs-Extrakt: {args.link_jsonl}')
    if args.dungeon_jsonl:
        print(f'Dungeon-Extrakt: {args.dungeon_jsonl}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
