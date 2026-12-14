#!/usr/bin/env python3
"""Export the client's frill (ground vegetation) candidates per land block.

Reads, per block, the client's ``client_cell_1.dat`` record and rebuilds the
candidate list from the evidence in
``~/.cache/llb-boden-back/bewuchs-regel/platzierung-und-shader.md`` and
``letzte-belege.md``:

- the 17x17 support grid (``+0xCD8`` counter, words from ``+0xCDC``), one
  terrain scene per support point (group = word & 0xFF, variant = word >> 8);
- the scene rows (197 bytes, ``u32`` count at ``+0x12``; scenes without own
  rows carry a subscene table at ``+0xC0``: ``u8 2``, ``u32 count``,
  ``count x (u8 type=3, u32 scene did)``, then a second source-row list);
- one candidate per source row in the row's own rectangle (``+0x01..+0x18``),
  seeded by the arithmetic hash ``0x8B4BF0`` with ``A`` = cell seed
  (``2*group + 257*variant + 5``, or ``1`` when the block flag
  ``[[Block+0x14]+0x150]`` is set), ``B`` = ``17*x + y + 0x3556F7``,
  ``C`` = ``0x9B178150 + 0x2D41BF19*k`` plus one salt per axis;
- the two gates ``R < p`` (row ``+0x31``) and ``R <= Render.FrillDensity``
  (0.75);
- the ``AllowProceduralContent`` material test on the block's own 32x32 base
  grid (``+0x3D`` of a ``0x19000000`` material row, ``00`` rejects);
- the 40 degree / 10 degree surface test for every row whose surface radius
  (``+0x8C``) is positive; the 28 rows with radius 0 skip it.

Only rows whose source entity resolves to one of the evidenced frill atlases
are exported (meadow grass, the three E0 colour variants, short Breefields
grass, Chetwood underbrush, Midgewater bank/reeds and the farmland flowers);
tree meshes are counted and left out.

Output: a ``bewuchs`` section appended to each ``liveboden/bloecke/*.pak.bin``
(20-byte records after the mask chunks, version bumped to 13), the atlas
textures as lossless WebP and ``bewuchs.json`` with the atlas table.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import time
import zlib
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(Path.home() / 'Developer' / 'Lotro' / 'lotro-dat-exporter'))

import build_objekte  # noqa: E402
from build_boden import Client, material_row_tail  # noqa: E402
from PIL import Image  # noqa: E402
from probe_terrain_surfaces import decode_surface  # noqa: E402
from llb.dat.archive import DatArchive  # noqa: E402

WELT = Path.home() / '.cache/llb-bewuchs/welt'
CLIENT = Path.home() / 'Applications' / 'Games' / 'Der Herr der Ringe Online'
ROW = 197
MASK32 = 0xFFFFFFFF
BUNDLE_VERSION = 13

# Salt of the three axis hashes (belegt) and the two gate draws. The gate salt
# is not resolved in the disassembly; both gates only need a uniform draw, so
# the concrete salt does not change the distribution (named in the report).
SALT_X = 0x00515E71
SALT_Y = 0x0DE876C7
SALT_Z = 0x17E0784F
SALT_GATE1 = 0x006A2E5B
SALT_GATE2 = 0x0031C9D7
SEED_BASE = 0x9B178150
SEED_STEP = 0x2D41BF19
GRID_SALT = 0x003556F7

# Every atlas of a frill scene that the evidence names (frills/Bericht.md §1):
# meadow grass, the three E0 colour variants, short Breefields grass, Chetwood
# underbrush, Midgewater reeds/bank and the farmland flowers/undergrowth.
GRASS_ATLASES = {0x4100985A, 0x4112C921, 0x4112C91A, 0x4112C8FA, 0x4112C911,
                 0x41009852, 0x41004FBA, 0x411A0B0E, 0x411A0BEA, 0x4112C23A,
                 0x41004FB1, 0x4100975A}
ATLAS_ORDER = [0x4100985A, 0x4112C921, 0x4112C91A, 0x4112C8FA, 0x4112C911,
               0x41009852, 0x41004FBA, 0x411A0B0E, 0x411A0BEA, 0x4112C23A,
               0x41004FB1, 0x4100975A]
SCENE_EMPTY = 0x020000CA
COORD_DECIMETRES = 10.0          # candidate coordinates: u16 in 0.1 client units
SIZE_CENTI = 100.0               # width/height: u16 in 0.01 client units
UV_SCALE = 65535.0


def u32(data, offset):
    return struct.unpack_from('<I', data, offset)[0]


def f32(data, offset):
    return struct.unpack_from('<f', data, offset)[0]


def rand(a, b, c):
    """The client's arithmetic hash ``0x8B4BF0``: three int32 in, float in [0,1)."""
    a &= MASK32
    b &= MASK32
    c &= MASK32
    t = (a * b) & MASK32
    t = (t * b) & MASK32
    u = (b * 0xB59AF925) & MASK32
    t = (t * c) & MASK32
    t = (t * c) & MASK32
    t = (t * 0x2BD38901) & MASK32
    t = (t + 0x6B3C5F11) & MASK32
    t = (t * a) & MASK32
    u = (u - t) & MASK32
    u = (u + (c * 0x62433D7D)) & MASK32
    return (u >> 16) / 65536.0


