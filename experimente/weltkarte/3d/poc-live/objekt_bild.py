#!/usr/bin/env python3
"""One building and one leaf albedo: current export against the native DXT.

The atlas exports a 1024x2048 building sheet at 256x512 and a 1024 leaf sheet
at 512. This writes a side-by-side crop at the same display size and measures
the edge energy (variance of the Laplacian) of both.

    python3 experimente/weltkarte/3d/poc-live/objekt_bild.py
"""
from __future__ import annotations

import io
import json
import struct
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from build_object import CLIENT, DatArchive
from probe_terrain_surfaces import decode_surface

AUS = Path.home() / '.cache/llb-weltkarte-poc-live/bilder'
TEXTE = Path.home() / '.cache/llb-weltkarte-3d/welt/objekte/texturen'
PROBEN = [('41133969', 'Haus: Stein, Fachwerk, Schindel', 'client_highres.dat', 256, 512, 256, False),
          ('41008A48', 'Baum: Blattwerk mit Alpha (Array 128)', 'client_highres.dat', 512, 512, 128, True)]


def native(did, archive):
    with DatArchive(CLIENT / archive) as dat:
        data = dat.read(int(did, 16))
        if data is None:
            raise SystemExit(f'{did} missing in {archive}')
        image, _ = decode_surface(data)
        return image.convert('RGBA')


def energie(image):
    # Laplacian in the 0..255 domain; PIL's kernel offsets by +128, so the
    # variance is the same but the mean is not.
    lap = image.convert('L').filter(
        ImageFilter.Kernel((3, 3), [0, 1, 0, 1, -4, 1, 0, 1, 0], scale=1, offset=128))
    return float(ImageStat.Stat(lap).var[0])


def main():
    AUS.mkdir(parents=True, exist_ok=True)
    kacheln = []
    zahlen = []
    for did, name, archive, export_w, export_h, array_size, mit_alpha in PROBEN:
        gross = native(did, archive)
        klein = Image.open(TEXTE / f'{did}.webp').convert('RGBA')
        if array_size and max(klein.size) != array_size:
            klein = klein.resize((array_size, array_size), Image.Resampling.LANCZOS)
        if mit_alpha:
            grund = Image.new('RGBA', gross.size, (58, 74, 42, 255))
            gross = Image.alpha_composite(grund, gross).convert('RGB')
            grund = Image.new('RGBA', klein.size, (58, 74, 42, 255))
            klein = Image.alpha_composite(grund, klein).convert('RGB')
        else:
            gross = gross.convert('RGB')
            klein = klein.convert('RGB')
        # same relative crop, 40 % of the short edge
        w, h = gross.size
        breite, hoehe = int(w * 0.4), int(h * 0.4)
        x0, y0 = (w - breite) // 2, (h - hoehe) // 2
        ausschnitt = gross.crop((x0, y0, x0 + breite, y0 + hoehe))
        # the exported sheet keeps the aspect; crop the same relative window
        kw, kh = klein.size
        kb, kH = int(kw * 0.4), int(kh * 0.4)
        kx, ky = (kw - kb) // 2, (kh - kH) // 2
        klein_ausschnitt = klein.crop((kx, ky, kx + kb, ky + kH))
        ziel = 512
        links = klein_ausschnitt.resize((ziel, ziel), Image.Resampling.NEAREST)
        rechts = ausschnitt.resize((ziel, ziel), Image.Resampling.LANCZOS)
        kachel = Image.new('RGB', (ziel * 2 + 8, ziel + 34), '#151a13')
        kachel.paste(links, (0, 34)); kachel.paste(rechts, (ziel + 8, 34))
        draw = ImageDraw.Draw(kachel)
        draw.text((6, 8), f'{name} · Array {array_size}²', fill='#c9d1c3')
        draw.text((ziel + 14, 8), f'Client nativ {w}×{h}', fill='#d8b45a')
        kacheln.append(kachel)
        links_gross = klein_ausschnitt.resize(ausschnitt.size, Image.Resampling.BICUBIC)
        zahlen.append({'textur': did, 'name': name, 'native': [w, h],
                       'export': [export_w, export_h], 'array': array_size,
                       'kantenEnergieExport': round(energie(links_gross), 1),
                       'kantenEnergieNativ': round(energie(ausschnitt), 1)})
    breite = max(k.width for k in kacheln)
    hoehe = sum(k.height for k in kacheln) + 8 * (len(kacheln) - 1)
    blatt = Image.new('RGB', (breite, hoehe), '#0f130e')
    y = 0
    for kachel in kacheln:
        blatt.paste(kachel, (0, y)); y += kachel.height + 8
    blatt.save(AUS / 'objekt-textur-export-vs-nativ.png')
    (AUS / 'objekt-textur-messung.json').write_text(json.dumps(zahlen, indent=1))
    print(json.dumps(zahlen, indent=1))


if __name__ == '__main__':
    main()
