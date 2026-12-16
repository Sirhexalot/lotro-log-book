#!/usr/bin/env python3
"""Prepare the catalogue data that the PHP site reads at request time.

The static catalogue wrote one HTML file per entity. That meant a shared
heading or wording change rebuilt ~250.000 files. This tool writes small,
sharded data files instead; PHP renders the pages from them.

Layout of the output (default `phpdata/`):

    manifest.json                        schema version, shard map, counts
    <sprache>/maps.json                  map table for coordinates and names
    <sprache>/<art>/<shard>.json         {"entities": {id: record}}

`shard` is derived from the identifier, so a request reads exactly one small
file and never the whole catalogue. Records carry their already resolved
relations (previous quest, requirements, reverse links) so a page never needs
a global index.

    python3 tools/build_php_data.py                 # all languages
    python3 tools/build_php_data.py --sprache de    # one language
"""
from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

HIER = Path(__file__).resolve().parents[1]
DATEN = HIER / 'daten'
WEB = HIER / 'web'
sys.path.insert(0, str(HIER))
sys.path.insert(0, str(HIER / 'tools'))
from itemnamen import sauberer_name  # noqa: E402
from gebietssicht import display_name, group_for, map_tree  # noqa: E402
from instanzbeute_items import beute_ergaenzen, lade_beute, truhen_ids  # noqa: E402
try:
    from .sortierung import schluessel  # noqa: E402
except ImportError:
    from sortierung import schluessel  # noqa: E402

SPRACHEN = ('de', 'en', 'fr')
SCHEMA = 1

# Every kind the catalogue exposes; the shard names are part of the public
# router contract, so they are fixed here and checked in the tests.
ARTEN = ('q', 'd', 'i', 'recipe', 'title', 'virtue', 'area', 'region', 'p', 'f', 'l', 'mount')
# Catalogues that get sitemap entries. 'p' (professions) stays out on purpose:
# every profession address answers 301 to the crafting page, and a sitemap must
# only list pages that answer 200. The router keeps the redirects for old links.
SITEMAP_KINDS = ('q', 'd', 'i', 'area', 'region', 'recipe', 'title', 'virtue', 'set', 'giver',
                   'vendor', 'barter', 'barterware', 'vorkommen', 'f', 'l', 'mount', 'hobby')

# Quest-giver source, read once in main() and used by every language.
GIVER_SOURCE: dict | None = None
QUEST_GIVERS: dict = {}
VENDOR_SOURCE: dict | None = None
TAUSCHWAREN_SOURCE: dict | None = None
RECIPE_SOURCE: dict | None = None


def read_assignment(path: Path, variable: str):
    """Read `window.<variable> = …` from a generated web data file."""
    text = path.read_text(encoding='utf-8')
    match = re.search(r'window\.' + re.escape(variable) + r'\s*=\s*', text)
    if not match:
        raise SystemExit('%s: missing %s' % (path, variable))
    return json.JSONDecoder().raw_decode(text[match.end():])[0]


def shard_for(identifier: str) -> str:
    """Stable hash bucket, two hex characters.

    Game ids share a long prefix (all begin with 70), so slicing the id would
    put the whole catalogue into one file. A hash scatters it evenly instead;
    the bucket never changes for a given id.
    """
    return hashlib.md5(str(identifier).encode('utf-8')).hexdigest()[:2]


def klarer_name(text) -> str:
    text = str(text or '').replace('\\q', '"')
    text = re.sub(r'\[[A-Za-z]{1,4}\]', '', text)
    return re.sub(r'\s{2,}', ' ', text).strip()


def load_language(lang: str, chest_items=None) -> dict:
    quests = read_assignment(WEB / ('daten-%s.js' % lang), 'MQL_QUESTS')
    deeds = read_assignment(WEB / ('daten-taten-%s.js' % lang), 'MQL_QUESTS')
    try:
        replaced = read_assignment(WEB / ('daten-taten-%s.js' % lang), 'MQL_REPLACED')
    except SystemExit:
        replaced = {}
    maps = read_assignment(WEB / ('daten-%s.js' % lang), 'MQL_KARTEN')
    recipes = read_assignment(WEB / ('rezepte-%s.js' % lang), 'MQL_REZEPTE')['r']
    referenz = read_assignment(WEB / 'referenz.js', 'MQL_REFERENZ')
    items = json.loads((DATEN / 'items.json').read_text(encoding='utf-8'))['items']
    if chest_items is not None:
        items = items | {ident: row for ident, row in chest_items.items() if ident not in items}
    titles = json.loads((DATEN / 'titel.json').read_text(encoding='utf-8'))['eintraege']
    virtues = json.loads((DATEN / 'tugenden.json').read_text(encoding='utf-8'))['eintraege']
    return dict(quests=quests, deeds=deeds, replaced=replaced, maps=maps, recipes=recipes,
                professions=referenz.get('berufe') or {}, items=items,
                titles=titles, virtues=virtues)


def map_kind(entry: dict) -> str:
    return 'region' if entry.get('tier') == 1 else 'area'


def build_relations(quests: list[dict]) -> dict:
    """Resolve every cross reference a quest page prints, once at build time.

    PHP must not walk the whole catalogue for one page, so the relations carry
    the linked names as well as the ids.
    """
    by_id = {q['i']: q for q in quests}
    required_by = defaultdict(list)
    for quest in quests:
        for ident in quest.get('v') or []:
            required_by[ident].append(quest)
    by_giver = defaultdict(list)
    for quest in quests:
        if quest.get('g'):
            by_giver[quest['g']].append(quest)
    by_place = defaultdict(list)
    for quest in quests:
        spot = quest.get('gt')
        if spot:
            by_place[(spot[0], round(spot[1], 3), round(spot[2], 3))].append(quest)

    relations = {}
    for quest in quests:
        ident = quest['i']
        spot = quest.get('gt')
        relations[ident] = {
            'previous': [{'id': other, 'name': by_id[other]['n']}
                         for other in quest.get('pq') or [] if other in by_id],
            'next': [{'id': other, 'name': by_id[other]['n']}
                     for other in ([quest['nq']] if quest.get('nq') else []) if other in by_id],
            'requires': [{'id': other, 'name': by_id[other]['n']}
                         for other in quest.get('v') or [] if other in by_id],
            'requires_one': [{'id': other, 'name': by_id[other]['n']}
                             for other in quest.get('vo') or [] if other in by_id],
            'excludes': [{'id': other, 'name': by_id[other]['n']}
                         for other in quest.get('e') or [] if other in by_id],
            'required_by': [{'id': other['i'], 'name': other['n']}
                            for other in required_by.get(ident, [])],
            'same_giver': sum(1 for other in by_giver.get(quest.get('g') or '', [])
                              if other['i'] != ident),
            'same_place': sum(1 for other in by_place.get(
                (spot[0], round(spot[1], 3), round(spot[2], 3)), []) if other['i'] != ident) if spot else 0,
        }
    return relations


def title_grants(lang: str, titles: dict, quests: dict, deeds: dict) -> dict:
    """Resolve title grants onto the canonical pages selected by build_titel.

    The neutral edge catalogue uses the client's title IDs, while the website
    merges titles with the same displayed name. Existing protected page IDs
    remain separate exactly as in build_titel.baue_titel(); other members join
    the same page that build_titel's protected-ID rule would select.
    """
    catalogue = Path(os.environ.get(
        'LLB_CATALOGUE', Path.home() / '.cache' / 'llb-catalogue'))
    edge_file = catalogue / ('edges-%s.json' % lang)
    if not edge_file.is_file():
        raise SystemExit('MISSING: %s (title pages require grants edges)' % edge_file)

    from build_titel import client_titles, name_key, brauchbar, geschuetzte_ids
    client = client_titles()
    protected = geschuetzte_ids()
    groups: dict[str, list[str]] = defaultdict(list)
    pages: dict[str, list[str]] = defaultdict(list)
    for ident, entry in client.items():
        if brauchbar(entry) or ident in protected:
            groups[name_key(entry)].append(ident)
    for ident, entry in titles.items():
        pages[name_key(entry)].append(ident)

    canonical = {}
    for key, ids in groups.items():
        existing = pages.get(key, [])
        if not existing:
            continue
        protected_pages = [ident for ident in existing if ident in protected]
        for ident in ids:
            if ident in existing:
                canonical[ident] = ident
            elif len(protected_pages) > 1:
                canonical[ident] = max(
                    protected_pages,
                    key=lambda page_id: (len(titles[page_id].get('q') or {}),
                                         -int(page_id, 16)))
            elif protected_pages:
                canonical[ident] = protected_pages[0]
            else:
                canonical[ident] = existing[0]

    # A title that only the reward export names has a page but no client
    # entry; its own ID is then its canonical page, so its sources stay.
    for ident in titles:
        canonical.setdefault(ident, ident)
    edges = json.loads(edge_file.read_text(encoding='utf-8')).get('edges') or []
    result: dict[str, dict[tuple[str, str], list]] = defaultdict(dict)
    for edge in edges:
        if edge.get('kind') != 'grants':
            continue
        target = edge.get('to') or {}
        source = edge.get('from') or {}
        if target.get('type') != 'title' or source.get('type') not in ('quest', 'deed'):
            continue
        kind = 'q' if source['type'] == 'quest' else 'd'
        source_id = str(source.get('id') or '').upper()
        record = (quests if kind == 'q' else deeds).get(source_id)
        page_id = canonical.get(str(target.get('id') or '').upper())
        if not page_id or page_id not in titles or not record:
            continue
        path = record.get('f') or []
        extra = [
            kind, source_id, record.get('n') or '',
            path[-1] if path else '', path[0] if path else '', '',
        ]
        result[page_id][(kind, source_id)] = extra
    return {ident: sorted(rows.values(), key=lambda row: (row[0], row[2].casefold(), row[1]))
            for ident, rows in result.items()}


def virtue_grants(lang: str, virtues: dict, quests: dict, deeds: dict) -> dict:
    """Resolve virtue grants directly by stable virtue ID."""
    catalogue = Path(os.environ.get(
        'LLB_CATALOGUE', Path.home() / '.cache' / 'llb-catalogue'))
    edge_file = catalogue / ('edges-%s.json' % lang)
    if not edge_file.is_file():
        raise SystemExit('MISSING: %s (virtue pages require grants edges)' % edge_file)
    edges = json.loads(edge_file.read_text(encoding='utf-8')).get('edges') or []
    result: dict[str, dict[tuple[str, str], list]] = defaultdict(dict)
    for edge in edges:
        if edge.get('kind') != 'grants':
            continue
        target = edge.get('to') or {}
        source = edge.get('from') or {}
        if target.get('type') != 'virtue' or source.get('type') not in ('quest', 'deed'):
            continue
        kind = 'q' if source['type'] == 'quest' else 'd'
        source_id = str(source.get('id') or '').upper()
        record = (quests if kind == 'q' else deeds).get(source_id)
        target_id = str(target.get('id') or '').upper()
        if target_id not in virtues or not record:
            continue
        path = record.get('f') or []
        result[target_id][(kind, source_id)] = [
            kind, source_id, record.get('n') or '', path[-1] if path else '',
            path[0] if path else '', '',
        ]
    return {ident: sorted(rows.values(), key=lambda row: (row[0], row[2].casefold(), row[1]))
            for ident, rows in result.items()}


def write_shards(target: Path, lang: str, kind: str, records: dict) -> int:
    shards = defaultdict(dict)
    for ident, record in records.items():
        shards[shard_for(ident)][ident] = record
    folder = target / lang / kind
    folder.mkdir(parents=True, exist_ok=True)
    for shard, entries in shards.items():
        payload = json.dumps({'entities': entries}, ensure_ascii=False,
                             separators=(',', ':'), sort_keys=True)
        (folder / ('%s.json' % shard)).write_text(payload, encoding='utf-8')
    return len(shards)


