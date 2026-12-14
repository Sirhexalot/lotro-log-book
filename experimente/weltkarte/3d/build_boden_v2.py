#!/usr/bin/env python3
"""Calibrate the offline ground bake against the native 200 px client radar.

uv run --no-project --with numpy --with scipy --with pillow python \
    experimente/weltkarte/3d/build_boden_v2.py
"""
import argparse
import json
import math
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

import build_boden as base


NATIVE = 200
OUTPUT = 1024
Y = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
HOLDOUT = set(base.PROOF_BLOCKS)
PLACEHOLDER_PROBE = 0x41000000
BRICK_PATCH = (117, 120)
BRICK_MID = 270
BRICK_SEED = (216, 155)


def block_key(by, bx):
    return f'{by}_{bx}'


def window(by, bx):
    return np.s_[(121 - by) * NATIVE:(122 - by) * NATIVE,
                 (bx - 116) * NATIVE:(bx - 115) * NATIVE]


def rgb(image):
    return np.asarray(image.convert('RGB'), dtype=np.float32) / 255


def linear(srgb):
    return np.where(srgb <= .04045, srgb / 12.92, ((srgb + .055) / 1.055) ** 2.4)


def srgb(light):
    return np.where(light <= .0031308, 12.92 * light, 1.055 * light ** (1 / 2.4) - .055)


def photometric(image, mode, parameter):
    if mode == 'sRGB gain':
        return image * parameter
    if mode == 'linear exposure':
        return srgb(linear(image) * parameter)
    if mode == 'sRGB power':
        return image ** parameter
    raise ValueError(mode)


def filtered(values, weights, sigma):
    blur = ndimage.gaussian_filter(weights, sigma, mode='nearest')
    return ndimage.gaussian_filter(values * weights, sigma, mode='nearest') / np.maximum(blur, 1e-6)


def texture_audit(client, inputs):
    placeholder = np.asarray(client.decoded(PLACEHOLDER_PROBE))
    mids = {layer[0] for _, block, *_ in inputs.values() for layer in block.layers if layer[4]}
    selected = {mid: client.first_mip(client.materials[mid]) for mid in sorted(mids)}
    return selected, {
        'tested_mid_count': len(mids),
        'missing_mids': [mid for mid, did in selected.items() if did is None],
        'placeholder_mids': [mid for mid, did in selected.items() if did == PLACEHOLDER_PROBE],
        'placeholder_surface': {'id': f'{PLACEHOLDER_PROBE:08X}', 'shape': list(placeholder.shape),
                                'channel_peaks': placeholder.max(axis=(0, 1)).tolist()},
    }


def output_image(values, valid=None):
    pixels = np.rint(np.clip(values, 0, 1) * 255).astype(np.uint8)
    image = Image.fromarray(pixels)
    if valid is not None and not valid.all():
        image.putalpha(Image.fromarray(valid.astype(np.uint8) * 255))
    return image


def contact_sheet(images, filename, detail=False):
    size = images[0].width
    sheet = Image.new('RGB', (3 * size + 8, size + 22), '#ddd')
    draw = ImageDraw.Draw(sheet)
    radar_label = 'Radar (Ausschnitt hochgerechnet)' if detail else 'Radar (200 px nativ)'
    for i, (image, label) in enumerate(zip(images, (radar_label, 'Bake alt', 'Bake neu'))):
        x = i * (size + 4)
        sheet.paste(image.convert('RGB'), (x, 0), image.getchannel('A') if 'A' in image.mode else None)
        draw.text((x + 4, size + 3), label, fill='black')
    sheet.save(filename)


def metrics(candidate, radar, mask):
    luminance = candidate @ Y
    target = radar @ Y
    high = luminance - ndimage.gaussian_filter(luminance, 2)
    p10, p90 = np.percentile(luminance[mask], [10, 90])
    return {
        'rgb_mae': float(255 * np.abs(candidate[mask] - radar[mask]).mean()),
        'rgb_mean_bias': (255 * (candidate[mask] - radar[mask]).mean(axis=0)).tolist(),
        'luma_mean': float(255 * luminance[mask].mean()),
        'luma_diff_percent': float(100 * (luminance[mask].mean() / target[mask].mean() - 1)),
        'luma_p90_p10': float(255 * (p90 - p10)),
        'highpass_rms': float(255 * np.sqrt(np.square(high[mask]).mean())),
        'spatial_luma_r': float(np.corrcoef(luminance[mask], target[mask])[0, 1]),
    }


