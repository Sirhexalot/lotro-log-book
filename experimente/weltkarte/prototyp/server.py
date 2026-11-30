#!/usr/bin/env python3
"""Serve the standalone area-zoom prototype (experiment only).

Routes:
  /                     prototype page
  /app.js, /app.css     prototype assets
  /data/areas.json      landscape areas with georeferenced frames
  /data/markers.json    positioned landmarks keyed by map id
  /karte/<id>           drawn map image for an area
  /gelaende/r<R>/<L>/<Y>_<X>.webp   terrain tile from the local cache

It does not touch the live application or its routes.
"""

from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

REGION_LABELS = {
    1: "Eriador",
    2: "Rhovanion",
    3: "Gondor",
    4: "Mordor",
    5: "Haradwaith",
    6: "Neue Region",
    14: "Tales of Yore",
}
TILE_PATTERN = re.compile(r"^/gelaende/r(\d+)/(\d+)/(\d+)_(\d+)\.webp$")
MAP_PATTERN = re.compile(r"^/karte/(\d+)$")


def expand(path: str) -> Path:
    return Path(path).expanduser()


def read_labels(path: Path) -> dict[int, str]:
    if not path.is_file():
        return {}
    root = ET.parse(path).getroot()
    labels: dict[int, str] = {}
    for label in root.findall("label"):
        try:
            labels[int(label.get("key"))] = label.get("value")
        except (TypeError, ValueError):
            continue
    return labels


def build_areas(maps_path: Path, labels_path: Path) -> list[dict]:
    maps = json.loads(maps_path.read_text(encoding="utf-8"))
    labels = read_labels(labels_path)
    areas = []
    for entry in maps:
        if not entry.get("bounds") or entry.get("tier") not in (2, 3):
            continue
        identifier = int(entry["id"])
        areas.append(
            {
                "id": identifier,
                "name": labels.get(identifier) or entry.get("name") or str(identifier),
                "name_en": entry.get("name") or "",
                "region": int(entry["region"]),
                "region_label": REGION_LABELS.get(int(entry["region"]), f"Region {entry['region']}"),
                "tier": int(entry["tier"]),
                "west": float(entry["west"]),
                "east": float(entry["east"]),
                "south": float(entry["south"]),
                "north": float(entry["north"]),
                "bild": entry.get("bild") or "",
            }
        )
    areas.sort(key=lambda area: (area["region"], area["name"].casefold()))
    return areas


def build_markers(landmarks_path: Path, area_ids: set[int]) -> list[dict]:
    landmarks = json.loads(landmarks_path.read_text(encoding="utf-8"))["landmarken"]
    markers = []
    for identifier, entry in landmarks.items():
        if entry.get("map") not in area_ids:
            continue
        if entry.get("lat") is None or entry.get("lon") is None:
            continue
        name = entry.get("name", {}).get("de") or entry.get("name", {}).get("en")
        if not name:
            continue
        markers.append(
            {
                "id": identifier,
                "name": name,
                "map": entry["map"],
                "lat": entry["lat"],
                "lon": entry["lon"],
            }
        )
    markers.sort(key=lambda marker: marker["name"].casefold())
    return markers


class Handler(BaseHTTPRequestHandler):
    server_version = "WeltkartePrototyp/0.1"

    def __init__(self, *args, **kwargs):
        self.prototyp = kwargs.pop("prototyp")
        self.terrain = kwargs.pop("terrain")
        self.images = kwargs.pop("images")
        self.areas = kwargs.pop("areas")
        self.markers = kwargs.pop("markers")
        self.maps = kwargs.pop("maps")
        super().__init__(*args, **kwargs)

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path in ("/", "/prototyp.html"):
            self.send_file(self.prototyp / "index.html", "text/html; charset=utf-8")
            return
        if path == "/app.js":
            self.send_file(self.prototyp / "app.js", "text/javascript; charset=utf-8")
            return
        if path == "/app.css":
            self.send_file(self.prototyp / "app.css", "text/css; charset=utf-8")
            return
        if path == "/data/areas.json":
            self.send_json(self.areas)
            return
        if path == "/data/markers.json":
            self.send_json(self.markers)
            return

        match = MAP_PATTERN.match(path)
        if match:
            identifier = int(match.group(1))
            entry = self.maps.get(identifier)
            if not entry:
                self.send_error(404)
                return
            candidates = [
                self.images / "webp" / "de" / f"{identifier}.webp",
                self.images / "Karten" / entry.get("bild", ""),
                self.images / "Karten_en" / entry.get("bild", ""),
            ]
            for candidate in candidates:
                if candidate.is_file():
                    content_type = "image/webp" if candidate.suffix.lower() == ".webp" else "image/png"
                    self.send_file(candidate, content_type, cache=True)
                    return
            self.send_error(404)
            return

        match = TILE_PATTERN.match(path)
        if match:
            region, lod, y, x = (int(value) for value in match.groups())
            tile = self.terrain / f"r{region}" / str(lod) / f"{y}_{x}.webp"
            if tile.is_file():
                self.send_file(tile, "image/webp", cache=True)
            else:
                self.send_error(404)
            return

        self.send_error(404)

    def send_json(self, payload: object) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path: Path, content_type: str, cache: bool = False) -> None:
        if not path.is_file():
            self.send_error(404)
            return
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=3600" if cache else "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args) -> None:
        if args and str(args[0]).startswith("GET /gelaende/"):
            return
        super().log_message(fmt, *args)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8820)
    parser.add_argument("--karten", default="/Users/adrian/Developer/Lotro/lotro-log-book/daten/karten.json")
    parser.add_argument("--landmarken", default="/Users/adrian/Developer/Lotro/lotro-log-book/daten/landmarken.json")
    parser.add_argument("--labels", default="/Users/adrian/Developer/Lotro/companion/lotro-data/lore/labels/de/parchmentMaps.xml")
    parser.add_argument("--bilder", default="/Users/adrian/Developer/Lotro/lotro-log-book")
    parser.add_argument("--gelaende", default="~/.cache/llb-terrain/public/413a712f64bb")
    parser.add_argument("--prototyp", default=str(Path(__file__).resolve().parent))
    args = parser.parse_args()

    maps_list = json.loads(expand(args.karten).read_text(encoding="utf-8"))
    maps = {int(entry["id"]): entry for entry in maps_list}
    areas = build_areas(expand(args.karten), expand(args.labels))
    markers = build_markers(expand(args.landmarken), {area["id"] for area in areas})

    handler = lambda *handler_args, **handler_kwargs: Handler(  # noqa: E731
        *handler_args,
        prototyp=expand(args.prototyp),
        terrain=expand(args.gelaende),
        images=expand(args.bilder),
        areas=areas,
        markers=markers,
        maps=maps,
        **handler_kwargs,
    )
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    print(f"prototype: http://127.0.0.1:{args.port}/", flush=True)
    print(f"areas: {len(areas)}, markers: {len(markers)}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
