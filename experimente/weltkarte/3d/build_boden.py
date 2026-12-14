#!/usr/bin/env python3
"""Bake real ground images per land block from the local client data (offline).

Reads one region's ``client_cell_<region>.dat`` (height map + material layers +
triangle index buffer per block), the region's material table from
``client_general.dat`` and the texture/mask surfaces, and composites every
layer in ascending ``DepthIndex`` order with its A8 mask.  Writes 1024x1024
WebP files and one ``meta.json``.  The live viewer, ``welt.js``,
``serve_welt.py``, ``build_welt.py`` and ``check_welt.js`` are not touched.

A record may hold more than one layer table (an interior's floor and its
ceiling/underside) and a 32x32 base material grid behind the triangle indices;
the reader keeps both, the bake stays on the floor table.

    python3 experimente/weltkarte/3d/build_boden.py back
    python3 experimente/weltkarte/3d/build_boden.py uv
    python3 experimente/weltkarte/3d/build_boden.py proof

Output: ``~/.cache/llb-boden-back/`` (bakes, proofs, meta.json) and
``~/.cache/llb-boden-probe/`` (UV measurement crops).
"""
from __future__ import annotations

import argparse
import json
import math
import struct
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from statistics import correlation

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat

from build_object import CLIENT, DatArchive
from llb.dat.heightmap import read_height_map
from probe_terrain_surfaces import decode_surface

BLOCK_UNITS = 160.0
HEIGHT_SCALE = 2000.0 / 65535.0
MATERIALS_ID = 0x19000000
# Region -> material table, as the client's regional definitions in
# ``client_general.dat`` (records 0f0000*, table id in their last four bytes)
# name them.  Region 1 keeps the historic id, so its output is untouched; the
# other four tables are read with the same row validation.
REGION_MATERIALS = {1: 0x19000000, 2: 0x19000001, 3: 0x19000002,
                    4: 0x19000007, 5: 0x19000007, 6: 0x1900000A,
                    14: 0x19000001}
# A material row stores its 90-byte tail, or 126 bytes when the client inserts a
# 36-byte block after the first 40 bytes (165 Liquid_* rows of 1900000A).  The
# layout is resolved from the neighbouring row headers, not from the id.
MATERIAL_TAILS = (90, 126)
MATERIAL_EXTRA = 36
TABLE_SCAN_START = 0x10 + 1089 * 2
INDEX_WINDOW = 9            # the index buffer starts 0..8 bytes after its rows
BASE_CELLS = 32 * 32
BASE_GAP = 2                # marker bytes between the index buffer and the base
BASE_MARK = 0x0084          # u16 in front of a base grid
BASE_SCAN = 9               # a base grid starts 0..8 bytes behind its layer data
ARCHIVE_NAMES = ('surface', 'highres', 'surface_aux_1', 'surface_aux_2',
                 'highres_aux_1', 'highres_aux_2', 'highres_aux_3')
PROBE = Path.home() / '.cache' / 'llb-boden-probe'
BACK = Path.home() / '.cache' / 'llb-boden-back'
TERRAIN = Path.home() / '.cache' / 'llb-terrain' / 'public'
BLOCKS = [(by, bx) for by in range(115, 122) for bx in range(116, 123)]
PROOF_BLOCKS = [(117, 119), (117, 120), (118, 119)]

# Mask orientation in north-up image space (x = east, y = south).  Chosen by
# mask_orientation() from the alpha fraction outside the indexed triangles.
MASK_MODE = None
_RADAR = None


def stand_dir(path: Path = TERRAIN) -> Path:
    """Accept the terrain cache root or a concrete stand directory."""
    if (path / 'r1').is_dir():
        return path
    manifest = path / 'manifest.json'
    if manifest.is_file():
        version = json.loads(manifest.read_text(encoding='utf-8'))['version']
        candidate = path / version
        if candidate.is_dir():
            return candidate
    raise SystemExit('Terrain stand not found: %s' % path)


def radar_dir() -> Path:
    """Region 1, level 0 tiles of the current stand: the client radar image."""
    global _RADAR
    if _RADAR is None:
        _RADAR = stand_dir() / 'r1' / '0'
    return _RADAR


# ---------------------------------------------------------------- client data

class Material:
    __slots__ = ('mid', 'name', 'depth', 'diffuse', 'u', 'v', 'rot', 'axis',
                 'scale_u', 'offset_u', 'scale_v', 'offset_v', 'extra')

    def __init__(self, mid, name, depth, diffuse, u, v, rot, axis, scales,
                 extra=b''):
        self.mid = mid
        self.name = name
        self.depth = depth
        self.diffuse = diffuse
        self.u = u
        self.v = v
        self.rot = rot
        self.axis = axis
        self.scale_u, self.offset_u, self.scale_v, self.offset_v = scales
        # 36 bytes of a 126-byte row.  The client's field meaning is not
        # evidenced, so they travel as an opaque block and are never read.
        self.extra = extra

    def as_json(self):
        row = {'id': self.mid, 'name': self.name, 'depth': self.depth,
               'diffuse': f'{self.diffuse:08X}', 'u': self.u, 'v': self.v,
               'rotation': self.rot, 'axis': self.axis,
               'scale_offset': [self.scale_u, self.offset_u,
                                self.scale_v, self.offset_v]}
        if self.extra:
            row['extra'] = self.extra.hex()
        return row


def material_row_header(data, offset):
    """Whether a material row can start here: u32 id, u8 name length, ASCII name."""
    if offset + 5 > len(data):
        return False
    _, size = struct.unpack_from('<IB', data, offset)
    end = offset + 5 + size
    if not 1 <= size <= 64 or end > len(data):
        return False
    return all(0x20 <= byte < 0x7F for byte in data[offset + 5:end])


def material_row_tail(data, end, last):
    """Row tail length: 90 bytes, or 126 with the inserted 36-byte block.

    Chosen from validation, not from a fixed stride: a tail is only accepted
    when the next row header starts at its end (or, for the last row, when the
    table ends exactly at the end of the data).  When both lengths leave a
    plausible successor, the client's own marker ``u32(e+72) == 3`` decides.
    """
    candidates = []
    for tail in MATERIAL_TAILS:
        stop = end + tail
        if stop > len(data):
            continue
        fits = stop == len(data) if last else material_row_header(data, stop)
        if fits:
            candidates.append(tail)
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        marked = struct.unpack_from('<I', data, end + 72)[0] == 3
        if marked and 126 in candidates:
            return 126
        if not marked and 90 in candidates:
            return 90
    raise ValueError(f'material row ending at {end:#X} has no plausible tail')


def parse_materials(general_data, expect_id=None):
    """Read a material table; the row length is validated per row."""
    did, count = struct.unpack_from('<II', general_data, 0)
    if expect_id is not None and did != expect_id:
        raise ValueError(f'material table id {did:08X}, expected {expect_id:08X}')
    result = {}
    offset = 8
    for index in range(count):
        mid, size = struct.unpack_from('<IB', general_data, offset)
        end = offset + 5 + size
        name = general_data[offset + 5:end].decode('ascii')
        tail = material_row_tail(general_data, end, index + 1 == count)
        depth, diffuse, u, v, rotation = struct.unpack_from('<IIfff', general_data, end)
        n_u, u_offset, n_v, v_offset, axis = struct.unpack_from('<IfIfI', general_data, end + 20)
        extra = bytes(general_data[end + 40:end + 40 + MATERIAL_EXTRA]) if tail == 126 else b''
        result[mid] = Material(mid, name, depth, diffuse, u, v, rotation, axis,
                               (n_u, u_offset, n_v, v_offset), extra)
        offset = end + tail
    if offset != len(general_data):
        raise ValueError(f'material table ends at {offset}, data has {len(general_data)}')
    return result


