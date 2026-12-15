#!/usr/bin/env python3
"""Build the epic story as a view of its own.

The epic chain, book, station, member and implication model comes from the
neutral catalogue (schema 3: ``epic_chains``, ``epic_stations`` and the per-quest
``epic`` field). No chapter or variant name is guessed here: the website only
receives the resolved stations and the membership needed for status and
progress. Localized names and quest facts come from ``daten-<sprache>.js``.

Output: ``web/epik-<sprache>.js`` with chains, books, stations, side entries
and the rows the view needs. Nothing here changes ``daten-<sprache>.js`` or the
map shards.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'
DATEN = ROOT / 'daten'
LANGS = ('de', 'en', 'fr')
NAME = {'de': 'Epische Geschichte', 'en': 'Epic Story', 'fr': 'Histoire épique'}
BAND = {'de': 'Band', 'en': 'Book', 'fr': 'Livre'}
# The largest game map; the view opens it in terrain. A chosen chapter still
# jumps to its own region through the map app.
WELTKARTE = 268437557
# Fields the view, the markers, the filter and the detail loader need.
KEEP = ('i', 'n', 'l', 'g', 'gt', 't', 'fk', 'f', 'x', 'e', 'v', 'vo', 'vl',
        'vb', 'ls', 'mp', 'geo', 'gek', 'topic', 'tp')
PREFIX = re.compile(r'^(?:Epos|Episch|Epic|Épique|Epique|Histoire\s+épique)\s*[-–—:]\s*', re.I)
VOLUME_PREFIX = re.compile(r'^(?:Band|Vol\.?|Volume)\s+[IVXLCDM0-9]+\s*[,:]\s*', re.I)
ROMAN = {'1': 'I', '2': 'II', '3': 'III', '4': 'IV', '5': 'V', '6': 'VI',
         '7': 'VII', '8': 'VIII', '9': 'IX', '10': 'X'}


def assignment(text: str, name: str):
    match = re.search(r'window\.%s\s*=\s*' % re.escape(name), text)
    if not match:
        raise SystemExit('MISSING: %s' % name)
    return json.JSONDecoder().raw_decode(text[match.end():])[0]


def katalog_pfad(argument: Path | None) -> Path:
    candidates = [argument, os.environ.get('LLB_CATALOGUE'),
                  Path.home() / '.cache/llb-dist/epic-2026-12-15',
                  Path.home() / '.cache/llb-catalogue']
    for candidate in candidates:
        if candidate and (Path(candidate) / 'catalogue.json').is_file():
            data = json.loads((Path(candidate) / 'catalogue.json').read_text(encoding='utf-8'))
            if data.get('schema') == 3:
                return Path(candidate)
    raise SystemExit('MISSING: catalogue.json schema 3 (pass --katalog or LLB_CATALOGUE)')


def geber_orte() -> dict:
    path = DATEN / 'auftraggeber.json'
    if not path.is_file():
        return {}
    daten = json.loads(path.read_text(encoding='utf-8'))
    givers = daten.get('givers') or {}
    zuordnung = daten.get('quest_giver') or {}
    orte = {}
    for kennung, geber in zuordnung.items():
        for eines in (geber if isinstance(geber, list) else [geber]):
            for platz in (givers.get(str(eines)) or {}).get('places') or []:
                if platz.get('map') is None or platz.get('lat') is None or platz.get('lon') is None:
                    continue
                orte[str(kennung).upper()] = [int(platz['map']),
                                              round(float(platz['lat']), 5),
                                              round(float(platz['lon']), 5)]
                break
            if str(kennung).upper() in orte:
                break
    return orte


def orte_ergaenzen(rows: list[dict], daten: dict) -> None:
    """Chapters without a place of their own borrow a proven one: the quest
    giver's spot or the objectives of the step that names them."""
    geber = geber_orte()
    referenzen = {}
    for quest in daten.values():
        eigene = quest.get('t') or []
        if not eigene:
            continue
        for vorher in quest.get('v') or []:
            referenzen.setdefault(str(vorher).upper(), []).extend(eigene)
    for row in rows:
        if row.get('gt') or row.get('t'):
            continue
        kennung = row['i']
        ort = geber.get(kennung)
        if ort:
            row['gt'] = ort
            continue
        eigene, gesehen = [], set()
        for ziel in referenzen.get(kennung, []):
            schluessel = (int(ziel[0]), round(float(ziel[1]), 5), round(float(ziel[2]), 5))
            if schluessel in gesehen:
                continue
            gesehen.add(schluessel)
            eigene.append([schluessel[0], schluessel[1], schluessel[2],
                           ziel[3] if len(ziel) > 3 else ''])
        if eigene:
            row['t'] = eigene[:12]