def microtexture(old, new, mask):
    """Compare local contrast in log luma at a scale below one radar texel."""
    weight = np.asarray(Image.fromarray(mask).resize((OUTPUT, OUTPUT), Image.Resampling.NEAREST))
    highpasses = []
    for image in (old, new):
        light = np.log(np.maximum(rgb(image) @ Y, 1 / 255))
        highpasses.append((light - ndimage.gaussian_filter(light, 1.5))[weight])
    before, after = highpasses
    return {'r': float(np.corrcoef(before, after)[0, 1]),
            'rms_ratio': float(np.linalg.norm(after) / np.linalg.norm(before))}


def residual_calibration(candidate, radar, calibration, training):
    """Fit smooth exposure and chroma gains on the disjoint calibration grid."""
    weight = calibration.astype(np.float32)
    candidate_y = candidate @ Y
    radar_y = radar @ Y
    trial_y = candidate_y[training]
    target_y = radar_y[training]
    best = None
    light_trials = []
    for sigma in (0, 5, 8, 12, 24):
        if sigma:
            support = ndimage.gaussian_filter(weight, sigma)
            numerator = filtered(radar_y, weight, sigma)
            denominator = filtered(candidate_y, weight, sigma)
            light = np.ones_like(candidate_y)
            np.divide(numerator, denominator, where=(support > 1e-5) & (denominator > 0),
                      out=light)
            light = np.exp(np.minimum(support / .08, 1) * np.log(np.clip(light, .5, 2)))
        else:
            light = np.ones_like(candidate_y)
        estimate = np.minimum(trial_y * light[training], 1)
        error = float(np.abs(estimate - target_y).mean() * 255)
        light_trials.append({'sigma': sigma, 'training_luma_mae': error})
        if best is None or error < best[0]:
            best = error, sigma, light
    _, light_sigma, light = best

    source_colour = candidate / np.maximum(candidate_y[..., None], 1 / 255)
    target_colour = radar / np.maximum(radar_y[..., None], 1 / 255)
    global_balance = target_colour[calibration].mean(axis=0) / source_colour[calibration].mean(axis=0)
    best = None
    chroma_trials = []
    for mode in ('neutral', 'global', 'local'):
        if mode == 'local':
            sigma = 24
            support = ndimage.gaussian_filter(weight, sigma)
            balance = np.empty_like(candidate)
            for channel in range(3):
                numerator = filtered(target_colour[..., channel], weight, sigma)
                denominator = filtered(source_colour[..., channel], weight, sigma)
                local = np.full_like(candidate_y, global_balance[channel])
                np.divide(numerator, denominator, where=(support > 1e-5) & (denominator > 0),
                          out=local)
                mix = np.minimum(support / .08, 1)
                balance[..., channel] = mix * local + (1 - mix) * global_balance[channel]
        else:
            balance = np.broadcast_to(global_balance if mode == 'global' else np.float32(1),
                                  candidate.shape)
        selected = candidate[training] * balance[training]
        selected *= ((trial_y * light[training]) / np.maximum(selected @ Y, 1 / 255))[:, None]
        error = float(255 * np.abs(np.clip(selected, 0, 1) - radar[training]).mean())
        chroma_trials.append({'mode': mode, 'training_rgb_mae': error})
        if best is None or error < best[0]:
            best = error, mode, balance
    # Local chroma gains are only taken when they measurably change the result;
    # below one sRGB level they invented colour cast in the proof crops.
    if best[1] != 'neutral':
        neutral_error = next(row['training_rgb_mae'] for row in chroma_trials
                             if row['mode'] == 'neutral')
        if neutral_error - best[0] < 1.0:
            best = neutral_error, 'neutral', np.broadcast_to(np.float32(1), candidate.shape)
    _, mode, balance = best
    facts = {'light_sigma': light_sigma, 'light_trials': light_trials,
             'chroma': mode, 'chroma_sigma': 24 if mode == 'local' else None,
             'chroma_global_gain': global_balance.tolist(), 'chroma_trials': chroma_trials}
    return light, balance, facts


