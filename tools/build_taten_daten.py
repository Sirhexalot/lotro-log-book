#!/usr/bin/env python3
"""Build the website's deed data from the neutral catalogue.

`lotro-dat-exporter` is the shared builder: its catalogue CLI reads the DAT
export and writes the neutral `catalogue.json` (quests, deeds, areas, edges)
into a cache directory. A data run builds it once in step 2 with the inputs it
resolved itself (`python3 -m llb.catalogue.all`). This script then only reads
that finished catalogue and runs `build_daten.py --art taten` for the three
languages. No Lua, no second deed mapping, no import from the plugin.

    python3 tools/build_taten_daten.py
    python3 tools/build_taten_daten.py --katalog /path/to/catalogue
    python3 tools/build_taten_daten.py --neu-bauen

Without `--neu-bauen` nothing is written into the catalogue directory. A rebuild
(`--neu-bauen`) resolves the newest dated inputs the way the data run does and
refuses to replace a catalogue that is newer than those inputs: on 11.12.2026
this script replaced a 09.12. catalogue with inputs pinned to 03.11./07.12. and
the run produced 9.051 instead of 9.056 unique landscape quests.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent.parent
HAUS = Path.home()
DATA = Path.home() / 'Developer/Lotro/lotro-data'
EXPORTER = HAUS / 'Developer/Lotro/lotro-dat-exporter'
CACHE = HAUS / '.cache/llb-catalogue'
SPRACHEN = ('de', 'en', 'fr')


def katalogbauer():
    """The exporter's own input resolution, not a second list of dates here."""
    sys.path.insert(0, str(EXPORTER))
    from llb.catalogue import all as bauer
    return bauer


def eingaben_zeit(pfade: dict) -> float:
    """Newest modification time among the files a catalogue build reads."""
    zeiten = []
    for schluessel, wert in pfade.items():
        if schluessel in ('data', 'inventory', 'barters'):
            continue
        pfad = Path(wert)
        if pfad.is_file():
            zeiten.append(pfad.stat().st_mtime)
        elif pfad.is_dir():
            zeiten.extend(p.stat().st_mtime for p in pfad.rglob('*') if p.is_file())
    return max(zeiten) if zeiten else 0.0


def pruefe_neubau(katalog: Path, pfade: dict) -> None:
    """A newer catalogue is the better state; never replace it with older inputs."""
    datei = katalog / 'catalogue.json'
    if not datei.is_file():
        return
    if datei.stat().st_mtime > eingaben_zeit(pfade):
        raise SystemExit(
            'refusing to rebuild %s: the catalogue is newer than the newest input '
            'this build resolved. Leave the catalogue as it is; a data run builds it '
            'in step 2 of docs/betrieb/datenlauf.md.' % katalog)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--katalog', '--cache', dest='katalog', type=Path,
                        default=CACHE,
                        help='catalogue directory (default %s)' % CACHE)
    parser.add_argument('--export', type=Path, default=None,
                        help='quest/deed export for --neu-bauen '
                             '(default: newest full-dat-*)')
    parser.add_argument('--neu-bauen', action='store_true',
                        help='rebuild the catalogue stage from the newest inputs first')
    args = parser.parse_args(argv)
    if args.export and not args.neu_bauen:
        parser.error('--export needs --neu-bauen; without a rebuild the catalogue is read')
    katalog = args.katalog
    datei = katalog / 'catalogue.json'
    if args.neu_bauen:
        if not (EXPORTER / 'llb/catalogue/__main__.py').is_file():
            raise SystemExit('catalogue builder missing: %s' % EXPORTER)
        if not DATA.is_dir():
            raise SystemExit('data directory missing: %s' % DATA)
        bauer = katalogbauer()
        pfade = bauer.eingaben(DATA, args.export)
        pruefe_neubau(katalog, pfade)
        command = [sys.executable, '-m', 'llb.catalogue',
                   *bauer.catalogue_args(pfade), '--catalogue', str(katalog)]
        print('shared builder:', ' '.join(command))
        subprocess.run(command, cwd=str(EXPORTER), check=True)
    if not datei.is_file():
        raise SystemExit('missing catalogue: %s\nbuild it with `cd %s && '
                         'python3 -m llb.catalogue.all` (step 2 of '
                         'docs/betrieb/datenlauf.md)' % (datei, EXPORTER))
    print('catalogue:', katalog)
    for sprache in SPRACHEN:
        subprocess.run([sys.executable, str(HIER / 'build_daten.py'),
                        '--art', 'taten', '--sprache', sprache,
                        '--katalog', str(katalog)], check=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
