#!/usr/bin/env python3
"""Build area-level terrain surfaces and drawn-map/terrain blends.

Phase 1 experiment on branch ``experiment/weltkarte``. Area maps are
georeferenced, so the drawn map and the terrain share one frame. The
script writes only to the cache.
"""

from __future__ import annotations

import argparse
import html
import json
import math
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_mosaik import (  # noqa: E402
    ORIGIN_NORTH,
    ORIGIN_WEST,
    TILE,
    UNIT_PER_TILE,
    load_tiles,
    stand_dir,
    unit_cells,
)

# Dense, well-covered examples from two different coordinate regions.
AREAS = [
    {"key": "norcrofts", "id": 268448419, "label": "Die Norhofen (Ost-Rohan)"},
    {"key": "breeland", "id": 268437653, "label": "Breeland"},
]


def expand(path: str) -> Path:
    return Path(path).expanduser()


def map_image(root: Path, image_name: str) -> Path:
    for candidate in (root / "Karten" / image_name, root / "Karten_en" / image_name):
        if candidate.is_file():
            return candidate
    raise SystemExit(f"Drawn map image not found: {image_name}")


def terrain_canvas(
    cache: Path,
    region: int,
    frame: dict,
    lod: int,
) -> tuple[Image.Image, int, int]:
    west, east = frame["west"], frame["east"]
    south, north = frame["south"], frame["north"]
    size = UNIT_PER_TILE * (2**lod)
    width = max(1, round((east - west) / size * TILE))
    height = max(1, round((north - south) / size * TILE))
    canvas = Image.new("RGB", (width, height), (0, 0, 0))

    tiles = load_tiles(cache, region, lod)
    tx0 = math.floor((west - ORIGIN_WEST) / size)
    tx1 = math.ceil((east - ORIGIN_WEST) / size)
    ty0 = math.floor((south - ORIGIN_NORTH) / size)
    ty1 = math.ceil((north - ORIGIN_NORTH) / size)
    used = 0
    cells = 0
    for y in range(ty0, ty1):
        for x in range(tx0, tx1):
            cells += 1
            path = tiles.get((y, x))
            if path is None:
                continue
            tile_west = ORIGIN_WEST + x * size
            tile_north = ORIGIN_NORTH + (y + 1) * size
            px = round((tile_west - west) / size * TILE)
            py = round((north - tile_north) / size * TILE)
            with Image.open(path) as tile:
                canvas.paste(tile.convert("RGB"), (px, py))
            used += 1
    return canvas, used, cells


def frame_coverage(cache: Path, region: int, frame: dict) -> tuple[int, int]:
    tiles = load_tiles(cache, region, 0)
    terrain = unit_cells(tiles, 0)
    cells = set()
    for x in range(math.floor(frame["west"]), math.ceil(frame["east"]) + 1):
        for y in range(math.floor(frame["south"]), math.ceil(frame["north"]) + 1):
            cells.add((x, y))
    return len(terrain & cells), len(cells)


def save(image: Image.Image, target: Path) -> None:
    image.save(target, "WEBP", quality=90, method=4)
    thumb = image.copy()
    thumb.thumbnail((1400, 1400), Image.LANCZOS)
    thumb.save(target.with_name(f"{target.stem}_thumb.webp"), "WEBP", quality=85, method=4)


def write_preview(target: Path, entries: list[dict]) -> None:
    cards = []
    for entry in entries:
        stats = entry["stats"]
        cards.append(
            f"""
      <section>
        <h2>{html.escape(entry['label'])}</h2>
        <p class="meta">{stats['image_size'][0]} × {stats['image_size'][1]} px ·
        {stats['covered_pct']:.1f}% of the frame covered by terrain · LOD {stats['lod']}</p>
        <div class="triptych">
          <figure><img src="{html.escape(Path(stats['drawn']).name)}" alt="drawn map"><figcaption>gezeichnete Karte</figcaption></figure>
          <figure><img src="{html.escape(Path(stats['terrain']).name)}" alt="terrain"><figcaption>Gelände</figcaption></figure>
          <figure><img src="{html.escape(Path(stats['blend']).name)}" alt="blend"><figcaption>50 % Überlagerung</figcaption></figure>
        </div>
      </section>"""
        )
    document = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Area surface experiment</title>