class SceneBook:
    """Scene directory, per-scene source rows and the block's row owner."""

    def __init__(self, general, table_id=0x11000000):
        self.general = general
        data = general.read(table_id)
        count = u32(data, 8)
        self.table = {}
        for i in range(count):
            at = 12 + 17 * i
            key, variant, did = struct.unpack_from('<3I', data, at)
            self.table[key] = did
        self.rows = {}
        self.record = {}

    def rows_of(self, did):
        """(subscenes, [(record bytes, row offset)]) of one scene, cached."""
        if did in self.rows:
            return self.rows[did]
        data = self.general.read(did) or b''
        self.record[did] = data
        subs, rows = [], []
        if not data:
            self.rows[did] = (subs, rows)
            return self.rows[did]
        count = u32(data, 0x12)

        def own_list(offset, n):
            base = offset + 4
            if n < 1 or n > 2000 or base + n * ROW > len(data):
                return None
            out = []
            for i in range(n):
                at = base + i * ROW
                entity = u32(data, at + 0xBD)
                p = f32(data, at + 0x31)
                if entity >> 24 != 0x47 or not (p == p and 0.0 <= p <= 2.0):
                    return None
                out.append(at)
            return out

        if 1 <= count <= 2000:
            found = own_list(0x12, count)
            if found:
                rows = found
        if not rows and len(data) >= 0xC5 and data[0xC0] == 2:
            n = u32(data, 0xC1)
            if 0 < n <= 400 and 0xC5 + 5 * n <= len(data):
                probes = []
                for i in range(n):
                    at = 0xC5 + 5 * i
                    if data[at] != 3:
                        probes = []
                        break
                    probes.append(u32(data, at + 1))
                subs = probes
        if not rows:
            # The direct list is not 4-byte aligned (0xDB in 02000040), so every
            # offset is tried; the row validation rejects foreign bytes.
            for offset in range(0xC5, len(data) - 4):
                n = u32(data, offset)
                found = own_list(offset, n) if 1 <= n <= 2000 else None
                if found:
                    rows = found
                    break
        self.rows[did] = (subs, rows)
        return self.rows[did]

    def flat_rows(self, did, depth=0):
        """Subscenes first, then own/direct rows: ``[(record, offset)]``."""
        subs, rows = self.rows_of(did)
        data = self.record[did]
        out = []
        if depth < 3:
            for sub in subs:
                out.extend(self.flat_rows(sub, depth + 1))
        for at in rows:
            out.append((data, at))
        return out


def material_flags(general):
    """``AllowProceduralContent`` per material of the region's ``0x19000000``."""
    data = general.read(0x19000000)
    _, count = struct.unpack_from('<II', data, 0)
    flags = {}
    offset = 8
    for index in range(count):
        mid, size = struct.unpack_from('<IB', data, offset)
        end = offset + 5 + size
        tail = material_row_tail(data, end, index + 1 == count)
        flags[mid] = data[end + 61] != 0
        offset = end + tail
    return flags


