#!/usr/bin/env python3
"""Build a standalone area-zoom prototype: drawn map fades into terrain.

Phase 1 experiment on branch ``experiment/weltkarte``. It writes only to
the cache and does not touch the live map application.
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

from PIL import Image

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_ausschnitt import stand_dir, terrain_canvas  # noqa: E402

AREA_ID = 268448419  # East Rohan: Norcrofts
LANDMARKS = [
    ("7002E281", "Elthengels"),
    ("7002E2A2", "Stadt des Waldmeisters"),
]


def expand(path: str) -> Path:
    return Path(path).expanduser()


def build_page(width: int, height: int, markers: list[dict]) -> str:
    marker_json = json.dumps(markers, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Norhofen — Gebietszoom-Prototyp</title>
<style>
  :root {{ color-scheme: dark; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: #17140f; color: #ece2cf;
         font-family: system-ui, -apple-system, "Segoe UI", sans-serif; }}
  header {{ display: flex; align-items: center; justify-content: space-between; gap: 12px;
            padding: 12px 16px; border-bottom: 1px solid #3a3226; }}
  header strong {{ display: block; font-size: 1.05rem; }}
  header span {{ color: #b9a98c; font-size: .85rem; }}
  .controls {{ display: flex; gap: 6px; flex-wrap: wrap; }}
  button {{ appearance: none; border: 1px solid #5a4c38; background: #241f17; color: #ece2cf;
            border-radius: 6px; padding: 7px 12px; font: inherit; cursor: pointer; }}
  button:hover {{ background: #332b1f; }}
  #stage {{ position: relative; height: calc(100vh - 110px); min-height: 360px;
            overflow: hidden; background: #0c0a07; cursor: grab; touch-action: none; }}
  #stage:active {{ cursor: grabbing; }}
  #world {{ position: absolute; left: 0; top: 0; transform-origin: 0 0; will-change: transform; }}
  #world img {{ position: absolute; inset: 0; width: 100%; height: 100%; display: block;
                user-select: none; -webkit-user-drag: none; }}
  #terrain {{ z-index: 1; }}
  #drawn {{ z-index: 2; transition: opacity 90ms linear; }}
  #markers {{ position: absolute; inset: 0; pointer-events: none; z-index: 3; }}
  .marker {{ position: absolute; left: 0; top: 0; pointer-events: auto; }}
  .marker .dot {{ width: 12px; height: 12px; margin: -6px 0 0 -6px; border-radius: 50%;
                  background: #e8c86a; border: 2px solid #2a2115; box-shadow: 0 0 0 2px #e8c86a55; }}
  .marker .label {{ position: absolute; left: 10px; top: -10px; white-space: nowrap;
                    background: #17140fe6; border: 1px solid #5a4c38; border-radius: 4px;
                    padding: 2px 6px; font-size: .78rem; }}
  #hud {{ position: absolute; left: 12px; bottom: 12px; display: flex; gap: 10px;
          background: #17140fe6; border: 1px solid #3a3226; border-radius: 6px;
          padding: 6px 10px; font-size: .85rem; color: #b9a98c; }}
  #hud b {{ color: #ece2cf; font-weight: 500; }}
  .note {{ margin: 0; padding: 8px 16px 12px; color: #8f8068; font-size: .8rem; }}
  @media (max-width: 640px) {{
    header {{ align-items: flex-start; flex-direction: column; }}
    #stage {{ height: calc(100vh - 150px); }}
  }}
</style>
</head>
<body>
  <header>
    <div><strong>Die Norhofen</strong><span>Gebietszoom-Prototyp · Karte blendet ins Gelände</span></div>
    <div class="controls">
      <button data-act="fit">Einpassen</button>
      <button data-act="map">Karte</button>
      <button data-act="terrain">Gelände</button>
    </div>
  </header>
  <div id="stage">
    <div id="world">
      <img id="terrain" src="norcrofts_gelaende_lod0.webp" alt="">
      <img id="drawn" src="norcrofts_karte.webp" alt="">
    </div>
    <div id="markers"></div>
    <div id="hud"><span><b id="mode">Karte</b></span><span id="zoom">1.0×</span></div>
  </div>
  <p class="note">Gezeichnete Gebietskarte und Gelände liegen im selben georeferenzierten Rahmen.
  Marker stammen aus echten Spielkoordinaten. Keine Verbindung zur Live-Karte.</p>
<script>
const stage = document.getElementById('stage');
const world = document.getElementById('world');
const terrain = document.getElementById('terrain');
const drawn = document.getElementById('drawn');
const markerBox = document.getElementById('markers');
const modeEl = document.getElementById('mode');
const zoomEl = document.getElementById('zoom');
const markers = {marker_json}.map((entry) => {{
  const el = document.createElement('div');
  el.className = 'marker';
  el.innerHTML = '<div class="dot"></div><div class="label"></div>';
  el.querySelector('.label').textContent = entry.name;
  el.title = entry.name;
  markerBox.appendChild(el);
  return {{ ...entry, el }};
}});
let W = {width}, H = {height};
let scale = 1, minScale = 1, maxScale = 1, x = 0, y = 0;
const clamp = (value, low, high) => Math.min(high, Math.max(low, value));
function apply() {{
  world.style.transform = `translate(${{x}}px, ${{y}}px) scale(${{scale}})`;
  const z = scale / minScale;
  const t = clamp((z - 1.4) / 1.2, 0, 1);
  drawn.style.opacity = 1 - t;
  modeEl.textContent = t <= 0.01 ? 'Karte' : t >= 0.99 ? 'Gelände' : 'Übergang';
  zoomEl.textContent = z.toFixed(1) + '×';
  for (const marker of markers) {{
    const sx = x + W * scale * marker.x;
    const sy = y + H * scale * marker.y;
    marker.el.style.transform = `translate(${{sx}}px, ${{sy}}px)`;
    marker.el.style.display = (sx < -60 || sy < -40 || sx > stage.clientWidth + 60 || sy > stage.clientHeight + 40) ? 'none' : 'block';
  }}
}}
function fit() {{
  const sw = stage.clientWidth, sh = stage.clientHeight;
  minScale = Math.min(sw / W, sh / H);
  maxScale = minScale * 8;
  scale = minScale;
  x = (sw - W * scale) / 2;
  y = (sh - H * scale) / 2;
  apply();
}}
function zoomTo(z) {{
  const sw = stage.clientWidth, sh = stage.clientHeight;
  const wx = (sw / 2 - x) / scale;
  const wy = (sh / 2 - y) / scale;
  scale = clamp(minScale * z, minScale, maxScale);
  x = sw / 2 - wx * scale;
  y = sh / 2 - wy * scale;
  apply();
}}
stage.addEventListener('wheel', (event) => {{
  event.preventDefault();
  const rect = stage.getBoundingClientRect();
  const mx = event.clientX - rect.left, my = event.clientY - rect.top;
  const wx = (mx - x) / scale, wy = (my - y) / scale;
  const next = clamp(scale * (event.deltaY < 0 ? 1.18 : 1 / 1.18), minScale, maxScale);
  x = mx - wx * next;
  y = my - wy * next;
  scale = next;
  apply();
}}, {{ passive: false }});
let drag = null;
stage.addEventListener('pointerdown', (event) => {{
  if (event.target.closest('.marker')) return;
  drag = {{ x: event.clientX - x, y: event.clientY - y }};
  stage.setPointerCapture(event.pointerId);
}});
stage.addEventListener('pointermove', (event) => {{
  if (!drag) return;
  x = event.clientX - drag.x;
  y = event.clientY - drag.y;
  apply();
}});
stage.addEventListener('pointerup', () => {{ drag = null; }});
stage.addEventListener('pointercancel', () => {{ drag = null; }});
stage.addEventListener('dblclick', fit);
document.querySelector('[data-act="fit"]').addEventListener('click', fit);
document.querySelector('[data-act="map"]').addEventListener('click', () => zoomTo(1));
document.querySelector('[data-act="terrain"]').addEventListener('click', () => zoomTo(3.2));
window.addEventListener('resize', () => {{ if (scale / minScale < 1.02) fit(); }});
terrain.addEventListener('load', () => {{
  W = terrain.naturalWidth || W;
  H = terrain.naturalHeight || H;
  world.style.width = W + 'px';
  world.style.height = H + 'px';
  fit();
}});
if (terrain.complete) {{
  W = terrain.naturalWidth || W;
  H = terrain.naturalHeight || H;
  world.style.width = W + 'px';
  world.style.height = H + 'px';
  fit();
}}
</script>
</body>
</html>
"""


