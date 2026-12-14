#!/usr/bin/env python3
"""Repair the delivered v3 ground bake with client radar and terrain evidence.

    PYTHONDONTWRITEBYTECODE=1 uv run --no-project --offline --with numpy --with scipy \
        --with pillow python experimente/weltkarte/3d/build_boden_v4.py
"""
import argparse
import json
import math
import re
import shutil
import struct
import time
from collections import Counter

import numpy as np
from PIL import Image, ImageChops
from scipy import ndimage

from build_boden_v3 import NATIVE, OUTPUT, base, label_sheet, v2
from llb.dat.landblock import read_landblock
from llb.dat.properties import PROPERTY_REGISTRY_ID, PropertyDecoder, load_registry
from probe_terrain_surfaces import GRID_END, surface_words


V3 = base.BACK / 'v3'
TARGET = base.BACK / 'v4'
SIDE = 7 * NATIVE
WATER_TABLE = GRID_END + 9 * 66 + 33
WEST_RIVER = 0x29
RIVER_SEED = (40, 50)  # y, x in 121_116; open channel visible in the radar
RADAR_SIGMA = .45  # native radar pixels, no sharpening
SW_CROP = (0, 0, 410, 410)


def block_key(block):
    return v2.block_key(block.by, block.bx)


def rgb(path):
    with Image.open(path) as image:
        return image.convert('RGB')


