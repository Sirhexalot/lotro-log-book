#!/usr/bin/env python3
"""Serve the live-renderer proof of concept on 127.0.0.1:8850.

The page comes from this folder; the exported package comes from
``~/.cache/llb-weltkarte-poc-live/paket`` (``--paket``). Nothing else is
served; the atlas on 8840 is untouched.

    python3 experimente/weltkarte/3d/poc-live/serve_poc.py
    open http://127.0.0.1:8850/
"""
from __future__ import annotations

import argparse
import mimetypes
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SEITE = Path(__file__).resolve().parent
PAKET = Path.home() / '.cache/llb-weltkarte-poc-live/paket'
TYPEN = {
    '.html': 'text/html; charset=utf-8',
    '.css': 'text/css; charset=utf-8',
    '.js': 'text/javascript; charset=utf-8',
    '.json': 'application/json; charset=utf-8',
    '.webp': 'image/webp',
    '.png': 'image/png',
    '.ktx': 'application/octet-stream',
    '.bin': 'application/octet-stream',
    '.md': 'text/markdown; charset=utf-8',
}


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    paket = PAKET

    def log_message(self, fmt, *args):
        print('%s %s' % (self.address_string(), fmt % args))

    def datei(self):
        pfad = self.path.split('?', 1)[0]
        if pfad == '/':
            return SEITE / 'index.html'
        if pfad.startswith('/paket/'):
            return self.paket / pfad[len('/paket/'):]
        return SEITE / pfad.lstrip('/')

    def do_GET(self):
        pfad = self.datei()
        if not pfad.is_file():
            self.send_error(404, 'not found')
            return
        try:
            data = pfad.read_bytes()
        except OSError as fehler:
            self.send_error(500, str(fehler))
            return
        typ = TYPEN.get(pfad.suffix.lower()) or mimetypes.guess_type(pfad.name)[0] or 'application/octet-stream'
        self.send_response(200)
        self.send_header('Content-Type', typ)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(data)

    def do_HEAD(self):
        pfad = self.datei()
        if not pfad.is_file():
            self.send_error(404, 'not found')
            return
        typ = TYPEN.get(pfad.suffix.lower()) or mimetypes.guess_type(pfad.name)[0] or 'application/octet-stream'
        self.send_response(200)
        self.send_header('Content-Type', typ)
        self.send_header('Content-Length', str(pfad.stat().st_size))
        self.end_headers()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8850)
    parser.add_argument('--paket', type=Path, default=PAKET)
    args = parser.parse_args(argv)
    paket = args.paket.expanduser()
    if not (paket / 'manifest.json').is_file():
        raise SystemExit(f'package not found: {paket}\n'
                         'run export_paket.py first')
    Handler.paket = paket
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    print(f'PoC live renderer: http://127.0.0.1:{args.port}/  (Paket: {paket})')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
