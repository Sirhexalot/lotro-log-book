#!/usr/bin/env python3
"""Build the world catalogue for the seamless 3D app.

Reads the map hierarchy and the marker catalogues from the main checkout and
writes, under ``~/.cache/llb-weltkarte-3d/welt``:

- ``gebiete.json``   Region → Gebiet → Untergebiet, every named client map;
- ``marker-<n>.json`` compact markers per game region;
- ``haus-index-1.json``, ``haus-<IID>.json`` and ``haus-tex/`` for Bree's
  placed client meshes and their albedo maps;
- ``baum-index-1.json``, ``baum-<mesh>.json`` and ``baum-tex/`` for Bree's
  instanced vegetation and cutout textures;
- ``objekte/pool.json``  the shared mesh, material and texture catalogue with
  one block list per region (format 8); ``objekte/pool-<region>.json`` copies it
  for tools that still read a single region;
- ``objekte/r<region>/<by>_<bx>.json``, ``objekte/meshes/`` and
  ``objekte/texturen/`` for the streamed object pipeline of every landblock;
  tree meshes whose client chain ends before the fog get one generated far card
  (``<id>-l<last>.bin``, two crossed quads with the tree's own crown texture);
- ``meta.json``       origins, block size, height scale;
- ``boden/r1/``      baked core ground (1024 px) and its source metadata;
- ``boden/r1-512/``  baked ring ground around the core (512 px);
- ``boden/r1-256/``  filtered ground across the whole field (256 px);
- ``boden/version.json`` names the delivered bake and its layers;
- a copy of ``welt.html``, ``welt.css`` and ``welt.js``.

    python3 experimente/weltkarte/3d/build_welt.py
"""
from __future__ import annotations

import argparse
import base64
import filecmp
import hashlib
import json
import math
import re
import shutil
import struct
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUELLE = Path.home() / 'Developer' / 'Lotro' / 'lotro-log-book' / 'daten'
ZIEL = Path.home() / '.cache' / 'llb-weltkarte-3d' / 'welt'
BODEN = Path.home() / '.cache' / 'llb-boden-back'
GEBIET = BODEN / 'gebiet'

ORIGIN = (-146.8, -124.4)
BLOCK = 0.8
SAMPLE = 0.025
HEIGHT_DIVISOR = 32.0
HEIGHT_OFFSET = -9.0
VERTICAL = 0.007

# Region-level maps that only carry a placeholder 1024x768 frame. Their jump
# target comes from the first usable child map.
PLACEHOLDER = 1000.0
NAVIGATION = ZIEL.parent / 'navigation-de.json'

# A giver catalogue without roles or places yields landmarks only. Writing such
# a run over the existing files would silently drop thousands of quest giver
# points, so a build has to reach nearly the giver count already on disk.
MARKER_GIVERS = 0.9


def frame_of(area: dict) -> dict | None:
    west, east = area.get('west'), area.get('east')
    south, north = area.get('south'), area.get('north')
    if None in (west, east, south, north):
        return None
    if east - west > PLACEHOLDER or north - south > PLACEHOLDER:
        return None
    return {'west': west, 'east': east, 'south': south, 'north': north}


def map_navigation(source: Path, overview: Path, maps: dict) -> list:
    text = source.read_text(encoding='utf-8')
    catalogue = json.loads(text[text.index('{'):text.rindex('}') + 1])
    subareas = {area['karte']: area['unter'] for region in catalogue['regionen'] for area in region['gebiete']}
    labels = {ident: name for children in subareas.values() for ident, name in children}

    def target(ident, name):
        area = maps[ident]
        frame = frame_of(area)
        if frame is None:
            raise ValueError(f'No map frame for {name} ({ident})')
        return {'karte': ident, 'name': name, 'region': area['region'], 'frame': frame}

    regions = []
    for region in json.loads(overview.read_text(encoding='utf-8')):
        areas = []
        for area in region['maps']:
            ident = area['karte']
            main = target(ident, area['name'])
            children = subareas.get(ident)
            if children is None:
                children = [(key, name) for key, name in labels.items() if maps[key].get('eltern') == ident]
            areas.append({**main, 'gruppe': area['gruppe'],
                          'untergebiete': [main, *(target(*child) for child in children)]})
        regions.append({'name': region['name'], 'gebiete': areas})
    return regions


def marker_counts(folder: Path) -> dict:
    """Rows and quest giver rows of the marker files already on disk."""
    counts = {}
    for path in sorted(folder.glob('marker-*.json')):
        region = path.stem.split('-', 1)[1]
        try:
            rows = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        counts[region] = (len(rows), sum(1 for row in rows if row[1] == 1))
    return counts


def keep_markers(marker: dict, counts: dict, force: bool) -> tuple[dict, dict]:
    """Marker files to write and the region counts for ``meta.json``.

    An empty or giver-less giver catalogue must not replace a complete set: the
    existing files stay, and the run reports the difference instead of writing
    the shrunk set. ``force`` writes it anyway.
    """
    new = {region: len(rows) for region, rows in marker.items()}
    new_givers = sum(1 for rows in marker.values() for row in rows if row[1] == 1)
    old_givers = sum(givers for _, givers in counts.values())
    if force or not old_givers or new_givers >= old_givers * MARKER_GIVERS:
        return marker, new
    print('markers: %d quest givers built, %d on disk — marker files kept'
          % (new_givers, old_givers))
    for region in sorted(set(counts) | set(marker), key=int):
        old_rows, old = counts.get(region, (0, 0))
        rows = marker.get(region, [])
        print('  region %s: %d rows / %d givers on disk, %d / %d built'
              % (region, old_rows, old, len(rows),
                 sum(1 for row in rows if row[1] == 1)))
    print('  a giver catalogue without roles/places cannot replace them; '
          '--marker-erzwingen writes the built set')
    return {}, {region: rows for region, (rows, _) in counts.items()}


