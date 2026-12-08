#!/usr/bin/env python3
"""Compile the Tailwind pilot stylesheet of the component gallery.

    python3 tools/bausteine_tailwind.py

Tailwind resolves its imports next to the input file, so this tool keeps a
small installation under `~/.cache/llb-tailwind/` (installed once with npm) and
compiles there. Node is only needed for this local tool, never for the site or
a release. The result is `web/bausteine-tailwind.css`, which git ignores.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUELLE = ROOT / 'web' / 'tailwind-pilot.css'
ZIEL = ROOT / 'web' / 'bausteine-tailwind.css'
VORLAGE = ROOT / 'php' / 'templates' / 'app' / 'bausteine-tailwind.twig'
ARBEIT = Path.home() / '.cache' / 'llb-tailwind'


def npm(*args: str) -> int:
    return subprocess.run(['npm', *args], cwd=ARBEIT).returncode


def einrichten() -> None:
    ARBEIT.mkdir(parents=True, exist_ok=True)
    paket = ARBEIT / 'package.json'
    if not paket.is_file():
        paket.write_text(json.dumps({
            'name': 'llb-tailwind-pilot',
            'private': True,
            'description': 'Local Tailwind build for /de/bausteine/tailwind/',
            'dependencies': {'tailwindcss': '^4.3.5', '@tailwindcss/cli': '^4.3.5'},
        }, indent=2) + '\n', encoding='utf-8')
    if not (ARBEIT / 'node_modules' / 'tailwindcss').is_dir():
        print('▶ npm install (einmalig)')
        if npm('install', '--no-audit', '--no-fund') != 0:
            raise SystemExit('npm install fehlgeschlagen')


def quelle_schreiben() -> Path:
    text = QUELLE.read_text(encoding='utf-8')
    # Tailwind resolves @source relative to the input file; point it at the real
    # template so the cache copy scans the repository.
    text = text.replace('@source "../php/templates/app/bausteine-tailwind.twig";',
                        '@source "%s";' % VORLAGE)
    ziel = ARBEIT / 'eingabe.css'
    ziel.write_text(text, encoding='utf-8')
    return ziel


def main() -> int:
    if not QUELLE.is_file() or not VORLAGE.is_file():
        print('fehlt: web/tailwind-pilot.css oder die Template-Datei')
        return 2
    if shutil.which('npm') is None:
        print('npm fehlt (nur für diesen lokalen Piloten nötig)')
        return 2
    einrichten()
    quelle = quelle_schreiben()
    befehl = [str(ARBEIT / 'node_modules' / '.bin' / 'tailwindcss'),
              '-i', str(quelle), '-o', str(ZIEL), '--minify']
    print('▶ ' + ' '.join(befehl), flush=True)
    if subprocess.run(befehl, cwd=ARBEIT).returncode != 0:
        return 1
    print(f'geschrieben: {ZIEL.relative_to(ROOT)} ({ZIEL.stat().st_size / 1024:.1f} KB)')
    return 0


if __name__ == '__main__':
    sys.exit(main())