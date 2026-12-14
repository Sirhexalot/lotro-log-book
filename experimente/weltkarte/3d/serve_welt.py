#!/usr/bin/env python3
"""Serve the seamless 3D world: app files, terrain tiles and block heights.

    python3 experimente/weltkarte/3d/build_welt.py
    python3 experimente/weltkarte/3d/serve_welt.py
    open http://127.0.0.1:8840/

Routes:
    /                                  welt.html
    /meta.json /gebiete.json /marker-<n>.json /haeuser-<n>.json
    /objekte/pool.json                one shared mesh/material/texture pool (format 8)
    /objekte/pool-<region>.json        the same pool plus one region's block list
    /objekte/r<region>/<by>_<bx>.json  object list of one landblock
    /objekte/meshes/<id>-l<n>.bin      one LOD stage of a client mesh
    /objekte/texturen/<id>.webp        one albedo
    /hoehe/<region>/<bx>/<by>          33x33 uint16, little endian
    /knoten/<region>/<level>/<by>_<bx> height grid of a quadtree node
    /kachel/<region>/<lod>/<by>_<bx>.webp  radar tile of level 0-5
    /kachel/<region>/<by>_<bx>.webp        level 0, for older links
    /boden/<region>/<by>_<bx>.webp        baked core ground (1024 px)
    /boden/r<region>-512/<by>_<bx>.webp   baked ring ground (512 px)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATEXPORT = Path.home() / 'Developer' / 'Lotro' / 'lotro-dat-exporter'
sys.path.insert(0, str(DATEXPORT))

from llb.dat.archive import DatArchive  # noqa: E402
from llb.dat.heightmap import height_map_id  # noqa: E402

CLIENT = Path.home() / 'Applications' / 'Games' / 'Der Herr der Ringe Online'
TERRAIN = Path.home() / '.cache' / 'llb-terrain' / 'public'
WELT = Path.home() / '.cache' / 'llb-weltkarte-3d' / 'welt'
CACHE_LIMIT = 4000
GRID_CACHE = 1200


class WeltHandler(SimpleHTTPRequestHandler):
    server_version = 'LLBWelt/1.1'
    # The viewer requests dozens of heights and tiles at once; the default
    # backlog of five connections is too small and shows up as resets.

    def end_headers(self) -> None:
        if self.path.startswith(('/kachel/', '/knoten/', '/hoehe/', '/objekte/', '/boden/')):
            # Terrain and the prepared object package never change within one
            # build; the object blocks, meshes and textures are static files.
            self.send_header('Cache-Control', 'public, max-age=3600')
        else:
            self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def do_GET(self) -> None:
        path = self.path.split('?', 1)[0]
        if path in ('', '/'):
            path = '/welt.html'
        if path.startswith('/hoehe/'):
            return self.send_height(path)
        if path.startswith('/knoten/'):
            return self.send_grid(path)
        if path.startswith('/kachel/'):
            return self.send_tile(path)
        self.path = path
        super().do_GET()

    def send_head(self):
        path = self.path.split('?', 1)[0]
        if path.startswith('/boden/'):
            match = re.fullmatch(
                r'/boden/r?([0-9]+)(?:-([0-9]+))?/([0-9]+_[0-9]+\.webp)', path)
            if not match:
                self.send_error(404)
                return None
            suffix = '-' + match[2] if match[2] else ''
            self.path = f'/boden/r{match[1]}{suffix}/{match[3]}'
        return super().send_head()

    def send_height(self, path: str) -> None:
        parts = path.strip('/').split('/')
        if len(parts) != 4:
            return self.send_error(404)
        try:
            region, bx, by = int(parts[1]), int(parts[2]), int(parts[3])
        except ValueError:
            return self.send_error(404)
        if not (1 <= region <= 6 or region == 14) or not (0 <= bx < 256 and 0 <= by < 256):
            return self.send_error(404)
        data = self.server.hoehe(region, bx, by)
        if data is None:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type', 'application/octet-stream')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_grid(self, path: str) -> None:
        parts = path.strip('/').split('/')
        if len(parts) != 4 or '_' not in parts[3]:
            return self.send_error(404)
        try:
            region = int(parts[1])
            level = int(parts[2])
            by, bx = (int(value) for value in parts[3].split('_', 1))
        except ValueError:
            return self.send_error(404)
        if not (1 <= region <= 6 or region == 14) or not (2 <= level <= 4):
            return self.send_error(404)
        span = 1 << level
        if not (0 <= bx < 256 // span and 0 <= by < 256 // span):
            return self.send_error(404)
        data = self.server.knoten(region, level, bx, by)
        if data is None:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type', 'application/octet-stream')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_tile(self, path: str) -> None:
        parts = path.strip('/').split('/')
        if len(parts) == 3:
            level = 0
            name = parts[2]
            region = parts[1]
        elif len(parts) == 4:
            region, level, name = parts[1], parts[2], parts[3]
        else:
            return self.send_error(404)
        if not name.endswith('.webp') or '_' not in name:
            return self.send_error(404)
        try:
            level = int(level)
            region = int(region)
            by, bx = (int(value) for value in name[:-5].split('_', 1))
        except ValueError:
            return self.send_error(404)
        if not (0 <= level <= 5):
            return self.send_error(404)
        file = self.server.stand / ('r%d' % region) / str(level) / ('%d_%d.webp' % (by, bx))
        if not file.is_file():
            return self.send_error(404)
        data = file.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', 'image/webp')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class WeltServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, address, directory: Path, stand: Path, client: Path):
        self.stand = stand
        self.client = client
        self.archives: dict[int, DatArchive] = {}
        self.heights: dict[tuple[int, int, int], bytes | None] = {}
        self.grids: dict[tuple[int, int, int, int], bytes] = {}
        self.lock = threading.Lock()
        handler = lambda *a, **kw: WeltHandler(*a, directory=str(directory), **kw)
        super().__init__(address, handler)

    def archive(self, region: int) -> DatArchive | None:
        archive = self.archives.get(region)
        if archive is None:
            path = self.client / ('client_cell_%d.dat' % region)
            if not path.is_file():
                return None
            archive = DatArchive(path).open()
            self.archives[region] = archive
        return archive

    def hoehe(self, region: int, bx: int, by: int) -> bytes | None:
        key = (region, bx, by)
        with self.lock:
            if key in self.heights:
                return self.heights[key]
        archive = self.archive(region)
        data = None
        if archive is not None:
            record = archive.read(height_map_id(region, bx, by))
            if record and len(record) >= 16 + 1089 * 2:
                data = record[16:16 + 1089 * 2]
        with self.lock:
            if len(self.heights) > CACHE_LIMIT:
                self.heights.clear()
            self.heights[key] = data
        return data

    def knoten(self, region: int, level: int, bx: int, by: int) -> bytes | None:
        """Height grid of a quadtree node, sampled where the client's 33x33
        block grids line up (every fourth sample)."""
        key = (region, level, bx, by)
        with self.lock:
            if key in self.grids:
                return self.grids[key]
        span = 1 << level
        step = 4
        side = span * 32 // step + 1
        values = [0] * (side * side)
        blocks = {}
        for j in range(side):
            sz = by * span * 32 + j * step
            for i in range(side):
                sx = bx * span * 32 + i * step
                cell = blocks.get((sx >> 5, sz >> 5))
                if cell is None:
                    cell = blocks[(sx >> 5, sz >> 5)] = self.hoehe(region, sx >> 5, sz >> 5)
                if cell is None:
                    continue
                offset = ((sx & 31) * 33 + (sz & 31)) * 2
                values[j * side + i] = cell[offset] | (cell[offset + 1] << 8)
        data = bytearray(side * side * 2)
        for index, value in enumerate(values):
            data[index * 2] = value & 0xFF
            data[index * 2 + 1] = (value >> 8) & 0xFF
        result = bytes(data)
        with self.lock:
            if len(self.grids) > GRID_CACHE:
                self.grids.clear()
            self.grids[key] = result
        return result


def stand_dir(path: Path) -> Path:
    if (path / 'manifest.json').is_file():
        version = json.loads((path / 'manifest.json').read_text())['version']
        return path / version
    raise SystemExit('Terrain stand not found: %s' % path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--port', type=int, default=8840)
    parser.add_argument('--welt', type=Path, default=WELT)
    parser.add_argument('--gelaende', type=Path, default=TERRAIN)
    parser.add_argument('--client', type=Path, default=CLIENT)
    args = parser.parse_args()
    welt = args.welt.expanduser()
    if not (welt / 'welt.html').is_file():
        raise SystemExit('No world app in %s. Run build_welt.py first.' % welt)
    server = WeltServer(('127.0.0.1', args.port), welt, stand_dir(args.gelaende.expanduser()),
                        args.client.expanduser())
    print('Weltkarte 3D: http://127.0.0.1:%d/' % args.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