GROUND_VERSION = 'version.json'
# The mixed bake has separate metadata for each resolution.
MIXED_VERSION = 5
FAR_GROUND_VERSION = 7


def mixed_ground(source: Path) -> bool:
    """True for a bake in the mixed-resolution ``gebiet`` layout."""
    return ((source / 'kernbloecke.json').is_file()
            and (source / '1024' / 'r1').is_dir()
            and (source / '512' / 'r1').is_dir())


def ground_version(source: Path, data: dict, explicit: int | None = None) -> int:
    """Version of a ground bake: explicit, from its meta, or from the folder name.

    ``~/.cache/llb-boden-back`` is v1, ``…/v2`` is v2, ``…/v3`` is v3.  A bake
    may also carry ``"version": n`` in its own meta.json, which wins. The mixed
    core/ring bake is v5 unless explicitly overridden; its far layer starts at v7.
    """
    if explicit is not None:
        return int(explicit)
    if mixed_ground(source):
        return FAR_GROUND_VERSION if (source / '256' / 'meta.json').is_file() else MIXED_VERSION
    if isinstance(data.get('version'), int):
        return int(data['version'])
    match = re.fullmatch(r'v([0-9]+)', source.name)
    return int(match.group(1)) if match else 1


def shipped_ground(target: Path) -> dict:
    path = target / 'boden' / GROUND_VERSION
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def ground_guard(source: Path, target: Path, version: int | None = None,
                 force: bool = False) -> int | None:
    """Refuse to replace a newer served bake with an older one.

    The served folder records its bake in ``boden/version.json``.  Without this
    guard a plain ``build_welt.py`` (default source: the v1 folder) silently put
    v1 back into the atlas after v2 had been delivered.  ``force`` (CLI
    ``--boden-erzwingen``) is the deliberate way back.
    """
    manifest = source / 'meta.json'
    mixed = mixed_ground(source)
    if not manifest.is_file() and not mixed:
        return None
    data = json.loads(manifest.read_text(encoding='utf-8')) if manifest.is_file() else {}
    number = ground_version(source, data, version)
    have = shipped_ground(target).get('version')
    if isinstance(have, int) and number < have:
        if not force:
            raise SystemExit(
                'Boden-Bake v%d aus %s würde den ausgelieferten v%d-Boden in %s '
                'überschreiben. Nichts geschrieben. Mit --boden <pfad> die gewünschte '
                'Fassung wählen (v2: %s/v2, v3: %s/v3) oder mit --boden-erzwingen '
                'bewusst zurückgehen.'
                % (number, source, have, target / 'boden' / 'r1', source, source))
        print('  WARNUNG: Boden-Bake v%d ersetzt v%d (%s), weil --boden-erzwingen '
              'gesetzt ist.' % (number, have, target / 'boden' / 'r1'))
    return number


def backup_ground(target: Path, number: int) -> None:
    """Keep the served folders before a new bake overwrites them."""
    old = shipped_ground(target).get('version')
    if not isinstance(old, int) or old == number:
        return
    for name in ('r1', 'r1-512', 'r1-256'):
        folder = target / 'boden' / name
        if not folder.is_dir():
            continue
        dest = target / 'boden' / ('%s-v%d' % (name, old))
        if dest.exists():
            continue
        shutil.copytree(folder, dest)
    stamp = target / 'boden' / GROUND_VERSION
    if stamp.is_file():
        dest = target / 'boden' / ('r1-v%d' % old)
        if dest.is_dir():
            shutil.copyfile(stamp, dest / GROUND_VERSION)


def block_list(names) -> list[list[int]]:
    """``by_bx`` names as ``[bx, by]`` pairs, sorted north to south."""
    rows = []
    for key in names:
        if not re.fullmatch(r'[0-9]{1,3}_[0-9]{1,3}', key):
            raise ValueError(f'Invalid baked ground block: {key}')
        by, bx = map(int, key.split('_'))
        if not (0 <= bx < 256 and 0 <= by < 256):
            raise ValueError(f'Invalid baked ground block: {key}')
        rows.append([bx, by])
    return sorted(rows, key=lambda row: (row[1], row[0]))


def copy_ground_mixed(source: Path, target: Path, version: int | None = None,
                      force: bool = False) -> dict:
    """Deliver the core, ring and optional filtered far layer of the bake."""
    manifest = json.loads((source / 'kernbloecke.json').read_text(encoding='utf-8'))
    core = block_list(manifest['core'])
    ring = block_list(manifest['ring'])
    if not core or not ring:
        raise SystemExit('Gebiets-Bake %s nennt Kern oder Ring nicht.' % source)
    number = ground_guard(source, target, version, force)
    layers = [('core', 1024, core, 'r1'), ('ring', 512, ring, 'r1-512')]
    far_meta = source / '256' / 'meta.json'
    provenance = {}
    if number >= FAR_GROUND_VERSION:
        if not far_meta.is_file():
            raise SystemExit(f'Gebiets-Bake v{number} ohne {far_meta}.')
        far_data = json.loads(far_meta.read_text(encoding='utf-8'))
        far = block_list(far_data['blocks'])
        if far != sorted(core + ring, key=lambda row: (row[1], row[0])):
            raise SystemExit('Fernboden und Original-Bake decken unterschiedliche Blöcke ab.')
        provenance = far_data['source_sha256']
        layers.append(('far', 256, far, 'r1-256'))
    for _, size, blocks, _ in layers:
        origin = source / str(size)
        if not (origin / 'meta.json').is_file():
            raise SystemExit(f'Gebiets-Bake unvollständig: {origin}/meta.json fehlt.')
        for bx, by in blocks:
            key = f'{by}_{bx}'
            file = origin / 'r1' / (key + '.webp')
            if not file.is_file():
                raise SystemExit(f'Gebiets-Bake unvollständig: {file} fehlt.')
            if number >= FAR_GROUND_VERSION and size != 256:
                if hashlib.sha256(file.read_bytes()).hexdigest() != provenance.get(key):
                    raise SystemExit(f'Fernboden passt nicht zum Original-Bake: {file}')
    backup_ground(target, number)

    delivered = {}
    for role, size, blocks, name in layers:
        origin = source / str(size)
        folder = target / 'boden' / name
        folder.mkdir(parents=True, exist_ok=True)
        for bx, by in blocks:
            image = f'{by}_{bx}.webp'
            file = origin / 'r1' / image
            write_changed(file, folder / image)
        write_changed(origin / 'meta.json', folder / 'meta.json')
        delivered[role] = {'size': size, 'blocks': blocks}
    stamp = {'version': number, 'source': str(source), 'blocks': len(core) + len(ring),
             **{role: len(blocks) for role, _, blocks, _ in layers},
             'resolution': {role: size for role, size, _, _ in layers},
             'written': datetime.now().astimezone().isoformat(timespec='seconds')}
    write_json(target / 'boden' / GROUND_VERSION, stamp)
    print(f'  Boden v{number}: ' + ', '.join(
        f'{role} {len(blocks)} × {size}²' for role, size, blocks, _ in layers))
    return {'1': delivered}


