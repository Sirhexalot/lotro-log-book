#!/usr/bin/env python3
"""Build continuous region mosaics from the local client terrain cache.

Phase 1 experiment on branch ``experiment/weltkarte``. It reads the
existing tile pyramids and writes only to the cache. It does not touch
the live map application, its routes, data or images.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from PIL import Image

TILE = 200
ORIGIN_WEST = -146.8
ORIGIN_NORTH = -124.4
UNIT_PER_TILE = 0.8


def expand(path: str) -> Path:
    return Path(path).expanduser()


def stand_dir(path: Path) -> Path:
    """Accept the terrain cache root or a concrete stand directory."""
    if (path / "r1").is_dir():
        return path
    manifest = path / "manifest.json"
    if manifest.is_file():
        version = json.loads(manifest.read_text(encoding="utf-8"))["version"]
        candidate = path / version
        if candidate.is_dir():
            return candidate
    raise SystemExit(f"Terrain stand not found: {path}")


def load_tiles(root: Path, region: int, lod: int) -> dict[tuple[int, int], Path]:
    folder = root / f"r{region}" / str(lod)
    tiles: dict[tuple[int, int], Path] = {}
    if not folder.is_dir():
        return tiles
    for entry in folder.iterdir():
        if entry.suffix.lower() != ".webp":
            continue
        y, x = entry.stem.split("_")
        tiles[(int(y), int(x))] = entry
    return tiles


def union_keys(tiles: Iterable[dict[tuple[int, int], Path]]) -> set[tuple[int, int]]:
    keys: set[tuple[int, int]] = set()
    for group in tiles:
        keys |= set(group)
    return keys


def build_surface(
    root: Path,
    regions: list[int],
    priority: list[int],
    lod: int,
    target: Path,
) -> dict:
    by_region = {region: load_tiles(root, region, lod) for region in regions}
    missing = [region for region, tiles in by_region.items() if not tiles]
    if missing:
        raise SystemExit(f"No LOD {lod} tiles for region(s): {missing}")

    keys = union_keys(by_region.values())
    ys = [key[0] for key in keys]
    xs = [key[1] for key in keys]
    y0, y1 = min(ys), max(ys)
    x0, x1 = min(xs), max(xs)
    width = (x1 - x0 + 1) * TILE
    height = (y1 - y0 + 1) * TILE
    canvas = Image.new("RGB", (width, height), (0, 0, 0))

    pasted: dict[int, int] = {}
    for region in priority:
        for (y, x), path in by_region[region].items():
            with Image.open(path) as tile:
                canvas.paste(tile.convert("RGB"), ((x - x0) * TILE, (y - y0) * TILE))
            pasted[region] = pasted.get(region, 0) + 1

    target.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(target, "WEBP", quality=90, method=4)
    thumb = canvas.copy()
    thumb.thumbnail((1400, 1400), Image.LANCZOS)
    thumb_path = target.with_name(f"{target.stem}_thumb.webp")
    thumb.save(thumb_path, "WEBP", quality=85, method=4)

    bbox_cells = (x1 - x0 + 1) * (y1 - y0 + 1)
    return {
        "lod": lod,
        "path": str(target),
        "thumb": str(thumb_path),
        "image_size": [width, height],
        "bbox_tiles": [x0, y0, x1, y1],
        "tile_cells": len(keys),
        "bbox_cells": bbox_cells,
        "fill_bbox_pct": 100.0 * len(keys) / bbox_cells,
        "tiles_by_region": {str(region): count for region, count in sorted(pasted.items())},
        "file_bytes": target.stat().st_size,
    }


def unit_cells(tiles: dict[tuple[int, int], Path], lod: int) -> set[tuple[int, int]]:
    size = UNIT_PER_TILE * (2**lod)
    cells: set[tuple[int, int]] = set()
    for y, x in tiles:
        cells.add(
            (
                math.floor(ORIGIN_WEST + x * size),
                math.floor(ORIGIN_NORTH + y * size),
            )
        )
    return cells


def mapped_cells(maps: list[dict], regions: set[int], max_tier: int = 3) -> set[tuple[int, int]]:
    cells: set[tuple[int, int]] = set()
    for entry in maps:
        if entry.get("region") not in regions:
            continue
        if not entry.get("bounds"):
            continue
        if entry.get("tier", 99) > max_tier:
            continue
        for x in range(math.floor(entry["west"]), math.ceil(entry["east"]) + 1):
            for y in range(math.floor(entry["south"]), math.ceil(entry["north"]) + 1):
                cells.add((x, y))
    return cells


def add_coverage(stats: dict, root: Path, regions: list[int], maps: list[dict]) -> None:
    base_tiles = [load_tiles(root, region, 0) for region in regions]
    terrain = set()
    for tiles in base_tiles:
        terrain |= unit_cells(tiles, 0)
    mapped = mapped_cells(maps, set(regions))
    covered = terrain & mapped
    stats["mapped_cells"] = len(mapped)
    stats["covered_cells"] = len(covered)
    stats["covered_pct"] = 100.0 * len(covered) / len(mapped) if mapped else 0.0


def write_preview(target: Path, surfaces: list[dict], report: dict) -> None:
    cards = []
    for surface in surfaces:
        stats = report["surfaces"][surface["key"]]
        width, height = stats["image_size"]
        cards.append(
            f"""
      <section>
        <h2>{html.escape(surface['label'])}</h2>
        <p class="meta">{width} × {height} px · {stats['fill_bbox_pct']:.1f}% of the bounding box ·
        {stats['covered_pct']:.1f}% of the mapped landscape · {stats['file_bytes'] / 1e6:.1f} MB</p>
        <div class="viewer"><img src="{html.escape(Path(stats['path']).name)}" alt="{html.escape(surface['label'])}"></div>
        <p class="hint">Drag to pan, wheel to zoom, double-click to reset.</p>
      </section>"""
        )

    document = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>World-map mosaic experiment</title>
<style>
  :root {{ color-scheme: dark; }}
  body {{ margin: 0; padding: 24px; background: #17140f; color: #ece2cf;
         font-family: system-ui, -apple-system, "Segoe UI", sans-serif; }}
  h1 {{ font-size: 1.4rem; margin: 0 0 4px; }}
  .lead {{ margin: 0 0 24px; color: #b9a98c; }}
  section {{ margin: 0 0 32px; }}
  h2 {{ font-size: 1.1rem; margin: 0 0 4px; }}
  .meta {{ margin: 0 0 8px; color: #b9a98c; font-size: .9rem; }}
  .viewer {{ position: relative; height: 70vh; overflow: hidden; background: #0c0a07;
             border: 1px solid #3a3226; border-radius: 8px; cursor: grab; touch-action: none; }}
  .viewer:active {{ cursor: grabbing; }}
  .viewer img {{ position: absolute; left: 0; top: 0; max-width: none; transform-origin: 0 0;
                 user-select: none; -webkit-user-drag: none; }}
  .hint {{ margin: 6px 0 0; color: #8f8068; font-size: .85rem; }}
</style>
</head>
<body>
  <h1>World-map mosaic experiment</h1>
  <p class="lead">Phase 1 · terrain from the own client cache · not connected to the live map</p>
{''.join(cards)}
<script>
document.querySelectorAll('.viewer').forEach((viewer) => {{
  const image = viewer.querySelector('img');
  let scale = 1, x = 0, y = 0, drag = null;
  const apply = () => {{ image.style.transform = `translate(${{x}}px, ${{y}}px) scale(${{scale}})`; }};
  viewer.addEventListener('wheel', (event) => {{
    event.preventDefault();
    const factor = event.deltaY < 0 ? 1.15 : 1 / 1.15;
    scale = Math.min(12, Math.max(0.15, scale * factor));
    apply();
  }}, {{ passive: false }});
  viewer.addEventListener('pointerdown', (event) => {{
    drag = {{ x: event.clientX - x, y: event.clientY - y }};
    viewer.setPointerCapture(event.pointerId);
  }});
  viewer.addEventListener('pointermove', (event) => {{
    if (!drag) return;
    x = event.clientX - drag.x;
    y = event.clientY - drag.y;
    apply();
  }});
  viewer.addEventListener('pointerup', () => {{ drag = null; }});
  viewer.addEventListener('pointercancel', () => {{ drag = null; }});
  viewer.addEventListener('dblclick', () => {{ scale = 1; x = 0; y = 0; apply(); }});
}});
</script>
</body>
</html>
"""
    target.write_text(document, encoding="utf-8")


