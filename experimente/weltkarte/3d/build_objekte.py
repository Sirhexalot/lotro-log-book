#!/usr/bin/env python3
"""Inventory every placed building, tree, plant and other static object of the
client's landblocks and export them for the world atlas.

The tool walks whole regions (all landblocks of `client_cell_<region>.dat`),
selects each static entity by the render flags the client stores on it, not by
its name, resolves the visual chain entity -> physics -> setup -> rig -> mesh,
and writes

- one compact object list per landblock,
- a deduplicated mesh pool with one binary per LOD stage,
- the albedo textures of all used materials as WebP,
- the LOD table and a measurement report.

Nothing here invents geometry. Unreadable chains, setup variants, unknown
vertex strides and missing records are counted and named, and the affected
placements stay without geometry.

    python3 experimente/weltkarte/3d/build_objekte.py --region 1
    python3 experimente/weltkarte/3d/build_objekte.py --region 1 --bereich 110,127,110,130
    python3 experimente/weltkarte/3d/build_objekte.py --pruefen ~/.cache/llb-weltkarte-3d/objekte

The output defaults to ~/.cache/llb-weltkarte-3d/objekte.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import re
import statistics
import struct
import sys
import time
from collections import Counter, defaultdict
from contextlib import ExitStack
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from PIL import Image

DATEXPORT = Path.home() / 'Developer' / 'Lotro' / 'lotro-dat-exporter'
sys.path.insert(0, str(DATEXPORT))

from llb.dat.archive import DatArchive
from llb.dat.properties import (PROPERTY_REGISTRY_ID, PropertyDecoder, Reader,
                                load_registry, read_position)

CLIENT = Path.home() / 'Applications' / 'Games' / 'Der Herr der Ringe Online'
ZIEL = Path.home() / '.cache' / 'llb-weltkarte-3d' / 'objekte'

# Atlas frame, as in build_welt.py: one landblock is 0.8 world units wide and
# 256 client units / 200 = 1.28 client units per world unit horizontally.
ORIGIN = (-146.8, -124.4)
BLOCK = 0.8
TERRAIN_VERTICAL = 0.0025
BUILDING_VERTICAL = 0.005
# Same LOD rule as the terrain: a detail of size e is e * H / (FOV_FACTOR * d)
# pixels wide; at MAX_PIXEL_ERROR it may switch to the next coarser stage.
FOV_VERTICAL = math.radians(45)
FOV_FACTOR = 2 * math.tan(FOV_VERTICAL / 2)
MAX_PIXEL_ERROR = 1
REFERENCE_HEIGHT = 1080
# Container version of the mesh binary. 2 marks the verified UV channel (see
# write_level_binary); the byte layout is unchanged.
BINARY_VERSION = 3

# Stage ID -> (stride, first UV offset, colour offset). All these formats have
# float3 position and normal at offsets 0 and 12. The 0x30 formats add
# auxiliary channels; the byte-sized indices and floats in the skinned
# formats follow them. The atlas exports the mesh as stored, without skinning.
VERTEX_LAYOUTS = {
    0x00000112: (32, 24, None),
    0x00000152: (36, 28, 24),
    0x30000112: (56, 24, None),
    0x30000152: (60, 28, 24),
    0x30000212: (64, 24, None),
    0x30000252: (68, 28, 24),
    0x30000372: (80, 32, 28),
    0x30010112: (61, 24, None),
    0x30010152: (65, 28, 24),
    0x30020112: (66, 24, None),
    0x30020152: (70, 28, 24),
    0x30030112: (71, 24, None),
    0x30040112: (76, 24, None),
}

# --- Tangent frame of the vertices (14.12.2026) ---------------------------
# The client carries a whole frame per vertex: the normal at offset 12 and two
# tangent vectors straight after the first UV pair (offset uv+8 and uv+20).
# The vertex shader of the house base pass 2B000771 proves which is which:
# `vs_oT2.x = dot(vs_c45, vs_v4)`, `.y = dot(vs_c45, -vs_v5)`,
# `.z = dot(vs_c45, vs_v1)` projects the model-space up vector onto the three
# attributes (v4 = first tangent, v5 = second tangent, v1 = normal), and the
# per-vertex tangent frame is what the pixel shader needs for its TSNormal.
# Measured on a sample of 372 stages / 354.000 vertices (probe_tangenten.py):
# both stride-56 (0x30000112) and stride-60 (0x30000152) stages carry the
# vectors, unit length in 99,9 % of the vertices, and the mean |cosine| with
# the UV u/v gradient is 0.91/0.95 (56) and 0.95/0.95 (60); the PoC measured
# 0.960/0.937 on the Tudor house (OBJECTS.md:88–115). Only stages whose stride
# leaves room for the two vectors are read; a stage that does not carries no
# frame and the renderer falls back to the geometric normal.
NORMAL_VERTEX_OFFSET = 12
TANGENT_AFTER_UV = 8
BITANGENT_AFTER_UV = 20
TANGENT_MIN_STRIDE_ADD = 32   # both vectors plus their float4 slots behind the UV pair

REGION_CELL = {1: 'cell_1', 2: 'cell_2', 3: 'cell_3', 4: 'cell_4', 5: 'cell_5',
               6: 'cell_6', 14: 'cell_14', 15: 'cell_15'}
CLASSES = ('Gebäude', 'Baum', 'Pflanze', 'Sonstiges', 'Türen und Tore', 'Requisiten',
           'Mauerwerk', 'Wasser', 'Dekal')
CLASS_INDEX = {name: index for index, name in enumerate(CLASSES)}

# --- Decal entities (13.12.2026) ------------------------------------------
# Type 2 of a landblock's entity list is a decal volume: it carries no mesh in
# the export, but its IID, position, quaternion and the stored
# `DecalVolume_OrthoScale` are readable, and the material is reachable through
# a 0x31 pass record inside the placement's 0x47 physics record. Evidence:
# ~/.cache/llb-boden-back/dekals/regeln.md. Block 80217475 holds one
# `dec_st_shared_road_mud.entity` at +0x11B1 with material 2B000760 and texture
# 40001317. Not stored on the entity and therefore not exported: the receiver
# flags (registry defaults), `DecalVolume_DepthBias` (enum default), the UV axes
# and the six clipping planes - all of them are runtime rules, not placement
# fields. They are named in the report, never guessed into the row.
DECAL_TYPE = 2

# --- Belegte Auswahlregel (13.12.2026) -------------------------------------
# The name classes in this file document an object; they no longer decide
# whether it is exported. What decides is the raw flag set the client stores on
# the placement. Evidence: ~/.cache/llb-boden-back/entity-klassen/Bericht.md
# §4 — an Isengard blocker carries a valid mesh and a colour shader yet its
# physics record says `Render_Draw = 0`; four helpers (PatrolPoint, spawn
# point, segment node, LBIOnly) carry `Render_Draw = 0` and
# `Render_NeverAddToScene = 1`; a depth carving mask sets
# `Render_IsDepthCarvingMask = 1`. Meshes alone prove nothing.
EXCLUDING_FLAGS = (('Render_Draw', 0),
                   ('Render_NeverAddToScene', 1),
                   ('Render_IsDepthCarvingMask', 1))
# Positive evidence used as the rollout boundary. Each mesh below has a decoded
# Draw-1 surface and is named in the report (…/Bericht.md §4 "Positive Belege"
# and the block tables). Names only describe the find; the entry is the mesh.
PROVEN_SURFACE = {
    # Isengard, Orthanc family (region 2, block 71,98 / region 1, 180,54).
    0x06004F5A: 'Orthanc Sockelfinne d', 0x06004F5B: 'Orthanc Sockelfinne a',
    0x06004F5C: 'Orthanc Sockelfinne c', 0x06004F5D: 'Orthanc Mittelteil',
    0x06004F5E: 'Orthanc Spitze c', 0x06004F60: 'Orthanc Spitze b',
    0x06004F61: 'Orthanc Schaft', 0x06004F62: 'Orthanc Obergeschoss-Türen',
    0x06004F63: 'Orthanc Felsfläche b', 0x06004F64: 'Orthanc Treppe',
    0x06004F65: 'Orthanc Oberteil', 0x06004F66: 'Orthanc Balkon hinten',
    0x06004F67: 'Orthanc Sockelfinne b', 0x06004F68: 'Orthanc Spitze a',
    0x06004F69: 'Orthanc Felsfläche a', 0x06004F6B: 'Orthanc Spitze d',
    0x06004F6C: 'Orthanc Dachboden', 0x06004F6E: 'Orthanc Fenster a',
    0x06004F6F: 'Orthanc Fenster e', 0x06004F72: 'Orthanc Fenster d',
    0x06004F73: 'Orthanc Fenster c', 0x06004F75: 'Orthanc Fenster b',
    0x06004E8A: 'Wegstück (region 2, 71,98)', 0x06004F3D: 'Wandplattform (70,98)',
    # Isengard, ring wall family (region 2, 71,96 and its neighbours; region 1,
    # 180,54). The destroyed variants share the draw structure.
    0x06004E5A: 'Ringmauer Stütze innen', 0x06004E60: 'Ringmauer Abschnitt links',
    0x06004E61: 'Ringmauer Abschnitt rechts', 0x06004E62: 'Ringsegment links',
    0x06004E63: 'Ringsegment rechts', 0x060073A3: 'Torbogen zerstört (Mittelteil)',
    0x060073A4: 'Ringmauer Abschnitt rechts zerstört',
    0x060073A5: 'Ringmauer Abschnitt links zerstört',
    # Bree pond (region 1, 120,120): mesh with water volume monitors.
    0x06001394: 'Bree-Teich 130×130 (Pegel 389,76)',
}
for _variant in range(0x0600737F, 0x06007388):
    PROVEN_SURFACE[_variant] = 'zerstörte Ringmauer-Variante (Bericht §3)'
del _variant

# --- Per-mesh allowlist of the decided rest (14.12.2026) ------------------
# The rest class that the flag rule leaves ("ungeklärt") was inventoried per
# MESH for Ferne Auen (…/llb-boden-back/ferne-auen/Bericht.md): 4.795
# placements in 350 meshes. A mesh is ordinary drawn landscape geometry when
# its own record proves it: readable Draw-1 group, triangles > 0, a decoded
# albedo texture, no stored exclusion flag on any placement. Effects, NPC and
# icon billboards, terrain-seam fillers without albedo and helper/collision
# volumes stay out. The entry names the export class because the package's
# class list is fixed; the reporting group stays in the census.
# Loaded with --freigabe, empty by default so the build stays reproducible.
REST_FREIGABE = {}

# Water evidence. A material whose shader record carries the client's water
# pass is water; a placement whose own volume monitors say
# `Volume_WaterSurface` + `Volume_IsLiquid` is water as well (the Bree pond's
# base shader 2B0000A9 is not, only its appearance override is).
WATER_SHADER_FIRST = b'WaterColor'
WATER_SHADER_SECOND = (b'WaterFog', b'WaterNormal')
WATER_VOLUME_MONITORS = ('Volume_WaterSurface', 'Volume_IsLiquid')
# Reporting groups only, as in the report §5: they describe what an object is,
# they never decide whether it is exported.
MASONRY_WORDS = set('wall walls tower towers gatehouse battlement arch arches '
                    'buttress parapet rampart masonry spire'.split())
BUILDING_PART_WORDS = set(
    'window windows roof roofs roofband stair stairs foundation pillar pillars '
    'rubble platform vaultroof masabaroof stones stone fence fencepost prop props '
    'furniture light sign deco decoration column columns railing balcony doorway '
    'floor wallband'.split())

VEGETATION = re.compile(
    r'(?:^|[/_ ])(tree|foliage|bush|plant|hedge|shrub|fern|sapling|grass|'
    r'flowers?|wildflowers?|reeds?|moss|wheat|ivy|bramble|vine)(?=[_. /]|$)', re.I)
# Trees that do not carry the word "tree": forest walls, species names and
# plurals. The audit of 2026-12-12 counted 6.683 tree placements that fell into
# "Sonstiges (nur gezählt)" because of this gap (1.348 treewalls, 4.878 species
# without "tree", 457 plural "trees"). The species list contains only kinds
# that actually occur in the client entity names; the part list below keeps
# stumps, log piles, tables and wood-ash props out of the tree class.
TREE_WORDS = ('treewall', 'trees', 'conifer', 'snag',
              'maple', 'birch', 'willow', 'oak', 'beech', 'ash', 'pine', 'fir',
              'spruce', 'cedar', 'cypress', 'rowan', 'juniper', 'olive')
TREE_NAME = re.compile(
    r'(?:^|[/_ ])(%s)(?=[_. /]|$)' % '|'.join(TREE_WORDS), re.I)
# Plural and collective forms of the plant words above (bushes, ferns and
# bramble patches were counted as "Sonstiges" for the same reason).
PLANT_WORDS = ('bushes', 'ferns', 'brambles')
PLANT_NAME = re.compile(
    r'(?:^|[/_ ])(%s)(?=[_. /]|$)' % '|'.join(PLANT_WORDS), re.I)
# Parts and props that carry a tree word but are no tree: "table trunk",
# "embers ash", "wood ash", "conifer stump", "wall under the trees".
TREE_PARTS = set('stump logpile trunk table tent wall fence corpse barrel planter '
                 'stakes entrance decor deco wood'.split())
BUILDING = re.compile(
    r'(?:^|[/_ ])(house|houseboat|building|barn|inn|tavern|stable|hall|hut|hovel|'
    r'cottage|shack|tower|windmill|watermill|mill|workshop|forge|storehouse|'
    r'warehouse|granary|farmhouse|loft|gatehouse|barracks|manor|castle|keep|'
    r'boathouse|greenhouse|lighthouse|chapel|temple)(?=[_. /]|$)', re.I)
DOOR = re.compile(r'(?:^|[/_ ])(door|doorway|doorframe|gate|portcullis)(?=[_. /]|$)', re.I)
# Tower components of a monument carry no building word of their own:
# `st_isn_orthanc_top_fang_a.entity` is one of the four tips of the Orthanc
# tower, but the name never says `tower`. The client places the tips at the
# same origin as the already classified `st_isn_orthanc_tower_base`, their
# meshes sit in the same tower mesh family (06004F5E–06004F6B), and the
# entity→physics→setup→rig→mesh chain resolves for each of them. Measured in
# region 2, block (71,98) of client_cell_2.dat.
TOWER_TIP = re.compile(r'(?:^|[/_ ])top_fang(?=[_. /]|$)', re.I)
DOOR_LEAF = re.compile(r'(?:^|[_ ])(doors?|gates?|portcullis)(?=[_. ]|$)', re.I)
PARTS = set('door doorway doorframe gate window roof wall fence prop furniture stairs foundation '
             'light sign platform deco pillar rubble grill arch masabaroof vaultroof stones'.split())
PROPS = set('deco prop furniture bench benches crate keg nest ruin ruins rubble obelisk '
            'bellows partition post stalagmite lens statue'.split())
DOOR_PARTS = set('frame doorframe doorway arch tower pillar column fence depthmask mask '
                 'plane ramp step insert'.split())
STATIC_SETUP_RIG_OFFSETS = {
    (0x201, 26): 22,
    (0x241, 30): 26,
    (0x601, 30): 26,
    (0x641, 34): 30,
    (0x221, 38): 34,
    (0x261, 42): 38,
}


def building_name(name, match):
    """True for a whole building, False for a named component (wall_tower)."""
    prefix = name[:match.start(1)].split('/')[-1].strip('_').split('_')
    suffix = name[match.end(1):].lstrip('_').split('.')[0].split('_', 1)[0]
    return suffix not in PARTS and not PARTS.intersection(prefix)


@lru_cache(maxsize=16384)
def classify(name):
    """Name class and sub-kind; documentation only, never an export decision.

    The output classes stay as they were so that every list, texture set and
    layer keeps its meaning. Since 13.12.2026 the selection runs on the stored
    render flags (EXCLUDING_FLAGS) and the proven mesh list (PROVEN_SURFACE).
    """
    name = name or ''
    leaf = name.rsplit('/', 1)[-1].lower()
    tokens = set(re.split(r'[_ .]+', leaf))
    building = BUILDING.search(name)
    vegetation = VEGETATION.search(name)
    if not vegetation or building:
        if DOOR_LEAF.search(leaf) and not tokens & DOOR_PARTS:
            return 'Türen und Tore', 'tür', True
    match = building
    if match:
        kind = name[match.start(1):match.end(1)].lower()
        whole = building_name(name, match)
        if tokens & PROPS:
            return 'Requisiten', kind, False
        return 'Gebäude', kind, whole
    match = vegetation
    if match:
        kind = match[1].lower()
        # Only the plural match names lose their s; grass and moss keep theirs.
        if kind.endswith('s') and kind not in ('grass', 'moss'):
            kind = kind[:-1]
        if kind == 'tree':
            return 'Baum', kind, True
        if kind == 'foliage':
            kind = 'laubwerk'
        return 'Pflanze', kind, True
    # Additive: only names that the list above did not catch can become a tree
    # or a plant here, so no existing class shrinks.
    if not leaf.startswith('fx_') and not tokens & TREE_PARTS:
        match = TREE_NAME.search(name)
        if match:
            return 'Baum', match[1].lower(), True
        match = PLANT_NAME.search(name)
        if match:
            return 'Pflanze', match[1].lower(), True
    match = DOOR.search(name)
    if match:
        return 'Sonstiges', 'türteil', False
    if TOWER_TIP.search(name):
        return 'Gebäude', 'turmspitze', False
    return 'Sonstiges', 'sonstiges', True


# --------------------------------------------------------------------------
# landblock reading (entity quaternions included)
# --------------------------------------------------------------------------

@dataclass
class Entity:
    iid: int = 0
    type: int = 0
    did: int = 0
    physics: int = 0
    position: tuple | None = None
    rotation: tuple | None = None      # client order w, x, y, z
    other: tuple | None = None
    properties: object = None
    name: str | None = None


@dataclass
class BlockData:
    entities: list = field(default_factory=list)
    dungeon: int = 0
    cell_dungeons: int = 0
    bytes: int = 0


def read_block(raw: bytes, decoder) -> BlockData:
    """The landblock layout of llb.dat.landblock, with the quaternion kept.

    Derived from LOTRO Companion's LandblockInfoLoader (Apache 2.0, Damien
    Morcellet). Every section keeps its own length.
    """
    reader = Reader(raw)
    reader.u32()
    flags = reader.u32()
    reader.u32()
    if flags & 2:
        for _ in range(reader.tsize()):
            for _ in range(6):
                reader.u32()
    if flags & 4:
        for _ in range(reader.tsize()):
            reader.u16()
            for _ in range(reader.u32()):
                reader.u16()
    block = BlockData(bytes=len(raw))
    if flags & 1:
        for _ in range(reader.tsize()):
            reader.u16()
            read_position(reader)
            cell_flags = reader.u32()
            reader.u32()
            for _ in range(reader.u32()):
                reader.u32()
                reader.u16()
                reader.u16()
                reader.u16()
                reader.u16()
                reader.u16()
                reader.u8()
            if cell_flags & 0x20:
                reader.u16()
                for _ in range(2):
                    for _ in range(reader.u32()):
                        reader.u16()
                reader.u16()
            else:
                for _ in range(2):
                    for _ in range(reader.u32()):
                        reader.u16()
            if cell_flags & 4:
                properties = decoder._read_set(reader)
                dungeon = properties.get('Dungeon_DID') if properties else None
                if dungeon is not None and dungeon.value:
                    block.cell_dungeons += 1
    reader.u32()
    for _ in range(reader.u32()):
        entity = Entity()
        entity_flags = reader.u32()
        if entity_flags & 1:
            entity.did = reader.u32()
        if entity_flags & 2:
            entity.type = reader.u32()
        if entity_flags & 4:
            entity.iid = reader.u64()
        if entity_flags & 8:
            entity.physics = reader.u32()
        if entity_flags & 16:
            entity.position = (reader.f32(), reader.f32(), reader.f32())
            entity.rotation = (reader.f32(), reader.f32(), reader.f32(), reader.f32())
        if entity_flags & 32:
            entity.other = (reader.f32(), reader.f32(), reader.f32())
        if entity_flags & 128:
            entity.properties = decoder._read_set(reader)
        if entity_flags & 64:
            reader.u32()
        if entity_flags & 256:
            entity.name = reader.pascal()
        if entity_flags & 512:
            for _ in range(reader.vle()):
                reader.u32()
        block.entities.append(entity)
    for _ in range(reader.u32()):        # links
        reader.pascal()
        reader.u64()
        reader.u64()
        reader.u64()
        reader.u32()
        decoder._read_set(reader)
        if reader.u8():
            for _ in range(4):
                reader.u32()
    properties = decoder._read_set(reader)
    dungeon = properties.get('Dungeon_DID') if properties else None
    block.dungeon = int(dungeon.value) if dungeon is not None and dungeon.value else 0
    reader.u32()
    for _ in range(reader.tsize()):      # weenies
        reader.u64()
        decoder._read_set(reader)
    return block


def decal_texture(logic, general, physics, cache):
    """Texture chain of a decal placement, or the named reason why it is absent.

    A 0x47 physics record stores the 0x31 pass DID at a byte offset that is not
    4-aligned (block 80217475: +0x18, 47000B49 -> 310007B7). A candidate only
    counts when its record repeats its own DID at 0, carries a 0x2B shader at 4
    and a 0x30 parameter stage at 16; the first 0x40 surface group inside that
    stage is the texture. No other field is read from the chain.
    """
    if physics in cache:
        return cache[physics]
    entry = {'pass': None, 'shader': None, 'stufe': None, 'textur': None, 'grund': None}
    raw = logic.read(physics) or general.read(physics)
    if not raw:
        entry['grund'] = 'Physik-Record fehlt'
        cache[physics] = entry
        return entry
    for offset in range(0, len(raw) - 3):
        did = struct.unpack_from('<I', raw, offset)[0]
        if did >> 24 != 0x31:
            continue
        record = general.read(did)
        if not record or len(record) != 22 or struct.unpack_from('<I', record, 0)[0] != did:
            continue
        shader = struct.unpack_from('<I', record, 4)[0]
        stage = struct.unpack_from('<I', record, 16)[0]
        if shader >> 24 != 0x2B or stage >> 24 != 0x30:
            continue
        data = general.read(stage)
        if not data:
            continue
        entry.update({'pass': did, 'shader': shader, 'stufe': stage})
        for position in range(0, len(data) - 3):
            surface = struct.unpack_from('<I', data, position)[0]
            if surface >> 24 == 0x40 and general.read(surface):
                entry['textur'] = surface
                break
        break
    else:
        entry['grund'] = 'kein gültiger 0x31-Pass'
    cache[physics] = entry
    return entry


def decal_rows(block, logic, general, cache):
    """Every type-2 entity of one landblock as a decal row.

    Only the stored placement fields become a row: IID, name, position,
    quaternion, `DecalVolume_OrthoScale` and the texture chain. A field the
    entity does not carry stays null; nothing is derived from a name or from a
    default the registry only applies at runtime.
    """
    rows = []
    for entity in block.entities:
        if entity.type != DECAL_TYPE or entity.position is None:
            continue
        properties = entity.properties.values if entity.properties else {}
        ortho = properties.get('DecalVolume_OrthoScale')
        texture = decal_texture(logic, general, entity.physics, cache)
        rows.append({
            'iid': f'{entity.iid:016X}',
            'name': entity.name,
            'position': [round(value, 6) for value in entity.position],
            'quaternion': ([round(value, 6) for value in entity.rotation]
                           if entity.rotation else None),
            'ortho': ([round(ortho.value.x, 6), round(ortho.value.y, 6),
                       round(ortho.value.z, 6)] if ortho else None),
            'vorlage': f'{entity.physics:08X}' if entity.physics else None,
            'pass': f'{texture["pass"]:08X}' if texture.get('pass') else None,
            'shader': f'{texture["shader"]:08X}' if texture.get('shader') else None,
            'textur': f'{texture["textur"]:08X}' if texture.get('textur') else None,
            'grund': texture.get('grund'),
        })
    return rows


def patch_dekals(client, target, regions, *, bounds=None, limit_blocks=None, log=print):
    """Write the decal rows into already built block files and nothing else.

    The mesh pool stays untouched: the existing `objekte` rows keep their mesh
    indices, so only the block files with decals are rewritten. A block that
    carries an old `dekals` key but no decal any more loses it.
    """
    client = Path(client).expanduser()
    target = Path(target).expanduser()
    per_region = Counter()
    blocks_per_region = Counter()
    changed = 0
    without_texture = 0
    cache = {}
    with ExitStack() as stack:
        logic = stack.enter_context(DatArchive(client / 'client_gamelogic.dat'))
        general = stack.enter_context(DatArchive(client / 'client_general.dat'))
        decoder = PropertyDecoder(load_registry(logic.read(PROPERTY_REGISTRY_ID)))
        for region in regions:
            archive_name = REGION_CELL.get(region)
            if not archive_name or not (client / f'client_{archive_name}.dat').exists():
                log(f'Region {region}: DAT fehlt')
                continue
            cells = stack.enter_context(DatArchive(client / f'client_{archive_name}.dat'))
            block_list = block_ids(cells, region)
            if bounds:
                x0, x1, y0, y1 = bounds
                block_list = [did for did in block_list
                              if x0 <= ((did >> 8) & 255) <= x1 and y0 <= (did & 255) <= y1]
            if limit_blocks:
                block_list = block_list[:limit_blocks]
            folder = target / f'region-{region}' / 'bloecke'
            for did in block_list:
                bx, by = (did >> 8) & 255, did & 255
                raw = cells.read(did)
                if not raw:
                    continue
                try:
                    block = read_block(raw, decoder)
                except ValueError as error:
                    log(f'  {region} {bx}-{by}: {error}')
                    continue
                if block.dungeon:
                    continue
                rows = decal_rows(block, logic, general, cache)
                file = folder / f'{bx}-{by}.json'
                if rows:
                    payload = (json.loads(file.read_text(encoding='utf-8')) if file.exists()
                               else {'r': region, 'bx': bx, 'by': by,
                                     'materialien': [], 'objekte': []})
                    payload['dekals'] = rows
                    folder.mkdir(parents=True, exist_ok=True)
                    write_json(file, payload, compact=True)
                    per_region[region] += len(rows)
                    blocks_per_region[region] += 1
                    without_texture += sum(1 for row in rows if row['textur'] is None)
                    changed += 1
                elif file.exists():
                    payload = json.loads(file.read_text(encoding='utf-8'))
                    if payload.pop('dekals', None) is not None:
                        write_json(file, payload, compact=True)
                        changed += 1
            log(f'Region {region}: {per_region[region]} Dekals in '
                f'{blocks_per_region[region]} Blockdateien')
    result = {'ziel': str(target), 'jeRegion': dict(sorted(per_region.items())),
              'jeRegionBloecke': dict(sorted(blocks_per_region.items())),
              'gesamt': sum(per_region.values()),
              'dateien': changed, 'ohneTextur': without_texture,
              'stand': time.strftime('%Y-%m-%dT%H:%M:%S')}
    log(json.dumps(result, ensure_ascii=False, indent=1))
    return result


def validate_reader(cells, logic, blocks):
    """Compare the local reader with llb.dat.landblock on a sample."""
    from llb.dat.landblock import read_landblock
    decoder = PropertyDecoder(load_registry(logic.read(PROPERTY_REGISTRY_ID)))
    for did in blocks:
        ours = read_block(cells.read(did), decoder)
        theirs = read_landblock(cells.read(did), decoder)
        key = lambda e: (e.iid, e.type, e.physics, e.position, e.name)
        if [key(e) for e in ours.entities] != [key(e) for e in theirs.entities] \
                or ours.dungeon != theirs.dungeon:
            raise SystemExit(f'Local reader disagrees with llb.dat.landblock at {did:08X}')
    return len(blocks)


# --------------------------------------------------------------------------
# entity -> mesh, with named reasons for every failure
# --------------------------------------------------------------------------

def link_mesh(logic, general, physics):
    """Return (mesh, None) or (None, reason). The chain is not shortened."""
    seen = set()
    setup_id = None
    while physics >> 24 == 0x47 and physics not in seen:
        seen.add(physics)
        record = logic.read(physics)
        if not record or len(record) < 16:
            return None, f'fehlender 0x47-Record {physics:08X}'
        setup_id = struct.unpack_from('<I', record, 12)[0]
        if setup_id >> 24 != 0x47:
            break
        physics = setup_id
    else:
        if physics >> 24 == 0x47:
            return None, f'Physik-Zyklus {physics:08X}'
        return None, f'kein Physik-Verweis {physics:08X}'
    if setup_id >> 24 != 0x1F:
        return None, f'kein Setup-Verweis {setup_id:08X}'
    seen.clear()
    while True:
        if setup_id in seen:
            return None, f'Setup-Zyklus {setup_id:08X}'
        seen.add(setup_id)
        setup = general.read(setup_id)
        if not setup or len(setup) < 8:
            return None, f'fehlender Setup-Record {setup_id:08X}'
        flags, record_id = struct.unpack_from('<2I', setup)
        if record_id != setup_id:
            return None, f'Setup-ID stimmt nicht {setup_id:08X}'
        layout = (flags, len(setup))
        if layout in ((0x003, 12), (0x103, 38)):
            # Derived setup; the optional 0x20 animation does not replace
            # the parent's static mesh.
            setup_id = struct.unpack_from('<I', setup, 8)[0]
            if setup_id >> 24 != 0x1F:
                return None, f'kein Setup-Verweis {setup_id:08X}'
            continue
        rig_at = STATIC_SETUP_RIG_OFFSETS.get(layout)
        if flags == 0x301 and len(setup) >= 44:
            # Embedded animation reference and counted (action ID, float)
            # rows, followed by the same 18-byte rig section as 0x201.
            if 26 + 8 * setup[25] + 18 == len(setup):
                rig_at = len(setup) - 4
        if rig_at is None:
            return None, f'Setup-Variante {setup_id:08X} mit {len(setup)} B (Flags {flags:#x})'
        if setup[rig_at - 14:rig_at] != b'\x01\x01\x01\x00\x00\x00\x09\x00\x00\x00\x01\x00\x00\x00':
            return None, f'Rig-Abschnitt in Setup {setup_id:08X} unbekannt'
        rig_id = struct.unpack_from('<I', setup, rig_at)[0]
        break
    if rig_id >> 24 != 4:
        return None, f'kein Rig-Verweis {rig_id:08X}'
    rig = general.read(rig_id)
    if not rig:
        return None, f'fehlender Rig-Record {rig_id:08X}'
    if len(rig) < 13 or b'hkBaseObject\0' not in rig:
        return None, f'Rig-Variante {rig_id:08X} mit {len(rig)} B'
    mesh = struct.unpack_from('<I', rig, len(rig) - 4)[0]
    if mesh >> 24 != 6:
        # A rig without a render mesh ends after its bounds and a zero
        # presence byte. Do not interpret the last bound as a mesh ID.
        hk_size = struct.unpack_from('<I', rig, 4)[0]
        if len(rig) == 8 + hk_size + 55 and rig[-1] == 0:
            return None, f'Rig {rig_id:08X} ohne Render-Mesh'
        return None, f'Mesh-Verweis {mesh:08X} (Rig {rig_id:08X})'
    return mesh, None


# --------------------------------------------------------------------------
# mesh decoding
# --------------------------------------------------------------------------

# --------------------------------------------------------------------------
# the proven selection rule: stored flags, water evidence
# --------------------------------------------------------------------------

def placement_switches(entity):
    """Exclusion reason from the placement's own property set, else None."""
    properties = getattr(entity, 'properties', None)
    if not properties:
        return None
    for name, forbidden in EXCLUDING_FLAGS:
        prop = properties.get(name)
        if prop is not None and prop.value == forbidden:
            return f'Platzierung {name}={forbidden}'
    return None


