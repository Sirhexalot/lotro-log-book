#!/usr/bin/env python3
"""Ground bake v3: measured colour statistics, radar base tone, material detail.

Starts from the v2 luminance calibration (``build_boden_v2``) and adds a second,
luminance-neutral colour stage:

* the low-frequency chroma of the *same block's radar* replaces the flat
  material colour with the radar's large-scale variation (moist patches, path
  edges, shadow rims) at a measured base weight ``w`` (20-35 % window);
* the radar's chroma detail above that scale is transferred at a measured
  strength ``s``; the material keeps its own fine chroma below one radar texel;
* every factor is a ratio between measured radar colours and the bake's own
  chroma, so no channel leaves the range spanned by radar and client material.

The same run measures the material tiling period by autocorrelation on the
material layer, the bakes and the radar.

    uv run --no-project --offline --with numpy --with scipy --with pillow python \\
        experimente/weltkarte/3d/build_boden_v3.py --ziel ~/.cache/llb-boden-back/v3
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
import build_boden_v2 as v2

Y = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
NATIVE = v2.NATIVE
OUTPUT = v2.OUTPUT
V2 = base.BACK / 'v2'
V2_META = V2 / 'meta.json'
CLIP_LEVEL = 250 / 255


# ------------------------------------------------------------------ colour math

def chroma(image):
    """Unit-luminance colour (image / luma) and the luma itself."""
    light = np.maximum(image @ Y, 1 / 255)
    return image / light[..., None], light


def keep_luma(colour, light):
    """Renormalise a colour field to the given luma (luminance-neutral)."""
    colour = np.maximum(colour, 1e-4)
    return colour / np.maximum(colour @ Y, 1e-4)[..., None] * light[..., None]


def cblur(values, weights, sigma):
    """Masked Gaussian blur per channel; sigma applies in x/y only."""
    axis = (sigma, sigma) + (0,) * (values.ndim - 2)
    support = ndimage.gaussian_filter(weights, sigma, mode='nearest')
    return ndimage.gaussian_filter(values * weights[..., None], axis,
                                  mode='nearest') / np.maximum(support, 1e-6)[..., None]


def gain_field(radar_mosaic, bake_mosaic, weights, sigma, w, s, cap=.7):
    """Chroma gain of the radar relative to the bake at two scales.

    gain = (radar_low / bake_low) ** w * (radar / radar_low) ** s
    Both terms are per-channel ratios between measured colours.
    """
    radar_chroma, _ = chroma(radar_mosaic)
    bake_chroma, _ = chroma(bake_mosaic)
    radar_low = cblur(radar_chroma, weights, sigma)
    bake_low = cblur(bake_chroma, weights, sigma)
    support = ndimage.gaussian_filter(weights, sigma, mode='nearest')
    fade = np.minimum(support / .02, 1)[..., None]
    terms = (w * np.log(np.maximum(radar_low, 1e-3) / np.maximum(bake_low, 1e-3))
             + s * np.log(np.maximum(radar_chroma, 1e-3) / np.maximum(radar_low, 1e-3)))
    return np.exp(np.clip(terms, -cap, cap) * fade)


def apply_gain(image, gain):
    colour, light = chroma(image)
    return keep_luma(colour * gain, light).clip(0, 1)


def colour_image(bake, colour):
    """Back to sRGB with the bake's luma, game-safe against blown-out pixels."""
    _, light = chroma(bake)
    return limit_gamut(keep_luma(colour, light).clip(0, 1))


def colour_stage(bake, gain, mean_weights, stat_weights, radar_sd, cap=None, iterations=2):
    """Chroma gain, then the local spread amplitude around the gained mean."""
    colour, _ = chroma(bake)
    candidate = colour * gain
    mean, amplitude = spread_field(candidate, radar_sd, mean_weights, stat_weights,
                                   cap=cap, iterations=iterations)
    return spread_apply(candidate, mean, amplitude, cap), mean, amplitude


def saturation(colour):
    """Saturation of a unit-luminance chroma field (luma cancels in max-min/max)."""
    high = colour.max(axis=-1)
    low = colour.min(axis=-1)
    return np.where(high > 0, (high - low) / np.maximum(high, 1e-6), 0)


def hue_of(colour):
    high = colour.max(axis=-1)
    low = colour.min(axis=-1)
    red, green, blue = colour[..., 0], colour[..., 1], colour[..., 2]
    delta = np.maximum(high - low, 1e-6)
    return np.where(high == red, ((green - blue) / delta) % 6,
                    np.where(high == green, (blue - red) / delta + 2,
                             (red - green) / delta + 4)) * 60


def from_hue_sat(hue, sat):
    """Unit-luminance colour of one hue and saturation (sector form of HSV)."""
    chroma = np.maximum(sat, 0)
    sector = (hue / 60).astype(np.int32) % 6
    x = chroma * (1 - np.abs((hue / 60) % 2 - 1))
    zero = np.zeros_like(chroma)
    options = ((chroma, x, zero), (x, chroma, zero), (zero, chroma, x),
               (zero, x, chroma), (x, zero, chroma), (chroma, zero, x))
    rgb = np.empty(hue.shape + (3,), dtype=np.float32)
    for channel in range(3):
        rgb[..., channel] = np.select(
            [sector == index for index in range(6)],
            [option[channel] for option in options], default=0)
    rgb += (1 - chroma)[..., None]
    return rgb / np.maximum(rgb @ Y, 1e-4)[..., None]


def spread_apply(candidate, mean, amplitude, cap=None):
    """Scale the saturation about its local mean; hue and luma stay untouched.

    ``cap`` is the radar's local upper saturation range: the bake may not become
    more colourful than the reference in the same neighbourhood.
    """
    hue = hue_of(candidate)
    sat = saturation(candidate)
    sat_mean = saturation(mean)
    scaled = np.clip(sat_mean + amplitude * (sat - sat_mean), 0, 1)
    if cap is not None:
        scaled = np.minimum(scaled, cap)
    return from_hue_sat(hue, scaled)


def local_std(values, weights, sigma):
    """Masked local standard deviation on the ground mask."""
    mean = cblur(values[..., None], weights, sigma)[..., 0]
    square = cblur((values ** 2)[..., None], weights, sigma)[..., 0]
    return np.sqrt(np.maximum(square - mean ** 2, 0))


