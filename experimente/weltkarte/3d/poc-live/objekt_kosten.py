#!/usr/bin/env python3
"""Measure what native object textures and the LOD/cull rule would cost.

Reads the already built object package (no export, no DAT read) and writes
``objekt-kosten.json`` and ``objekt-kosten.md`` next to the PoC package:

- per region: used meshes, unique materials/textures, the current WebP and
  array cost against the client's native DXT/RGBA size;
- Bree 7x7 blocks: the cull and stage-switch distances of the real
  placements at 1080 px, including the 6.1-unit threshold;
- the textures of the meshes that survive at 3 / 6.1 / 8 units.

    python3 experimente/weltkarte/3d/poc-live/objekt_kosten.py
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

OBJEKTE = Path.home() / '.cache/llb-weltkarte-3d/objekte'
WELT = Path.home() / '.cache/llb-weltkarte-3d/welt/objekte'
AUS = Path.home() / '.cache/llb-weltkarte-poc-live'
HOEHE = 1080
FOV = 2 * math.tan(math.radians(45) / 2)


def native_index():
    """webp file name -> {original, bytes, dateiBytes}."""
    data = json.loads((OBJEKTE / 'manifest-texturen.json').read_text())
    return {e['albedo']['datei']: e['albedo'] for e in data.values()
            if (e.get('albedo') or {}).get('datei')}


def texture_costs(alb):
    w, h = alb.get('original') or [0, 0]
    if w < 4 or h < 4:
        return 0, 0
    dxt = alb.get('bytes', 0) * 4 / 3
    rgba = w * h * 4 * 4 / 3
    return dxt, rgba


def region_costs():
    index = native_index()
    rows = []
    for region_dir in sorted(WELT.glob('r*')):
        region = int(region_dir.name[1:])
        if not (WELT / f'pool-{region}.json').is_file():
            continue
        pool = json.loads((WELT / f'pool-{region}.json').read_text())
        meshes = pool['meshes']
        materialien = pool['materialien']
        texturen = pool['texturen']
        gebraucht = set()
        for block_path in region_dir.glob('*.json'):
            block = json.loads(block_path.read_text())
            for row in block['objekte']:
                mesh_index = row[2]
                if not 0 <= mesh_index < len(meshes):
                    continue
                mesh = meshes[mesh_index]
                if not mesh['st']:
                    continue
                gebraucht.add(mesh['id'])
        # textures used by the drawn stages of those meshes
        tex_ids = set()
        for mesh_id in gebraucht:
            mesh = next(m for m in meshes if m['id'] == mesh_id)
            for stage in mesh['st']:
                for slot in stage['s']:
                    mi = slot[0]
                    if 0 <= mi < len(materialien):
                        ti = materialien[mi]['t']
                        if 0 < ti < len(texturen):
                            tex_ids.add(texturen[ti].split('.')[0] + '.webp')
        dxt = rgba = webp = 0
        for name in tex_ids:
            alb = index.get(name)
            if not alb:
                continue
            d, r = texture_costs(alb)
            dxt += d; rgba += r; webp += alb.get('dateiBytes', 0)
        rows.append({'region': region, 'meshes': len(gebraucht),
                     'texturen': len(tex_ids), 'webpBytes': webp,
                     'dxtBytes': dxt, 'rgbaBytes': rgba})
    return rows


def bree_lod():
    pool = json.loads((WELT / 'pool-1.json').read_text())
    meshes = pool['meshes']
    materialien = pool['materialien']
    texturen = pool['texturen']
    index = native_index()
    objekte = []
    for by in range(115, 122):
        for bx in range(116, 123):
            path = WELT / 'r1' / f'{by}_{bx}.json'
            if not path.is_file():
                continue
            block = json.loads(path.read_text())
            for row in block['objekte']:
                if row[0] not in (0, 1, 2):
                    continue
                mesh_index = row[2]
                if not 0 <= mesh_index < len(meshes):
                    continue
                mesh = meshes[mesh_index]
                if not mesh['st']:
                    continue
                objekte.append((row, mesh))
    ergebnis = {'objekte': len(objekte)}
    for abstand in (3.0, 6.1, 8.0):
        schluessel = f'{abstand:.1f}'
        sichtbar = 0
        cull = 0
        stufen = [0, 0, 0, 0, 0, 0, 0, 0]
        dreiecke = 0
        tex = set()
        for row, mesh in objekte:
            st = mesh['st']
            # finest stage whose range still covers this distance
            gewaehlt = None
            for i, stage in enumerate(st):
                if stage['d'] * HOEHE / (FOV * 1.0) >= abstand:
                    gewaehlt = i
                    break
            if gewaehlt is None:
                cull += 1
                continue
            sichtbar += 1
            stufen[gewaehlt] += 1
            for slot in st[gewaehlt]['s']:
                mi = slot[0]
                dreiecke += slot[4] / 3
                if 0 <= mi < len(materialien):
                    ti = materialien[mi]['t']
                    if 0 < ti < len(texturen):
                        tex.add(texturen[ti].split('.')[0] + '.webp')
        dxt = rgba = webp = 0
        for name in tex:
            alb = index.get(name)
            if not alb:
                continue
            d, r = texture_costs(alb)
            dxt += d; rgba += r; webp += alb.get('dateiBytes', 0)
        ergebnis[schluessel] = {'sichtbar': sichtbar, 'ausgeblendet': cull,
                            'stufen': stufen, 'dreiecke': int(dreiecke),
                            'texturen': len(tex), 'dxtBytes': dxt,
                            'rgbaBytes': rgba, 'webpBytes': webp}
    # cull distances of the coarsest stage per placement (the cull threshold)
    culls = []
    for row, mesh in objekte:
        d = mesh['st'][-1]['d'] * HOEHE / (FOV * 1.0)
        culls.append(d)
    culls.sort()
    ergebnis['cullAbstand'] = {
        'p10': culls[int(len(culls) * .1)], 'median': culls[len(culls) // 2],
        'p90': culls[int(len(culls) * .9)], 'max': culls[-1], 'min': culls[0]}
    return ergebnis


def main():
    regionen = region_costs()
    bree = bree_lod()
    werte = {'hoehe': HOEHE, 'fovFaktor': FOV, 'regionen': regionen, 'bree': bree,
             'namensluecke': {'gesamt': 6683, 'treewall': 1348,
                              'artOhneTree': 4878, 'pluralTrees': 457}}
    (AUS / 'objekt-kosten.json').write_text(json.dumps(werte, indent=1))
    mb = lambda n: n / 1024 / 1024
    zeilen = ['# Objektkosten (aus dem gebauten Atlas-Paket)', '',
              '| Region | Meshes | Texturen | WebP heute | DXT nativ (mips) | RGBA nativ (mips) |',
              '| --- | ---: | ---: | ---: | ---: | ---: |']
    for row in regionen:
        zeilen.append(f"| {row['region']} | {row['meshes']} | {row['texturen']} | "
                      f"{mb(row['webpBytes']):.1f} MiB | {mb(row['dxtBytes']):.0f} MiB | "
                      f"{mb(row['rgbaBytes']):.0f} MiB |")
    zeilen += ['', 'Bree 7×7, 1080 px:', '',
               '| Abstand | sichtbar | ausgeblendet | L0 | L1 | L2 | Dreiecke | Texturen | DXT nativ |',
               '| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for d in ('3.0', '6.1', '8.0'):
        b = bree[d]
        zeilen.append(f"| {d} | {b['sichtbar']} | {b['ausgeblendet']} | {b['stufen'][0]} | "
                      f"{b['stufen'][1]} | {b['stufen'][2]} | {b['dreiecke']:,} | {b['texturen']} | "
                      f"{mb(b['dxtBytes']):.0f} MiB |")
    c = bree['cullAbstand']
    zeilen += ['', f"Cull-Abstand der kleinsten Stufe: min {c['min']:.2f}, "
                   f"p10 {c['p10']:.2f}, Median {c['median']:.2f}, p90 {c['p90']:.2f}, "
                   f"max {c['max']:.2f} Einheiten."]
    (AUS / 'objekt-kosten.md').write_text('\n'.join(zeilen) + '\n')
    print('\n'.join(zeilen))


if __name__ == '__main__':
    main()
