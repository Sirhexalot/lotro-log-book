"""Build a narrowly scoped map-route release from a verified live base."""
from __future__ import annotations

import hashlib
import json
import argparse
import subprocess
import sys
import uuid
from pathlib import Path
from datetime import datetime, timezone
from io import BytesIO

from tools.release_components import _canonical

ALLOWED_PATHS = frozenset({"app.js", "php/src/Router.php", "stand.js"})
INPUT_DIRS = frozenset({"karten-daten", "kartenebenen", "vorkommen"})


def stand_inputs(files: dict) -> list[str]:
    """Inputs used by build_release.baue_stand, excluding stand.js itself."""
    result = []
    for path in files:
        item = Path(path)
        if item.name == "stand.js":
            continue
        if item.parent == Path(".") and item.suffix in {".js", ".css"}:
            result.append(path)
        elif item.parts[0] in INPUT_DIRS and item.suffix == ".js":
            result.append(path)
    return sorted(result)


def build_stand(root: Path, paths: list[str]) -> str:
    digest = hashlib.sha256()
    for relative in paths:
        path = root / relative
        digest.update(relative.encode("utf-8"))
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1 << 20), b""):
                digest.update(block)
    return digest.hexdigest()[:10]


def update_deployment(deployed: dict, updates: dict[str, dict], build: str) -> dict:
    """Change only the three allow-listed entries in the program component."""
    if set(updates) != ALLOWED_PATHS:
        raise ValueError("cards-only release must update exactly the allowed paths")
    result = json.loads(json.dumps(deployed))
    program = result.get("components", {}).get("programm")
    if not isinstance(program, dict) or not isinstance(program.get("files"), dict):
        raise ValueError("invalid deployed program component")
    for path, entry in updates.items():
        if entry.get("component") != "programm":
            raise ValueError("non-program release entry: " + path)
        program["files"][path] = dict(entry)
    entries = [
        {"path": path, "size": entry["size"], "sha256": entry["sha256"]}
        for path, entry in sorted(program["files"].items())
    ]
    program["version"] = hashlib.sha256(_canonical(entries)).hexdigest()
    program["build"] = build
    result["schema"] = 1
    result["manifest_schema"] = 1
    return result


def release_plan(changed: dict[str, dict]) -> list[str]:
    """Reject accidental scope expansion before any remote write."""
    paths = set(changed)
    if paths != ALLOWED_PATHS:
        raise ValueError(
            "cards-only paths differ: " + ", ".join(sorted(paths ^ ALLOWED_PATHS))
        )
    return sorted(paths)


def _hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _snapshot_manifest(root: Path) -> dict:
    manifest = json.loads((root / "remote-manifest.json").read_text(encoding="utf-8"))
    if manifest.get("schema") != 1:
        raise ValueError("invalid snapshot manifest")
    files = {p: e for c in manifest["components"].values()
             for p, e in c["files"].items()}
    paths = stand_inputs(files)
    if len(paths) != 4972:
        raise ValueError(f"unexpected stand input count: {len(paths)}")
    for relative in paths:
        path = root / relative
        entry = files[relative]
        if (not path.is_file() or path.stat().st_size != entry["size"]
                or _hash(path) != entry["sha256"]):
            raise ValueError("snapshot input failed hash verification: " + relative)
    return manifest


def _commit_file(commit: str, relative: str, repo: Path) -> bytes:
    return subprocess.run(
        ["git", "show", f"{commit}:{relative}"], cwd=repo,
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    ).stdout