def upscale(field, tile):
    padded = np.pad(field, 1, mode='edge')
    small = Image.fromarray(padded[tile[0].start:tile[0].stop + 2,
                                  tile[1].start:tile[1].stop + 2].copy())
    return np.asarray(small.resize((OUTPUT, OUTPUT), Image.Resampling.BILINEAR,
                                   box=(1, 1, NATIVE + 1, NATIVE + 1)))


def read_inputs(client, colours):
    result = {}
    for by, bx in base.BLOCKS:
        started = time.perf_counter()
        key = block_key(by, bx)
        old = Image.open(base.BACK / 'r1' / f'{key}.webp').convert('RGB')
        radar = Image.open(base.radar_dir() / f'{key}.webp').convert('RGB')
        if old.size != (OUTPUT, OUTPUT) or radar.size != (NATIVE, NATIVE):
            raise ValueError(f'Unexpected dimensions in {key}: {old.size}, {radar.size}')
        tint, block, _, _, coverage = base.bake_block(client, bx, by, verbose=False, tint=colours)
        result[by, bx] = (old, block, radar, tint.resize(radar.size, Image.Resampling.BOX),
                          coverage, time.perf_counter() - started)
    return result


ATLAS = Path.home() / '.cache/llb-weltkarte-3d/welt'
# World frame of the atlas, as in build_welt.ORIGIN/BLOCK (one block is 0.8
# world units and 200 radar pixels).
ATLAS_ORIGIN = (-146.8, -124.4)
ATLAS_BLOCK = 0.8


def atlas_pixel(origin, block, bx, by):
    """Mosaic pixel of a world position inside block (bx, by), north up."""
    x = (bx - 116) * NATIVE + (origin[0] - (ATLAS_ORIGIN[0] + bx * ATLAS_BLOCK)) / ATLAS_BLOCK * NATIVE
    y = (121 - by) * NATIVE + NATIVE - (origin[1] - (ATLAS_ORIGIN[1] + by * ATLAS_BLOCK)) / ATLAS_BLOCK * NATIVE
    return x, y


def object_mask():
    """Crowns of the exported trees and the exported house footprints, in
    mosaic pixels.  Both come from the same client landblocks as the bake; a
    missing atlas cache leaves the mask empty and is reported."""
    index = ATLAS / 'baum-index-1.json'
    if not index.is_file():
        return None, {'used': False, 'reason': 'no atlas cache'}
    dim = 7 * NATIVE
    raster = Image.new('1', (dim, dim))
    draw = ImageDraw.Draw(raster)
    trees = 0
    for name in json.loads(index.read_text())['files']:
        model = json.loads((ATLAS / name).read_text())
        points = model['points']
        radius = max(math.hypot(points[i], points[i + 1]) for i in range(0, len(points), 3))
        radius = radius / 200 / ATLAS_BLOCK * NATIVE
        for placement in model['placements']:
            bx, by = placement['block']
            stretch = max(placement['scale'][:2])
            x, y = atlas_pixel((placement['origin'][0], placement['origin'][2]), 0, bx, by)
            r = radius * stretch
            if -r <= x <= dim + r and -r <= y <= dim + r:
                draw.ellipse((x - r, y - r, x + r, y + r), fill=1)
                trees += 1
    houses = 0
    for path in ATLAS.glob('haus-*.json'):
        house = json.loads(path.read_text())
        if not isinstance(house, dict) or 'footprint' not in house:
            continue                    # haus-index-1.json is the file list
        bx, by = house['block']
        (cx, cz), (hx, hy), yaw = (house['footprint']['mitte'], house['footprint']['halb'],
                                   house['footprint']['gier'])
        cs, sn = math.cos(yaw), math.sin(yaw)
        corners = []
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            corners.append(atlas_pixel((cx + cs * a * hx - sn * b * hy,
                                        cz + sn * a * hx + cs * b * hy), 0, bx, by))
        draw.polygon(corners, fill=1)
        houses += 1
    return np.array(raster), {'used': True, 'trees': trees, 'houses': houses}