def write_sitemaps(target: Path, sections: dict, lastmod: dict | None = None) -> None:
    """The URL set of every sitemap file, ready for PHP to render as XML."""
    # The item search also serves the first HTML catalogue page. Global
    # search and item filter combinations are not sitemap entries.
    from php_viewmodel import APP_SEGMENTS
    from feature import ki_seiten
    versteckt = set() if ki_seiten() else {'chat'}
    seiten = []
    for lang, seiten_map in APP_SEGMENTS.items():
        for page, segment in seiten_map.items():
            if page == 'suche' or page in versteckt:
                continue
            seiten.append('/' + lang + '/' + (segment + '/' if segment else ''))
    seiten = sorted(set(seiten))
    sections = dict(sections)
    # One canonical URL appears in exactly one section. List pages are
    # application pages, so they stay in sitemap-seiten.xml even when a list
    # model also names them under its entity section.
    einmalig = set(seiten)
    for name, urls in list(sections.items()):
        sections[name] = [url for url in urls if url not in einmalig]
    sections['/sitemap-seiten.xml'] = seiten
    payload = {'schema': 1, 'sections': {name: urls for name, urls in sorted(sections.items())},
               'index': sorted(sections)}
    if lastmod is not None:
        if set(lastmod) != set(sections) or any(
                len(lastmod[name]) != len(urls) for name, urls in sections.items()):
            raise ValueError('Sitemap lastmod does not match section URL lists')
        payload['lastmod'] = {name: lastmod[name] for name in sorted(sections)}
    (target / 'sitemaps.json').write_text(
        json.dumps(payload, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')


def write_list_shards(target: Path, pages: dict) -> int:
    """Overview pages, keyed by full path ("de/aufgabe/seite/2/")."""
    shards = defaultdict(dict)
    for key, record in pages.items():
        shards[shard_for(key)][key] = record
    folder = target / 'page-list'
    folder.mkdir(parents=True, exist_ok=True)
    for shard, entries in shards.items():
        payload = json.dumps({'pages': entries}, ensure_ascii=False,
                             separators=(',', ':'), sort_keys=True)
        (folder / ('%s.json' % shard)).write_text(payload, encoding='utf-8')
    return len(shards)


def write_landmark_index(target: Path, lang: str, landmarks: dict, maps: dict) -> None:
    """The compact index the filter browser reads: one row per landmark.

    Region and area names come from the map table, so a filtered page needs no
    second lookup. The landmarks without a position keep an empty area and are
    collected under "no area" in the browser.
    """
    labels = {'area': {}, 'region': {}, 'area_region': {}, 'area_group': {}}
    tree = map_tree()
    for idx, entry in maps.items():
        name = entry.get('name')
        if not name:
            continue
        if entry.get('tier') == 1:
            labels['region'][str(idx)] = name
        else:
            labels['area'][str(idx)] = display_name(int(idx), name, lang)
            group = group_for(int(idx), tree)
            if group:
                labels['area_group'][str(idx)] = {
                    'id': group['id'], 'label': group['label'][lang]
                }
    for ident, entry in landmarks.items():
        area = entry.get('area')
        # A region map is its own area: the region filter already covers it,
        # so it is no area in the tree and gets no area label.
        if area is not None and str(area) != str(entry.get('region')):
            labels['area_region'][str(area)] = str(entry.get('region'))
    rows = []
    for ident, entry in landmarks.items():
        area = entry.get('area')
        region = entry.get('region')
        teile = [entry['name']]
        if area is not None:
            teile.append(labels['area'].get(str(area), ''))
            group = labels['area_group'].get(str(area))
            if group:
                teile.append(group['label'])
        if region is not None:
            teile.append(labels['region'].get(str(region), ''))
        rows.append({'id': ident, 'name': entry['name'],
                     'area': int(area) if area is not None else None,
                     'region': int(region) if region is not None else None,
                     'quests': entry.get('quests') or 0,
                     # lower(), not casefold(): casefold turns ß into ss and the
                     # PHP side lowercases the query without that change.
                     'search': ' '.join(teil for teil in teile if teil).lower()})
    rows.sort(key=lambda row: schluessel(row['name']))
    payload = {'schema': 1, 'lang': lang, 'labels': labels, 'landmarks': rows}
    (target / lang / 'landmarks-index.json').write_text(
        json.dumps(payload, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')


def catalogue_detections(lang: str, quest_keys: set, deed_keys: set) -> dict:
    """Landmark detections per landmark, from the neutral quest/deed details.

    Each entry is ``[kind, id, objective index, condition position, all]``, the
    shape the map shard expects; ``all`` says whether the objective requires
    every condition.
    """
    base = Path(os.environ.get('LLB_CATALOGUE', Path.home() / '.cache/llb-catalogue'))
    path = base / ('catalogue-details-%s.json' % lang)
    detections: dict[str, list[list]] = defaultdict(list)
    if not path.is_file():
        print('WARNUNG: %s fehlt – Kartenmarker ohne Fortschrittsbedingungen' % path)
        return detections
    entries = json.loads(path.read_text(encoding='utf-8')).get('entries') or {}
    for ident, entry in entries.items():
        kind = 'quests' if ident in quest_keys else 'deeds' if ident in deed_keys else None
        if kind is None:
            continue
        for step in entry.get('steps') or []:
            found = step.get('detections') or []
            if not found:
                continue
            conditions = step.get('conditions') or 0
            required = step.get('required') or 0
            complete = int((required or conditions) >= conditions) if conditions else 0
            for position, landmark in found:
                detections[landmark].append([kind, ident, int(step['index']),
                                             position, complete])
    return detections


def write_landmark_map_shards(lang: str, landmarks: dict,
                              quest_keys: set | None = None,
                              deed_keys: set | None = None) -> None:
    """Map points plus exact quest/deed landmark-detection condition references."""
    detections = catalogue_detections(lang, quest_keys or set(), deed_keys or set())
    by_map: dict[str, list] = defaultdict(list)
    for ident, entry in landmarks.items():
        map_id = str(entry.get('map') or '')
        if not map_id or entry.get('x') is None or entry.get('y') is None:
            continue
        name = (entry.get('name') or {}).get(lang) or (entry.get('name') or {}).get('en') or ''
        by_map[map_id].append([ident, name, entry['x'], entry['y'], detections.get(ident, [])])
    folder = WEB / 'landmarken-karte'
    folder.mkdir(parents=True, exist_ok=True)
    for map_id, points in by_map.items():
        points.sort(key=lambda point: (schluessel(point[1]), point[0]))
        payload = json.dumps(points, ensure_ascii=False, separators=(',', ':'))
        (folder / (map_id + '-' + lang + '.js')).write_text(
            'window.MQL_LANDMARKEN_KARTE=' + payload + ';\n', encoding='utf-8')
    dashboard = {ident: refs for ident, refs in detections.items() if ident in landmarks}
    (folder / ('index-' + lang + '.js')).write_text(
        'window.MQL_LANDMARKEN_FORTSCHRITT='
        + json.dumps(dashboard, separators=(',', ':')) + ';\n', encoding='utf-8')


_REGION_POINTS: dict | None = None


def region_points() -> dict:
    """The six drawn regions with their percentage position on the world map."""
    global _REGION_POINTS
    if _REGION_POINTS is None:
        from build_abenteuer import ROOT_MAP, link_positions
        links = link_positions().get(ROOT_MAP, {})
        _REGION_POINTS = {str(ident): [round(point[0] / 1024 * 100, 2),
                                       round(-point[1] / 768 * 100, 2)]
                          for ident, point in links.items()}
    return _REGION_POINTS


def write_progress_dashboard_index(lang: str, quests: list[dict], deeds: list[dict],
                                   recipes: list[list], maps: dict) -> None:
    """Small client-only index for counts; omit descriptions and objectives.

    The payload also names where the region marks sit on the world map (the
    game's own links, as in the adventure overview) and how many crafting
    tiers a profession has, so the browser can show shares without a second
    request.
    """
    stufen: dict[str, int] = {}
    for row in recipes:
        if len(row) < 12 or not row[9]:
            continue
        try:
            stufen[str(row[9])] = max(stufen.get(str(row[9]), 0), int(row[11]) + 1)
        except (TypeError, ValueError):
            continue
    punkte = region_points()
    regionen = []
    for ident, entry in maps.items():
        if entry.get('tier') != 1 or not entry.get('name'):
            continue
        point = punkte.get(str(ident))
        if point:
            regionen.append([str(ident), entry['name'], point[0], point[1]])
    regionen.sort(key=lambda row: row[1])
    payload = {
        'quests': [[row.get('i'), row.get('l'), row.get('r')] for row in quests],
        'deeds': [[row.get('i'), row.get('l'), row.get('r')] for row in deeds],
        'regionen': regionen,
        'stufen': stufen,
    }
    (WEB / ('fortschritt-index-%s.js' % lang)).write_text(
        'window.MQL_DASHBOARD_INDEX=' + json.dumps(payload, ensure_ascii=False,
                                                    separators=(',', ':')) + ';\n',
        encoding='utf-8')
    # The start hero needs the totals only; a few hundred bytes instead of the
    # whole index. Landmark totals come from the landmark index.
    (WEB / ('fortschritt-zahlen-%s.js' % lang)).write_text(
        'window.MQL_FORTSCHRITT_ZAHLEN=' + json.dumps(
            {'quests': len(quests), 'deeds': len(deeds), 'stufen': stufen},
            ensure_ascii=False, separators=(',', ':')) + ';\n',
        encoding='utf-8')


def write_progress_recommendations(lang: str, deeds: list[dict],
                                   recipes: list[list]) -> None:
    """Compact browser-only data used only when the recommendation panel opens."""
    def conditions(deed: dict) -> list:
        return [[int(step[0]), [int(condition[2]) for condition in (step[2] or [])]]
                for step in (deed.get('s') or []) if step and step[2]]

    faction_source = Path('/Users/adrian/Developer/Lotro/lotro-data/factions.json')
    reputation = {}
    if faction_source.is_file():
        for ident, faction in json.loads(
                faction_source.read_text(encoding='utf-8'))['factions'].items():
            tiers = {str(row['tier']): row['required_reputation']
                     for row in faction['tiers']}
            if tiers:
                reputation['%08X' % faction['id']] = tiers
    payload = {
        'deeds': [[row.get('i'), row.get('n'), conditions(row)] for row in deeds],
        # id, name, profession, crafting tier, recipe level (the item level of
        # the result, as on the recipe page)
        'recipes': [[row[10], row[0], row[9], row[11], row[2]] for row in recipes
                    if len(row) > 11],
        'reputation': reputation,
    }
    (WEB / ('fortschritt-empfehlungen-%s.js' % lang)).write_text(
        'window.MQL_DASHBOARD_EMPFEHLUNGEN=' + json.dumps(
            payload, ensure_ascii=False, separators=(',', ':')) + ';\n',
        encoding='utf-8')


def area_lookup(lang: str) -> dict | None:
    """Visible area-tree labels for resolving legacy map paths, if generated."""
    path = WEB / ('areatree-%s.js' % lang)
    if not path.is_file():
        return None
    try:
        tree = read_assignment(path, 'MQL_AREATREE')
    except SystemExit:
        return None
    nodes = tree.get('nodes') or {}
    regions, zones, areas = {}, {}, {}
    for key, node in nodes.items():
        label = str(node.get('label') or '')
        parent = str(node.get('parent') or '')
        level = node.get('level')
        if level == 0:
            regions[label] = key
        elif level == 1:
            zones.setdefault((parent, label), key)
        elif level == 2:
            areas.setdefault((parent, label), key)
    return {'regions': regions, 'zones': zones, 'areas': areas}


def _fold_label(text: str) -> str:
    import unicodedata
    text = unicodedata.normalize('NFD', str(text or ''))
    text = ''.join(ch for ch in text if unicodedata.category(ch) != 'Mn')
    return text.casefold().replace('ß', 'ss')


def _match_label(table: dict, parent: str, label: str) -> str:
    key = table.get((parent, label))
    if key:
        return key
    wanted = _fold_label(label)
    hits = []
    for (p, candidate), value in table.items():
        if p != parent:
            continue
        folded = _fold_label(candidate)
        if folded == wanted or folded.endswith(wanted) or wanted.endswith(folded):
            hits.append((value, candidate))
    return hits[0][0] if len(hits) == 1 else ''


def record_places(record: dict, labels: dict, lookup: dict | None = None) -> tuple[set[str], set[str], list[str]]:
    """Canonical region and place keys of a quest/deed for list filters.

    Explicit schema-2 paths supply region → zone → area; the list shows the
    deepest evidenced place under its region. Rows without explicit geography
    keep their legacy map path so thematic entries stay filterable.
    """
    regionen: set[str] = set()
    gebiete: set[str] = set()
    namen: list[str] = []
    geo = record.get('geo') if isinstance(record.get('geo'), list) else []
    gek = record.get('gek') if isinstance(record.get('gek'), list) else []
    if geo:
        for index, path_labels in enumerate(geo):
            path_labels = list(path_labels or [])
            path_keys = list(gek[index]) if index < len(gek) and gek[index] else []
            if not path_labels or not path_labels[0]:
                continue
            region_key = path_keys[0] if path_keys and path_keys[0] else 'region:' + path_labels[0]
            labels['region'].setdefault(region_key, path_labels[0])
            regionen.add(region_key)
            region_label = path_labels[0]
            zone_label = path_labels[1] if len(path_labels) > 1 and path_labels[1] else ''
            area_label = path_labels[2] if len(path_labels) > 2 and path_labels[2] else ''
            if zone_label:
                zone_key = path_keys[1] if len(path_keys) > 1 and path_keys[1] else 'zone:' + zone_label
            else:
                zone_key = ''
            if area_label:
                area_key = path_keys[2] if len(path_keys) > 2 and path_keys[2] else 'area:' + area_label
                labels['area'].setdefault(area_key, area_label)
                labels['area_region'][area_key] = region_key
                gebiete.add(area_key)
                namen.extend(part for part in (region_label, zone_label, area_label) if part)
            elif zone_key:
                labels['area'].setdefault(zone_key, zone_label)
                labels['area_region'][zone_key] = region_key
                gebiete.add(zone_key)
                namen.extend(part for part in (region_label, zone_label) if part)
            else:
                namen.append(region_label)
        return regionen, gebiete, namen
    if lookup is not None:
        # Legacy map labels resolve against the visible schema-2 tree instead
        # of minting a second numeric option beside the canonical region.
        names = list(record.get('f') or [])
        if not names:
            return regionen, gebiete, namen
        region_key = lookup['regions'].get(names[0], '')
        region_label = names[0]
        if not region_key:
            normalized = _fold_label(names[0])
            hits = [(key, label) for label, key in lookup['regions'].items()
                    if _fold_label(label) == normalized or _fold_label(label).endswith(normalized)
                    or normalized.endswith(_fold_label(label))]
            if len(hits) != 1:
                return regionen, gebiete, namen
            region_key, region_label = hits[0]
        labels['region'].setdefault(region_key, region_label)
        regionen.add(region_key)
        namen.append(region_label)
        zone_key = ''
        if len(names) > 1:
            zone_key = _match_label(lookup['zones'], region_key, names[1])
        if not zone_key:
            return regionen, gebiete, namen
        zone_label = next((label for (parent, label), key in lookup['zones'].items()
                           if key == zone_key), names[1])
        area_key = ''
        for extra in names[2:]:
            hit = _match_label(lookup['areas'], zone_key, extra)
            if hit:
                area_key = hit
                area_label = next((label for (parent, label), key in lookup['areas'].items()
                                   if key == hit), extra)
                labels['area'][area_key] = area_label
                namen.append(area_label)
        if area_key:
            labels['area_region'][area_key] = region_key
            gebiete.add(area_key)
        else:
            labels['area'][zone_key] = zone_label
            labels['area_region'][zone_key] = region_key
            gebiete.add(zone_key)
            namen.append(zone_label)
        return regionen, gebiete, namen
    fk = record.get('fk') or []
    if fk:
        region = int(fk[0])
        gebiet = int(fk[1]) if len(fk) > 1 else region
        regionen.add(str(region))
        gebiete.add(str(gebiet))
        if gebiet != region:
            labels['area_region'][str(gebiet)] = str(region)
        for wert in (gebiet, region):
            name = labels['area'].get(str(wert)) or labels['region'].get(str(wert))
            if name:
                namen.append(name)
    return regionen, gebiete, namen


def write_faction_index(target: Path, lang: str, factions: dict,
                        quests: dict, deeds: dict, maps: dict) -> None:
    """The filter index for the faction browser.

    A faction has no place of its own, but its reputation sources do: each
    quest or deed carries its explicit schema-2 place path. The regions and
    deepest places become the faction's filter tree; an old map path remains
    only as fallback for a row without explicit geography.
    """
    labels = {'area': {}, 'region': {}, 'area_region': {}}
    lookup = area_lookup(lang)
    if lookup is None:
        for idx, entry in maps.items():
            name = entry.get('name')
            if not name:
                continue
            if entry.get('tier') == 1:
                labels['region'].setdefault(str(idx), name)
            else:
                labels['area'].setdefault(str(idx), name)

    rows = []
    for ident, eintrag in factions.items():
        regionen: set[str] = set()
        gebiete: set[str] = set()
        such_namen: list[str] = []
        aufgaben = taten = 0
        for quelle in eintrag.get('sources') or []:
            art, qid = quelle.get('kind'), quelle.get('id')
            record = quests.get(qid) if art == 'q' else deeds.get(qid)
            if not record:
                continue
            if art == 'q':
                aufgaben += 1
            else:
                taten += 1
            r, g, namen = record_places(record, labels, lookup)
            regionen |= r
            gebiete |= g
            such_namen.extend(namen)
        teile = [eintrag['name']] + such_namen
        teile.extend(labels['area'].get(str(wert)) or labels['region'].get(str(wert)) or ''
                     for wert in sorted(gebiete))
        rows.append({'id': ident, 'name': eintrag['name'],
                     'regions': sorted(regionen), 'areas': sorted(gebiete),
                     'quests': aufgaben, 'deeds': taten,
                     'search': ' '.join(dict.fromkeys(teil for teil in teile if teil)).lower()})
    rows.sort(key=lambda row: schluessel(row['name']))
    payload = {'schema': 1, 'lang': lang, 'labels': labels, 'factions': rows}
    (target / lang / 'factions-index.json').write_text(
        json.dumps(payload, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')


def write_title_index(target: Path, lang: str, titles: dict,
                      quests: dict, deeds: dict, maps: dict) -> None:
    """The filter index for the title browser.

    A title has no place of its own; its sources do. Each source carries its
    explicit schema-2 place path; deeds carry their kind. Both become filters:
    origin (deed or quest), kind and the region/place tree.
    """
    labels = {'area': {}, 'region': {}, 'area_region': {}}
    lookup = area_lookup(lang)
    if lookup is None:
        for idx, entry in maps.items():
            name = entry.get('name')
            if not name:
                continue
            if entry.get('tier') == 1:
                labels['region'].setdefault(str(idx), name)
            else:
                labels['area'].setdefault(str(idx), name)

    # Deed types arrive already localized from the explicit catalogue field
    # in the web model (`build_daten.py`).
    from php_viewmodel import OTHER_DEED
    from titelarten import label as titelart
    fremd = set(OTHER_DEED.values())

    def tat_art(ident: str) -> str:
        name = str((deeds.get(str(ident).upper()) or {}).get('type') or '')
        return '' if name in fremd else name

    rows = []
    for ident, eintrag in titles.items():
        quellen = ((eintrag.get('q') or {}).get(lang)
                   or (eintrag.get('q') or {}).get('en') or [])
        regionen: set[str] = set()
        gebiete: set[str] = set()
        such_namen: list[str] = []
        aufgaben = taten = 0
        arten: set[str] = set()
        for quelle in quellen:
            art, qid = quelle[0], quelle[1]
            record = quests.get(qid) if art == 'q' else deeds.get(qid)
            if not record:
                continue
            if art == 'q':
                aufgaben += 1
            else:
                taten += 1
                # "Weitere Tat" is the fallback for an unrecorded kind, not a kind.
                kind = tat_art(qid)
                if kind:
                    arten.add(kind)
            r, g, namen = record_places(record, labels, lookup)
            regionen |= r
            gebiete |= g
            such_namen.extend(namen)
        # The client's title kind ("Crafting", "Kinship", …) is its own filter:
        # it is the only statement about titles that no quest or deed awards.
        arten_titel = [titelart(kind, lang) for kind in (eintrag.get('k') or [])
                       if titelart(kind, lang)]
        teile = [eintrag['name']] + arten_titel
        for quelle in quellen:
            teile.append(quelle[2])
        teile.extend(such_namen)
        for wert in sorted(gebiete):
            teile.append(labels['area'].get(str(wert))
                         or labels['region'].get(str(wert)) or '')
        teile.extend(sorted(arten))
        rows.append({'id': ident, 'name': eintrag['name'],
                     'regions': sorted(regionen), 'areas': sorted(gebiete),
                     'quests': aufgaben, 'deeds': taten, 'arten': sorted(arten),
                     'cats': arten_titel,
                     'search': ' '.join(dict.fromkeys(teil for teil in teile if teil)).lower()})
    rows.sort(key=lambda row: schluessel(row['name']))
    # Deed kinds arrive already localised from the page models; they are their
    # own labels.
    labels['art'] = {art: art for row in rows for art in row['arten']}
    labels['cat'] = {wert: wert for row in rows for wert in row['cats']}
    payload = {'schema': 1, 'lang': lang, 'labels': labels, 'titles': rows}
    (target / lang / 'titles-index.json').write_text(
        json.dumps(payload, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')



def warband_seiten(lang: str, models: dict) -> dict | None:
    """Kampfgruppen-Bezüge für die Aufgaben- und Tatseiten.

    `namen` löst die verlinkten IDs zu den Namen auf, die die Seiten selbst
    zeigen; `nennt` ist die Spoilerregel des Helfers. `kuratiert` ist die
    aufgelöste Familie aus `warbands.json` (Anführer, Landschaft, Tagesreset,
    Ruf) — ohne die Datei leer, ohne Ausnahme. Ohne Kandidaten im Katalog und
    ohne Familie gibt es nichts zu zeigen.
    """
    import kampfgruppen as kampf
    daten = kampf.laden(lang, KATALOG)
    daten['kuratiert'] = kampf.kuratiert(lang, KATALOG)
    daten['profile'] = kampf.profile(lang, KATALOG)
    if not daten['quests'] and not daten['deeds'] \
            and not daten['kuratiert']['quests'] and not daten['kuratiert']['deeds'] \
            and not daten['profile']['quests'] and not daten['profile']['deeds']:
        return None
    marke = re.compile(r'\[[A-Za-z]{1,4}\]')

    def sauber(text):
        return ' '.join(marke.sub('', str(text or '')).split())

    namen = {}
    for art in ('q', 'd'):
        for ident, row in (models.get(art) or {}).items():
            namen[ident] = sauber(row.get('n'))
    daten['namen'] = namen
    daten['mobs'] = {key: {sprache: sauber(wert) for sprache, wert in (namen_map or {}).items()}
                     for key, namen_map in (daten.get('mobs') or {}).items()}
    daten['nennt'] = kampf.nennt_gegner
    return daten


def write_kampfgruppen_index(target: Path, lang: str, models: dict,
                             maps: dict, catalogue: Path) -> None:
    """The filter index for the warband list.

    A warband is no object of the client data. The rows are the curated family
    from `warbands.json` (each leader's quests and deeds); a catalogue without
    that file falls back to the candidate hint, so an older state keeps its
    rows. Nothing is inferred from a name here. Rows carry the type
    (quest/deed) and the map path the entry's own page shows; no creature name,
    so the list cannot spoil a leader.
    """
    import kampfgruppen as kampf

    labels = {'area': {}, 'region': {}, 'area_region': {}}
    for idx, entry in maps.items():
        name = entry.get('name')
        if not name:
            continue
        if entry.get('tier') == 1:
            labels['region'][str(idx)] = name
        else:
            labels['area'][str(idx)] = name

    familie = kampf.kuratiert(lang, catalogue)
    if familie['quests'] or familie['deeds']:
        quelle = {'q': familie['quests'], 'd': familie['deeds']}
    else:
        # Older catalogue without the curated family: the candidate hint stays.
        kandidaten = kampf.laden(lang, catalogue)
        quelle = {'q': kandidaten['quests'], 'd': kandidaten['deeds']}
    rows = []
    for art, kind in (('q', 'quest'), ('d', 'deed')):
        for ident in sorted(quelle[art]):
            record = models.get(art, {}).get(ident)
            if not record:
                continue
            name = record.get('n') or ''
            # Quest names keep the client's gender marks (`[fn]`); the list is
            # read, not decoded, so they are dropped here like on the pages.
            name = re.sub(r'\[[A-Za-z]{1,4}\]', '', name).strip()
            if not name:
                continue
            geo = record.get('geo') if isinstance(record.get('geo'), list) else []
            gek = record.get('gek') if isinstance(record.get('gek'), list) else []
            regions, areas = set(), set()
            if geo:
                for index, path_labels in enumerate(geo):
                    path_labels = list(path_labels or [])
                    path_keys = list(gek[index]) if index < len(gek) and gek[index] else []
                    if not path_labels or not path_labels[0]:
                        continue
                    region_key = path_keys[0] if path_keys else 'region:' + path_labels[0]
                    labels['region'].setdefault(region_key, path_labels[0])
                    regions.add(region_key)
                    if len(path_labels) > 2 and path_labels[2]:
                        place_key = path_keys[2] if len(path_keys) > 2 and path_keys[2] else 'area:' + path_labels[2]
                        labels['area'].setdefault(place_key, path_labels[2])
                    elif len(path_labels) > 1 and path_labels[1]:
                        place_key = path_keys[1] if len(path_keys) > 1 and path_keys[1] else 'zone:' + path_labels[1]
                        labels['area'].setdefault(place_key, path_labels[1])
                    else:
                        continue
                    areas.add(place_key)
                    labels['area_region'][str(place_key)] = str(region_key)
            else:
                fk = record.get('fk') or []
                region = int(fk[0]) if len(fk) > 0 else None
                gebiet = int(fk[1]) if len(fk) > 1 else region
                regions = {region} if region is not None else set()
                areas = {gebiet} if gebiet is not None else set()
                if region is not None and gebiet is not None and gebiet != region:
                    labels['area_region'][str(gebiet)] = str(region)
                regions = {str(wert) for wert in regions}
                areas = {str(wert) for wert in areas}
            teile = [name]
            for wert in sorted(areas):
                teile.append(labels['area'].get(str(wert))
                             or labels['region'].get(str(wert)) or '')
            rows.append({'id': ident, 'name': name, 'kind': kind,
                         'regions': sorted(regions), 'areas': sorted(areas),
                         'search': ' '.join(teil for teil in teile if teil).lower()})
    rows.sort(key=lambda row: (schluessel(row['name']), row['id']))
    payload = {'schema': 1, 'lang': lang, 'labels': labels, 'rows': rows}
    (target / lang / 'kampfgruppen-index.json').write_text(
        json.dumps(payload, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')


def write_instance_index(target: Path, lang: str, instanzen: dict, maps: dict,
                         instance_data: dict | None = None) -> None:
    """The compact index for the instance browser.

    One row per client finder selection with translated name/cluster and the
    client's explicit level ranges, group sizes and difficulty tiers.
    """
    labels = {'area': {}, 'region': {}, 'area_region': {}, 'cluster': {}}
    for idx, entry in maps.items():
        name = entry.get('name')
        if not name:
            continue
        if entry.get('tier') == 1:
            labels['region'][str(idx)] = name
        else:
            labels['area'][str(idx)] = name
    rows = []
    for ident, eintrag in instanzen.items():
        name = (eintrag.get('name') or {}).get(lang) or (eintrag.get('name') or {}).get('en') or ''
        if not name:
            continue
        area = eintrag.get('area')
        region = eintrag.get('region')
        if area is not None and region is not None and area != region:
            labels['area_region'][str(area)] = str(region)
        cluster_id = eintrag.get('cluster_id') or 0
        cluster = (eintrag.get('cluster') or {}).get(lang) or ''
        if cluster:
            labels['cluster'][str(cluster_id)] = cluster
        teile = [name, cluster, (eintrag.get('group') or {}).get(lang) or '']
        if area is not None:
            teile.append(labels['area'].get(str(area))
                         or labels['region'].get(str(area)) or '')
        bosses = (instance_data or {}).get('bosse', {}).get(lang, {}).get(ident, [])
        # A boss name is searchable, so "Balhest" finds Feste Elendil.
        teile.extend(bosses)
        rows.append({'id': ident, 'name': name,
                      'level': eintrag.get('level'),
                      'level_max': eintrag.get('level_max'),
                      # Positive client default only; None when the template
                      # carries a sentinel instead of a duration.
                      'duration': (eintrag.get('duration_minutes')
                                   if isinstance(eintrag.get('duration_minutes'), int)
                                   and eintrag.get('duration_minutes') > 0 else None),
                      'cluster_id': cluster_id, 'cluster': cluster,
                      'group': (eintrag.get('group') or {}).get(lang) or '',
                      'group_sizes': sorted(eintrag.get('group_sizes') or []),
                      'difficulties': sorted(eintrag.get('difficulties') or []),
                      'boss_count': len(bosses),
                     'region': region, 'area': area,
                     'players': eintrag.get('players'),
                     'type': eintrag.get('type') or 'sonst',
                      # Never link a quest absent from the published catalogue.
                      'quest': None,
                     'search': ' '.join(teil for teil in teile if teil).lower()})
    rows.sort(key=lambda row: schluessel(row['name']))
    payload = {'schema': 2, 'lang': lang, 'labels': labels, 'instances': rows}
    (target / lang / 'instances-index.json').write_text(
        json.dumps(payload, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')


def write_boss_index(target: Path, lang: str, instanzen: dict,
                     instance_data: dict) -> None:
    """Proven bosses as one flat list: boss, genus/species and its instance.

    A boss is only listed where a chest marker proved its position (see
    tools/instanzgegner.py). The list has no detail page of its own: the row
    leads to the instance where the boss stands.
    """
    instance_segment = {'de': 'instanz', 'en': 'instance', 'fr': 'instance'}[lang]
    rows = []
    seen = set()
    for ident, details in (instance_data.get('bosse_details') or {}).get(lang, {}).items():
        entry = instanzen.get(ident) or {}
        instance_name = (entry.get('name') or {}).get(lang) or ''
        if not instance_name:
            continue
        for boss in details:
            try:
                boss_id = '%08X' % int(boss['id'])
            except (TypeError, ValueError):
                continue
            # The detail page names each boss once per instance; two creature
            # ids with the same displayed name would otherwise list twice.
            key = (ident, boss['name'])
            if key in seen:
                continue
            seen.add(key)
            row = {
                'id': boss_id,
                'name': boss['name'],
                'genus': boss['genus'],
                'species': boss['species'],
                # Client enum codes stay the filter keys, so a link keeps its
                # meaning when the language changes.
                'genus_key': str(boss.get('genus_key') or ''),
                'species_key': str(boss.get('species_key') or ''),
                'instance': ident,
                'instance_name': instance_name,
                'url': '/%s/%s/%s/' % (lang, instance_segment, ident),
                'search': ' '.join(filter(None, (boss['name'], boss['genus'],
                                                 boss['species'], instance_name))).lower(),
            }
            for feld in ('subspecies', 'alignment', 'class', 'class_filter',
                         'faction', 'gender', 'trophies', 'areas'):
                if feld in boss:
                    row[feld] = boss[feld]
            teile = [row['name'], row['genus'], row['species'],
                     row.get('subspecies'), row.get('alignment'), row.get('class'),
                     row.get('class_filter'), row.get('faction'),
                     *((row.get('areas') or [])), instance_name]
            row['search'] = ' '.join(filter(None, teile)).lower()
            rows.append(row)
    rows.sort(key=lambda row: (schluessel(row['name']), row['instance'], row['id']))
    # Filter labels: the client codes stay in the address, the names travel.
    labels = {'genus': {}}
    for row in rows:
        if row['genus_key']:
            labels['genus'].setdefault(row['genus_key'], row['genus'])
    payload = {'schema': 1, 'lang': lang, 'labels': labels, 'bosses': rows,
               'zaehler': {'gesamt': len(rows),
                           'bosse': len({row['id'] for row in rows}),
                           'instanzen': len({row['instance'] for row in rows})}}
    (target / lang / 'bosses-index.json').write_text(
        json.dumps(payload, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')


def chest_chance(chance, lang):
    value = '%g' % (chance * 100)
    return value + '%' if lang == 'en' else value.replace('.', ',') + '\u00a0%'


def chest_source_rows(sources, lang, item_id):
    """Merge only one condition dimension at a time, keeping valid combinations."""
    by_instance = {}
    for source in sources:
        name, url, conditions = by_instance.setdefault(
            source['instance'], (source['name'], source['url'], defaultdict(set)))
        axes = tuple(tuple(range(span[0], span[-1] + 1)) if span else ()
                     for span in (source['level'], source['tier'], source['group']))
        conditions[axes].add(source['chance'])

    def span_label(values, prefix=''):
        bands = []
        for value in values:
            if bands and bands[-1][-1] + 1 == value:
                bands[-1].append(value)
            else:
                bands.append([value])
        return ' / '.join(f'{prefix}{band[0]}' +
                          (f'–{prefix}{band[-1]}' if len(band) > 1 else '') for band in bands)

    labels = {
        'de': ('Stufe %s', '%s Spieler', '%s Spieler', 'Chance je Truhe'),
        'en': ('Level %s', '%s player', '%s players', 'Chance per chest'),
        'fr': ('Niveau %s', '%s joueur', '%s joueurs', 'Chance par coffre'),
    }[lang]
    result = []
    from urllib.parse import urlencode
    for name, url, conditions in by_instance.values():
        rows = [(*axes, tuple(sorted(chances, reverse=True))) for axes, chances in conditions.items()]
        for axis in (0, 1, 2):
            merged = defaultdict(set)
            for row in rows:
                merged[row[:axis] + row[axis+1:]].update(row[axis])
            rows = [key[:axis] + (tuple(sorted(values)),) + key[axis:] for key, values in merged.items()]
        lines = []
        for level, tier, players, chances in sorted(rows):
            lines.append(' · '.join(filter(None, (
                labels[0] % span_label(level) if level else '',
                span_label(tier, 'T'),
                labels[1 if players == (1,) else 2] % span_label(players) if players else '',
                labels[3] + ': ' + ' / '.join(chest_chance(p, lang).replace('\u00a0', ' ') for p in chances),
            ))))
        href = url + '?' + urlencode({'truhenbeute.q': item_id}) + '#truhenbeute'
        result.append({'text': name, 'url': href, 'conditions': lines})
    return sorted(result, key=lambda row: (schluessel(row['text']), row['url']))


def write_instance_details(target: Path, lang: str, instanzen: dict, quests: dict,
                           maps: dict, items: dict, quest_pages: dict, loot_data: dict,
                           map_previews: dict, instance_data: dict,
                           sitemap_hashes: dict | None = None,
                           truhen=None) -> dict:
    """Localized instance pages from the finder, quest catalogue and loot audit."""
    from php_viewmodel import route, eignung_daten
    loot_instances = loot_data.get('instanzen') or {}
    pools = loot_data.get('pools') or []
    labels = {
        'de': {'level': 'Stufe', 'players': 'Spieler', 'tiers': 'Schwierigkeit',
               'duration': 'Dauer', 'all_classes': 'Alle Klassen',
               'siblings': 'Weitere Instanzen dieser Gruppe',
               'cluster': 'Instanzgruppe'},
        'en': {'level': 'Level', 'players': 'Players', 'tiers': 'Difficulty',
               'duration': 'Duration', 'all_classes': 'All classes',
               'siblings': 'Other instances in this group',
               'cluster': 'Instance group'},
        'fr': {'level': 'Niveau', 'players': 'Joueurs', 'tiers': 'Difficulté',
               'duration': 'Durée', 'all_classes': 'Toutes les classes',
               'siblings': 'Autres instances de ce groupe',
               'cluster': 'Groupe d’instances'},
    }[lang]
    quest_segment = {'de': 'aufgabe', 'en': 'quest', 'fr': 'quete'}[lang]
    area_segment = {'de': 'gebiet', 'en': 'area', 'fr': 'zone'}[lang]
    instance_segment = {'de': 'instanz', 'en': 'instance', 'fr': 'instance'}[lang]
    details = {}
    siblings = {}
    for sibling_id, sibling in instanzen.items():
        cluster_id = sibling.get('cluster_id')
        sibling_name = (sibling.get('name') or {}).get(lang) or ''
        if cluster_id and sibling_name and (sibling.get('cluster') or {}).get(lang):
            siblings.setdefault(cluster_id, []).append({
                'id': sibling_id, 'name': sibling_name,
                'url': '/%s/%s/%s/' % (lang, instance_segment, sibling_id),
            })
    for group in siblings.values():
        group.sort(key=lambda row: (schluessel(row['name']), row['id']))
    item_sources: dict[str, dict[str, dict]] = {}
    from set_viewmodel import (SEGMENT as SET_SEGMENT, WORDS as SET_WORDS,
                               chance_spanne, spanne)

    def chest_sets(ident: str) -> list:
        """Per chest series: the sets it yields, grouped by class (client-evidenced)."""
        if truhen is None:
            return []
        rows = []
        for chest in truhen.instanz(ident, lang):
            klassen = []
            for gruppe in chest['klassen']:
                werte = [entry['chance'] for entry in gruppe['sets'] if entry['chance']]
                spanne_ = chance_spanne((min(w[0] for w in werte), max(w[1] for w in werte)),
                                        lang) if werte else ''
                klassen.append({
                    'label': gruppe['label'] or labels['all_classes'],
                    'chance': SET_WORDS[lang]['each'] % spanne_ if spanne_ else '',
                    'sets': [{'name': entry['name'], 'pieces': entry['pieces'],
                              'url': '/%s/%s/%s/' % (lang, SET_SEGMENT[lang], entry['id'])}
                             for entry in gruppe['sets']],
                })
            rows.append({'name': chest['name'],
                         'tier': ('%s %s' % (labels['level'], spanne(chest['tiers']))
                                  if chest['tiers'] else ''),
                         'anzahl': len({entry['url'] for klasse in klassen
                                        for entry in klasse['sets']}),
                         'klassen': klassen})
        return rows

    for ident, entry in instanzen.items():
        name = (entry.get('name') or {}).get(lang) or ''
        if not name:
            continue
        desc = (entry.get('description') or {}).get(lang) or ''
        heading = re.match(r'<u>(.*?)</u>', desc, flags=re.S)
        if heading and heading.group(1).strip().casefold() == name.strip().casefold():
            desc = desc[heading.end():]
        desc = re.sub(r'<[^>]*>', '', desc).replace('\\n', '\n').replace('\\q', '').strip()
        import seo
        description_seo = seo.fit(' '.join(desc.split()), seo.DESC_MAX) if desc else ''
        facts = []
        if entry.get('level') is not None:
            end = entry.get('level_max') or entry['level']
            facts.append({'label': labels['level'],
                          'value': str(entry['level']) + ('–' + str(end) if end != entry['level'] else '')})
        if entry.get('group_sizes'):
            facts.append({'label': labels['players'], 'value': ' / '.join(map(str, entry['group_sizes']))})
        if entry.get('difficulties'):
            facts.append({'label': labels['tiers'], 'value': ' / '.join('T' + str(x) for x in entry['difficulties'])})
        duration = entry.get('duration_minutes')
        if isinstance(duration, int) and duration > 0:
            unit = {'de': 'Min.', 'en': 'min', 'fr': 'min'}[lang]
            facts.append({'label': labels['duration'],
                          'value': '%s %s' % (duration, unit), 'raster': True})
        if entry.get('cluster', {}).get(lang):
            facts.append({'label': labels['cluster'], 'value': entry['cluster'][lang]})
        for field, label in (('area', {'de': 'Landschaft', 'en': 'Area', 'fr': 'Zone'}[lang]),
                             ('region', {'de': 'Region', 'en': 'Region', 'fr': 'Région'}[lang])):
            place_id = entry.get(field)
            place = maps.get(str(place_id), maps.get(place_id)) if place_id is not None else None
            if place and place.get('name'):
                facts.append({'label': label, 'value': place['name'],
                              'url': '/%s/%s/%s/' % (lang, area_segment, place_id)})
        task_rows = []
        for qid in entry.get('quests') or ([entry['quest']] if entry.get('quest') else []):
            quest = quests.get(str(qid))
            if quest:
                task_rows.append({'id': str(qid), 'name': quest.get('n') or quest.get('name') or str(qid),
                                  'url': '/%s/%s/%s/' % (lang, quest_segment, qid)})
        map_record = loot_instances.get(ident, {}).get('karte') or {}
        image_id = map_record.get('bild')
        preview = map_previews.get(str(image_id))
        map_url = '/karten/instanzen/%s' % preview[0].name if preview else ''
        quest_rewards = []
        for task in task_rows:
            for group in quest_pages.get(task['id'], {}).get('reward_groups') or []:
                for item in group['items']:
                    quest_rewards.append({
                        'id': str(len(quest_rewards)), 'name': item['text'], 'url': item['url'],
                        'image': item['icon'], 'icon': item['symbol'] or 'gegenstand',
                        'meta': ' · '.join(filter(None, (
                            '%s ×' % item['qty'] if item['qty'] > 1 else '', group['label']))),
                        'eignung': item.get('eignung') or {},
                        'quest_id': task['id'], 'quest': task['name'], 'quest_url': task['url'],
                    })
        encounter_model = {}
        raw_encounter = entry.get('encounter') or {}
        if raw_encounter:
            def encounter_quest(ident):
                quest = quests.get(str(ident))
                if not quest:
                    return None
                name = quest.get('n') or str(ident)
                return {'name': name, 'text': name,
                        'url': '/%s/%s/%s/' % (lang, quest_segment, ident)}
            epic = encounter_quest((raw_encounter.get('epic_quest') or {}).get('quest'))
            if epic:
                encounter_model['epic_quest'] = epic
            weekly = []
            featured = raw_encounter.get('featured_instance') or {}
            for key in ('cap_quest', 'non_cap_quest'):
                row = encounter_quest(featured.get(key))
                if row and row not in weekly:
                    weekly.append(row)
            if weekly:
                encounter_model['weekly_instances'] = weekly
            random_quests = []
            for group in raw_encounter.get('random_bestowal_quests') or []:
                for qid in group.get('quests') or []:
                    row = encounter_quest(qid)
                    if row and row not in random_quests:
                        random_quests.append(row)
            if random_quests:
                encounter_model['random_quests'] = random_quests
        details[ident] = {
            'id': ident, 'name': name, 'description': desc,
            'description_seo': description_seo, 'facts': facts,
            'cluster': entry.get('cluster', {}).get(lang) or '',
            'siblings_label': labels['siblings'],
            'siblings': [row for row in siblings.get(entry.get('cluster_id'), [])
                         if row['id'] != ident],
            'tasks': task_rows,
            'map': map_url,
            'map_size': list(preview[1:]) if preview else [],
            'enemies': instance_data['gegner'][lang].get(ident, []),
            'enemy_groups': instance_data['gruppen'][lang].get(ident, []),
            'bosses': instance_data['bosse'][lang].get(ident, []),
            'enemy_count': len(instance_data['gegner'][lang].get(ident, [])),
            'species_count': sum(len(group['arten'])
                                 for group in instance_data['gruppen'][lang].get(ident, [])),
            'quest_rewards': quest_rewards,
            **({'encounter': encounter_model} if encounter_model else {}),
        }
        loot_items = {}
        for condition in loot_instances.get(ident, {}).get('beute') or []:
            pool_id = condition.get('pool')
            pool = pools[pool_id] if isinstance(pool_id, int) and 0 <= pool_id < len(pools) else []
            band = tuple(condition.get('stufe') or [])
            tier = tuple(condition.get('tier') or [])
            group = tuple(condition.get('gruppe') or [])
            for item in pool:
                iid = str(item.get('i') or '').upper()
                p = float(item.get('p') or 0)
                if p <= 0:
                    continue
                item_name = sauberer_name((item.get('namen') or {}).get(lang) or '', lang)
                if iid and item_name:
                    drop = loot_items.setdefault(iid, {
                        'id': iid, 'name': item_name, 'url': route(lang, 'i', iid) if iid in items else '',
                        'image': (items.get(iid) or {}).get('ic'), 'conditions': {},
                    })
                    drop['conditions'].setdefault((band, tier, group), set()).add(p)
                if iid not in items:
                    continue
                key = (ident, band, tier, group, p)
                item_sources.setdefault(iid, {})[key] = {
                    'instance': ident, 'name': name,
                    'url': '/%s/%s/%s/' % (lang, instance_segment, ident),
                    'level': list(band), 'tier': list(tier), 'group': list(group),
                     'chance': p,
                }
        chest_loot = []
        for drop in sorted(loot_items.values(), key=lambda row: (schluessel(row['name']), row['id'])):
            conditions = drop.pop('conditions')
            chances = sorted(set().union(*conditions.values()), reverse=True)
            chest_loot.append(dict(drop, eignung=eignung_daten(items.get(drop['id'])),
                                  chance=' / '.join(chest_chance(p, lang) for p in chances),
                                  conditions=[
                                      {'level': band, 'tier': tier, 'players': group,
                                       'chances': sorted(values, reverse=True)}
                                      for (band, tier, group), values in sorted(conditions.items())
                                  ]))
        details[ident]['chest_loot'] = chest_loot
        details[ident]['chest_sets'] = chest_sets(ident)
    (target / lang / 'instance-details.json').write_text(
        json.dumps({'instances': details}, ensure_ascii=False, separators=(',', ':')),
        encoding='utf-8')
    if sitemap_hashes is not None:
        from sitemap_lastmod import fingerprint
        segment = {'de': 'instanz', 'en': 'instance', 'fr': 'instance'}[lang]
        for ident, page in details.items():
            sitemap_hashes['/%s/%s/%s/' % (lang, segment, ident)] = fingerprint(page)
    return item_sources


def write_pages(target: Path, lang: str, kind: str, pages: dict,
                sitemap_hashes: dict | None = None) -> int:
    """Render-ready view models, one shard per hash bucket.

    These are what PHP hands to Twig. Keeping them apart from the raw records
    means a request reads only what it prints.
    """
    import seo
    # Zwei Einträge mit gleichem Namen und gleichen Fakten bekommen einen
    # unterscheidenden Zusatz, bevor sie geschrieben werden (tools/seo.py).
    seo.dedupe(lang, kind, pages)
    if sitemap_hashes is not None:
        from php_viewmodel import route
        if kind == 'set':
            from set_viewmodel import SEGMENT
            make_url = lambda ident: '/%s/%s/%s/' % (lang, SEGMENT[lang], ident)
        elif kind == 'giver':
            from giver_viewmodel import SEGMENT
            make_url = lambda ident: '/%s/%s/%s/' % (lang, SEGMENT[lang], ident)
        elif kind == 'vendor':
            from vendor_viewmodel import vendor_url
            make_url = lambda ident: vendor_url(lang, ident)
        elif kind == 'barter':
            from barter_viewmodel import barter_url
            make_url = lambda ident: barter_url(lang, ident)
        elif kind == 'barterware':
            from barter_viewmodel import ware_url
            make_url = lambda ident: ware_url(lang, ident)
        else:
            make_url = lambda ident: route(lang, kind, ident)
        from sitemap_lastmod import fingerprint
        for ident, page in pages.items():
            sitemap_hashes[make_url(ident)] = fingerprint(page)
    return write_shards(target, lang, 'page-' + kind, pages)


def language_data(model: dict, lang: str, fraktionen: dict, landmarken: dict,
                  reittiere: dict | None = None) -> dict:
    maps = {str(m['idx']): m for m in model['maps']}
    out: dict[str, dict] = {kind: {} for kind in ARTEN}
    for ident, entry in (reittiere or {}).items():
        name = (entry.get('name') or {}).get(lang) or (entry.get('name') or {}).get('en')
        if name:
            out['mount'][ident] = {'id': ident, 'name': name}

    quest_relations = build_relations(model['quests'])
    deed_relations = build_relations(model['deeds'])

    for quest in model['quests']:
        record = dict(quest)
        record['rel'] = quest_relations[quest['i']]
        # The quest page links to the giver's own page when one exists. The
        # name still comes from the game data; the id only makes it clickable.
        if QUEST_GIVERS.get(quest['i']):
            record['gi'] = QUEST_GIVERS[quest['i']]
        out['q'][quest['i']] = record
    for deed in model['deeds']:
        record = dict(deed)
        record['rel'] = deed_relations[deed['i']]
        out['d'][deed['i']] = record

    for ident, item in model['items'].items():
        if item.get('instanztruhe_neu'):
            name = sauberer_name((item.get('n') or {}).get(lang), lang)
        else:
            name = klarer_name((item.get('n') or {}).get(lang)
                               or (item.get('n') or {}).get('en') or '')
        if not name:
            continue
        record = dict(item)
        record['name'] = name
        out['i'][ident] = record

    for row in model['recipes']:
        out['recipe'][row[10]] = row

    for ident, title in model['titles'].items():
        name = klarer_name((title.get('n') or {}).get(lang)
                           or (title.get('n') or {}).get('en') or '')
        if not name:
            continue
        record = dict(title)
        record['name'] = name
        out['title'][ident] = record

    for ident, virtue in model['virtues'].items():
        name = klarer_name((virtue.get('n') or {}).get(lang)
                           or (virtue.get('n') or {}).get('en') or '')
        if not name:
            continue
        record = dict(virtue)
        record['name'] = name
        out['virtue'][ident] = record

    used_professions = {row[9] for row in model['recipes']}
    for ident, profession in model['professions'].items():
        if ident not in used_professions:
            continue
        record = dict(profession)
        record['name'] = ((profession.get('n') or {}).get(lang)
                          or (profession.get('n') or {}).get('en') or ident)
        out['p'][ident] = record

    for ident, entry in maps.items():
        record = dict(entry)
        record['name'] = entry.get('name') or ''
        out[map_kind(entry)][ident] = record

    # Factions and landmarks come from their own build steps; the names are
    # already localized there, this picks the language of the page.
    for ident, entry in fraktionen.items():
        name = (entry.get('name') or {}).get(lang) or (entry.get('name') or {}).get('en') or ''
        if not name:
            continue
        out['f'][ident] = {
            'id': ident, 'name': name,
            'desc': (entry.get('desc') or {}).get(lang) or '',
            'min': entry.get('min'), 'max': entry.get('max'), 'start': entry.get('start'),
            'tiers': entry.get('tiers') or {},
            'modifier': entry.get('modifier') or {},
            'sources': (entry.get('sources') or {}).get(lang) or [],
        }
    for ident, entry in landmarken.items():
        name = (entry.get('name') or {}).get(lang) or (entry.get('name') or {}).get('en') or ''
        if not name:
            continue
        out['l'][ident] = {
            'id': ident, 'name': name, 'targets': entry.get('targets') or [],
            'map': entry.get('map'), 'lat': entry.get('lat'), 'lon': entry.get('lon'),
            'area': entry.get('area'), 'region': entry.get('region'),
            'ort': (entry.get('ort') or {}).get(lang),
            'kette': [
                {'id': part.get('id'), 'tier': part.get('tier'),
                 'name': (part.get('name') or {}).get(lang) or '',
                  'map': part.get('map'), 'maptier': part.get('maptier')}
                for part in entry.get('kette') or []
            ],
            'bild': entry.get('bild'), 'pin_x': entry.get('pin_x'),
            'pin_y': entry.get('pin_y'),
            'quests': len(entry.get('targets') or []),
            'placements': [dict(platz) for platz in entry.get('placements') or []],
        }

    return out


ITEM_SETS: dict | None = None
ITEM_DETAILS: dict | None = None
ITEM_LABELS: dict | None = None
ITEM_TYPEN: dict | None = None
ITEM_BONI: dict | None = None
ITEM_SKALIERUNG: dict | None = None
ITEM_WERTE: dict | None = None


KATALOG = Path(os.environ.get('LLB_CATALOGUE', Path.home() / '.cache/llb-catalogue'))
BONI_DATEI = KATALOG / 'item-stats.json'
RECIPE_SOURCE_DATEI = Path('/Users/adrian/Developer/Lotro/lotro-data'
                           '/recipe-sources-2026-11-06/recipe-sources.json')
# Der vollständige Gegenstands-Export: Symbol, Art und ein sauberer Name.
VOLL_DATEI = KATALOG / 'items.json'
ITEM_FULL: dict = {}
DAMAGE_TYPES: dict = {}


def damage_types(path=None):
    """Client damage types with the names of the neutral class enums."""
    path = Path(path) if path else (Path.home() / 'Developer' / 'Lotro' / 'lotro-data'
                                    / 'class-enums.json')
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding='utf-8'))
    result = {}
    for lang in SPRACHEN:
        result[lang] = {entry['key']: (entry.get('names') or {}).get(lang)
                        for entry in data.get('damage_type') or []
                        if entry.get('key') and (entry.get('names') or {}).get(lang)}
    return result


def load_item_context(builder, model, lang):
    """Details, set tables, labels and resource places for the item pages."""
    global ITEM_SETS, ITEM_DETAILS, ITEM_LABELS, ITEM_TYPEN, ITEM_BONI
    global ITEM_FULL, DAMAGE_TYPES, ITEM_SKALIERUNG, ITEM_WERTE
    from php_viewmodel import ItemContext
    from item_source_edges import item_source_edges
    if ITEM_DETAILS is None:
        ITEM_DETAILS = json.loads((DATEN / 'gegenstand-details.json').read_text(encoding='utf-8')).get('items') or {}
        # Die Ausrüstungsdatei trägt den Namen nur für einen Teil der
        # Gegenstände und mit Export-Markup; der volle Export ist die Quelle.
        ITEM_FULL = (json.loads(VOLL_DATEI.read_text(encoding='utf-8')).get('items') or {}
                     if VOLL_DATEI.is_file() else {})
        DAMAGE_TYPES = damage_types()
        for ident, eintrag in ITEM_DETAILS.items():
            namen = eintrag.get('name')
            if not isinstance(namen, dict):
                namen = eintrag['name'] = {}
            quelle = (ITEM_FULL.get(str(ident).upper()) or {}).get('name') or {}
            for sprache in SPRACHEN:
                sauber = sauberer_name(quelle.get(sprache), sprache)
                if sauber:
                    namen[sprache] = sauber
                elif namen.get(sprache):
                    namen[sprache] = sauberer_name(namen[sprache], sprache)
        ITEM_SETS = json.loads((DATEN / 'gegenstand-sets.json').read_text(encoding='utf-8')).get('sets') or {}
        ITEM_LABELS = json.loads((DATEN / 'gegenstand-stat-labels.json').read_text(encoding='utf-8'))
        ITEM_TYPEN = json.loads((DATEN / 'gegenstand-typen.json').read_text(encoding='utf-8'))
        ITEM_BONI = json.loads(BONI_DATEI.read_text(encoding='utf-8')) if BONI_DATEI.is_file() else {}
        # Der Vergleich auf der Gegenstandsseite braucht die Skalierungskurve
        # (Charakterstufe → Gegenstandsstufe) und die Wertekurven der Stücke.
        skalierung_datei = DATEN / 'skalierung-index.json'
        ITEM_SKALIERUNG = (json.loads(skalierung_datei.read_text(encoding='utf-8'))
                           if skalierung_datei.is_file() else {})
        if not skalierung_datei.is_file():
            print('Hinweis: daten/skalierung-index.json fehlt '
                  '(python3 build_gegenstandssuche.py) – skalierbare Stücke gehen '
                  'ohne Stufenvergleich in die Seitenmodelle.', file=sys.stderr)
        werte_datei = DATEN / 'gegenstand-werte.json'
        ITEM_WERTE = (json.loads(werte_datei.read_text(encoding='utf-8'))
                      if werte_datei.is_file() else {})
        if not werte_datei.is_file():
            print('Hinweis: daten/gegenstand-werte.json fehlt '
                  '(python3 tools/build_ratwerte.py) – Gegenstandsvergleich ohne '
                  'Werte und Kurven.', file=sys.stderr)
    vorkommen_datei = WEB / ('vorkommen-%s.js' % lang)
    vorkommen = (read_assignment(vorkommen_datei, 'MQL_VORKOMMEN')
                 if vorkommen_datei.is_file() else {'k': [], 'g': [], 'm': []})
    referenz = read_assignment(WEB / 'referenz.js', 'MQL_REFERENZ')
    boni = ITEM_BONI.get('items') or {}
    boni_labels = (ITEM_BONI.get('labels') or {}).get(lang) or {}
    catalog_sources = item_source_edges(
        Path(os.environ.get('LLB_CATALOGUE', Path.home() / '.cache/llb-catalogue')),
        lang, set(builder.items), set((VENDOR_SOURCE or {}).get('vendors') or {}),
        set(builder.recipes), set(builder.quests), set(builder.deeds),
        set((json.loads((DATEN / 'beute-truhen.json').read_text(encoding='utf-8'))
         .get('truhen') or {})) if (DATEN / 'beute-truhen.json').is_file() else set())
    variant_path = (Path(os.environ.get('LLB_CATALOGUE',
                                        Path.home() / '.cache/llb-catalogue'))
                    / ('item-variants-%s.json' % lang))
    if not variant_path.is_file():
        raise FileNotFoundError(
            '%s fehlt; Katalog mit python3 -m llb.catalogue.items neu bauen'
            % variant_path)
    variant_groups = json.loads(variant_path.read_text(encoding='utf-8')).get('groups') or {}
    hobbys = {}
    hobbys_datei = DATEN / 'hobbys.json'
    if hobbys_datei.is_file():
        hobbys = json.loads(hobbys_datei.read_text(encoding='utf-8'))
    return ItemContext(builder, ITEM_DETAILS, ITEM_SETS, ITEM_LABELS, ITEM_TYPEN,
                       vorkommen, boni, boni_labels, referenz, ITEM_FULL, DAMAGE_TYPES.get(lang, {}),
                       vendor_ids=set((VENDOR_SOURCE or {}).get('vendors') or {}),
                       tausch=TAUSCHWAREN_SOURCE,
                       barter=TAUSCHWAREN_SOURCE,
                         vendor_names={vid: (v.get('name') or {})
                                      for vid, v in ((VENDOR_SOURCE or {}).get('vendors') or {}).items()},
                         skalierung=ITEM_SKALIERUNG, werte_tabelle=ITEM_WERTE,
                         catalog_sources=catalog_sources,
                         variant_groups=variant_groups, hobbys=hobbys)




def item_index(ctx, items: dict, pages: dict, filters: dict) -> dict:
    """The public item inventory, in name order, with only the list fields."""
    from build_gegenstandssuche import KATEGORIE_ALIAS
    from php_viewmodel import PAGE_SIZE, QUALITY_NUMBER

    compact = {row[0]: row for row in filters['e']}
    types = dict(zip(filters['katKey'], filters['kat']))
    qualities = {number: ctx.typen.get('quality', {}).get(ctx.builder.lang, {}).get(key)
                 for key, number in QUALITY_NUMBER.items()}
    rows = []
    for ident, page in pages.items():
        item = items[ident]
        details = ctx.details.get(ident) or {}
        raw = ctx.full.get(ident) or {}
        row = compact.get(ident)
        category = (raw.get('c') or item.get('kat') or details.get('category') or '').upper()
        if category:
            category = filters['katKey'][row[3]] if row else KATEGORIE_ALIAS.get(category, category)
        minimum, _, quality = ctx.item_facts(ident, item, details)
        minimum = int(minimum or item.get('ml') or (row[14] if row else 0) or 0)
        rarity = QUALITY_NUMBER.get(quality) or (row[4] if row else 0)
        rows.append([ident, page['name'], types.get(category) or '',
                     qualities.get(rarity) or '', max(0, minimum)])
    rows.sort(key=lambda row: (schluessel(row[1]), row[0]))
    return {'pageSize': PAGE_SIZE, 'items': rows}


def write_item_browse(folder: Path, index: dict) -> None:
    """Store a byte offset per page so a request only reads its own 200 rows."""
    offsets = []
    size = index['pageSize']
    with (folder / 'items-pages.jsonl').open('wb') as stream:
        for offset in range(0, len(index['items']), size):
            offsets.append(stream.tell())
            rows = index['items'][offset:offset + size]
            stream.write(json.dumps(rows, ensure_ascii=False, separators=(',', ':')).encode('utf-8') + b'\n')
    (folder / 'items-index.json').write_text(
        json.dumps({'offsets': offsets}, separators=(',', ':')), encoding='utf-8')


def write_mcp_classes(folder: Path, lang: str, data: dict, set_pages: dict | None = None) -> int:
    """Which character class each quest, deed and item belongs to.

    The catalogue stores it in three places: a quest carries only the translated
    label in its theme path, a deed its class in the class catalogue, an item its
    requirement. The MCP filter needs one stable key per entry plus the names in
    all languages, so "Hunter", "Jäger" and "Chasseur" all answer.
    """
    klassen = read_assignment(WEB / ('klassen-%s.js' % lang), 'MQL_KLASSEN')
    classes = klassen.get('classes') or {}
    names = {key: [str(name) for name in (entry.get('names') or {}).values() if name]
             for key, entry in classes.items()}
    lookup = {}
    for key, entry in classes.items():
        for name in (entry.get('names') or {}).values():
            if name:
                lookup[str(name)] = key
    mapping = {}
    for ident, row in data['q'].items():
        theme = row.get('tp') or []
        if len(theme) > 1 and isinstance(theme[0], list) and theme[0] \
                and theme[0][0] == 'theme:class' and isinstance(theme[1], list) and len(theme[1]) > 1:
            key = lookup.get(str(theme[1][1] or ''))
            if key:
                mapping[str(ident)] = key
    try:
        katalog = read_assignment(WEB / ('klassen-katalog-%s.js' % lang), 'MQL_KLASSEN_KATALOG')
    except SystemExit:
        katalog = {}
    for row in katalog.get('deeds') or []:
        if len(row) > 3 and row[3]:
            mapping[str(row[0])] = str(row[3])
    for ident, row in data['i'].items():
        if row.get('rk'):
            mapping[str(ident)] = str(row['rk'])
    for ident, page in (set_pages or {}).items():
        classes = set()
        for member in page.get('members') or []:
            klass = (member.get('eignung') or {}).get('klasse')
            if klass:
                classes.add(str(klass))
        if len(classes) == 1:
            mapping[str(ident)] = next(iter(classes))
    (folder / 'mcp-class.json').write_text(
        json.dumps({'classes': mapping, 'names': names}, ensure_ascii=False,
                   separators=(',', ':')), encoding='utf-8')
    return len(mapping)


def write_mcp_class_profile(folder: Path, lang: str, mapping: dict, data: dict) -> int:
    """Races, proficiencies and counts per class, plus the class search rows.

    A client without a browser cannot read the class page, so the profile data
    of `klassen-<lang>.js` becomes an MCP entry: races, armour and weapon types
    with their unlock level, and how many quests, deeds and items the catalogue
    holds for the class.
    """
    klassen = read_assignment(WEB / ('klassen-%s.js' % lang), 'MQL_KLASSEN')
    enums = klassen.get('enums') or {}
    armour_names = (enums.get('ArmourType') or {}).get(lang) or {}
    weapon_names = (enums.get('WeaponType') or {}).get(lang) or {}
    race_names = {(key or ''): ((entry.get('names') or {}).get(lang)
                                or (entry.get('names') or {}).get('en') or key)
                  for key, entry in (klassen.get('races') or {}).items()}
    counts = {}
    for ident, key in mapping.items():
        bucket = counts.setdefault(str(key), [0, 0, 0])
        if ident in data['q']:
            bucket[0] += 1
        elif ident in data['d']:
            bucket[1] += 1
        elif ident in data['i']:
            bucket[2] += 1
    profiles = {}
    rows = []
    for key, entry in (klassen.get('classes') or {}).items():
        names = entry.get('names') or {}
        name = names.get(lang) or names.get('en') or key
        quests, deeds, items = counts.get(key, [0, 0, 0])
        races = [race_names.get(race, race) for race in entry.get('races') or []]
        profiles[key] = {
            'name': name,
            'races': races,
            'armour': [[armour_names.get(part.get('type'), part.get('type')), part.get('level')]
                       for part in entry.get('armour') or []],
            'weapons': [[weapon_names.get(part.get('type'), part.get('type')), part.get('level')]
                        for part in entry.get('weapons') or []],
            'quests': quests, 'deeds': deeds, 'items': items,
        }
        rows.append([key, name, ' · '.join(races), None, None, ''])
    (folder / 'mcp-class-profile.json').write_text(
        json.dumps({'classes': profiles}, ensure_ascii=False,
                   separators=(',', ':')), encoding='utf-8')
    (folder / 'mcp-classes.json').write_text(
        json.dumps({'rows': rows}, ensure_ascii=False,
                   separators=(',', ':')), encoding='utf-8')
    return len(profiles)


def write_mcp_item_categories(folder: Path, lang: str) -> int:
    """Item category and type per item, for the MCP filter.

    The item search already resolves the client's category (armour, weapon,
    legendary weapon …) and its type (bow, sword, helmet …). The MCP needs the
    same keys per item plus the labels of this language, so "legendäre Waffen"
    or "legendäre Bögen" can be a filter instead of a name guess.
    """
    path = WEB / ('gegenstaende-%s.js' % lang)
    if not path.is_file():
        return 0
    data = read_assignment(path, 'MQL_GEGENSTAENDE')
    categories = data.get('katKey') or []
    types = data.get('artKey') or []
    slots = data.get('platzKey') or []
    items = {}
    for row in data.get('e') or []:
        if not isinstance(row, list) or len(row) < 7 or not row[0]:
            continue
        category = categories[row[3]] if 0 <= row[3] < len(categories) else ''
        kind = types[row[6]] if 0 <= row[6] < len(types) else ''
        slot = slots[row[5]] if 0 <= row[5] < len(slots) else ''
        items[str(row[0])] = [category, kind, slot]
    (folder / 'mcp-item-categories.json').write_text(
        json.dumps({'items': items,
                    'names': dict(zip(categories, data.get('kat') or [])),
                    'type_names': dict(zip(types, data.get('art') or [])),
                    'slot_names': dict(zip(slots, data.get('platz') or []))},
                   ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    return len(items)


def write_mcp_recipes(folder: Path, lang: str, recipes: dict) -> int:
    """Profession and crafting tier per recipe, for the MCP filter.

    The recipe row carries the profession key (WOODWORKER), the tier number and
    its label; both keys are language-independent, the labels are not.
    """
    rows = {}
    professions = {}
    tiers = {}
    for ident, row in recipes.items():
        if not isinstance(row, list) or len(row) < 12:
            continue
        key = str(row[9] or '')
        tier = row[11] if isinstance(row[11], int) else 0
        label = str(row[4] or '')
        rows[str(ident)] = [key, tier, label]
        if key:
            professions[key] = str(row[3] or key)
        tiers[str(tier)] = label
    (folder / 'mcp-recipes.json').write_text(
        json.dumps({'recipes': rows, 'professions': professions, 'tiers': tiers},
                   ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    return len(rows)


def write_daten_stand(target: Path) -> None:
    """The date of the newest client export, from the catalogue manifest."""
    quelle = KATALOG / 'manifest.json'
    datum = ''
    eingaben = {}
    if quelle.is_file():
        try:
            manifest = json.loads(quelle.read_text(encoding='utf-8'))
        except json.JSONDecodeError:
            manifest = {}
        datum = str(manifest.get('data_date') or '')
        eingaben = manifest.get('data_inputs') or {}
    if datum:
        (target / 'daten-stand.json').write_text(
            json.dumps({'date': datum, 'inputs': eingaben}, ensure_ascii=False),
            encoding='utf-8')
        print('Datenstand: %s (%s)' % (datum, ', '.join(sorted(eingaben.values()))))
    else:
        print('Hinweis: kein Datenstand im Katalogmanifest (daten-stand.json bleibt weg)')


def write_mcp_travel(folder: Path, lang: str) -> int:
    """Stable-master network for the MCP travel planner.

    The website plans in the browser from `daten/reise-<lang>.json`; the MCP
    gets the same nodes, legs and guide skills in a compact shape so a client
    can answer "how do I get from A to B?" without a browser.
    """
    path = DATEN / ('reise-%s.json' % lang)
    if not path.is_file():
        return 0
    data = json.loads(path.read_text(encoding='utf-8'))
    nodes = []
    for node in data.get('knoten') or []:
        nodes.append([str(node.get('id')), node.get('n') or '',
                      node.get('gebiet') or '', node.get('lat'), node.get('lon'),
                      bool(node.get('netz')), bool(node.get('wasser'))])
    edges = []
    for edge in data.get('strecken') or []:
        edges.append([str(edge.get('von')), str(edge.get('nach')), edge.get('n') or '',
                      int(edge.get('kosten') or 0), bool(edge.get('schnell')),
                      edge.get('stufe'), edge.get('quest'), edge.get('ruf'),
                      edge.get('art') or ''])
    skills = []
    for skill in data.get('skills') or []:
        skills.append([str(skill.get('id')), skill.get('n') or '',
                       skill.get('art') or '', skill.get('ziel') or ''])
    (folder / 'mcp-travel.json').write_text(
        json.dumps({'nodes': nodes, 'edges': edges, 'skills': skills},
                   ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    return len(nodes)


def write_mcp_sets(folder: Path, lang: str, set_pages: dict) -> int:
    """Class and lowest required level per set, for the MCP filters."""
    rows = {}
    for ident, page in set_pages.items():
        levels = []
        classes = set()
        for member in page.get('members') or []:
            suitability = member.get('eignung') or {}
            if isinstance(suitability.get('min'), int):
                levels.append(int(suitability['min']))
            if suitability.get('klasse'):
                classes.add(str(suitability['klasse']))
        if not levels:
            continue
        rows[str(ident)] = [next(iter(classes)) if len(classes) == 1 else '', min(levels)]
    (folder / 'mcp-sets.json').write_text(
        json.dumps({'sets': rows}, ensure_ascii=False, separators=(',', ':')),
        encoding='utf-8')
    return len(rows)


def write_mcp_instances(folder: Path, lang: str) -> int:
    """Players, duration and top level per instance, from the finder index."""
    path = folder / 'instances-index.json'
    if not path.is_file():
        return 0
    data = json.loads(path.read_text(encoding='utf-8'))
    rows = {}
    for row in data.get('instances') or []:
        ident = str(row.get('id') or '')
        if not ident:
            continue
        rows[ident] = [int(row.get('players') or 0),
                       int(row.get('duration') or 0),
                       int(row.get('level_max') or row.get('level') or 0)]
    (folder / 'mcp-instances.json').write_text(
        json.dumps({'instances': rows}, ensure_ascii=False, separators=(',', ':')),
        encoding='utf-8')
    return len(rows)


def write_mcp_areas(folder: Path, lang: str) -> int:
    """Level band per area, from the adventure catalogue."""
    path = WEB / ('abenteuer-%s.js' % lang)
    if not path.is_file():
        return 0
    data = read_assignment(path, 'MQL_ABENTEUER_KATALOG')
    rows = {}
    for area in data.get('areas') or []:
        ident = str(area.get('id') or '')
        low = area.get('level_min')
        high = area.get('level_max')
        if ident and isinstance(low, int) and isinstance(high, int):
            rows[ident] = [low, high]
    (folder / 'mcp-areas.json').write_text(
        json.dumps({'areas': rows}, ensure_ascii=False, separators=(',', ':')),
        encoding='utf-8')
    return len(rows)


def write_mcp_class_guide(folder: Path, lang: str) -> int:
    """Class text and specializations from the client's own strings.

    `tools/build_klassen_guides.py` writes `daten/klassen-guide-<lang>.json`
    from the Companion lore; the MCP gets the description, the three
    specializations and their trait names.
    """
    path = DATEN / ('klassen-guide-%s.json' % lang)
    if not path.is_file():
        return 0
    classes = json.loads(path.read_text(encoding='utf-8')).get('classes') or {}
    rows = {}
    for key, entry in classes.items():
        rows[key] = {
            'description': entry.get('description') or [],
            'specs': [{'name': spec.get('name') or '',
                       'description': spec.get('description') or '',
                       'traits': [trait.get('name') or '' for trait in spec.get('traits') or []]}
                      for spec in entry.get('specs') or []],
        }
    (folder / 'mcp-class-guide.json').write_text(
        json.dumps({'classes': rows}, ensure_ascii=False, separators=(',', ':')),
        encoding='utf-8')
    return len(rows)


def write_mcp_professions(folder: Path, lang: str) -> int:
    """Profession text, tiers and counts for the MCP entry and its search."""
    path = DATEN / ('berufe-guide-%s.json' % lang)
    if not path.is_file():
        return 0
    professions = (json.loads(path.read_text(encoding='utf-8')).get('professions') or {})
    (folder / 'mcp-professions.json').write_text(
        json.dumps({'professions': professions}, ensure_ascii=False,
                   separators=(',', ':')), encoding='utf-8')
    rows = [[key, entry.get('name') or key, '', None, None, '', '']
            for key, entry in sorted(professions.items(),
                                     key=lambda pair: schluessel(pair[1].get('name') or pair[0]))]
    (folder / 'mcp-profession-index.json').write_text(
        json.dumps({'rows': rows}, ensure_ascii=False, separators=(',', ':')),
        encoding='utf-8')
    return len(rows)


def zutaten_ohne_herkunft(recipes: dict, item_pages: dict) -> list:
    """Ingredient ids whose item page answers neither "Vorkommen" nor "Woher".

    The recipe pages and the crafting page hang a "Show sources" toggle
    on every ingredient. Where the item knows no source and no gathering spot,
    the toggle would open empty; these ids leave it away instead.
    """
    ids = set()
    for row in recipes.values():
        for part in row[6] or []:
            if len(part) > 3 and part[3]:
                ids.add(str(part[3]))
        for part in row[7] or []:
            if len(part) > 4 and part[4]:
                ids.add(str(part[4]))
    leer = []
    for ident in ids:
        page = item_pages.get(ident)
        if page is None:
            continue
        if page.get('resources') or page.get('sources') or page.get('crafted_by') \
                or page.get('vendor'):
            continue
        leer.append(ident)
    return sorted(leer)

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--ziel', type=Path, default=HIER / 'phpdata')
    parser.add_argument('--sprache', choices=(*SPRACHEN, 'alle'), default='alle')
    parser.add_argument('--still', action='store_true', help='keine Fortschrittszeilen')
    parser.add_argument('--sitemap-neu', metavar='YYYY-MM-DD',
                        help='manuell alle sitemap lastmod dates auf dieses Datum setzen')
    parser.add_argument('--sitemap-state', type=Path,
                        help='Pfad für den persistenten Sitemap-Hashstand')
    options = parser.parse_args()
    if options.sitemap_neu:
        try:
            if datetime.strptime(options.sitemap_neu, '%Y-%m-%d').strftime('%Y-%m-%d') \
                    != options.sitemap_neu:
                raise ValueError
        except ValueError:
            parser.error('--sitemap-neu muss ein gültiges Datum im Format YYYY-MM-DD sein')
    languages = SPRACHEN if options.sprache == 'alle' else (options.sprache,)
    target = options.ziel
    target.mkdir(parents=True, exist_ok=True)
    sitemap_hashes: dict[str, str] = {}
    if not (DATEN / 'sets.json').is_file():
        raise SystemExit('MISSING: daten/sets.json (run python3 build_sets.py first)')
    set_source = json.loads((DATEN / 'sets.json').read_text(encoding='utf-8'))
    fraktion_source = json.loads((DATEN / 'fraktionen.json').read_text(encoding='utf-8'))['fraktionen']
    landmark_source = json.loads((DATEN / 'landmarken.json').read_text(encoding='utf-8'))['landmarken']
    instanz_source = json.loads((DATEN / 'instanzen.json').read_text(encoding='utf-8'))['instanzen']
    if not (DATEN / 'reittiere.json').is_file():
        raise SystemExit('MISSING: daten/reittiere.json (run python3 tools/build_reittiere.py first)')
    reittier_source = json.loads((DATEN / 'reittiere.json').read_text(encoding='utf-8'))['reittiere']
    from instanzgegner import instanzdaten
    from instanzkarten import instanzkarten
    from build_gegenstandssuche import roh_export
    instance_loot = lade_beute()
    chest_ids = truhen_ids(instance_loot)
    chest_items = beute_ergaenzen({}, roh_export(), chest_ids) if chest_ids else {}
    instance_maps = instanzkarten(instance_loot.get('instanzen') or {})
    instance_data = instanzdaten(instanz_source, DATEN / 'instanzen-roh.jsonl')
    # Chest data for set pages and instance loot; optional, like the loot audit.
    from truhen_index import Truhen
    truhen = Truhen() if (DATEN / 'beute-truhen.json').is_file() else None
    from set_viewmodel import set_pages, link_items
    from mount_viewmodel import mount_index, mount_view

    global GIVER_SOURCE, QUEST_GIVERS, VENDOR_SOURCE, RECIPE_SOURCE, TAUSCHWAREN_SOURCE
    if not (DATEN / 'auftraggeber.json').is_file():
        raise SystemExit('MISSING: daten/auftraggeber.json (run python3 build_auftraggeber.py first)')
    GIVER_SOURCE = json.loads((DATEN / 'auftraggeber.json').read_text(encoding='utf-8'))
    from giver_viewmodel import (giver_index, giver_pages, giver_quest_map, giver_url,
                                 quest_givers)
    QUEST_GIVERS = quest_givers(GIVER_SOURCE)
    if not (DATEN / 'haendler.json').is_file():
        raise SystemExit('MISSING: daten/haendler.json (run python3 build_haendler.py first)')
    VENDOR_SOURCE = json.loads((DATEN / 'haendler.json').read_text(encoding='utf-8'))
    # Tauschpreise und Tauschlisten (tools/build_tauschwaren.py); fehlt die
    # Datei, bleibt die Gegenstandsseite beim Händler ohne Preis.
    TAUSCHWAREN_SOURCE = (json.loads((DATEN / 'tauschwaren.json').read_text(encoding='utf-8'))
                          if (DATEN / 'tauschwaren.json').is_file() else {'profiles': {}, 'costs': {}})
    RECIPE_SOURCE = (json.loads(RECIPE_SOURCE_DATEI.read_text(encoding='utf-8'))
                     if RECIPE_SOURCE_DATEI.is_file() else {'sources': {}})
    region_ids = {
        int(row['region']): int(row['idx'])
        for row in json.loads((DATEN / 'karten.json').read_text(encoding='utf-8'))
        if row.get('tier') == 1 and row.get('region') is not None
    }
    from vendor_viewmodel import vendor_index, vendor_pages, vendor_url
    from barter_viewmodel import barter_index, barter_pages, ware_pages
    from vorkommen_viewmodel import baue as vorkommen_baue

    manifest_path = target / 'manifest.json'
    manifest = {'schema': SCHEMA, 'languages': {}, 'kinds': list(ARTEN)}
    if manifest_path.is_file():
        try:
            old = json.loads(manifest_path.read_text(encoding='utf-8'))
            if old.get('schema') == SCHEMA:
                manifest = old
        except json.JSONDecodeError:
            pass

    # How old the game data is. The catalogue records the newest client export
    # it was built from; the start page and the footer show that date. No date
    # here means no date on the page — never an invented one.
    write_daten_stand(target)

    # Overview pages of all languages are collected first: their shards are
    # keyed by path, so writing per language would overwrite earlier shards.
    listen: dict = {}
    detail_routes: dict = {}
    for lang in languages:
        model = load_language(lang, chest_items)
        data = language_data(model, lang, fraktion_source, landmark_source, reittier_source)
        maps = {str(m['idx']): m for m in model['maps']}
        write_progress_dashboard_index(lang, model['quests'], model['deeds'],
                                       model['recipes'], maps)
        write_progress_recommendations(lang, model['deeds'], model['recipes'])
        folder = target / lang
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'maps.json').write_text(
            json.dumps({'maps': maps}, ensure_ascii=False, separators=(',', ':')),
            encoding='utf-8')
        (folder / 'deed-redirects.json').write_text(
            json.dumps({'redirects': model.get('replaced') or {}},
                       ensure_ascii=False, separators=(',', ':')),
            encoding='utf-8')
        counts = {}
        for kind in ARTEN:
            if kind in ('area', 'region'):
                continue
            counts[kind] = len(data[kind])
            write_shards(target, lang, kind, data[kind])
        # Areas and regions share the map table; keep them sharded as well so
        # the router stays uniform.
        for kind in ('area', 'region'):
            counts[kind] = len(data[kind])
            write_shards(target, lang, kind, data[kind])

        # Render-ready pages, built from the same records and the same rules as
        # the static generator (tools/php_viewmodel.py).
        sys.path.insert(0, str(HIER / 'tools'))
        from php_viewmodel import (ItemContext, ViewBuilder, app_url, area_view, coords,
                                   deed_index, deed_view, faction_view, honor_view, item_view,
                                   landmark_view, list_pages, members_index, profession_view,
                                   quest_view, recipe_view, vendor_source_places)
        builder = ViewBuilder(lang, model, maps)
        builder.landmarks = data['l']
        builder.factions = data['f']
        title_sources = title_grants(lang, data['title'], data['q'], data['d'])
        for ident, entry in data['title'].items():
            record = dict(entry)
            record['q'] = dict(entry.get('q') or {})
            record['q'][lang] = title_sources.get(ident, [])
            data['title'][ident] = record
        virtue_sources = virtue_grants(lang, data['virtue'], data['q'], data['d'])
        for ident, entry in data['virtue'].items():
            record = dict(entry)
            record['q'] = dict(entry.get('q') or {})
            record['q'][lang] = virtue_sources.get(ident, [])
            data['virtue'][ident] = record
        builder.terrain_root = Path.home() / '.cache' / 'llb-terrain' / 'public'
        terrain_manifest = Path.home() / '.cache' / 'llb-terrain' / 'public' / 'manifest.json'
        if terrain_manifest.is_file():
            try:
                builder.terrain_version = str(json.loads(
                    terrain_manifest.read_text(encoding='utf-8')).get('version') or '')
            except json.JSONDecodeError:
                builder.terrain_version = ''
        else:
            builder.terrain_version = ''
        # Every evidenced giver per quest, so the page can name all of them.
        quest_giver_rows = giver_quest_map(GIVER_SOURCE, lang)
        warband = warband_seiten(lang, data)
        quest_pages = {ident: quest_view(builder, quest, quest_giver_rows.get(ident), warband)
                       for ident, quest in data['q'].items()}
        counts['page-q'] = len(quest_pages)
        write_pages(target, lang, 'q', quest_pages, sitemap_hashes)

        index = deed_index(model)
        deed_pages = {ident: deed_view(builder, deed, index, None, warband)
                      for ident, deed in data['d'].items()}
        counts['page-d'] = len(deed_pages)
        write_pages(target, lang, 'd', deed_pages, sitemap_hashes)

        # Reuse the public list schemas for embedded lists; PHP reads only the
        # requested relation IDs from these shards, not a browser-wide index.
        from related_filter_data import task_rows
        from php_viewmodel import OTHER_DEED
        other_deed = set(OTHER_DEED.values())
        quest_rows = task_rows(data['q'], quest_pages, other_deed)
        deed_rows = task_rows(data['d'], deed_pages, other_deed)
        write_shards(target, lang, 'filter-q', quest_rows)
        write_shards(target, lang, 'filter-d', deed_rows)
        # The deeds index is a list page, not a relation: it needs every deed at
        # once so its search and filters cover the whole catalogue. Same rows as
        # the embedded relation lists, sorted by name.
        index_rows = [deed_rows[ident] for ident in sorted(
            deed_rows, key=lambda key: (schluessel(deed_rows[key]['name']), key))]
        (WEB / ('taten-index-%s.js' % lang)).write_text(
            'window.MQL_INDEX_ROWS=' + json.dumps({'kind': 'd', 'rows': index_rows},
                                                  ensure_ascii=False, separators=(',', ':')) + ';\n',
            encoding='utf-8')
        item_filter = read_assignment(WEB / ('gegenstaende-%s.js' % lang), 'MQL_GEGENSTAENDE')
        write_shards(target, lang, 'filter-i', {row[0]: row for row in item_filter['e']})
        (folder / 'filter-items.json').write_text(json.dumps(
            {key: value for key, value in item_filter.items() if key != 'e'},
            ensure_ascii=False, separators=(',', ':')), encoding='utf-8')

        for art in ('title', 'virtue'):
            pages = {ident: honor_view(builder, art, entry)
                     for ident, entry in data[art].items()}
            counts['page-' + art] = len(pages)
            write_pages(target, lang, art, pages, sitemap_hashes)

        mount_pages = {ident: mount_view(lang, entry)
                       for ident, entry in reittier_source.items()}
        counts['page-mount'] = len(mount_pages)
        write_pages(target, lang, 'mount', mount_pages, sitemap_hashes)
        (folder / 'mounts-index.json').write_text(
            json.dumps(mount_index(lang, reittier_source), ensure_ascii=False,
                       separators=(',', ':')), encoding='utf-8')

        hobby_datei = DATEN / 'hobbys.json'
        if hobby_datei.is_file():
            from hobby_viewmodel import hobby_index, hobby_view
            hobby_roh = json.loads(hobby_datei.read_text(encoding='utf-8'))
            hobby_pages = {ident: hobby_view(lang, ident, entry,
                                             hobby_roh.get('item_sources') or {})
                           for ident, entry in (hobby_roh.get('hobbys') or {}).items()}
            counts['page-hobby'] = len(hobby_pages)
            write_pages(target, lang, 'hobby', hobby_pages, sitemap_hashes)
            # The router checks existence through `Data::entity`, which reads
            # the kind's own shard directory.
            write_shards(target, lang, 'hobby', hobby_pages)
            (folder / 'hobby-index.json').write_text(
                json.dumps(hobby_index(lang, hobby_roh.get('hobbys') or {},
                                       hobby_roh.get('item_sources') or {}),
                           ensure_ascii=False, separators=(',', ':')), encoding='utf-8')

        housing_datei = DATEN / 'housing.json'
        if housing_datei.is_file():
            from housing_viewmodel import housing_index
            housing_roh = json.loads(housing_datei.read_text(encoding='utf-8'))
            (folder / 'housing-index.json').write_text(
                json.dumps(housing_index(lang, housing_roh),
                           ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
            counts['housing'] = housing_roh.get('counts', {}).get('houses', 0)

        faction_pages = {ident: faction_view(builder, entry)
                         for ident, entry in data['f'].items()}
        counts['page-f'] = len(faction_pages)
        write_pages(target, lang, 'f', faction_pages, sitemap_hashes)

        landmark_pages = {ident: landmark_view(builder, entry)
                          for ident, entry in data['l'].items()}
        counts['page-l'] = len(landmark_pages)
        write_pages(target, lang, 'l', landmark_pages, sitemap_hashes)
        write_landmark_index(target, lang, data['l'], maps)
        write_landmark_map_shards(lang, data['l'], set(builder.quests), set(builder.deeds))
        write_title_index(target, lang, data['title'], builder.quests, builder.deeds, maps)
        write_kampfgruppen_index(target, lang, data, maps, KATALOG)
        write_faction_index(target, lang, data['f'], builder.quests, builder.deeds, maps)
        write_instance_index(target, lang, instanz_source, maps, instance_data)
        write_boss_index(target, lang, instanz_source, instance_data)
        loot_sources = write_instance_details(
            target, lang, instanz_source, data['q'], maps, data['i'], quest_pages, instance_loot,
            instance_maps, instance_data, sitemap_hashes, truhen=truhen)

        # The vendor pages already resolve every place from the client's
        # landblocks. Item and recipe sources show that same list, so "Wo"
        # reads the same everywhere; built here because the pages need it and
        # written further down with the vendor shards.
        vendor_detail = vendor_pages(
            VENDOR_SOURCE, lang, data['i'], maps, app_url, coords, builder.w, region_ids,
            giver_url=lambda ident, lang=lang: giver_url(lang, ident),
            giver_ids=set(GIVER_SOURCE['givers']))
        vendor_places = vendor_source_places(vendor_detail)
        # A recipe's source list stays compact and shows no picture, so its
        # place rows keep only what the compact "Wo" reads.
        recipe_places = vendor_source_places(vendor_detail, mit_bild=False)
        item_ctx = load_item_context(builder, model, lang)
        item_pages = {ident: item_view(builder, item_ctx, ident, item,
                                       vendor_places=vendor_places)
                       for ident, item in data['i'].items()}
        instance_label = {'de': 'Truhenbeute aus Instanzen',
                          'en': 'Instance chest loot',
                          'fr': 'Butin des coffres d’instances'}[lang]
        for item_id, sources in loot_sources.items():
            page = item_pages.get(item_id)
            if page is None:
                continue
            rows = chest_source_rows(sources.values(), lang, item_id)
            page['where_groups'].append({'label': instance_label, 'filter': None,
                                         'entries': rows, 'instance_chests': True})
            page['has_where_from'] = True
            page['where_from_count'] = page.get('where_from_count', 0) + len(rows)
        # Large item source lists reuse the task finder's complete filter
        # schema, but only receive the tasks that award this item.
        for ident, item in data['i'].items():
            by_kind = {}
            for source in item.get('quellen') or []:
                if len(source) > 1 and source[0] in ('q', 'd'):
                    by_kind.setdefault(source[0], []).append(source[1])
            task_filter = {}
            for kind, ids in by_kind.items():
                source = data['q'] if kind == 'q' else data['d']
                selected = []
                fields = ('i', 'n', 'r', 'z', 'u', 'a', 'g', 'l', 'th', 'f',
                          'dy', 'rp', 'gr', 'ix', 'ls', 'v', 'vo', 'vl', 'vb',
                          'e', 'x', 'mp', 'rw', 'reg', 'zon', 'are', 'gpl', 'geo', 'gek')
                for task_id in dict.fromkeys(ids):
                    if task_id in source:
                        selected.append({key: source[task_id].get(key)
                                         for key in fields if key in source[task_id]})
                if len(selected) > 10:
                    task_filter[kind] = selected
            item_pages[ident]['task_filter'] = task_filter
        link_items(item_pages, set_source, lang)
        counts['page-i'] = len(item_pages)
        write_pages(target, lang, 'i', item_pages, sitemap_hashes)
        # Raw materials name their gathering spots only by sub-area. The chains
        # the page model resolved travel into the MCP item index, so "Totholz
        # Gorgoroth" and area=Gorgoroth find the item as well.
        item_areas = {}
        for ident, page in item_pages.items():
            chains = []
            for group in page.get('where_groups') or []:
                for entry in group.get('entries') or []:
                    for place in entry.get('places') or []:
                        chain = place.get('chain') if isinstance(place, dict) else ''
                        if chain and chain not in chains:
                            chains.append(chain)
            if chains:
                item_areas[ident] = ' · '.join(chains)
        (folder / 'mcp-item-areas.json').write_text(
            json.dumps({'areas': item_areas}, ensure_ascii=False,
                       separators=(',', ':')), encoding='utf-8')
        items_index = item_index(item_ctx, data['i'], item_pages, item_filter)
        write_item_browse(folder, items_index)
        rewards = read_assignment(WEB / ('belohnungen-%s.js' % lang), 'MQL_BELOHNUNGEN')
        # Landing-page figures, each taken from the page the figure links to:
        # the finder payload for the items, the page models for the rest. The
        # start page reads them, so a rebuild never leaves old numbers there.
        funder = read_assignment(WEB / ('gegenstaende-%s.js' % lang), 'MQL_GEGENSTAENDE')
        reise_datei = DATEN / ('reise-%s.json' % lang)
        stationen = 0
        if reise_datei.is_file():
            reise = json.loads(reise_datei.read_text(encoding='utf-8')) or {}
            stationen = len(reise.get('knoten') or [])
        (folder / 'browser-counts.json').write_text(
            json.dumps({
                'finden': len(data['q']),
                'finden-taten': len(data['d']),
                'belohnungen': len(rewards['g']),
                'aufgaben': len(data['q']),
                'taten': len(data['d']),
                'gegenstaende': len(funder.get('e') or []),
                'rezepte': len(data['recipe']),
                'titel': len(data['title']),
                'tugenden': len(data['virtue']),
                'stationen': stationen,
            }, ensure_ascii=False),
            encoding='utf-8')

        # Recipe pages link their ingredients; the toggle "Show sources"
        # only makes sense where the item page answers something. Item pages
        # come first for that reason, and the ids without an answer travel to
        # the crafting page as well (it builds the same toggle in the browser).
        ohne_herkunft = zutaten_ohne_herkunft(data['recipe'], item_pages)
        (folder / 'zutaten-ohne.json').write_text(
            json.dumps({'ids': ohne_herkunft}, ensure_ascii=False,
                       separators=(',', ':')), encoding='utf-8')
        vendor_names = {vid: (v.get('name') or {})
                        for vid, v in (VENDOR_SOURCE or {}).get('vendors', {}).items()}
        vendor_ids = set(vendor_names)
        recipe_sources = (RECIPE_SOURCE or {}).get('sources') or {}
        recipe_pages = {ident: recipe_view(builder, row, set(ohne_herkunft),
                                           recipe_sources.get(ident, []),
                                           vendor_names, vendor_ids, recipe_places)
                        for ident, row in data['recipe'].items()}
        counts['page-recipe'] = len(recipe_pages)
        write_pages(target, lang, 'recipe', recipe_pages, sitemap_hashes)

        sets = set_pages(set_source, lang, item_pages, builder.items, truhen)
        data['set'] = {sid: {'id': sid, 'name': row['name']} for sid, row in sets.items()}
        write_shards(target, lang, 'set', data['set'])
        write_pages(target, lang, 'set', sets, sitemap_hashes)
        counts['set'] = counts['page-set'] = len(sets)
        shutil.copy2(DATEN / ('sets-suche-%s.json' % lang), folder / 'sets-index.json')

        # Quest givers: one filter index plus render-ready detail pages. The
        # index is written here because only this step knows the localized map
        # names and the quest records of the same language.
        givers = giver_index(GIVER_SOURCE, lang, data['q'], maps)
        (folder / 'givers-index.json').write_text(
            json.dumps(givers, ensure_ascii=False, separators=(',', ':')),
            encoding='utf-8')
        data['giver'] = {row['id']: {'id': row['id'], 'name': row['name']}
                         for row in givers['givers']}
        write_shards(target, lang, 'giver', data['giver'])
        # The same NPC's vendor page, joined by the game ID. An ID without a
        # vendor page keeps the giver page without the partner link.
        vendor_ids = set(VENDOR_SOURCE['vendors'])

        def vendor_partner(ident, lang=lang, ids=vendor_ids):
            return vendor_url(lang, ident) if ident in ids else None

        giver_detail = giver_pages(GIVER_SOURCE, lang, data['q'], maps,
                                   app_url, coords, builder.w,
                                   vendor_url=vendor_partner)
        write_pages(target, lang, 'giver', giver_detail, sitemap_hashes)
        counts['giver'] = counts['page-giver'] = len(giver_detail)

        vendors = vendor_index(VENDOR_SOURCE, lang, maps)
        (folder / 'vendors-index.json').write_text(
            json.dumps(vendors, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        data['vendor'] = {row['id']: {'id': row['id'], 'name': row['name']}
                          for row in vendors['vendors']}
        write_shards(target, lang, 'vendor', data['vendor'])
        write_pages(target, lang, 'vendor', vendor_detail, sitemap_hashes)
        counts['vendor'] = counts['page-vendor'] = len(vendor_detail)

        barter_rows = barter_index(TAUSCHWAREN_SOURCE, lang,
                                   (VENDOR_SOURCE or {}).get('vendors') or {}, maps)
        (folder / 'barter-index.json').write_text(
            json.dumps(barter_rows, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        barter_detail = barter_pages(TAUSCHWAREN_SOURCE, lang,
                                     (VENDOR_SOURCE or {}).get('vendors') or {}, maps,
                                     set(builder.items), builder.w)
        write_pages(target, lang, 'barter', barter_detail, sitemap_hashes)
        data['barter'] = {ident: {'id': ident, 'name': row['name']}
                          for ident, row in barter_detail.items()}
        write_shards(target, lang, 'barter', data['barter'])
        counts['barter'] = counts['page-barter'] = len(barter_detail)
        ware_detail = ware_pages(TAUSCHWAREN_SOURCE, lang, set(builder.items), builder.w)
        write_pages(target, lang, 'barterware', ware_detail, sitemap_hashes)
        data['barterware'] = {ident: {'id': ident, 'name': row['name']}
                              for ident, row in ware_detail.items()}
        write_shards(target, lang, 'barterware', data['barterware'])
        counts['barterware'] = counts['page-barterware'] = len(ware_detail)
        vorkommen_datei = WEB / ('vorkommen-%s.js' % lang)
        if vorkommen_datei.is_file():
            vorkommen_source = read_assignment(vorkommen_datei, 'MQL_VORKOMMEN')
            version = ''
            gelaende_manifest = Path.home() / '.cache' / 'llb-terrain' / 'public' / 'manifest.json'
            if gelaende_manifest.is_file():
                try:
                    version = str(json.loads(gelaende_manifest.read_text(encoding='utf-8')).get('version') or '')
                except json.JSONDecodeError:
                    version = ''
            vorkommen_idx, vorkommen_detail = vorkommen_baue(
                vorkommen_source, lang, maps, WEB, version, app_url)
            (folder / 'vorkommen-index.json').write_text(
                json.dumps(vorkommen_idx, ensure_ascii=False, separators=(',', ':')),
                encoding='utf-8')
            write_pages(target, lang, 'vorkommen', vorkommen_detail, sitemap_hashes)
            data['vorkommen'] = {ident: {'id': ident, 'name': row['name']}
                                 for ident, row in vorkommen_detail.items()}
            write_shards(target, lang, 'vorkommen', data['vorkommen'])
            counts['vorkommen'] = counts['page-vorkommen'] = len(vorkommen_detail)

        members = members_index(builder, model)
        for kind in ('area', 'region'):
            pages = {ident: area_view(builder, entry, kind, members)
                     for ident, entry in data[kind].items()}
            counts['page-' + kind] = len(pages)
            write_pages(target, lang, kind, pages, sitemap_hashes)

        by_profession = {}
        for ident, row in data['recipe'].items():
            by_profession.setdefault(row[9], []).append((ident, row))
        berufe_guide = {}
        guide_path = DATEN / ('berufe-guide-%s.json' % lang)
        if guide_path.is_file():
            berufe_guide = json.loads(guide_path.read_text(encoding='utf-8')).get('professions') or {}
        profession_pages = {key: profession_view(builder, key, entry,
                                                 by_profession.get(key, []),
                                                 berufe_guide.get(key))
                            for key, entry in data['p'].items()}
        counts['page-p'] = len(profession_pages)
        write_pages(target, lang, 'p', profession_pages, sitemap_hashes)

        # Small per-kind search index for the read-only MCP endpoint. It reads
        # the shards written above, so endpoint and pages cannot drift.
        from mcp_index import baue as baue_mcp_index
        counts['mcp-class'] = write_mcp_classes(folder, lang, data, sets)
        counts['mcp-item-categories'] = write_mcp_item_categories(folder, lang)
        counts['mcp-recipes'] = write_mcp_recipes(folder, lang, data['recipe'])
        counts['mcp-travel'] = write_mcp_travel(folder, lang)
        counts['mcp-sets'] = write_mcp_sets(folder, lang, sets)
        counts['mcp-instances'] = write_mcp_instances(folder, lang)
        counts['mcp-class-guide'] = write_mcp_class_guide(folder, lang)
        counts['mcp-professions'] = write_mcp_professions(folder, lang)
        counts['mcp-areas'] = write_mcp_areas(folder, lang)
        counts['mcp-class-profile'] = write_mcp_class_profile(
            folder, lang, json.loads((folder / 'mcp-class.json').read_text(encoding='utf-8'))['classes'], data)
        counts['mcp'] = baue_mcp_index(target, lang)

        # Overview pages, addressed by their own path instead of an id.
        lists = {lang + '/' + key: value for key, value in list_pages(builder, model, data).items()}
        counts['page-list'] = len(lists)
        listen.update(lists)
        from sitemap_lastmod import fingerprint
        for page in lists.values():
            sitemap_hashes[page['canonical']] = fingerprint(page)
        from php_viewmodel import route as _route
        detail_routes[lang] = {}
        instance_segment = {'de': 'instanz', 'en': 'instance', 'fr': 'instance'}[lang]
        detail_routes[lang][instance_segment] = [
            '/%s/%s/%s/' % (lang, instance_segment, ident)
            for ident, entry in instanz_source.items()
            if (entry.get('name') or {}).get(lang)]
        for kind in SITEMAP_KINDS:
            ids = (data.get(kind) or {}).keys()
            if kind == 'set':
                from set_viewmodel import SEGMENT
                segment = SEGMENT[lang]
                detail_routes[lang][segment] = ['/%s/%s/' % (lang, segment)] + [
                    '/%s/%s/%s/' % (lang, segment, ident) for ident in sorted(ids)]
            elif kind == 'hobby':
                from hobby_viewmodel import SEGMENT
                segment = SEGMENT[lang]
                quelle = DATEN / 'hobbys.json'
                hobby_ids = sorted((json.loads(quelle.read_text(encoding='utf-8'))
                                    .get('hobbys') or {})) if quelle.is_file() else []
                detail_routes[lang][segment] = ['/%s/%s/' % (lang, segment)] + [
                    '/%s/%s/%s/' % (lang, segment, ident) for ident in hobby_ids]
            elif kind == 'vendor':
                # Its segment lives in the vendor view model; the catalogue
                # words hold the display label ("Bei Händlern erhältlich").
                from vendor_viewmodel import SEGMENT, vendor_url
                segment = SEGMENT[lang]
                detail_routes[lang][segment] = [vendor_url(lang, ident)
                                                for ident in sorted(ids)]
            elif kind == 'barter':
                # The section file is named after the language's own segment;
                # a German word here once published /en/tausch/sitemap.xml.
                from barter_viewmodel import SEGMENT, barter_url
                detail_routes[lang][SEGMENT[lang]] = [barter_url(lang, ident) for ident in sorted(ids)]
            elif kind == 'barterware':
                from barter_viewmodel import WARE_SEGMENT, ware_url
                detail_routes[lang][WARE_SEGMENT[lang]] = [ware_url(lang, ident) for ident in sorted(ids)]
            elif kind == 'giver':
                from giver_viewmodel import SEGMENT
                segment = SEGMENT[lang]
                # The list page is already part of sitemap-seiten.xml. Keep
                # the entity sitemap limited to detail pages so one canonical
                # URL is never published in two sitemap sections.
                detail_routes[lang][segment] = [
                    '/%s/%s/%s/' % (lang, segment, ident) for ident in sorted(ids)]
            else:
                segment = _route(lang, kind).strip('/').split('/')[1]
                detail_routes[lang][segment] = sorted(_route(lang, kind, ident) for ident in ids)
        item_url = app_url(lang, 'gegenstandssuche')
        item_urls = detail_routes[lang][_route(lang, 'i').strip('/').split('/')[1]]
        size = items_index['pageSize']
        for offset in range(0, len(items_index['items']), size):
            url = item_url if offset == 0 else item_url + '?page=' + str(offset // size + 1)
            sitemap_hashes[url] = fingerprint(items_index['items'][offset:offset + size])
            if offset:
                item_urls.append(url)

        manifest['languages'][lang] = counts
        variant_file = (Path(os.environ.get('LLB_CATALOGUE',
                                            Path.home() / '.cache/llb-catalogue'))
                        / ('item-variants-%s.json' % lang))
        manifest.setdefault('inputs', {}).setdefault('item_variants', {})[lang] = {
            'file': variant_file.name,
            'sha256': hashlib.sha256(variant_file.read_bytes()).hexdigest(),
        }
        for kind in ('set', 'giver', 'vendor', 'barter', 'barterware', 'mount'):
            if kind not in manifest['kinds']:
                manifest['kinds'].append(kind)
        if not options.still:
            print('%s: %s' % (lang, ', '.join('%s %d' % (k, v) for k, v in counts.items())),
                  flush=True)

    # Sitemaps come from the same page list the router serves, so they cannot
    # drift from the catalogue. 45.000 URLs per file, as the static build.
    if listen:
        write_list_shards(target, listen)

        sections: dict = defaultdict(list)
        for key, page in listen.items():
            lang, segment = page['canonical'].strip('/').split('/')[:2]
            sections['/%s/%s/sitemap.xml' % (lang, segment)].append(page['canonical'])
        for lang, kinds in detail_routes.items():
            for segment, paths in kinds.items():
                sections['/%s/%s/sitemap.xml' % (lang, segment)].extend(paths)

        split: dict = {}
        for name, urls in sections.items():
            if len(urls) <= 45000:
                split[name] = sorted(set(urls))
                continue
            unique = sorted(set(urls))
            for number, start in enumerate(range(0, len(unique), 45000), 1):
                split[name.replace('.xml', '-%d.xml' % number)] = unique[start:start + 45000]
        from php_viewmodel import APP_SEGMENTS
        from feature import ki_seiten
        versteckt = set() if ki_seiten() else {'chat'}
        application_pages = sorted({
            '/' + lang + '/' + (segment + '/' if segment else '')
            for lang, pages in APP_SEGMENTS.items()
            for page, segment in pages.items()
            if page != 'suche' and page not in versteckt
        })
        split['/sitemap-seiten.xml'] = application_pages
        from sitemap_lastmod import apply_lastmod, load_state, save_state
        previous_path = target / 'sitemaps.json'
        previous = json.loads(previous_path.read_text(encoding='utf-8')) \
            if previous_path.is_file() else {}
        state_path = options.sitemap_state or (
            Path.home() / '.cache' / 'llb-php' / 'sitemap-state.json.gz')
        state = load_state(state_path)
        anchor = json.loads((HIER / 'referenz' / 'sitemap-start.json').read_text(
            encoding='utf-8'))['start']
        lastmod, next_state = apply_lastmod(
            split, sitemap_hashes, state, anchor,
            datetime.now(ZoneInfo('Europe/Berlin')).date().isoformat(),
            reset_date=options.sitemap_neu,
            previous_lastmod=previous.get('lastmod'),
            previous_sections=previous.get('sections'))
        write_sitemaps(target, split, lastmod)
        save_state(state_path, next_state)
        if not options.still:
            print('sitemaps: %d Dateien, %d URLs' % (len(split), sum(len(u) for u in split.values())),
                  flush=True)

        if not options.still:
            print('page-list gesamt: %d Seiten' % len(listen), flush=True)

    # Adventure overview: one catalogue per language, also used by the page.
    sys.path.insert(0, str(HIER / 'tools'))
    from build_abenteuer import catalogues
    for lang, data in catalogues().items():
        folder = target / lang
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'abenteuer.json').write_text(
            json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        # Same catalogue for the browser; progress and ownership stay local.
        (HIER / 'web' / ('abenteuer-%s.js' % lang)).write_text(
            'window.MQL_ABENTEUER_KATALOG = %s;\n'
            % json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        if not options.still:
            print('%s: %d Abenteuer, %d Gebiete, %d Aufgaben'
                  % (lang, len(data['packs']), len(data['areas']), len(data['quests'])), flush=True)

    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1, sort_keys=True),
                             encoding='utf-8')
    if not options.still:
        total = sum(f.stat().st_size for f in target.rglob('*') if f.is_file())
        files = sum(1 for f in target.rglob('*') if f.is_file())
        print('phpdata: %d Dateien, %.1f MB' % (files, total / 1048576))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
