#!/usr/bin/env python3
"""Tell whether the client has downloaded data the catalogue can use.

The scheduled data run must only start when the game client really carries
something new. This tool answers that without opening a single archive: it
compares name, size and modification time of the client's data files with the
state of the last completed run.

    python3 tools/datenlauf.py stand            # human summary, always exit 0
    python3 tools/datenlauf.py stand --setzen   # record the current state
    python3 tools/datenlauf.py pruefen          # exit 0 = run, 1 = nothing new
    python3 tools/datenlauf.py stamp            # canonical JSON of the archives

`pruefen` is written for a scheduler's check step: it prints one line when the
run is worth starting, prints nothing and exits 1 when it is not, and exits 2
only when the tool itself cannot answer. The archive state lives in
`~/.cache/llb-datenlauf/stand.json`; nothing else is written.

Three groups matter, and they differ in what a run has to do:

    inhalt   client_gamelogic, general, local_English, local_DE, local_FR
             quests, deeds, items, recipes, vendors, texts -> full data run
    bilder   client_map_*, client_cell_*  map images and rooms only
    grafik   everything else (highres, mesh, sound, surface, anim)

A graphics-only patch changes no catalogue entry; said plainly, it is a waste of
an hour. The classification is a rule of thumb, not evidence: the field-level
source list is `lotro-dat-exporter/docs/sources.md`.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

HIER = Path(__file__).resolve().parents[1]
CLIENT_DATEI = HIER.parent / 'lotro-dat-exporter' / 'client.txt'
STAND = Path.home() / '.cache' / 'llb-datenlauf' / 'stand.json'
MHZ = Path.home() / 'Applications' / 'Games' / 'Der Herr der Ringe Online'

INHALT = ('client_gamelogic.dat', 'client_general.dat',
          'client_local_English.dat', 'client_local_DE.dat', 'client_local_FR.dat')
BILDER = ('client_map_', 'client_cell_')

GRUPPEN = {'inhalt': 'Inhaltsdaten', 'bilder': 'Kartenbilder', 'grafik': 'Grafik'}
GRUPPEN_TEXT = {
    'inhalt': 'Aufgaben, Taten, Gegenstände, Rezepte, Texte',
    'bilder': 'Kartenbilder und Innenkarten',
    'grafik': 'reine Grafik, kein Katalogeintrag',
}


def client_pfad(fest: str | None = None) -> Path:
    """The client folder: argument, environment, client.txt, or the macOS default."""
    if fest:
        pfad = Path(fest).expanduser()
        if (pfad / 'client_gamelogic.dat').is_file():
            return pfad
        raise ValueError('Kein client_gamelogic.dat in %s' % pfad)
    kandidaten = (os.environ.get('LOTRO_CLIENT'),
                  CLIENT_DATEI.read_text(encoding='utf-8').strip()
                  if CLIENT_DATEI.is_file() else None, str(MHZ))
    for kandidat in kandidaten:
        if not kandidat:
            continue
        pfad = Path(kandidat).expanduser()
        if (pfad / 'client_gamelogic.dat').is_file():
            return pfad
    raise ValueError('Kein LOTRO-Client gefunden: --client, LOTRO_CLIENT oder '
                     '%s prüfen' % CLIENT_DATEI)


def stamp(pfad: Path) -> dict[str, list[int]]:
    """Archive state of the client: one [size, mtime_ns] row per data file."""
    return {p.name: [p.stat().st_size, p.stat().st_mtime_ns]
            for p in sorted(pfad.glob('client_*.dat*')) if p.is_file()}


def gruppe(name: str) -> str:
    if name in INHALT:
        return 'inhalt'
    if name.startswith(BILDER):
        return 'bilder'
    return 'grafik'


def neu(alt: dict, jetzt: dict) -> dict[str, list[int]]:
    """Archives that are new or different; a vanished archive counts as changed."""
    geaendert = {name: wert for name, wert in jetzt.items() if alt.get(name) != wert}
    for name in alt:
        if name not in jetzt:
            geaendert[name] = [0, 0]
    return geaendert


def lesen(pfad: Path | None = None) -> dict | None:
    pfad = pfad or STAND
    if not pfad.is_file():
        return None
    return json.loads(pfad.read_text(encoding='utf-8'))


def schreiben(daten: dict, pfad: Path | None = None) -> None:
    pfad = pfad or STAND
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(daten, indent=1, ensure_ascii=False) + '\n',
                    encoding='utf-8')


def zeit(sekunden: float) -> str:
    return datetime.fromtimestamp(sekunden, timezone.utc).astimezone().strftime(
        '%d.%m.%Y %H:%M')


def patch_datum(daten: dict) -> str:
    """The newest modification time among the archives, as a friendly date."""
    marken = [wert[1] / 1e9 for wert in daten.get('archives', {}).values() if wert[1]]
    return zeit(max(marken)) if marken else 'unbekannt'


def groesse(bytes_: int) -> str:
    for einheit in ('B', 'KB', 'MB', 'GB'):
        if bytes_ < 1024 or einheit == 'GB':
            return ('%.1f %s' % (bytes_, einheit)).replace('.0 ', ' ')
        bytes_ /= 1024
    return ''


def zeilen(geaendert: dict[str, list[int]], alt: dict) -> list[str]:
    """One line per changed archive, grouped, so the report says what moved."""
    reihen = []
    for name, (size, mtime) in sorted(geaendert.items()):
        vorher = alt.get(name)
        if vorher is None:
            reihen.append('  %s – neu (%s)' % (name, groesse(size)))
        elif vorher[0] != size:
            reihen.append('  %s – %s → %s (%s)' % (
                name, groesse(vorher[0]), groesse(size),
                zeit(mtime / 1e9) if mtime else 'fehlt'))
        else:
            reihen.append('  %s – gleiche Größe, Server hat die Datei angefasst (%s)'
                          % (name, zeit(mtime / 1e9) if mtime else 'fehlt'))
    return reihen


def befund(fest: str | None = None) -> dict:
    """Current archive state against the stored one, without writing anything."""
    pfad = client_pfad(fest)
    jetzt = stamp(pfad)
    if not jetzt:
        raise ValueError('Keine client_*.dat* in %s' % pfad)
    alt = lesen() or {}
    geaendert = neu(alt.get('archives', {}), jetzt)
    gruppen = sorted({gruppe(name) for name in geaendert})
    return {'client': str(pfad), 'jetzt': jetzt, 'alt': alt,
            'geaendert': geaendert, 'gruppen': gruppen,
            'erste': not alt.get('archives')}


def befehl_stand(args) -> int:
    stand = befund(args.client)
    jetzt = stand['jetzt']
    if args.setzen:
        schreiben({'client': stand['client'], 'archives': jetzt,
                   'stand': datetime.now().astimezone().isoformat(timespec='seconds'),
                   'patch': patch_datum({'archives': jetzt}),
                   'notiz': args.notiz or ''})
        print('Stand gespeichert: %d Archive, Patch vom %s'
              % (len(jetzt), patch_datum({'archives': jetzt})))
        return 0

    if stand['erste']:
        print('Kein Datenstand gespeichert (%s).' % STAND)
        print('Client: %s, %d Archive, letzte Änderung %s'
              % (stand['client'], len(jetzt), patch_datum({'archives': jetzt})))
        print('Erst nach einem abgeschlossenen Datenlauf setzen: '
              'python3 tools/datenlauf.py stand --setzen')
        return 0

    if not stand['geaendert']:
        print('Nichts Neues: Client-Daten unverändert seit %s '
              '(Stand gespeichert am %s).'
              % (patch_datum(stand['alt']),
                 (stand['alt'].get('stand') or '')[:16].replace('T', ' ')))
        return 0

    print('Neue Client-Daten (Patch vom %s):' % patch_datum({'archives': jetzt}))
    for reihe in zeilen(stand['geaendert'], stand['alt'].get('archives', {})):
        print(reihe)
    for name in stand['gruppen']:
        print('  → %s: %s' % (GRUPPEN[name], GRUPPEN_TEXT[name]))
    if 'inhalt' in stand['gruppen'] or 'bilder' in stand['gruppen']:
        print('Datenlauf nötig.')
    else:
        print('Nur Grafik: kein Katalogeintrag ändert sich, kein Lauf nötig.')
    return 0


def befehl_pruefen(args) -> int:
    stand = befund(args.client)
    if stand['erste']:
        # Without a baseline nothing can be called new. A scheduler must not
        # start an hour-long run on a guess.
        return 1
    wichtig = [name for name in ('inhalt', 'bilder') if name in stand['gruppen']]
    if not wichtig:
        return 1
    if not args.leise:
        print('Neue Client-Daten – %s: %s'
              % (', '.join(GRUPPEN[name] for name in wichtig),
                 ', '.join(sorted(stand['geaendert']))))
    return 0


def befehl_stamp(args) -> int:
    stand = befund(args.client)
    print(json.dumps({'client': stand['client'], 'archives': stand['jetzt']},
                     indent=1, sort_keys=True))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('befehl', choices=('stand', 'pruefen', 'stamp'))
    parser.add_argument('--client', help='Client-Ordner mit client_gamelogic.dat')
    parser.add_argument('--setzen', action='store_true',
                        help='aktuellen Stand als erledigt speichern')
    parser.add_argument('--notiz', default='', help='Notiz zum gespeicherten Stand')
    parser.add_argument('--leise', action='store_true', help='nur den Exit-Code')
    args = parser.parse_args()
    return {'stand': befehl_stand, 'pruefen': befehl_pruefen,
            'stamp': befehl_stamp}[args.befehl](args)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as fehler:
        print('Datenlauf-Prüfung nicht möglich: %s' % fehler, file=sys.stderr)
        sys.exit(2)