def masks(client, inputs, mips, annotations, objects):
    dim = 7 * NATIVE
    measured = np.zeros((dim, dim), dtype=bool)
    raster = Image.new('1', (dim, dim))
    draw = ImageDraw.Draw(raster)
    for polygon in annotations['transfer_exclusions']:
        draw.polygon([tuple(vertex) for vertex in polygon], fill=1)
    excluded = np.array(raster)
    roads = {mid for mid, material in client.materials.items()
             if material.name.startswith('Road_') or material.name.endswith('_Path')}
    missing = {mid for mid, did in mips.items() if did is None or did == PLACEHOLDER_PROBE}
    valid_masks = {}
    fallback = []
    brick = None
    if objects is not None:
        excluded |= ndimage.binary_dilation(objects, iterations=2)
    for (by, bx), (_, block, _, _, coverage, _) in inputs.items():
        shape = (np.asarray(coverage) >= 8)
        if missing:
            shape &= np.asarray(base.crop_mask(block, client, missing, OUTPUT)) == 0
        if (by, bx) == BRICK_PATCH:
            alpha = np.asarray(base.crop_mask(block, client, {BRICK_MID}, OUTPUT))
            labels, _ = ndimage.label(alpha > 0)
            component = labels[BRICK_SEED[1], BRICK_SEED[0]]
            if not component:
                raise ValueError('Documented brick patch no longer matches material 270')
            brick = ndimage.binary_dilation(labels == component, iterations=1)
            shape &= ~brick
        valid_masks[by, bx] = shape
        local = np.zeros((NATIVE, NATIVE), dtype=bool)
        for x0, y0, x1, y1 in annotations['ground'][block_key(by, bx)]:
            local[y0:y1, x0:x1] = True
        ground = np.asarray(Image.fromarray(shape.astype(np.uint8) * 255).resize(
            (NATIVE, NATIVE), Image.Resampling.BOX)) > 250
        path = np.asarray(base.crop_mask(block, client, roads, NATIVE)) > 50
        candidate = ground & ~ndimage.binary_dilation(path, iterations=2)
        cand = local & candidate & ~excluded[window(by, bx)]
        if cand.sum() < 100:
            # The tree crowns of the atlas cover this block almost completely;
            # fall back to the material-only mask and report the block.
            cand = local & candidate
            fallback.append(block_key(by, bx))
        measured[window(by, bx)] = cand
        excluded[window(by, bx)] |= ~candidate
    # Positive windows inside the conservative town/water exclusion are only
    # admitted after independently checking the land-block material mask.
    transfer = ~excluded | measured
    return measured, transfer, valid_masks, brick, fallback


def brick_evidence(client, inputs, mips, brick, target):
    old = inputs[BRICK_PATCH][0]
    crop = (75, 15, 315, 255)
    sample = old.crop(crop)
    shape = Image.fromarray(brick.astype(np.uint8) * 255).crop(crop)
    probe = client.decoded(PLACEHOLDER_PROBE).resize(sample.size, Image.Resampling.NEAREST)
    sheet = Image.new('RGB', (728, 262), '#ddd')
    draw = ImageDraw.Draw(sheet)
    for i, (image, label) in enumerate(((sample, 'Bake alt'), (shape, 'Ausgesparte Ziegelflaeche'),
                                       (probe, '0x41000000, vergroessert'))):
        x = i * 244
        sheet.paste(image.convert('RGB'), (x, 0))
        draw.text((x + 4, 244), label, fill='black')
    sheet.save(target / 'belege/rote-flaeche.png')
    material = client.materials[BRICK_MID]
    return {'block': block_key(*BRICK_PATCH), 'mid': BRICK_MID, 'name': material.name,
            'mip': f'{mips[BRICK_MID]:08X}', 'seed': BRICK_SEED,
            'seed_rgb': old.getpixel(BRICK_SEED), 'masked_pixels': int(brick.sum())}