def layer_rows(data, offset, count):
    """The ``count`` 17-byte layer rows at ``offset``, or None when implausible."""
    rows = []
    for i in range(count):
        at = offset + 17 * i
        if at + 17 > len(data):
            return None
        row = struct.unpack_from('<IIB4H', data, at)
        mid, mask, flags, start, faces, low, span = row
        if mid > 4096 or flags > 3:
            return None
        if mask and not 0x40000000 <= mask <= 0x44000000:
            return None
        if faces and (span == 0 or low + span > 1089 or start > 200000):
            return None
        rows.append(row)
    return rows


def index_buffer(data, rows, start):
    """Validated triangle indices with their byte offset, or None.

    The buffer follows the layer rows with a gap of zero to eight bytes; 0, 2
    and 4 were the observed cases until 104_111, whose indices start one byte
    after the last row.  Every active layer's min/max must match its low/span,
    so a wrong base cannot pass.
    """
    used = sum(3 * row[4] for row in rows)
    if not used:
        return None
    for base in range(start, start + INDEX_WINDOW):
        if base + used * 2 > len(data):
            continue
        indices = struct.unpack_from(f'<{used}H', data, base)
        for mid, mask, flags, offset, faces, low, span in rows:
            if not faces:
                continue
            block = indices[offset:offset + 3 * faces]
            if not block or (min(block), max(block)) != (low, low + span - 1):
                break
        else:
            return base, indices
    return None


def base_grid(data, start, materials=None):
    """The 32x32 material grid behind ``start``: marker ``84 00``, then 1024 u16.

    A table whose rows all carry ``faces = 0`` has no index buffer, and its base
    grid follows the rows directly (with one filler byte, measured on 80019028).
    The marker is the anchor, so a grid is never read from foreign bytes; when
    the region's material table is known, every cell must name a material of it.
    Returns ``(raster_start, values)`` or None.
    """
    for gap in range(BASE_SCAN):
        at = start + gap
        if at + 2 + BASE_CELLS * 2 > len(data):
            break
        if struct.unpack_from('<H', data, at)[0] != BASE_MARK:
            continue
        values = list(struct.unpack_from(f'<{BASE_CELLS}H', data, at + 2))
        if materials is not None and any(value not in materials for value in values):
            continue
        return at + 2, values
    return None


def layer_tables(data, materials=None):
    """All validated layer tables of a record, in record order.

    Region 1's outdoor blocks hold exactly one at 0x1160, interior records a
    floor table plus a second one for the ceiling/underside.  The tables are
    located rather than assumed, because the interior records carry a longer
    section before their first table.

    A table without any face is kept when its base grid follows the rows: 2.412
    of the 52.974 bundles carry their whole ground as this grid, and the record
    itself holds no triangle for it.  ``materials`` is the region's table, so a
    grid whose cells name foreign ids is rejected.
    """
    tables = []
    for offset in range(TABLE_SCAN_START, len(data) - 4):
        count, = struct.unpack_from('<I', data, offset)
        if not 1 <= count <= 64:
            continue
        rows = layer_rows(data, offset + 4, count)
        if rows is None:
            continue
        end = offset + 4 + count * 17
        table = {'offset': offset, 'rows': rows, 'indices': ()}
        if any(row[4] for row in rows):
            found = index_buffer(data, rows, end)
            if found is None:
                continue
            table['index_base'], table['indices'] = found
        else:
            grid = base_grid(data, end, materials)
            if grid is None:
                continue
            table['index_base'], table['basis'] = end, grid[1]
        if any(not (table['index_base'] + len(table['indices']) * 2 <= t['index_base']
                    or offset >= t['index_base'] + len(t['indices']) * 2)
               for t in tables):
            continue
        tables.append(table)
    return tables


def degenerate(indices):
    """Whether every triangle of a buffer has a repeated vertex (area zero)."""
    return all(a == b or b == c or a == c
               for a, b, c in zip(indices[::3], indices[1::3], indices[2::3]))


def geometry_table(tables):
    """The table that carries the block's triangles.

    A table whose triangles are all degenerate carries no surface: the interior
    records 80017574 and 80017773 hold such a stub in front of their real table,
    and the raster sits behind the real one.
    """
    for table in tables:
        if any(row[4] for row in table['rows']) and not degenerate(table['indices']):
            return table
    return tables[0]


def base_matrix(data, index_base, layers):
    """The 32x32 material grid behind the index buffer (1024 uint16).

    Its client field name is not evidenced, so it is passed on as a coarse base
    material per 5-unit cell and never mixed into the layer triangles.
    """
    start = index_base + sum(3 * row[4] for row in layers) * 2 + BASE_GAP
    end = start + BASE_CELLS * 2
    if start < 0 or end > len(data):
        return None
    return list(struct.unpack_from(f'<{BASE_CELLS}H', data, start))


def parse_record(data, did, materials=None):
    """Height map, layer tables, triangle indices and base grid of a 0x8001 record.

    Returns the geometry table as ``layers``/``indices`` — unchanged for every
    block whose first table has real triangles — plus the coarse base grid and
    every further table (the ceiling/underside of an interior record, or the
    degenerate stub of 80017574/80017773).

    A record whose table has no face at all is not a block without ground: its
    base grid follows the rows.  ``materials`` is the region's material table.
    """
    hm = read_height_map(data, did)
    tables = layer_tables(data, materials)
    if not tables:
        raise ValueError(f'{did:08X}: no plausible layer table')
    primary = geometry_table(tables)
    basis = primary.get('basis')
    if basis is None:
        basis = base_matrix(data, primary['index_base'], primary['rows'])
    ceiling = [(table['rows'], table['indices']) for table in tables
               if table is not primary]
    return (hm, primary['rows'], primary['indices'], basis, ceiling,
            primary['index_base'])


class Block:
    def __init__(self, bx, by, did, heights, layers, indices, basis=None,
                 ceiling=(), index_base=None):
        self.bx = bx
        self.by = by
        self.did = did
        self.heights = heights
        self.layers = layers
        self.indices = indices
        self.basis = basis
        self.ceiling = list(ceiling)
        self.index_base = index_base

    def triangles(self, start, faces):
        return self.indices[start:start + 3 * faces]