class Visuals:
    """entity -> mesh -> material -> surface group -> atlas and card geometry."""

    def __init__(self, logic, general, meshes):
        self.logic = logic
        self.general = general
        self.meshes = meshes
        self.cache = {}
        self.mesh_cache = {}
        self.missing = Counter()

    def mesh_of(self, entity):
        try:
            mesh, reason = build_objekte.link_mesh(self.logic, self.general, entity)
        except Exception as exc:  # noqa: BLE001 - unreadable chains are counted
            mesh, reason = None, type(exc).__name__
        if mesh is None:
            self.missing[reason or 'unbekannt'] += 1
        return mesh

    def mesh_geometry(self, mesh):
        if mesh in self.mesh_cache:
            return self.mesh_cache[mesh]
        raw = None
        for archive in self.meshes:
            raw = archive.read(mesh)
            if raw:
                break
        result = None
        if raw:
            try:
                materials, slots, _ = build_objekte.mesh_slots(raw)
                slot = slots[0]
                points, uvs = slot['points'], slot['uvs']
                xs = [p[0] for p in points]
                zs = [p[2] for p in points]
                us = [p[0] for p in uvs]
                vs = [p[1] for p in uvs]
                # The mesh is a clump of N crossed cards, not one card. Its own
                # bounds are the clump; one card covers the clump's area share,
                # so its width is meshWidth / sqrt(N) (N = triangles / 2). The
                # client draws the whole clump; our two crossed quads stand for
                # one card per candidate, which is why the clump width must not
                # become one card.
                cards = max(1, len(slot['indices']) // 6)
                result = {
                    'materials': materials,
                    'width': (max(xs) - min(xs)) / (cards ** 0.5),
                    'clump': max(xs) - min(xs),
                    'cards': cards,
                    'height': max(zs) - min(zs),
                    'uv': [min(us), min(vs), max(us), max(vs)],
                }
            except Exception as exc:  # noqa: BLE001
                self.missing[type(exc).__name__] += 1
        self.mesh_cache[mesh] = result
        return result

    def atlas_of(self, material):
        try:
            _, groups = build_objekte.surface_groups(self.general, material)
        except Exception:  # noqa: BLE001
            return None
        if not groups:
            return None
        data = self.general.read(groups[0]['did'])
        if not data or len(data) < 13:
            return None
        n = u32(data, 5)
        if n < 1 or 9 + 4 > len(data):
            return None
        return u32(data, 9)

    def visual(self, entity):
        if entity in self.cache:
            return self.cache[entity]
        result = None
        mesh = self.mesh_of(entity)
        geometry = self.mesh_geometry(mesh) if mesh else None
        if geometry and geometry['materials']:
            atlas = self.atlas_of(geometry['materials'][0])
            if atlas in GRASS_ATLASES:
                result = {'atlas': atlas, 'uv': geometry['uv'],
                          'width': geometry['clump'] * 0.5,
                          'clump': geometry['clump'],
                          'cards': geometry['cards'],
                          'height': geometry['height']}
        self.cache[entity] = result
        return result


def surface_normals(heights, x, y, raw_per_client):
    """The two terrain triangles of the cell at (x, y), as client normals."""
    i = min(max(int(x / 5.0), 0), 31)
    j = min(max(int(y / 5.0), 0), 31)
    a = heights[j * 33 + i] * raw_per_client
    b = heights[j * 33 + i + 1] * raw_per_client
    c = heights[(j + 1) * 33 + i] * raw_per_client
    d = heights[(j + 1) * 33 + i + 1] * raw_per_client
    out = []
    for p, q, r in ((a, b, d), (a, d, c)):
        ux, uy, uz = 5.0, 0.0, q - p
        vx, vy, vz = 5.0, 5.0, r - p
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        length = (nx * nx + ny * ny + nz * nz) ** 0.5
        if not length:
            continue
        out.append((nx / length, ny / length, nz / length))
    return out


def pack_record(candidate, atlas_index):
    x = min(65535, int(candidate['x'] * COORD_DECIMETRES))
    y = min(65535, int(candidate['y'] * COORD_DECIMETRES))
    yaw = min(65535, int((candidate['yaw'] % 360.0) / 360.0 * 65536.0))
    w = min(65535, int(candidate['w'] * SIZE_CENTI))
    h = min(65535, int(candidate['h'] * SIZE_CENTI))
    u0, v0, u1, v1 = (min(65535, max(0, int(v * UV_SCALE))) for v in candidate['uv'])
    return struct.pack('<5H4HBB', x, y, yaw, w, h, u0, v0, u1, v1,
                       atlas_index, 0)


def bundle_payload_end(raw):
    """Offset where the mask chunks end (the frill section starts there)."""
    index_count = u32(raw, 8)
    basis_bytes = u32(raw, 12)
    mask_count = struct.unpack_from('<H', raw, 16)[0]
    chunk_count = struct.unpack_from('<H', raw, 18)[0]
    at = 20 + 8 * mask_count + 6 * chunk_count
    at += 1089 * 2 + index_count * 2 + basis_bytes
    table = 20 + 8 * mask_count
    for i in range(chunk_count):
        w, h = struct.unpack_from('<HH', raw, table + 6 * i)
        at += w * h * 4
    return at


def export_atlases(client, target):
    """The five grass atlases as lossless WebP with their alpha channel."""
    folder = target / 'bewuchs'
    folder.mkdir(exist_ok=True)
    written = {}
    for did in ATLAS_ORDER:
        archive, data = client.source(did)
        if data is None:
            raise SystemExit(f'Atlas {did:08X} fehlt in den DATs')
        image, _ = decode_surface(data)
        # One texture array needs one size: the 512 px underbrush atlas is
        # scaled to the 1024 px of the others (its UVs stay relative).
        if image.size != (1024, 1024):
            image = image.resize((1024, 1024), Image.LANCZOS)
        path = folder / f'{did:08X}.webp'
        image.save(path, 'WEBP', lossless=True, quality=100, method=6)
        written[f'{did:08X}'] = path.stat().st_size
    return written


def add_frill_section(path, records):
    raw = zlib.decompress(path.read_bytes())
    end = bundle_payload_end(raw)
    body = bytearray(raw[:end])
    body += struct.pack('<I', len(records))
    for record in records:
        body += record
    struct.pack_into('<I', body, 4, BUNDLE_VERSION)
    path.write_bytes(zlib.compress(bytes(body), 9))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--ziel', type=Path, default=WELT)
    parser.add_argument('--x0', type=int, default=114)
    parser.add_argument('--x1', type=int, default=130)
    parser.add_argument('--y0', type=int, default=112)
    parser.add_argument('--y1', type=int, default=128)
    parser.add_argument('--saat', choices=('sum', 'one'), default='sum',
                        help='cell seed A: byte sum (flag unset) or 1 (flag set)')
    parser.add_argument('--dichte', type=float, default=0.75)
    parser.add_argument('--zaehlen', action='store_true',
                        help='count over the whole region, write nothing')
    parser.add_argument('--schreiben', action='store_true',
                        help='append the frill section to the block bundles')
    parser.add_argument('--region', type=int, default=1)
    parser.add_argument('--atlanten', action='store_true',
                        help='write the five grass atlases as lossless WebP')
    args = parser.parse_args(argv)
    target = args.ziel.expanduser()
    manifest = json.loads((target / 'liveboden/manifest.json').read_text())
    region_row = manifest['regionen'][str(args.region)]
    index = json.loads((target / 'liveboden' / region_row['index']).read_text())
    blocks = []
    for row in index['bloecke'].values():
        if args.zaehlen or (args.x0 <= row['x'] <= args.x1 and
                            args.y0 <= row['y'] <= args.y1):
            blocks.append(row)
    started = time.time()
    client = Client(args.region)
    general = client.general
    # The scene directory follows the region's material table id (region 1:
    # 19000000/11000000, region 2: 19000001/11000001, 4/5: 19000007/11000007,
    # 6: 1900000A/1100000A). Regions without such a record stay open.
    table_id = 0x11000000 + (client.materials_id - 0x19000000)
    book = SceneBook(general, table_id)
    flags = material_flags(general)
    logic = DatArchive(CLIENT / 'client_gamelogic.dat').open()
    mesh_archives = []
    for name in ('client_mesh.dat', 'client_mesh_aux_1.datx'):
        path = CLIENT / name
        if path.exists():
            try:
                mesh_archives.append(DatArchive(path).open())
            except Exception:  # noqa: BLE001
                pass
    visuals = Visuals(logic, general, mesh_archives)
    if args.atlanten:
        sizes = export_atlases(client, target)
        print('Atlanten:', json.dumps(sizes))
    scale = manifest['scales'].get(str(args.region), 0.007)
    raw_per_client = (scale / 32.0) / 0.005

    totals = Counter()
    per_block = {}
    written = 0
    wrote_bytes = 0
    atlas_index = {did: i for i, did in enumerate(ATLAS_ORDER)}
    for number, row in enumerate(blocks, 1):
        bx, by = row['x'], row['y']
        try:
            block = client.block(bx, by)
        except Exception as exc:  # noqa: BLE001
            totals['keinBlock'] += 1
            per_block[f'{bx}_{by}'] = {'error': type(exc).__name__}
            continue
        data = client.cell.read(block.did)
        words = [u32(data, 0xCDC + 4 * i) for i in range(289)]
        heights = list(block.heights.values)
        basis = block.basis
        reasons = Counter()
        candidates = []
        for gx in range(17):
            for gy in range(17):
                word = words[gx * 17 + gy]
                group = word & 0xFF
                variant = (word >> 8) & 0x7F
                scene = book.table.get(group)
                if scene is None:
                    reasons['szene_offen'] += 1
                    continue
                if scene == SCENE_EMPTY:
                    continue
                rows = book.flat_rows(scene)
                if not rows:
                    continue
                cell_seed = 1 if args.saat == 'one' else 2 * group + 257 * variant + 5
                b = 17 * gx + gy + GRID_SALT
                cx0 = gx * 10.0 + 5.0
                cy0 = gy * 10.0 + 5.0
                k = 0
                for record, at in rows:
                    k += 1
                    entity = u32(record, at + 0xBD)
                    visual = visuals.visual(entity)
                    if visual is None:
                        reasons['keinGras'] += 1
                        continue
                    p = f32(record, at + 0x31)
                    min_x, min_y = f32(record, at + 0x01), f32(record, at + 0x05)
                    max_x, max_y = f32(record, at + 0x0D), f32(record, at + 0x11)
                    yaw0, yaw1 = f32(record, at + 0x19), f32(record, at + 0x1D)
                    mat_radius = f32(record, at + 0x88)
                    surf_radius = f32(record, at + 0x8C)
                    min_z, dot_min = f32(record, at + 0x94), f32(record, at + 0x98)
                    c = (SEED_BASE + SEED_STEP * k) & MASK32
                    hx = rand(cell_seed, b, (c + SALT_X) & MASK32)
                    hy = rand(cell_seed, b, (c + SALT_Y) & MASK32)
                    hz = rand(cell_seed, b, (c + SALT_Z) & MASK32)
                    x = cx0 + min_x + (max_x - min_x) * hx
                    y = cy0 + min_y + (max_y - min_y) * hy
                    if rand(cell_seed, b, (c + SALT_GATE1) & MASK32) >= p:
                        reasons['quellenwurf'] += 1
                        continue
                    if rand(cell_seed, b, (c + SALT_GATE2) & MASK32) > args.dichte:
                        reasons['dichte'] += 1
                        continue
                    blocked = False
                    if basis:
                        cxi = min(max(int(x / 5.0), 0), 31)
                        cyi = min(max(int(y / 5.0), 0), 31)
                        span = int(mat_radius / 5.0 + 0.999) if mat_radius > 0 else 0
                        for jj in range(max(0, cyi - span), min(32, cyi + span + 1)):
                            for ii in range(max(0, cxi - span), min(32, cxi + span + 1)):
                                if not flags.get(basis[jj * 32 + ii], True):
                                    blocked = True
                                    break
                            if blocked:
                                break
                    if blocked:
                        reasons['material'] += 1
                        continue
                    if surf_radius > 0:
                        normals = surface_normals(heights, x, y, raw_per_client)
                        if len(normals) < 2:
                            reasons['flaeche'] += 1
                            continue
                        if any(n[2] < min_z for n in normals) or \
                                sum(a * b for a, b in zip(normals[0], normals[1])) < dot_min:
                            reasons['flaeche'] += 1
                            continue
                    # Card width from the source row's own mesh, height from the
                    # mesh's atlas band so the band is not stretched. The row
                    # rectangle is the scatter field, not the card size.
                    width = visual['width'] or (max_x - min_x)
                    if width < 0.5:
                        width = 0.5
                    # Two crossed quads stand for one client clump of N cards
                    # (the client draws the whole clump). The card width is the
                    # clump's area share; the height is the mesh's vertical
                    # extent, floored at 1.4x the width so the two-quad stand-in
                    # stays readable where the client's flat mats (E0: 0.32 up)
                    # would collapse into the ground.
                    u0, v0, u1, v1 = visual['uv']
                    height = max(visual['height'] or 0.0, 1.4 * width)
                    yaw = yaw0 + (yaw1 - yaw0) * hz
                    candidates.append({'x': x, 'y': y, 'yaw': yaw % 360.0,
                                       'w': width, 'h': max(0.4, height),
                                       'uv': visual['uv'],
                                       'atlas': visual['atlas']})
        records = [pack_record(candidate, atlas_index[candidate['atlas']])
                   for candidate in candidates]
        per_block[f'{bx}_{by}'] = {'candidates': len(records),
                                   'reasons': dict(reasons)}
        for reason, count in reasons.items():
            totals[reason] += count
        totals['candidates'] += len(records)
        if args.schreiben and records:
            path = target / 'liveboden' / row['u']
            add_frill_section(path, records)
            written += 1
            wrote_bytes += len(records) * 20
        if number % 20 == 0:
            print(f'{number}/{len(blocks)} blocks, {totals["candidates"]} candidates, '
                  f'{time.time() - started:.1f}s', flush=True)
    client.close()

    summary = {
        'version': BUNDLE_VERSION, 'saat': args.saat, 'dichte': args.dichte,
        'schwelle': 0.6, 'region': args.region, 'bloecke': len(blocks),
        'bloeckeMitKandidaten': sum(1 for v in per_block.values()
                                    if v.get('candidates')),
        'kandidaten': totals['candidates'],
        'gruende': {k: v for k, v in totals.items() if k != 'candidates'},
        'atlanten': [f'{did:08X}' for did in ATLAS_ORDER],
        'jeBlock': per_block,
        'sekunden': round(time.time() - started, 1),
    }
    if args.schreiben:
        summary['geschrieben'] = written
        summary['datensatzBytes'] = wrote_bytes
        (target / 'bewuchs.json').write_text(json.dumps({
            'atlanten': [f'{did:08X}' for did in ATLAS_ORDER],
            'version': BUNDLE_VERSION, 'schwelle': 0.6,
            'region': args.region, 'kandidaten': totals['candidates'],
        }, ensure_ascii=False, indent=1), encoding='utf-8')
    out = Path.home() / '.cache/llb-boden-back/bewuchs-bau'
    out.mkdir(parents=True, exist_ok=True)
    name = 'zaehlung.json' if args.zaehlen else 'export.json'
    (out / name).write_text(json.dumps(summary, ensure_ascii=False, indent=1),
                            encoding='utf-8')
    print(json.dumps({k: v for k, v in summary.items() if k != 'jeBlock'},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
