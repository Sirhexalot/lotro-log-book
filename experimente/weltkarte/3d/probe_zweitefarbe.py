"""Measure the second-colour acceptance images and the client reference.

Reads the screenshots of probe_zweitefarbe.js (same camera, same frame, only the
UV multiplier of the second colour differs) and reports

- the mean colour and contrast of one fixed wall crop (the same rectangle for
  every variant, so the numbers are comparable),
- how many pixels differ from the "off" image and by how much,
- for the client reference: the same figures over the plaster/timber wall of
  the in-game Bree view (overview.jpg, bottom-left panel) plus the bright/dark
  split that separates plaster from timber.

Nothing is guessed: the crop rectangles stand in this file and are printed with
the numbers.
"""
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

BASE = Path.home() / '.cache' / 'llb-boden-back' / 'hausmaterial' / 'bilder'
REFERENCE = Path.home() / '.cache' / 'llb-boden-back' / 'bree-client-vergleich' / 'overview.jpg'
# Wall crop inside the acceptance camera's frame: plaster field with its timber
# frame, no roof, no ground. Overridden by basis/crop.json when present.
CROP_FILE = BASE / 'crop.json'
CROP = tuple(json.loads(CROP_FILE.read_text())) if CROP_FILE.is_file() else (350, 530, 940, 700)
# Client reference: the plaster/timber wall in the bottom-left panel of
# overview.jpg (in-game screenshot of the same house type, daylight).
REFERENCE_CROP = (60, 485, 330, 700)


def stats(image):
    stat = ImageStat.Stat(image)
    values = sorted(image.convert('L').get_flattened_data())
    low = values[int(len(values) * 0.1)]
    high = values[int(len(values) * 0.9)]
    return {
        'mittel': [round(value, 1) for value in stat.mean],
        'streuung': [round(value, 1) for value in stat.stddev],
        'luma10': low, 'luma90': high, 'kontrast10_90': high - low,
    }


def main():
    images = {}
    for path in sorted(BASE.glob('haus-*.png')):
        images[path.stem.replace('haus-', '')] = Image.open(path).convert('RGB')
    if 'aus' not in images:
        raise SystemExit('haus-aus.png fehlt')
    out = {'crop': list(CROP), 'varianten': {}, 'referenz': {}}
    base = images['aus']
    for name, image in images.items():
        crop = image.crop(CROP)
        row = stats(crop)
        if name != 'aus':
            diff = ImageChops.difference(crop, base.crop(CROP))
            changed = sum(1 for px in diff.get_flattened_data() if max(px) > 2)
            row['geaendertAb2Punkten'] = changed
            row['anteilGeaendert'] = round(changed / (crop.width * crop.height), 4)
            row['differenzMittel'] = [round(value, 1) for value in ImageStat.Stat(diff).mean]
        out['varianten'][name] = row
        crop.save(BASE / f'wand-{name}.png')
    if REFERENCE.is_file():
        reference = Image.open(REFERENCE).convert('RGB')
        crop = reference.crop(REFERENCE_CROP)
        out['referenz'] = {'datei': str(REFERENCE), 'crop': list(REFERENCE_CROP), **stats(crop)}
        crop.resize((crop.width * 2, crop.height * 2), Image.Resampling.NEAREST) \
            .save(BASE / 'referenz-wand.png')
    order = [name for name in ('aus', 'skala-1.0', 'skala-0.5', 'skala-2.0') if name in images]
    if len(order) >= 2:
        crops = [images[name].crop(CROP) for name in order]
        strip = Image.new('RGB', (crops[0].width * len(crops), crops[0].height))
        for index, crop in enumerate(crops):
            strip.paste(crop, (crop.width * index, 0))
        strip.save(BASE / 'wand-strip.png')
        out['streifen'] = order
    (BASE / 'messung-haus.json').write_text(json.dumps(out, indent=1), encoding='utf-8')
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