<style>
  :root {{ color-scheme: dark; }}
  body {{ margin: 0; padding: 24px; background: #17140f; color: #ece2cf;
         font-family: system-ui, -apple-system, "Segoe UI", sans-serif; }}
  h1 {{ font-size: 1.4rem; margin: 0 0 4px; }}
  .lead {{ margin: 0 0 24px; color: #b9a98c; }}
  section {{ margin: 0 0 32px; }}
  h2 {{ font-size: 1.1rem; margin: 0 0 4px; }}
  .meta {{ margin: 0 0 8px; color: #b9a98c; font-size: .9rem; }}
  .triptych {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }}
  .triptych figure {{ margin: 0; }}
  .triptych img {{ width: 100%; height: auto; display: block; border: 1px solid #3a3226; border-radius: 4px; }}
  figcaption {{ margin-top: 4px; color: #8f8068; font-size: .8rem; }}
  @media (max-width: 900px) {{ .triptych {{ grid-template-columns: 1fr; }} }}
</style>
</head>
<body>
  <h1>Area surface experiment</h1>
  <p class="lead">Drawn area map, terrain and 50 % overlay at the same georeferenced frame.</p>
{''.join(cards)}
</body>
</html>
"""
    target.write_text(document, encoding="utf-8")


def main() -> None:
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--karten", default="/Users/adrian/Developer/Lotro/lotro-log-book/daten/karten.json")
    parser.add_argument("--gelaende", default="~/.cache/llb-terrain/public")
    parser.add_argument("--bilder", default="/Users/adrian/Developer/Lotro/lotro-log-book")
    parser.add_argument("--ziel", default="~/.cache/llb-weltkarte")
    parser.add_argument("--lod", type=int, default=2)
    args = parser.parse_args()

    maps = {int(entry["id"]): entry for entry in json.loads(expand(args.karten).read_text(encoding="utf-8"))}
    cache = stand_dir(expand(args.gelaende))
    image_root = expand(args.bilder)
    target_dir = expand(args.ziel)
    target_dir.mkdir(parents=True, exist_ok=True)

    report = {
        "schema": 1,
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "lod": args.lod,
        "areas": {},
    }
    entries = []
    for area in AREAS:
        source = maps.get(area["id"])
        if source is None or not source.get("bounds"):
            raise SystemExit(f"Map {area['id']} has no georeferenced frame")
        lod = args.lod
        terrain, used, cells = terrain_canvas(cache, source["region"], source, lod)
        drawn = Image.open(map_image(image_root, source["bild"])).convert("RGB")
        drawn = drawn.resize(terrain.size, Image.LANCZOS)
        blend = Image.blend(drawn, terrain, 0.5)

        paths = {
            "drawn": target_dir / f"{area['key']}_karte.webp",
            "terrain": target_dir / f"{area['key']}_gelaende.webp",
            "blend": target_dir / f"{area['key']}_hybrid.webp",
        }
        save(drawn, paths["drawn"])
        save(terrain, paths["terrain"])
        save(blend, paths["blend"])

        covered, frame_cells = frame_coverage(cache, source["region"], source)
        stats = {
            "id": area["id"],
            "label": area["label"],
            "lod": lod,
            "image_size": list(terrain.size),
            "tiles_used": used,
            "tile_cells": cells,
            "fill_tiles_pct": 100.0 * used / cells if cells else 0.0,
            "mapped_cells": frame_cells,
            "covered_cells": covered,
            "covered_pct": 100.0 * covered / frame_cells if frame_cells else 0.0,
            "drawn": str(paths["drawn"]),
            "terrain": str(paths["terrain"]),
            "blend": str(paths["blend"]),
        }
        report["areas"][area["key"]] = stats
        entries.append({"label": area["label"], "stats": stats})
        print(
            f"{area['key']}: {terrain.size[0]}x{terrain.size[1]} px, "
            f"{used}/{cells} tiles, {stats['covered_pct']:.1f}% frame covered"
        )

    (target_dir / "ausschnitt_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    write_preview(target_dir / "vorschau_ausschnitt.html", entries)
    print(f"report: {target_dir / 'ausschnitt_report.json'}")
    print(f"preview: {target_dir / 'vorschau_ausschnitt.html'}")


if __name__ == "__main__":
    main()
