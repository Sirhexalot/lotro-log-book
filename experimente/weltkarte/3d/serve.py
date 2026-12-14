#!/usr/bin/env python3
"""Serve the Bree 2.5D prototype from the local cache.

    python3 experimente/weltkarte/3d/serve.py

Serves ``~/.cache/llb-weltkarte-3d`` on 127.0.0.1:8821. No route, template or
asset of the live website is used.
"""
from __future__ import annotations

import argparse
import http.server
import socketserver
from pathlib import Path

ZIEL = Path.home() / '.cache' / 'llb-weltkarte-3d'


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        '.webp': 'image/webp',
        '.bin': 'application/octet-stream',
        '.json': 'application/json; charset=utf-8',
    }

    def end_headers(self) -> None:
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def do_GET(self) -> None:
        path = self.path.split('?', 1)[0]
        if path.endswith('/'):
            root = Path(self.directory)
            if path == '/':
                self.path = '/viewer.html' if (root / 'viewer.html').is_file() else '/index.html'
            elif (root / path.lstrip('/') / 'viewer.html').is_file():
                self.path = path + 'viewer.html'
        super().do_GET()

    def log_message(self, fmt: str, *args) -> None:
        print('%s - %s' % (self.address_string(), fmt % args))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--ziel', type=Path, default=ZIEL)
    parser.add_argument('--port', type=int, default=8821)
    args = parser.parse_args()
    root = args.ziel.expanduser()
    if not (root / 'viewer.html').is_file() and not (root / 'index.html').is_file():
        raise SystemExit('No prototype in %s. Run build_bree.py first.' % root)
    handler = lambda *a, **kw: Handler(*a, directory=str(root), **kw)
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(('127.0.0.1', args.port), handler) as server:
        print('Prototype: http://127.0.0.1:%d/' % args.port)
        server.serve_forever()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
