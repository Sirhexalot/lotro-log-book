#!/usr/bin/env python3
"""Measure the captured Bree frames and write the matched façade crops."""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

OUT = Path.home() / '.cache/llb-weltkarte-poc-live/objektszene'
# Same 1440 × 778 canvas and camera, west façade of Bree mesh 0600083D.
FACADE = (685, 529, 1045, 616)


def image(name):
    return Image.open(OUT / f'{name}.png').convert('RGB')


def compare(name1, name2):
    diff = ImageChops.difference(image(name1), image(name2))
    changed = sum(max(rgb) > 2 for rgb in diff.get_flattened_data())
    return dict(pixelsDeltaOver2=changed, percent=changed / (diff.width * diff.height) * 100,
                meanRgb=ImageStat.Stat(diff).mean, bounds=diff.getbbox())


def detail(image):
    gray = image.convert('L')
    width, height = gray.size
    along_x = ImageChops.difference(gray.crop((0, 0, width - 1, height)),
                                    gray.crop((1, 0, width, height)))
    along_y = ImageChops.difference(gray.crop((0, 0, width, height - 1)),
                                    gray.crop((0, 1, width, height)))
    return (ImageStat.Stat(along_x).mean[0] + ImageStat.Stat(along_y).mean[0]) / 2


def main():
    modes = ('alt', 'native-alt', 'client')
    crops = [image('wand-' + mode).crop(FACADE) for mode in modes]
    strip = Image.new('RGB', (crops[0].width * len(crops), crops[0].height))
    for i, crop in enumerate(crops):
        strip.paste(crop, (crop.width * i, 0))
    strip.resize((strip.width * 2, strip.height * 2), Image.Resampling.NEAREST).save(
        OUT / 'wand-detail-alt-native-client.png')
    values = {
        'facadeCropXYXY': FACADE,
        'facadeMeanNeighborLumaDifference': dict(zip(modes, map(detail, crops))),
        'nativeResolutionControl': compare('wand-alt', 'wand-native-alt'),
        'objectCastShadows': compare('schatten-mit-objekten', 'schatten-nur-gelaende'),
        'twoAddedBirches': compare('birken-mit', 'birken-ohne'),
    }
    (OUT / 'pixelvergleich.json').write_text(json.dumps(values, indent=2))
    print(json.dumps(values, indent=2))


if __name__ == '__main__':
    main()
