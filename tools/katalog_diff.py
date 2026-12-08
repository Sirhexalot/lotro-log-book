#!/usr/bin/env python3
"""Compare two catalogue builds: what was added to the game data.

The data run needs an answer, not a diff dump: which quests, deeds, items and
recipes are new, which disappeared, and which entity families changed at all.
`client-data-refresh` has `diff.json` for raw exports, but that compares against
a baseline of mixed export dates and does not know the catalogue's shape. This
tool compares two finished builds, either of them a local build directory or a
gzipped build of `lotro-data-catalogue`:

    python3 tools/katalog_diff.py --alt ../lotro-data-catalogue/2026-12-07 \
        --neu ~/.cache/llb-catalogue --markdown /tmp/diff.md

Exit code 0 when something differs, 1 when the two builds agree. `--leise`
keeps the console output to the per-family line.

Field names in `changed` are the catalogue's own keys, not labels: `t` is the
quest text, `rw` rewards, `n` name. The aggregate counts which key moved how
often, which is the fastest way to see whether a patch changed content or only
touched names.
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from update_data import changed_fields, comparable  # noqa: E402


def laden(ordner: Path, name: str) -> dict:
    """Read a build file, plain or gzipped, so a published build can be a side."""
    for pfad in (ordner / name, ordner / (name + '.gz')):
        if pfad.is_file():
            if pfad.suffix == '.gz':
                with gzip.open(pfad, 'rt', encoding='utf-8') as datei:
                    return json.load(datei)
            return json.loads(pfad.read_text(encoding='utf-8'))
    raise SystemExit('%s fehlt in %s' % (name, ordner))


def name_of(record) -> str:
    wert = record.get('name') or record.get('title')
    if isinstance(wert, dict):
        return wert.get('de') or wert.get('en') or next(iter(wert.values()), '')
    return wert or ''


def liste(record) -> dict:
    return {str(row['id']): row for row in record}


FAMILIEN = (
    ('Aufgaben', 'catalogue.json', lambda d: liste(d['quests']['de'])),
    ('Taten', 'catalogue.json', lambda d: liste(d['deeds']['de'])),
    ('Gegenstände', 'items.json', lambda d: d['items']),
    ('Rezepte', 'recipes.json', lambda d: liste(d['recipes'])),
    ('Händler', 'vendors.json', lambda d: d['vendors']),
    ('Instanzen', 'instances.json', lambda d: liste(d['instances'])),
    ('Landmarken', 'landmarks.json', lambda d: d['landmarks']),
    ('Titel', 'titles.json', lambda d: {str(r['id']): r for r in d['titles'].values()}),
    ('Tugenden', 'virtues.json', lambda d: liste(d['virtues'])),
    ('Fraktionen', 'factions.json', lambda d: d['factions']),
    ('Sets', 'item-sets.json', lambda d: liste(d['sets'])),
)

# Only on request: a hundred megabytes per side and no names worth listing.
GROSS = (('Truhen', 'containers.json', lambda d: d['containers']),)


def vergleiche(alt: dict, neu: dict, hoechstens: int) -> dict:
    fehlend = alt.keys() - neu.keys()
    neu_dazu = neu.keys() - alt.keys()
    felder = Counter()
    geaendert = 0
    for schluessel in alt.keys() & neu.keys():
        links, rechts = comparable(alt[schluessel]), comparable(neu[schluessel])
        if links == rechts:
            continue
        geaendert += 1
        for pfad in changed_fields(links, rechts):
            felder[pfad.split('.')[0]] += 1
    return {
        'vorher': len(alt), 'nachher': len(neu),
        'neu': [{'id': i, 'name': name_of(neu[i])} for i in sorted(neu_dazu)][:hoechstens],
        'neu_anzahl': len(neu_dazu),
        'weg': [{'id': i, 'name': name_of(alt[i])} for i in sorted(fehlend)][:hoechstens],
        'weg_anzahl': len(fehlend),
        'geaendert': geaendert,
        'felder': dict(felder.most_common(8)),
    }


def zeile(titel: str, ergebnis: dict) -> str:
    return ('%-14s %6d → %6d   +%-4d −%-4d ~%d'
            % (titel, ergebnis['vorher'], ergebnis['nachher'],
               ergebnis['neu_anzahl'], ergebnis['weg_anzahl'], ergebnis['geaendert']))


def markdown(alt: str, neu: str, ergebnisse: dict, gewaehlt, hoechstens: int) -> str:
    zeilen = ['## Katalogvergleich %s → %s' % (alt, neu), '',
              '| Familie | vorher | nachher | neu | weg | geändert |',
              '|---|---:|---:|---:|---:|---:|']
    for titel, *_ in gewaehlt:
        e = ergebnisse[titel]
        zeilen.append('| %s | %d | %d | %d | %d | %d |'
                      % (titel, e['vorher'], e['nachher'], e['neu_anzahl'],
                         e['weg_anzahl'], e['geaendert']))
    for titel, *_ in gewaehlt:
        e = ergebnisse[titel]
        if e['neu']:
            zeilen += ['', '### Neu: %s (%d)' % (titel, e['neu_anzahl']), '']
            zeilen += ['- `%s` %s' % (row['id'], row['name']) for row in e['neu']]
            if e['neu_anzahl'] > len(e['neu']):
                zeilen.append('- … %d weitere' % (e['neu_anzahl'] - len(e['neu'])))
        if e['weg']:
            zeilen += ['', '### Entfernt: %s (%d)' % (titel, e['weg_anzahl']), '']
            zeilen += ['- `%s` %s' % (row['id'], row['name']) for row in e['weg']]
            if e['weg_anzahl'] > len(e['weg']):
                zeilen.append('- … %d weitere' % (e['weg_anzahl'] - len(e['weg'])))
        if e['felder']:
            zeilen += ['', 'Geänderte Felder: %s' % ', '.join(
                '`%s` ×%d' % (feld, zahl) for feld, zahl in e['felder'].items())]
    return '\n'.join(zeilen) + '\n'


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--alt', required=True, type=Path, help='Build von bisher')
    parser.add_argument('--neu', required=True, type=Path, help='Build von jetzt')
    parser.add_argument('--markdown', type=Path, help='Bericht als Markdown schreiben')
    parser.add_argument('--json', type=Path, help='Ergebnis als JSON schreiben')
    parser.add_argument('--max', type=int, default=15, help='Namen je Familie (Standard 15)')
    parser.add_argument('--gross', action='store_true',
                        help='auch Truhen vergleichen (langsam, viel Speicher)')
    parser.add_argument('--leise', action='store_true', help='nur die Familienzeilen')
    args = parser.parse_args()
    for ordner in (args.alt, args.neu):
        if not ordner.is_dir():
            parser.error('kein Verzeichnis: %s' % ordner)

    gewaehlt = FAMILIEN + (GROSS if args.gross else ())
    ergebnisse = {}
    for titel, datei, index in gewaehlt:
        links = laden(args.alt, datei)
        rechts = laden(args.neu, datei)
        ergebnisse[titel] = vergleiche(index(links), index(rechts), args.max)
        print(zeile(titel, ergebnisse[titel]))
        if not args.leise:
            for row in ergebnisse[titel]['neu']:
                print('    + %s  %s' % (row['id'], row['name']))
            for row in ergebnisse[titel]['weg']:
                print('    − %s  %s' % (row['id'], row['name']))

    etwas_neu = any(e['neu_anzahl'] or e['weg_anzahl'] or e['geaendert']
                    for e in ergebnisse.values())
    print('\n%s' % ('Änderungen vorhanden.' if etwas_neu else 'Beide Builds sind gleich.'))
    if args.markdown:
        args.markdown.write_text(
            markdown(str(args.alt), str(args.neu), ergebnisse, gewaehlt, args.max),
            encoding='utf-8')
        print('Bericht: %s' % args.markdown)
    if args.json:
        args.json.write_text(json.dumps(
            {'alt': str(args.alt), 'neu': str(args.neu), 'familien': ergebnisse},
            indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
        print('JSON: %s' % args.json)
    return 0 if etwas_neu else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as fehler:
        sys.exit('Katalogvergleich nicht möglich: %s' % fehler)
