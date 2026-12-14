#!/usr/bin/env python3
"""Verify the Bree terrain grids and extract local texture specimens."""
import argparse
import io
import math
import struct
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from statistics import correlation, median

from PIL import Image, ImageDraw

from build_object import CLIENT, DatArchive
from llb.dat.heightmap import height_map_id, read_height_map


TARGET = Path.home() / '.cache' / 'llb-haus-probe'
PATCH = 0x80517575
BLOCK_SIZE = 33
SAMPLES = BLOCK_SIZE ** 2
GRID_END = 8 + 9 * SAMPLES * 5


def surface_words(data):
    return tuple(struct.unpack_from('<I', data, GRID_END + 5 + 66 * n)[0] for n in range(9))


def decode_surface(data):
    did, flags, width, height, format_code, size = struct.unpack_from('<6I', data)
    payload = data[24:]
    if len(payload) != size:
        raise ValueError(f'Surface {did:08X}: unexpected payload {len(payload)} != {size}')
    if format_code == 20:
        image = Image.frombytes('RGB', (width, height), payload, 'raw', 'BGR')
    elif format_code == 21:
        image = Image.frombytes('RGBA', (width, height), payload, 'raw', 'BGRA')
    else:
        fourcc = struct.pack('<I', format_code)
        if fourcc not in (b'DXT1', b'DXT3', b'DXT5'):
            raise ValueError(f'Surface {did:08X}: unsupported format {format_code}')
        header = struct.pack('<7I44x2I4s20xI16x', 124, 0x81007, height, width,
                             size, 0, 0, 32, 4, fourcc, 0x1000)
        image = Image.open(io.BytesIO(b'DDS ' + header + payload)).convert('RGBA')
    return image, (did, flags, width, height, format_code, size)


def read_surface(archives, did):
    for archive in archives:
        data = archive.read(did)
        if data is not None:
            image, (_, flags, w, h, fmt, size) = decode_surface(data)
            print(f'{did:08X} {archive.path.name}: {w}×{h}, format {fmt:#x}, flags {flags}, {size} bytes,',
                  'channel ranges', image.getextrema())
            return image
    print(f'{did:08X} absent from checked texture archives')
    return None


def probe(client, target):
    target.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        def archive(name):
            return stack.enter_context(DatArchive(client / f'client_{name}'))

        cells = archive('cell_1.dat')
        ids = sorted(did for did in cells.index() if did >> 16 == 0x8051)
        grid_counts = Counter()
        surfaces = Counter()
        for did in ids:
            data = cells.read(did)
            grid_counts[struct.unpack_from('<I', data, 4)[0]] += 1
            surfaces[surface_words(data)] += 1
        print('0x8051 grid counts:', grid_counts)
        for words, count in surfaces.items():
            print('tail pattern in', count, 'records:', [f'{word:08X}' for word in words])
        tile = cells.read(PATCH)
        assert struct.unpack_from('<2I', tile) == (PATCH, 9 * SAMPLES)
        grid = list(struct.iter_unpack('<HBBB', tile[8:GRID_END]))
        for n in range(9):
            dx, dy = divmod(n, 3)
            x, y = 117 + dx, 117 + dy
            did = height_map_id(1, x, y)
            reference = read_height_map(cells.read(did), did).values
            rows = grid[n * SAMPLES:(n + 1) * SAMPLES]
            matched = sum(rows[j * BLOCK_SIZE + i][0] == reference[i * BLOCK_SIZE + j]
                          for i in range(BLOCK_SIZE) for j in range(BLOCK_SIZE))
            lengths = [math.hypot(*((channel - 127.5) / 127.5 for channel in sample[1:]))
                       for sample in rows]
            assert matched == SAMPLES and all(abs(length - 1) < 0.02 for length in lengths)
            print(f'{PATCH:08X} patch {n}, block {x}/{y}: {matched}/{SAMPLES} height matches;',
                  [(min(c), max(c)) for c in zip(*rows)], 'normal lengths',
                  tuple(round(v, 4) for v in (min(lengths), median(lengths), max(lengths))),
                  'first', rows[:4])
            if (x, y) == (119, 117):
                inner = [j * BLOCK_SIZE + i for j in range(1, 32) for i in range(1, 32)]
                for channel, offset in ((1, 1), (3, BLOCK_SIZE)):
                    slopes = [rows[k - offset][0] - rows[k + offset][0] for k in inner]
                    print('normal channel', channel, 'vs negative height gradient:',
                          round(correlation([rows[k][channel] for k in inner], slopes), 4))

        texture_ids = surface_words(tile)
        for did in (0x80510000, PATCH, 0x80517875):
            data = cells.read(did)
            print(f'{did:08X}, {len(data)} bytes:', [f'{n:08X}' for n in surface_words(data)])
        block = cells.read(0x80417775)
        print('80417775:', len(block), block.hex(' '))
        print('sorted 8051 index for 80517575:', ids.index(PATCH), '; index 719:', f'{ids[719]:08X}')

        general = archive('general.dat')
        sources = [archive(name) for name in ('surface.dat', 'highres.dat', 'surface_aux_1.datx',
                                              'surface_aux_2.datx', 'highres_aux_1.datx',
                                              'highres_aux_2.datx', 'highres_aux_3.datx')]
        lookup = (cells, general, *sources, archive('gamelogic.dat'), archive('mesh.dat'))
        for did in (0x0BB8, 0x0BC3):
            print(f'Literal DID {did:08X}, hits:',
                  [a.path.name for a in lookup if a.entry(did) is not None])
        samples = []
        for did in texture_ids:
            image = read_surface(sources, did)
            if image is not None:
                samples.append((did, image))
        for did in (0x40000BB8, 0x40000BC3):
            data = general.read(did)
            identifier, kind, count = struct.unpack_from('<IBI', data)
            assert identifier == did and kind == 2 and len(data) == 17 + 4 * count
            refs = struct.unpack_from(f'<{count}I', data, 9)
            print(f'{did:08X}:', kind, count, [f'{ref:08X}' for ref in refs], 'tail', data[-8:].hex(' '))
            for ref in refs[:2]:
                image = read_surface(sources, ref)
                if image is not None:
                    samples.append((ref, image))
        stage = general.read(0x3000132D)
        print('3000132D typed texture bindings:',
              [tuple(f'{v:08X}' for v in struct.unpack_from('<IHIIIB', stage, offset))
               for offset in (8, 27)])
        print('30000BC3 literal color candidate:', struct.unpack_from('<4f', general.read(0x30000BC3), 60))
        sheet = Image.new('RGB', (4 * 154, ((len(samples) + 3) // 4) * 153), '#dedede')
        for i, (did, image) in enumerate(samples):
            image.save(target / f'{did:08X}.png')
            preview = image.convert('RGB').resize((128, 128), Image.Resampling.NEAREST)
            x, y = i % 4 * 154, i // 4 * 153
            sheet.paste(preview, (x + 12, y))
            ImageDraw.Draw(sheet).text((x + 12, y + 131), f'{did:08X} {image.width}×{image.height}', fill='black')
        sheet.save(target / 'terrain-surfaces.png')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', type=Path, default=CLIENT)
    parser.add_argument('--ziel', type=Path, default=TARGET)
    args = parser.parse_args()
    probe(args.client.expanduser(), args.ziel.expanduser())