def sauber(label: str, gruppe: str = '') -> str:
    label = str(label or '').replace('\xa0', ' ').strip()
    label = PREFIX.sub('', label)
    label = VOLUME_PREFIX.sub('', label)
    if gruppe and label.lower().startswith(gruppe.lower() + ','):
        label = label[len(gruppe) + 1:].strip()
    return re.sub(r'\s+', ' ', label).strip()


def roman(value: str) -> str:
    if value in ROMAN:
        return ROMAN[value]
    return value.upper()


def chain_nummer(chain_id: str) -> str:
    match = re.search(r'vol(\d+)$', chain_id)
    return roman(match.group(1)) if match else ''


def lade_katalog(directory: Path) -> dict:
    return json.loads((directory / 'catalogue.json').read_text(encoding='utf-8'))


def namen_aus_katalog(catalogue: dict, lang: str) -> tuple[dict, dict]:
    """Localized chain and book display names from the quest path labels."""
    chain_namen, book_namen = {}, {}
    chain_first, book_first = {}, {}
    for entry in catalogue.get('quests', {}).get(lang, []):
        if entry.get('hidden'):
            continue
        epic = entry.get('epic')
        if not epic:
            continue
        path = entry.get('path') or []
        labels = [(part.get('key') or '', part.get('label') or '') for part in path]
        kategorie = next((label for key, label in reversed(labels)
                          if key.startswith('category:')), '')
        volume = next((key.split(':', 1)[1] for key, _ in labels
                       if key.startswith('volume:')), None)
        if volume:
            chain_name = '%s %s' % (BAND[lang], roman(volume))
        else:
            ketten_label = next((label for key, label in labels
                                 if key.startswith('category:')), '')
            chain_name = sauber(str(ketten_label).split(',', 1)[0])
            if not chain_name:
                chain_name = sauber(ketten_label)
        chain_namen.setdefault(epic['chain'], chain_name)
        gruppe = chain_namen[epic['chain']]
        book_name = sauber(kategorie, gruppe)
        if not book_name:
            book_name = ketten_name = gruppe if not volume else epic['book'].split(':')[-1]
        book_namen.setdefault(epic['book'], book_name)
    return chain_namen, book_namen


