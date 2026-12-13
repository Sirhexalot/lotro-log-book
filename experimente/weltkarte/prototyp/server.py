#!/usr/bin/env python3
"""Serve the standalone area-zoom prototypes (experiment only).

Routes:
  /                     area zoom prototype
  /aufgaben             area zoom prototype with quest and deed layers
  /app.js, /app.css     shared prototype assets
  /aufgaben.js, /aufgaben.css
  /data/areas.json      landscape areas with georeferenced frames
  /data/markers.json    positioned landmarks keyed by map id
  /data/counts.json     quest/deed counts per area
  /data/area/<id>       compact quests and deeds for one area
  /data/find/<id>       lookup a quest or deed id to its area
  /karte/<id>           drawn map image for an area
  /gelaende/r<R>/<L>/<Y>_<X>.webp   terrain tile from the local cache

It does not touch the live application or its routes.
"""

from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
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
WORLD_ROOTS = {
    268437557: "Eriador",
    268453619: "Rhovanion",
    268453621: "Rohan",
    268450901: "Gondor",
    268453620: "Mordor",
    268454369: "Haradwaith",
}
WORLD_ORDER = [268437557, 268453619, 268453621, 268450901, 268453620, 268454369]
TILE_PATTERN = re.compile(r"^/gelaende/r(\d+)/(\d+)/(\d+)_(\d+)\.webp$")
MAP_PATTERN = re.compile(r"^/karte/(\d+)$")
AREA_DATA_PATTERN = re.compile(r"^/data/area/(\d+)$")
FIND_PATTERN = re.compile(r"^/data/find/([0-9A-Fa-f]+)$")
SHARD_PREFIX = re.compile(r"^window\.MQL_GEBIETS_DATEN\s*=\s*")
QUEST_FIELDS = ("i", "n", "l", "a", "z", "gt", "t")
DEED_FIELDS = ("i", "n", "l", "z", "t")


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
        name = labels.get(identifier) or entry.get("name") or ""
        if not name or name == str(identifier) or re.match(r"^(Karte|Map|Carte)\s+\d+$", name):
            continue
        areas.append(
            {
                "id": identifier,
                "name": name,
                "name_en": entry.get("name") or "",
                "region": int(entry["region"]),
                "region_label": REGION_LABELS.get(int(entry["region"]), f"Region {entry['region']}"),
                "tier": int(entry["tier"]),
                "west": float(entry["west"]),
                "east": float(entry["east"]),
                "south": float(entry["south"]),
                "north": float(entry["north"]),
                "parent": int(entry.get("eltern") or 0),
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


def read_shard(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    text = SHARD_PREFIX.sub("", text).strip()
    if text.endswith(";"):
        text = text[:-1]
    return json.loads(text)


def compact(entry: dict, fields: tuple[str, ...]) -> dict:
    return {field: entry[field] for field in fields if field in entry}


def load_catalogue(path: Path) -> dict[str, dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = data.get("quests") or data.get("taten") or []
    return {str(row.get("i", "")).upper(): row for row in rows if row.get("i")}


def enrich(entry: dict, fields: tuple[str, ...], extra: dict, extra_fields: tuple[str, ...]) -> dict:
    result = compact(entry, fields)
    for field in extra_fields:
        value = extra.get(field) or entry.get(field)
        if value:
            result[field] = value
    return result


def build_quest_data(
    areas: list[dict],
    shards: Path,
    language: str,
    quest_catalogue: dict[str, dict],
    deed_catalogue: dict[str, dict],
) -> tuple[list[dict], dict, dict]:
    area_data: dict[int, str] = {}
    find_index: dict[str, dict] = {}
    counts = []
    for index, area in enumerate(areas, start=1):
        identifier = area["id"]
        quests: list[dict] = []
        deeds: list[dict] = []
        quest_path = shards / "aufgaben" / language / f"map-{identifier}.js"
        deed_path = shards / "taten" / language / f"map-{identifier}.js"
        if quest_path.is_file():
            try:
                quests = [
                    enrich(
                        entry,
                        QUEST_FIELDS,
                        quest_catalogue.get(str(entry.get("i", "")).upper(), {}),
                        ("tp", "rw", "g"),
                    )
                    for entry in read_shard(quest_path)
                ]
            except Exception as error:  # noqa: BLE001
                print(f"quest shard {quest_path}: {error}", flush=True)
        if deed_path.is_file():
            try:
                deeds = [
                    enrich(
                        entry,
                        DEED_FIELDS,
                        deed_catalogue.get(str(entry.get("i", "")).upper(), {}),
                        ("rw", "h", "hz"),
                    )
                    for entry in read_shard(deed_path)
                ]
            except Exception as error:  # noqa: BLE001
                print(f"deed shard {deed_path}: {error}", flush=True)
        area_data[identifier] = json.dumps(
            {"area": identifier, "quests": quests, "deeds": deeds},
            ensure_ascii=False,
        )
        counts.append({"id": identifier, "quests": len(quests), "deeds": len(deeds)})
        for kind, rows in (("quest", quests), ("deed", deeds)):
            for entry in rows:
                key = str(entry.get("i", "")).upper()
                if key and key not in find_index:
                    find_index[key] = {
                        "id": key,
                        "kind": kind,
                        "area": identifier,
                        "name": entry.get("n", ""),
                        "level": entry.get("l", ""),
                    }
        if index % 40 == 0:
            print(f"  scanned {index}/{len(areas)} areas", flush=True)
    return counts, find_index, area_data


def build_world(maps: dict, areas: list[dict], counts: list[dict], links_path: Path) -> dict:
    by_area = {row["id"]: row for row in counts}
    areas_by_id = {area["id"]: area for area in areas}
    grouped: dict[int, list[dict]] = defaultdict(list)
    other: list[dict] = []
    for area in areas:
        seen = set()
        current = area["id"]
        root = None
        while current:
            if current in WORLD_ROOTS:
                root = current
                break
            if current in seen:
                break
            seen.add(current)
            entry = maps.get(current)
            if not entry:
                break
            current = int(entry.get("eltern") or 0)
        row = by_area.get(area["id"], {})
        item = {
            "id": area["id"],
            "name": area["name"],
            "region": area["region"],
            "tier": area["tier"],
            "parent": area["parent"],
            "quests": row.get("quests", 0),
            "deeds": row.get("deeds", 0),
        }
        if root in WORLD_ROOTS:
            grouped[root].append(item)
        else:
            other.append(item)
    for entries in grouped.values():
        entries.sort(key=lambda area: area["name"].casefold())
    other.sort(key=lambda area: area["name"].casefold())

    regions = []
    children_by_parent: dict[int, list[dict]] = defaultdict(list)
    for link in ET.parse(links_path).getroot().findall("link"):
        try:
            parent = int(link.get("parentId") or 0)
            target = int(link.get("target"))
            x, y = (float(value) for value in link.get("from").split("/"))
        except (TypeError, ValueError):
            continue
        if parent in WORLD_ROOTS:
            if target not in areas_by_id:
                continue
            ancestor = target
            seen = set()
            while ancestor and ancestor != parent and ancestor not in seen:
                seen.add(ancestor)
                ancestor_entry = maps.get(ancestor)
                ancestor = int(ancestor_entry.get("eltern") or 0) if ancestor_entry else 0
            if ancestor != parent:
                continue
            map_entry = maps.get(target)
            if not map_entry:
                continue
            area = areas_by_id[target]
            children_by_parent[parent].append(
                {
                    "id": target,
                    "name": area["name"],
                    "x": x,
                    "y": -y,
                }
            )
            continue
        if parent != 268437554:
            continue
        if target not in WORLD_ROOTS:
            continue
        regions.append(
            {
                "id": target,
                "name": WORLD_ROOTS[target],
                "x": x,
                "y": -y,
                "areas": grouped.get(target, []),
            }
        )
    for region in regions:
        region["children"] = children_by_parent.get(region["id"], [])
    regions.sort(key=lambda region: WORLD_ORDER.index(region["id"]) if region["id"] in WORLD_ORDER else 99)
    return {
        "root": 268437554,
        "image": "/karte/268437554",
        "width": 1024,
        "height": 768,
        "regions": regions,
        "other": other,
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "WeltkartePrototyp/0.2"

    def __init__(self, *args, **kwargs):
        self.prototyp = kwargs.pop("prototyp")
        self.terrain = kwargs.pop("terrain")
        self.images = kwargs.pop("images")
        self.areas = kwargs.pop("areas")
        self.markers = kwargs.pop("markers")
        self.maps = kwargs.pop("maps")
        self.counts = kwargs.pop("counts")
        self.find_index = kwargs.pop("find_index")
        self.area_data = kwargs.pop("area_data")
        self.world = kwargs.pop("world")
        super().__init__(*args, **kwargs)

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path in ("/", "/prototyp.html"):
            self.send_file(self.prototyp / "index.html", "text/html; charset=utf-8")
            return
        if path in ("/aufgaben", "/aufgaben.html"):
            self.send_file(self.prototyp / "aufgaben.html", "text/html; charset=utf-8")
            return
        if path in ("/mittelerde", "/mittelerde.html"):
            self.send_file(self.prototyp / "mittelerde.html", "text/html; charset=utf-8")
            return
        if path == "/mittelerde.js":
            self.send_file(self.prototyp / "mittelerde.js", "text/javascript; charset=utf-8")
            return
        if path == "/mittelerde.css":
            self.send_file(self.prototyp / "mittelerde.css", "text/css; charset=utf-8")
            return
        if path == "/app.js":
            self.send_file(self.prototyp / "app.js", "text/javascript; charset=utf-8")
            return
        if path == "/app.css":
            self.send_file(self.prototyp / "app.css", "text/css; charset=utf-8")
            return
        if path == "/aufgaben.js":
            self.send_file(self.prototyp / "aufgaben.js", "text/javascript; charset=utf-8")
            return
        if path == "/aufgaben.css":
            self.send_file(self.prototyp / "aufgaben.css", "text/css; charset=utf-8")
            return
        if path == "/data/areas.json":
            self.send_json(self.areas)
            return
        if path == "/data/markers.json":
            self.send_json(self.markers)
            return
        if path == "/data/counts.json":
            self.send_json(self.counts)
            return
        if path == "/data/world.json":
            self.send_json(self.world)
            return

        match = AREA_DATA_PATTERN.match(path)
        if match:
            body = self.area_data.get(int(match.group(1)))
            if body is None:
                self.send_error(404)
            else:
                self.send_body(body.encode("utf-8"), "application/json; charset=utf-8")
            return

        match = FIND_PATTERN.match(path)
        if match:
            entry = self.find_index.get(match.group(1).upper())
            if entry is None:
                self.send_error(404)
            else:
                self.send_json(entry)
            return

        match = MAP_PATTERN.match(path)
        if match:
            identifier = int(match.group(1))
            entry = self.maps.get(identifier) or {}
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
        self.send_body(body, "application/json; charset=utf-8")

    def send_body(self, body: bytes, content_type: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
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
    parser.add_argument("--links", default="/Users/adrian/Developer/Lotro/companion/lotro-maps-db/links.xml")
    parser.add_argument("--bilder", default="/Users/adrian/Developer/Lotro/lotro-log-book")
    parser.add_argument("--gelaende", default="~/.cache/llb-terrain/public")
    parser.add_argument("--shards", default="/Users/adrian/Developer/Lotro/lotro-log-book/web/karten-daten")
    parser.add_argument("--quests", default="/Users/adrian/Developer/Lotro/lotro-log-book/daten/quests-de.json")
    parser.add_argument("--taten", default="/Users/adrian/Developer/Lotro/lotro-log-book/daten/taten-de.json")
    parser.add_argument("--sprache", default="de")
    parser.add_argument("--prototyp", default=str(Path(__file__).resolve().parent))
    args = parser.parse_args()

    maps_list = json.loads(expand(args.karten).read_text(encoding="utf-8"))
    maps = {int(entry["id"]): entry for entry in maps_list}
    areas = build_areas(expand(args.karten), expand(args.labels))
    markers = build_markers(expand(args.landmarken), {area["id"] for area in areas})
    print(f"areas: {len(areas)}, markers: {len(markers)}", flush=True)
    print("loading quest and deed catalogues …", flush=True)
    quest_catalogue = load_catalogue(expand(args.quests))
    deed_catalogue = load_catalogue(expand(args.taten))
    print(
        f"catalogues: {len(quest_catalogue)} quests, {len(deed_catalogue)} deeds",
        flush=True,
    )
    print("scanning quest and deed shards …", flush=True)
    counts, find_index, area_data = build_quest_data(
        areas,
        expand(args.shards),
        args.sprache,
        quest_catalogue,
        deed_catalogue,
    )
    print(
        f"shards: {sum(row['quests'] for row in counts)} quests, "
        f"{sum(row['deeds'] for row in counts)} deeds, {len(find_index)} lookup ids",
        flush=True,
    )
    world = build_world(maps, areas, counts, expand(args.links))
    print(
        "world: " + ", ".join(f"{region['name']} {len(region['areas'])}" for region in world["regions"]),
        flush=True,
    )

    handler = lambda *handler_args, **handler_kwargs: Handler(  # noqa: E731
        *handler_args,
        prototyp=expand(args.prototyp),
        terrain=stand_dir(expand(args.gelaende)),
        images=expand(args.bilder),
        areas=areas,
        markers=markers,
        maps=maps,
        counts=counts,
        find_index=find_index,
        area_data=area_data,
        world=world,
        **handler_kwargs,
    )
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    print(f"prototype: http://127.0.0.1:{args.port}/", flush=True)
    print(f"world:     http://127.0.0.1:{args.port}/mittelerde", flush=True)
    print(f"quests:    http://127.0.0.1:{args.port}/aufgaben", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