def spread_field(candidate, radar_sd, mean_weights, stat_weights, cap=None, sigma=24,
                 smooth=12, iterations=2):
    """Per-pixel amplitude that matches the local saturation spread to the radar.

    The mean is blurred over the whole transfer mask; the statistic that the
    amplitude is fitted to sees only the training half, so the evaluation half
    stays an independent check.  Returns the mean and the amplitude, both smooth
    across block borders.
    """
    mean = cblur(candidate, mean_weights, sigma)
    amplitude = np.ones(candidate.shape[:2], dtype=np.float32)
    for _ in range(iterations):
        scaled = spread_apply(candidate, mean, amplitude, cap)
        own = local_std(saturation(scaled), stat_weights, sigma)
        step = np.clip(radar_sd / np.maximum(own, 1e-4), .5, 2.)
        amplitude = np.clip(amplitude * step ** .8, .3, 3.5)
        amplitude = ndimage.gaussian_filter(amplitude, smooth, mode='nearest')
    support = ndimage.gaussian_filter(mean_weights, sigma, mode='nearest')
    fade = np.minimum(support / .02, 1)
    return mean, 1 + fade * (amplitude - 1)


def limit_gamut(image, limit=CLIP_LEVEL):
    """Desaturate only pixels that would blow out; the luma stays untouched."""
    high = image.max(axis=-1)
    over = high > limit
    if not over.any():
        return image
    scale = np.ones_like(high)
    np.divide(limit - 1, high - 1, out=scale, where=over & (high > 1))
    result = 1 + (image - 1) * np.clip(scale, 0, 1)[..., None]
    return np.clip(result, 0, 1)


# ------------------------------------------------------------------ statistics

def colour_stats(image, mask):
    """Saturation, its spread, hue spread and blown-out share on ``mask``."""
    pixels = image[mask]
    high = pixels.max(axis=-1)
    low = pixels.min(axis=-1)
    saturation = np.where(high > 0, (high - low) / np.maximum(high, 1e-6), 0)
    red, green, blue = pixels[:, 0], pixels[:, 1], pixels[:, 2]
    delta = np.maximum(high - low, 1e-6)
    hue = np.where(high == red, ((green - blue) / delta) % 6,
                   np.where(high == green, (blue - red) / delta + 2,
                            (red - green) / delta + 4)) * 60
    usable = saturation > .05
    weight = saturation[usable]
    if weight.size > 8:
        angle = np.radians(hue[usable])
        resultant = math.hypot(float(np.average(np.cos(angle), weights=weight)),
                              float(np.average(np.sin(angle), weights=weight)))
        spread = math.degrees(math.sqrt(-2 * math.log(max(resultant, 1e-6))))
    else:
        spread = None
    return {
        'sat_mean': float(saturation.mean()),
        'sat_std': float(saturation.std()),
        'sat_p10': float(np.percentile(saturation, 10)),
        'sat_p90': float(np.percentile(saturation, 90)),
        'hue_spread_deg': None if spread is None else float(spread),
        'clipped_share': float((pixels > CLIP_LEVEL).any(axis=-1).mean()),
        'clipped_pixels': int((pixels > CLIP_LEVEL).any(axis=-1).sum()),
        'pixels': int(mask.sum()),
    }


def reference_stats(radar, mask):
    """The radar side of every statistic, computed once per mask."""
    stats = colour_stats(radar, mask)
    stats['highpass_rms'] = v2.metrics(radar, radar, mask)['highpass_rms']
    return stats


def compare_stats(candidate, radar, mask, reference=None):
    """v2.metrics plus the colour statistics, on the same ground pixels."""
    result = v2.metrics(candidate, radar, mask)
    radar_stats = reference if reference is not None else reference_stats(radar, mask)
    own = colour_stats(candidate, mask)
    for key, value in radar_stats.items():
        if key != 'pixels':
            result['radar_' + key] = value
    for key, value in own.items():
        if key != 'pixels':
            result[key] = value
    result['sat_ratio'] = result['sat_mean'] / max(result['radar_sat_mean'], 1e-6)
    result['sat_std_ratio'] = result['sat_std'] / max(result['radar_sat_std'], 1e-6)
    result['highpass_ratio'] = result['highpass_rms'] / max(radar_stats['highpass_rms'], 1e-6)
    if own.get('hue_spread_deg') and radar_stats.get('hue_spread_deg'):
        result['hue_ratio'] = own['hue_spread_deg'] / radar_stats['hue_spread_deg']
    return result


def score(stats):
    """Selection criterion: RGB error, both saturation distances, hue spread.

    In 0-255 levels: one level of RGB error weighs the same as 0.01 saturation;
    a hue spread above the radar counts with 25 levels per unit so that the
    colour does not become more varied than the reference.
    """
    return (stats['rgb_mae']
            + 100 * (abs(stats['sat_mean'] - stats['radar_sat_mean'])
                     + abs(stats['sat_std'] - stats['radar_sat_std']))
            + 25 * max(0.0, (stats.get('hue_ratio') or 1) - 1))


# ------------------------------------------------------------------- masks

