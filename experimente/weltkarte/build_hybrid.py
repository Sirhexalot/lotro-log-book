#!/usr/bin/env python3
"""Warp a drawn region map onto the terrain surface and blend both.

Phase 1 experiment on branch ``experiment/weltkarte``. The drawn region
map is not georeferenced; the transform comes from manual control points
(landmarks with known pixels and known game coordinates).
"""

from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageFilter

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_mosaik import (ORIGIN_NORTH, ORIGIN_WEST, TILE, UNIT_PER_TILE,  # noqa: E402
                          load_tiles, stand_dir)


def expand(path: str) -> Path:
    return Path(path).expanduser()


def solve(matrix: list[list[float]], vector: list[float]) -> list[float] | None:
    n = len(matrix)
    work = [matrix[i][:] + [vector[i]] for i in range(n)]
    for i in range(n):
        pivot = max(range(i, n), key=lambda row: abs(work[row][i]))
        work[i], work[pivot] = work[pivot], work[i]
        if abs(work[i][i]) < 1e-12:
            return None
        for row in range(i + 1, n):
            factor = work[row][i] / work[i][i]
            for col in range(i, n + 1):
                work[row][col] -= factor * work[i][col]
    result = [0.0] * n
    for i in range(n - 1, -1, -1):
        result[i] = (work[i][n] - sum(work[i][j] * result[j] for j in range(i + 1, n))) / work[i][i]
    return result


def fit_affine(points: list[dict]) -> tuple[list[float], list[float]]:
    rows = [[point["px"], point["py"], 1.0] for point in points]
    normal = [[sum(row[i] * row[j] for row in rows) for j in range(3)] for i in range(3)]
    lon = solve([row[:] for row in normal], [sum(row[i] * point["lon"] for row, point in zip(rows, points)) for i in range(3)])
    lat = solve([row[:] for row in normal], [sum(row[i] * point["lat"] for row, point in zip(rows, points)) for i in range(3)])
    if lon is None or lat is None:
        raise SystemExit("Control points are degenerate")
    return lon, lat


def residuals(points: list[dict], lon: list[float], lat: list[float]) -> list[dict]:
    result = []
    for point in points:
        predicted_lon = lon[0] * point["px"] + lon[1] * point["py"] + lon[2]
        predicted_lat = lat[0] * point["px"] + lat[1] * point["py"] + lat[2]
        result.append(
            {
                "label": point["label"],
                "residual": math.hypot(predicted_lon - point["lon"], predicted_lat - point["lat"]),
                "predicted": [predicted_lon, predicted_lat],
                "reference": [point["lon"], point["lat"]],
            }
        )
    return result


def main() -> None:
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", default="~/.cache/llb-weltkarte/report.json")
    parser.add_argument("--gelaende", default="~/.cache/llb-terrain/public")
    parser.add_argument("--bild", default="/Users/adrian/Developer/Lotro/lotro-log-book/Karten/268453619.png")
    parser.add_argument("--kontrollpunkte", default=str(here / "kontrollpunkte.json"))
    parser.add_argument("--ziel", default="~/.cache/llb-weltkarte")
    parser.add_argument("--blur", type=int, default=60)
    args = parser.parse_args()

    report = json.loads(expand(args.report).read_text(encoding="utf-8"))
    surface = report["surfaces"]["r2"]
    terrain = Image.open(expand(surface["path"])).convert("RGB")
    width, height = terrain.size
    lod = surface["lod"]
    x0, y0, x1, y1 = surface["bbox_tiles"]
    size = UNIT_PER_TILE * (2**lod)
    west = ORIGIN_WEST + x0 * size
    east = ORIGIN_WEST + (x1 + 1) * size
    north = ORIGIN_NORTH + (y1 + 1) * size
    south = ORIGIN_NORTH + y0 * size

    points = json.loads(expand(args.kontrollpunkte).read_text(encoding="utf-8"))["points"]
    lon, lat = fit_affine(points)
    res = residuals(points, lon, lat)
    worst = max(item["residual"] for item in res)
    print(f"affine lon={lon} lat={lat}")
    for item in res:
        print(f"  {item['label']:16s} residual {item['residual']:.2f}")

    # Inverse of the 2x2 linear part: pixel = inv * (game - offset).
    det = lon[0] * lat[1] - lon[1] * lat[0]
    if abs(det) < 1e-12:
        raise SystemExit("Affine transform is not invertible")
    inv = [[lat[1] / det, -lon[1] / det], [-lat[0] / det, lon[0] / det]]
    dx_lon = (east - west) / width
    dy_lat = (north - south) / height
    a = inv[0][0] * dx_lon
    b = -inv[0][1] * dy_lat
    c = inv[0][0] * (west - lon[2]) + inv[0][1] * (north - lat[2])
    d = inv[1][0] * dx_lon
    e = -inv[1][1] * dy_lat
    f = inv[1][0] * (west - lon[2]) + inv[1][1] * (north - lat[2])

    drawn = Image.open(expand(args.bild)).convert("RGB")
    warped = drawn.transform(
        (width, height),
        Image.AFFINE,
        (a, b, c, d, e, f),
        resample=Image.BILINEAR,
    )

    # Terrain coverage mask: white where a tile exists, black in the holes.
    mask = Image.new("L", (width, height), 0)
    for (y, x) in load_tiles(stand_dir(expand(args.gelaende)), 2, lod):
        mask.paste(255, ((x - x0) * TILE, (y - y0) * TILE, (x - x0 + 1) * TILE, (y - y0 + 1) * TILE))
    mask = mask.filter(ImageFilter.GaussianBlur(args.blur))

    hybrid = Image.composite(terrain, warped, mask)
    blend50 = Image.blend(warped, terrain, 0.5)

    target_dir = expand(args.ziel)
    target_dir.mkdir(parents=True, exist_ok=True)
    outputs = {
        "warped": target_dir / "r2_karte_gewarped.webp",
        "hybrid": target_dir / "r2_region_hybrid.webp",
        "blend50": target_dir / "r2_region_hybrid50.webp",
    }
    for image, path in ((warped, outputs["warped"]), (hybrid, outputs["hybrid"]), (blend50, outputs["blend50"])):
        image.save(path, "WEBP", quality=90, method=4)
        thumb = image.copy()
        thumb.thumbnail((1400, 1400), Image.LANCZOS)
        thumb.save(path.with_name(f"{path.stem}_thumb.webp"), "WEBP", quality=85, method=4)

    result = {
        "schema": 1,
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "parent_map": 268453619,
        "affine": {"lon": lon, "lat": lat},
        "worst_residual": worst,
        "points": res,
        "outputs": {key: str(path) for key, path in outputs.items()},
    }
    (target_dir / "hybrid_report.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"worst residual: {worst:.2f} game units")
    print(f"hybrid: {outputs['hybrid']}")
    print(f"report: {target_dir / 'hybrid_report.json'}")


if __name__ == "__main__":
    main()
