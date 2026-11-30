#!/usr/bin/env python3
"""Set data for the advisor: names, members and bonuses in three languages.

The advisor can tell which sets a worn piece belongs to and which sets fit a
character. It needs the set names, the member ids and the bonus values. The
item pages already build that from the client data, but the advisor must not
load 2,223 set pages for it.

    daten/rat-sets.json   source copy (local, ignored by git)
    web/rat-sets.js       browser data: window.MQL_RAT_SETS

Shape:

    {labels: {de: {id: [name, percent]}, en: …, fr: …},
     sets: {id: {n: {de, en, fr}, i: [ids],
                 b: [[count, [[statId, value], …]], …]}}}

Only sets with at least two catalogue members are kept: a set the advisor
cannot show as items is of no use there. Labels come from the same generated
table the item pages use; a bonus stat without a label in a language stays
without one (the page then skips it rather than inventing a name).

Generated files never enter the repository (see .gitignore).
"""
import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

HIER = Path(__file__).resolve().parents[1]
if str(HIER) not in sys.path:
    sys.path.insert(0, str(HIER))
from itemnamen import sauberer_name  # noqa: E402

DATEN = HIER / 'daten'
WEB = HIER / 'web'
SPRACHEN = ('de', 'en', 'fr')
# The client export carries placeholder sets ("DNT", "key:…") whose names are
# no game names; they never enter the page.
_PLATZHALTER = re.compile(r'\bDNT\b|^key:', re.I)
# Client markers the exporter leaves in some set names: a gender/plural marker
# and a level hint that belongs to the set page, not to the name.
_MARKER = re.compile(
    r'/n(?=\(|\s*$)'
    r'|\s*\[[a-z]{1,3}\]'
    r'|\s*\((?:Höchststufe|Niveau max\.|Highest [Ll]evel|max\.? [Ll]evel)[^)]*\)',
    re.I)

def lesbar(text, sprache: str) -> str:
    """A displayed set name, cleaned like an item name."""
    sauber = sauberer_name(text or '', sprache).strip()
    sauber = re.sub(r'\s{2,}', ' ', _MARKER.sub('', sauber)).strip(' -–·')
    return sauber if sauber and not _PLATZHALTER.search(sauber) else ''


def set_ident(schluessel) -> str:
    """Set ids are decimal in the client export and hex in the page address."""
    text = str(schluessel).strip()
    if len(text) == 8 and all(zeichen in '0123456789ABCDEFabcdef' for zeichen in text):
        return text.upper()
    return '%08X' % int(text)


def baue(sets: dict, items: dict, labels: dict) -> dict:
    """Sets with their catalogue members and labelled bonuses."""
    katalog = set(items)
    ergebnis = {}
    for ident, eintrag in sets.items():
        ident = set_ident(ident)
        mitglieder = [teil for teil in eintrag.get('items') or [] if teil]
        if sum(1 for teil in mitglieder if teil in katalog) < 2:
            continue
        namen = {sprache: lesbar((eintrag.get('name') or {}).get(sprache), sprache)
                 for sprache in SPRACHEN}
        if not (namen['de'] or namen['en'] or namen['fr']):
            continue
        for sprache in SPRACHEN:
            namen[sprache] = namen[sprache] or namen['en'] or namen['de']
        boni = []
        for bonus in eintrag.get('bonuses') or []:
            if not isinstance(bonus, list) or len(bonus) < 2:
                continue
            anzahl, werte = bonus[0], bonus[1]
            paare = []
            for wert in werte or []:
                if not isinstance(wert, list) or len(wert) < 2:
                    continue
                schluessel = str(wert[0])
                if schluessel not in labels.get('de', {}):
                    continue
                try:
                    zahl = int(wert[1])
                except (TypeError, ValueError):
                    continue
                paare.append([schluessel, zahl])
            if paare:
                boni.append([int(anzahl), paare])
        ergebnis[ident] = {
            'n': namen,
            'i': mitglieder,
            'b': boni,
        }
    return {
        'labels': {sprache: {schluessel: [wert[0], bool(wert[1])]
                             for schluessel, wert in labels.get(sprache, {}).items()
                             if isinstance(wert, list) and len(wert) >= 2}
                   for sprache in SPRACHEN},
        'sets': ergebnis,
    }


def schreibe(daten: dict, daten_ziel: Path = DATEN, web_ziel: Path = WEB) -> None:
    daten_ziel.mkdir(parents=True, exist_ok=True)
    web_ziel.mkdir(parents=True, exist_ok=True)
    kopf = {'created': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'source': 'daten/gegenstand-sets.json, daten/items.json, '
                      'daten/gegenstand-stat-labels.json',
            'note': 'Set-Kontext für den Ratgeber: Namen in drei Sprachen, Teile-IDs, '
                    'Boni mit beschrifteten Wertarten. Nur Sets mit mindestens zwei '
                    'Katalogteilen.'}
    (daten_ziel / 'rat-sets.json').write_text(
        json.dumps(kopf | daten, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    (web_ziel / 'rat-sets.js').write_text(
        '/* Generated by tools/build_rat_sets.py. Do not edit by hand. */\n'
        'window.MQL_RAT_SETS = %s;\n' % json.dumps(daten, ensure_ascii=False,
                                                   separators=(',', ':')),
        encoding='utf-8')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--sets', type=Path, default=DATEN / 'gegenstand-sets.json')
    parser.add_argument('--items', type=Path, default=DATEN / 'items.json')
    parser.add_argument('--labels', type=Path, default=DATEN / 'gegenstand-stat-labels.json')
    optionen = parser.parse_args()
    for pfad, name in ((optionen.sets, 'build_sets.py'),
                       (optionen.items, 'build_items.py'),
                       (optionen.labels, 'build_gegenstaende.py')):
        if not pfad.is_file():
            raise SystemExit('FEHLT: %s (%s)' % (pfad, name))
    sets = json.loads(optionen.sets.read_text(encoding='utf-8')).get('sets') or {}
    items = json.loads(optionen.items.read_text(encoding='utf-8')).get('items') or {}
    labels = json.loads(optionen.labels.read_text(encoding='utf-8'))
    daten = baue(sets, items, labels)
    schreibe(daten)
    groesse = (WEB / 'rat-sets.js').stat().st_size
    print('Ratsets: %d Sets, %d Boni, %.2f MB'
          % (len(daten['sets']), sum(len(s['b']) for s in daten['sets'].values()),
             groesse / (1024 * 1024)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
