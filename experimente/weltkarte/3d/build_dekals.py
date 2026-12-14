#!/usr/bin/env python3
"""Export every cached decal and its client-resolved albedo texture."""
from __future__ import annotations

import argparse
import json
import sys
from contextlib import ExitStack
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(Path.home() / "Developer" / "Lotro" / "lotro-dat-exporter"))

import build_objekte as exporter  # noqa: E402
from llb.dat.archive import DatArchive  # noqa: E402

SOURCE = Path.home() / ".cache" / "llb-welt-neu-schatten" / "objekte"
TARGET = SOURCE
CLIENT = Path.home() / "Applications" / "Games" / "Der Herr der Ringe Online"
TEXTURE_EDGE = 256
ORIGIN = (-146.8, -124.4)
BLOCK = 0.8


def image_for_group(general: DatArchive, archives: list[DatArchive], did: str):
    record = general.read(int(did, 16))
    if not record or len(record) < 9:
        return None, "texture group missing"
    count = record[5]
    refs = [
        int.from_bytes(record[9 + i * 4:13 + i * 4], "little")
        for i in range(count)
        if 13 + i * 4 <= len(record)
    ]
    errors = []
    for archive in archives:
        for ref in refs:
            raw = archive.read(ref)
            if not raw:
                continue
            try:
                return exporter.decode_surface(raw)[0], None
            except Exception as error:  # Keep the DID and reason in the report.
                errors.append(str(error))
    return None, "; ".join(errors) or "no readable surface in client archives"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quelle", type=Path, default=SOURCE)
    parser.add_argument("--ziel", type=Path, default=TARGET)
    parser.add_argument("--client", type=Path, default=CLIENT)
    parser.add_argument("--textur-max", type=int, default=TEXTURE_EDGE)
    args = parser.parse_args()
    source, target = args.quelle.expanduser(), args.ziel.expanduser()

    rows = []
    for folder in sorted(source.glob("r*")):
        if not folder.is_dir() or not folder.name[1:].isdigit():
            continue
        for path in sorted(folder.glob("*.json")):
            block = json.loads(path.read_text(encoding="utf-8"))
            for decal in block.get("dekals", []):
                position = decal.get("position")
                if not position or len(position) != 3:
                    continue
                east, north, up = position
                bx, by = block["bx"], block["by"]
                rows.append({
                    "iid": decal.get("iid"),
                    "region": block["r"],
                    "bx": bx,
                    "by": by,
                    "name": decal.get("name"),
                    "material": decal.get("vorlage"),
                    "pass": decal.get("pass"),
                    "shader": decal.get("shader"),
                    "textur": decal.get("textur"),
                    "p": [ORIGIN[0] + bx * BLOCK + east / 200,
                          up * 0.0025,
                          ORIGIN[1] + by * BLOCK + north / 200],
                    "q": decal.get("quaternion"),
                    "s": decal.get("ortho"),
                })

    texture_ids = sorted({row["textur"] for row in rows if row["textur"]})
    texture_dir = target / "dekal-texturen"
    texture_dir.mkdir(parents=True, exist_ok=True)
    missing = {}
    with ExitStack() as stack:
        general = stack.enter_context(DatArchive(args.client.expanduser() / "client_general.dat"))
        archives = [
            stack.enter_context(DatArchive(path))
            for family in ("highres", "surface")
            for path in sorted(args.client.expanduser().glob(f"client_{family}*.dat*"))
        ]
        for did in texture_ids:
            image, error = image_for_group(general, archives, did)
            if image is None:
                missing[did] = error
                continue
            scale = min(1.0, args.textur_max / max(image.size))
            if scale < 1:
                image = image.resize(
                    (max(1, round(image.width * scale)),
                     max(1, round(image.height * scale))),
                    Image.Resampling.LANCZOS,
                )
            image.save(texture_dir / f"{did}.webp", "WEBP", quality=82, method=4)

    payload = {
        "textures": texture_ids,
        "rows": rows,
        "inventory": {
            "rows": len(rows),
            "reportRegionsRows": sum(row["region"] in (1, 2, 14) for row in rows),
            "withoutTextureDid": sum(not row["textur"] for row in rows),
            "withoutGeometry": sum(not row["q"] or not row["s"] for row in rows),
            "textureGroups": len(texture_ids),
            "unreadableTextures": missing,
            "textureEdgeMax": args.textur_max,
        },
    }
    (target / "dekals.json").write_text(
        json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    print(json.dumps(payload["inventory"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