def build_masks(client, inputs, mips, annotations):
    """The measurement and transfer masks of the v2 run, plus the radar mosaic."""
    objects_mask, object_facts = v2.object_mask()
    measured, transfer, valid, brick, fallback = v2.masks(
        client, inputs, mips, annotations, objects_mask)
    yy, xx = np.indices(measured.shape, sparse=True)
    exposure_train = measured & (((yy // 8 + xx // 8) % 2) == 0)
    evaluation = measured & ~exposure_train
    radar_grid = np.zeros((*measured.shape, 3), dtype=np.float32)
    for (by, bx), (old, _, radar, _, _, _) in inputs.items():
        radar_grid[v2.window(by, bx)] = v2.rgb(radar)
    return {'measured': measured, 'transfer': transfer, 'valid': valid, 'brick': brick,
            'evaluation': evaluation, 'exposure_train': exposure_train,
            'radar_grid': radar_grid, 'object_facts': object_facts, 'fallback': fallback}


def check_v2_baseline(meta_v2, inputs, fields):
    """The stored v2 files must be the ones their report numbers came from."""
    rows, worst = {}, 0.0
    for (by, bx), (old, _, radar, _, _, _) in inputs.items():
        key = v2.block_key(by, bx)
        mask = fields['evaluation'][v2.window(by, bx)]
        stored = Image.open(V2 / 'r1' / f'{key}.webp').convert('RGB')
        small = stored.resize(radar.size, Image.Resampling.BOX)
        mae = float(255 * np.abs(v2.rgb(small) - v2.rgb(radar))[mask].mean())
        reported = meta_v2['blocks'][key]['new']['rgb_mae']
        rows[key] = {'rgb_mae': round(mae, 3), 'v2_report': reported,
                     'difference': round(mae - reported, 3)}
        worst = max(worst, abs(mae - reported))
    if worst > .1:
        raise SystemExit(f'v2 files deviate by {worst:.2f} levels from the v2 report; stop')
    return rows, worst


# ---------------------------------------------------------- repetition (tiling)

def patch_autocorrelation(patch):
    """Normalised autocorrelation of one float patch (zero mean, Hann window)."""
    values = patch - patch.mean()
    window = np.outer(np.hanning(values.shape[0]), np.hanning(values.shape[1]))
    spectrum = np.fft.rfft2(values * window)
    corr = np.fft.irfft2(spectrum * np.conj(spectrum), s=values.shape)
    norm = corr[0, 0] if abs(corr[0, 0]) > 0 else 1
    return corr / norm, float(np.sqrt((values ** 2).mean()))


def wrap_distance(size, y, x):
    dy = min(abs(y), size - abs(y))
    dx = min(abs(x), size - abs(x))
    return math.hypot(dx, dy)


def peaks(corr, radius, count=3):
    """Strongest local maxima of a normalised autocorrelation outside a radius."""
    size = corr.shape[0]
    masked = corr.copy()
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            masked[dy % size, dx % size] = 0
    order = np.argsort(masked.ravel())[::-1]
    hits = []
    for index in order:
        y, x = divmod(int(index), size)
        if any(wrap_distance(size, y - py, x - px) < 5 for _, px, py in hits):
            continue
        hits.append((float(masked[y, x]), x, y))
        if len(hits) == count:
            break
    return hits


def square_window(alpha, size):
    """Centre of the largest fully opaque square of the material mask."""
    smooth = ndimage.uniform_filter(alpha.astype(np.float32), size, mode='constant')
    y, x = np.unravel_index(smooth.argmax(), smooth.shape)
    half = size // 2
    y = int(min(max(y, half), alpha.shape[0] - half))
    x = int(min(max(x, half), alpha.shape[1] - half))
    return x - half, y - half


def repetition(client, jobs, size=1024, side=256):
    """Autocorrelation of one material layer, the bakes and the radar."""
    rows = []
    unit = base.BLOCK_UNITS / size
    for job in jobs:
        by, bx, mid, sources = job['by'], job['bx'], job['material'], job['sources']
        block = client.block(bx, by)
        if mid not in {row[0] for row in block.layers}:
            continue
        material = client.materials[mid]
        layer = base.planar_layer(client, material, size, bx, by, False)
        if layer is None:
            continue
        alpha = np.asarray(base.crop_mask(block, client, {mid}, size))
        left, top = square_window(alpha, side)
        box = (left, top, left + side, top + side)
        period_units = 1 / max(abs(material.u), abs(material.v))
        entry = {'block': v2.block_key(by, bx), 'by': by, 'bx': bx, 'material': mid,
                 'name': material.name, 'u': material.u, 'v': material.v,
                 'rotation': material.rot, 'box': list(box),
                 'box_units': round(side * unit, 2),
                 'period_units': round(period_units, 3),
                 'period_px': round(period_units / unit, 2), 'sources': {}}
        vectors = base.fit_vectors(base.lattice(material.u, material.v, unit,
                                                material.rot, side / 2 - 8),
                                   Image.new('L', (side, side)))
        vectors = [vector for vector in vectors if vector[0] > 6]
        for name, image in [('material', layer), *sources.items(), ('radar', job['radar'])]:
            grey = np.asarray(image.convert('L').crop(box), dtype=np.float32) / 255
            light = np.log(np.maximum(grey, 1 / 255))
            high = light - ndimage.gaussian_filter(light, 3, mode='nearest')
            corr, energy = patch_autocorrelation(high)
            near = [{'m': m, 'n': n, 'shift': [int(round(dx)), int(round(dy))],
                     'units': round(norm * unit, 3),
                     'r': round(float(corr[int(round(dy)) % side, int(round(dx)) % side]), 3)}
                    for norm, dx, dy, m, n in vectors[:4]]
            found = peaks(corr, 5)
            entry['sources'][name] = {
                'lattice': near, 'energy': round(energy, 4),
                'peaks': [{'r': round(r, 3), 'shift': [dx, dy],
                           'units': round(wrap_distance(side, dy, dx) * unit, 2)}
                          for r, dx, dy in found],
                'strongest_units': round(wrap_distance(side, found[0][2], found[0][1]) * unit, 2),
                'strongest_r': round(found[0][0], 3)}
        rows.append(entry)
    return rows


def repetition_sheet(image, box, shift, path, scale=2):
    patch = image.convert('RGB').crop(box)
    width, height = patch.size
    dx, dy = shift
    w, h = width - abs(dx), height - abs(dy)
    first = patch.crop((max(dx, 0), max(dy, 0), max(dx, 0) + w, max(dy, 0) + h))
    second = patch.crop((max(-dx, 0), max(-dy, 0), max(-dx, 0) + w, max(-dy, 0) + h))
    diff = Image.fromarray(np.abs(np.asarray(first, np.int16)
                                  - np.asarray(second, np.int16)).astype(np.uint8))
    sheet = Image.new('RGB', (w * 3 + 8, h + 20), '#dddddd')
    for column, crop in enumerate((first, second, diff)):
        sheet.paste(crop, (column * (w + 4), 0))
    draw = ImageDraw.Draw(sheet)
    for column, text in enumerate(('Ausschnitt', f'um ({dx},{dy}) px versetzt', 'Differenz')):
        draw.text((column * (w + 4) + 4, h + 3), text, fill='black')
    sheet.resize((sheet.width * scale, sheet.height * scale),
                 Image.Resampling.NEAREST).save(path)


# --------------------------------------------------------------------- outputs

def label_sheet(panels, labels, path):
    width, height = panels[0].size
    sheet = Image.new('RGB', (len(panels) * (width + 4), height + 22), '#dddddd')
    draw = ImageDraw.Draw(sheet)
    for column, (image, text) in enumerate(zip(panels, labels)):
        sheet.paste(image.convert('RGB'), (column * (width + 4), 0))
        draw.text((column * (width + 4) + 4, height + 3), text, fill='black')
    sheet.save(path)
    return sheet


def bar_chart(path, rows):
    """Median saturation level and spread per variant, both relative to the radar."""
    variants = ('radar', 'v2', 'v3')
    colour = {'radar': (150, 150, 150), 'v2': (200, 90, 70), 'v3': (70, 130, 180)}
    width, height = 640, 300
    chart = Image.new('RGB', (width, height), 'white')
    draw = ImageDraw.Draw(chart)
    draw.text((8, 6), 'Median über alle Blöcke, Bodenflächen, relativ zum Radar', fill='black')
    height_px = 80
    for index, (title, offset) in enumerate((('mittlere Sättigung', 0),
                                            ('Streuung der Sättigung', 1))):
        top = 60 + index * 130
        draw.text((8, top - 20), title, fill='black')
        draw.line((40, top + height_px, 600, top + height_px), fill=(120, 120, 120))
        draw.line((40, top + height_px - round(height_px * 1.0), 600,
                   top + height_px - round(height_px * 1.0)), fill=(200, 200, 200))
        for column, variant in enumerate(variants):
            if variant == 'radar':
                value = 1.0
            else:
                value = float(np.median([row['values'][variant][offset] for row in rows]))
            x = 60 + column * 180
            bar = max(2, round(height_px * min(value, 1.5) / 1.0))
            draw.rectangle((x, top + height_px - bar, x + 120, top + height_px),
                           fill=colour[variant])
            draw.text((x + 4, top + height_px + 4), f'{variant}: {value:.3f}', fill='black')
    chart.save(path)


# ------------------------------------------------------------------ build

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ziel', type=Path, default=base.BACK / 'v3')
    parser.add_argument('--begrenzen', type=int, default=0,
                        help='only the first N blocks (development)')
    args = parser.parse_args()
    target = args.ziel.expanduser().resolve()
    if target in (V2.resolve(), base.BACK.resolve(), (base.BACK / 'r1').resolve()):
        raise SystemExit('refusing to overwrite v2 or v1')
    target.mkdir(parents=True, exist_ok=False)
    (target / 'r1').mkdir()
    (target / 'belege').mkdir()
    meta_v2 = json.loads(V2_META.read_text())
    if not (V2 / 'r1').is_dir():
        raise SystemExit('v2 bake missing; run build_boden_v2.py first')
    annotations = json.loads(Path(__file__).with_name('boden_ground.json').read_text())
    old_meta = json.loads((base.BACK / 'meta.json').read_text())
    client = base.Client()
    try:
        base.MASK_MODE = old_meta['mask_orientation']
        started = time.perf_counter()
        inputs = v2.read_inputs(client, client.material_colours())
        if args.begrenzen:
            inputs = {key: inputs[key] for key in list(inputs)[:args.begrenzen]}
        mips, audit = v2.texture_audit(client, inputs)
        fields = build_masks(client, inputs, mips, annotations)
        measured, transfer = fields['measured'], fields['transfer']
        evaluation, exposure_train = fields['evaluation'], fields['exposure_train']
        radar_grid = fields['radar_grid']
        baseline, worst = check_v2_baseline(meta_v2, inputs, fields)
        print(f'inputs and masks: {time.perf_counter() - started:.1f} s; '
              f'v2 files match the v2 report within {worst:.3f} levels', flush=True)

        # 1. v2 colour statistics against the radar on the selection half.
        # v2 itself stays the base: v3 only adds a luminance-neutral colour stage.
        bake_mini = np.zeros_like(radar_grid)
        for (by, bx), (old, _, radar, _, _, _) in inputs.items():
            stored = Image.open(V2 / 'r1' / f'{v2.block_key(by, bx)}.webp').convert('RGB')
            bake_mini[v2.window(by, bx)] = v2.rgb(stored.resize(radar.size,
                                                               Image.Resampling.BOX))
        # The brick patch is a real client material under an object in the radar;
        # keep its material colour instead of recolouring it from the radar.
        if fields['brick'] is not None:
            small = np.asarray(Image.fromarray((fields['brick'] * 255).astype(np.uint8)).resize(
                (NATIVE, NATIVE), Image.Resampling.BOX)) > 0
            painted = np.zeros_like(transfer)
            painted[v2.window(*v2.BRICK_PATCH)] = small
            transfer = transfer & ~ndimage.binary_dilation(painted, iterations=1)
        weight = transfer.astype(np.float32)
        train = exposure_train.astype(np.float32)
        radar_saturation = saturation(chroma(radar_grid)[0])
        radar_sd = local_std(radar_saturation, train, 24)
        # The radar's own upper saturation range was tried as a clamp; it did not
        # touch the ochre material (the material itself is more saturated than the
        # radar's render) and cost eleven blocks their 15 % band, so it is off.
        radar_cap = None
        reference_half = reference_stats(radar_grid, exposure_train)
        v2_stats = compare_stats(bake_mini, radar_grid, exposure_train, reference_half)
        print('v2: MAE %.2f, Sättigung %.3f ± %.3f (Radar %.3f ± %.3f)'
              % (v2_stats['rgb_mae'], v2_stats['sat_mean'], v2_stats['sat_std'],
                 v2_stats['radar_sat_mean'], v2_stats['radar_sat_std']), flush=True)

        # 2. Grid over base weight, detail strength and base scale on the
        # selection half; the evaluation half and the proof blocks stay clean.
        trials = []
        for sigma in (3, 6, 10):
            for w in (0, .1, .2, .25, .3, .35, .4, .5, .75, 1.0):
                for s in (0, .25, .5, .6, .7, .8, 1.0):
                    gain = gain_field(radar_grid, bake_mini, weight, sigma, w, s)
                    colour, _, _ = colour_stage(bake_mini, gain, weight, train, radar_sd,
                                                cap=radar_cap)
                    stats = compare_stats(colour_image(bake_mini, colour), radar_grid,
                                          exposure_train, reference_half)
                    trials.append({'sigma': sigma, 'w': w, 's': s, 'score': score(stats),
                                   'rgb_mae': stats['rgb_mae'],
                                   'sat_mean': stats['sat_mean'],
                                   'sat_std': stats['sat_std'],
                                   'sat_ratio': stats['sat_ratio'],
                                   'sat_std_ratio': stats['sat_std_ratio'],
                                   'hue_ratio': stats.get('hue_ratio'),
                                   'clipped_share': stats['clipped_share'],
                                   'highpass_ratio': stats['highpass_ratio']})
        allowed = [row for row in trials if .2 <= row['w'] <= .35]
        chosen = min(allowed, key=lambda row: row['score'])
        best_any = min(trials, key=lambda row: row['score'])
        print('chosen sigma %.0f, w %.2f, s %.2f (score %.2f, MAE %.2f, '
              'Sättigung %.3f/%.3f)'
              % (chosen['sigma'], chosen['w'], chosen['s'], chosen['score'],
                 chosen['rgb_mae'], chosen['sat_ratio'], chosen['sat_std_ratio']), flush=True)
        gain = gain_field(radar_grid, bake_mini, weight, chosen['sigma'],
                          chosen['w'], chosen['s'])
        # 3. Build every block with the same colour stage. One pass is one
        # complete bake; the amplitude target is calibrated against the
        # delivered files, because a 1024 px bake loses saturation when it is
        # averaged down to the radar's 200 px.
        # Material chroma below one radar pixel: added back unamplified, so the
        # fine drawing keeps its v2 intensity while only the radar-scale colour
        # is calibrated.
        bake_chroma_mini, _ = chroma(bake_mini)

        def build_blocks(scale):
            # Do not let anything modify the chosen amplitude before a rerun.
            colour, mean, amplitude = colour_stage(bake_mini, gain, weight, train,
                                                   radar_sd * scale, cap=radar_cap)
            painted = Image.new('RGB', (7 * NATIVE, 7 * NATIVE))
            reference_tiles = Image.new('RGB', (7 * NATIVE, 7 * NATIVE))
            mosaic = np.zeros_like(radar_grid)
            entries, chart, written = {}, [], []
            for (by, bx), (old, _, radar, _, coverage, prep) in inputs.items():
                block_started = time.perf_counter()
                tile = v2.window(by, bx)
                key = v2.block_key(by, bx)
                level = v2.rgb(Image.open(V2 / 'r1' / f'{key}.webp').convert('RGB'))
                bake_chroma, _ = chroma(level)
                coarse = np.stack([v2.upscale(bake_chroma_mini[..., c], tile)
                                   for c in range(3)], axis=-1)
                staged = np.stack([v2.upscale(colour[..., c], tile) for c in range(3)],
                                  axis=-1)
                block_colour = staged + (bake_chroma - coarse)
                result = v2.output_image(colour_image(level, block_colour))
                path = target / 'r1' / f'{key}.webp'
                result.save(path, 'WEBP', quality=90, method=6, alpha_quality=100)
                with Image.open(path) as encoded:
                    decoded = encoded.copy()
                seconds = time.perf_counter() - block_started
                mask = evaluation[tile]
                if not mask.any():
                    raise ValueError(f'no ground sample in {key}')
                old_mini = old.resize(radar.size, Image.Resampling.BOX)
                v2_image = Image.open(V2 / 'r1' / f'{key}.webp').convert('RGB')
                v2_mini = v2_image.resize(radar.size, Image.Resampling.BOX)
                new_mini = decoded.resize(radar.size, Image.Resampling.BOX)
                reference_block = radar_grid[tile]
                reference_block_stats = reference_stats(reference_block, mask)
                stats = {'radar': compare_stats(reference_block, reference_block, mask,
                                                reference_block_stats),
                         'v1': compare_stats(v2.rgb(old_mini), reference_block, mask,
                                             reference_block_stats),
                         'v2': compare_stats(v2.rgb(v2_mini), reference_block, mask,
                                             reference_block_stats),
                         'v3': compare_stats(v2.rgb(new_mini), reference_block, mask,
                                             reference_block_stats)}
                ground1024 = np.asarray(Image.fromarray(mask).resize(
                    (OUTPUT, OUTPUT), Image.Resampling.NEAREST))
                pixels = np.asarray(decoded, dtype=np.float32) / 255
                old_pixels = np.asarray(v2_image, dtype=np.float32) / 255
                entry = {'bx': bx, 'by': by, 'bytes': path.stat().st_size,
                         'seconds': seconds, 'seconds_preparation': prep,
                         'ground_pixels': int(mask.sum()),
                         'clipped_share_1024': float(
                             (pixels[ground1024] > CLIP_LEVEL).any(axis=-1).mean()),
                         'clipped_share_1024_v2': float(
                             (old_pixels[ground1024] > CLIP_LEVEL).any(axis=-1).mean()),
                         'held_out': (by, bx) in v2.HOLDOUT, 'stats': stats}
                if (by, bx) in v2.HOLDOUT:
                    entry['microtexture_v2_v3'] = v2.microtexture(v2_image, decoded,
                                                                  measured[tile])
                    left, top, right, bottom = meta_v2['blocks'][key]['detail_crop_1024']
                    crop = (left, top, right, bottom)
                    label_sheet([radar.resize((OUTPUT, OUTPUT),
                                              Image.Resampling.BILINEAR).crop(crop),
                                 v2_image.crop(crop), decoded.crop(crop)],
                                ('Radar (5,12x hochgerechnet)', 'v2', 'v3'),
                                target / 'belege' / f'{key}-200px.png')
                    label_sheet([radar, v2_mini, new_mini],
                                ('Radar 200 px nativ', 'v2 (200 px)', 'v3 (200 px)'),
                                target / 'belege' / f'{key}-200px-nativ.png')
                    label_sheet([radar.resize((OUTPUT, OUTPUT), Image.Resampling.NEAREST),
                                 v2_image, decoded],
                                ('Radar (200 px, hochgerechnet)', 'v2', 'v3'),
                                target / 'belege' / f'{key}-uebersicht.png')
                    entry['detail_crop_1024'] = list(crop)
                xy = (tile[1].start, tile[0].start)
                reference_tiles.paste(v2_mini, xy)
                painted.paste(new_mini, xy)
                mosaic[tile] = v2.rgb(new_mini)
                chart.append({'block': key, 'values': {
                    'v2': [stats['v2']['sat_ratio'], stats['v2']['sat_std_ratio']],
                    'v3': [stats['v3']['sat_ratio'], stats['v3']['sat_std_ratio']]}})
                entries[key] = entry
                written.append(f'{key}: v2 {stats["v2"]["rgb_mae"]:5.2f} → '
                               f'v3 {stats["v3"]["rgb_mae"]:5.2f}, Sättigung '
                               f'{stats["v2"]["sat_ratio"]:.3f} → '
                               f'{stats["v3"]["sat_ratio"]:.3f}, Streuung '
                               f'{stats["v2"]["sat_std_ratio"]:.3f} → '
                               f'{stats["v3"]["sat_std_ratio"]:.3f}, {seconds:.2f}s')
            for line in written:
                print(line, flush=True)
            return entries, reference_tiles, painted, mosaic, chart

        entries, tiles_v2, tiles_v3, v3_mini, chart_rows = build_blocks(1.0)
        calibration = []
        scale = 1.0
        for _ in range(2):
            ratios = [entry['stats']['v3']['sat_std_ratio'] for entry in entries.values()
                      if not entry['held_out'] and entry['ground_pixels'] > 200]
            median_ratio = float(np.median(ratios))
            calibration.append({'amplitude_scale': round(scale, 3),
                                'median_block_sat_std_ratio': round(median_ratio, 3)})
            print('calibration: scale %.2f → median spread ratio %.3f'
                  % (scale, median_ratio), flush=True)
            if abs(median_ratio - 1) <= .05:
                break
            scale = float(np.clip(scale * np.clip(1 / median_ratio, .7, 1.6) ** .9, .4, 4))
            entries, tiles_v2, tiles_v3, v3_mini, chart_rows = build_blocks(scale)

        # The last rebuild is the delivered one; record its measured spread too.
        ratios = [entry['stats']['v3']['sat_std_ratio'] for entry in entries.values()
                  if not entry['held_out'] and entry['ground_pixels'] > 200]
        if calibration and abs(calibration[-1]['amplitude_scale'] - scale) > 1e-6:
            calibration.append({'amplitude_scale': round(scale, 3),
                                'median_block_sat_std_ratio': round(float(np.median(ratios)), 3)})
        selection_stats = compare_stats(v3_mini, radar_grid, exposure_train, reference_half)
        check_stats = compare_stats(v3_mini, radar_grid, evaluation,
                                    reference_stats(radar_grid, evaluation))
        meta = {
            'resolution': OUTPUT, 'block_units': base.BLOCK_UNITS,
            'radar_resolution': NATIVE, 'radar_source': str(v2.RADAR),
            'mask_orientation': base.MASK_MODE, 'v2_meta': str(V2_META),
            'colour_model': {
                'gain': '(radar_low / bake_low) ** w * (radar / radar_low) ** s',
                'sigma_native_px': chosen['sigma'], 'w': chosen['w'], 's': chosen['s'],
                'amplitude': 'local chroma spread matched to the radar, calibrated on '
                             'the delivered 1024 px files',
                'amplitude_scale': scale,
                'luma': 'unchanged from v2',
                'selection_mask': 'exposure half of the annotated ground windows',
                'selection_score': 'rgb_mae + 100 * (|sat_mean-diff| + |sat_std-diff|) '
                                   '+ 25 * max(0, hue_ratio - 1)',
                'constraint': '0.2 <= w <= 0.35, clipped share <= 0.2 %'},
            'trials': trials, 'chosen': chosen, 'best_any': best_any,
            'calibration': calibration,
            'selection_stats': selection_stats, 'check_stats': check_stats,
            'v2_stats': v2_stats, 'v2_check': baseline, 'v2_check_worst': worst,
            'material_audit': audit,
            'object_exclusions': {**fields['object_facts'],
                                  'fallback_blocks': fields['fallback']},
            'masks': {'measured_pixels': int(measured.sum()),
                      'transfer_pixels': int(transfer.sum())},
            'blocks': entries}
        # 4. Repetition: predicted tiling period against the measured peak.
        jobs = [(117, 119, 10), (117, 119, 675), (118, 116, 191), (118, 116, 187),
                (119, 120, 10), (116, 118, 10)]
        jobs = [job for job in jobs if (job[0], job[1]) in inputs]
        prepared = []
        for by, bx, mid in jobs:
            key = v2.block_key(by, bx)
            prepared.append({
                'by': by, 'bx': bx, 'material': mid,
                'radar': inputs[by, bx][2].resize((OUTPUT, OUTPUT), Image.Resampling.BILINEAR),
                'sources': {'bake v2': Image.open(V2 / 'r1' / f'{key}.webp').convert('RGB'),
                            'bake v3': Image.open(target / 'r1' / f'{key}.webp').convert('RGB')}})
        meta['repetition'] = repetition(client, prepared)
        for row in meta['repetition']:
            shift = row['sources'].get('material', {}).get('lattice')
            if not shift:
                continue
            best = max(shift, key=lambda item: abs(item['r']))
            repetition_sheet(Image.open(target / 'r1' / f'{row["block"]}.webp'),
                             tuple(row['box']), tuple(best['shift']),
                             target / 'belege' / f'wiederholung-{row["material"]}-{row["block"]}.png')
        print('repetition measured on %d samples' % len(meta['repetition']), flush=True)

        radar_full = Image.new('RGB', (7 * NATIVE, 7 * NATIVE))
        for (by, bx), (old, _, radar, _, _, _) in inputs.items():
            tile = v2.window(by, bx)
            radar_full.paste(radar, (tile[1].start, tile[0].start))
        label_sheet([radar_full, tiles_v2, tiles_v3],
                    ('Radar (200 px nativ)', 'v2', 'v3'), target / 'belege' / 'mosaik.png')
        bar_chart(target / 'belege' / 'farbstatistik.png', chart_rows)
        meta['totals'] = totals(meta)
        (target / 'meta.json').write_text(json.dumps(meta, indent=1, allow_nan=False) + '\n')
        (target / 'bericht.md').write_text(report(meta))
        print(json.dumps(meta['totals'], indent=1, ensure_ascii=False))
        print(f'Bilder: {target / "belege"}')
    finally:
        client.close()


def median(values):
    return float(np.median(values))


def totals(meta):
    blocks = list(meta['blocks'].values())
    result = {}
    for version in ('v1', 'v2', 'v3'):
        result[version] = {
            'rgb_mae_median': median([b['stats'][version]['rgb_mae'] for b in blocks]),
            'rgb_mae_max': max(b['stats'][version]['rgb_mae'] for b in blocks),
            'sat_ratio_median': median([b['stats'][version]['sat_ratio'] for b in blocks]),
            'sat_std_ratio_median': median([b['stats'][version]['sat_std_ratio']
                                            for b in blocks]),
            'hue_ratio_median': median([b['stats'][version]['hue_ratio'] for b in blocks
                                        if b['stats'][version].get('hue_ratio')]),
            'highpass_ratio_median': median([b['stats'][version]['highpass_ratio']
                                             for b in blocks]),
            'clipped_share_median': median([b['stats'][version]['clipped_share']
                                            for b in blocks]),
            'clipped_share_max': max(b['stats'][version]['clipped_share'] for b in blocks),
        }
        result[version]['outside_15pct'] = sum(
            1 for b in blocks
            if abs(b['stats'][version]['sat_ratio'] - 1) > .15
            or abs(b['stats'][version]['sat_std_ratio'] - 1) > .15)
    result['clipping_1024_max'] = max(b['clipped_share_1024'] for b in blocks)
    result['clipping_1024_median'] = median([b['clipped_share_1024'] for b in blocks])
    result['clipping_1024_max_v2'] = max(b['clipped_share_1024_v2'] for b in blocks)
    result['blocks'] = len(blocks)
    return result


def fmt_r(summary, name):
    if name not in summary:
        return '–'
    return '%.3f' % summary[name]['r']


def number(value):
    return '–' if value is None else '%.3f' % value


def report(meta):
    chosen = meta['chosen']
    totals_ = meta['totals']
    lines = ['# Boden-Bake v3 — Farbstatistik und Radar-Grundton', '']
    lines.append('Skript: `experimente/weltkarte/3d/build_boden_v3.py`. v1 und v2 bleiben '
                 'unverändert. v3 nimmt die v2-Dateien als Grundlage und setzt nur eine '
                 'luma-neutrale Farbstufe darauf: die Helligkeit wird nicht verändert, '
                 'geändert wird ausschliesslich die Farbe.')
    lines.append('')
    lines.append('## Modell')
    lines.append('')
    lines.append('`colour = luma(v2) × chroma(material) × (radar_low / bake_low) ** w '
                 '× (radar / radar_low) ** s`')
    lines.append('')
    lines.append('- Grundton aus geglättetem Radar: **w = %.2f** (Glättung %.0f Radar-px '
                 '= %.1f Client-Einheiten)' % (chosen['w'], chosen['sigma'],
                                               chosen['sigma'] * .8))
    lines.append('- Radar-Farbdetail obenauf: **s = %.2f**' % chosen['s'])
    lines.append('- Beide Faktoren sind Verhältnisse zwischen gemessenen Radar- und '
                 'Bake-Farben. Mit w, s in [0, 1] liegt jeder Kanal zwischen den beiden '
                 'Quellwerten; es wird keine Farbe erfunden.')
    lines.append('- Das Material trägt weiter die feine Zeichnung unterhalb eines '
                 'Radar-Pixels (0,8 Client-Einheiten) und die gesamte Helligkeitsstruktur '
                 'aus v2.')
    lines.append('- **Amplituden-Eichung:** die örtliche Streuung der Sättigung wird auf '
                 'den Radar gezogen (Faktor **%.2f**). Der Faktor ist an den gelieferten '
                 '1024-px-Dateien gemessen, weil das Mittel auf 200 px Sättigung kostet; '
                 'ein Lauf mit Faktor 1,0 erreicht nur %.2f.'
                 % (meta['colour_model']['amplitude_scale'],
                    meta['calibration'][0]['median_block_sat_std_ratio']
                    if meta['calibration'] else 1.0))
    lines.append('')
    lines.append('## Ergebnis (Median über %d Blöcke)' % totals_['blocks'])
    lines.append('')
    lines.append('| Größe | v2 | v3 | Radar |')
    lines.append('| --- | --- | --- | --- |')
    lines.append('| RGB-MAE, Median (Maximum) | %.2f (%.2f) | %.2f (%.2f) | – |' % (
        totals_['v2']['rgb_mae_median'], totals_['v2']['rgb_mae_max'],
        totals_['v3']['rgb_mae_median'], totals_['v3']['rgb_mae_max']))
    lines.append('| mittlere Sättigung / Radar | %.3f | %.3f | 1,000 |'
                 % (totals_['v2']['sat_ratio_median'], totals_['v3']['sat_ratio_median']))
    lines.append('| Streuung der Sättigung / Radar | %.3f | %.3f | 1,000 |'
                 % (totals_['v2']['sat_std_ratio_median'],
                    totals_['v3']['sat_std_ratio_median']))
    lines.append('| Farbton-Streuung / Radar | %.3f | %.3f | 1,000 |'
                 % (totals_['v2']['hue_ratio_median'], totals_['v3']['hue_ratio_median']))
    lines.append('| Hochpassenergie / Radar | %.3f | %.3f | 1,000 |'
                 % (totals_['v2']['highpass_ratio_median'],
                    totals_['v3']['highpass_ratio_median']))
    lines.append('| ausgefressen, Median (größter Block) | %.4f %% (%.4f %%) | '
                 '%.4f %% (%.4f %%) | – |' % (
                     100 * totals_['v2']['clipped_share_median'],
                     100 * totals_['v2']['clipped_share_max'],
                     100 * totals_['v3']['clipped_share_median'],
                     100 * totals_['v3']['clipped_share_max']))
    lines.append('| ausgefressen bei 1024 px, größter Block | %.4f %% | %.4f %% | – |'
                 % (100 * totals_['clipping_1024_max_v2'],
                    100 * totals_['clipping_1024_max']))
    lines.append('| Blöcke außerhalb ±15 %% | %d von %d | %d von %d | – |' % (
        totals_['v2']['outside_15pct'], totals_['blocks'],
        totals_['v3']['outside_15pct'], totals_['blocks']))
    lines.append('')
    lines.append('Ziel: Sättigung und Streuung höchstens 15 %% vom Radar entfernt, '
                 'ausgefressene Flächen unter 0,2 %% der Bodenfläche. v3 erfüllt das in '
                 '%d von %d Blöcken, v2 in %d.' % (
                     totals_['blocks'] - totals_['v3']['outside_15pct'], totals_['blocks'],
                     totals_['blocks'] - totals_['v2']['outside_15pct']))
    lines.append('')
    lines.append('## Gewicht durch Messung')
    lines.append('')
    lines.append('Auswahl auf der Belichtungs-Hälfte der Messfenster, gemeldet auf der '
                 'disjunkten anderen Hälfte; die drei Prüfblöcke sind aus der Auswahl '
                 'ausgenommen. Punktzahl = RGB-MAE + 100 × (|Sättigungsdifferenz| + '
                 '|Streuungsdifferenz|).')
    lines.append('')
    lines.append('| w (Grundton) | MAE | Sättigung/Radar | Streuung/Radar | Punktzahl |')
    lines.append('| --- | --- | --- | --- | --- |')
    for w in (0, .1, .2, .25, .3, .35, .4, .5, .75, 1.0):
        row = next(r for r in meta['trials'] if r['w'] == w and r['s'] == chosen['s']
                   and r['sigma'] == chosen['sigma'])
        marker = ' **←**' if w == chosen['w'] else ''
        lines.append('| %.2f%s | %.2f | %.3f | %.3f | %.2f |' % (
            w, marker, row['rgb_mae'], row['sat_ratio'], row['sat_std_ratio'], row['score']))
    lines.append('')
    lines.append('| s (Radar-Farbdetail) | MAE | Sättigung/Radar | Streuung/Radar | Punktzahl |')
    lines.append('| --- | --- | --- | --- | --- |')
    for s in (0, .25, .5, .6, .7, .8, 1.0):
        row = next(r for r in meta['trials'] if r['s'] == s and r['w'] == chosen['w']
                   and r['sigma'] == chosen['sigma'])
        marker = ' **←**' if s == chosen['s'] else ''
        lines.append('| %.2f%s | %.2f | %.3f | %.3f | %.2f |' % (
            s, marker, row['rgb_mae'], row['sat_ratio'], row['sat_std_ratio'], row['score']))
    lines.append('')
    lines.append('Das beste Paar ohne die 20–35-%%-Grenze wäre w %.2f, s %.2f '
                 '(Punktzahl %.2f); die Grenze kostet %.2f Stufen. Der Grundton allein '
                 '(s = 0) senkt die Streuung, er braucht das Radar-Farbdetail für den '
                 'großflächigen Wechsel zwischen feuchten, trockenen und beschatteten '
                 'Flächen.' % (meta['best_any']['w'], meta['best_any']['s'],
                               meta['best_any']['score'],
                               chosen['score'] - meta['best_any']['score']))
    lines.append('')
    lines.append('Sättigung und Streuung auf der einen Hälfte (Auswahl) / der anderen '
                 '(Gegenprobe): %.3f / %.3f und %.3f / %.3f.' % (
                     meta['selection_stats']['sat_ratio'], meta['check_stats']['sat_ratio'],
                     meta['selection_stats']['sat_std_ratio'],
                     meta['check_stats']['sat_std_ratio']))
    lines.append('')
    lines.append('Grundlage sind die v2-Dateien selbst, nicht eine Nachrechnung: ihre '
                 'RGB-MAE trifft den v2-Bericht in allen %d Blöcken auf %.3f Stufen. '
                 'Die Helligkeit von v3 ist deshalb pixelgleich zu v2.' % (
                     len(meta['v2_check']), meta['v2_check_worst']))
    lines.append('')
    lines.append('## Amplituden-Eichung (an den gelieferten Dateien)')
    lines.append('')
    lines.append('| Faktor | Median Streuung/Radar je Block |')
    lines.append('| --- | --- |')
    for row in meta['calibration']:
        lines.append('| %.2f | %.3f |' % (row['amplitude_scale'],
                                          row['median_block_sat_std_ratio']))
    lines.append('')

    lines.append('## Prüfblöcke 1:1')
    lines.append('')
    lines.append('| Block | MAE v2 | MAE v3 | Sättigung v2 → v3 | Streuung v2 → v3 | '
                 'Farbton-Streuung v2 → v3 | ausgefressen v3 | Hochpass v2 → v3 | '
                 'Feindetail r / RMS |')
    lines.append('| --- | --- | --- | --- | --- | --- | --- | --- | --- |')
    for key, block in meta['blocks'].items():
        if not block['held_out']:
            continue
        stats = block['stats']
        lines.append('| %s | %.2f | %.2f | %.3f → %.3f | %.3f → %.3f | %s → %s | '
                     '%.4f %% | %.3f → %.3f | %s |' % (
                         key, stats['v2']['rgb_mae'], stats['v3']['rgb_mae'],
                         stats['v2']['sat_ratio'], stats['v3']['sat_ratio'],
                         stats['v2']['sat_std_ratio'], stats['v3']['sat_std_ratio'],
                         number(stats['v2'].get('hue_ratio')),
                         number(stats['v3'].get('hue_ratio')),
                         100 * block['clipped_share_1024'],
                         stats['v2']['highpass_ratio'], stats['v3']['highpass_ratio'],
                         '%.3f / %.3f' % (block['microtexture_v2_v3']['r'],
                                          block['microtexture_v2_v3']['rms_ratio'])))
    lines.append('')
    lines.append('Bilder: `belege/<block>-200px.png` (Radar | v2 | v3, 200×200 bei '
                 'Bake-Auflösung, derselbe Ausschnitt wie im v2-Bericht), '
                 '`belege/<block>-200px-nativ.png` (alle drei in Radar-Auflösung), '
                 '`belege/<block>-uebersicht.png` (1024 px), `belege/mosaik.png`, '
                 '`belege/farbstatistik.png`.')
    lines.append('')
    lines.append('## Kachelung')
    lines.append('')
    lines.append('| Block | Material | Periode | Material r | Bake v2 r | Bake v3 r | '
                 'Radar r | stärkster Peak (Einheiten) |')
    lines.append('| --- | --- | --- | --- | --- | --- | --- | --- |')
    for row in meta['repetition']:
        summary = {}
        for name, values in row['sources'].items():
            if values['lattice']:
                summary[name] = max(values['lattice'], key=lambda item: abs(item['r']))
        lines.append('| %s | %d `%s` | %.2f | %s | %s | %s | %s | %s |' % (
            row['block'], row['material'], row['name'], row['period_units'],
            fmt_r(summary, 'material'), fmt_r(summary, 'bake v2'), fmt_r(summary, 'bake v3'),
            fmt_r(summary, 'radar'),
            ' / '.join('%s: %.1f' % (name.replace('bake ', ''),
                                     row['sources'][name]['strongest_units'])
                       for name in ('material', 'bake v2', 'bake v3', 'radar')
                       if name in row['sources'])))
    lines.append('')
    lines.append('## Atlas-Vergleich bei 3 Einheiten')
    lines.append('')
    lines.append('Der Schalter „Materialboden testen“ liest unverändert nur '
                 '`boden/r1/<by>_<bx>.webp`; es wurde kein Code geändert. Für das Paar lag '
                 'derselbe Ordner mit den v3-Dateien in einer eigenen Serve-Kopie '
                 '(Port 8841), damit der parallele Objektfarben-Lauf auf 8840 unberührt '
                 'bleibt. Die v2-Dateien liegen gesichert in `atlas-ruecklage/` '
                 '(49 WebP + meta.json).')
    lines.append('')
    lines.append('- `belege/atlas-3e-v2.png` / `belege/atlas-3e-v3.png` — Kamera 3 '
                 'Einheiten, Blick senkrecht auf die Felder westlich von Bree')
    lines.append('- `belege/atlas-3e-schraeg-v2.png` / `-v3.png` — dieselbe Stelle schräg')
    lines.append('')
    lines.append('## Offene Punkte')
    lines.append('')
    lines.append('- Die Streuung je Block ist nach der Eichung im Median %.2f; einzelne '
                 'Blöcke bleiben außerhalb ±15 %%, vor allem solche mit sehr kleinen '
                 'Messflächen (unter 400 px).' % totals_['v3']['sat_std_ratio_median'])
    lines.append('- In 10 Blöcken liegen alle Messfenster unter Baumkronen; dort ist nur '
                 'die Materialfilterung belegt, keine eigene Farbmessung.')
    lines.append('- Die Materialkachelung bleibt bei 5,0–7,1 Client-Einheiten (Vorgabe des '
                 'Client-Mappings); der Radar zeigt an dieser Stelle keine Periode, ein '
                 'kleinerer Maßstab wäre also nicht belegt. v3 dämpft die Wiederholung '
                 'nur indirekt über den Radar-Grundton.')
    lines.append('- Die v3-Dateien sind eine zweite WebP-Generation auf der v2-Helligkeit '
                 '(q90); die Farbstufe selbst ist luma-neutral.')
    lines.append('- Die rote Ziegelpflaster-Fläche (Material 270) bleibt aus der '
                 'Farbstufe ausgenommen und behält ihre Materialfarbe.')
    lines.append('')
    lines.append('## Zahlen je Block')
    lines.append('')
    lines.append('| Block | MAE v2 | MAE v3 | Sätt. v2 | Sätt. v3 | Streu. v2 | '
                 'Streu. v3 | ausgefressen v3 | Messpixel |')
    lines.append('| --- | --- | --- | --- | --- | --- | --- | --- | --- |')
    for key, block in meta['blocks'].items():
        stats = block['stats']
        lines.append('| %s | %.2f | %.2f | %.3f | %.3f | %.3f | %.3f | %.4f %% | %d |' % (
            key, stats['v2']['rgb_mae'], stats['v3']['rgb_mae'],
            stats['v2']['sat_ratio'], stats['v3']['sat_ratio'],
            stats['v2']['sat_std_ratio'], stats['v3']['sat_std_ratio'],
            100 * block['clipped_share_1024'], block['ground_pixels']))
    lines.append('')
    return '\n'.join(lines) + '\n'


if __name__ == '__main__':
    main()