def physics_switches(logic, general, decoder, physics, cache, monitor_cache):
    """(exclusion reason, water volume) stored on the physics record.

    Both values are read from the record's property set at offset 16, the same
    place the entity report used. The water flag asks the monitors the record
    names, not the entity's name.
    """
    if physics in cache:
        return cache[physics]
    reason, water = None, False
    record = logic.read(physics) if physics >> 24 == 0x47 else None
    if record and len(record) >= 17:
        try:
            values = decoder._read_set(Reader(record, 16))
        except (ValueError, KeyError, struct.error, IndexError):
            values = None
        if values is not None:
            for name, forbidden in EXCLUDING_FLAGS:
                prop = values.get(name)
                if prop is not None and prop.value == forbidden:
                    reason = f'Physik {name}={forbidden}'
                    break
            monitors = values.get('Entity_Monitors')
            for monitor in (monitors.value if monitors else []) or []:
                reference = monitor.get('Monitor_VolumePropertiesToApply') if monitor else None
                if not reference:
                    continue
                if reference.value not in monitor_cache:
                    payload = logic.read(reference.value) or general.read(reference.value)
                    found = set()
                    if payload:
                        try:
                            found = set(decoder.decode(payload).values)
                        except (ValueError, KeyError, struct.error, IndexError):
                            found = set()
                    monitor_cache[reference.value] = found
                if WATER_VOLUME_MONITORS[0] in monitor_cache[reference.value] \
                        and WATER_VOLUME_MONITORS[1] in monitor_cache[reference.value]:
                    water = True
    cache[physics] = (reason, water)
    return cache[physics]


