#!/usr/bin/env python3
"""Count the blocks the reader can and cannot parse, per region.

Reads every level-0 radar block of the seven regions, runs the same record
parser as the exporter and reports: parsed blocks, blocks without a layer table
(heightfield only), other parse errors, and the names of the failures. Writes
nothing except the report on stdout.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(Path.home() / 'Developer' / 'Lotro' / 'lotro-dat-exporter'))

import build_boden  # noqa: E402
import build_live_regionen as regionen  # noqa: E402

report = {}
started = time.time()
for region in (1, 2, 3, 4, 5, 6, 14):
    blocks = regionen.radar_blocks(region)
    client = regionen.BoundedClient(region, mask_limit=4, raw_limit=8)
    ok = layerless = 0
    other = []
    try:
        for number, (by, bx) in enumerate(blocks):
            try:
                client.block(bx, by)
                ok += 1
            except ValueError as error:
                if 'no plausible layer table' in str(error):
                    layerless += 1
                else:
                    other.append({'block': f'{by}_{bx}', 'grund': str(error)})
            except Exception as error:
                other.append({'block': f'{by}_{bx}', 'grund': f'{type(error).__name__}: {error}'})
            if number and number % 2000 == 0:
                print(f'r{region} {number}/{len(blocks)} ok {ok} layerless {layerless} '
                      f'other {len(other)} {time.time() - started:.0f}s', flush=True)
    finally:
        client.close()
    report[str(region)] = {'kacheln': len(blocks), 'ok': ok, 'ohneSchichten': layerless,
                           'andere': len(other), 'andereListe': other[:20]}
    print(f'r{region}: {len(blocks)} Kacheln, {ok} lesbar, {layerless} ohne '
          f'Schichttabelle, {len(other)} andere Fehler', flush=True)
print(json.dumps({'regionen': report, 'sekunden': round(time.time() - started, 1)}, indent=1))