def _release(commit: str, snapshot: Path, dry_run: bool) -> None:
    repo = Path(__file__).resolve().parents[1]
    root = snapshot.resolve()
    initial = _snapshot_manifest(root)
    git_paths = subprocess.run(
        ["git", "diff-tree", "--no-commit-id", "--name-only", "-r", commit],
        cwd=repo, check=True, text=True, stdout=subprocess.PIPE,
    ).stdout.splitlines()
    if not {"web/app.js", "php/src/Router.php"}.issubset(git_paths):
        raise ValueError("commit does not contain both authorized map-route files")

    artifact_root = root / ("cards-release-" + uuid.uuid4().hex)
    artifact_root.mkdir()
    files = {p: e for c in initial["components"].values()
             for p, e in c["files"].items()}
    inputs = stand_inputs(files)
    try:
        for relative in inputs:
            if relative == "app.js":
                continue
            target = artifact_root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.symlink_to(root / relative)
        app = artifact_root / "app.js"
        app.write_bytes(_commit_file(commit, "web/app.js", repo))
        (artifact_root / "php").mkdir(exist_ok=True)
        (artifact_root / "php/src").mkdir(exist_ok=True)
        router = artifact_root / "php/src/Router.php"
        router.write_bytes(_commit_file(commit, "php/src/Router.php", repo))
        stamp = build_stand(artifact_root, inputs)
        (artifact_root / "stand.js").write_text(
            '/* Generated by tools/build_release.py. */\n'
            f'window.MQL_STAND = {json.dumps(stamp)};\n',
            encoding="utf-8",
        )
        changed = {
            "app.js": app, "php/src/Router.php": router,
            "stand.js": artifact_root / "stand.js",
        }
        plan = release_plan({p: {} for p in changed})
        updates = {
            path: {"component": "programm", "size": changed[path].stat().st_size,
                   "sha256": _hash(changed[path])}
            for path in plan
        }

        sys.path.insert(0, str(repo))
        import upload as uploader
        credentials = uploader.lies_konfig()
        ftp = uploader.verbinde(credentials)
        locked = False
        old_bytes = {}
        deployed = None
        try:
            deployed = uploader.fern_json(ftp, credentials["path"],
                                          uploader.DEPLOYMENT_NAME)
            if deployed != initial:
                raise RuntimeError("remote deployment is stale vs verified snapshot")
            for relative in plan:
                entry = deployed["components"]["programm"]["files"].get(relative)
                if not entry:
                    raise RuntimeError("missing deployed baseline hash: " + relative)
                buffer = BytesIO()
                ftp.cwd(credentials["path"])
                folder, _, name = relative.rpartition("/")
                if folder:
                    ftp.cwd(folder)
                ftp.retrbinary("RETR " + name, buffer.write)
                data = buffer.getvalue()
                if len(data) != entry["size"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
                    raise RuntimeError("live baseline file failed hash verification: " + relative)
                old_bytes[relative] = data
            if dry_run:
                print("DRY-RUN exact paths:", ", ".join(plan))
                print("Verified stand inputs:", len(inputs))
                return

            uploader.sperre_erwerben(ftp, credentials["path"], {"programm"})
            locked = True
            if uploader.fern_json(ftp, credentials["path"],
                                  uploader.DEPLOYMENT_NAME) != deployed:
                raise RuntimeError("remote deployment changed after acquiring lock")
            changed_live = []
            try:
                for relative in plan:
                    ftp.cwd(credentials["path"])
                    folder, _, name = relative.rpartition("/")
                    if folder:
                        ftp.cwd(folder)
                    changed_live.append(relative)
                    with changed[relative].open("rb") as stream:
                        ftp.storbinary("STOR " + name, stream)
                    if uploader.fern_hash(ftp, credentials["path"], relative) != updates[relative]["sha256"]:
                        raise RuntimeError("post-upload hash mismatch: " + relative)
                build = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M%SZ")
                new = update_deployment(deployed, updates, build)
                uploader.deployment_schreiben(ftp, credentials["path"], new)
                if uploader.fern_json(ftp, credentials["path"],
                                      uploader.DEPLOYMENT_NAME) != new:
                    raise RuntimeError("deployment manifest confirmation mismatch")
            except Exception:
                for relative in reversed(changed_live):
                    ftp.cwd(credentials["path"])
                    folder, _, name = relative.rpartition("/")
                    if folder:
                        ftp.cwd(folder)
                    ftp.storbinary("STOR " + name, BytesIO(old_bytes[relative]))
                    if uploader.fern_hash(ftp, credentials["path"], relative) != deployed["components"]["programm"]["files"][relative]["sha256"]:
                        raise RuntimeError("rollback verification failed: " + relative)
                uploader.deployment_schreiben(ftp, credentials["path"], deployed)
                if uploader.fern_json(ftp, credentials["path"],
                                      uploader.DEPLOYMENT_NAME) != deployed:
                    raise RuntimeError("deployment manifest rollback verification failed")
                raise
            print("UPLOADED exact paths:", ", ".join(plan))
        finally:
            if locked:
                uploader.sperre_freigeben(ftp, credentials["path"])
            try:
                ftp.quit()
            except Exception:
                ftp.close()
    finally:
        # Artifact lives outside the checkout and can be regenerated from the
        # verified snapshot; leave no partial staging directory behind.
        import shutil
        shutil.rmtree(artifact_root, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--snapshot", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--upload", action="store_true")
    args = parser.parse_args()
    _release(args.commit, args.snapshot, args.dry_run)


if __name__ == "__main__":
    main()