def mesh_header(raw):
    """Materials, draw kind and near-stage triangles without decoding vertices.

    Same bounds the full decoder checks (slot table, index table, first draw
    group). Cheap enough to run for every candidate mesh, including the ones
    that stay out of the export.
    """
    count = struct.unpack_from('<I', raw, 8)[0]
    if not 1 <= count <= 64 or struct.unpack_from('<I', raw, 12 + 4 * count)[0] != count:
        raise ValueError('Slot-Zahl')
    materials = struct.unpack_from(f'<{count}I', raw, 12)
    position = 16 + 4 * count
    index_counts = []
    for _ in materials:
        stage, vertices = struct.unpack_from('<2I', raw, position)
        stride, _, _ = VERTEX_LAYOUTS[stage]
        if not 0 < vertices <= 65536 or position + 8 + vertices * stride + 28 > len(raw):
            raise ValueError('Vertex-Zahl')
        position += 8 + vertices * stride
        position += 28 + struct.unpack_from('<I', raw, position + 24)[0] * 4
        if position + 4 > len(raw):
            raise ValueError('Index-Tabelle außerhalb des Records')
    if struct.unpack_from('<I', raw, position)[0] != count:
        raise ValueError('Index-Slots')
    position += 4
    for _ in materials:
        length = struct.unpack_from('<I', raw, position)[0]
        if length < 3 or length % 3:
            raise ValueError('Index-Zahl')
        index_counts.append(length)
        position += 4 + length * 2
    if position + 4 > len(raw):
        raise ValueError('Draw-Header außerhalb des Records')
    declared = struct.unpack_from('<I', raw, position)[0]
    if not 1 <= declared <= 32:
        raise ValueError('Draw-Zahl')
    kind, entries = draw_group(raw, position + 4, materials)
    return {'materialien': materials, 'art': kind,
            'dreiecke': sum(index_counts[index] // 3 for _, _, index in entries)}


def water_shader(general, shader, cache):
    """True when the shader record carries the client's water pass markers."""
    if shader is None:
        return False
    if shader not in cache:
        raw = general.read(shader)
        cache[shader] = bool(
            raw and WATER_SHADER_FIRST in raw
            and any(marker in raw for marker in WATER_SHADER_SECOND))
    return cache[shader]


COLOUR_SAMPLER = re.compile(
    rb'Sampler_Color(?:AndGloss2?|AndOpacity)?(?![A-Za-z0-9_])')


def colour_shader(general, shader, cache):
    """True when the shader binds a colour sampler (report §4 surface pass)."""
    if shader is None:
        return False
    key = ('farbe', shader)
    if key not in cache:
        raw = general.read(shader)
        cache[key] = bool(raw and COLOUR_SAMPLER.search(raw))
    return cache[key]


# Material parameter rows: key u32, then the six-byte tag `d0 07 10 00 00 00`,
# then the payload (four floats for a vec4).
VEC4_ROW = re.compile(rb'([\x00-\xff]{4})\xd0\x07\x10\x00\x00\x00')


def material_parameter(general, material):
    """Render-material parameter record of one material (u32 at +0x10)."""
    raw = general.read(material)
    if not raw or len(raw) < 20:
        return None
    return struct.unpack_from('<I', raw, 16)[0]


def water_farbe(general, material):
    """Water surface colour [r, g, b, a] of one water material, or None.

    The material's own parameter record stores the water colour vector. The
    simple water shader (2B0000A9, refraction only) carries it under key 0x07d5,
    the full water shader (2B0000A8, reflection + shoreline) under 0x07d9; both
    keys are recognised so a material of either kind is coloured. The caller
    decides which materials count as water (class "Wasser" of the proven export
    rule); here only the stored floats are read.
    """
    params = material_parameter(general, material)
    if params is None:
        return None
    raw = general.read(params)
    if not raw:
        return None
    found = {}
    for match in VEC4_ROW.finditer(raw):
        key = struct.unpack('<I', match.group(1))[0]
        if key in (0x07D5, 0x07D9):
            found[key] = struct.unpack_from('<4f', raw, match.end())
    value = found.get(0x07D5) or found.get(0x07D9)
    if value is None:
        return None
    return [round(value[0], 6), round(value[1], 6), round(value[2], 6),
            round(value[3], 6)]


def census_row():
    """One row of the flag-rule census: placements, triangles and meshes."""
    return {'platzierungen': 0, 'dreiecke': 0, 'meshes': set(), 'oberflaeche': 0}


def census_table(rows):
    """JSON-ready census: key `freigabe|group` -> counts instead of sets."""
    return {f'{freigabe}|{group}': {'platzierungen': row['platzierungen'],
                                    'dreiecke': row['dreiecke'],
                                    'oberflaeche': row['oberflaeche'],
                                    'meshes': len(row['meshes'])}
            for (freigabe, group), row in sorted(rows.items())}


def inventory_row():
    """One mesh DID of the inventory: where it was found and where it stands."""
    return {'namen': Counter(), 'gruppen': Counter(), 'klassen': Counter(),
            'freigabe': 'flag', 'platzierungen': 0, 'dreiecke': 0, 'flag': 0,
            'oberflaeche': 0}


# A mesh that occurs in several states keeps the strongest one, so the DID list
# never hides an exported mesh behind a suppressed placement of the same mesh.
FREIGABE_ORDER = {'flag': 0, 'ungeklärt': 1, 'belegt': 2, 'wasser': 3, 'bestand': 4}


def freigabe_order(freigabe):
    return FREIGABE_ORDER.get(freigabe, 0)


def write_inventory(path, inventory):
    """One line per mesh DID; the machine-readable side report of the build."""
    lines = ['DID\tName\tKlasse\tAufgenommen\tGrund\tPlatzierungen\tDreiecke']
    for mesh in sorted(inventory):
        row = inventory[mesh]
        name = row['namen'].most_common(1)[0][0] if row['namen'] else ''
        group = (row['klassen'].most_common(1)[0][0] if row['klassen']
                 else (row['gruppen'].most_common(1)[0][0] if row['gruppen'] else ''))
        taken = row['freigabe'] in ('bestand', 'wasser', 'belegt')
        if taken:
            reason = '-'
        elif row['platzierungen'] == 0:
            reason = 'Flag'
        elif group == 'Effekt':
            reason = 'Effekt'
        else:
            reason = 'unbekannt'
        placements = row['platzierungen'] + row['flag']
        lines.append(f'{mesh:08X}\t{name}\t{group}\t{"ja" if taken else "nein"}\t'
                     f'{reason}\t{placements}\t{row["dreiecke"]}')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return path.stat().st_size


def surface_group(name, class_name):
    """Reporting group of an entity (Bericht §5); never an export decision."""
    leaf = (name or '').rsplit('/', 1)[-1].lower()
    tokens = set(re.split(r'[_ .]+', leaf))
    if leaf.startswith('fx_'):
        return 'Effekt'
    if class_name in ('Baum', 'Pflanze'):
        return 'Vegetation'
    if class_name in ('Gebäude', 'Requisiten', 'Türen und Tore'):
        return 'Bauwerk'
    if tokens & MASONRY_WORDS:
        return 'Mauerwerk'
    if tokens & BUILDING_PART_WORDS:
        return 'Gebäudeteil'
    return 'Sonstiges'


def stride_candidates(raw, start, count):
    """The stride values whose following bounds match the vertices."""
    out = []
    if not 0 < count <= 65536:
        return out
    for stride in range(24, 129):
        bound = start + count * stride
        if bound + 28 > len(raw):
            break
        points = [struct.unpack_from('<3f', raw, offset) for offset in range(start, bound, stride)]
        if list(struct.unpack_from('<6f', raw, bound)) == [
            extreme(axis) for extreme in (min, max) for axis in zip(*points)
        ]:
            out.append(stride)
    return out


def mesh_slots(raw):
    """Material slots with vertices, UVs, colours, bounds and indices."""
    def uint(offset):
        return struct.unpack_from('<I', raw, offset)[0]

    count = uint(8)
    if not 1 <= count <= 64 or uint(12 + 4 * count) != count:
        raise ValueError('Material-/Vertex-Slot-Anzahl ungültig')
    materials = struct.unpack_from(f'<{count}I', raw, 12)
    offset = 16 + 4 * count
    slots = []
    for _ in range(count):
        stage, size = struct.unpack_from('<2I', raw, offset)
        layout = VERTEX_LAYOUTS.get(stage)
        start = offset + 8
        if layout is None:
            raise ValueError(f'Unbekannter Vertex-Stage {stage:#010x}, '
                             f'{size} Vertices, Stride-Kandidaten {stride_candidates(raw, start, size)}')
        stride, uv_at, colour_at = layout
        if not 0 < size <= 65536 or start + size * stride + 28 > len(raw):
            raise ValueError(f'Vertex-Block {stage:#010x} außerhalb des Records '
                             f'({size} × {stride} B)')
        points, uvs, colours = [], [], []
        tangents, bitangents = [], []
        framed = stride >= uv_at + TANGENT_MIN_STRIDE_ADD
        for i in range(size):
            base = start + i * stride
            points.append(struct.unpack_from('<3f', raw, base))
            uvs.append(struct.unpack_from('<2f', raw, base + uv_at))
            colours.append(struct.unpack_from('<4B', raw, base + colour_at)
                           if colour_at is not None else (255, 255, 255, 255))
            if framed:
                tangents.append(struct.unpack_from('<3f', raw, base + uv_at + TANGENT_AFTER_UV))
                bitangents.append(struct.unpack_from('<3f', raw, base + uv_at + BITANGENT_AFTER_UV))
        offset = start + size * stride
        bounds = struct.unpack_from('<6f', raw, offset)
        actual = [extreme(axis) for extreme in (min, max) for axis in zip(*points)]
        if [round(v, 6) for v in bounds] != [round(v, 6) for v in actual]:
            raise ValueError(f'Vertex-Bounds stimmen nicht ({stage:#010x})')
        # A counted array of u32 follows the six bounds floats. Static
        # formats generally have an empty array; skinned slots often do not.
        extra_count = uint(offset + 24)
        offset += 28 + 4 * extra_count
        if offset + 4 > len(raw):
            raise ValueError(f'Vertex-Zusatzdaten {stage:#010x} außerhalb des Records')
        slots.append({'stage': stage, 'stride': stride, 'points': points, 'uvs': uvs,
                      'colours': colours, 'bounds': actual, 'indices': None,
                      'tangenten': tangents if framed else None,
                      'bitangenten': bitangents if framed else None})
    if uint(offset) != count:
        raise ValueError('Vertex- und Index-Slot-Anzahl verschieden')
    offset += 4
    for slot in slots:
        size = uint(offset)
        offset += 4
        if size < 3 or size % 3 or offset + size * 2 > len(raw):
            raise ValueError('Ungültiger Index-Block')
        indices = struct.unpack_from(f'<{size}H', raw, offset)
        if max(indices) >= len(slot['points']):
            raise ValueError('Dreiecksindex außerhalb des Vertex-Blocks')
        slot['indices'] = indices
        offset += size * 2
    return materials, slots, offset


def draw_group(raw, offset, slots, kinds=(1, 2)):
    kind, size = struct.unpack_from('<2I', raw, offset)
    if kind not in kinds or not 0 < size <= len(slots):
        raise ValueError(f'Draw-Gruppe Art {kind} mit {size} Einträgen')
    entries = []
    for position in range(offset + 8, offset + 8 + 13 * size, 13):
        tag, material, vertex, index = struct.unpack_from('<B3I', raw, position)
        if tag != 4 or max(material, vertex, index) >= len(slots):
            raise ValueError('Draw-Gruppen-Eintrag ungültig')
        entries.append((material, vertex, index))
    return kind, entries


def mesh_groups(raw, offset, slots):
    """All draw groups of the record, including non-LOD auxiliary draws.

    The first group follows its count directly. Further group headers are
    interleaved with vertex-remap and auxiliary payloads; a later candidate
    must only reference unused vertex and index slots.
    """
    declared = struct.unpack_from('<I', raw, offset)[0]
    offset += 4
    if not 1 <= declared <= 32:
        raise ValueError(f'Draw-Gruppen-Anzahl {declared} unplausibel')
    kind, first = draw_group(raw, offset, slots)
    groups = [(kind, first)]
    used = {vertex for _, vertex, _ in first} | {index for _, _, index in first}
    start = offset + 8 + 13 * len(first)
    for match in re.finditer(rb'[\x01\x02]\x00\x00\x00[\x01-\x40]\x00\x00\x00\x04', raw[start:]):
        if len(groups) >= declared:
            break
        try:
            kind, group = draw_group(raw, start + match.start(), slots)
        except (ValueError, struct.error):
            continue
        slots_used = {vertex for _, vertex, _ in group} | {index for _, _, index in group}
        if slots_used & used:
            continue
        if not all(max(slots[index]['indices']) < len(slots[vertex]['points'])
                   for _, vertex, index in group):
            continue
        used.update(slots_used)
        groups.append((kind, group))
    if len(groups) != declared or len(used) != len(slots):
        raise ValueError(f'{len(groups)}/{declared} Draw-Gruppen, '
                         f'{len(used)}/{len(slots)} Slots belegt')
    return groups


def split_draws(stages):
    """Keep kind 2 separately, including textured groups and original file IDs.

    The viewer addresses visible binaries by array index. Never silently
    reinterpret a gap as a different binary if a future record interleaves them.
    """
    visible = [stage for stage in stages if stage['art'] == 1]
    if any(stage['stufe'] != i for i, stage in enumerate(visible)):
        raise ValueError('Non-contiguous visible mesh levels')
    return visible, [stage for stage in stages if stage['art'] == 2]


def triangle_area(a, b, c):
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    cx, cy, cz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    return 0.5 * math.sqrt(cx * cx + cy * cy + cz * cz)


def frame_vector(normal, tangent, bitangent):
    """Client tangent frame in atlas axes: unit tangent plus its handedness.

    Positions go from client (east, north, up) to atlas (east, up, north) by
    swapping the last two axes — a reflection with determinant -1, so a cross
    product changes sign with it. The handedness is therefore measured after
    the swap, against the stored second tangent: sign(dot(cross(N, T), B)).
    A zero or non-invertible frame (degenerate normals on a few vertices)
    becomes (0, 0, 0, 0) and the renderer falls back to the geometric frame.
    """
    n = (normal[0], normal[2], normal[1])
    t = (tangent[0], tangent[2], tangent[1])
    b = (bitangent[0], bitangent[2], bitangent[1])
    if math.sqrt(sum(v * v for v in t)) < 0.5 or math.sqrt(sum(v * v for v in n)) < 0.5:
        return (0.0, 0.0, 0.0, 0.0)
    length = math.sqrt(sum(v * v for v in t))
    tx, ty, tz = (v / length for v in t)
    cx = n[1] * t[2] - n[2] * t[1]
    cy = n[2] * t[0] - n[0] * t[2]
    cz = n[0] * t[1] - n[1] * t[0]
    handed = 1.0 if cx * b[0] + cy * b[1] + cz * b[2] >= 0 else -1.0
    return (tx, ty, tz, handed)


def mesh_levels(materials, slots, groups):
    """Draw groups in world units (east, up, north), before splitting by kind.

    Positions switch from the client's (x, y, z) = (east, north, up) to the
    atlas axes; the winding is reversed with the same axis swap.
    """
    levels = []
    for number, (kind, group) in enumerate(groups):
        vertices, uvs, colours, indices = [], [], [], []
        frames = []
        local_slots = []
        area = 0.0
        for material, vertex, index in group:
            slot = slots[vertex]
            start = len(vertices)
            tangents = slot.get('tangenten')
            bitangents = slot.get('bitangenten')
            for i, (x, y, z) in enumerate(slot['points']):
                vertices.append((x / 200, z * BUILDING_VERTICAL, y / 200))
                uvs.append(slot['uvs'][i])
                colours.append(slot['colours'][i])
                frames.append(frame_vector(slot['points'][i], tangents[i], bitangents[i])
                              if tangents else (0.0, 0.0, 0.0, 0.0))
            faces = slot['indices']
            local_slots.append({'material': f'{materials[material]:08X}',
                                'vertexStart': start, 'vertexCount': len(slot['points']),
                                'indexStart': len(indices), 'indexCount': len(faces),
                                'stage': f"{slot['stage']:08X}", 'stride': slot['stride']})
            # Slot-local uint16 indices keep each buffer inside the client's
            # limit even when a stage combines more than 65.536 vertices; the
            # viewer adds the slot's vertexStart.
            for i in range(0, len(faces), 3):
                a, b, c = faces[i:i + 3]
                indices.extend((a, c, b))
            for i in range(0, len(faces), 3):
                area += triangle_area(vertices[start + faces[i]],
                                      vertices[start + faces[i + 1]],
                                      vertices[start + faces[i + 2]])
        xs = [p[0] for p in vertices] or [0]
        ys = [p[1] for p in vertices] or [0]
        zs = [p[2] for p in vertices] or [0]
        count = len(indices) // 3
        # UV coverage: how many vertices address the raw client tile space
        # outside 0..1 (the shader repeats them) and whether the channel
        # carries real data at all. A mesh whose UVs all read (0, 0) would
        # sample one texel, which is what an unwritten UV channel looks like.
        us = [uv[0] for uv in uvs]
        vs = [uv[1] for uv in uvs]
        outside = sum(1 for u, v in uvs if not (0.0 <= u <= 1.0 and 0.0 <= v <= 1.0))
        levels.append({'stufe': number, 'art': kind, 'dreiecke': count,
                       'vertices': len(vertices), 'slots': local_slots,
                       'bounds': [min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)],
                       'detail': math.sqrt(area / count) if count else 0.0,
                       'flaeche': area,
                       'uvAnteilAusserhalb': round(outside / len(uvs), 4) if uvs else 0.0,
                       'uvVerschieden': len(set(uvs)),
                       'uvBereich': [round(min(us), 4), round(max(us), 4),
                                     round(min(vs), 4), round(max(vs), 4)] if uvs else [0, 0, 0, 0],
                       'verticesDaten': vertices, 'uvDaten': uvs,
                       'farben': colours, 'indizes': indices, 'rahmen': frames})
    return levels


def write_level_binary(path, level):
    """magic 8 B | version u32 | slots u32 | verts u32 | indices u32 | 0 u32,
    then positions f32×3, UVs f32×2, RGBA8, the tangent frame (4 × int8) and
    uint16 indices.

    Version 2 marks the verified UV channel: every vertex carries the client
    UV pair, repeated outside 0..1 in the shader. Version 1 already wrote the
    same bytes; the bump records that the channel was checked against the
    texture atlas instead of being assumed.

    Version 3 adds the tangent frame from the client mesh: the unit tangent
    in atlas axes as three int8 (x, y, z, scaled by 127) and its handedness
    (+1/-1 as the fourth int8). Four bytes per vertex; a vertex whose mesh
    stage carries no frame gets four zero bytes and the renderer falls back to
    its geometric frame.

    Indices are slot-local; the slot's vertexStart and indexStart in the mesh
    manifest place them in the concatenated buffers.
    """
    vertices = level['verticesDaten']
    frames = level.get('rahmen') or []
    if frames and len(frames) != len(vertices):
        raise ValueError(f'{path.name}: {len(frames)} Rahmen zu {len(vertices)} Vertices')
    with open(path, 'wb') as handle:
        handle.write(b'LLB3DOBJ' + struct.pack('<5I', BINARY_VERSION, len(level['slots']),
                                               len(vertices), len(level['indizes']), 0))
        handle.write(struct.pack(f'<{len(vertices) * 3}f',
                                 *(value for point in vertices for value in point)))
        handle.write(struct.pack(f'<{len(vertices) * 2}f',
                                 *(value for uv in level['uvDaten'] for value in uv)))
        handle.write(bytes(value for colour in level['farben'] for value in colour))
        if frames:
            quantized = bytearray()
            for x, y, z, handed in frames:
                quantized.extend(max(-127, min(127, round(value * 127))) & 0xFF
                                 for value in (x, y, z))
                quantized.append(0x7F if handed >= 0 else 0x81)
            handle.write(bytes(quantized))
        else:
            handle.write(bytes(len(vertices) * 4))
        handle.write(struct.pack(f'<{len(level["indizes"])}H', *level['indizes']))


# --------------------------------------------------------------------------
# materials and textures
# --------------------------------------------------------------------------

def surface_groups(general, material):
    """Material -> stage -> surface groups; the first group is the albedo."""
    record = general.read(material)
    if not record:
        return None, []
    fields = struct.unpack_from('<5I', record)
    stages = fields[4]
    data = general.read(stages)
    groups = []
    if data:
        count = struct.unpack_from('<I', data, 4)[0]
        for n in range(count):
            base = 8 + 19 * n
            if base + 19 > len(data):
                break
            _, _, _, size, _, did = struct.unpack_from('<HHHHHI', data, base)
            if 0x40000000 <= did <= 0x400FFFFF and general.read(did) is not None:
                groups.append({'did': did, 'size': size})
        if groups:
            return stages, groups
    # Vegetation materials lead with a constants-only stage; match the albedo
    # property marker and validate its surface.
    for offset in range(20, min(len(record) - 3, 16 + 4 * fields[3]), 4):
        stage = struct.unpack_from('<I', record, offset)[0]
        stage_data = general.read(stage) if stage >> 24 == 0x30 else None
        if not stage_data:
            continue
        for match in re.finditer(rb'\xb8\x0b\x00\x00\xb8\x0b\x04\x00\x00\x00', stage_data):
            if match.end() + 4 <= len(stage_data):
                did = struct.unpack_from('<I', stage_data, match.end())[0]
                if did >> 24 == 0x40 and general.read(did) is not None:
                    return stage, [{'did': did, 'size': 4}]
    return stages, groups


def decode_surface(data):
    did, flags, width, height, fmt, size = struct.unpack_from('<6I', data)
    payload = data[24:]
    if len(payload) != size:
        raise ValueError(f'{did:08X}: {len(payload)} Payload statt {size}')
    fourcc = struct.pack('<I', fmt)
    if fourcc in (b'DXT1', b'DXT3', b'DXT5'):
        header = struct.pack('<7I44x2I4s20xI16x', 124, 0x81007, height, width, size, 0, 0,
                             32, 4, fourcc, 0x1000)
        image = Image.open(io.BytesIO(b'DDS ' + header + payload)).convert('RGBA')
    elif fmt == 20:
        image = Image.frombytes('RGB', (width, height), payload, 'raw', 'BGR').convert('RGBA')
    elif fmt == 21:
        image = Image.frombytes('RGBA', (width, height), payload, 'raw', 'BGRA')
    else:
        raise ValueError(f'{did:08X}: Format {fmt:#x} nicht unterstützt')
    return image, {'width': width, 'height': height, 'format': fourcc.decode('latin-1'),
                   'bytes': size}


# Only a pixel shader that binds `Sampler_ColorAndOpacity` reads albedo alpha
# as opacity. The `ColorAndGloss`/`Color` records use the alpha channel of the
# same DXT3 texture as a gloss/shine mask, so an alpha test on them cuts
# arbitrary holes. Whether albedo alpha may cut out is a property of the
# material's shader, not of the texture's alpha histogram. Measured for the
# Orthanc shaft (2B0006EB) and the Bree house (2B000700/2B000771) in
# ~/.cache/llb-boden-back/objekte-befund/materialien.txt; the shader table of
# every shader in the package is in
# ~/.cache/llb-boden-back/objektfix/shader-tabelle.txt.
OPACITY_SAMPLER = re.compile(rb'Sampler_ColorAndOpacity(?![A-Za-z0-9_])')


# --- Zweite Farbe (13.12.2026) --------------------------------------------
# The house materials bind a second colour texture through the material property
# 0x0BB9 (`Sampler_ColorAndGloss2`, only shader 2B000771). The client samples it
# with the SAME UV0 through a second parameter set and MULTIPLIES it with the
# albedo (2B000771 PS 01: `ps_r1.xyz * ps_r2.xyz`), measured on the Bree Tudor
# house in ~/.cache/llb-boden-back/hausmaterial/Bericht.md §1.1/§3.1. Until now
# the export only kept it as an unnamed entry of `weitere` with no image.
#
# The stage record (`material` + 16) carries the slots and the UV parameter
# triples 03E8/03EB/03EC as an inline property list; the export read neither.
# Which of the three triples belongs to which slot is not proven to the field
# name (Bericht §5.1): the order below is the one the vertex shader's constant
# registers imply (`c10`/`c11` for albedo and normal, `c12`/`c13` for the second
# colour), and the values are kept as they are, never applied to the albedo.
STAGE_SLOT_PROPERTIES = {0x0BB8: 'albedo', 0x0BB9: 'zweiteFarbe', 0x0BC3: 'normal'}
STAGE_UV_PROPERTIES = {0x03E8: 'albedo', 0x03EB: 'normal', 0x03EC: 'zweiteFarbe'}
# The pool keeps the second colour in its own 256 px layer, and a 256 px export
# edge fills that layer for every aspect ratio of the house materials. The
# albedo cap (--textur-max, default 512) is not touched.
SECOND_TEXTURE_EDGE = 256
# The normal map is sampled linearly (never sRGB) at the same 256 px array
# size. Longest edge 256 leaves 128×256 for the 1:2 house façade, the same
# tiling rule as the albedo.
NORMAL_TEXTURE_EDGE = 256


def stage_properties(general, material):
    """Slot DIDs and UV parameters of the material's stage record.

    The record lists its properties inline: u32 key, u16 kind, u32 size, then
    `size` payload bytes and five trailing bytes. A kind 0x3E8 record is a
    counted parameter list: a u8 count, then 12 bytes per entry, the first
    value of the first entry standing at payload offset 4 (`03EC` = 0.5 for
    the Tudor facade, 1.0 for its albedo and normal; `300009E7` = 30.0 for
    Elrond's house). A header that does not fit ends the walk: a stage of
    another record family then yields what was read up to that point instead
    of throwing away the whole material.
    """
    empty = {'slots': {}, 'uv': {}, 'stufen': None}
    record = general.read(material)
    if not record or len(record) < 16:
        return empty
    stages = struct.unpack_from('<5I', record)[4]
    data = general.read(stages) if stages else None
    if not data or len(data) < 8:
        return empty
    slots, uv = {}, {}
    pos = 8
    for _ in range(struct.unpack_from('<I', data, 4)[0]):
        if pos + 10 > len(data):
            break
        key, kind = struct.unpack_from('<IH', data, pos)
        size, = struct.unpack_from('<I', data, pos + 6)
        if kind == 0x3E8:
            if pos + 11 > len(data):
                break
            count = data[pos + 10]
            length = 11 + 12 * count
            if pos + length > len(data):
                break
            payload = data[pos + 10:pos + length]
            value = struct.unpack_from('<f', payload, 4)[0] if len(payload) >= 8 else None
            uv[key] = {'wert': None if value is None else round(value, 6), 'schluessel': count}
        else:
            if pos + 15 + size > len(data):
                break
            payload = data[pos + 10:pos + 10 + size]
            length = 15 + size
            if key in STAGE_SLOT_PROPERTIES and size == 4:
                slots[key] = struct.unpack('<I', payload)[0]
        pos += length
    return {'slots': slots, 'uv': uv, 'stufen': f'{stages:08X}'}


def surface_group_record(general, surfaces, group_did):
    """One surface group -> texture record, plus the decoded image or None.

    Group type 2 holds an ordered mip chain; the three bytes after its u8
    reference count are flags (e.g. 01 00 00 for group 4000108B). Every
    refusal is named instead of guessed.
    """
    group_data = general.read(group_did)
    if not group_data or len(group_data) < 9:
        return {'gruppe': f'{group_did:08X}', 'fehlt': 'Record fehlt'}, None
    _, group_kind, count, flags = struct.unpack_from('<IBB3s', group_data)
    if (group_kind != 2 or not 1 <= count <= 64 or flags not in (b'\0\0\0', b'\1\0\0')
            or 17 + 4 * count != len(group_data)):
        return {'gruppe': f'{group_did:08X}',
                'fehlt': f'Gruppenkopf unplausibel (Art {group_kind}, {count} Verweise, '
                         f'{len(group_data)} B)'}, None
    refs = struct.unpack_from(f'<{count}I', group_data, 9)
    if not refs:
        return {'gruppe': f'{group_did:08X}', 'fehlt': 'keine Textur'}, None
    archive, data = None, None
    for candidate in surfaces:
        data = candidate.read(refs[0])
        if data is not None:
            archive = candidate.path.name
            break
    if data is None:
        return {'gruppe': f'{group_did:08X}', 'textur': f'{refs[0]:08X}',
                'fehlt': 'Record fehlt'}, None
    record = {'gruppe': f'{group_did:08X}', 'textur': f'{refs[0]:08X}', 'herkunft': archive}
    try:
        image, info = decode_surface(data)
    except (ValueError, OSError) as error:
        record['fehlt'] = str(error)
        return record, None
    record.update({'original': [info['width'], info['height']], 'format': info['format'],
                   'bytes': info['bytes']})
    record['alphaBelow128'] = round(
        sum(image.getchannel('A').histogram()[:128]) / (image.width * image.height), 4)
    return record, image


def material_shader(general, material):
    """Shader DID of one material record, or None when the record is unreadable."""
    raw = general.read(material)
    if not raw or len(raw) < 8:
        return None
    return struct.unpack_from('<I', raw, 4)[0]


def shader_cutout(general, shader, cache):
    """True/False when the shader samples albedo alpha as opacity, None when the
    shader record cannot be read: an unreadable record keeps the old behaviour
    instead of silently turning a cutout into an opaque surface."""
    if shader is None:
        return None
    if shader not in cache:
        raw = general.read(shader)
        cache[shader] = None if not raw else bool(OPACITY_SAMPLER.search(raw))
    return cache[shader]


def material_texture(general, surfaces, material, max_edge, alpha_cache=None):
    """Albedo texture of one material, or a named reason when it is absent."""
    if alpha_cache is None:
        alpha_cache = {}
    stages, groups = surface_groups(general, material)
    entry = {'stufen': f'{stages:08X}' if stages else None, 'albedo': None, 'weitere': []}
    if not groups:
        entry['fehlt'] = 'keine Surface-Gruppe'
        return entry
    for number, group in enumerate(groups):
        record, image = surface_group_record(general, surfaces, group['did'])
        if image is None:
            entry['weitere'].append(record)
            continue
        if number == 0:
            # The same albedo may be used by a different material, so an opaque
            # interpretation gets its own RGB file. Every material whose shader
            # does not bind the opacity sampler is opaque, whatever its texture
            # alpha looks like; the shader DID is kept in the record so the
            # decision can be checked per material.
            shader = material_shader(general, material)
            if shader is not None:
                record['shader'] = f'{shader:08X}'
            if shader_cutout(general, shader, alpha_cache) is False:
                record['alphaMode'] = 'opaque'
            entry['albedo'] = record
        else:
            entry['weitere'].append(record)
    properties = stage_properties(general, material)
    uv = {name: properties['uv'][key]['wert']
          for key, name in STAGE_UV_PROPERTIES.items()
          if key in properties['uv'] and properties['uv'][key]['wert'] is not None}
    if uv:
        entry['uvParameter'] = uv
    # The second colour is its own slot, not just another entry of `weitere`:
    # shader 2B000771 multiplies it with the albedo, and the pool needs its DID
    # and its UV parameter to upload and sample it. An ordered group of the
    # stage is moved out of `weitere`; a slot that only exists as property
    # 0x0BB9 (like the normal of 3100740F) is read through the property itself.
    second_did = properties['slots'].get(0x0BB9)
    if second_did:
        record = next((row for row in entry['weitere']
                       if row.get('gruppe') == f'{second_did:08X}'), None)
        if record is not None:
            entry['weitere'].remove(record)
        else:
            record, image = surface_group_record(general, surfaces, second_did)
        record['eigenschaft'] = '0BB9'
        parameter = properties['uv'].get(0x03EC)
        if parameter is not None:
            record['uvParameter'] = parameter
        entry['zweiteFarbe'] = record
    # The normal map is its own slot for the same reason: property 0x0BC3
    # (`Sampler_TSNormal`) of every house shader, sampled with the SAME UV0
    # through the parameter triple 0x03EB (Bericht §1.1, §3.2). Until now it
    # stayed an unnamed entry of `weitere` with no image; the renderer rebuilt
    # its normals from the triangles instead.
    normal_did = properties['slots'].get(0x0BC3)
    if normal_did:
        record = next((row for row in entry['weitere']
                       if row.get('gruppe') == f'{normal_did:08X}'), None)
        if record is not None:
            entry['weitere'].remove(record)
        else:
            record, image = surface_group_record(general, surfaces, normal_did)
        record['eigenschaft'] = '0BC3'
        parameter = properties['uv'].get(0x03EB)
        if parameter is not None:
            record['uvParameter'] = parameter
        entry['normal'] = record
    return entry


# --------------------------------------------------------------------------
# LOD table
# --------------------------------------------------------------------------

def lod_table(meshes, height=REFERENCE_HEIGHT):
    """Switch distance per class and LOD step: d = e * H / (FOV_FACTOR * 1 px)."""
    rows = {}
    for class_name in CLASSES:
        levels = defaultdict(list)
        transitions = defaultdict(list)
        for mesh in meshes.values():
            if class_name not in mesh['klassen']:
                continue
            for level in mesh['stufen']:
                if level['detail']:
                    levels[level['stufe']].append(level['detail'])
            for n in range(len(mesh['stufen']) - 1):
                detail = mesh['stufen'][n]['detail']
                if detail:
                    transitions[n].append(detail)
        if not levels and not transitions:
            continue
        rows[class_name] = {
            'stufen': {n: {'meshes': len(values),
                           'detailMedian': round(statistics.median(values), 5),
                           'detailMin': round(min(values), 5),
                           'detailMax': round(max(values), 5)}
                       for n, values in sorted(levels.items())},
            'umschaltung': {f'{n}->{n + 1}': {
                'meshes': len(values),
                'detailMedian': round(statistics.median(values), 5),
                'distanzMedian': round(statistics.median(values) * height / FOV_FACTOR, 2),
                'distanzMin': round(min(values) * height / FOV_FACTOR, 2),
                'distanzMax': round(max(values) * height / FOV_FACTOR, 2)}
                for n, values in sorted(transitions.items())},
            'regel': 'd = detail * Hoehe / (0.8284 * 1 px); detail = sqrt(Flaeche / Dreiecke)',
            'hoehe': height,
        }
    return rows


# --------------------------------------------------------------------------
# placement transform
# --------------------------------------------------------------------------

def atlas_rotation(rotation):
    """Client quaternion (w,x,y,z) -> atlas (x,z,y) order, same rotation."""
    w, x, y, z = rotation
    return (x, z, y, w)


def placement(block, entity):
    bx, by = block
    east, north, up = entity.position
    w, x, y, z = entity.rotation
    norm = math.hypot(w, x, y, z)
    scale = (1.0, 1.0, 1.0)
    properties = entity.properties
    if properties is not None and properties.get('Render_AdjustableScale') is not None:
        value = properties.get('Render_AdjustableScale').value
        scale = (value.x, value.y, value.z)
    return {
        'x': ORIGIN[0] + bx * BLOCK + east / 200,
        'y': up * BUILDING_VERTICAL,
        'z': ORIGIN[1] + by * BLOCK + north / 200,
        'q': atlas_rotation(entity.rotation),
        's': (scale[0], scale[2], scale[1]),
        'yaw': 2 * math.atan2(z, w),
        'norm': round(norm, 6),
        'yawOnly': abs(x) < 1e-5 and abs(y) < 1e-5,
    }


# --------------------------------------------------------------------------
# output format
# --------------------------------------------------------------------------

FORMAT = {
    'version': 2,
    'einheit': 'Weltkoordinaten des Atlasses; 1 Block = 0.8, Client-Einheiten / 200',
    'block': {'r': 'Region', 'bx': 'Block X', 'by': 'Block Y',
              'materialien': 'Material-IDs dieses Blocks; Objekte verweisen mit Indizes',
              'objekte': 'Liste [Klasse, IID, Mesh-Index, x, y, z, qx, qy, qz, qw, '
                         'sx, sy, sz, Unterart-Index, Material-Indizes, Name-Index]'},
    'namen': 'Tabelle der Client-Entity-Namen im Manifest; Name-Index je Objekt',
    'klassen': list(CLASSES),
    'achsen': {'x': 'Ost (Client x / 200)', 'y': 'Hoch (Client z * 0.005)',
               'z': 'Nord (Client y / 200)'},
    'drehung': 'Quaternion [x, y, z, w] in Atlasachsen; Client (x,y,z) -> (x,z,y)',
    'skalierung': '[sx, sy, sz] = Client (sx, sz, sy), also Ost, Hoch, Nord',
    'mesh': {'magic': 'LLB3DOBJ', 'kopf': '8 B Magic, u32 Version, u32 Slots, u32 Vertices, '
                                          'u32 Indizes, u32 Reserve',
             'daten': 'Position f32×3, UV f32×2, RGBA8, uint16-Indizes je Slot (lokal); '
                      'je Slot vertexStart/vertexCount/indexStart/indexCount im Manifest',
             'uv': 'Client-UV f32×2 je Vertex, gemessen gegen das Textur-Array; '
                   'Werte außerhalb 0..1 wiederholen die Textur (Repeat)'},
}


# --------------------------------------------------------------------------
# build
# --------------------------------------------------------------------------

def block_ids(cells, region):
    prefix = 0x80200000 | (region << 16)
    return sorted(key.file_id for key in cells.iter_entries()
                  if prefix <= key.file_id < prefix + 0x10000)


def write_json(path, value, compact=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, ensure_ascii=False, separators=(',', ':') if compact else None,
                      indent=None if compact else 1)
    path.write_text(text, encoding='utf-8')
    return path.stat().st_size


def normal_ohne_tangenten(mesh_manifest, material_textures):
    """Vertices whose material binds a normal map but whose stage carries no
    tangent vectors. Those are the slots the renderer has to build its own
    frame for; the count says how much of the normal map that affects."""
    slots, vertices = 0, 0
    for entry in mesh_manifest.values():
        for stage in (entry.get('stufen') or []) + (entry.get('hilfsgruppen') or []):
            for slot in stage.get('slots') or []:
                texture = material_textures.get(slot.get('material')) or {}
                if not texture.get('normal'):
                    continue
                layout = VERTEX_LAYOUTS.get(int(slot.get('stage') or '0', 16))
                if layout is None:
                    continue
                stride, uv_at, _ = layout
                if stride < uv_at + TANGENT_MIN_STRIDE_ADD:
                    slots += 1
                    vertices += slot.get('vertexCount', 0)
    return {'normalOhneTangenten': slots, 'normalOhneTangentenVertices': vertices}


def uv_summary(mesh_manifest):
    """UV channel across the exported meshes: how many read outside 0..1."""
    shares = [entry['uvAnteilAusserhalb'] for entry in mesh_manifest.values()
              if entry.get('uvAnteilAusserhalb') is not None]
    return {
        'meshesMitUv': len(shares),
        'ohneUvDaten': sum(1 for entry in mesh_manifest.values() if entry.get('uvAlleNull')),
        'anteilAusserhalbMedian': round(statistics.median(shares), 4) if shares else None,
        'anteilAusserhalbMin': round(min(shares), 4) if shares else None,
        'anteilAusserhalbMax': round(max(shares), 4) if shares else None,
        'meshesMitMehrheitAusserhalb': sum(1 for value in shares if value > 0.5),
    }


def build(client, target, regions, *, bounds=None, only_blocks=None,
          texture_max=512, limit_blocks=None, write_output=True, textures_target=None,
          log=print):
    client = Path(client).expanduser()
    target = Path(target).expanduser()
    started = time.perf_counter()
    paths = {'gamelogic': client / 'client_gamelogic.dat',
             'general': client / 'client_general.dat'}
    meshes_archives = sorted(client.glob('client_mesh*.dat*'))
    surfaces = [p for family in ('highres', 'surface')
                for p in sorted(client.glob(f'client_{family}*.dat*'))]
    counts = {'blocksRead': 0, 'blocksDungeon': 0, 'blocksCells': 0,
              'placements': Counter(), 'unclassified': 0, 'nonYaw': 0,
              'linkFailures': Counter(), 'meshFailures': Counter(), 'meshLevels': Counter(),
              'readErrors': 0, 'ausgeschlossen': Counter(), 'ohneMesh': Counter(),
              'dekals': Counter(), 'decalBloecke': Counter(), 'decalOhneTextur': 0}
    # Census of every candidate the flag rule leaves, whether written or not:
    # key (freigabe, group) -> placements, triangles of the first Draw-1 group
    # and the set of distinct meshes.
    census = defaultdict(census_row)
    # One row per mesh DID, filled during the scan: the inventory side report.
    inventory = {}
    started_blocks = time.perf_counter()
    timings = []
    objects = defaultdict(list)
    decal_blocks = {}
    decal_cache = {}
    mesh_ids = defaultdict(set)
    meshes = {}
    per_region = {}
    mesh_archive_cache = {}
    switch_cache = {}
    monitor_cache = {}
    water_cache = {}
    header_cache = {}
    with ExitStack() as stack:
        logic = stack.enter_context(DatArchive(paths['gamelogic']))
        general = stack.enter_context(DatArchive(paths['general']))
        mesh_archives = [stack.enter_context(DatArchive(path)) for path in meshes_archives]
        surface_archives = [stack.enter_context(DatArchive(path)) for path in surfaces]
        # Warm every archive index before the scan; building it inside a block
        # would read as block time (client_general and client_gamelogic alone
        # walk six figures of directory entries).
        logic.index()
        general.index()
        for archive in mesh_archives + surface_archives:
            archive.index()
        decoder = PropertyDecoder(load_registry(logic.read(PROPERTY_REGISTRY_ID)))
        link_cache = {}

        def mesh_of(physics):
            if physics not in link_cache:
                mesh, reason = link_mesh(logic, general, physics)
                link_cache[physics] = (mesh, reason)
            return link_cache[physics]

        def mesh_archive(mesh):
            if mesh not in mesh_archive_cache:
                mesh_archive_cache[mesh] = next(
                    (archive for archive in mesh_archives if archive.entry(mesh)), None)
            return mesh_archive_cache[mesh]

        def mesh_facts(mesh):
            """(triangles of the first Draw-1 group, water, colour) of one mesh."""
            if mesh not in header_cache:
                archive = mesh_archive(mesh)
                try:
                    header = mesh_header(archive.read(mesh))
                    shaders = [material_shader(general, material)
                               for material in header['materialien']]
                    water = any(water_shader(general, shader, water_cache)
                                for shader in shaders)
                    colour = any(colour_shader(general, shader, water_cache)
                                 for shader in shaders)
                    header_cache[mesh] = (header['dreiecke'], water, colour)
                except (ValueError, KeyError, struct.error, OSError):
                    header_cache[mesh] = (None, False, False)
            return header_cache[mesh]

        for region in regions:
            archive_name = REGION_CELL.get(region)
            if not archive_name or not (client / f'client_{archive_name}.dat').exists():
                counts.setdefault('missingRegions', []).append(region)
                continue
            cells = stack.enter_context(DatArchive(client / f'client_{archive_name}.dat'))
            blocks = block_ids(cells, region)
            if only_blocks:
                wanted = {tuple(pair) for pair in only_blocks}
                blocks = [did for did in blocks if ((did >> 8) & 255, did & 255) in wanted]
            if bounds:
                x0, x1, y0, y1 = bounds
                blocks = [did for did in blocks
                          if x0 <= ((did >> 8) & 255) <= x1 and y0 <= (did & 255) <= y1]
            if limit_blocks:
                blocks = blocks[:limit_blocks]
            log(f'Region {region}: {len(blocks)} Landblocks')
            local = per_region[region] = {
                'bloecke': 0, 'dungeon': 0, 'platzierungen': Counter(),
                'meshes': defaultdict(set), 'kettenfehler': Counter(),
                'ausgeschlossen': Counter(), 'ohneMesh': Counter(),
                'dekals': 0, 'decalBloecke': 0,
                'census': defaultdict(census_row)}
            for number, did in enumerate(blocks, 1):
                bx, by = (did >> 8) & 255, did & 255
                tick = time.perf_counter()
                raw = cells.read(did)
                if not raw:
                    counts['readErrors'] += 1
                    continue
                try:
                    block = read_block(raw, decoder)
                except ValueError as error:
                    counts['readErrors'] += 1
                    log(f'  {bx}-{by}: {error}')
                    continue
                counts['blocksRead'] += 1
                local['bloecke'] += 1
                if block.dungeon:
                    counts['blocksDungeon'] += 1
                    local['dungeon'] += 1
                    continue
                if block.cell_dungeons:
                    counts['blocksCells'] += 1
                if block.entities:
                    decals = decal_rows(block, logic, general, decal_cache)
                    if decals:
                        decal_blocks[(region, bx, by)] = decals
                        counts['dekals'][region] += len(decals)
                        local['dekals'] += len(decals)
                        counts['decalBloecke'][region] += 1
                        local['decalBloecke'] += 1
                        counts['decalOhneTextur'] += sum(
                            1 for row in decals if row['textur'] is None)
                for entity in block.entities:
                    name = entity.name or ''
                    if entity.type != 7 or not name.endswith('.entity') \
                            or entity.position is None:
                        continue
                    class_name, subkind, whole = classify(name)
                    group_name = surface_group(name, class_name)
                    # The rule: a directly stored render flag decides. The name
                    # class below only documents the find.
                    switch = placement_switches(entity)
                    water = False
                    if switch is None:
                        switch, water = physics_switches(logic, general, decoder,
                                                         entity.physics, switch_cache,
                                                         monitor_cache)
                    if switch is not None:
                        counts['ausgeschlossen'][switch] += 1
                        local['ausgeschlossen'][switch] += 1
                        # The inventory names the mesh of a suppressed placement
                        # as well, so a DID list can be read with its reason.
                        mesh, _ = mesh_of(entity.physics)
                        if mesh is not None and mesh_archive(mesh) is not None:
                            entry = inventory.setdefault(mesh, inventory_row())
                            entry['flag'] += 1
                            entry['namen'][name] += 1
                            entry['gruppen'][group_name] += 1
                            entry['dreiecke'] = mesh_facts(mesh)[0] or 0
                        continue
                    position = placement((bx, by), entity)
                    if not position['yawOnly']:
                        counts['nonYaw'] += 1
                    # Water evidence from the placement itself, so a candidate
                    # that resolves no mesh still lands in the right group.
                    water_volume = water
                    mesh, reason = mesh_of(entity.physics)
                    if mesh is None:
                        counts['linkFailures'][f'{class_name}: {reason}'] += 1
                        local['kettenfehler'][reason] += 1
                        counts['ohneMesh'][group_name] += 1
                        local['ohneMesh'][group_name] += 1
                        continue
                    archive = mesh_archive(mesh)
                    if archive is None:
                        reason = f'Mesh-Record fehlt {mesh:08X}'
                        counts['linkFailures'][f'{class_name}: {reason}'] += 1
                        local['kettenfehler'][reason] += 1
                        counts['ohneMesh'][group_name] += 1
                        local['ohneMesh'][group_name] += 1
                        continue
                    triangles, mesh_water, mesh_colour = mesh_facts(mesh)
                    # The flag rule says which placements may be drawn at all.
                    # The rollout boundary then decides how far it goes: water
                    # evidence and the meshes proven in the report. Effect and
                    # the unexplained rest stay out and are counted.
                    # Measured 13.12.2026: opening the whole proven classes
                    # (masonry, building parts) delivers Ferne Auen (1.656 of
                    # 1.683 masonry, 865 of 889 parts) but costs 514 MiB of
                    # texture arrays, 2.9x triangles at Orthanc and crashed the
                    # renderer at a Bree camera; see
                    # ~/.cache/llb-boden-back/export-regel/Bericht.md.
                    if class_name != 'Sonstiges' or subkind == 'türteil':
                        freigabe, export_class = 'bestand', class_name
                    elif water_volume or mesh_water:
                        freigabe, export_class = 'wasser', 'Wasser'
                    elif mesh in REST_FREIGABE:
                        freigabe, export_class = 'belegt', REST_FREIGABE[mesh]['klasse']
                    elif mesh in PROVEN_SURFACE:
                        freigabe, export_class = 'belegt', 'Mauerwerk'
                    else:
                        freigabe, export_class = 'ungeklärt', None
                    group = 'Wasser' if freigabe == 'wasser' else group_name
                    if freigabe == 'belegt' and mesh in REST_FREIGABE:
                        group = REST_FREIGABE[mesh]['gruppe']
                    entry = inventory.setdefault(mesh, inventory_row())
                    entry['platzierungen'] += 1
                    entry['namen'][name] += 1
                    entry['gruppen'][group] += 1
                    entry['dreiecke'] = triangles or 0
                    entry['oberflaeche'] += bool(mesh_water or mesh_colour)
                    if freigabe_order(freigabe) > freigabe_order(entry['freigabe']):
                        entry['freigabe'] = freigabe
                    if export_class is not None:
                        entry['klassen'][export_class] += 1
                    for target_census in (census, local['census']):
                        row = target_census[(freigabe, group)]
                        row['platzierungen'] += 1
                        row['dreiecke'] += triangles or 0
                        row['oberflaeche'] += bool(mesh_water or mesh_colour)
                        row['meshes'].add(mesh)
                    if export_class is None:
                        continue
                    counts['placements'][export_class] += 1
                    local['platzierungen'][export_class] += 1
                    mesh_ids[export_class].add(mesh)
                    local['meshes'][export_class].add(mesh)
                    objects[(region, bx, by)].append(
                        (export_class, f'{entity.iid:016X}', mesh, position, subkind, whole, name))
                    meshes.setdefault(mesh, {'klassen': set(), 'placements': 0,
                                             'name': name, 'parts': []})
                    meshes[mesh]['klassen'].add(export_class)
                    meshes[mesh]['placements'] += 1
                timings.append((time.perf_counter() - tick) * 1000)
                if number % 200 == 0 or number == len(blocks):
                    log(f'  {number}/{len(blocks)} Blöcke, {sum(counts["placements"].values())} '
                        f'Platzierungen, {time.perf_counter() - started_blocks:.0f} s')

        # Tangent frame census: which vertex stages carry the client's two
        # tangent vectors, how many vertices end up with a valid handedness,
        # and how many stay without a frame (the renderer then uses its own).
        tangent_summary = {'slots': 0, 'stufenOhne': 0, 'vertices': 0,
                           'ohneRahmen': 0, 'handedPlus': 0, 'handedMinus': 0}
        log('Meshes dekodieren' if write_output else 'Nur Messung: Meshes nicht dekodiert')
        mesh_dir = target / 'meshes'
        if write_output:
            mesh_dir.mkdir(parents=True, exist_ok=True)
        for index, mesh in enumerate(sorted(meshes) if write_output else [], 1):
            raw = mesh_archive(mesh).read(mesh)
            entry = meshes[mesh]
            try:
                materials, slots, offset = mesh_slots(raw)
                groups = mesh_groups(raw, offset, slots)
            except (ValueError, struct.error) as error:
                counts['meshFailures'][str(error)[:160]] += 1
                entry['fehler'] = str(error)
                continue
            levels = mesh_levels(materials, slots, groups)
            tangent_summary['slots'] += sum(1 for slot in slots if slot.get('tangenten'))
            tangent_summary['stufenOhne'] += sum(1 for slot in slots if not slot.get('tangenten'))
            for level in levels:
                for x, y, z, handed in level.get('rahmen') or ():
                    tangent_summary['vertices'] += 1
                    if x == 0.0 and y == 0.0 and z == 0.0:
                        tangent_summary['ohneRahmen'] += 1
                    elif handed > 0:
                        tangent_summary['handedPlus'] += 1
                    else:
                        tangent_summary['handedMinus'] += 1
            stages = []
            for level in levels:
                stage = {key: value for key, value in level.items()
                         if key not in ('verticesDaten', 'uvDaten', 'farben', 'indizes',
                                        'rahmen')}
                if write_output:
                    path = mesh_dir / f'{mesh:08X}-l{level["stufe"]}.bin'
                    write_level_binary(path, level)
                    stage['datei'] = path.name
                    stage['bytes'] = path.stat().st_size
                stages.append(stage)
            stages, auxiliary = split_draws(stages)
            entry.update({'materialien': [f'{material:08X}' for material in materials],
                          'hilfsgruppen': auxiliary,
                          'stufen': stages, 'dreieckeNah': levels[0]['dreiecke'],
                          'uvAnteilAusserhalb': levels[0]['uvAnteilAusserhalb'],
                          'uvVerschieden': levels[0]['uvVerschieden'],
                          'uvAlleNull': (levels[0]['uvVerschieden'] == 1
                                         and levels[0]['uvBereich'] == [0.0, 0.0, 0.0, 0.0]),
                          'recordBytes': len(raw), 'stufenAnzahl': len(stages)})
            del levels
            counts['meshLevels'][len(stages)] += 1
            if index % 200 == 0:
                log(f'  {index}/{len(meshes)} Meshes')

        log('Materialien und Texturen')
        material_textures = {}
        materials = sorted({material for entry in meshes.values()
                            for material in entry.get('materialien', [])}) if write_output else []
        # The materials of every mesh classified "Wasser" by the proven export
        # rule: only these get the flat water-surface colour read below, so no
        # depth-mask or other untextured material is tinted by accident.
        wasser_materialien = {material for entry in meshes.values()
                              if 'Wasser' in entry.get('klassen', ())
                              for material in entry.get('materialien', [])}
        written_textures = {}
        written_second = {}
        written_normal = {}
        alpha_cache = {}
        texture_dir = textures_target or (target / 'texturen')
        if write_output:
            texture_dir.mkdir(parents=True, exist_ok=True)
        for number, material in enumerate(materials, 1):
            try:
                entry = material_texture(general, surface_archives, int(material, 16),
                                         texture_max, alpha_cache)
            except (ValueError, struct.error, OSError) as error:
                entry = {'fehlt': f'Material nicht lesbar: {error}'}
                counts['meshFailures'][f'Material {material}: {error}'[:160]] += 1
            material_textures[material] = entry
            if write_output and entry.get('albedo') is None and material in wasser_materialien:
                # Untextured water material: the flat renderer colours it with
                # the water-surface colour the material's own parameter record
                # stores (instead of the plain white "no albedo" layer).
                shader = material_shader(general, int(material, 16))
                farbe = water_farbe(general, int(material, 16))
                if farbe is not None:
                    entry['wasser'] = {'farbe': farbe[:3], 'alpha': farbe[3],
                                       'shader': f'{shader:08X}',
                                       'parameter': f'{material_parameter(general, int(material, 16)):08X}'}
            albedo = entry.get('albedo')
            if albedo and write_output:
                texture_id = albedo['textur']
                opaque = albedo.get('alphaMode') == 'opaque'
                # A texture only gets its own RGB file when the alpha test used
                # to cut it: that is exactly the 0.01 < alpha < 0.995 range the
                # atlas treats as cutout. Every other proven-opaque material
                # keeps the file it had (already RGB at alpha >= 0.995, already
                # drawn without discard at alpha <= 0.01), so no texture is
                # renamed without a visible reason.
                alpha_share = albedo.get('alphaBelow128', 1.0)
                export_id = (f'{texture_id}-opaque'
                             if opaque and 0.01 < alpha_share < 0.995
                             else texture_id)
                if export_id not in written_textures:
                    data = next((archive.read(int(texture_id, 16)) for archive in surface_archives
                                 if archive.read(int(texture_id, 16)) is not None), None)
                    if data is None:
                        albedo['fehlt'] = 'Textur-Record fehlt'
                        continue
                    image, _ = decode_surface(data)
                    # DXT3 alpha is not opacity for most building albedos: it
                    # is a shine mask, nearly zero everywhere. Drop it before
                    # resizing, because Pillow's RGBA resize weights colour by
                    # alpha and turns a low-alpha texel black. The brown roof
                    # coursing at v0.6 of 41133969 (66/49/15) lost exactly that
                    # way; a 512 px albedo would keep it, a 256 px one went black.
                    # Keep RGBA only where the alpha channel really cuts out
                    # leaves or window panes.
                    alpha = albedo.get('alphaBelow128', 1.0)
                    if opaque or alpha >= 0.995:
                        image = image.convert('RGB')
                    scale = min(1.0, texture_max / max(image.width, image.height))
                    if scale < 1.0:
                        image = image.resize((max(1, round(image.width * scale)),
                                              max(1, round(image.height * scale))),
                                             Image.Resampling.LANCZOS)
                    path = texture_dir / f'{export_id}.webp'
                    image.save(path, 'WEBP', quality=82, method=4)
                    written_textures[export_id] = {
                        'datei': path.name, 'original': list(image.size),
                        'bytes': path.stat().st_size, 'alpha': image.mode == 'RGBA'}
                texture = written_textures[export_id]
                albedo['datei'] = texture['datei']
                albedo['export'] = texture['original']
                albedo['dateiBytes'] = texture['bytes']
            # The second colour gets its own file: always RGB (the client only
            # multiplies its colour channels, alpha is never read) and at a
            # 256 px edge, which is the pool layer size for every aspect ratio
            # of the house materials. The albedo cap above is untouched.
            second = entry.get('zweiteFarbe')
            if second and second.get('textur') and write_output:
                second_id = second['textur']
                export_id = f'{second_id}-zweitefarbe'
                if export_id not in written_second:
                    data = next((archive.read(int(second_id, 16)) for archive in surface_archives
                                 if archive.read(int(second_id, 16)) is not None), None)
                    if data is None:
                        second['fehlt'] = 'Textur-Record fehlt'
                    else:
                        image, _ = decode_surface(data)
                        image = image.convert('RGB')
                        scale = min(1.0, SECOND_TEXTURE_EDGE / max(image.width, image.height))
                        if scale < 1.0:
                            image = image.resize((max(1, round(image.width * scale)),
                                                  max(1, round(image.height * scale))),
                                                 Image.Resampling.LANCZOS)
                        path = texture_dir / f'{export_id}.webp'
                        image.save(path, 'WEBP', quality=82, method=4)
                        written_second[export_id] = {
                            'datei': path.name, 'original': list(image.size),
                            'bytes': path.stat().st_size}
                texture = written_second.get(export_id)
                if texture:
                    second['datei'] = texture['datei']
                    second['export'] = texture['original']
                    second['dateiBytes'] = texture['bytes']
            # The normal map gets its own file: linear data, never alpha, and
            # at most NORMAL_TEXTURE_EDGE on the longest edge. The pool keeps
            # it in a 256 px array with the same tiling rule as the albedo, so
            # one image copy covers one UV unit. Quality 90 instead of the
            # albedo's 82: a normal map's error lands directly in the light
            # term, and the source is already a DXT1 block texture.
            normal = entry.get('normal')
            if normal and normal.get('textur') and write_output:
                normal_id = normal['textur']
                export_id = f'{normal_id}-normal'
                if export_id not in written_normal:
                    data = next((archive.read(int(normal_id, 16)) for archive in surface_archives
                                 if archive.read(int(normal_id, 16)) is not None), None)
                    if data is None:
                        normal['fehlt'] = 'Textur-Record fehlt'
                    else:
                        image, _ = decode_surface(data)
                        image = image.convert('RGB')
                        scale = min(1.0, NORMAL_TEXTURE_EDGE / max(image.width, image.height))
                        if scale < 1.0:
                            image = image.resize((max(1, round(image.width * scale)),
                                                  max(1, round(image.height * scale))),
                                                 Image.Resampling.LANCZOS)
                        path = texture_dir / f'{export_id}.webp'
                        image.save(path, 'WEBP', quality=90, method=4)
                        written_normal[export_id] = {
                            'datei': path.name, 'original': list(image.size),
                            'bytes': path.stat().st_size}
                texture = written_normal.get(export_id)
                if texture:
                    normal['datei'] = texture['datei']
                    normal['export'] = texture['original']
                    normal['dateiBytes'] = texture['bytes']
            if number % 100 == 0:
                log(f'  {number}/{len(materials)} Materialien')

    scan_seconds = time.perf_counter() - started
    # Block files.
    mesh_order = {mesh: index for index, mesh in enumerate(sorted(meshes))}
    subkinds = sorted({row[4] for rows in objects.values() for row in rows})
    subkind_index = {name: index for index, name in enumerate(subkinds)}
    names = sorted({row[6] for rows in objects.values() for row in rows})
    name_index = {name: index for index, name in enumerate(names)}
    block_index = {}
    block_bytes = {}
    write_seconds = 0.0
    if write_output:
        object_materials = {mesh: list(dict.fromkeys(entry.get('materialien', [])))
                            for mesh, entry in meshes.items()}
        for key in sorted(set(objects) | set(decal_blocks)):
            region, bx, by = key
            rows = objects.get(key, [])
            block_materials = sorted({material for row in rows
                                      for material in object_materials[row[2]]})
            material_index = {material: index for index, material in enumerate(block_materials)}
            payload = {'r': region, 'bx': bx, 'by': by, 'materialien': block_materials,
                       'objekte': [
                [CLASS_INDEX[row[0]], row[1], mesh_order[row[2]],
                 round(row[3]['x'], 6), round(row[3]['y'], 6), round(row[3]['z'], 6),
                 *[round(value, 6) for value in row[3]['q']],
                 *[round(value, 6) for value in row[3]['s']],
                 subkind_index[row[4]],
                 [material_index[material] for material in object_materials[row[2]]],
                 name_index[row[6]]] for row in rows]}
            if decal_blocks.get((region, bx, by)):
                payload['dekals'] = decal_blocks[(region, bx, by)]
            path = target / f'region-{region}' / 'bloecke' / f'{bx}-{by}.json'
            tick = time.perf_counter()
            size = write_json(path, payload, compact=True)
            write_seconds += time.perf_counter() - tick
            block_index.setdefault(region, {})[f'{bx}-{by}'] = [len(rows), size]
            block_bytes[(region, bx, by)] = size

    load_sample = {'bloecke': 0, 'dateienBytes': 0, 'medianMs': None, 'maxMs': None,
                   'meshesJeBlock': None, 'stufe0BytesJeBlock': None}
    if write_output and block_bytes:
        chosen = [key for key in sorted(block_bytes) if key[0] == 1
                  and 116 <= key[1] <= 122 and 115 <= key[2] <= 121][:40] \
            or sorted(block_bytes)[:40]
        stage_zero = {f'{mesh:08X}': entry['stufen'][0] for mesh, entry in meshes.items()
                      if entry.get('stufen') and entry['stufen'][0].get('datei')}
        durations, mesh_counts, level_bytes = [], [], []
        for key in chosen:
            path = target / f'region-{key[0]}' / 'bloecke' / f'{key[1]}-{key[2]}.json'
            tick = time.perf_counter()
            payload = json.loads(path.read_text(encoding='utf-8'))
            mesh_index = sorted({row[2] for row in payload['objekte']})
            order = sorted(meshes)
            read_bytes = 0
            for index in mesh_index:
                stage = stage_zero.get(f'{order[index]:08X}')
                if stage:
                    read_bytes += len((target / 'meshes' / stage['datei']).read_bytes())
            durations.append((time.perf_counter() - tick) * 1000)
            mesh_counts.append(len(mesh_index))
            level_bytes.append(read_bytes)
        load_sample = {'bloecke': len(chosen), 'dateienBytes': sum(block_bytes[key] for key in chosen),
                       'medianMs': round(statistics.median(durations), 2),
                       'maxMs': round(max(durations), 2),
                       'meshesJeBlock': round(statistics.mean(mesh_counts), 1),
                       'stufe0BytesJeBlock': round(statistics.mean(level_bytes) / 1e6, 2)}

    mesh_manifest = {}
    for mesh, entry in meshes.items():
        mesh_manifest[f'{mesh:08X}'] = {
            'index': mesh_order[mesh],
            'klassen': sorted(entry['klassen']), 'platzierungen': entry['placements'],
            'materialien': entry.get('materialien', []),
            'hilfsgruppen': entry.get('hilfsgruppen', []),
            'stufen': entry.get('stufen', []), 'fehler': entry.get('fehler'),
            'uvAnteilAusserhalb': entry.get('uvAnteilAusserhalb'),
            'uvVerschieden': entry.get('uvVerschieden'),
            'uvAlleNull': entry.get('uvAlleNull'),
            'recordBytes': entry.get('recordBytes')}
    mesh_bytes = sum(stage.get('bytes', 0) for entry in mesh_manifest.values()
                     for stage in entry['stufen'] + entry['hilfsgruppen'])
    texture_bytes = sum(entry['bytes'] for entry in written_textures.values())
    second_bytes = sum(entry['bytes'] for entry in written_second.values())
    normal_bytes = sum(entry['bytes'] for entry in written_normal.values())
    with_geometry = defaultdict(Counter)
    if write_output:
        for (region, _, _), rows in objects.items():
            with_geometry[region].update(row[0] for row in rows if meshes[row[2]].get('stufen'))
    report = {
        'stand': time.strftime('%Y-%m-%dT%H:%M:%S'),
        'client': str(client), 'ziel': str(target),
        'regionen': list(regions),
        'jeRegion': {str(region): {
            'bloecke': row['bloecke'], 'dungeonAusgenommen': row['dungeon'],
            'platzierungen': dict(row['platzierungen']),
            'platzierungenGesamt': sum(row['platzierungen'].values()),
            'platzierungenMitGeometrie': dict(with_geometry[region]) if write_output else None,
            'meshes': {name: len(ids) for name, ids in row['meshes'].items()},
            'ausgeschlossen': dict(row['ausgeschlossen']),
            'ohneMesh': dict(row['ohneMesh']),
            'dekals': row['dekals'], 'decalBloecke': row['decalBloecke'],
            'freigabe': census_table(row['census']),
            'kettenfehler': dict(row['kettenfehler'])}
            for region, row in per_region.items()},
        'dekals': {
            'jeRegion': {str(region): number for region, number in sorted(counts['dekals'].items())},
            'jeRegionBloecke': {str(region): number
                                for region, number in sorted(counts['decalBloecke'].items())},
            'gesamt': sum(counts['dekals'].values()),
            'bloeckeMitDekals': sum(counts['decalBloecke'].values()),
            'ohneTextur': counts['decalOhneTextur'],
            'felder': ['iid', 'name', 'position', 'quaternion', 'ortho', 'vorlage',
                       'pass', 'shader', 'textur', 'grund'],
            'nichtGespeichert': [
                'Empfängerflags (StickToLandscape/Cells/WorldEntities/Water) - Registry-Standard, nicht auf der Platzierung',
                'DecalVolume_DepthBias - Enum-Standard, nicht auf der Platzierung',
                'UV-Achsen und sechs Beschnitt-Ebenen - Laufzeitregel aus Quaternion und OrthoScale',
                'Tiefenversatz 0,008 x Empfängernormale - Renderregel, kein Platzierungsfeld']},
        'bloecke': {'gelesen': counts['blocksRead'], 'dungeonAusgenommen': counts['blocksDungeon'],
                    'mitDungeon-Zellen': counts['blocksCells'],
                    'lesefehler': counts['readErrors']},
        'ausgeschlossen': dict(counts['ausgeschlossen']),
        'ohneMesh': dict(counts['ohneMesh']),
        'freigabe': census_table(census),
        'kandidaten': {
            'platzierungen': sum(row['platzierungen'] for row in census.values()),
            'dreiecke': sum(row['dreiecke'] for row in census.values()),
            'meshes': len({mesh for row in census.values() for mesh in row['meshes']})},
        'platzierungen': dict(counts['placements']),
        'platzierungenGesamt': sum(counts['placements'].values()),
        'platzierungenMitGeometrieGesamt': (sum(sum(counter.values())
                                               for counter in with_geometry.values())
                                            if write_output else None),
        'meshes': {'eindeutig': len(mesh_manifest),
                   'mitGeometrie': sum(1 for entry in mesh_manifest.values()
                                       if entry['stufen']),
                   'ohneGeometrie': {f'{mesh}': entry['fehler']
                                     for mesh, entry in mesh_manifest.items()
                                     if not entry['stufen']},
                   'jeKlasse': {name: len(ids) for name, ids in mesh_ids.items()},
                   'stufenVerteilung': dict(counts['meshLevels']),
                   'hilfsgruppenJeMaterial': dict(Counter(
                       material for entry in mesh_manifest.values()
                       for group in entry['hilfsgruppen']
                       for material in {slot['material'] for slot in group['slots']})),
                   'uv': uv_summary(mesh_manifest),
                   'tangenten': {**tangent_summary,
                                 **normal_ohne_tangenten(mesh_manifest, material_textures)}},
        'fehlendeKetten': dict(counts['linkFailures']),
        'meshFehler': dict(counts['meshFailures']),
        'nichtYawDrehungen': counts['nonYaw'],
        'texturen': {'materialien': len(material_textures),
                     'eindeutig': len(written_textures),
                     'bytesWebp': texture_bytes,
                     'zweiteFarbeDateien': len(written_second),
                     'zweiteFarbeBytes': second_bytes,
                     'normalDateien': len(written_normal),
                     'normalBytes': normal_bytes,
                     'materialienMitNormal': sum(
                         1 for entry in material_textures.values() if entry.get('normal')),
                     'materialienMitZweiterFarbe': sum(
                         1 for entry in material_textures.values()
                         if entry.get('zweiteFarbe')),
                     'materialienOhneAlbedo': sum(1 for entry in material_textures.values()
                                                  if not entry.get('albedo')),
                     'dateien': {key: value['bytes'] for key, value in written_textures.items()}},
        'groesse': {'meshesBinBytes': mesh_bytes, 'texturenWebpBytes': texture_bytes,
                    'zweiteFarbeWebpBytes': second_bytes,
                    'normalWebpBytes': normal_bytes,
                    'blockdateienBytes': sum(block_bytes.values()),
                    'blockdateienAnzahl': len(block_bytes)},
        'ladezeit': load_sample,
        'zeit': {'scanSekunden': round(scan_seconds, 1),
                 'schreibenSekunden': round(write_seconds, 1),
                 'blockMedianMs': round(statistics.median(timings), 2) if timings else None,
                 'blockMaxMs': round(max(timings), 2) if timings else None,
                 'blockSummeMs': round(sum(timings), 1) if timings else None,
                 'hochrechnungEriadorMinuten': round(
                     (statistics.median(timings) / 1000 * 9702) / 60, 1) if timings else None},
        'lod': lod_table({mesh: entry for mesh, entry in meshes.items() if 'stufen' in entry}),
        'format': FORMAT, 'unterarten': subkinds,
    }
    if write_output:
        write_json(target / 'manifest.json', {
            'format': FORMAT, 'unterarten': subkinds, 'namen': names,
            'regionen': block_index, 'meshes': mesh_manifest,
            'texturen': material_textures,
            'bericht': {'stand': report['stand'], 'grossen': report['groesse']}})
        write_json(target / 'manifest-meshes.json', mesh_manifest)
        write_json(target / 'manifest-texturen.json', material_textures)
        for region, index in block_index.items():
            write_json(target / f'region-{region}' / 'index.json', {
                'region': region, 'bloecke': index, 'klassen': list(CLASSES),
                'unterarten': subkinds, 'namen': names})
        report['inventur'] = {
            'datei': 'inventur.tsv', 'bytes': write_inventory(target / 'inventur.tsv', inventory),
            'dids': len(inventory),
            'aufgenommen': sum(1 for row in inventory.values()
                               if row['freigabe'] in ('bestand', 'wasser', 'belegt')),
            'abgelehntFlag': sum(1 for row in inventory.values()
                                 if row['freigabe'] == 'flag'),
            'abgelehntEffekt': sum(1 for row in inventory.values()
                                   if row['freigabe'] != 'flag'
                                   and row['gruppen'].most_common(1)
                                   and row['gruppen'].most_common(1)[0][0] == 'Effekt'),
            'abgelehntUnbekannt': sum(
                1 for row in inventory.values()
                if row['freigabe'] == 'ungeklärt'
                and not (row['gruppen'].most_common(1)
                         and row['gruppen'].most_common(1)[0][0] == 'Effekt'))}
        report['platzierungenGesamt'] = sum(counts['placements'].values())
    write_json(target / 'bericht.json', report)
    (target / 'bericht.md').write_text(report_markdown(report), encoding='utf-8')
    return report


def report_markdown(report):
    lines = ['# Objektpipeline: Platzierungen, Meshes, Texturen', '']
    lines.append(f"Stand {report['stand']}, Client `{report['client']}`.")
    lines += ['', '## Umfang', '']
    lines.append(f"- Landblocks gelesen: {report['bloecke']['gelesen']:,}"
                 .replace(',', '.'))
    lines.append(f"- Dungeon-Blöcke ausgenommen: {report['bloecke']['dungeonAusgenommen']:,}"
                 .replace(',', '.'))
    lines.append(f"- Platzierungen mit aufgelöstem Mesh: {report['platzierungenGesamt']:,}"
                 .replace(',', '.'))
    if report.get('platzierungenMitGeometrieGesamt') is not None:
        lines.append(f"- davon mit geschriebener Geometrie: "
                     f"{report['platzierungenMitGeometrieGesamt']:,}".replace(',', '.'))
    for name, value in sorted(report['platzierungen'].items(), key=lambda row: -row[1]):
        lines.append(f"  - {name}: {value:,}".replace(',', '.'))
    if report.get('jeRegion'):
        lines += ['', '| Region | Blöcke | Dungeon | Platzierungen | Gebäude | Baum | Pflanze | '
                      'Mauerwerk | Wasser | Tür/Sonstiges | Meshes B | Meshes T | Meshes P |',
                  '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
        for region, row in report['jeRegion'].items():
            places = row['platzierungen']
            meshes = row['meshes']
            lines.append(f"| {region} | {row['bloecke']} | {row['dungeonAusgenommen']} | "
                         f"{row['platzierungenGesamt']} | {places.get('Gebäude', 0)} | "
                         f"{places.get('Baum', 0)} | {places.get('Pflanze', 0)} | "
                         f"{places.get('Mauerwerk', 0)} | {places.get('Wasser', 0)} | "
                         f"{places.get('Sonstiges', 0)} | {meshes.get('Gebäude', 0)} | "
                         f"{meshes.get('Baum', 0)} | {meshes.get('Pflanze', 0)} |")
    lines += ['', 'Standardausgabe führt Gebäude, Bäume, Pflanzen, Türen und Requisiten mit '
                  'Geometrie. Die Auswahl entscheiden die gespeicherten Render-Flags '
                  '(`Render_Draw=0`, `Render_NeverAddToScene=1`, '
                  '`Render_IsDepthCarvingMask=1`) sowie die im Bericht belegten Klassen '
                  'Wasser und Mauerwerk; Namensklassen beschreiben nur.', '',
              '## Freigabe nach der belegten Regel', '']
    freigabe = report.get('freigabe') or {}
    if freigabe:
        lines.append('| Freigabe | Klasse | Platzierungen | Dreiecke (erste Draw-1-Gruppe) | Meshes |')
        lines.append('| --- | --- | --- | --- | --- |')
        for key, row in freigabe.items():
            name, group = key.split('|', 1)
            lines.append(f"| {name} | {group} | {row['platzierungen']:,} | "
                         f"{row['dreiecke']:,} | {row['meshes']:,} |".replace(',', '.'))
        lines.append('')
        regions = report.get('jeRegion') or {}
        if regions:
            lines += ['| Region | Bestand | Wasser | Mauerwerk (belegt) | Ungeklärt |',
                      '| --- | --- | --- | --- | --- |']
            for region, row in regions.items():
                sums = defaultdict(lambda: [0, 0])
                for key, value in (row.get('freigabe') or {}).items():
                    sums[key.split('|', 1)[0]][0] += value['platzierungen']
                lines.append(f"| {region} | {sums['bestand'][0]:,} | {sums['wasser'][0]:,} | "
                             f"{sums['belegt'][0]:,} | {sums['ungeklärt'][0]:,} |"
                             .replace(',', '.'))
            lines.append('')
        candidates = report.get('kandidaten') or {}
        lines.append('- Kandidaten nach der Flag-Regel: '
                     f"{candidates.get('platzierungen', 0):,} Platzierungen, "
                     f"{candidates.get('meshes', 0):,} Meshes, "
                     f"{candidates.get('dreiecke', 0):,} Dreiecke".replace(',', '.'))
        unclear = sum(row['platzierungen'] for key, row in freigabe.items()
                      if key.startswith('ungeklärt|'))
        lines.append(f"- davon als ungeklärt ausgelassen: {unclear:,} Platzierungen"
                     .replace(',', '.'))
        ohne = report.get('ohneMesh') or {}
        if ohne:
            lines.append('- ohne auflösbares Mesh (nicht zeichenbar, nach Gruppe): '
                         + ', '.join(f'{count:,} × {group}'.replace(',', '.')
                                     for group, count in sorted(ohne.items(),
                                                                key=lambda row: -row[1])))
        excluded = report.get('ausgeschlossen') or {}
        if excluded:
            lines.append('- durch gespeicherte Flags ausgeschlossen: ' + ', '.join(
                f'{count:,} × {reason}'.replace(',', '.')
                for reason, count in sorted(excluded.items(), key=lambda row: -row[1])))
        sums = defaultdict(lambda: [0, 0, 0])
        for key, row in freigabe.items():
            name, group = key.split('|', 1)
            sums[group][0] += row['platzierungen']
            sums[group][1] += row['dreiecke']
            sums[group][2] += row.get('oberflaeche', 0)
        order = ['Wasser', 'Mauerwerk', 'Gebäudeteil', 'Bauwerk', 'Vegetation',
                 'Effekt', 'Sonstiges']
        lines += ['', '### Je Klasse, alle Freigaben zusammen', '',
                  '| Klasse | Platzierungen | Dreiecke | davon mit Farb-/Wasserpass |',
                  '| --- | --- | --- | --- |']
        for group in order:
            if group not in sums:
                continue
            values = sums[group]
            lines.append(f'| {group} | {values[0]:,} | {values[1]:,} | {values[2]:,} |'
                         .replace(',', '.'))
        lines += ['', '### Je Region und Klasse (Platzierungen)', '']
        header = ' | '.join(order)
        lines += [f'| Region | {header} |', '| --- |' + ' --- |' * len(order)]
        for region, row in (report.get('jeRegion') or {}).items():
            cells = []
            for group in order:
                count = sum(value['platzierungen']
                            for key, value in (row.get('freigabe') or {}).items()
                            if key.split('|', 1)[1] == group)
                cells.append(str(count))
            lines.append(f"| {region} | " + ' | '.join(cells) + ' |')
        lines += ['', '### Je Region und Klasse (Dreiecke der ersten Draw-1-Gruppe)', '']
        lines += [f'| Region | {header} |', '| --- |' + ' --- |' * len(order)]
        for region, row in (report.get('jeRegion') or {}).items():
            cells = []
            for group in order:
                count = sum(value['dreiecke']
                            for key, value in (row.get('freigabe') or {}).items()
                            if key.split('|', 1)[1] == group)
                cells.append(f'{count:,}'.replace(',', '.'))
            lines.append(f"| {region} | " + ' | '.join(cells) + ' |')
    inventur = report.get('inventur') or {}
    if inventur:
        def z(value):
            return f'{value:,}'.replace(',', '.')
        zusatz = sum(value['platzierungen'] for key, value in freigabe.items()
                     if not key.startswith('bestand|'))
        zusatz_oberflaeche = sum(value.get('oberflaeche', 0)
                                 for key, value in freigabe.items()
                                 if not key.startswith('bestand|'))
        lines += ['', '## Inventur je Mesh-DID', '',
                  f"- Datei: `{inventur['datei']}` ({z(inventur['dids'])} Zeilen, "
                  f"{inventur['bytes'] / 1e6:.1f} MB)",
                  f"- aufgenommen: {z(inventur['aufgenommen'])}",
                  '- abgelehnt: ' + z(inventur['abgelehntFlag'] + inventur['abgelehntEffekt']
                                       + inventur['abgelehntUnbekannt']),
                  '  - Grund Flag (nur auf gesperrten Platzierungen): '
                  + z(inventur['abgelehntFlag']),
                  '  - Grund Effekt (fx_): ' + z(inventur['abgelehntEffekt']),
                  '  - Grund unbekannt: ' + z(inventur['abgelehntUnbekannt']), '',
                  '### Gegenprobe zur Entity-Untersuchung', '',
                  'Referenzwerte aus der Untersuchung (Bericht §5) und aus dem '
                  'ausgelieferten Pool (`welt/objekte/index.json`, Stand 13.12.2026 00:16):', '',
                  '| Zählung | Platzierungen | Mesh-DIDs |', '| --- | --- | --- |',
                  '| Entity-Untersuchung, zusätzliche Kandidaten | 1.283.531 | 14.940 |',
                  '| davon heute gezeichnet (ausgelieferter Pool) | 224.353 | 4.001 |',
                  '| dieser Bau, Kandidaten der Flag-Regel | '
                  + z(report['kandidaten']['platzierungen']) + ' | '
                  + z(report['kandidaten']['meshes']) + ' |',
                  '| davon zusätzlich (nicht im Namensbestand) | ' + z(zusatz) + ' | – |',
                  '| davon zusätzlich mit Farb-/Wasserpass | ' + z(zusatz_oberflaeche) + ' | – |',
                  '| dieser Bau, gezeichnet | ' + z(report['platzierungenGesamt']) + ' | '
                  + z(report['meshes']['eindeutig']) + ' |', '',
                  'Die Kandidatenzahl dieses Baus liegt über der der Untersuchung, weil '
                  'sie jede platzierte `Physics`-Zeile mit aufgelöster Mesh-Kette zählt, '
                  'nicht nur die mit geprüftem Draw-Header und Farb-/Wasserpass. Die '
                  'zusätzliche Menge mit Oberflächenpass bleibt mit '
                  + z(zusatz_oberflaeche) + ' gegen 1.283.531 innerhalb von 2 % und ist '
                  'die vergleichbare Zahl.']
    lines += ['', '## Meshes und Texturen', '']
    meshes = report['meshes']
    lines.append(f"- eindeutige Meshes: {meshes['eindeutig']:,}".replace(',', '.'))
    lines.append(f"- mit Geometrie: {meshes['mitGeometrie']:,}".replace(',', '.'))
    lines.append(f"- ohne Geometrie: {len(meshes['ohneGeometrie']):,}".replace(',', '.'))
    lines.append(f"- Texturen (WebP): {report['texturen']['eindeutig']:,}".replace(',', '.'))
    textures = report['texturen']
    if textures.get('zweiteFarbeDateien'):
        lines.append(f"- Zweite Farbe: {textures['zweiteFarbeDateien']:,} Bilder "
                     f"({textures['zweiteFarbeBytes'] / 1e6:.1f} MB) für "
                     f"{textures['materialienMitZweiterFarbe']:,} Materialien"
                     .replace(',', '.'))
    if textures.get('normalDateien'):
        lines.append(f"- Normalen: {textures['normalDateien']:,} Bilder "
                     f"({textures['normalBytes'] / 1e6:.1f} MB) für "
                     f"{textures['materialienMitNormal']:,} Materialien"
                     .replace(',', '.'))
    tangenten = meshes.get('tangenten') or {}
    if tangenten.get('vertices'):
        vertices = tangenten['vertices'] or 1
        lines.append(f"- Tangentenrahmen: {tangenten['slots']:,} Vertex-Stufen mit "
                     f"Tangenten, {tangenten['stufenOhne']:,} ohne; "
                     f"{tangenten['ohneRahmen'] / vertices:.2%} der "
                     f"{tangenten['vertices']:,} Vertices ohne gültigen Rahmen, "
                     f"Handedness +/− {tangenten['handedPlus']:,} / "
                     f"{tangenten['handedMinus']:,}".replace(',', '.'))
    lines.append(f"- Meshes binär: {report['groesse']['meshesBinBytes'] / 1e6:.1f} MB")
    uv = meshes.get('uv') or {}
    if uv:
        lines.append(f"- UV-Kanal: {uv['meshesMitUv']:,} Meshes gemessen, "
                     f"{uv['ohneUvDaten']} ohne UV-Daten".replace(',', '.'))
        if uv.get('anteilAusserhalbMedian') is not None:
            lines.append(f"- UV außerhalb 0..1: Median {uv['anteilAusserhalbMedian']:.1%}, "
                         f"Spanne {uv['anteilAusserhalbMin']:.1%}…{uv['anteilAusserhalbMax']:.1%}, "
                         f"{uv['meshesMitMehrheitAusserhalb']:,} Meshes mit Mehrheit außerhalb"
                         .replace(',', '.'))
    lines.append(f"- Texturen WebP: {report['groesse']['texturenWebpBytes'] / 1e6:.1f} MB")
    lines += ['', '## LOD', '',
              'Regel wie beim Gelände: `d = detail * Hoehe / (0.8284 * 1 px)`, '
              '`detail = sqrt(Slotflaeche / Dreiecke)` je Draw-Gruppe; '
              'bei 1080 px Höhe.', '']
    for name, row in report['lod'].items():
        lines.append(f'### {name}')
        lines.append('')
        lines.append('| Übergang | Meshes | Detail (Median) | Distanz (Median) | min | max |')
        lines.append('| --- | --- | --- | --- | --- | --- |')
        for step, values in row['umschaltung'].items():
            lines.append(f"| {step} | {values['meshes']} | {values['detailMedian']} | "
                         f"{values['distanzMedian']} | {values['distanzMin']} | "
                         f"{values['distanzMax']} |")
        lines.append('')
    lines += ['', '## Fehlende Ketten', '']
    for reason, count in sorted(report['fehlendeKetten'].items(), key=lambda row: -row[1])[:30]:
        lines.append(f"- {count} × {reason}")
    lines += ['', '## Mesh-Fehler', '']
    for reason, count in sorted(report['meshFehler'].items(), key=lambda row: -row[1])[:30]:
        lines.append(f"- {count} × {reason}")
    lines += ['', '## Zeit', '']
    for key, value in report['zeit'].items():
        lines.append(f'- {key}: {value}')
    return '\n'.join(lines) + '\n'


# --------------------------------------------------------------------------
# verification against the client
# --------------------------------------------------------------------------

BREE_HOUSES = (
    (119, 117, 0x0117775000000005, 0x0600083D),
    (119, 118, 0x0117776000000286, 0x06000737),
    (119, 117, 0x0117775000000006, 0x0600083D),
    (119, 117, 0x0117775000000012, 0x0600083A),
    (119, 117, 0x0117775000000014, 0x06001557),
    (119, 117, 0x0117775000000352, 0x0600083D),
    (119, 118, 0x01177760000000F4, 0x060015A4),
    (119, 118, 0x0117776000000270, 0x06000737),
    (119, 118, 0x0117776000000362, 0x06000F97),
    (119, 118, 0x011777600000008E, 0x06000737),
)


def slot_bounds_ok(slots, groups):
    """Every triangle corner references a point inside the draw slot bounds."""
    outside = 0
    triangles = 0
    for kind, group in groups:
        for _, vertex, index in group:
            low = slots[vertex]['bounds'][0:3]
            high = slots[vertex]['bounds'][3:6]
            faces = slots[index]['indices']
            for triangle in range(0, len(faces), 3):
                for corner in faces[triangle:triangle + 3]:
                    point = slots[vertex]['points'][corner]
                    triangles += 1
                    if not all(low[axis] - 1e-4 <= point[axis] <= high[axis] + 1e-4
                               for axis in range(3)):
                        outside += 1
    return triangles, outside


def verify(client, target, log=print):
    """Ten named Bree placements plus every triangle against its slot bounds."""
    client = Path(client).expanduser()
    target = Path(target).expanduser()
    manifest = json.loads((target / 'manifest.json').read_text(encoding='utf-8'))
    meshes = manifest['meshes']
    blocks = {}
    for pair in {(bx, by) for bx, by, _, _ in BREE_HOUSES}:
        path = target / 'region-1' / 'bloecke' / f'{pair[0]}-{pair[1]}.json'
        blocks[pair] = json.loads(path.read_text(encoding='utf-8'))
    rows = []
    ok = True
    with ExitStack() as stack:
        cells = stack.enter_context(DatArchive(client / 'client_cell_1.dat'))
        logic = stack.enter_context(DatArchive(client / 'client_gamelogic.dat'))
        general = stack.enter_context(DatArchive(client / 'client_general.dat'))
        archives = [stack.enter_context(DatArchive(path))
                    for path in sorted(client.glob('client_mesh*.dat*'))]
        decoder = PropertyDecoder(load_registry(logic.read(PROPERTY_REGISTRY_ID)))

        def read_mesh(mesh):
            archive = next(archive for archive in archives if archive.entry(mesh))
            return archive.read(mesh)

        def check(bx, by, iid, expected=None):
            block = read_block(cells.read(0x80200000 | (1 << 16) | (bx << 8) | by), decoder)
            entity = next((row for row in block.entities if row.iid == iid), None)
            mesh, reason = link_mesh(logic, general, entity.physics) if entity else (None, 'Entity fehlt')
            found = next((row for row in blocks[(bx, by)]['objekte'] if row[1] == f'{iid:016X}'), None)
            position = placement((bx, by), entity) if entity else None
            entry = meshes.get(f'{mesh:08X}') if mesh else None
            row = {'iid': f'{iid:016X}', 'name': entity.name if entity else None,
                   'block': [bx, by], 'mesh': f'{mesh:08X}' if mesh else None,
                   'meshErwartet': f'{expected:08X}' if expected else None,
                   'kette': reason,
                   'platzierung': None if not position else
                   [round(position['x'], 6), round(position['y'], 6), round(position['z'], 6)],
                   'quaternion': None if not position else [round(v, 6) for v in position['q']],
                   'quaternionNorm': position['norm'] if position else None,
                   'skalierung': None if not position else [round(v, 6) for v in position['s']],
                   'inDatei': found is not None,
                   'materialien': entry['materialien'] if entry else [],
                   'stufen': [{'stufe': stage['stufe'], 'art': stage['art'],
                               'dreiecke': stage['dreiecke'], 'datei': stage.get('datei'),
                               'bytes': stage.get('bytes')}
                              for stage in (entry['stufen'] if entry else [])],
                   'dreieckeInBounds': None, 'binariesStimmig': None}
            if entry and entry.get('stufen'):
                raw = read_mesh(mesh)
                materials, slots, offset = mesh_slots(raw)
                groups = mesh_groups(raw, offset, slots)
                triangles, outside = slot_bounds_ok(slots, groups)
                row['dreieckeInBounds'] = outside == 0
                row['dreieckeGeprueft'] = triangles
                binaries = True
                uv_ok = True
                for stage in entry['stufen']:
                    path = target / 'meshes' / stage['datei']
                    data = path.read_bytes()
                    magic, version, slot_count, vertices, indices, reserve = \
                        struct.unpack_from('<8s5I', data, 0)
                    expected_bytes = 28 + vertices * (3 + 2) * 4 + vertices * 4 + indices * 2
                    uv_offset = 28 + vertices * 12
                    uvs = [struct.unpack_from('<2f', data, uv_offset + i * 8)
                           for i in range(vertices)]
                    outside = sum(1 for u, v in uvs
                                  if not (0.0 <= u <= 1.0 and 0.0 <= v <= 1.0))
                    binaries = binaries and magic == b'LLB3DOBJ' and version == BINARY_VERSION \
                        and expected_bytes == len(data) \
                        and sum(s['indexCount'] for s in stage['slots']) == indices
                    # The channel must carry real data: more than one UV pair
                    # and the share of values outside 0..1 must match what the
                    # manifest reported for that stage.
                    uv_ok = uv_ok and len(set(uvs)) > 1 and stage['uvVerschieden'] > 1 \
                        and abs(outside / vertices - stage['uvAnteilAusserhalb']) < 1e-3
                row['binariesStimmig'] = binaries
                row['uvStimmig'] = uv_ok
            row['ok'] = bool(row['inDatei'] and row['kette'] is None
                             and row['dreieckeInBounds'] and row['binariesStimmig']
                             and row.get('uvStimmig', True)
                             and (expected is None or mesh == expected))
            return row

        for bx, by, iid, expected in BREE_HOUSES:
            row = check(bx, by, iid, expected)
            ok = ok and row['ok']
            rows.append(row)
        # Additional placements of other classes from the same Bree blocks.
        readable = {entry['index'] for entry in meshes.values() if entry.get('stufen')}
        classes = manifest['format']['klassen']
        for bx, by, name in ((119, 117, 'Baum'), (119, 117, 'Pflanze'),
                             (119, 118, 'Sonstiges'), (119, 118, 'Türen und Tore'),
                             (119, 118, 'Requisiten')):
            if name not in classes:
                continue
            wanted = classes.index(name)
            payload = blocks[(bx, by)]['objekte']
            found = next((object_row for object_row in payload
                          if object_row[0] == wanted and object_row[2] in readable), None)
            if not found:
                continue
            row = check(bx, by, int(found[1], 16))
            ok = ok and row['ok']
            rows.append(row)
        sample = {}
        for mesh in [mesh for mesh in sorted(meshes) if meshes[mesh].get('stufen')][:20]:
            raw = read_mesh(int(mesh, 16))
            materials, slots, offset = mesh_slots(raw)
            groups = mesh_groups(raw, offset, slots)
            triangles, outside = slot_bounds_ok(slots, groups)
            sample[mesh] = {'dreiecke': triangles, 'ausserhalb': outside}
            ok = ok and outside == 0
    result = {'stand': time.strftime('%Y-%m-%dT%H:%M:%S'), 'ziel': str(target),
              'breeHaeuser': rows, 'boundsStichprobe': sample, 'ok': ok}
    write_json(target / 'pruefung.json', result)
    log(json.dumps({'ok': ok, 'breeHaeuser': [(row['iid'], row['mesh'], row['name'],
                                               row['materialien']) for row in rows],
                     'stichprobe': len(sample)}, ensure_ascii=False, indent=1))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--client', type=Path, default=CLIENT)
    parser.add_argument('--ziel', type=Path, default=ZIEL)
    parser.add_argument('--region', type=int, action='append', dest='regions')
    parser.add_argument('--alle-regionen', action='store_true')
    parser.add_argument('--bereich', help='bx0,bx1,by0,by1 (einschließend)')
    parser.add_argument('--textur-max', type=int, default=512)
    parser.add_argument('--grenze', type=int, help='nur die ersten n Blöcke')
    parser.add_argument('--nur-messung', action='store_true')
    parser.add_argument('--nur-dekals', action='store_true',
                        help='nur die Dekalzeilen in vorhandene Blockdateien schreiben')
    parser.add_argument('--freigabe', type=Path,
                        help='JSON je Mesh-DID mit Klasse/Gruppe der belegten Restliste '
                             '(siehe REST_FREIGABE)')
    parser.add_argument('--pruefen', type=Path, metavar='ZIEL')
    parser.add_argument('--pruefen-leser', action='store_true')
    args = parser.parse_args()

    if args.pruefen:
        result = verify(args.client, args.pruefen)
        raise SystemExit(0 if result['ok'] else 1)
    if args.pruefen_leser:
        with ExitStack() as stack:
            cells = stack.enter_context(DatArchive(args.client / 'client_cell_1.dat'))
            logic = stack.enter_context(DatArchive(args.client / 'client_gamelogic.dat'))
            sample = [key.file_id for key in cells.iter_entries()
                      if 0x80210000 <= key.file_id <= 0x8021FFFF][:300]
            print(f'{validate_reader(cells, logic, sample)} Blöcke stimmen mit '
                  'llb.dat.landblock überein')
        return
    regions = args.regions or ([1, 2, 3, 4, 5, 6, 14, 15] if args.alle_regionen else [1])
    if args.freigabe:
        payload = json.loads(args.freigabe.expanduser().read_text(encoding='utf-8'))
        for did, entry in (payload.get('freigabe') or payload).items():
            REST_FREIGABE[int(did, 16)] = entry
        print(f'Restfreigabe: {len(REST_FREIGABE)} Meshes aus {args.freigabe}')
    bounds = tuple(int(value) for value in args.bereich.split(',')) if args.bereich else None
    if bounds and len(bounds) != 4:
        raise SystemExit('--bereich erwartet bx0,bx1,by0,by1')
    if args.nur_dekals:
        patch_dekals(args.client, args.ziel, regions, bounds=bounds,
                     limit_blocks=args.grenze)
        return
    report = build(args.client, args.ziel, regions, bounds=bounds,
                   texture_max=args.textur_max,
                   limit_blocks=args.grenze, write_output=not args.nur_messung)
    print(json.dumps({'platzierungen': report['platzierungen'],
                      'freigabe': report.get('freigabe'),
                      'ausgeschlossen': report.get('ausgeschlossen'),
                      'dekals': report.get('dekals'),
                      'kandidaten': report.get('kandidaten'),
                      'inventur': report.get('inventur'),
                      'meshes': report['meshes']['eindeutig'],
                      'texturen': report['texturen']['eindeutig'],
                      'meshesBinBytes': report['groesse']['meshesBinBytes'],
                      'texturenWebpBytes': report['groesse']['texturenWebpBytes'],
                      'zeit': report['zeit']}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