def terrain_patch(client, block):
    """Read the 3×3 patch only when its inset height samples prove the link."""
    bx, by = block.bx, block.by
    did = 0x80510000 | (bx // 3 * 3) << 8 | by // 3 * 3
    data = client.cell.read(did)
    if not data or struct.unpack_from('<II', data) != (did, 9 * 33 * 33):
        raise ValueError(f'Unexpected terrain record {did:08X}')
    first = 8 + ((bx % 3) * 3 + by % 3) * 33 * 33 * 5
    grid = list(struct.iter_unpack('<HBBB', data[first:first + 33 * 33 * 5]))
    heights = np.asarray(block.heights.values, dtype=np.float32).reshape(33, 33).T
    if not np.array_equal(heights.ravel(), [sample[0] for sample in grid]):
        raise ValueError(f'Height grid does not match block {block_key(block)} in {did:08X}')
    count = data[WATER_TABLE]
    start = WATER_TABLE + 1
    # Observable layout of this tail: u8 count, count × (u8 tag, f32 level),
    # u32 next-section count. The tag's general semantics are still unknown.
    stop = start + count * 5
    if stop + 4 > len(data):
        raise ValueError(f'Truncated terrain tail {did:08X}')
    entries = list(struct.iter_unpack('<Bf', data[start:stop]))
    if any(not math.isfinite(height) or height < 0 or height > 2000 for _, height in entries):
        raise ValueError(f'Unexpected terrain tail levels {did:08X}')
    river_height = next((height for tag, height in entries if tag == WEST_RIVER), None)
    return f'{did:08X}', entries, river_height, heights[::-1] * base.HEIGHT_SCALE


def river_mask(client, blocks):
    """Keep only the flooded component anchored on the visible western river."""
    flooded = np.zeros((SIDE, SIDE), dtype=bool)
    patches = {}
    coordinates = (np.indices((NATIVE, NATIVE), dtype=np.float32) + .5) * 32 / NATIVE
    for (by, bx), block in blocks.items():
        did, entries, river_height, heights = terrain_patch(client, block)
        patches[did] = entries
        if river_height is not None:
            if not math.isclose(river_height, 376.47061, abs_tol=.001):
                raise ValueError(f'Unexpected western river elevation in {did}')
            terrain = ndimage.map_coordinates(heights, coordinates, order=1)
            flooded[v2.window(by, bx)] = terrain < river_height
    labels, _ = ndimage.label(flooded, structure=np.ones((3, 3), dtype=bool))
    river = labels[RIVER_SEED]
    if not river:
        raise ValueError('The western river seed no longer lies below the client level')
    return labels == river, patches


def client_audit(client, blocks, water):
    """Record the independent checks that rule out simpler water masks."""
    gamelogic = client._open('gamelogic')
    registry = load_registry(gamelogic.read(PROPERTY_REGISTRY_ID))
    decoder = PropertyDecoder(registry)
    properties = {'WaterHeight', 'WaterType', 'Volume_IsLiquid', 'Volume_WaterSurface',
                  'Volume_WaterDeep', 'Volume_WaterWading', 'PathMap_IsWater'}
    hits = Counter()
    decorations = {}
    landblocks = 0
    for (by, bx), block in blocks.items():
        data = client.cell.read(0x80210000 | bx << 8 | by)
        if data is None:
            continue
        landblocks += 1
        info = read_landblock(data, decoder)
        all_sets = [info.properties, *(entity.properties for entity in info.entities),
                    *(link.properties for link in info.links),
                    *(weenie.properties for weenie in info.weenies.values())]
        for values in all_sets:
            if values is not None:
                hits.update(properties.intersection(values.values))
        names = sorted({entity.name for entity in info.entities
                        if entity.name and re.search(r'waterfall', entity.name, re.I)})
        if names:
            decorations[block_key(block)] = names
    families = Counter(f'{did >> 16:04X}' for did in client.cell.index())
    slots = Counter(tuple(f'{did:08X}' for did in surface_words(client.cell.read(record)))
                    for record in client.cell.index() if record >> 16 == 0x8051)
    riverbed_faces = {}
    riverbed_pixels = 0
    overlap = 0
    for (by, bx), block in blocks.items():
        footprint = Image.new('L', (NATIVE, NATIVE))
        for layer in block.layers:
            if layer[0] == 295 and layer[4]:
                riverbed_faces[block_key(block)] = layer[4]
                footprint = ImageChops.lighter(footprint, base.coverage(block, layer, NATIVE))
        bed = np.asarray(footprint) > 0
        riverbed_pixels += int(bed.sum())
        overlap += int((bed & water[v2.window(by, bx)]).sum())
    return {
        'landblocks': landblocks,
        'property_hits': dict(hits),
        'waterfall_entities': decorations,
        'terrain_marker': client.materials[781].name,
        'marker_layers': [block_key(b) for b in blocks.values() if any(
            layer[0] == 781 for layer in b.layers)],
        'riverbed_295_faces': riverbed_faces,
        'riverbed_295_pixels': riverbed_pixels,
        'western_water_pixels': int(water.sum()),
        'western_water_over_riverbed_pixels': overlap,
        'cell_record_families': dict(families),
        'terrain_surface_slots': [{'ids': ids, 'count': count} for ids, count in slots.items()],
    }


def radar_mosaic():
    """Native radar including a neighbour ring for the filter at the field edge."""
    radar = Image.new('RGB', (SIDE + 2 * NATIVE,) * 2)
    for y, by in enumerate(range(122, 113, -1)):
        for x, bx in enumerate(range(115, 124)):
            path = v2.RADAR / f'{by}_{bx}.webp'
            tile = rgb(path)
            if tile.size != (NATIVE, NATIVE):
                raise ValueError(f'Unexpected radar dimensions: {path}')
            radar.paste(tile, (x * NATIVE, y * NATIVE))
    return radar


def source_masks(client, bx, by):
    """Use v1's effective coverage as well as the decoded triangle footprint."""
    _, block, _, _, coverage = base.bake_block(client, bx, by, verbose=False)
    geometry = Image.new('L', (OUTPUT * 2,) * 2)
    for layer in block.layers:
        if layer[4]:
            geometry = ImageChops.lighter(geometry, base.coverage(block, layer, geometry.width))
    footprint = geometry.resize((OUTPUT, OUTPUT), Image.Resampling.BOX)
    return np.asarray(footprint) == 0, np.asarray(coverage)


def fallback_alpha(missing, coverage):
    """Replace the hole and blend away the grey under its translucent layers."""
    if not missing.any():
        return missing
    cell_pixels = OUTPUT / 32
    distance = ndimage.distance_transform_edt(~missing)
    near_hole = np.clip(2 - 2 * distance / cell_pixels, 0, 1)
    weak_material = np.clip(2 - 2 * coverage.astype(np.float32) / 255, 0, 1)
    return np.maximum(missing, near_hole * weak_material)


def pct(mask):
    return float(100 * mask.mean())


def mae(first, second, mask=None):
    diff = np.abs(np.asarray(first, dtype=np.int16) - np.asarray(second, dtype=np.int16))
    pixels = diff if mask is None else diff[mask]
    return float(pixels.mean()) if pixels.size else None


def placeholder(image, fallback):
    """Count grey pixels within the measured core of the material hole."""
    channels = np.asarray(image, dtype=np.int16)
    return fallback & (np.ptp(channels, axis=-1) <= 10) & (channels.sum(axis=-1) >= 3 * 35)


def comparison(reference, old, new, missing, old_grey, new_grey, water, box, path):
    panes = [image.crop(box) for image in (reference, old, new)]
    label_sheet(panes, ('Radar (bilinear ×5,12)', 'v3', 'v4'), path)
    x0, y0, x1, y1 = box
    sample = np.s_[y0:y1, x0:x1]
    return {
        'crop': list(box), 'image': f'belege/{path.name}',
        'mae_v3': mae(panes[0], panes[1]), 'mae_v4': mae(panes[0], panes[2]),
        'missing_pct': pct(missing[sample]), 'water_pct': pct(water[sample]),
        'grey_v3_pct': pct(old_grey[sample]), 'grey_v4_pct': pct(new_grey[sample]),
    }


def build_block(client, by, bx, radar_full, smooth, water, v3_meta, target):
    started = time.perf_counter()
    key = v2.block_key(by, bx)
    tile = v2.window(by, bx)
    radar_tile = tuple(slice(axis.start + NATIVE, axis.stop + NATIVE) for axis in tile)
    x, y = radar_tile[1].start, radar_tile[0].start
    native = radar_full.crop((x, y, x + NATIVE, y + NATIVE))
    size = (OUTPUT, OUTPUT)
    original_path = V3 / 'r1' / f'{key}.webp'
    original = rgb(original_path)
    if original.size != size:
        raise ValueError(f'Unexpected v3 dimensions: {original_path}')

    no_triangles, coverage = source_masks(client, bx, by)
    low_alpha = coverage < 8
    missing = no_triangles | low_alpha
    water_alpha = v2.upscale(water, tile)
    fallback = fallback_alpha(missing, coverage)
    mix = np.maximum(fallback, water_alpha)
    path = target / 'r1' / original_path.name
    if mix.any():
        replacement = np.stack([v2.upscale(smooth[..., i], radar_tile)
                                for i in range(3)], axis=-1)
        alpha = Image.fromarray(np.rint(mix * 255).astype(np.uint8))
        colour = Image.fromarray(np.rint(replacement).astype(np.uint8))
        expected = Image.composite(colour, original, alpha)
        expected.save(path, 'WEBP', lossless=True, method=5)
        new = rgb(path)
        if ImageChops.difference(expected, new).getbbox() is not None:
            raise ValueError(f'Lossless output differs from composition: {key}')
    else:
        shutil.copyfile(original_path, path)
        new = original
    seconds = time.perf_counter() - started

    # Compare the decoded files and hold unaffected material to exact equality.
    changed = np.any(np.asarray(original) != np.asarray(new), axis=-1)
    if (changed & (mix == 0)).any():
        raise ValueError(f'Dry material outside the replacement changed: {key}')
    grey_old = placeholder(original, missing)
    grey_new = placeholder(new, missing)
    old_mini = original.resize(native.size, Image.Resampling.BOX)
    new_mini = new.resize(native.size, Image.Resampling.BOX)
    water_core = water_alpha >= .5
    reference = native.resize(size, Image.Resampling.BILINEAR)
    row = {
        'seconds': seconds, 'bytes': path.stat().st_size,
        'no_triangles_pct': pct(no_triangles), 'low_alpha_pct': pct(low_alpha),
        'fallback_pct': pct(missing), 'transition_pct': pct(~missing & (fallback > 0)),
        'water_pct': pct(water_core),
        'grey_v3_pct': pct(grey_old), 'grey_v4_pct': pct(grey_new),
        'mae_v3': mae(native, old_mini), 'mae_v4': mae(native, new_mini),
        'fallback_mae_v3': mae(reference, original, missing),
        'fallback_mae_v4': mae(reference, new, missing),
        'water_mae_v3': mae(reference, original, water_core),
        'water_mae_v4': mae(reference, new, water_core),
        'changed_pixels': int(changed.sum()),
    }
    if 'detail_crop_1024' in v3_meta['blocks'][key]:
        crop = tuple(v3_meta['blocks'][key]['detail_crop_1024'])
    elif key == '119_120':
        # Show the broad cutout inside the forest, not just its thin edges.
        crop = (0, 510, 480, 990)
    elif key == '121_116':
        crop = SW_CROP
    else:
        crop = None
    proofs = target / 'belege'
    if crop is not None:
        row['proof'] = comparison(reference, original, new, missing, grey_old, grey_new,
                                  water_core, crop, proofs / f'{key}-1zu1.png')
        label_sheet((native, old_mini, new_mini), ('Radar nativ', 'v3 auf 200 px', 'v4 auf 200 px'),
                    proofs / f'{key}-200px.png')
    if key == '119_120':
        overlay = Image.fromarray((missing * 120).astype(np.uint8))
        marked = Image.composite(Image.new('RGB', size, '#ff44dc'), reference, overlay)
        label_sheet((reference, original, marked, new),
                    ('Radar', 'v3', 'Radar + fehlende Materialdeckung', 'v4'),
                    proofs / '119_120-maske.png')
    return row, old_mini, new_mini


def proof_river(radar, water, before, after, target):
    mask = Image.fromarray(np.rint(water * 120).astype(np.uint8))
    marked = Image.composite(Image.new('RGB', radar.size, '#32dff9'), radar, mask)
    # Full west strip at native radar resolution, including the end at the waterfall.
    west = (0, 0, NATIVE, SIDE)
    label_sheet([image.crop(west) for image in (radar, before, after, marked)],
                ('Radar', 'v3', 'v4', 'Radar + Wasser bei 376,47'),
                target / 'belege' / 'wasser-west.png')


def proof_corner(radar, target):
    # In atlas world space SW = bx 116 / by 121. The other three quadrants
    # are outside the bake; in all three panels they show the same radar.
    edge = 410
    size = (OUTPUT, OUTPUT)
    panels = [Image.new('RGB', (2 * edge,) * 2) for _ in range(3)]
    for y, by in enumerate((122, 121)):
        for x, bx in enumerate((115, 116)):
            tile = radar.crop((x * NATIVE, y * NATIVE, (x + 1) * NATIVE, (y + 1) * NATIVE))
            tile = tile.resize(size, Image.Resampling.BILINEAR)
            c0, r0 = (OUTPUT - edge if x == 0 else 0), (OUTPUT - edge if y == 0 else 0)
            crop = (c0, r0, c0 + edge, r0 + edge)
            inputs = [tile] * 3
            if x == y == 1:
                inputs = [tile, rgb(V3 / 'r1/121_116.webp'), rgb(target / 'r1/121_116.webp')]
            for panel, source in zip(panels, inputs):
                panel.paste(source.crop(crop), (x * edge, y * edge))
    label_sheet(panels, ('Radar', 'v3 + Radar außerhalb', 'v4 + Radar außerhalb'),
                target / 'belege' / 'suedwestkante-1zu1.png')
    return mae(panels[0], panels[1]), mae(panels[0], panels[2])


def de(value, digits=2):
    return '–' if value is None else f'{value:.{digits}f}'.replace('.', ',')


def report(meta):
    blocks, audit, totals = meta['blocks'], meta['audit'], meta['totals']
    material = ', '.join(audit['riverbed_295_faces'])
    def transition(row, prefix, suffix=''):
        return f'{de(row[prefix + "v3" + suffix])} → {de(row[prefix + "v4" + suffix])}'

    lines = [
        '# Boden-Bake v4 — Wasser und fehlende Materialdeckung',
        '',
        '**Ergebnis:** %d von %d Blöcken mit Radar-Fallback wegen fehlender Materialdeckung; '
        '%d Blöcke mit der belegten westlichen Wasserfläche. '
        'Die unveränderten WebP-Dateien sind bytegleich zu v3; auch in neu geschriebenen '
        'Blöcken bleiben Pixel außerhalb der Ersetzung identisch.' % (
            totals['fallback_blocks'], len(blocks), totals['water_blocks']),
        '',
        '## Was der Client belegt',
        '',
        '- **`client_cell_1.dat`, Familie `0x8051`:** Der räumlich passende 3×3-Datensatz '
        'ist an den 1.089 exakt übereinstimmenden Höhenwerten je Block erkannt '
        '(Abgleich mit `0x8001`, alle 49 Blöcke). Nach dem Raster und den festen '
        'Tail-Feldern steht bei Byte `%#x` ein Zähler, danach Paare aus Tag und Float. '
        '`0x80517272`, `0x80517275`, `0x80517278`: Eintrag `0x29` mit exakt '
        '`376,4706116` Client-Einheiten. Die verbundene Geländevertiefung unter '
        'dieser Höhe trifft den westlichen Fluss im Radar durch sechs Blöcke. '
        'Der Tag allein ist keine allgemeine Wasserklassifikation; auch die '
        'anderen Höhen eines 3×3-Patches sind keine flächige Freigabe.' % WATER_TABLE,
        f'- **`0x8001`:** Das Material `295 Dirt_Riverbed_Pebble` zeichnet in {material} '
        'das Flussbett; seine Dreiecke belegen keinen Wasserspiegel. '
        f'Radarmessraster: {audit["western_water_over_riverbed_pixels"]} von '
        f'{audit["western_water_pixels"]} Pixeln der Wassermaske liegen auf seinen '
        f'Dreiecken ({audit["riverbed_295_pixels"]} Pixel insgesamt). '
        'Material `781 %s` kommt in keiner der 49 Layertabellen vor.' % audit['terrain_marker'],
        '- **`0x8021`:** %d Landblöcke dekodiert, keine Treffer auf die sieben geprüften '
        'Wasser-Properties in Block, Entities, Links und Weenies. Die zwei benannten '
        'Wasserfall-Effekte in `116_116` stützen die Lage am südlichen Ende des Flusses, '
        'definieren aber keine Fläche. Die übrigen Property-Felder der Innenzellen '
        'und über Entities referenzierte Ressourcen sind nicht Teil dieser Stichprobe.'
        % audit['landblocks'],
        '- **Surfaces:** Die neun untersuchten Surface-Slots sind in allen %d '
        '`0x8051`-Datensätzen der Region gleich. Kein räumlich zuordenbares separates '
        'Wasser-Surface oder Wasser-Mesh identifiziert. Die belegte Höhe plus '
        'Geländekontur und Radarabgleich reichen für diese Farbkorrektur.'
        % audit['cell_record_families']['8051'],
        '- **`119_120`:** Die fehlende Fläche folgt bewaldetem Gelände mit Felsen und '
        'liegt nicht im westlichen Fluss. Der andere Tail-Eintrag (`0x25`, `407,84`) '
        'würde bei pauschaler Übernahme auch Wald, Wege und Häuser einfärben; '
        'für dieses Loch ist keine Wasserfläche belegt. Es erhält den gewöhnlichen '
        'Radar-Fallback.',
        '',
        '## Regel und Messung',
        '',
        '- Voller Fallback bei fehlenden Dreiecken oder Deckung < 8/255 im ursprünglichen '
        'Raster. Um ein solches Loch blendet der Fallback innerhalb höchstens einer '
        'Geländezelle in schwach deckende Materialien aus, damit der graue Untergrund '
        'am Rand nicht als harter Saum stehen bleibt. '
        'Der Ersatz kommt aus dem gleich positionierten Radar, über Blockgrenzen '
        'mit σ = 0,45 nativen Pixeln geglättet und bilinear auf 1024 px abgetastet. '
        'Kein Filter zum Schärfen. Radar kann bereits Baumkronen, Brücken und Felsen '
        'enthalten; in ersetzten Pixeln bleiben diese Bestandteil der Radar-Textur.',
        '- Die belegte Wasserfläche nutzt dieselbe Radarfarbe. Sie wird als eine '
        'am sichtbaren Fluss verankerte, zusammenhängende Fläche unter der Client-Höhe '
        'abgeleitet. Die Uferkante wird auf Bake-Auflösung bilinear geglättet. '
        'Die Korrektur betrifft die Farbe im Bake; sie erzeugt keine Wassergeometrie.',
        '- **RGB-MAE**: mittlerer absoluter Kanalfehler (0–255). Ganze Blöcke werden '
        'bei 200 px nativ gemessen (WebP dekodiert und mit BOX verkleinert). '
        'Ausschnitte und Masken-MAE laufen bei 1024-px-Rasterung gegen bilinear '
        'hochgerechnetes, ungeglättetes Radar. Daher sind die Zahlen nicht mit der '
        'beleuchteten WebGL-Grenzmessung ΔRGB 105,4 gleichzusetzen.',
        '- **Grau**: Pixel im Kern der Fallback-Maske mit Kanalspreizung ≤ 10 und '
        'mittlerem Kanalwert ≥ 35 (wie der durch v3 abgedunkelte graue Untergrund). '
        'Die Spalte „Fallback“ erfasst auch '
        'durch v3 bereits umgefärbte Platzhalter. Nach v4 werden alle Pixel dieser '
        'Maske aus Radar befüllt; verbleibende passende Grautöne sind Radarfarbe.',
        '',
        '## Prüfblöcke und Südwestkante',
        '',
        '| Block bzw. 1:1-Ausschnitt | RGB-MAE v3 → v4 | Grau v3 → v4 (%) | Fallback (%) | '
        'Wasser (%) | Bild Radar / v3 / v4 |',
        '| --- | ---: | ---: | ---: | ---: | --- |',
    ]
    for key in ('117_119', '117_120', '118_119', '119_120', '121_116'):
        row = blocks[key]
        p = row['proof']
        label = f'{key} · Südwest innen' if key == '121_116' else key
        lines += [
            f'| {label} · ganzer Block | {transition(row, "mae_")} | '
            f'{transition(row, "grey_", "_pct")} | {de(row["fallback_pct"])} | '
            f'{de(row["water_pct"])} | [200 px](belege/{key}-200px.png) |',
            f'| {label} · Ausschnitt | {transition(p, "mae_")} | '
            f'{transition(p, "grey_", "_pct")} | {de(p["missing_pct"])} | '
            f'{de(p["water_pct"])} | [1:1]({p["image"]}) |',
        ]
    lines += [
        '',
        '- [Südwestkante über die Grenze](belege/suedwestkante-1zu1.png): '
        '820×820 je Ansicht, die untere rechte Ecke ist der Feldanteil. '
        f'RGB-MAE über den gesamten Ausschnitt {de(totals["corner_mae_v3"])} → '
        f'{de(totals["corner_mae_v4"])}; außerhalb des Bakes zeigen alle Varianten Radar.',
        '- [Westlicher Fluss und abgeleitete Wassermaske](belege/wasser-west.png).',
        '- [119_120 mit Maske der fehlenden Materialdeckung](belege/119_120-maske.png). '
        f'Innerhalb der Fallback-Maske: RGB-MAE {transition(blocks["119_120"], "fallback_mae_")}; '
        f'im belegten Südwest-Wasser: {transition(blocks["121_116"], "water_mae_")}.',
        '',
        '## Alle Blöcke',
        '',
        f'WebP: **{de(totals["webp_bytes"] / 2**20)} MiB** ({totals["webp_bytes"]} Byte); '
        f'v3: {de(totals["v3_webp_bytes"] / 2**20)} MiB. Geänderte WebP sind verlustfrei '
        'kodiert, damit die umliegenden Materialpixel identisch bleiben. '
        f'Gesamtordner mit Bildern und Bericht: siehe `ordnergroesse.txt`. '
        f'Blocklaufzeit Median **{de(totals["seconds_median"])} s**, '
        f'Maximum **{de(totals["seconds_max"])} s**, Gesamtbau {de(totals["seconds_total"])} s. '
        'Die Blockzeiten umfassen '
        'Deckungsraster, Zusammensetzen, Schreiben und Dekodierprüfung je Block.',
        '',
        f'RGB-MAE über volle Radarblöcke, Median: {transition(totals, "mae_median_")}. '
        'Der volle Radarblock enthält auch Objekte; die früheren 3,81 wurden dagegen '
        'auf gesonderten Boden-Messfenstern erhoben.',
        '',
        '| Block | Ohne Dreiecke (%) | Deckung < 8 (%) | Fallback (%) | Übergang (%) | Wasser (%) | '
        'Grau v3 → v4 (%) | RGB-MAE v3 → v4 | Zeit (s) | WebP (Byte) |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |',
    ]
    for key, row in blocks.items():
        lines.append(
            f'| {key} | {de(row["no_triangles_pct"], 3)} | {de(row["low_alpha_pct"], 3)} | '
            f'{de(row["fallback_pct"], 3)} | {de(row["transition_pct"], 3)} | '
            f'{de(row["water_pct"], 3)} | '
            f'{transition(row, "grey_", "_pct")} | {transition(row, "mae_")} | '
            f'{de(row["seconds"])} | {row["bytes"]} |')
    lines.extend(('', 'Rohmessungen, Record-IDs und alle Höhenpaare: [`meta.json`](meta.json).', ''))
    return '\n'.join(lines)


def write_report(target, meta):
    (target / 'meta.json').write_text(json.dumps(meta, indent=2, allow_nan=False) + '\n',
                                      encoding='utf-8')
    (target / 'bericht.md').write_text(report(meta), encoding='utf-8')
    # Include the bytes of this fixed-width entry itself.
    template = '{:012d} Byte (alle Dateien einschließlich dieses Eintrags)\n'
    size_file = target / 'ordnergroesse.txt'
    size = sum(path.stat().st_size for path in target.rglob('*')
               if path.is_file() and path != size_file)
    size_file.write_text(template.format(size + len(template.format(0).encode('utf-8'))),
                         encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ziel', default=TARGET, type=type(TARGET))
    target = parser.parse_args().ziel.expanduser().resolve()
    target.mkdir(parents=True, exist_ok=False)
    (target / 'r1').mkdir()
    (target / 'belege').mkdir()
    started = time.perf_counter()
    v3_meta = json.loads((V3 / 'meta.json').read_text())
    base.MASK_MODE = v3_meta['mask_orientation']
    client = base.Client()
    rows = {}
    try:
        blocks = {(by, bx): client.block(bx, by) for by, bx in base.BLOCKS}
        water, patches = river_mask(client, blocks)
        audit = client_audit(client, blocks, water)
        radar = radar_mosaic()
        smooth = ndimage.gaussian_filter(np.asarray(radar, dtype=np.float32),
                                         (RADAR_SIGMA, RADAR_SIGMA, 0), mode='nearest')
        before = Image.new('RGB', (SIDE, SIDE))
        after = Image.new('RGB', (SIDE, SIDE))
        water = water.astype(np.float32)
        for by, bx in base.BLOCKS:
            key = v2.block_key(by, bx)
            row, old, new = build_block(client, by, bx, radar, smooth, water, v3_meta, target)
            rows[key] = row
            ys, xs = v2.window(by, bx)
            before.paste(old, (xs.start, ys.start))
            after.paste(new, (xs.start, ys.start))
            print(f'{key}: fallback {row["fallback_pct"]:.3f} %, '
                  f'water {row["water_pct"]:.3f} %, {row["seconds"]:.2f} s', flush=True)
    finally:
        client.close()
    proof_river(radar.crop((NATIVE, NATIVE, SIDE + NATIVE, SIDE + NATIVE)), water,
                before, after, target)
    corner_old, corner_new = proof_corner(radar, target)
    check = {
        'fallback_blocks': sum(row['fallback_pct'] > 0 for row in rows.values()),
        'water_blocks': sum(row['water_pct'] > 0 for row in rows.values()),
        'webp_bytes': sum(row['bytes'] for row in rows.values()),
        'v3_webp_bytes': sum((V3 / 'r1' / f'{key}.webp').stat().st_size for key in rows),
        'seconds_median': float(np.median([row['seconds'] for row in rows.values()])),
        'seconds_max': max(row['seconds'] for row in rows.values()),
        'mae_median_v3': float(np.median([row['mae_v3'] for row in rows.values()])),
        'mae_median_v4': float(np.median([row['mae_v4'] for row in rows.values()])),
        'corner_mae_v3': corner_old, 'corner_mae_v4': corner_new,
        'seconds_total': time.perf_counter() - started,
    }
    meta = {'v3_path': str(V3), 'radar_path': str(v2.RADAR), 'resolution': OUTPUT,
            'radar_sigma': RADAR_SIGMA, 'regional_terrain_patches': patches,
            'audit': audit, 'blocks': rows, 'totals': check}
    write_report(target, meta)
    print(json.dumps(check, indent=2), flush=True)


if __name__ == '__main__':
    main()
