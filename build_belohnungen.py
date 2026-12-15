#!/usr/bin/env python3
"""Build the reward index for the website: virtues, titles and items.

Reads the plugin catalogue (quests with their detail blocks and deeds) and
groups every reward by what it grants, with links back to the entries. Writes
`web/belohnungen-<language>.js` for one language.

    .../.venv/bin/python build_belohnungen.py --sprache de
"""
import argparse
import json
import re
import sys
from pathlib import Path

from tools.gegenstand_anforderungen import lade
HIER = Path(__file__).resolve().parent
from itemnamen import sauberer_name
BASIS = Path.home() / 'Developer/Lotro'
# The neutral catalogue, not the plugin's shipped Lua: the plugin folder
# lags behind a catalogue rebuild and silently kept old rewards.
STANDARD_KATALOG = Path.home() / '.cache' / 'llb-catalogue'
STANDARD_EXPORT = Path.home() / 'Developer/Lotro/lotro-data/full-dat-en-de-fr-2026-11-03'
STANDARD_REWARDS = Path.home() / 'Developer/Lotro/lotro-data/rewards-stats-2026-11-06'
# Trage-Voraussetzungen (Mindeststufe, Klasse, Rüstungsart …) für die Eignungsfarbe.
ITEM_META = Path('/Users/adrian/Developer/Lotro/lotro-data/items-meta.json')

# The deed type comes from the neutral catalogue's explicit `type` field,
# localized through the shared text catalogue. No old export read.
TYPE_ORDER = ('slayer', 'reputation', 'class', 'explorer', 'lore', 'event', 'race',
              'quest', 'other')


def type_labels(sprache):
    from tools import texte_i18n
    labels = {}
    for key in TYPE_ORDER:
        if key == 'quest':
            labels[key] = {'de': 'Aufgaben', 'en': 'Quests', 'fr': 'Quêtes'}[sprache]
        else:
            labels[key] = texte_i18n.text(sprache, 'word.deed_type_' + key)
    return labels


def katalog_deed_types(katalog_dir, sprache):
    """Deed id -> catalogue `type` key from the neutral catalogue."""
    path = katalog_dir / 'catalogue.json'
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding='utf-8'))
    return {str(entry['id']).upper(): entry.get('type')
            for entry in (data.get('deeds') or {}).get(sprache, [])
            if entry.get('type')}


def lade_details(katalog_dir, sprache):
    """Catalogue detail entries (rewards with item ids) for one language."""
    pfad = Path(katalog_dir) / ('catalogue-details-%s.json' % sprache)
    if not pfad.is_file():
        return {}
    return json.loads(pfad.read_text(encoding='utf-8')).get('entries') or {}


REWARD_KINDS = {'item': 'i', 'choice': 'c', 'title': 't', 'virtue': 'v',
                'trait': 'tr', 'emote': 'e'}


def detail_rewards(details, ident):
    """Normalized reward rows [kind, name, quality, level, count, bound, itemId]."""
    entry = details.get(str(ident or '').upper())
    if not entry or 'rewards' not in entry:
        return None
    out = []
    for row in entry.get('rewards') or []:
        art = REWARD_KINDS.get(row.get('kind'))
        if not art:
            continue
        out.append([art, row.get('name') or '', int(row.get('quality') or 0),
                    int(row.get('level') or 0), int(row.get('count') or 1),
                    int(row.get('bound') or 0), str(row.get('item_id') or '')])
    return out


def liste(wert):
    if wert is None:
        return []
    return [wert[i] for i in range(1, len(wert) + 1)]


def sammle(katalog_dir, sprache, art):
    """Read the prepared web rows built from the neutral schema-2 catalogue.

    They already carry the normalized rewards with item ids and the explicit
    `geo`/`gek` paths. The old Lua reader stays only for a legacy catalogue
    directory without prepared web data.
    """
    dateiname = ('taten-%s.json' if art == 'taten' else 'quests-%s.json') % sprache
    pfad = HIER / 'daten' / dateiname
    if pfad.is_file():
        return json.loads(pfad.read_text(encoding='utf-8')).get('quests', [])
    from lupa.lua51 import LuaRuntime
    runtime = LuaRuntime(unpack_returned_tuples=True)
    path = katalog_dir / ('%s_%s.lua' % ('Deeds' if art == 'taten' else 'Quests', sprache))
    runtime.execute(path.read_text(encoding='utf-8'))
    records = runtime.globals().MagicQuestLog.Data[('deeds_' if art == 'taten' else 'quests_') + sprache]
    details = {}
    if art != 'taten':
        for block in sorted(katalog_dir.glob('QuestDetails_%s_*.lua' % sprache)):
            runtime.execute(block.read_text(encoding='utf-8'))
            number = block.stem.rsplit('_', 1)[1]
            details.update(runtime.globals().MagicQuestLog.Data['questDetails_%s_%s' % (sprache, number)])
    out = []
    for index in range(1, len(records) + 1):
        record = records[index]
        if art != 'taten' and record['id'] in details:
            entry = details[record['id']]
            if 'rw' in entry:
                record['rw'] = entry['rw']
        out.append(record)
    return out


