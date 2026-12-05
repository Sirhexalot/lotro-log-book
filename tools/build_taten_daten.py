#!/usr/bin/env python3
"""Build the website's deed catalogue from the game data.

`lotro-dat-exporter` is the shared builder: its catalogue CLI reads the DAT
export and writes the neutral `catalogue.json` (quests, deeds, areas, edges)
into a cache directory. The website then reads that catalogue with
`build_daten.py`. No Lua, no second deed mapping, no import from the plugin.

    python3 tools/build_taten_daten.py
    python3 tools/build_taten_daten.py --export /path/to/export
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
LORE = HAUS / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore'
CACHE = HAUS / '.cache/llb-catalogue'
SPRACHEN = ('de', 'en', 'fr')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--export', type=Path,
                        default=DATA / 'full-dat-en-de-fr-2026-11-03',
                        help='DAT export directory')
    parser.add_argument('--cache', type=Path, default=CACHE)
    args = parser.parse_args()
    if not (EXPORTER / 'lotro_dat_exporter/catalogue/__main__.py').is_file():
        raise SystemExit('catalogue builder missing: %s' % EXPORTER)
    if not args.export.is_dir():
        raise SystemExit('export missing: %s' % args.export)
    command = [sys.executable, '-m', 'lotro_dat_exporter.catalogue',
               '--export', str(args.export),
               '--enums', str(DATA / 'enums/enum-names.json'),
               '--lore', str(LORE),
               '--landblocks', str(LORE / 'landblocks.xml'),
               '--moormap', str(DATA / 'moormap/Defaults.lua'),
               '--npcs', str(DATA / 'npcs-2026-11-03'),
               '--did-positions', str(DATA / 'did-positions-2026-11-03/positions.jsonl'),
               '--placed-entities', str(DATA / 'placed-2026-11-03/raw.jsonl'),
               '--rewards', str(DATA / 'rewards-2026-11-06/rewards.json'),
               '--no-lua', '--catalogue', str(args.cache)]
    print('shared builder:', ' '.join(command))
    subprocess.run(command, cwd=str(EXPORTER), check=True)
    katalog = args.cache / 'catalogue.json'
    if not katalog.is_file():
        raise SystemExit('missing generated catalogue: %s' % katalog)
    for sprache in SPRACHEN:
        subprocess.run([sys.executable, str(HIER / 'build_daten.py'),
                        '--art', 'taten', '--sprache', sprache,
                        '--katalog', str(args.cache)], check=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
