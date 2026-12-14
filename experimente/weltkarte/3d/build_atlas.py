#!/usr/bin/env python3
"""Write the atlas catalogue for the area dropdowns.

The areas lie as folders under ``~/.cache/llb-weltkarte-3d`` and are served from
that root (port 8830). ``gebiete.json`` gives the Region → Gebiet → Untergebiet
hierarchy that the viewer shows on top; ``index.html`` is the root landing page.

    python3 experimente/weltkarte/3d/build_atlas.py
"""
from __future__ import annotations

import html
import json
from pathlib import Path

ZIEL = Path.home() / '.cache' / 'llb-weltkarte-3d'

# One entry per built area folder. Add a row when a new target is built.
AREAS = [
    {'pfad': 'bree', 'region': 'Eriador', 'gebiet': 'Bree-land', 'untergebiet': 'Bree'},
    {'pfad': 'moria-gesamt', 'region': 'Rhovanion', 'gebiet': 'Moria', 'untergebiet': 'Übersicht'},
    {'pfad': 'moria-zelem', 'region': 'Rhovanion', 'gebiet': 'Moria', 'untergebiet': 'Zelem-melek'},
    {'pfad': 'mordor-gorgoroth', 'region': 'Mordor', 'gebiet': 'Gorgoroth', 'untergebiet': 'Übersicht'},
    {'pfad': 'mordor-udun', 'region': 'Mordor', 'gebiet': 'Gorgoroth', 'untergebiet': 'Udûn'},
]

INDEX = """<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Weltkarten-Atlas (Prototyp)</title>
<style>
  :root { color-scheme: dark; --grund:#17140f; --flaeche:#211c14; --rand:#3d3427;
          --text:#ece2cf; --leise:#b9a98c; --gold:#e8c86a; }
  body { margin:0; background:var(--grund); color:var(--text);
         font:15px/1.55 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
  main { max-width:720px; margin:0 auto; padding:40px 20px 60px; }
  h1 { font-size:1.35rem; margin:0 0 .2em; }
  p { color:var(--leise); margin:0 0 1.4em; }
  h2 { font-size:.8rem; letter-spacing:.08em; text-transform:uppercase;
       color:var(--leise); margin:2em 0 .6em; }
  ul { list-style:none; padding:0; margin:0; display:grid;
       grid-template-columns:repeat(auto-fill, minmax(210px, 1fr)); gap:10px; }
  a { display:block; background:var(--flaeche); border:1px solid var(--rand);
      border-radius:8px; padding:10px 12px; color:var(--text); text-decoration:none; }
  a:hover { border-color:var(--gold); }
  a span { display:block; color:var(--leise); font-size:.8rem; }
</style>
</head>
<body>
<main>
  <h1>Weltkarten-Atlas</h1>
  <p>Prototyp · Client-Heightmaps und Gelände-Cache, lokal.</p>
<!--INHALT-->
</main>
</body>
</html>
"""


def main() -> int:
    ziel = ZIEL.expanduser()
    ziel.mkdir(parents=True, exist_ok=True)
    regionen: list[dict] = []
    for area in AREAS:
        region = next((r for r in regionen if r['name'] == area['region']), None)
        if region is None:
            region = {'name': area['region'], 'gebiete': []}
            regionen.append(region)
        gebiet = next((g for g in region['gebiete'] if g['name'] == area['gebiet']), None)
        if gebiet is None:
            gebiet = {'name': area['gebiet'], 'untergebiete': []}
            region['gebiete'].append(gebiet)
        gebiet['untergebiete'].append({'name': area['untergebiet'], 'pfad': area['pfad']})
    (ziel / 'gebiete.json').write_text(
        json.dumps({'regionen': regionen}, ensure_ascii=False, indent=1), encoding='utf-8')

    teile = []
    for region in regionen:
        for gebiet in region['gebiete']:
            links = '\n'.join(
                '      <li><a href="%s/">%s<span>%s</span></a></li>'
                % (unter['pfad'], html.escape(unter['name']), html.escape(gebiet['name']))
                for unter in gebiet['untergebiete'])
            teile.append('  <h2>%s</h2>\n    <ul>\n%s\n    </ul>'
                         % (html.escape(region['name'] + ' › ' + gebiet['name']), links))
    (ziel / 'index.html').write_text(INDEX.replace('<!--INHALT-->', '\n'.join(teile)), encoding='utf-8')
    print('wrote %s' % (ziel / 'gebiete.json'))
    print('%d regions, %d areas' % (len(regionen), len(AREAS)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
