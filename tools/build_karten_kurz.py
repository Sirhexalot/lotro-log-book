#!/usr/bin/env python3
"""Create compact initial data for the map application."""
from __future__ import annotations

import json
import re
import shutil
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'
LANGS = ('de', 'en', 'fr')
KEEP = {
    'i', 'n', 'gt', 'a', 'ak', 'g', 'l', 'r', 'z', 'v', 'vo', 'vl', 'vb',
    'fk', 'e', 'x', 'mp', 'ie', 'f', 'th', 't', 'd', 'rw',
    'dy', 'rp', 'gr', 'ix', 'ls',
    # Explicit catalogue placement and type fields (deeds/quests).
    'pl', 'pk', 'reg', 'zon', 'are', 'gpl', 'geo', 'gek', 'type', 'dtype', 'cls',
    'dfilter', 'dtab', 'dgroup', 'topic', 'event', 'origin', 'cid', 'wev',
}
# Descriptions are only needed after selecting an entry. Leaving them out of
# the first-paint payload saves a substantial amount on both map modes; the
# full catalogue is merged by app.js when the detail is opened.
INITIAL_KEEP = KEEP - {'d'}
SUMMARY_KEEP = {'i', 'z', 'ie', 'x', 'mp', 'e', 'l', 'ls', 'vl', 'vb', 'v', 'vo',
                'f', 'fk', 'th', 'a', 'topic', 'pl', 'pk', 'type', 'dtype', 'gpl',
                'reg', 'zon', 'are', 'geo', 'gek'}
# Everything the detail pane needs beyond the compact map entry. The full
# catalogue is never fetched for the map any more: one small file per map (or
# per region for entries without a map) carries exactly these fields.
DETAIL_KEEP = ('d', 's', 't', 'u', 'gi', 'nq', 'pq', 'tl', 'lp')


def leeren(pfad: Path) -> None:
    """Remove a generated folder completely.

    On macOS the Finder keeps writing `.DS_Store` into a folder it is watching,
    and a plain `rmtree` then dies with "Directory not empty" in the middle of a
    release build. Retry, delete what appeared, and only then give up.
    """
    for _ in range(5):
        shutil.rmtree(pfad, ignore_errors=True)
        if not pfad.exists():
            return
        for rest in pfad.rglob('*'):
            if rest.is_file():
                try:
                    rest.unlink()
                except OSError:
                    pass
    shutil.rmtree(pfad, ignore_errors=True)


def assignment(text: str, name: str):
    match = re.search(r'window\.%s\s*=\s*' % re.escape(name), text)
    if not match:
        raise SystemExit('MISSING: %s' % name)
    return json.JSONDecoder().raw_decode(text[match.end():])[0]


