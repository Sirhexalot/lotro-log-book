#!/usr/bin/env python3
"""Prepare an isolated all-decal candidate from the pinned shadow baseline."""
from __future__ import annotations

import collections
import hashlib
import json
import subprocess
from pathlib import Path

BASE = Path.home() / ".cache" / "llb-welt-neu-schatten"
TARGET = Path.home() / ".cache" / "llb-dekal-all-schatten-20261214"
SOURCE_JS = Path(__file__).parent / "welt" / "welt.js"
EXPECTED = "139b445622305789113edb139a3676e75843cea40aa0e5f2528a1a1e7a9a6968"


def patch_world() -> None:
    source_bytes = (BASE / "welt.js").read_bytes()
    actual = hashlib.sha256(source_bytes).hexdigest()
    if actual != EXPECTED:
        raise SystemExit(f"Refusing unexpected baseline: {actual}")
    if TARGET.exists():
        raise SystemExit(f"Refusing to overwrite existing candidate: {TARGET}")

    TARGET.mkdir(parents=True)
    for path in BASE.iterdir():
        if path.name in {
            "objekte", "welt.js", "serve-8840.log", "welt.js.v8-backup",
            "welt.js.vor-ws-fix",
        }:
            continue
        (TARGET / path.name).symlink_to(path, target_is_directory=path.is_dir())
    objects = TARGET / "objekte"
    objects.mkdir()
    for path in (BASE / "objekte").iterdir():
        (objects / path.name).symlink_to(path, target_is_directory=path.is_dir())

    text = source_bytes.decode()
    source = SOURCE_JS.read_text()
    state = """\t\tdekals: {
\t\t\ton: new URLSearchParams(location.search).get('dekals') !== '0',
\t\t\tbias: new URLSearchParams(location.search).has('dekalbias'),
\t\t\trows: [], texture: null, textureLayers: new Map(), program: null, loc: null,
\t\t\tcache: new Map(), missingTextureIds: [], missingTextureRows: 0,
\t\t\tmissingGeometryRows: 0, noSurface: new Set(), ready: false,
\t\t\tdraws: 0, triangles: 0, omitted: 0, error: null,
\t\t},
"""
    if "\t\tmeta: null," not in text or "\t\tdekals: {" in text:
        raise SystemExit("Baseline state shape unexpected")
    text = text.replace("\t\tmeta: null,", state + "\t\tmeta: null,", 1)

    api = """\t\t\tdekals: state.dekals,
\t\t\tsetDekals: (on) => {
\t\t\t\tstate.dekals.on = Boolean(on);
\t\t\t\tconst url = new URL(location.href);
\t\t\t\turl.searchParams.set('dekals', on ? '1' : '0');
\t\t\t\thistory.replaceState(null, '', url);
\t\t\t},
"""
    if "\t\t\tbewuchs: state.bewuchs," not in text or "setDekals" in text:
        raise SystemExit("Baseline API shape unexpected")
    text = text.replace("\t\t\tbewuchs: state.bewuchs,", api + "\t\t\tbewuchs: state.bewuchs,", 1)

    call = "\t\trenderLive(planes, mvp, eyePos);"
    if text.count(call) != 1 or "renderDekals(" in text:
        raise SystemExit("Baseline render hook shape unexpected")
    text = text.replace(call, call + "\n\t\trenderDekals(mvp, eyePos, light);", 1)

    start = source.index("\t/* ---- ground frills")
    end = source.index("\t// The client's frill pass", start)
    module = source[start:end]
    marker = "\t/* ---- ground frills"
    if text.count(marker) != 1:
        raise SystemExit("Baseline decal module insertion point unexpected")
    text = text.replace(marker, module + marker, 1)
    (TARGET / "welt.js").write_text(text)
    print("candidate", TARGET)
    print("baseSha256", EXPECTED)
    print("candidateSha256", hashlib.sha256((TARGET / "welt.js").read_bytes()).hexdigest())


def inventory_report() -> None:
    root = TARGET
    payload = json.loads((root / "objekte" / "dekals.json").read_text())
    rows = payload["rows"]
    scopes = {
        "Earlier export report (regions 1, 2, 14)": [
            row for row in rows if row["region"] in (1, 2, 14)
        ],
        "Cache object package (all present regions)": rows,
    }
    textures = root / "objekte" / "dekal-texturen"
    lines = [
        "# Decal material inventory — 2026-12-14",
        "",
        f"Exported texture groups: {len(payload['textures'])}; "
        f"unreadable: {len(payload['inventory']['unreadableTextures'])}; "
        f"WebP files: {len(list(textures.glob('*.webp')))}.",
        "",
        "The earlier exporter report counts 7,272 rows in regions 1/2/14. "
        "The cache has 7,960 rows, including 688 in regions 3–6. "
        "The earlier scope has 104 texture groups and 703 rows without stored "
        "OrthoScale; the full cache has 111 texture groups and 781 rows without it.",
        "",
    ]
    for title, subset in scopes.items():
        counts = collections.Counter(
            (row["material"], row["pass"], row["shader"], row["textur"])
            for row in subset
        )
        lines += [
            f"## {title}: {len(subset)} rows, {len(counts)} combinations",
            "",
            "Top 20 combinations by placement count:",
            "",
            "| Material/template | Pass | Shader | Texture | Placements | Readable |",
            "|---|---|---|---|---:|:---:|",
        ]
        ordered = counts.most_common(20)
        for (material, render_pass, shader, texture), count in ordered:
            readable = bool(texture and (textures / f"{texture}.webp").is_file())
            values = [material or "—", render_pass or "—", shader or "—",
                      texture or "—", f"{count:,}".replace(",", "."),
                      "yes" if readable else "no"]
            lines.append("| " + " | ".join(f"`{value}`" if i < 4 else value
                                            for i, value in enumerate(values)) + " |")
        lines += [
            "",
            "All combinations:",
            "",
            "| Material/template | Pass | Shader | Texture | Placements | Readable |",
            "|---|---|---|---|---:|:---:|",
        ]
        for (material, render_pass, shader, texture), count in sorted(
            counts.items(), key=lambda item: (-item[1], str(item[0]))
        ):
            readable = bool(texture and (textures / f"{texture}.webp").is_file())
            values = [material or "—", render_pass or "—", shader or "—",
                      texture or "—", f"{count:,}".replace(",", "."),
                      "yes" if readable else "no"]
            lines.append("| " + " | ".join(f"`{value}`" if i < 4 else value
                                            for i, value in enumerate(values)) + " |")
        lines.append("")
    report = root / "dekal-material-inventar.md"
    report.write_text("\n".join(lines))
    print("report", report)
    for label, subset in scopes.items():
        counts = collections.Counter(
            (row["material"], row["pass"], row["shader"], row["textur"])
            for row in subset
        )
        print(label, len(subset), "top20", counts.most_common(20))
    print("export", json.dumps(payload["inventory"], ensure_ascii=False))


def main() -> None:
    patch_world()
    subprocess.run([
        "python3", str(Path(__file__).parent / "build_dekals.py"),
        "--quelle", str(BASE / "objekte"),
        "--ziel", str(TARGET / "objekte"),
        "--textur-max", "256",
    ], check=True)
    subprocess.run(["node", "--check", str(TARGET / "welt.js")], check=True)
    inventory_report()


if __name__ == "__main__":
    main()