class Client:
    def __init__(self, region=1):
        self._stack = ExitStack()
        self.region = region
        self.materials_id = REGION_MATERIALS.get(region, MATERIALS_ID)
        self.cell = self._open(f'cell_{region}')
        self.general = self._open('general')
        self.sources = [self._open(name) for name in ARCHIVE_NAMES]
        self.materials = parse_materials(self.general.read(self.materials_id),
                                         self.materials_id)
        self._decoded = {}
        self._textures = {}
        self._masks = {}

    def _open(self, name):
        path = CLIENT / f'client_{name}.{"datx" if "_aux_" in name else "dat"}'
        return self._stack.enter_context(DatArchive(path))

    def close(self):
        self._stack.close()

    def source(self, did):
        for archive in self.sources:
            data = archive.read(did)
            if data is not None:
                return archive, data
        return None, None

    def block(self, bx, by):
        did = 0x80000000 | self.region << 16 | bx << 8 | by
        data = self.cell.read(did)
        if data is None:
            raise FileNotFoundError(f'{did:08X}')
        heights, layers, indices, basis, ceiling, index_base = parse_record(
            data, did, self.materials)
        return Block(bx, by, did, heights, layers, indices, basis, ceiling,
                     index_base)

    # -- textures ---------------------------------------------------------

    def decoded(self, did):
        if did in self._decoded:
            return self._decoded[did]
        _, data = self.source(did)
        if data is None:
            self._decoded[did] = None
            return None
        try:
            image, _ = decode_surface(data)
        except ValueError as exc:
            print(f'  texture {did:08X}: {exc}')
            self._decoded[did] = None
            return None
        self._decoded[did] = image.convert('RGB')
        return self._decoded[did]

    def first_mip(self, material):
        data = self.general.read(material.diffuse)
        if not data:
            return None
        did, kind, count = struct.unpack_from('<IBI', data, 0)
        if kind != 2:
            return None
        for mip in struct.unpack_from(f'<{count}I', data, 9):
            if self.decoded(mip) is not None:
                return mip
        return None

    def texture(self, mid, target):
        key = (mid, target)
        if key in self._textures:
            return self._textures[key]
        material = self.materials[mid]
        mip = self.first_mip(material)
        image = self.decoded(mip) if mip else None
        if image is None:
            self._textures[key] = None
            return None
        edge = min(image.size)
        target = max(4, min(target, edge))
        if image.size != (target, target):
            image = image.resize((target, target), Image.Resampling.LANCZOS)
        self._textures[key] = image
        return image

    def material_colours(self):
        """Colour field of the material record: +62 in a 90-byte tail, +98 with
        the inserted 36-byte block of a 126-byte row."""
        data = self.general.read(self.materials_id)
        _, count = struct.unpack_from('<II', data, 0)
        offset = 8
        colours = {}
        for index in range(count):
            mid, size = struct.unpack_from('<IB', data, offset)
            end = offset + 5 + size
            tail = material_row_tail(data, end, index + 1 == count)
            at = end + (62 if tail == 90 else 98)
            colours[mid] = tuple(data[at:at + 3])
            offset = end + tail
        return colours

    def mask(self, did):
        if did in self._masks:
            return self._masks[did]
        archive, data = self.source(did)
        image = None
        if data is not None:
            width, height, fmt, size = struct.unpack_from('<4I', data, 8)
            if fmt == 0x1C and len(data) == 24 + size == 24 + width * height:
                image = Image.frombytes('L', (width, height), data[24:])
            else:
                print(f'  mask {did:08X}: unexpected format {fmt:#x} {width}x{height}')
        else:
            print(f'  mask {did:08X}: absent')
        self._masks[did] = image
        return image


# ------------------------------------------------------------------ rendering

def unit_mip(size, u, v):
    """Prefiltered mip edge: about one texel per output pixel."""
    per_axis = [size / (BLOCK_UNITS * abs(value)) for value in (u, v) if value]
    per_tile = max(per_axis) if per_axis else size
    exponent = max(3, min(11, math.floor(math.log2(per_tile)) if per_tile > 1 else 3))
    return int(2 ** exponent)


def tiled_source(texture, ox, oy, sw, sh):
    """Tile the texture so that source (i, j) is texel ((ox+i) % w, (oy+j) % h)."""
    width, height = texture.size
    canvas = Image.new('RGB', (sw, sh))
    start_x = (-ox) % width
    start_y = (-oy) % height
    xs = list(range(start_x - width, sw, width))
    ys = list(range(start_y - height, sh, height))
    for y in ys:
        for x in xs:
            canvas.paste(texture, (x, y))
    return canvas


def planar_layer(client, material, size, bx, by, local):
    unit = BLOCK_UNITS / size
    cos = math.cos(math.radians(material.rot))
    sin = math.sin(math.radians(material.rot))
    u = material.u * material.scale_u
    v = material.v * material.scale_v
    w_mip = unit_mip(size, u, v)
    texture = client.texture(material.mid, w_mip)
    if texture is None:
        return None
    width, height = texture.size
    east0 = 0.0 if local else bx * BLOCK_UNITS
    north0 = BLOCK_UNITS if local else by * BLOCK_UNITS
    # X = A*x + B*y + C ; Y = D*x + E*y + F  (output pixel -> texel)
    a_coef = width * u * cos * unit
    b_coef = width * u * sin * unit
    c_coef = width * u * (cos * (east0 + 0.5 * unit) - sin * (north0 - 0.5 * unit))
    d_coef = height * v * sin * unit
    e_coef = -height * v * cos * unit
    f_coef = height * v * (sin * (east0 + 0.5 * unit) + cos * (north0 - 0.5 * unit))
    corners = [c_coef, c_coef + a_coef * size, c_coef + b_coef * size,
               c_coef + (a_coef + b_coef) * size]
    corners_y = [f_coef, f_coef + d_coef * size, f_coef + e_coef * size,
                 f_coef + (d_coef + e_coef) * size]
    ox = math.floor(min(corners)) - 1
    oy = math.floor(min(corners_y)) - 1
    sw = math.ceil(max(corners)) + 2 - ox
    sh = math.ceil(max(corners_y)) + 2 - oy
    source = tiled_source(texture, ox, oy, sw, sh)
    return source.transform((size, size), Image.Transform.AFFINE,
                            (a_coef, b_coef, c_coef - ox,
                             d_coef, e_coef, f_coef - oy),
                            resample=Image.Resampling.BILINEAR)


def vertical_layer_bounds(client, material, size, z_image, box):
    """Projection on (east, z) / (north, z) for axis 1/2, sampled inside box."""
    unit = BLOCK_UNITS / size
    cos = math.cos(math.radians(material.rot))
    sin = math.sin(math.radians(material.rot))
    u = material.u * material.scale_u
    v = material.v * material.scale_v
    w_mip = unit_mip(size, u, v)
    texture = client.texture(material.mid, w_mip)
    if texture is None:
        return None
    width, height = texture.size
    data = texture.tobytes()
    zpx = z_image.load()
    x0, y0, x1, y1 = box
    rows = []
    for y in range(y0, y1):
        row = bytearray()
        for x in range(x0, x1):
            s1 = (x + 0.5) * unit
            s2 = (y + 0.5) * unit
            t = zpx[x, y]
            if material.axis == 2:          # east, z
                a = u * (cos * s1 - sin * t)
                b = v * (sin * s1 + cos * t)
            elif material.axis == 1:        # north, z
                a = u * (cos * s2 - sin * t)
                b = v * (sin * s2 + cos * t)
            else:                           # z, east
                a = u * (cos * t - sin * s1)
                b = v * (sin * t + cos * s1)
            ix = int(a * width) % width
            iy = int(b * height) % height
            p = 3 * (iy * width + ix)
            row += data[p:p + 3]
        rows.append(row)
    return Image.frombytes('RGB', (x1 - x0, y1 - y0), b''.join(rows))


