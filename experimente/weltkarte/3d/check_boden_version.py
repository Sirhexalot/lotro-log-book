#!/usr/bin/env python3
"""Prove that ``build_welt.copy_ground`` never lets an older bake win.

Runs in a throwaway target folder; the served world under
``~/.cache/llb-weltkarte-3d/welt`` is only read for the list of existing blocks.

    uv run --no-project --offline --with numpy --with pillow python \\
        experimente/weltkarte/3d/check_boden_version.py
"""
import hashlib
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_welt  # noqa: E402

BACK = Path.home() / '.cache' / 'llb-boden-back'
V1 = BACK
V2 = BACK / 'v2'
V3 = BACK / 'v3'
failures = []


def check(label, condition, detail=''):
    print(('ok   ' if condition else 'FAIL ') + label + ((' — ' + detail) if detail else ''))
    if not condition:
        failures.append(label)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    for path in (V1, V3):
        if not (path / 'meta.json').is_file():
            print('FAIL missing bake %s' % path)
            return 1
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp)
        only = sorted((V3 / 'r1').glob('*.webp'))[:1]
        if not only:
            print('FAIL v3 holds no blocks')
            return 1
        sample = only[0].name
        # A fresh target takes v3 and records it.
        build_welt.copy_ground(V3, target)
        stamp = json.loads((target / 'boden' / 'version.json').read_text())
        check('fresh target records v3', stamp.get('version') == 3, json.dumps(stamp))
        before = digest(target / 'boden' / 'r1' / sample)

        # An older bake must abort and leave the files alone.
        raised = None
        try:
            build_welt.copy_ground(V1, target)
        except SystemExit as error:
            raised = str(error)
        check('v1 over v3 aborts', raised is not None, (raised or 'no error')[:120])
        check('abort leaves the v3 file untouched',
              digest(target / 'boden' / 'r1' / sample) == before)
        check('abort leaves version 3',
              json.loads((target / 'boden' / 'version.json').read_text())['version'] == 3)

        # The deliberate way back exists and is announced.
        build_welt.copy_ground(V1, target, force=True)
        check('--boden-erzwingen permits v1',
              json.loads((target / 'boden' / 'version.json').read_text())['version'] == 1)

        # A newer bake and the same version again are fine.
        if (V2 / 'meta.json').is_file():
            build_welt.copy_ground(V2, target)
            check('v2 is accepted after v1',
                  json.loads((target / 'boden' / 'version.json').read_text())['version'] == 2)
        build_welt.copy_ground(V3, target)
        check('v3 is accepted again',
              json.loads((target / 'boden' / 'version.json').read_text())['version'] == 3)

        # The same guard runs before build_welt writes anything at all.
        early = None
        try:
            build_welt.ground_guard(V1, target)
        except SystemExit as error:
            early = str(error)
        check('early guard also aborts on v1 over v3', early is not None)
        check('early guard leaves version untouched',
              json.loads((target / 'boden' / 'version.json').read_text())['version'] == 3)

        # An explicit number wins over the folder name.
        try:
            build_welt.copy_ground(V1, target, version=9)
        except SystemExit:
            pass
        check('explicit version is used',
              json.loads((target / 'boden' / 'version.json').read_text())['version'] == 9)

        mixed = target / 'bake'
        served = target / 'served'
        (mixed / 'kernbloecke.json').parent.mkdir()
        (mixed / 'kernbloecke.json').write_text(json.dumps({'core': ['2_1'], 'ring': ['2_2']}))
        hashes = {}
        for size, names in ((1024, ['2_1']), (512, ['2_2']), (256, ['2_1', '2_2'])):
            layer = mixed / str(size)
            (layer / 'r1').mkdir(parents=True)
            for name in names:
                file = layer / 'r1' / f'{name}.webp'
                file.write_bytes(f'{size} {name}'.encode())
                if size != 256:
                    hashes[name] = digest(file)
            (layer / 'meta.json').write_text(json.dumps({'blocks': names, 'source_sha256': hashes}))
        build_welt.copy_ground(mixed, served, version=6)
        ground_v7 = build_welt.copy_ground(mixed, served)['1']
        check('v7 uses the complete 256 px layer',
              ground_v7['far'] == {'size': 256, 'blocks': [[1, 2], [2, 2]]})
        ground_folder = served / 'boden'
        check('v7 keeps byte-identical v6 core and ring backups', all(
            digest(ground_folder / name / file) == digest(ground_folder / f'{name}-v6' / file)
            for name, file in (('r1', '2_1.webp'), ('r1-512', '2_2.webp'))))
        bad_source = mixed / '512' / 'r1' / '2_2.webp'
        bad_source.write_bytes(b'changed original bake')
        rejected = False
        try:
            build_welt.copy_ground(mixed, served)
        except SystemExit as error:
            rejected = 'passt nicht zum Original-Bake' in str(error)
        check('v7 rejects a far layer with stale source hashes before overwriting a tile',
              rejected and digest(ground_folder / 'r1-512' / '2_2.webp') == hashes['2_2'])
    print('%d failures' % len(failures))
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())