def baue(lang: str, catalogue: dict) -> dict:
    text = (WEB / ('daten-%s.js' % lang)).read_text(encoding='utf-8')
    daten = {str(quest['i']).upper(): quest
             for quest in assignment(text, 'MQL_QUESTS')}
    epics = {}
    for entry in catalogue.get('quests', {}).get(lang, []):
        if entry.get('epic'):
            epics[str(entry['id']).upper()] = entry['epic']
    chain_namen, book_namen = namen_aus_katalog(catalogue, lang)
    roh_stationen = {s['id']: s for s in catalogue.get('epic_stations', [])}
    rows = {}
    for kennung, quest in daten.items():
        epic = epics.get(kennung)
        if not epic:
            continue
        row = {key: quest[key] for key in KEEP if key in quest}
        # Prologue content stays visible but never takes or counts a progress
        # state (the catalogue marks its book kind as prologue).
        if epic.get('book_kind') == 'prologue':
            row['pr'] = 1
        rows[kennung] = row
    orte_ergaenzen(list(rows.values()), daten)

    # Build the flat station index in chain/book order; members and implied
    # stations are resolved from the catalogue's station table.
    station_index = {}
    stationen = []
    gruppen = []
    for chain in sorted(catalogue.get('epic_chains', []), key=lambda c: c.get('order', 0)):
        cid = chain['id']
        gruppe = {'id': cid, 'order': chain.get('order', 0),
                  'name': chain_namen.get(cid, cid)}
        if chain.get('start'):
            gruppe['start'] = 1
        buecher = []
        for book in sorted(chain.get('books', []), key=lambda b: b.get('order', 0)):
            bid = book['id']
            buch = {'id': bid, 'order': book.get('order', 0), 'kind': book.get('kind', 'book'),
                    'name': book_namen.get(bid, bid), 'stationen': [], 'seiten': []}
            for sid in book.get('stations', []):
                raw = roh_stationen.get(sid)
                if not raw:
                    continue
                mitglieder = [str(m).upper() for m in raw.get('members', [])
                              if str(m).upper() in rows]
                if not mitglieder:
                    continue
                index = len(stationen)
                station_index[sid] = index
                stationen.append({
                    'id': sid,
                    'kind': raw.get('kind') or 'chapter',
                    'order': raw.get('order') or 0,
                    'counts_progress': bool(raw.get('counts_progress', True)),
                    'members': mitglieder,
                    '_implies_raw': list(raw.get('implies') or []),
                    'book': bid,
                    'chain': cid,
                })
                buch['stationen'].append(index)
            # Side entries of this book never become a station and never count
            # towards chain progress.
            seiten = [qid for qid, epic in epics.items()
                      if qid in rows and epic.get('book') == bid
                      and epic.get('role') == 'side']
            seiten.sort(key=lambda qid: (rows[qid].get('n') or '').lower())
            buch['seiten'] = seiten
            buecher.append(buch)
        gruppe['buecher'] = buecher
        gruppen.append(gruppe)

    # Resolve raw station implication ids to compact station indices. Only
    # stations that exist in this visible index are kept.
    for index, station in enumerate(stationen):
        roh = station.pop('_implies_raw')
        station['implies'] = [station_index[value] for value in roh
                              if value in station_index and station_index[value] != index]
        station.pop('chain', None)
        station.pop('book', None)
        station['index'] = index
    for kennung, row in rows.items():
        epic = epics.get(kennung) or {}
        if epic.get('station') and epic['station'] in station_index:
            row['si'] = station_index[epic['station']]
        if epic.get('role') == 'side':
            row['ro'] = 'side'
            if epic.get('side_kind'):
                row['sk'] = epic['side_kind']
        elif epic.get('role') == 'instance':
            row['ri'] = 1
    return {'sprache': lang, 'name': NAME[lang], 'karte': WELTKARTE,
            'gruppen': gruppen, 'stationen': stationen, 'quests': rows}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--katalog', type=Path, default=None,
                        help='catalogue directory (schema 3); default LLB_CATALOGUE')
    options = parser.parse_args()
    catalogue = lade_katalog(katalog_pfad(options.katalog))
    for lang in LANGS:
        daten = baue(lang, catalogue)
        ziel = WEB / ('epik-%s.js' % lang)
        ziel.write_text(
            '/* Epic story view. Generated by tools/build_epik.py from the\n'
            ' * schema-3 catalogue; it is not part of the map catalogue path. */\n'
            'window.MQL_EPIK_DATEN = %s;\n' %
            json.dumps(daten, ensure_ascii=False, separators=(',', ':')),
            encoding='utf-8')
        gruppen = len(daten['gruppen'])
        buecher = sum(len(g['buecher']) for g in daten['gruppen'])
        print('%s: %d groups, %d books, %d stations, %d quests' %
              (lang, gruppen, buecher, len(daten['stationen']), len(daten['quests'])))


if __name__ == '__main__':
    main()