def main() -> None:
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--karten", default="/Users/adrian/Developer/Lotro/lotro-log-book/daten/karten.json")
    parser.add_argument("--gelaende", default="~/.cache/llb-terrain/public")
    parser.add_argument("--ziel", default="~/.cache/llb-weltkarte")
    parser.add_argument("--platzierung", default=str(here / "platzierung.json"))
    parser.add_argument("--lod", type=int, default=None)
    args = parser.parse_args()

    placement = json.loads(expand(args.platzierung).read_text(encoding="utf-8"))
    lod = args.lod if args.lod is not None else int(placement.get("lod", 4))
    source = stand_dir(expand(args.gelaende))
    target_dir = expand(args.ziel)
    maps = json.loads(expand(args.karten).read_text(encoding="utf-8"))

    if not source.is_dir():
        raise SystemExit(f"Terrain cache not found: {source}")
    if not isinstance(maps, list):
        raise SystemExit("Expected a list of maps in --karten")

    report = {
        "schema": 1,
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": str(source),
        "karten": str(expand(args.karten)),
        "lod": lod,
        "surfaces": {},
        "unplaced": placement.get("unplaced", []),
    }

    surfaces = placement["surfaces"]
    for surface in surfaces:
        target = target_dir / f"{surface['key']}_lod{lod}.webp"
        stats = build_surface(source, surface["regions"], surface["priority"], lod, target)
        add_coverage(stats, source, surface["regions"], maps)
        stats["label"] = surface["label"]
        stats["note"] = surface.get("note", "")
        report["surfaces"][surface["key"]] = stats
        print(
            f"{surface['key']}: {stats['image_size'][0]}x{stats['image_size'][1]} px, "
            f"{stats['fill_bbox_pct']:.1f}% bbox, {stats['covered_pct']:.1f}% mapped, "
            f"{stats['file_bytes'] / 1e6:.1f} MB"
        )

    target_dir.mkdir(parents=True, exist_ok=True)
    (target_dir / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    write_preview(target_dir / "vorschau.html", surfaces, report)
    print(f"report: {target_dir / 'report.json'}")
    print(f"preview: {target_dir / 'vorschau.html'}")


if __name__ == "__main__":
    main()