def katalog_geografie(sprache):
    """Return schema-2 region → zone → area paths with stable keys.

    Rows without explicit geography keep their legacy map path so thematic
    entries stay filterable without inventing a place.
    """
    out = {}
    for art in ('taten', 'quests'):
        pfad = HIER / 'daten' / ('%s-%s.json' % (art, sprache))
        if not pfad.is_file():
            continue
        daten = json.loads(pfad.read_text(encoding='utf-8'))
        for record in daten.get('quests', []):
            geo = record.get('geo') or []
            gek = record.get('gek') or []
            paths = []
            for index, labels in enumerate(geo):
                keys = gek[index] if index < len(gek) and gek[index] else []
                path = []
                for position, name in enumerate(labels or []):
                    if not name:
                        continue
                    key = keys[position] if position < len(keys) and keys[position] else ''
                    if key:
                        path.append((str(key), str(name)))
                if path:
                    paths.append(tuple(path))
            if paths:
                out[record.get('i')] = tuple(tuple(tuple(pair) for pair in path) for path in paths)
                continue
            namen = record.get('f') or []
            ids = record.get('fk') or []
            path = []
            for name, ident in zip(namen, ids):
                if name and ident is not None:
                    path.append((str(ident), name))
            if path:
                out[record.get('i')] = (tuple(tuple(pair) for pair in path),)
    return out


def reward_ids(sprache, dateiname):
    pfad = HIER / 'daten' / dateiname
    if not pfad.is_file():
        return {}
    eintraege = json.loads(pfad.read_text(encoding='utf-8')).get('eintraege', {})
    ids = {}
    for ident, eintrag in eintraege.items():
        namen = (eintrag.get('n') or {})
        # The page name first, then the other spellings the client or a reward
        # row uses for the same title (see build_titel.py).
        for name in (namen.get(sprache), namen.get('en'), namen.get('de')):
            if name:
                ids.setdefault(sauberer_name(name, sprache), ident)
        for name in ((eintrag.get('a') or {}).get(sprache) or []):
            ids.setdefault(sauberer_name(name, sprache), ident)
    return ids


def eintrag(kind, record, deed_types, labels, geografien):
    """One reward source row from a web record (or a legacy Lua record)."""
    ident = str(record.get('i') or record.get('id') or '').upper()
    name = record.get('n') or record.get('name') or ''
    zone, region = '', ''
    for part in liste(record['p'] if 'p' in record else None):
        if str(part['k']).startswith('zone:'):
            zone = part['n']
        elif str(part['k']).startswith('region:'):
            region = part['n']
    if not zone and record.get('zon'):
        zone = (record.get('zon') or [''])[0]
    if not region and record.get('reg'):
        region = (record.get('reg') or [''])[0]
    if kind == 'd':
        art = record.get('dtype') or deed_types.get(ident) or 'other'
    else:
        art = 'quest'
    if art not in labels:
        art = 'other'
    level = record.get('l') if record.get('l') else ''
    paths = tuple(geografien.get(ident) or ())
    first = paths[0] if paths else ()
    return (kind, ident, name, zone, region, labels[art], level,
            tuple(first), paths)


def item_stats(rewards_dir, sprache):
    """Armour, damage and text per item, from the reward export.

    The item catalogue keeps names only; the numbers are read here so the
    plugin data stays as it is.
    """
    pfad = rewards_dir / 'rewards.json'
    if not pfad.is_file():
        return {}
    items = (json.loads(pfad.read_text(encoding='utf-8')) or {}).get('items') or {}
    out = {}
    for ident, eintrag in items.items():
        werte = {}
        for key in ('ar', 'dps', 'dmg', 'spd'):
            wert = eintrag.get(key)
            if isinstance(wert, (int, float)) and wert:
                werte[key] = wert
        text = (eintrag.get('d') or {}).get(sprache)
        if text:
            # Game text carries colour tags and ${PLAYERNAME:...} placeholders.
            text = re.sub(r'<[^>]+>', '', text)
            text = re.sub(r'\$\{[A-Z_]+:([^}]*)\}', lambda m: m.group(1).split('|')[0], text)
            text = re.sub(r'\[[A-Za-z]{1,4}\]', '', text)
            werte['d'] = re.sub(r'\s+', ' ', text).strip()
        if werte:
            out[str(ident).upper()] = werte
    return out


