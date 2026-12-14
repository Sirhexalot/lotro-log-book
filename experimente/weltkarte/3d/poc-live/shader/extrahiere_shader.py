#!/usr/bin/env python3
"""Extract the client's generated GLSL from the terrain shader records.

The terrain shader lives in `client_general.dat`, record family 0x2B. The
nine records that carry the landscape constant set are listed below; this
script dumps every GLSL block they hold, plus the constant-table names with
their byte offsets, into `glsl/` next to this file.

Nothing is interpreted or rewritten: each block is written byte for byte
(decoded as latin-1 so the file stays text). The block name follows the
record ID, the block ordinal and the block kind (vs/ps), read from
`gl_Position` versus `gl_FragColor`.

Run:
    python3 extrahiere_shader.py

Needs the exporter package (`~/Developer/Lotro/lotro-dat-exporter`) and the
installed client. Output lands in `glsl/` in this folder.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / 'Developer' / 'Lotro' / 'lotro-dat-exporter'))
from llb.dat.archive import DatArchive  # noqa: E402

CLIENT = Path.home() / 'Applications' / 'Games' / 'Der Herr der Ringe Online'
HIER = Path(__file__).resolve().parent
ZIEL = HIER / 'glsl'

# Records that carry the landscape / terrain constant set (docs/todos/shader-und-highres.md).
LANDSCHAFT = [
    0x2B0009C7, 0x2B0009CD, 0x2B0009D1, 0x2B0009D8, 0x2B0009DD,
    0x2B000A0A, 0x2B000A0B, 0x2B000A1D, 0x2B000A96,
]
# The primary terrain record, called out in the task.
HAUPT = 0x2B0009C7
ALLE = False

# A GLSL block is a printable run that starts at '#version' and ends with '}\n'
# just before binary constant/texture tables.
TEXT_BYTE = set(range(0x20, 0x7F)) | {0x09, 0x0A, 0x0D}


def block_von(data: bytes, start: int) -> bytes:
    """Take the printable run at `start`, trimmed to its last closing brace."""
    end = start
    while end < len(data) and data[end] in TEXT_BYTE:
        end += 1
    roh = data[start:end]
    # The run can trail a stray control byte; cut after the final '}'.
    letzte = roh.rfind(b'}')
    return roh[:letzte + 1] + b'\n' if letzte >= 0 else roh


def art(block: bytes) -> str:
    if b'gl_Position' in block or b'ftransform' in block:
        return 'vs'
    if b'gl_FragColor' in block or b'gl_FragData' in block:
        return 'ps'
    return 'gs'


def konstante_texte(data: bytes) -> list[str]:
    """Name and byte offset of every constant, straight from the table."""
    treffer = []
    for m in re.finditer(rb'([A-Za-z ]{2,16}Constants)', data):
        treffer.append(m.group(1).decode('latin1').strip())
    # The per-entry records are: length byte, name, offset u32, size u32, type u8.
    namen = []
    for m in re.finditer(rb'[\x08-\x40](c_[A-Za-z0-9_]{2,63})', data):
        name = m.group(1).decode('latin1')
        p = m.end()
        if p + 9 > len(data):
            continue
        import struct
        offset, size = struct.unpack_from('<II', data, p)
        namen.append((name, offset, size))
    gesehen, sauber = set(), []
    for name, offset, size in namen:
        if name in gesehen:
            continue
        gesehen.add(name)
        sauber.append((name, offset, size))
    return sauber


def main() -> None:
    global ALLE
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--alle', action='store_true', help='also dump the 8 sibling landscape records block by block')
    ALLE = ap.parse_args().alle
    ZIEL.mkdir(parents=True, exist_ok=True)
    general = DatArchive(CLIENT / 'client_general.dat').open()
    bericht = []
    for did in LANDSCHAFT:
        data = general.read(did)
        if data is None:
            bericht.append(f'{did:08X}: fehlt')
            continue
        starts = [m.start() for m in re.finditer(rb'#version', data)]
        zeilen = [f'{did:08X}: {len(data)} B, {len(starts)} GLSL-Bloecke']
        for i, start in enumerate(starts):
            block = block_von(data, start)
            k = art(block)
            if did == HAUPT or ALLE:
                datei = ZIEL / f'{did:08X}-{i:02d}-{k}.glsl'
                datei.write_bytes(block)
                zeilen.append(f'  {datei.name:28s} {len(block):6d} B')
        # per-record index of the block list (kind + samplers)
        index = []
        for i, start in enumerate(starts):
            block = block_von(data, start)
            k = art(block)
            sam = sorted(set(re.findall(rb'sampler2D\s+(\w+)', block)))
            index.append(f'{i:02d} {start:#09x} {k} samplers={[s.decode() for s in sam]}')
        (ZIEL / f'{did:08X}-index.txt').write_text('\n'.join(index) + '\n')
        # the constant table follows the blocks; dump the names once per record
        ks = konstante_texte(data)
        if ks:
            with (ZIEL / f'{did:08X}-konstanten.txt').open('w') as f:
                for name, offset, size in ks:
                    f.write(f'{offset:#06x} {size:5d}  {name}\n')
        bericht.append('\n'.join(zeilen))
    (ZIEL / 'UEBERSICHT.txt').write_text('\n\n'.join(bericht) + '\n')
    print('\n'.join(bericht))

    # For the main record also make a human index of the block list.
    data = general.read(HAUPT)
    starts = [m.start() for m in re.finditer(rb'#version', data)]
    index = []
    for i, start in enumerate(starts):
        block = block_von(data, start)
        k = art(block)
        # Which samplers / defines name the block, useful to spot variants.
        sam = sorted(set(re.findall(rb'sampler2D\s+(\w+)', block)))
        index.append(f'{i:02d} {start:#09x} {k} '
                     f'samplers={[s.decode() for s in sam]}')
    (ZIEL / f'{HAUPT:08X}-index.txt').write_text('\n'.join(index) + '\n')
    print()
    print(f'Index geschrieben: {HAUPT:08X}-index.txt')


if __name__ == '__main__':
    main()