def build(lang: str, deeds: bool = False) -> None:
    quelle = 'daten-taten-%s.js' if deeds else 'daten-%s.js'
    ziel = 'karten-kurz-taten-%s.js' if deeds else 'karten-kurz-%s.js'
    text = (WEB / (quelle % lang)).read_text(encoding='utf-8')
    quests = assignment(text, 'MQL_QUESTS')
    maps = assignment(text, 'MQL_KARTEN')
    replaced = assignment(text, 'MQL_REPLACED') if deeds else None
    compact = []
    summary = [
        {key: value for key, value in quest.items() if key in SUMMARY_KEEP}
        for quest in quests
    ]
    map_shards = {}
    region_shards = {}
    geo_shards = {}
    detail_map = {}
    detail_region = {}
    summary_by_id = {row['i']: row for row in summary}
    shard_ref = {}

    def put_shard(art, key, eintrag):
        ziel = map_shards if art == 'map' else (region_shards if art == 'region' else geo_shards)
        schluessel = str(key)
        ziel.setdefault(schluessel, []).append(eintrag)
        shard_ref.setdefault(eintrag['i'], (art, schluessel))
    # Map names for the browser's geo-label map association (karteFuerOrtsname):
    # full localized name and the variant without a leading "Prefix: " both
    # resolve to a map when exactly one map carries that name.
    def name_key(text):
        text = unicodedata.normalize('NFKD', str(text or ''))
        text = ''.join(ch for ch in text if not unicodedata.combining(ch))
        return re.sub(r'[^a-z0-9]+', '', text.lower())
    map_ids_available = {int(row['idx']) for row in maps if row.get('idx') is not None}
    map_names = {}
    for row in maps:
        if row.get('idx') is None:
            continue
        ident = int(row['idx'])
        name = str(row.get('name') or '')
        for variant in (name, re.sub(r'^[^:]+:\s*', '', name)):
            key = name_key(variant)
            if key:
                map_names.setdefault(key, set()).add(ident)

    def deed_map_ids(quest):
        ids = set()
        for row in quest.get('pk') or []:
            for value in row or []:
                if value is not None:
                    ids.add(int(value))
        for value in quest.get('fk') or []:
            if value is not None:
                ids.add(int(value))
        for labels in quest.get('geo') or []:
            for label in labels or []:
                if not label:
                    continue
                hits = map_names.get(name_key(label), set())
                if len(hits) == 1:
                    ids.update(hits)
        return sorted(ident for ident in ids if ident in map_ids_available)
    for quest in quests:
        eintrag = {key: value for key, value in quest.items()
                   if key in INITIAL_KEEP}
        # The initial map shows the giver by default. Full objective lists are
        # loaded on selection from the detail shard; for entries without a giver
        # the first objective remains as the map fallback. This keeps the
        # initial script small without changing the selected quest's detail
        # view or the explicit "show objectives" mode.
        if 't' in eintrag:
            if quest.get('gt'):
                del eintrag['t']
            else:
                eintrag['t'] = eintrag['t'][:1]
        # The quest finder reads the class and the race from the theme path.
        # Only those two themes need it in the compact payload; the full path of
        # the epic, crafting and other themes stays in the catalogue file.
        if quest.get('th') in ('class', 'origin') and quest.get('tp'):
            eintrag['tp'] = quest['tp']
        compact.append(eintrag)
        # Explicit schema-2 geography shards: an area in the map tree loads
        # its zone's entries even when no game map carries that area's name.
        geo_paths = quest.get('geo') or []
        gesehen_geo = set()
        for labels in geo_paths:
            labels = list(labels or [])
            if len(labels) < 2 or not labels[0] or not labels[1]:
                continue
            key = labels[0] + '|' + labels[1]
            if key in gesehen_geo:
                continue
            gesehen_geo.add(key)
            put_shard('geo', key, eintrag)
        # Detail shards keep their old map/region key so a selected entry
        # always finds its description, steps and targets.
        detail = {key: quest[key] for key in DETAIL_KEEP if key in quest}
        karten = quest.get('fk') or []
        if karten:
            detail_map.setdefault(str(karten[-1]), {})[quest['i']] = detail
        else:
            labels = quest.get('f') or []
            detail_region.setdefault(
                labels[0] if labels else quest.get('r') or 'ohne-zuordnung',
                {})[quest['i']] = detail
        # Map data shards follow the explicit place paths when present: a
        # multi-zone deed appears in each affected map/region shard and a
        # zone without its own map lives in the region shard.
        pl = quest.get('pl') if deeds and isinstance(quest.get('pl'), list) else None
        if pl:
            pk = quest.get('pk') or []
            gruppen = []
            for index, labels in enumerate(pl):
                labels = labels or []
                ids = list(pk[index]) if index < len(pk) else []
                if ids and ids[-1] is not None:
                    gruppen.append(('map', str(ids[-1])))
                else:
                    gruppen.append(('region', labels[0] if labels else (quest.get('r') or 'ohne-zuordnung')))
            # The browser attaches every map id of pk/fk and every uniquely
            # named geographic label to the deed's map nodes. Write the deed
            # into each of those map shards too, so a card count and its map
            # list always agree without duplicates.
            for ident in deed_map_ids(quest):
                gruppen.append(('map', str(ident)))
            for art, key in dict.fromkeys(gruppen):
                put_shard(art, key, eintrag)
        elif karten:
            gruppe_map = str(karten[-1])
            put_shard('map', gruppe_map, eintrag)
        else:
            labels = quest.get('f') or []
            gruppe_region = labels[0] if labels else quest.get('r') or 'ohne-zuordnung'
            put_shard('region', gruppe_region, eintrag)
    target = WEB / (ziel % lang)
    prefix = 'deed ' if deeds else ''
    replacement = ('window.MQL_REPLACED = %s;\n' %
                   json.dumps(replaced, ensure_ascii=False, separators=(',', ':'))) if deeds else ''
    target.write_text(
        '/* %sInitial map data; descriptions and steps come from the detail shards. */\n'
        '%swindow.MQL_QUESTS = %s;\nwindow.MQL_KARTEN = %s;\n' % (
            prefix, replacement,
            json.dumps(compact, ensure_ascii=False, separators=(',', ':')),
            json.dumps(maps, ensure_ascii=False, separators=(',', ':'))),
        encoding='utf-8')
    art_dir = 'taten' if deeds else 'aufgaben'
    shard_dir = WEB / 'karten-daten' / art_dir / lang
    leeren(shard_dir)
    shard_dir.mkdir(parents=True, exist_ok=True)
    detail_dir = shard_dir
    detail_bytes = 0
    map_ids = sorted(set(map_shards) | set(detail_map),
                     key=lambda wert: int(wert) if str(wert).isdigit() else str(wert))
    for map_id in map_ids:
        if map_id in map_shards:
            rows = map_shards[map_id]
            (shard_dir / ('map-' + map_id + '.js')).write_text(
                'window.MQL_GEBIETS_DATEN = %s;\n' %
                json.dumps(rows, ensure_ascii=False, separators=(',', ':')),
                encoding='utf-8')
        inhalt = json.dumps(detail_map.get(map_id, {}), ensure_ascii=False,
                            separators=(',', ':'))
        (detail_dir / ('detail-map-' + map_id + '.js')).write_text(
            'window.MQL_GEBIETS_DETAILS = %s;\n' % inhalt, encoding='utf-8')
        detail_bytes += len(inhalt.encode('utf-8'))
    region_index = {}
    region_names = sorted(set(region_shards) | set(detail_region))
    for number, region in enumerate(region_names):
        filename = 'region-%d.js' % number
        region_index[region] = filename
        rows = region_shards.get(region, [])
        (shard_dir / filename).write_text(
            'window.MQL_GEBIETS_DATEN = %s;\n' %
            json.dumps(rows, ensure_ascii=False, separators=(',', ':')),
            encoding='utf-8')
        inhalt = json.dumps(detail_region.get(region, {}), ensure_ascii=False,
                            separators=(',', ':'))
        (detail_dir / ('detail-' + filename)).write_text(
            'window.MQL_GEBIETS_DETAILS = %s;\n' % inhalt, encoding='utf-8')
        detail_bytes += len(inhalt.encode('utf-8'))
    geo_index = {}
    for number, key in enumerate(sorted(geo_shards)):
        filename = 'geo-%d.js' % number
        geo_index[key] = filename
        (shard_dir / filename).write_text(
            'window.MQL_GEBIETS_DATEN = %s;\n' %
            json.dumps(geo_shards[key], ensure_ascii=False, separators=(',', ':')),
            encoding='utf-8')
    # Every summary row names the one shard that carries its compact entry.
    # The browser loads that shard for each node entry, so a node's list is
    # exactly the set of entries its count was computed from.
    for ident, (art, key) in shard_ref.items():
        if art == 'geo':
            datei = geo_index[key]
        elif art == 'map':
            datei = 'map-' + key + '.js'
        else:
            datei = region_index[key]
        summary_by_id[ident]['sf'] = datei
    # The map knows from here which shards exist; a landscape overview map has
    # no shard of its own and must not cost a 404 on every visit.
    shard_maps = sorted(map_shards, key=lambda wert: int(wert))
    start_name = ('karten-start-taten-%s.js' if deeds else 'karten-start-%s.js') % lang
    start_target = WEB / start_name
    start_target.write_text(
        '/* Map structure only; entries load when an area is opened. */\n'
        '%swindow.MQL_QUESTS = [];\nwindow.MQL_KARTEN = %s;\n'
        'window.MQL_SHARD_REGION = %s;\nwindow.MQL_SHARD_MAPS = %s;\n'
        'window.MQL_SHARD_GEO = %s;\nwindow.MQL_KARTEN_SUMMARY = %s;\n' % (
            replacement,
            json.dumps(maps, ensure_ascii=False, separators=(',', ':')),
            json.dumps(region_index, ensure_ascii=False, separators=(',', ':')),
            json.dumps(shard_maps, ensure_ascii=False, separators=(',', ':')),
            json.dumps(geo_index, ensure_ascii=False, separators=(',', ':')),
            json.dumps(summary, ensure_ascii=False, separators=(',', ':'))),
        encoding='utf-8')
    print('%s%s: %d entries, %.1f KiB, details %.1f MiB' %
          (prefix, lang, len(compact), target.stat().st_size / 1024,
           detail_bytes / 1048576))


if __name__ == '__main__':
    shard_root = WEB / 'karten-daten'
    leeren(shard_root)
    for language in LANGS:
        build(language)
        build(language, deeds=True)