def write_changed(source: Path, destination: Path) -> None:
    if destination.is_file() and filecmp.cmp(source, destination, shallow=False):
        return
    temp = destination.with_suffix(destination.suffix + '.new')
    shutil.copyfile(source, temp)
    temp.replace(destination)


def write_json(path: Path, data: dict) -> None:
    temp = path.with_suffix(path.suffix + '.new')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    temp.replace(path)


def copy_ground(source: Path, target: Path, version: int | None = None,
                force: bool = False) -> dict:
    """Copy one bake into the served folder, guarded by ``ground_guard``."""
    if mixed_ground(source):
        return copy_ground_mixed(source, target, version, force)
    manifest = source / 'meta.json'
    if not manifest.is_file():
        return {}
    data = json.loads(manifest.read_text(encoding='utf-8'))
    number = ground_guard(source, target, version, force)
    backup_ground(target, number)
    blocks = []
    folder = target / 'boden' / 'r1'
    folder.mkdir(parents=True, exist_ok=True)
    for key in data['blocks']:
        if not re.fullmatch(r'[0-9]{1,3}_[0-9]{1,3}', key):
            raise ValueError(f'Invalid baked ground block: {key}')
        by, bx = map(int, key.split('_'))
        if not (0 <= bx < 256 and 0 <= by < 256):
            raise ValueError(f'Invalid baked ground block: {key}')
        image = f'{by}_{bx}.webp'
        if (source / 'r1' / image).is_file():
            shutil.copyfile(source / 'r1' / image, folder / image)
            blocks.append([bx, by])
    shutil.copyfile(manifest, folder / manifest.name)
    stamp = {'version': number, 'source': str(source), 'blocks': len(blocks),
             'resolution': data.get('resolution'),
             'written': datetime.now().astimezone().isoformat(timespec='seconds')}
    (target / 'boden' / GROUND_VERSION).write_text(
        json.dumps(stamp, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('  Boden: v%d aus %s, %d Blöcke' % (number, source, len(blocks)))
    return {'1': {'size': data['resolution'], 'blocks': blocks}} if blocks else {}


OBJEKTE = Path.home() / '.cache' / 'llb-weltkarte-3d' / 'objekte'
# The prepared package that carries all six classes (props, doors, gates) and
# the opaque Bruchtal colour variants. The plain ``objekte`` folder still has
# the four-class state from before those repairs; a build that silently took it
# would lose every prop and door and the Bruchtal colour check.
OBJEKTE_REPARIERT = OBJEKTE.parent / 'objekte-bruchtal-20261212'
# Two square texture arrays instead of one: buildings carry the details a
# player reads up close (timber, shingles, windows) and get 256 px; bark and
# leaf albedos stay at 128 px. One array would need 666 layers at one size;
# splitting by class keeps the building set at the higher resolution without
# paying 256 px for every leaf texture.
TEXTURE_SIZE = {'Gebäude': 256, 'Bäume': 128}
TEXTURE_SET = {'Gebäude': 0, 'Bäume': 1}
# The second colour (client property 0x0BB9, shader 2B000771) gets its own
# array at the building size: it is a colour multiplier with the albedo's UV
# and no alpha cut, and the export caps it at 256 px edge already (see
# build_objekte.SECOND_TEXTURE_EDGE). Palette 2 is that separate array.
TEXTURE_SIZE['Zweit'] = TEXTURE_SIZE['Gebäude']
TEXTURE_SET['Zweit'] = 2
# The normal map (client property 0x0BC3, `Sampler_TSNormal`) gets its own
# array at the building size and is uploaded LINEAR (RGBA8, never sRGB): a
# tangent-space normal is a direction, not a colour. Palette 3 is that array.
TEXTURE_SIZE['Normal'] = TEXTURE_SIZE['Gebäude']
TEXTURE_SET['Normal'] = 3
# Pool schema and content generation. 3 ships the repaired albedos: the old
# export resized the RGBA DXT3 image before dropping the shine alpha, which
# blackened every near-transparent texel (337 non-cutout textures, among them
# the brown roof band of atlas 41133969). `welt.js` refuses a pool of another
# format and appends the same number to every pool, mesh and texture request,
# so a browser never mixes a cached pool with the new textures.
POOL_FORMAT = 12  # 12 adds the normal-map slot (`n`/`nr` per material, `normalen`).
# One shared pool serves every region: its mesh, texture and material lists are
# byte-identical across the seven region files, only the block list differs.
# Version 8 ships that shared pool plus the generated tree far cards. Version 9
# takes the alpha test from the material's shader instead of its texture
# histogram, so the material `a` values and a part of the albedos differ: the
# browser must not mix a cached v8 pool with the new textures.
#
# Tree far cards. The client's own chain ends for most trees after one or two
# near stages; measured against the served view (900 px, 45° vertical) their
# coarsest stage is a pixel wide at 2–12 units, so a forest empties a few
# building widths from the camera. Where the client has no textured far stage,
# the atlas writes one crossed card (two vertical quads, 4 triangles) with the
# tree's own crown material and the tint of its coarsest stage. The card takes
# over exactly where that stage's pixel range ends and is the last stage, so
# the visibility limit (OBJ_VIS_TAIL) keeps the tree to the fog.
FOV_FACTOR = 2 * math.tan(math.radians(45) / 2)
CARD_VIEW_HEIGHT = 900      # the reference view the client's LOD rule uses
OBJ_FAR = 38.0              # welt.js OBJ_FAR
OBJ_VIS_TAIL = 1.15           # welt.js OBJ_VIS_TAIL
OBJ_PIXEL_ERROR = 1.5         # welt.js OBJ_PIXEL_ERROR
CARD_DETAIL = 0.06          # ~65 units at 900 px, beyond the fog
CARD_NEEDED = OBJ_FAR + 0.8  # lower visibility limit than the fog: needs a card
BINARY_VERSION = 2

# Only these untextured materials occur exclusively on depthmask entities.
# Shared materials (in particular 31000482) must remain in the colour pass.
DEPTH_MASK_MATERIALS = {
    '31000827', '31000879', '310008E5', '31000941', '31000946',
    '31000A19', '31000A6C', '31000B2D', '31000C8B', '31000C95',
    '31000CB9', '31000CF4', '310029D5', '31002FA1', '31002FEE',
}
OPEN_DOOR_NAME = re.compile(r'(?:^|[_ ])(?:open|opened)(?=[_. ]|$)', re.I)


def texture_repeat(width: int, height: int, size: int) -> tuple[int, int]:
    """How often an albedo is tiled into one square layer of `size`."""
    scale = size / max(width, height)
    rw = max(1, round(width * scale))
    rh = max(1, round(height * scale))
    if size % rw or size % rh:
        return 1, 1
    return size // rw, size // rh


def read_stage_binary(path: Path) -> dict | None:
    """Positions, UVs and vertex colours of one packed stage binary."""
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    if len(raw) < 28 or raw[:4] != b'LLB3':
        return None
    _version, _slots, verts, indices, _pad = struct.unpack_from('<5I', raw, 8)
    if not verts or not indices:
        return None
    pos_offset = 28
    uv_offset = pos_offset + verts * 12
    col_offset = uv_offset + verts * 8
    if col_offset + verts * 4 > len(raw):
        return None
    positions = struct.unpack_from(f'<{verts * 3}f', raw, pos_offset)
    uvs = struct.unpack_from(f'<{verts * 2}f', raw, uv_offset)
    colours = raw[col_offset:col_offset + verts * 4]
    return {'verts': verts, 'positions': positions, 'uvs': uvs, 'colours': colours}


def uv_cut(values) -> tuple[float, float]:
    """The texture rectangle one slot addresses.

    Inside 0..1 the raw range is the cut. A stage that repeats the atlas
    (values outside 0..1) wraps, so the fractional values name the tile part it
    really uses; a wrapped range narrower than a tenth falls back to the whole
    layer, which is the closest evidenced cut then.
    """
    if not values:
        return 0.0, 1.0
    if 0.0 <= min(values) < max(values) <= 1.0 and max(values) - min(values) >= 0.05:
        return min(values), max(values)
    wrapped = [value - math.floor(value) for value in values]
    low, high = min(wrapped), max(wrapped)
    if high - low >= 0.1:
        return low, high
    return 0.0, 1.0


def crown_slot(entry: dict, alpha_of: dict) -> tuple[dict, dict] | None:
    """The coarsest stage slot that carries foliage, not bark.

    Foliage textures are real cutouts: a fifth to nine tenths of their texels
    are transparent. Bark is opaque (alpha share 0) or marked fully transparent
    (1.0) and would turn the card into a brown rectangle. Coarsest stage first,
    then the slot with the most triangles.
    """
    stages = [stage for stage in (entry.get('stufen') or []) if stage.get('art') == 1]
    for stage in reversed(stages):
        for slot in sorted(stage['slots'], key=lambda item: -item['indexCount']):
            share = alpha_of.get(slot['material'], 0.0)
            if 0.15 <= share <= 0.95:
                return stage, slot
    # A tree with bark only (snag, dead trunk) has no foliage to card; it keeps
    # its client stages instead of turning into a brown rectangle.
    return None


def far_card(entry: dict, mesh: str, source: Path, alpha_of: dict) -> dict | None:
    """One crossed far card for a tree whose client chain stops near.

    Shape and tint come from the client's own coarsest stage: its bounds give
    the two quads, its crown slot gives the material, the mean vertex colour of
    that slot gives the tint, and its UV rectangle gives the texture cut. The
    card keeps the client's numbers wherever it can and invents no texture.
    """
    visible = [stage for stage in (entry.get('stufen') or []) if stage.get('art') == 1]
    if not visible:
        return None
    chosen = crown_slot(entry, alpha_of)
    if chosen is None:
        return None
    stage, slot = chosen
    data = read_stage_binary(source / 'meshes' / f"{mesh}-l{stage['stufe']}.bin")
    if data is None:
        return None
    last = visible[-1]
    west, low, south, east, high, north = last['bounds']
    width = max(east - west, north - south)
    height = high - low
    if width <= 0 or height <= 0:
        return None
    centre_x = (west + east) / 2
    centre_z = (south + north) / 2
    span = slot['vertexStart'], slot['vertexStart'] + slot['vertexCount']
    us = data['uvs'][span[0] * 2:span[1] * 2:2]
    vs = data['uvs'][span[0] * 2 + 1:span[1] * 2 + 1:2]
    u0, u1 = uv_cut(us)
    v0, v1 = uv_cut(vs)
    colours = data['colours'][span[0] * 4:span[1] * 4]
    count = max(1, len(colours) // 4)
    tint = [round(sum(colours[i::4]) / count) for i in range(3)]
    if max(tint) < 40:
        # The vertex colour channel is unused on some vegetation stages (all
        # zero). A black tint would paint the card black; white is neutral in
        # the shader's tint multiply.
        tint = [255, 255, 255]
    half = width / 2
    corners = [
        # plane facing +z
        (centre_x - half, low, centre_z, u0, v0),
        (centre_x + half, low, centre_z, u1, v0),
        (centre_x + half, high, centre_z, u1, v1),
        (centre_x - half, high, centre_z, u0, v1),
        # plane facing +x
        (centre_x, low, centre_z - half, u0, v0),
        (centre_x, low, centre_z + half, u1, v0),
        (centre_x, high, centre_z + half, u1, v1),
        (centre_x, high, centre_z - half, u0, v1),
    ]
    indices = [0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7]
    return {
        'vertexStart': 0,
        'vertices': [(x, y, z) for x, y, z, _u, _v in corners],
        'uvs': [(u, v) for _x, _y, _z, u, v in corners],
        'colours': [(*tint, 255) for _ in corners],
        'indices': indices,
        'material': slot['material'],
        'detail': max(CARD_DETAIL, round(last['detail'] * 1.2, 8)),
    }


def write_card_binary(path: Path, card: dict) -> int:
    vertices = card['vertices']
    indices = card['indices']
    with open(path, 'wb') as handle:
        handle.write(b'LLB3DOBJ' + struct.pack('<5I', BINARY_VERSION, 1,
                                               len(vertices), len(indices), 0))
        handle.write(struct.pack(f'<{len(vertices) * 3}f',
                                 *(value for point in vertices for value in point)))
        handle.write(struct.pack(f'<{len(vertices) * 2}f',
                                 *(value for uv in card['uvs'] for value in uv)))
        handle.write(bytes(value for colour in card['colours'] for value in colour))
        handle.write(struct.pack(f'<{len(indices)}H', *indices))
    return path.stat().st_size


def card_needed(entry: dict) -> bool:
    stages = [stage for stage in (entry.get('stufen') or []) if stage.get('art') == 1]
    if not stages:
        return False
    far = max(stage['detail'] for stage in stages)
    return min(OBJ_FAR + 0.8,
               far * CARD_VIEW_HEIGHT / FOV_FACTOR / OBJ_PIXEL_ERROR * OBJ_VIS_TAIL) < CARD_NEEDED


def copy_objekte(source: Path, target: Path, log=print) -> dict | None:
    """Copy the prepared object package into the served world folder.

    ``objekte/pool.json`` is the compact shared mesh, material and texture pool
    with one block list per region; ``objekte/pool-<region>.json`` repeats it
    with a single block list for tools that read one region.
    ``objekte/r<region>/<by>_<bx>.json`` lists one landblock,
    ``objekte/meshes/`` holds the LOD binaries (plus one generated far card per
    tree that ends before the fog) and ``objekte/texturen/`` the albedos. The
    viewer loads the shared pool once and the blocks around the camera, one
    stage at a time.
    """
    manifest_file = source / 'manifest.json'
    if not manifest_file.is_file():
        log('no object package at %s, skipping' % source)
        return None
    manifest = json.loads(manifest_file.read_text(encoding='utf-8'))
    classes = manifest['format']['klassen']
    class_index = {name: index for index, name in enumerate(classes)}
    open_door_names = [index for index, name in enumerate(manifest.get('namen', []))
                       if OPEN_DOOR_NAME.search(name.rsplit('/', 1)[-1])]
    depth_mask_names = [index for index, name in enumerate(manifest.get('namen', []))
                        if 'depthmask' in name.lower()]
    folder = target / 'objekte'
    if folder.exists():
        shutil.rmtree(folder)
    (folder / 'texturen').mkdir(parents=True)
    (folder / 'meshes').mkdir(parents=True)

    textures = ['']
    texture_index: dict[str, int] = {}
    texture_set: dict[str, int] = {}
    # A texture belongs to the building set when any building mesh uses it;
    # otherwise it is vegetation (or an untextured slot, which stays building).
    # Masonry of the proven rule reads up close like a building and keeps the
    # same 256 px set.
    for entry in manifest['meshes'].values():
        if not {'Gebäude', 'Requisiten', 'Türen und Tore', 'Mauerwerk'}.intersection(
                entry.get('klassen', [])):
            continue
        for material in entry.get('materialien') or []:
            albedo = (manifest['texturen'].get(material) or {}).get('albedo')
            if albedo:
                texture_set[albedo['textur']] = TEXTURE_SET['Gebäude']
    materials = []
    material_index: dict[str, int] = {}
    # The second colour is its own slot: one texture list and one 256 px array,
    # a 1-based index per material (0 = the array's white layer, so a material
    # without a second colour multiplies by 1). Its own repeat follows the same
    # rule as the albedo, so one copy of the tiled image covers one UV unit.
    zweitefarben = ['']
    zweit_index: dict[str, int] = {}
    # The normal map is its own slot as well: one texture list and one 256 px
    # LINEAR array, a 1-based index per material (0 = the array's flat layer
    # (128, 128, 255), so a material without a normal map decodes to +Z and
    # leaves the light term untouched).
    normalen = ['']
    normal_index: dict[str, int] = {}
    for material, entry in manifest['texturen'].items():
        albedo = entry.get('albedo') or {}
        layer, repeat, texture_size, set_index = 0, [1, 1], TEXTURE_SIZE['Gebäude'], 0
        file = albedo.get('datei')
        if file:
            set_index = texture_set.get(albedo['textur'], TEXTURE_SET['Bäume'])
            texture_size = TEXTURE_SIZE['Gebäude'] if set_index == 0 else TEXTURE_SIZE['Bäume']
            width, height = albedo['export']
            repeat = list(texture_repeat(width, height, texture_size))
            if file not in texture_index:
                texture_index[file] = len(textures)
                textures.append(file)
            layer = texture_index[file]
        material_index[material] = len(materials)
        alpha = 0.0 if albedo.get('alphaMode') == 'opaque' else albedo.get('alphaBelow128', 0.0)
        record = {'t': layer, 's': set_index, 'size': texture_size, 'r': repeat,
                  'a': round(alpha, 4)}
        wasser = entry.get('wasser')
        if wasser is not None:
            # Untextured water material: flat surface colour and its alpha
            # (the material's own water colour, no albedo texture).
            record['w'] = [round(wasser['farbe'][0], 6), round(wasser['farbe'][1], 6),
                           round(wasser['farbe'][2], 6), round(wasser['alpha'], 4)]
        second = entry.get('zweiteFarbe') or {}
        file2 = second.get('datei')
        if file2:
            if file2 not in zweit_index:
                zweit_index[file2] = len(zweitefarben)
                zweitefarben.append(file2)
            record['z'] = zweit_index[file2]
            width, height = second['export']
            record['zr'] = list(texture_repeat(width, height, TEXTURE_SIZE['Zweit']))
        normal = entry.get('normal') or {}
        file3 = normal.get('datei')
        if file3:
            if file3 not in normal_index:
                normal_index[file3] = len(normalen)
                normalen.append(file3)
            record['n'] = normal_index[file3]
            width, height = normal['export']
            record['nr'] = list(texture_repeat(width, height, TEXTURE_SIZE['Normal']))
        materials.append(record)

    for file in textures[1:]:
        shutil.copyfile(source / 'texturen' / file, folder / 'texturen' / file)
    for file in zweitefarben[1:]:
        if file not in texture_index:
            shutil.copyfile(source / 'texturen' / file, folder / 'texturen' / file)
    for file in normalen[1:]:
        if file not in texture_index:
            shutil.copyfile(source / 'texturen' / file, folder / 'texturen' / file)

    # The far card asks which albedo really has holes (a texture property), not
    # whether the material gets an alpha test in the renderer (a shader
    # property, see build_objekte.material_texture). Keeping the texture
    # statistic here leaves every generated card binary unchanged when only a
    # material's cutout decision flips.
    texture_alpha = {material: (entry.get('albedo') or {}).get('alphaBelow128', 0.0)
                     for material, entry in manifest['texturen'].items()}

    meshes = []
    known = [(entry['index'], mesh, entry) for mesh, entry in manifest['meshes'].items()]
    for index, _, _ in sorted(known):
        if index != len(meshes):
            raise ValueError('meshes are not indexed contiguously: %d' % index)
        meshes.append(None)
    cards = []
    for _, mesh, entry in known:
        stages = []
        auxiliary = []
        # Older prepared manifests still interleave auxiliary draws with LODs.
        for stage in entry.get('stufen', []) + entry.get('hilfsgruppen', []):
            packed = {
                'd': round(stage['detail'], 8),
                's': [[material_index[slot['material']], slot['vertexStart'],
                       slot['vertexCount'], slot['indexStart'], slot['indexCount']]
                      for slot in stage['slots']],
            }
            if stage['art'] == 2:
                auxiliary.append({'l': stage['stufe'], **packed})
            elif stage['art'] == 1 and stage['stufe'] == len(stages):
                stages.append(packed)
            else:
                raise ValueError(f'Unexpected draw order in {mesh}')
        bounds = entry['stufen'][0]['bounds'] if entry.get('stufen') else [-1, -1, -1, 1, 1, 1]
        mask_only = bool(stages) and all(
            slot['material'] in DEPTH_MASK_MATERIALS
            for stage in entry['stufen'] if stage['art'] == 1 for slot in stage['slots'])
        card = None
        if 'Baum' in entry.get('klassen', []) and card_needed(entry):
            card = far_card(entry, mesh, source, texture_alpha)
            if card:
                stages.append({
                    'd': card['detail'],
                    's': [[material_index[card['material']], 0, 8, 0, 12]],
                    'fern': 1,
                })
                cards.append((folder / 'meshes' / f'{mesh}-l{len(stages) - 1}.bin', card))
        meshes[entry['index']] = {
            'id': mesh,
            'k': sorted(class_index[name] for name in entry.get('klassen', [])),
            'b': [round(value, 6) for value in bounds],
            'st': stages,
            **({'aux': auxiliary} if auxiliary else {}),
            **({'depthMask': True} if mask_only else {}),
            **({'fern': 1} if card else {}),
        }

    mesh_bytes = 0
    for file in sorted((source / 'meshes').glob('*.bin')):
        shutil.copyfile(file, folder / 'meshes' / file.name)
        mesh_bytes += file.stat().st_size
    for path, card in cards:
        mesh_bytes += write_card_binary(path, card)
    texture_bytes = sum((folder / 'texturen' / file).stat().st_size for file in textures[1:])
    zweit_bytes = sum((folder / 'texturen' / file).stat().st_size
                      for file in zweitefarben[1:] if file not in texture_index)
    normal_bytes = sum((folder / 'texturen' / file).stat().st_size
                       for file in normalen[1:] if file not in texture_index)

    summary = {}
    shared = {
        'format': POOL_FORMAT,
        'block': BLOCK,
        'klassen': classes,
        'offeneTuernamen': open_door_names,
        'depthMaskNames': depth_mask_names,
        'textureSize': [TEXTURE_SIZE['Gebäude'], TEXTURE_SIZE['Bäume'], TEXTURE_SIZE['Zweit'],
                        TEXTURE_SIZE['Normal']],
        'texturen': textures,
        'zweitefarben': zweitefarben,
        'normalen': normalen,
        'materialien': materials,
        'meshes': meshes,
        'regionen': {},
    }
    for region, blocks in manifest['regionen'].items():
        destination = folder / ('r%s' % region)
        destination.mkdir()
        names = []
        for key in blocks:
            bx, by = (int(value) for value in key.split('-'))
            source_file = source / ('region-%s' % region) / 'bloecke' / ('%d-%d.json' % (bx, by))
            if not source_file.is_file():
                continue
            shutil.copyfile(source_file, destination / ('%d_%d.json' % (by, bx)))
            names.append('%d_%d' % (by, bx))
        names = sorted(names)
        shared['regionen'][str(region)] = names
        pool = {
            **{key: value for key, value in shared.items() if key != 'regionen'},
            'region': int(region),
            'bloecke': names,
        }
        (folder / ('pool-%s.json' % region)).write_text(
            json.dumps(pool, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        summary[region] = {
            'blocks': len(names),
            'objects': sum(blocks[key][0] for key in blocks),
            'meshes': len(meshes),
            'textures': len(textures) - 1,
        }
    # One pool for every region: the catalogue is identical, the region only
    # selects its block list. The viewer loads this once and keeps meshes and
    # textures across a region switch.
    (folder / 'pool.json').write_text(
        json.dumps(shared, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    (folder / 'index.json').write_text(json.dumps({
        'format': POOL_FORMAT,
        'regionen': summary,
        'meshes': len(meshes),
        'textures': len(textures) - 1,
        'meshBytes': mesh_bytes,
        'textureBytes': texture_bytes,
        'zweiteFarben': len(zweitefarben) - 1,
        'zweiteFarbenBytes': zweit_bytes,
        'normalen': len(normalen) - 1,
        'normalenBytes': normal_bytes,
        'farCards': len(cards),
        'quelle': str(source),
    }, ensure_ascii=False, indent=1), encoding='utf-8')
    log('object package: %s' % ', '.join(
        'r%s %d blocks / %d objects' % (region, row['blocks'], row['objects'])
        for region, row in sorted(summary.items())))
    log('object package: %d meshes (%.1f MB), %d textures (%.1f MB), %d far cards, '
        '%d zweite Farben (%.1f MB), %d Normalen (%.1f MB)' % (
            len(meshes), mesh_bytes / 1048576, len(textures) - 1,
            texture_bytes / 1048576, len(cards), len(zweitefarben) - 1,
            zweit_bytes / 1048576, len(normalen) - 1, normal_bytes / 1048576))
    return summary


def main() -> int:
    from build_bree_houses import CLIENT, REGION as BREE_REGION, export as export_houses
    from build_bree_trees import inventory

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--daten', type=Path, default=QUELLE)
    parser.add_argument('--ziel', type=Path, default=ZIEL)
    parser.add_argument('--navigation', type=Path, default=NAVIGATION)
    parser.add_argument('--client', type=Path, default=CLIENT)
    parser.add_argument('--boden', type=Path,
                        default=(GEBIET if mixed_ground(GEBIET) else BODEN),
                        help='baked ground to copy (v1: %s, mixed core/ring: %s)' % (BODEN, GEBIET))
    parser.add_argument('--boden-version', type=int, default=None,
                        help='override the bake version derived from --boden')
    parser.add_argument('--boden-erzwingen', action='store_true',
                        help='allow an older bake to replace a newer one')
    parser.add_argument('--nur-boden', action='store_true',
                        help='update the baked ground and viewer script in an existing build')
    parser.add_argument('--nur-objekte', action='store_true',
                        help='update the object package, its meta entry and the viewer script')
    parser.add_argument('--objekte', type=Path,
                        default=(OBJEKTE_REPARIERT if OBJEKTE_REPARIERT.is_dir() else OBJEKTE))
    parser.add_argument('--ohne-objekte', action='store_true',
                        help='skip the prepared object package')
    parser.add_argument('--marker-erzwingen', action='store_true',
                        help='write marker files even when the giver count drops')
    args = parser.parse_args()
    daten = args.daten.expanduser()
    ziel = args.ziel.expanduser()
    if args.nur_objekte:
        objekte = copy_objekte(args.objekte.expanduser(), ziel, print)
        meta_file = ziel / 'meta.json'
        meta = json.loads(meta_file.read_text(encoding='utf-8'))
        meta['objectRegions'] = sorted(int(region) for region in objekte)
        meta['objects'] = objekte
        write_json(meta_file, meta)
        # The viewer belongs to the pool: a new pool format may carry new
        # classes and therefore new layer buttons.
        for name in ('welt.html', 'welt.css', 'welt.js'):
            write_changed(HERE / 'welt' / name, ziel / name)
        return 0
    # Before anything is written: a run must not quietly downgrade the ground.
    # The object-only path above copies no ground and is exempt.
    ground_guard(args.boden.expanduser(), ziel, args.boden_version,
                 args.boden_erzwingen)
    if args.nur_boden:
        manifest = ziel / 'meta.json'
        meta = json.loads(manifest.read_text(encoding='utf-8'))
        meta['ground'] = copy_ground(args.boden.expanduser(), ziel,
                                     version=args.boden_version, force=args.boden_erzwingen)
        write_changed(HERE / 'welt' / 'welt.js', ziel / 'welt.js')
        write_json(manifest, meta)
        return 0
    definitions = json.loads((daten / 'karten.json').read_text(encoding='utf-8'))
    by_id = {area['idx']: area for area in definitions}
    overview = args.navigation.expanduser()
    if not overview.is_file():
        parser.error('Run export_welt_navigation.js first to capture the map overview.')
    regionen = map_navigation(daten.parent / 'web' / 'gebiete-de.js', overview, by_id)

    # Which blocks have a terrain tile in the local cache. Everything else
    # still has a height map and gets a flat ground colour.
    terrain = Path.home() / '.cache' / 'llb-terrain' / 'public'
    stand = terrain / json.loads((terrain / 'manifest.json').read_text())['version']
    # One coverage bitmap per source tile level: level L covers 256 >> L tiles
    # per side, so the client can ask for a tile that really exists instead of
    # firing requests into 404s.
    coverage = {}
    for region_dir in sorted(stand.glob('r*')):
        region = region_dir.name[1:]
        if not region.isdigit():
            continue
        levels = []
        for lod in range(6):
            size = 256 >> lod
            bits = bytearray(size * size // 8)
            folder = region_dir / str(lod)
            if folder.is_dir():
                for tile in folder.glob('*.webp'):
                    try:
                        by, bx = (int(value) for value in tile.stem.split('_', 1))
                    except ValueError:
                        continue
                    if 0 <= bx < size and 0 <= by < size:
                        index = by * size + bx
                        bits[index // 8] |= 1 << (index % 8)
            levels.append(base64.b64encode(bytes(bits)).decode('ascii'))
        coverage[region] = levels

    marker = {}
    landmarks = json.loads((daten / 'landmarken.json').read_text(encoding='utf-8'))['landmarken']
    for ident, item in landmarks.items():
        lon, lat = item.get('lon'), item.get('lat')
        if lon is None or lat is None:
            continue
        region = item.get('game_region') or 1
        name = (item.get('name') or {}).get('de') or ident
        marker.setdefault(str(region), []).append([ident, 0, name, lon, lat, ''])
    givers = json.loads((daten / 'auftraggeber.json').read_text(encoding='utf-8'))['givers']
    for ident, item in givers.items():
        roles = item.get('roles') or ([item.get('role')] if item.get('role') else [])
        if 'quest_giver' not in roles:
            continue
        place = next((p for p in item.get('places') or [] if p.get('lon') is not None), None)
        if place is None:
            continue
        block = place.get('block') or []
        region = block[0] if block else 1
        name = (item.get('name') or {}).get('de') or ident
        ort = (place.get('ort') or {}).get('de', '')
        marker.setdefault(str(region), []).append([ident, 1, name, place['lon'], place['lat'], ort])

    # Never shrink the marker set: a giver catalogue without roles/places
    # carries no quest giver at all and would drop thousands of points.
    marker, region_markers = keep_markers(marker, marker_counts(ziel), args.marker_erzwingen)

    ziel.mkdir(parents=True, exist_ok=True)
    export_houses(args.client.expanduser(), ziel)
    inventory(args.client.expanduser(), ziel)
    objekte = None if args.ohne_objekte else copy_objekte(args.objekte.expanduser(), ziel, print)
    minimap = ziel / 'minimap'
    minimap.mkdir(exist_ok=True)
    entries = [entry for region in regionen for area in region['gebiete'] for entry in area['untergebiete']]
    copied = set()
    for entry in entries:
        image = daten.parent / 'webp' / 'de' / 'thumb' / f"{entry['karte']}.webp"
        if image.is_file():
            if image.name not in copied:
                shutil.copyfile(image, minimap / image.name)
                copied.add(image.name)
            entry['minimap'] = 'minimap/' + image.name
    (ziel / 'gebiete.json').write_text(
        json.dumps({'regionen': regionen}, ensure_ascii=False, indent=1), encoding='utf-8')
    for region, rows in marker.items():
        (ziel / ('marker-%s.json' % region)).write_text(
            json.dumps(rows, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    (ziel / 'abdeckung.json').write_text(
        json.dumps(coverage, separators=(',', ':')), encoding='utf-8')
    meta = {
        'origin': list(ORIGIN),
        'block': BLOCK,
        'sample': SAMPLE,
        'height': {
            'divisor': HEIGHT_DIVISOR,
            'offset': HEIGHT_OFFSET,
            'vertical': VERTICAL,
        },
        # One vertical factor per game region: the raw height ranges differ by
        # an order of magnitude (Bree hills vs Mordor mountains, multi-level
        # Moria). Within a region the factor stays constant, so the world has
        # no seams; a jump to another region may change it.
        'scales': {'1': 0.0025, '2': 0.0013, '3': 0.0015, '4': 0.001,
                   '5': 0.0015, '6': 0.001, '14': 0.0025},
        'regions': region_markers,
        'houseRegions': [BREE_REGION],
        'treeRegions': [BREE_REGION] if (ziel / f'baum-index-{BREE_REGION}.json').is_file() else [],
        'objectRegions': sorted(int(region) for region in objekte) if objekte else [],
        'objects': objekte or {},
        'ground': copy_ground(args.boden.expanduser(), ziel,
                               version=args.boden_version, force=args.boden_erzwingen),
    }
    (ziel / 'meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding='utf-8')
    for name in ('welt.html', 'welt.css', 'welt.js'):
        shutil.copyfile(HERE / 'welt' / name, ziel / name)

    karten = sum(len(g['untergebiete']) for r in regionen for g in r['gebiete'])
    print('wrote %s' % ziel)
    print('%d regions, %d areas, %d map targets' % (
        len(regionen), sum(len(r['gebiete']) for r in regionen), karten))
    print('markers: %s' % ', '.join('%s=%d' % (r, n) for r, n in sorted(region_markers.items())))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