def main() -> None:
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--karten", default="/Users/adrian/Developer/Lotro/lotro-log-book/daten/karten.json")
    parser.add_argument("--landmarken", default="/Users/adrian/Developer/Lotro/lotro-log-book/daten/landmarken.json")
    parser.add_argument("--gelaende", default="~/.cache/llb-terrain/public")
    parser.add_argument("--ziel", default="~/.cache/llb-weltkarte")
    args = parser.parse_args()

    maps = {int(entry["id"]): entry for entry in json.loads(expand(args.karten).read_text(encoding="utf-8"))}
    source = maps[AREA_ID]
    target_dir = expand(args.ziel)
    target_dir.mkdir(parents=True, exist_ok=True)

    terrain, used, cells = terrain_canvas(stand_dir(expand(args.gelaende)), source["region"], source, 0)
    terrain_path = target_dir / "norcrofts_gelaende_lod0.webp"
    terrain.save(terrain_path, "WEBP", quality=85, method=4)
    print(f"terrain: {terrain_path} ({terrain.size[0]}x{terrain.size[1]}, {terrain_path.stat().st_size / 1e6:.1f} MB, {used}/{cells} tiles)")

    landmarks = json.loads(expand(args.landmarken).read_text(encoding="utf-8"))["landmarken"]
    markers = []
    for identifier, fallback in LANDMARKS:
        entry = landmarks.get(identifier)
        if not entry:
            print(f"missing landmark {identifier} ({fallback})")
            continue
        name = entry.get("name", {}).get("de") or fallback
        x = (entry["lon"] - source["west"]) / (source["east"] - source["west"])
        y = (source["north"] - entry["lat"]) / (source["north"] - source["south"])
        markers.append({"name": name, "x": x, "y": y})
        print(f"marker: {name} at {x:.3f}/{y:.3f}")

    page = build_page(terrain.size[0], terrain.size[1], markers)
    page_path = target_dir / "prototyp.html"
    page_path.write_text(page, encoding="utf-8")
    print(f"prototype: {page_path}")


if __name__ == "__main__":
    main()