def fit(old, tinted, radar, train, exposure_train, transfer):
    reference = radar @ Y
    source = old[train][::5]
    target = radar[train][::5]
    weights = transfer.astype(np.float32)
    confidence = np.minimum(ndimage.distance_transform_edt(transfer) / 8, 1).astype(np.float32)
    confidence *= confidence * (3 - 2 * confidence)
    sample_weights = exposure_train.astype(np.float32)
    details = {}
    for sigma in (8, 12, 24, 40):
        smooth = filtered(reference, weights, sigma)
        ratio = np.ones_like(reference)
        np.divide(reference, smooth, out=ratio, where=transfer & (smooth > 0))
        details[sigma] = np.log(np.maximum(ratio, 1 / 255)) * confidence
    fields = {}

    color_scores = []
    tint = tinted[train][::5]
    for name, image, mode, values in (
        ('untinted', source, 'sRGB gain', np.linspace(.60, 1.35, 151)),
        ('untinted', source, 'linear exposure', np.linspace(.35, 1.9, 156)),
        ('untinted', source, 'sRGB power', np.linspace(.75, 1.55, 161)),
        ('DAT tint only', tint, 'sRGB gain', [1]),
        ('DAT tint + gain', tint, 'sRGB gain', np.linspace(.6, 1.45, 171)),
    ):
        errors = [(float(np.abs(photometric(image, mode, v).clip(0, 1) - target).mean()), v)
                  for v in values]
        error, param = min(errors)
        color_scores.append({'source': name, 'method': mode, 'parameter': float(param),
                             'training_rgb_mae': error * 255})

    # Fit spatial luminance correlation separately from the global exposure.
    # The sampled points include only training blocks; proof tiles never pick
    # either the radius or the exponent.
    strength_scores = []
    best = None
    for row in color_scores:
        image = tint if row['source'].startswith('DAT') else source
        calibrated = photometric(image, row['method'], row['parameter'])
        canvas = tinted if row['source'].startswith('DAT') else old
        canvas_luma = photometric(canvas, row['method'], row['parameter']) @ Y
        canvas_low = ndimage.gaussian_filter(canvas_luma, 1)
        row_trials = []
        for sigma, grid in details.items():
            # Separate illumination at the two scales. Local exposure is a
            # ratio of blurred reference and albedo, sampled only on annotated
            # ground. Fade to the global fit away from measured ground.
            ref_mean = filtered(reference, sample_weights, sigma)
            src_mean = filtered(canvas_luma, sample_weights, sigma)
            support = ndimage.gaussian_filter(sample_weights, sigma)
            local = np.ones_like(reference)
            np.divide(ref_mean, src_mean, out=local, where=(support > 1e-5) & (src_mean > 0))
            local = np.log(np.clip(local, .25, 4))
            influence = np.minimum(support / .02, 1)
            # The bake already contains variation at the radar's scale.
            # Knock back that overlapping band, leaving sub-radar texture
            # and colour in the original high-resolution albedo.
            canvas_smooth = ndimage.gaussian_filter(canvas_luma, sigma)
            overlap = np.log(np.maximum(canvas_low, 1 / 255)
                             / np.maximum(canvas_smooth, 1 / 255)) * confidence
            fields[row['source'], row['method'], sigma] = local, influence, overlap
            structure = grid[train][::5]
            correction = local[train][::5]
            trust = influence[train][::5]
            overlapping_band = overlap[train][::5]
            for beta in (0, .25, .5, .75, 1):
                for strength in np.linspace(0, 1.5, 31):
                    field = structure * strength - overlapping_band * beta
                    shaded = calibrated * np.exp(field[:, None])
                    gain = float((target @ Y).mean() / (shaded @ Y).mean())
                    shaped_gain = np.exp(trust * correction + (1 - trust) * np.log(gain))
                    shaded = (shaded * shaped_gain[:, None]).clip(0, 1)
                    error = float(255 * np.abs(shaded - target).mean())
                    corr = float(np.corrcoef(shaded @ Y, target @ Y)[0, 1])
                    row_trials.append({'source': row['source'], 'method': row['method'],
                                       'parameter': row['parameter'], 'sigma': sigma,
                                       'strength': float(strength), 'overlap_reduction': beta,
                                       'mean_luma_gain': float(gain),
                                       'training_rgb_mae': error, 'training_luma_r': corr})
        strength_scores.extend(row_trials)
        # Pick the transfer by correlation, then compare colour models by MAE.
        trial = max(row_trials, key=lambda score: score['training_luma_r'])
        if best is None or trial['training_rgb_mae'] < best['training_rgb_mae']:
            best = trial
    local, influence, overlap = fields[best['source'], best['method'], best['sigma']]
    exposure = influence * local + (1 - influence) * np.log(best['mean_luma_gain'])
    structure = details[best['sigma']] * best['strength'] - overlap * best['overlap_reduction']
    return best, color_scores, strength_scores, structure, exposure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ziel', type=Path, default=base.BACK / 'v2')
    args = parser.parse_args()
    target = args.ziel.expanduser().resolve()
    target.mkdir(parents=True, exist_ok=False)
    (target / 'r1').mkdir()
    (target / 'belege').mkdir()
    annotations = json.loads(Path(__file__).with_name('boden_ground.json').read_text())
    old_meta = json.loads((base.BACK / 'meta.json').read_text())
    client = base.Client()
    try:
        base.MASK_MODE = old_meta['mask_orientation']
        colours = client.material_colours()
        inputs = read_inputs(client, colours)
        mips, audit = texture_audit(client, inputs)
        objects, object_facts = object_mask()
        measured, transfer, valid, brick, fallback = masks(
            client, inputs, mips, annotations, objects)
        brick_facts = brick_evidence(client, inputs, mips, brick, target)
        grids = [np.zeros((*measured.shape, 3), dtype=np.float32) for _ in range(3)]
        yy, xx = np.indices(measured.shape, sparse=True)
        # A fixed spatial split within each hand-annotated window. Local
        # exposure sees half the samples; ground metrics use only the other
        # half. All three proof blocks are also held out of model selection.
        exposure_train = measured & (((yy // 8 + xx // 8) % 2) == 0)
        evaluation = measured & ~exposure_train
        training = evaluation.copy()
        red_total = 0
        for (by, bx), (old, _, radar, tint, _, _) in inputs.items():
            tile = window(by, bx)
            for grid, image in zip(grids, (old.resize(radar.size, Image.Resampling.BOX), tint, radar)):
                grid[tile] = rgb(image)
            red, green, blue = np.moveaxis(rgb(old), -1, 0)
            red_total += int(np.count_nonzero((red >= 120 / 255) & (red > 1.6 * green) & (red > 1.5 * blue)))
            if (by, bx) in HOLDOUT:
                training[tile] = False
        old_grid, tinted_grid, radar_grid = grids
        fit_started = time.perf_counter()
        fit_result, color_scores, strength_scores, structure, exposure = fit(
            old_grid, tinted_grid, radar_grid, training, exposure_train, transfer)
        selected_grid = tinted_grid if fit_result['source'].startswith('DAT') else old_grid
        prepared = photometric(selected_grid, fit_result['method'], fit_result['parameter'])
        light, balance, residuals = residual_calibration(
            prepared * np.exp(structure + exposure)[..., None], radar_grid, exposure_train, training)
        detail = structure + exposure + np.log(light)
        holdout = np.zeros_like(training)
        for by, bx in HOLDOUT:
            holdout[window(by, bx)] = measured[window(by, bx)]
        strict_light, strict_balance, strict_facts = residual_calibration(
            prepared * np.exp(structure)[..., None], radar_grid,
            exposure_train & ~holdout, training)
        shared_seconds = time.perf_counter() - fit_started
        meta = {'resolution': OUTPUT, 'block_units': base.BLOCK_UNITS,
                'radar_resolution': NATIVE, 'radar_source': str(base.radar_dir()),
                'training_pixels': int(training.sum()), 'exposure_pixels': int(exposure_train.sum()),
                'mask_orientation': base.MASK_MODE,
                'fit': fit_result, 'color_trials': color_scores, 'transfer_trials': strength_scores,
                'residual_calibration': residuals, 'shared_calibration_seconds': shared_seconds,
                'strict_validation': strict_facts,
                'object_exclusions': {**object_facts, 'fallback_blocks': fallback},
                'material_audit': {**audit, 'bright_red_pixels_v1': red_total,
                                   'excluded_brick_patch': brick_facts}, 'blocks': {}}
        output_ground = target / 'belege/bodenmaske.png'
        output_transfer = target / 'belege/transfermaske.png'
        Image.fromarray(measured).save(output_ground)
        Image.fromarray(transfer).save(output_transfer)
        Image.fromarray(evaluation).save(target / 'belege/messmaske.png')
        if objects is not None:
            Image.fromarray(objects).save(target / 'belege/objektmaske.png')
        full_radar = Image.new('RGB', (7 * NATIVE, 7 * NATIVE))
        full_after = full_radar.copy()
        full_before = full_radar.copy()
        for (by, bx), (old, _, radar, _, _, prep_time) in inputs.items():
            started = time.perf_counter()
            tile = window(by, bx)
            key = block_key(by, bx)
            if fit_result['source'].startswith('DAT'):
                canvas, *_ = base.bake_block(client, bx, by, verbose=False, tint=colours)
            else:
                canvas = old
            calibrated = photometric(rgb(canvas), fit_result['method'], fit_result['parameter'])
            # Pad in native radar pixels before bilinear interpolation so the
            # same continuous shadow field is sampled on either block edge.
            factor = np.exp(upscale(detail, tile))
            colour = np.stack([upscale(balance[..., c], tile) for c in range(3)], axis=-1)
            balanced = calibrated * colour
            factor *= (calibrated @ Y) / np.maximum(balanced @ Y, 1e-6)
            # Opaque output: material 270 covers the visible red-brown patch
            # with the client's own brick texture, and uncovered triangles keep
            # the v1 placeholder grey.  Both are measured, never repainted.
            result = output_image(balanced * factor[..., None])
            path = target / 'r1' / f'{key}.webp'
            result.save(path, 'WEBP', quality=90, method=6, alpha_quality=100)
            seconds = time.perf_counter() - started
            with Image.open(path) as encoded:
                decoded = encoded.copy()
            before_small = old.resize(radar.size, Image.Resampling.BOX)
            after_small = decoded.resize(radar.size, Image.Resampling.BOX)
            native = [radar, before_small, after_small]
            mask = evaluation[tile]
            if not mask.any():
                raise ValueError(f'No ground sample left in {key}')
            reference = radar_grid[tile]
            stats = {name: metrics(rgb(image), reference, mask)
                     for image, name in zip(native, ('radar', 'old', 'new'))}
            entry = {'bx': bx, 'by': by, 'bytes': path.stat().st_size,
                     'seconds': seconds, 'seconds_preparation': prep_time,
                     'old_seconds': old_meta['blocks'][key]['seconds'],
                     'ground_pixels': int(mask.sum()), 'transfer_pixels': int(transfer[tile].sum()),
                     'excluded_bake_pixels': int((~valid[by, bx]).sum()),
                     'held_out': (by, bx) in HOLDOUT, **stats}
            xy = (tile[1].start, tile[0].start)
            for mosaic, image in zip((full_radar, full_before, full_after), native):
                mosaic.paste(image.convert('RGB'), xy)
            if (by, bx) in HOLDOUT:
                entry['microtexture'] = microtexture(old, decoded, measured[tile])
                contact_sheet(native, target / 'belege' / f'{key}-uebersicht.png')
                # Strict check: exposure and chroma fields fitted without a
                # single annotation pixel of this block.
                strict_factor = np.exp(upscale(np.log(strict_light), tile))
                strict_colour = np.stack([upscale(strict_balance[..., c], tile)
                                          for c in range(3)], axis=-1)
                strict = calibrated * strict_colour * strict_factor[..., None]
                strict_small = output_image(strict).resize(radar.size, Image.Resampling.BOX)
                entry['new_strict'] = metrics(rgb(strict_small), reference, mask)
                # Centre a 200×200 bake-pixel crop on the annotated ground with
                # the most reference contrast, so the shadows are visible.
                luma = ndimage.gaussian_filter(reference @ Y, 2)
                contrast = ndimage.gaussian_filter(np.square(luma), 20) - np.square(
                    ndimage.gaussian_filter(luma, 20))
                candidate = contrast * measured[tile]
                margin = math.ceil(120 * NATIVE / OUTPUT)
                candidate[:margin, :] = 0
                candidate[-margin:, :] = 0
                candidate[:, :margin] = 0
                candidate[:, -margin:] = 0
                y, x = np.unravel_index(candidate.argmax(), candidate.shape)
                left, top = (max(0, min(OUTPUT - 200, round((v + .5) * OUTPUT / NATIVE - 100)))
                             for v in (x, y))
                crop = (left, top, left + 200, top + 200)
                contact_sheet([radar.resize(old.size, Image.Resampling.BILINEAR).crop(crop),
                               old.crop(crop), decoded.crop(crop)],
                              target / 'belege' / f'{key}-200px.png', detail=True)
                entry['detail_crop_1024'] = list(crop)
            meta['blocks'][key] = entry
            print(f'{key}: {stats["old"]["rgb_mae"]:.2f} → {stats["new"]["rgb_mae"]:.2f}, '
                  f'{stats["new"]["luma_diff_percent"]:+.1f} %, {seconds:.2f}s', flush=True)
        contact_sheet([full_radar, full_before, full_after], target / 'belege/mosaik.png')
        (target / 'meta.json').write_text(json.dumps(meta, indent=2, allow_nan=False) + '\n')
        print(fit_result)
    finally:
        client.close()


if __name__ == '__main__':
    main()