def height_image(block, size):
    values = [v * HEIGHT_SCALE for v in block.heights.values]
    small = Image.new('F', (33, 33))
    small.putdata(values)
    return small.resize((size, size), Image.Resampling.BILINEAR)


def coverage(block, layer, ss):
    mid, mask, flags, start, faces, low, span = layer
    image = Image.new('L', (ss, ss), 0)
    if faces:
        draw = ImageDraw.Draw(image)
        scale = ss / 32.0
        indices = block.triangles(start, faces)
        for tri in zip(indices[::3], indices[1::3], indices[2::3]):
            draw.polygon([((vertex % 33) * scale, (32 - vertex // 33) * scale)
                          for vertex in tri], fill=255)
    return image


ORIENTATIONS = {
    'identity': None,
    **{mode.name: mode for mode in Image.Transpose},
}


def oriented(image, mode):
    return image if mode is None else image.transpose(mode)


def mask_orientation(block, client, probe_size=128):
    """Pick the mask orientation that puts the most alpha inside its triangles."""
    scores = {key: 0.0 for key in ORIENTATIONS}
    for layer in block.layers:
        mid, mask, flags, start, faces, low, span = layer
        if not mask or not faces:
            continue
        image = client.mask(mask)
        if image is None:
            continue
        shape = coverage(block, layer, image.width)
        shape_px = list(shape.get_flattened_data())
        total = sum(shape_px) or 1
        for key, mode in ORIENTATIONS.items():
            alpha = list(oriented(image, mode).get_flattened_data())
            outside = sum(a * (255 - b) for a, b in zip(alpha, shape_px)) / (255 * total)
            scores[key] += outside
    return min(scores, key=scores.get), scores


def bake_block(client, bx, by, size=1024, ss=2048, local=False, verbose=True, tint=None):
    started = time.perf_counter()
    block = client.block(bx, by)
    order = sorted(block.layers, key=lambda row: client.materials[row[0]].depth)
    z_image = None
    canvas = Image.new('RGB', (size, size), (128, 128, 128))
    covered = Image.new('L', (size, size), 0)
    used = []
    for layer in order:
        mid, mask, flags, start, faces, low, span = layer
        material = client.materials[mid]
        if not faces:
            if verbose:
                print(f'  skip {mid:4d} {material.name}: no triangles')
            continue
        shape = coverage(block, layer, ss).resize((size, size), Image.Resampling.BOX)
        if mask:
            source = client.mask(mask)
            if source is not None:
                alpha = oriented(source, ORIENTATIONS[MASK_MODE]).resize(
                    (size, size), Image.Resampling.BILINEAR)
                alpha = ImageChops.multiply(alpha, shape)
            else:
                alpha = shape
        else:
            alpha = shape
        if material.axis == 3:
            layer_image = planar_layer(client, material, size, bx, by, local)
        else:
            if z_image is None:
                z_image = height_image(block, size)
            box = shape.getbbox()
            if not box:
                continue
            layer_image = vertical_layer_bounds(client, material, size, z_image, box)
            if layer_image is not None:
                full = Image.new('RGB', (size, size))
                full.paste(layer_image, box[:2])
                layer_image = full
        if layer_image is None:
            print(f'  {mid:4d} {material.name}: texture missing, layer skipped')
            continue
        if tint is not None:
            colour = tint.get(mid)
            if colour and tuple(colour[:3]) != (255, 255, 255):
                layer_image = ImageChops.multiply(
                    layer_image, Image.new('RGB', (size, size), tuple(colour[:3])))
        canvas = Image.composite(layer_image, canvas, alpha)
        covered = ImageChops.lighter(covered, alpha)
        used.append(mid)
        if verbose:
            print(f'  {mid:4d} {material.name:30s} depth={material.depth:4d} '
                  f'faces={faces:5d} axis={material.axis}')
    elapsed = time.perf_counter() - started
    return canvas, block, used, elapsed, covered


# ---------------------------------------------------------------------- proof

def grey_values(image):
    return list(image.convert('L').get_flattened_data())


def compare(radar, baked, label, paved=None):
    """Numbers on the native 200 px radar and on the 1024 px bake."""
    small = baked.resize(radar.size, Image.Resampling.BOX)
    diff = ImageChops.difference(small, radar)
    mae = sum(sum(pixel) for pixel in diff.get_flattened_data()) / (
        radar.width * radar.height * 3)
    scores = []
    for key, mode in ORIENTATIONS.items():
        candidate = oriented(small, mode)
        scores.append((correlation(grey_values(radar), grey_values(candidate)), key))
    scores.sort(reverse=True)
    result = {'block': label, 'rgb_mae_200': mae,
              'orientation_best': scores[0][1],
              'orientations': {key: round(value, 4) for value, key in scores}}
    bias = [a - b for a, b in zip(ImageStat.Stat(small).mean, ImageStat.Stat(radar).mean)]
    result['channel_bias'] = [round(value, 1) for value in bias]
    if paved is not None:
        mask = paved.resize(radar.size, Image.Resampling.BOX)
        pm = [1 if v >= 128 else 0 for v in mask.get_flattened_data()]
        count = sum(pm) or 1
        d = ImageChops.difference(small, radar)
        values = list(d.get_flattened_data())
        result['paved_share'] = round(count / len(pm), 3)
        result['rgb_mae_paved'] = round(sum(sum(v) for v, m in zip(values, pm) if m) / (3 * count), 2)
        bg = list(small.convert('L').get_flattened_data())
        rg = list(radar.convert('L').get_flattened_data())
        pairs = [(a, b) for a, b, m in zip(bg, rg, pm) if m]
        try:
            result['gray_r_paved'] = round(correlation([p[0] for p in pairs],
                                                       [p[1] for p in pairs]), 4)
        except Exception:
            result['gray_r_paved'] = None
    for radius in (2.0, 6.0):
        smooth = [image.convert('L').filter(ImageFilter.GaussianBlur(radius))
                  for image in (radar, small)]
        result[f'gaussian_{int(radius)}'] = round(
            correlation(grey_values(smooth[0]), grey_values(smooth[1])), 4)
    # difference against the nearest-upscaled radar at bake resolution
    big = radar.resize(baked.size, Image.Resampling.NEAREST)
    diff_big = ImageChops.difference(baked, big)
    result['rgb_mae_1024'] = sum(sum(pixel) for pixel in diff_big.get_flattened_data()) / (
        baked.width * baked.height * 3)
    result['gray_r_1024'] = round(correlation(grey_values(big), grey_values(baked)), 4)
    return result, diff_big


def crop_mask(block, client, mids, size):
    alpha = Image.new('L', (size, size), 0)
    for layer in block.layers:
        mid, mask, flags, start, faces, low, span = layer
        if mid not in mids or not faces:
            continue
        shape = coverage(block, layer, size)
        if mask and client.mask(mask) is not None:
            m = oriented(client.mask(mask), ORIENTATIONS[MASK_MODE]).resize(
                (size, size), Image.Resampling.BILINEAR)
            shape = ImageChops.multiply(shape, m)
        alpha = ImageChops.lighter(alpha, shape)
    return alpha


# ------------------------------------------------------------------------- uv

def best_road_rect(alpha, threshold=250, minimum=100):
    """Largest rectangle fully inside one long opaque run."""
    width, height = alpha.size
    px = alpha.load()
    best = (0, None, None)
    for y in range(height):
        run = start = 0
        for x in range(width):
            if px[x, y] >= threshold:
                if run == 0:
                    start = x
                run += 1
            else:
                if run >= minimum:
                    rect = road_rect(alpha, ('row', y, start, run), threshold=threshold)
                    area = (rect[2] - rect[0]) * (rect[3] - rect[1])
                    if area > best[0]:
                        best = (area, ('row', y, start, run), rect)
                run = 0
        if run >= minimum:
            rect = road_rect(alpha, ('row', y, start, run), threshold=threshold)
            area = (rect[2] - rect[0]) * (rect[3] - rect[1])
            if area > best[0]:
                best = (area, ('row', y, start, run), rect)
    for x in range(width):
        run = start = 0
        for y in range(height):
            if px[x, y] >= threshold:
                if run == 0:
                    start = y
                run += 1
            else:
                if run >= minimum:
                    rect = road_rect(alpha, ('col', x, start, run), threshold=threshold)
                    area = (rect[2] - rect[0]) * (rect[3] - rect[1])
                    if area > best[0]:
                        best = (area, ('col', x, start, run), rect)
                run = 0
        if run >= minimum:
            rect = road_rect(alpha, ('col', x, start, run), threshold=threshold)
            area = (rect[2] - rect[0]) * (rect[3] - rect[1])
            if area > best[0]:
                best = (area, ('col', x, start, run), rect)
    return best


def road_rect(alpha, run, limit_rows=120, threshold=250):
    """Rectangle fully inside the opaque run (shrink across the run)."""
    kind, fixed, start, length = run
    if kind == 'row':
        t = 0
        while t < limit_rows:
            if fixed - t - 1 < 0 or fixed + t + 1 > alpha.height - 1:
                break
            up = alpha.crop((start, fixed - t - 1, start + length, fixed - t)).getextrema()
            down = alpha.crop((start, fixed + t + 1, start + length, fixed + t + 2)).getextrema()
            if up[0] < threshold or down[0] < threshold:
                break
            t += 1
        return (start, max(0, fixed - t), start + length, min(alpha.height, fixed + t + 1))
    t = 0
    while t < limit_rows:
        if fixed - t - 1 < 0 or fixed + t + 1 > alpha.width - 1:
            break
        left = alpha.crop((fixed - t - 1, start, fixed - t, start + length)).getextrema()
        right = alpha.crop((fixed + t + 1, start, fixed + t + 2, start + length)).getextrema()
        if left[0] < threshold or right[0] < threshold:
            break
        t += 1
    return (max(0, fixed - t), start, min(alpha.width, fixed + t + 1), start + length)


def corr_shift(grey, dx, dy):
    width, height = grey.size
    w = width - abs(dx)
    h = height - abs(dy)
    if w < 8 or h < 8:
        return None
    ax = dx if dx > 0 else 0
    bx = 0 if dx > 0 else -dx
    ay = dy if dy > 0 else 0
    by = 0 if dy > 0 else -dy
    a = grey.crop((ax, ay, ax + w, ay + h))
    b = grey.crop((bx, by, bx + w, by + h))
    n = w * h
    sa = ImageStat.Stat(a).sum[0]
    sb = ImageStat.Stat(b).sum[0]
    saa = ImageStat.Stat(a).sum2[0]
    sbb = ImageStat.Stat(b).sum2[0]
    # sum(a*b) = (sum a^2 + sum b^2 - sum (a-b)^2) / 2, exact (no 8-bit rounding)
    sab = (saa + sbb - ImageStat.Stat(ImageChops.difference(a, b)).sum2[0]) / 2.0
    cov = sab / n - (sa / n) * (sb / n)
    va = saa / n - (sa / n) ** 2
    vb = sbb / n - (sb / n) ** 2
    if va <= 0 or vb <= 0:
        return None
    return cov / math.sqrt(va * vb)


def lattice(u, v, unit, rotation, limit):
    """Image-space vectors (dx, dy) that shift the texture by whole repeats."""
    h = abs(u) * unit
    k = abs(v) * unit
    if h == 0 or k == 0:
        return []
    angle = math.radians(rotation)
    cos, sin = math.cos(angle), math.sin(angle)
    result = []
    for m in range(-3, 4):
        for n in range(-3, 4):
            if m == 0 and n == 0:
                continue
            dx = m * cos / h + n * sin / k
            dy = m * sin / h - n * cos / k
            if abs(dx) <= limit and abs(dy) <= limit:
                result.append((math.hypot(dx, dy), dx, dy, m, n))
    result.sort()
    return result


def coarse_peaks(grey, radius, step=4):
    hits = []
    for dy in range(-radius, radius + 1, step):
        for dx in range(-radius, radius + 1, step):
            if dx == 0 and dy == 0:
                continue
            r = corr_shift(grey, dx, dy)
            if r is not None:
                hits.append((r, dx, dy))
    hits.sort(reverse=True)
    return hits[:6]


def shifted_sheet(patch, dx, dy):
    width, height = patch.size
    w = width - abs(dx)
    h = height - abs(dy)
    ax = max(dx, 0)
    ay = max(dy, 0)
    bx = max(-dx, 0)
    by = max(-dy, 0)
    a = patch.crop((ax, ay, ax + w, ay + h))
    b = patch.crop((bx, by, bx + w, by + h))
    diff = ImageChops.difference(a, b)
    sheet = Image.new('RGB', (w * 3 + 8, h + 20), '#dddddd')
    for col, image in enumerate((a, b, diff)):
        sheet.paste(image, (col * (w + 4), 0))
    draw = ImageDraw.Draw(sheet)
    for col, text in enumerate(('Ausschnitt', f'verschoben ({dx},{dy})',
                                'Differenz')):
        draw.text((col * (w + 4) + 4, h + 3), text, fill='black')
    return sheet


def fit_vectors(vectors, patch):
    """Keep lattice vectors whose overlap stays above 45 %."""
    width, height = patch.size
    out = []
    for norm, dx, dy, m, n in vectors:
        overlap = (width - abs(dx)) * (height - abs(dy)) / (width * height)
        if overlap >= 0.45:
            out.append((norm, dx, dy, m, n))
    return out


def peak_near(grey, dx, dy, radius=2):
    best = (None, None, None)
    for oy in range(-radius, radius + 1):
        for ox in range(-radius, radius + 1):
            r = corr_shift(grey, int(round(dx)) + ox, int(round(dy)) + oy)
            if r is not None and (best[0] is None or r > best[0]):
                best = (r, int(round(dx)) + ox, int(round(dy)) + oy)
    return best


def measure_patch(grey, vectors, limit=120):
    width, height = grey.size
    found = []
    for norm, dx, dy, m, n in vectors:
        r, bdx, bdy = peak_near(grey, dx, dy)
        if r is None:
            continue
        found.append({'m': m, 'n': n,
                      'predicted_px': [round(dx, 2), round(dy, 2)],
                      'predicted_length_px': round(norm, 3),
                      'measured_px': [bdx, bdy],
                      'measured_length_px': round(math.hypot(bdx, bdy), 2),
                      'r': round(r, 3)})
    radius = min(limit, (width - 12) // 2, (height - 12) // 2)
    coarse = []
    if radius >= 20:
        coarse = coarse_peaks(grey, radius, 4)
    return found, coarse


def uv_probe(client, jobs=((117, 119, (10, 675)), (118, 116, (191, 187))), size=1024):
    PROBE.mkdir(parents=True, exist_ok=True)
    unit = BLOCK_UNITS / size
    results = []
    for by, bx, mids in jobs:
        baked, block, _, elapsed, _ = bake_block(client, bx, by, size=size, verbose=False)
        layer_cache = {}
        print(f'\nBlock {by}_{bx}: bake {elapsed:.2f}s')
        present = {row[0] for row in block.layers}
        for mid in mids:
            if mid not in present:
                print(f'{mid:4d} {client.materials[mid].name}: not in this block')
                continue
            material = client.materials[mid]
            alpha = crop_mask(block, client, {mid}, size)
            best = None
            for threshold in (250, 230, 210, 190, 170, 150):
                area, run, rect = best_road_rect(alpha, threshold=threshold, minimum=40)
                if run and (best is None or area > best[0]):
                    best = (area, run, rect, threshold)
                if best and best[0] >= 120 * 120:
                    break
            if best is None:
                print(f'{mid:4d} {material.name}: no straight opaque run')
                continue
            area, run, rect, threshold = best
            period_units = 1.0 / abs(material.u)
            period_px = period_units / unit
            patch_units = ((rect[2] - rect[0]) * unit, (rect[3] - rect[1]) * unit)
            print(f'{mid:4d} {material.name}: u={material.u:.4g} v={material.v:.4g} '
                  f'rot={material.rot:g} axis={material.axis}')
            print(f'  paved rectangle {rect} = {patch_units[0]:.2f} x {patch_units[1]:.2f} '
                  f'client units = {patch_units[0] / period_units:.2f} texture periods wide')
            print(f'  prediction 1/|u| = {period_units:.4f} units = {period_px:.3f} px')
            if material.axis != 3:
                print('  projection is not planar, skipped')
                continue
            vectors = fit_vectors(lattice(material.u, material.v, unit,
                                          material.rot, 140), Image.new('L', (rect[2] - rect[0], rect[3] - rect[1])))
            if not vectors:
                print('  no lattice vector fits the paved rectangle')
                continue
            grey = baked.convert('L')
            patch = grey.crop(rect)
            composite, coarse = measure_patch(patch, vectors)
            print('  full bake, near the predicted lattice:')
            for row in composite:
                print(f'    ({row["m"]:2d},{row["n"]:2d}) predicted '
                      f'{row["predicted_length_px"]:6.2f}px = '
                      f'{row["predicted_length_px"] * unit:6.3f} units -> measured '
                      f'{row["measured_length_px"]:6.2f}px = '
                      f'{row["measured_length_px"] * unit:6.3f} units r={row["r"]}')
            print(f'    (mask threshold {threshold})')
            if coarse:
                print('    strongest peaks anywhere (r, dx, dy, units):',
                      [(round(r, 3), dx, dy, round(math.hypot(dx, dy) * unit, 2))
                       for r, dx, dy in coarse[:4]])
            if mid not in layer_cache:
                layer_cache[mid] = planar_layer(client, material, size, bx, by, False)
            layer_grey = layer_cache[mid].convert('L')
            layer_patch = layer_grey.crop(rect)
            # A larger window of the same layer: the texture mapping is uniform,
            # so the period can be counted over many repeats here.
            grow = max(0, 288 - max(rect[2] - rect[0], rect[3] - rect[1]))
            window = (max(0, rect[0] - grow // 2), max(0, rect[1] - grow // 2),
                      min(size, rect[2] + grow // 2 + grow % 2),
                      min(size, rect[3] + grow // 2 + grow % 2))
            layer_window = layer_grey.crop(window)
            layer_found, layer_coarse = measure_patch(layer_window, vectors)
            print(f'  isolated material layer, window {window} = '
                  f'{(window[2] - window[0]) * unit:.1f} x {(window[3] - window[1]) * unit:.1f} units '
                  f'({(window[2] - window[0]) * unit / period_units:.1f} periods):')
            for row in layer_found:
                print(f'    ({row["m"]:2d},{row["n"]:2d}) measured '
                      f'{row["measured_length_px"]:6.2f}px = '
                      f'{row["measured_length_px"] * unit:6.3f} units r={row["r"]}')
            best = max(layer_found, key=lambda row: row['r']) if layer_found else None
            entry = {'block': f'{by}_{bx}', 'material': mid, 'name': material.name,
                     'u': material.u, 'v': material.v, 'rotation': material.rot,
                     'rect': rect, 'rectangle_units': [round(v, 3) for v in patch_units],
                     'periods_across': round(patch_units[0] / period_units, 2),
                     'predicted_units': round(period_units, 4),
                     'predicted_px': round(period_px, 3),
                     'composite': composite,
                     'composite_peaks': [(round(r, 3), dx, dy) for r, dx, dy in coarse[:4]],
                     'layer_window': window,
                     'layer_window_units': [round((window[2] - window[0]) * unit, 1),
                                            round((window[3] - window[1]) * unit, 1)],
                     'layer': layer_found,
                     'layer_peaks': [(round(r, 3), dx, dy) for r, dx, dy in layer_coarse[:4]]}
            results.append(entry)
            # proof sheet from the isolated layer and from the bake
            if best and best['measured_px'][0] is not None:
                dx, dy = best['measured_px']
                sheet = shifted_sheet(patch, dx, dy)
                sheet.resize((sheet.width * 3, sheet.height * 3),
                             Image.Resampling.NEAREST).save(
                    PROBE / f'uv-{mid}-{by}_{bx}-back.png')
                sheet = shifted_sheet(layer_window, dx, dy)
                sheet.resize((sheet.width * 2, sheet.height * 2),
                             Image.Resampling.NEAREST).save(
                    PROBE / f'uv-{mid}-{by}_{bx}-schicht.png')
                print(f'  proof sheets: {PROBE / f"uv-{mid}-{by}_{bx}-back.png"}, '
                      f'{PROBE / f"uv-{mid}-{by}_{bx}-schicht.png"}')
            layer_window.resize((layer_window.width * 2, layer_window.height * 2),
                                Image.Resampling.NEAREST).save(
                PROBE / f'uv-{mid}-{by}_{bx}-ausschnitt.png')
            print(f'  crop: {PROBE / f"uv-{mid}-{by}_{bx}-ausschnitt.png"} '
                  f'{layer_window.size} (2x)')
    (PROBE / 'uv-messung.json').write_text(json.dumps(results, indent=1))
    return results


def uv_zoom(client, by=117, bx=119, mid=10, size=4096, window=1024,
            at=(690, 521)):
    """One material layer at four times the block resolution, cropped."""
    block = client.block(bx, by)
    material = client.materials[mid]
    layer = planar_layer(client, material, size, bx, by, False)
    x0 = int(at[0] * size / 1024)
    y0 = int(at[1] * size / 1024)
    crop = layer.crop((x0, y0, min(size, x0 + window), min(size, y0 + window)))
    grey = crop.convert('L')
    unit = BLOCK_UNITS / size
    vectors = lattice(material.u, material.v, unit, material.rot, 340)
    print(f'\nZoom probe {mid} {material.name} at {size} px per block: '
          f'{1 / abs(material.u):.3f} units = {1 / abs(material.u) / unit:.2f} px')
    found = []
    for norm, dx, dy, m, n in vectors[:3]:
        r, bdx, bdy = peak_near(grey, dx, dy, radius=3)
        if r is None:
            continue
        found.append((r, bdx, bdy, m, n))
        print(f'  lattice ({m},{n}) predicted ({dx:+.2f},{dy:+.2f}) '
              f'= {norm:.2f}px = {norm * unit:.3f} units -> measured '
              f'({bdx},{bdy}) = {math.hypot(bdx, bdy):.2f}px = '
              f'{math.hypot(bdx, bdy) * unit:.3f} units r={r:.3f}')
    if found:
        r, dx, dy, m, n = max(found, key=lambda row: row[0])
        sheet = shifted_sheet(crop, dx, dy)
        sheet.save(PROBE / f'uv-{mid}-{by}_{bx}-zoom.png')
        mark = crop.copy()
        draw = ImageDraw.Draw(mark)
        for k in range(1, 5):
            x = 60 + dx * k // 2
            y = 300 + dy * k // 2
            draw.line([(60 + dx * (k - 1) // 2, 300 + dy * (k - 1) // 2),
                       (x, y)], fill=(255, 40, 40), width=3)
        mark.save(PROBE / f'uv-{mid}-{by}_{bx}-zoom-pfeil.png')
        print(f'  sheets: {PROBE / f"uv-{mid}-{by}_{bx}-zoom.png"}, '
              f'{PROBE / f"uv-{mid}-{by}_{bx}-zoom-pfeil.png"}')
        return {'mid': mid, 'size': size, 'window': window, 'at': at,
                'measured': [dx, dy], 'measured_units': round(math.hypot(dx, dy) * unit, 3),
                'r': round(r, 3)}
    return None


def readme_light_mask(client, block):
    """The 128x128 surface the README calls a baked light mask."""
    data = client.cell.read(block.did)
    extra = data[20 + 1089 * 2:]
    for offset in range(0, min(len(extra) - 4, 6000), 4):
        value = struct.unpack_from('<I', extra, offset)[0]
        if 0x41000000 <= value <= 0x41FFFFFF:
            image = client.mask(value)
            if image is not None:
                return 20 + 1089 * 2 + offset, value, image
    return None, None, None


def mask_facts(client, block, offset, did, image):
    """Which layer uses this mask, and how much of its alpha is inside that layer."""
    owners = [layer for layer in block.layers if layer[1] == did]
    facts = {'offset': offset, 'id': f'{did:08X}', 'size': list(image.size),
             'format': '0x1C (A8, eine 8-Bit-Maske)', 'owners': []}
    if not owners:
        facts['owners'] = 'keine Schicht nennt diese DID'
        return facts
    for layer in owners:
        mid, mask, flags, start, faces, low, span = layer
        shape = coverage(block, layer, image.width)
        shape_px = list(shape.get_flattened_data())
        values = list(oriented(image, ORIENTATIONS[MASK_MODE]).get_flattened_data())
        total = sum(values) or 1
        inside = sum(a for a, q in zip(values, shape_px) if q > 0)
        hist = image.histogram()
        measured = [l for l in block.layers if l[1] == did][0]
        plain = list(image.get_flattened_data())
        plain_inside = sum(a for a, q in zip(plain, shape_px) if q > 0)
        facts['owners'].append({
            'material': mid, 'name': client.materials[mid].name, 'faces': faces,
            'alpha_inside': round(inside / total, 3),
            'alpha_inside_without_rotation': round(plain_inside / total, 3),
            'zero': hist[0], 'full': hist[255],
            'intermediate': sum(hist[1:255]),
            'mean': round(sum(hist[i] * i for i in range(256)) / 16384, 2)})
    return facts


def radar_metrics(ground, radar):
    small = ground.resize(radar.size, Image.Resampling.BOX)
    diff = ImageChops.difference(small, radar)
    result = {'mae': round(sum(sum(pixel) for pixel in diff.get_flattened_data())
                           / (radar.width * radar.height * 3), 2)}
    result['r'] = round(correlation(grey_values(radar), grey_values(small)), 4)
    for radius in (2.0, 6.0):
        smooth = [image.convert('L').filter(ImageFilter.GaussianBlur(radius))
                  for image in (radar, small)]
        result[f'r{int(radius)}'] = round(correlation(grey_values(smooth[0]),
                                                      grey_values(smooth[1])), 4)
    return result


def light_sheet(rows, path, size, title=None):
    """rows = [(label, [radar, bake, diff]), ...]"""
    height = len(rows) * (size + 22)
    sheet = Image.new('RGB', (size * 3 + 8, height), '#dddddd')
    draw = ImageDraw.Draw(sheet)
    for row, (label, images) in enumerate(rows):
        y = row * (size + 22)
        for col, image in enumerate(images):
            sheet.paste(image, (col * (size + 4), y))
        draw.text((4, y + size + 4), label, fill='black')
    sheet.save(path)


def light_mode(client, out=BACK, size=1024, blocks=PROOF_BLOCKS):
    target = out / 'licht'
    target.mkdir(parents=True, exist_ok=True)
    colours = client.material_colours()
    report = {'blocks': [], 'note': 'Licht-Varianten gegen den Radar'}
    for by, bx in blocks:
        block = client.block(bx, by)
        base, _, _, elapsed, _ = bake_block(client, bx, by, size=size, verbose=False)
        tinted, _, _, _, _ = bake_block(client, bx, by, size=size, verbose=False, tint=colours)
        radar = readable_radar(block, client)
        offset, did, mask = readme_light_mask(client, block)
        facts = mask_facts(client, block, offset, did, mask)
        stat = ImageStat.Stat(mask)
        mean, std = stat.mean[0], stat.stddev[0] or 1.0
        norm = mask.point([max(0, min(255, int(180 + (v - mean) * 45 / std))) for v in range(256)])
        norm = norm.resize((size, size), Image.Resampling.BILINEAR)
        factor = norm.point([int(round((0.72 + 0.28 * (v / 255)) * 255)) for v in range(256)])
        readme = ImageChops.multiply(base, factor.convert('RGB'))
        raw = ImageChops.multiply(base, mask.resize((size, size), Image.Resampling.BILINEAR).convert('RGB'))
        assert readme.size == base.size and raw.size == base.size
        fstat = ImageStat.Stat(factor)
        variants = {'ohne Licht': base, 'README-Licht 0,72+0,28×Maske': readme,
                    'Maske roh multipliziert': raw, 'Materiefarbe (RGBA-Feld)': tinted}
        metrics = {name: radar_metrics(image, radar) for name, image in variants.items()}
        mask.resize((size, size), Image.Resampling.NEAREST).save(
            target / f'{by}_{bx}-maske.png')
        base.save(target / f'{by}_{bx}-ohne.webp', 'WEBP', quality=90, method=6)
        tinted.save(target / f'{by}_{bx}-farbe.webp', 'WEBP', quality=90, method=6)
        readme.save(target / f'{by}_{bx}-readme.webp', 'WEBP', quality=90, method=6)
        panel = radar.resize((size, size), Image.Resampling.NEAREST)
        for name, image in (('ohne', base), ('readme', readme), ('farbe', tinted)):
            diff = ImageChops.difference(image.resize(radar.size, Image.Resampling.BOX), radar).resize(
                (size, size), Image.Resampling.NEAREST)
            light_sheet([(f'{by}_{bx}: {name}', [panel, image, diff])],
                        target / f'{by}_{bx}-{name}.png', size)
        report['blocks'].append({'block': f'{by}_{bx}', 'seconds': round(elapsed, 2),
                                 'mask': facts, 'metrics': metrics,
                                 'mask_mean': round(mean, 2), 'mask_std': round(std, 2),
                                 'light_factor_mean': round(fstat.mean[0] / 255, 3),
                                 'light_factor_std': round(fstat.stddev[0] / 255, 3)})
        print(f'\n{by}_{bx}: bake {elapsed:.2f}s, README-Maske {facts["id"]} '
              f'{facts["size"]} {facts["format"]}')
        for owner in facts['owners']:
            print(f'  = Maske der Schicht {owner["material"]} ({owner["name"]}), '
                  f'{owner["faces"]} Dreiecke, {owner["alpha_inside"]:.1%} ihres Alpha '
                  f'liegt in deren Dreiecken ({owner["alpha_inside_without_rotation"]:.1%} ohne Drehung)')
            print(f'    0={owner["zero"]} 255={owner["full"]} dazwischen={owner["intermediate"]} '
                  f'Mittel {owner["mean"]}')
        print(f'  README-Faktor: Mittel {fstat.mean[0] / 255:.3f}, Streuung {fstat.stddev[0] / 255:.3f}')
        for name, values in metrics.items():
            print(f'  {name:28s} MAE {values["mae"]:6.2f}  r {values["r"]:+.3f}  '
                  f'r2 {values["r2"]:+.3f}  r6 {values["r6"]:+.3f}')
    (target / 'licht.json').write_text(json.dumps(report, indent=1))
    print(f'\nBilder: {target}')
    return report


def readable_radar(block, client):
    """Use the terrain cache tile of the same block, which is the same image."""
    path = radar_dir() / f'{block.by}_{block.bx}.webp'
    if not path.is_file():
        return None
    return Image.open(path).convert('RGB')


def bake_all(client, out=BACK, size=1024):
    out.mkdir(parents=True, exist_ok=True)
    (out / 'r1').mkdir(exist_ok=True)
    meta = {'resolution': size, 'block_units': BLOCK_UNITS,
            'height_scale': HEIGHT_SCALE, 'blocks': {},
            'mask_orientation': MASK_MODE, 'durations': []}
    for by, bx in BLOCKS:
        canvas, block, used, elapsed, covered = bake_block(client, bx, by, size=size)
        path = out / 'r1' / f'{by}_{bx}.webp'
        canvas.save(path, 'WEBP', quality=90, method=6)
        uncovered = sum(1 for value in covered.get_flattened_data() if value < 8)
        meta['blocks'][f'{by}_{bx}'] = {
            'bx': bx, 'by': by, 'bytes': path.stat().st_size,
            'materials': [client.materials[mid].as_json() for mid in used],
            'uncovered_fraction': round(uncovered / (size * size), 4),
            'seconds': round(elapsed, 2)}
        meta['durations'].append(elapsed)
        print(f'{by}_{bx}: {elapsed:5.1f}s  {path.stat().st_size / 1024:6.0f} KB  '
              f'{len(used)} layers  uncovered {uncovered / (size * size):.3f}')
    times = sorted(meta['durations'])
    meta['seconds_total'] = round(sum(times), 1)
    meta['seconds_median'] = round(times[len(times) // 2], 2)
    meta['bytes_total'] = sum(row['bytes'] for row in meta['blocks'].values())
    (out / 'meta.json').write_text(json.dumps(meta, indent=1, ensure_ascii=False))
    return meta


def proof(client, out=BACK, size=1024):
    out.mkdir(parents=True, exist_ok=True)
    lines = []
    for by, bx in PROOF_BLOCKS:
        baked_path = out / 'r1' / f'{by}_{bx}.webp'
        baked = Image.open(baked_path).convert('RGB')
        radar = readable_radar(client.block(bx, by), client)
        paved = crop_mask(client.block(bx, by), client, {10, 674, 675, 191, 192, 187, 8}, 1024)
        result, diff = compare(radar, baked, f'{by}_{bx}', paved)
        lines.append(result)
        panel = radar.resize((size, size), Image.Resampling.NEAREST)
        sheet = Image.new('RGB', (size * 3 + 8, size + 24), '#dddddd')
        for col, image in enumerate((panel, baked, diff)):
            sheet.paste(image, (col * (size + 4), 0))
        draw = ImageDraw.Draw(sheet)
        for col, text in enumerate((f'Radar (Client {radar.width} px, hochskaliert)',
                                    'Gebacken (1024 px)', 'Differenz |a-b|')):
            draw.text((col * (size + 4) + 6, size + 4), text, fill='black')
        sheet.save(out / f'vergleich-{by}_{bx}.png')
        print(f'{by}_{bx}: MAE(200)={result["rgb_mae_200"]:.2f}/255  '
              f'MAE(1024)={result["rgb_mae_1024"]:.2f}  r(1024)={result["gray_r_1024"]:.3f}  '
              f'r2={result["gaussian_2"]:.3f}  r6={result["gaussian_6"]:.3f}  '
              f'orientation={result["orientation_best"]}  bias RGB={result["channel_bias"]}  '
              f'paved {result["paved_share"]:.2f}: MAE={result["rgb_mae_paved"]} '
              f'r={result["gray_r_paved"]}')
    (out / 'vergleich.json').write_text(json.dumps(lines, indent=1))
    return lines


def seams(client, out=BACK, size=1024):
    out.mkdir(parents=True, exist_ok=True)
    left = Image.open(out / 'r1' / '117_119.webp').convert('RGB')
    right = Image.open(out / 'r1' / '117_120.webp').convert('RGB')
    sheet = Image.new('RGB', (size * 2, size))
    sheet.paste(left, (0, 0))
    sheet.paste(right, (size, 0))
    sheet.save(out / 'fuge-117_119-117_120.png')


def main(argv=None):
    global MASK_MODE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('back', 'uv', 'proof', 'licht', 'all'))
    parser.add_argument('--size', type=int, default=1024)
    parser.add_argument('--ziel', type=Path, default=BACK)
    args = parser.parse_args(argv)
    client = Client()
    try:
        block = client.block(119, 117)
        MASK_MODE, scores = mask_orientation(block, client)
        print('Mask orientation in north-up space:', MASK_MODE,
              {key: round(value, 3) for key, value in scores.items()})
        if args.command in ('uv', 'all'):
            uv_probe(client, size=args.size)
            uv_zoom(client)
        if args.command in ('back', 'all'):
            meta = bake_all(client, args.ziel, args.size)
            print('\nblocks', len(meta['blocks']), 'total',
                  f"{meta['bytes_total'] / 1024 / 1024:.1f} MB",
                  'median', f"{meta['seconds_median']}s",
                  'total', f"{meta['seconds_total']}s")
        if args.command in ('proof', 'all'):
            proof(client, args.ziel, args.size)
            seams(client, args.ziel, args.size)
        if args.command in ('licht', 'all'):
            light_mode(client, args.ziel, args.size)
    finally:
        client.close()


if __name__ == '__main__':
    main()