def baue(katalog_dir, sprache, ziel, export_dir, rewards_dir):
    deed_types = katalog_deed_types(katalog_dir, sprache)
    labels = type_labels(sprache)
    geografien = katalog_geografie(sprache)
    details = lade_details(katalog_dir, sprache)
    tugend_ids = reward_ids(sprache, 'tugenden.json')
    titel_ids = reward_ids(sprache, 'titel.json')
    statistik = item_stats(rewards_dir, sprache)
    anforderungen = lade(ITEM_META)
    tugenden, titel, gegenstaende = {}, {}, {}
    for art, kind in (('taten', 'd'), ('aufgaben', 'q')):
        for record in sammle(katalog_dir, sprache, art):
            quelle = eintrag(kind, record, deed_types, labels, geografien)
            raw = record.get('rw')
            ident = str(record.get('i') or record.get('id') or '').upper()
            from_details = detail_rewards(details, ident)
            # Web rows already carry normalized [art, name, quality, level,
            # count, bound, itemId]; legacy Lua rows use 1-based fields.
            web_rewards = from_details is not None or isinstance(record.get('i'), str)
            rewards = from_details if from_details is not None else ((raw or []) if isinstance(record.get('i'), str) else liste(raw))
            for reward in rewards:
                if web_rewards:
                    art_reward = reward[0]
                    reward_name = reward[1]
                    quality = int(reward[2] or 0) if len(reward) > 2 else 0
                    item_level = int(reward[3] or 0) if len(reward) > 3 else 0
                    bound = int(reward[5] or 0) if len(reward) > 5 else 0
                    ident = reward[6] if len(reward) > 6 else ''
                else:
                    art_reward = reward[1]
                    reward_name = reward[2]
                    if art_reward == 'i':
                        ident, bound = reward[7], int(reward[6] or 0)
                    elif art_reward == 'c':
                        ident, bound = reward[6], int(reward[5] or 0)
                    else:
                        ident, bound = '', 0
                    quality = int(reward[3] or 0)
                    item_level = int(reward[4] or 0)
                name = sauberer_name(reward_name, sprache)
                if not name:
                    continue
                if art_reward == 'v':
                    tugenden.setdefault(name, []).append(quelle)
                elif art_reward == 't':
                    titel.setdefault(name, []).append(quelle)
                elif art_reward in ('i', 'c'):
                    if not ident:
                        continue
                    item = gegenstaende.setdefault(ident, {
                        'n': name, 'q': quality, 'l': item_level,
                        'b': bound, 's': {},
                        'e': anforderungen.get(str(ident).upper()) or None})
                    item['s'][tuple(quelle)] = True
    order = []
    for key in TYPE_ORDER:
        label = labels[key]
        if label not in order:
            order.append(label)
    return {
        'v': [[tugend_ids.get(name, ''), name, sorted({tuple(q) for q in quellen})]
              for name, quellen in sorted(tugenden.items())],
        't': [[titel_ids.get(name, ''), name, sorted({tuple(q) for q in quellen})]
              for name, quellen in sorted(titel.items())],
        'g': [[ident, item['n'], item['q'], item['l'], item['b'], sorted(item['s']),
               statistik.get(str(ident).upper(), {}), item.get('e')]
              for ident, item in sorted(gegenstaende.items(), key=lambda pair: (pair[1]['n'].lower(), pair[0]))],
        'o': order,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sprache', choices=('de', 'en', 'fr'), default='de')
    parser.add_argument('--katalog', type=Path, default=STANDARD_KATALOG)
    parser.add_argument('--export', type=Path, default=STANDARD_EXPORT)
    parser.add_argument('--rewards', type=Path, default=STANDARD_REWARDS)
    parser.add_argument('--ziel', type=Path, default=HIER / 'web')
    args = parser.parse_args()
    data = baue(args.katalog, args.sprache, args.ziel, args.export, args.rewards)
    text = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    ziel = args.ziel / ('belohnungen-%s.js' % args.sprache)
    ziel.write_text('/* Written by build_belohnungen.py. */\nwindow.MQL_BELOHNUNGEN = %s;\n' % text,
                    encoding='utf-8')
    print('%d Tugenden, %d Titel, %d Gegenstände -> %s (%.1f MB)'
          % (len(data['v']), len(data['t']), len(data['g']), ziel.name, ziel.stat().st_size / 1048576))
    # The reward browser shows items only; a title without a catalogue entry is
    # listed nowhere else, so the build names it instead of dropping it quietly.
    # Test entries of the client ("TBD", "JUBILÄUMS-TITEL") stay out on
    # purpose and are no gap in the catalogue.
    platzhalter = {'TBD', 'JUBILÄUMS-TITEL', '--'}
    ohne_katalog = [row[1] for row in data['t']
                    if not row[0] and (row[1] or '').strip().upper() not in platzhalter]
    if ohne_katalog:
        print('Hinweis: %d Titel ohne Katalogeintrag (nur in Belohnungsdaten): %s%s'
              % (len(ohne_katalog), ', '.join(ohne_katalog[:5]),
                 ' …' if len(ohne_katalog) > 5 else ''))


if __name__ == '__main__':
    sys.exit(main())
