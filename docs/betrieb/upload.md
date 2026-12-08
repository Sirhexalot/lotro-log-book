# Publishing a release

A release is built into a folder of its own (`tools/build_release.py`), never
into the repository, and uploaded from there. The folder carries a
`release-manifest.json` that splits it into three components; the server keeps
the confirmed state in `.llb-deployment.json` next to the site.

| Component | Content | Size (08.12.2026) |
|---|---|---|
| `programm` | templates, PHP, scripts, styles, small browser payloads | 706 files |
| `daten` | `phpdata/`, page shards, sitemaps, MCP payloads | 39.106 files, 2,8 GB |
| `assets` | item icons, map pictures, WebP, terrain pyramid | 91.557 files, 851 MB |

`upload.py` compares content, not timestamps: a file whose SHA-256 the server
state already confirms is skipped, so a normal release sends a few hundred
files.

## The normal path

    python3 tools/veroeffentlichen.py \
        --ziel "$HOME/.cache/llb-release" --daten "$HOME/.cache/llb-php/phpdata" \
        --upload                      # rebuild, upload, clear cache, live gate

`--adresspruefung` runs the full address sweep before the upload (20–30 min);
without it the live gate checks afterwards. The manifest path is serialized
around one lock and keeps a journal on the server, so an interrupted run
continues where it stopped.

## When a whole component is new

The terrain pyramid and the item icons were re-encoded when the website switched
to the Python exporters: same pixels, different bytes, new hashes. Nothing can
be skipped — 91.557 assets became the upload. Serially that took **25 files per
minute**, about 60 hours, because every file opens its own data connection.

For a set this size use the older, parallel path:

1. Stop any running upload and release its lock:

       python3 - <<'PY'
       import sys; sys.path.insert(0, '.')
       import upload as U
       daten = U.lies_konfig(); ftp = U.verbinde(daten)
       U.sperre_freigeben(ftp, daten['path']); ftp.quit()
       PY

2. Seed the local state from the server's confirmed hashes, so unchanged files
   are recognised without being read again (`~/.config/mql-upload-state.json`,
   keep a copy first). Each entry is `[size, mtime, sha256]` with the local size
   and mtime and the server's hash.

3. Move `release-manifest.json` aside — `upload.py` only takes the parallel path
   for a release without a manifest — and run it with eight connections:

       mv "$ZIEL/release-manifest.json" ~/.cache/release-manifest.hold
       python3 -u upload.py --quelle "$ZIEL" --workers 8 --ohne gelaende
       python3 -u upload.py --quelle "$ZIEL" --workers 8 --nur gelaende

   Measured on 08.12.2026: 13.875 files / 2,45 GB in about 35 minutes, terrain
   (72.978 files) about three hours.

4. Put the manifest back and confirm the components that are complete. The
   parallel path does not update the component state, so write it once with the
   same merge the manifest path uses:

       python3 - <<'PY'
       import sys; sys.path.insert(0, '.')
       import json, upload as U
       from io import BytesIO
       from pathlib import Path
       ziel = Path.home()/'.cache/llb-release'
       manifest = U.load_manifest(ziel)
       daten = U.lies_konfig(); ftp = U.verbinde(daten)
       deployed = U.fern_json(ftp, daten['path'], U.DEPLOYMENT_NAME)
       neu = U.neue_deploymentdaten(manifest, deployed, {'programm', 'daten'})
       ftp.cwd(daten['path'])
       ftp.storbinary('STOR ' + U.DEPLOYMENT_NAME,
                      BytesIO(json.dumps(neu, separators=(',', ':')).encode()))
       ftp.quit()
       PY

5. `python3 tools/cache_leeren.py` when a `.twig` file changed, then the live
   gate: `node tests/live_release.js`.

## Pitfalls

- A killed manifest run leaves `.llb-upload.lock`; every later run fails with
  “Server-Upload ist bereits gesperrt” until it is released (step 1).
- `--workers` does nothing on the manifest path — it is serialized on purpose
  so the journal stays consistent.
- The live gate's visual references must be re-recorded (`NODE_PATH="$(npm root
  -g)" node tests/visual_live.js --update`) **after looking at the screenshot**
  whenever a screen changed on purpose; otherwise the gate fails on the diff.
- The start page's figures and its data date come from the build
  (`browser-counts.json`, `daten-stand.json`). A wrong number in a template is a
  bug, not a setting.
