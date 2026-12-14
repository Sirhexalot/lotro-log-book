#!/usr/bin/env python3
"""Restore the 3D-atlas state from the archive written by stand_sichern.py.

    python3 experimente/weltkarte/3d/stand_zurueckspielen.py --probe
    python3 experimente/weltkarte/3d/stand_zurueckspielen.py --ziel /tmp/test
    python3 experimente/weltkarte/3d/stand_zurueckspielen.py --ohne-laufzeit

The tool checks the archive's size and SHA-256 and compares the archive
contents with the manifest before it writes anything. A deviation refuses the
run. Archive members are stored relative to the home directory, so ``--ziel``
may be any root: with ``--ziel /tmp/test`` the terrain lands in
``/tmp/test/.cache/llb-terrain`` and nothing in ``$HOME`` is touched.

``--probe`` only checks: archive hash, member list, file count, bytes and the
stand ids. ``--ohne-laufzeit`` leaves out the viewer copies that the builders
write again without a client-DAT run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = Path.home()
STANDARD_QUELLE = HOME / '.cache' / 'llb-stand'


def groesse(bytes_wert: int) -> str:
    wert = float(bytes_wert)
    for einheit in ('B', 'KB', 'MB', 'GB', 'TB'):
        if wert < 1024 or einheit == 'TB':
            return ('%.1f %s' % (wert, einheit)) if einheit != 'B' else '%d B' % wert
        wert /= 1024.0
    return str(bytes_wert)


def sha256_datei(pfad: Path, block: int = 4 << 20) -> tuple[str, int]:
    h = hashlib.sha256()
    gelesen = 0
    with pfad.open('rb') as f:
        while True:
            teil = f.read(block)
            if not teil:
                break
            h.update(teil)
            gelesen += len(teil)
    return h.hexdigest(), gelesen


def abbruch(code: int, text: str) -> None:
    print('ABBRUCH: %s' % text, file=sys.stderr)
    raise SystemExit(code)


@contextmanager
def tar_oeffnen(archiv: Path):
    """Read a .tar.zst, .tar.gz or .tar stream."""
    prozess = None
    tar = None
    try:
        if archiv.name.endswith('.tar.zst'):
            zstd = shutil.which('zstd')
            if zstd:
                prozess = subprocess.Popen([zstd, '-dc', str(archiv)], stdout=subprocess.PIPE)
                tar = tarfile.open(fileobj=prozess.stdout, mode='r|')
            else:
                try:
                    tar = tarfile.open(archiv, mode='r:zst')
                except (ValueError, tarfile.CompressionError):
                    abbruch(2, 'zstd nicht gefunden und Python kennt kein zst-Archiv')
        elif archiv.name.endswith('.tar.gz'):
            tar = tarfile.open(archiv, mode='r:gz')
        else:
            tar = tarfile.open(archiv, mode='r|')
        yield tar
    finally:
        if tar is not None:
            tar.close()
        if prozess is not None:
            if prozess.stdout is not None:
                prozess.stdout.close()
            if prozess.wait() != 0:
                print('ABBRUCH: zstd konnte %s nicht entpacken' % archiv, file=sys.stderr)


def unter(pfad: str, wurzel: str) -> bool:
    return pfad == wurzel or pfad.startswith(wurzel.rstrip('/') + '/')


def pruefe_archiv(manifest: dict, manifest_pfad: Path) -> tuple[Path, str]:
    """Size and SHA-256 of the archive, before anything is written."""
    archiv = Path(manifest['archiv'])
    if not archiv.is_absolute():
        kandidat = manifest_pfad.parent / archiv.name
        archiv = kandidat if kandidat.is_file() else Path(manifest.get('archiv_pfad', archiv))
    if not archiv.is_file():
        abbruch(2, 'Archiv fehlt: %s' % archiv)
    ist_bytes = archiv.stat().st_size
    soll_bytes = int(manifest['archiv_bytes'])
    if ist_bytes != soll_bytes:
        abbruch(3, 'Archivgröße weicht ab: %d statt %d Bytes (%s)' % (ist_bytes, soll_bytes, archiv))
    ist_sha, gelesen = sha256_datei(archiv)
    soll_sha = manifest['archiv_sha256']
    if ist_sha != soll_sha:
        abbruch(3, 'SHA-256 weicht ab: %s statt %s (%s)' % (ist_sha, soll_sha, archiv))
    if gelesen != soll_bytes:
        abbruch(3, 'Gelesene Bytes weichen ab: %d statt %d' % (gelesen, soll_bytes))
    return archiv, ist_sha


def liste_archiv(manifest: dict, archiv: Path) -> dict:
    """Compare the archive's member list and sizes with the manifest."""
    staende = manifest['staende']
    je_stand = {s['mitglied']: {'dateien': 0, 'bytes': 0} for s in staende}
    dateien = bytes_wert = 0
    fremd = []
    namen = set()
    with tar_oeffnen(archiv) as tar:
        for mitglied in tar:
            namen.add(mitglied.name)
            if not mitglied.isreg():
                continue
            dateien += 1
            bytes_wert += mitglied.size
            treffer = next((m for m in je_stand if unter(mitglied.name, m)), None)
            if treffer is None:
                fremd.append(mitglied.name)
            else:
                je_stand[treffer]['dateien'] += 1
                je_stand[treffer]['bytes'] += mitglied.size
    if fremd:
        abbruch(3, 'Mitglieder außerhalb der Stände: %s' % ', '.join(fremd[:5]))
    if dateien != int(manifest['dateien']) or bytes_wert != int(manifest['bytes']):
        abbruch(3, 'Archivinhalt weicht ab: %d Dateien / %d Bytes statt %d / %d'
                % (dateien, bytes_wert, manifest['dateien'], manifest['bytes']))
    for stand in staende:
        ist = je_stand[stand['mitglied']]
        if ist['dateien'] != int(stand['dateien']) or ist['bytes'] != int(stand['bytes']):
            abbruch(3, 'Stand %s weicht ab: %d Dateien / %d Bytes statt %d / %d'
                    % (stand['id'], ist['dateien'], ist['bytes'], stand['dateien'], stand['bytes']))
        if stand['mitglied'] not in namen and not any(
                n.startswith(stand['mitglied'] + '/') for n in namen):
            abbruch(3, 'Stand %s fehlt im Archiv' % stand['id'])
    laufzeit = manifest.get('laufzeit', {}).get('teile', [])
    fehlend = [teil for teil in laufzeit if teil not in namen]
    if fehlend:
        abbruch(3, 'Laufzeit-Teile fehlen im Archiv: %s' % ', '.join(fehlend[:5]))
    return {'dateien': dateien, 'bytes': bytes_wert, 'je_stand': je_stand}


def ziel_belegt(ziel: Path, staende: list[dict]) -> list[str]:
    belegt = []
    for stand in staende:
        pfad = ziel / stand['mitglied']
        if not pfad.exists():
            continue
        if pfad.is_file():
            belegt.append(str(pfad))
            continue
        for wurzel, _, namen in os.walk(pfad):
            for name in namen:
                if name in ('.DS_Store',):
                    continue
                belegt.append(str(Path(wurzel) / name))
                if len(belegt) >= 5:
                    return belegt
        if belegt:
            return belegt
    return belegt


def entpacke(archiv: Path, ziel: Path, staende: list[dict], auslassen: set[str]) -> int:
    namen = {stand['mitglied'] for stand in staende}
    geschrieben = 0
    with tar_oeffnen(archiv) as tar:
        for mitglied in tar:
            if unter_auslassen(mitglied.name, auslassen):
                continue
            if not any(unter(mitglied.name, n) for n in namen):
                continue
            try:
                tar.extract(mitglied, path=str(ziel), filter='data')
            except TypeError:  # Python without extraction filters
                tar.extract(mitglied, path=str(ziel))
            except tarfile.FilterError:
                abbruch(3, 'Unsicheres Archivmitglied: %s' % mitglied.name)
            if mitglied.isreg():
                geschrieben += 1
                if geschrieben % 20000 == 0:
                    print('  %d Dateien zurückgespielt …' % geschrieben, flush=True)
    return geschrieben


def unter_auslassen(name: str, auslassen: set[str]) -> bool:
    return any(unter(name, teil) for teil in auslassen)


def pruefe_ziel(ziel: Path, manifest: dict, auslassen: set[str]) -> dict:
    """File counts, bytes and stand ids of the restored tree."""
    ids = manifest.get('stand_ids', {})
    ergebnis = {}
    for stand in manifest['staende']:
        pfad = ziel / stand['mitglied']
        dateien = bytes_wert = 0
        if pfad.is_file():
            dateien, bytes_wert = 1, pfad.stat().st_size
        else:
            for wurzel, _, namen in os.walk(pfad):
                for name in namen:
                    teil = Path(wurzel) / name
                    dateien += 1
                    bytes_wert += teil.lstat().st_size
        teile = stand.get('laufzeit_teile', [])
        weg = bool(auslassen) and any(teil in auslassen for teil in teile)
        soll_dateien = int(stand['dateien']) - (len(teile) if weg else 0)
        soll_bytes = int(stand['bytes']) - (int(stand.get('laufzeit_bytes', 0)) if weg else 0)
        if dateien != soll_dateien or bytes_wert != soll_bytes:
            abbruch(3, 'Wiederherstellung von %s weicht ab: %d Dateien / %d Bytes statt %d / %d'
                    % (stand['id'], dateien, bytes_wert, soll_dateien, soll_bytes))
        ergebnis[stand['id']] = {'dateien': dateien, 'bytes': bytes_wert}

    if 'gelaende_version' in ids:
        terrain_manifest = ziel / '.cache' / 'llb-terrain' / 'public' / 'manifest.json'
        if terrain_manifest.is_file():
            version = json.loads(terrain_manifest.read_text(encoding='utf-8')).get('version')
            if version != ids['gelaende_version']:
                abbruch(3, 'Gelände-Version weicht ab: %s statt %s' % (version, ids['gelaende_version']))
    for key, teile in (('navigation_sha256', ('.cache', 'llb-weltkarte-3d', 'navigation-de.json')),
                       ('haeuser_sha256', ('.cache', 'llb-weltkarte-3d', 'welt', 'haeuser-1.json')),
                       ('welt_meta_sha256', ('.cache', 'llb-weltkarte-3d', 'welt', 'meta.json')),
                       ('boden_meta_sha256', ('.cache', 'llb-boden-back', 'meta.json'))):
        if key in ids:
            pfad = ziel.joinpath(*teile)
            if pfad.is_file():
                ist, _ = sha256_datei(pfad)
                if ist != ids[key]:
                    abbruch(3, '%s weicht ab: %s statt %s (%s)' % (key, ist, ids[key], pfad))
    return ergebnis


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--quelle', type=Path, default=STANDARD_QUELLE,
                        help='Ordner mit manifest.json (Standard: %(default)s)')
    parser.add_argument('--manifest', type=Path, default=None,
                        help='manifest.json direkt angeben (statt --quelle)')
    parser.add_argument('--ziel', type=Path, default=HOME,
                        help='Wurzel, in die .cache/... zurückgespielt wird (Standard: %(default)s)')
    parser.add_argument('--probe', action='store_true',
                        help='nur prüfen, nichts schreiben')
    parser.add_argument('--ohne-laufzeit', action='store_true',
                        help='Viewer-Kopien (welt.*/viewer.*) weglassen')
    parser.add_argument('--ueberschreiben', action='store_true',
                        help='auch schreiben, wenn die Zielordner schon Daten enthalten')
    args = parser.parse_args()

    manifest_pfad = args.manifest or (args.quelle.expanduser() / 'manifest.json')
    if not manifest_pfad.is_file():
        abbruch(2, 'Manifest fehlt: %s' % manifest_pfad)
    manifest = json.loads(manifest_pfad.read_text(encoding='utf-8'))
    if manifest.get('schema') not in (1, 2):
        abbruch(2, 'Unbekanntes Manifest-Schema: %s' % manifest.get('schema'))

    ziel = args.ziel.expanduser().resolve()
    ids = manifest.get('stand_ids', {})
    print('Archiv:  %s' % manifest['archiv'])
    print('Manifest %s (%s)' % (manifest_pfad, manifest.get('erstellt', '?')))
    print('Stand:   Gelände %s · navigation %s… · Häuser %s…'
          % (ids.get('gelaende_version', '?'), str(ids.get('navigation_sha256', '?'))[:12],
             str(ids.get('haeuser_sha256', '?'))[:12]))

    archiv, ist_sha = pruefe_archiv(manifest, manifest_pfad)
    print('SHA-256: %s geprüft (%s)' % (ist_sha[:16] + '…', groesse(archiv.stat().st_size)))
    liste = liste_archiv(manifest, archiv)
    print('Inhalt:  %d Dateien, %s – entspricht dem Manifest'
          % (liste['dateien'], groesse(liste['bytes'])))
    for stand in manifest['staende']:
        print('  %-10s %7d Dateien  %9s  %s'
              % (stand['id'], stand['dateien'], groesse(stand['bytes']), stand['mitglied']))
    laufzeit = manifest.get('laufzeit', {})
    if laufzeit.get('teile'):
        print('Laufzeit-Kopien: %d Dateien, %s (mit --ohne-laufzeit auslassen)'
              % (laufzeit.get('dateien', 0), groesse(laufzeit.get('bytes', 0))))

    if args.probe:
        print()
        print('Probe: alles stimmt. Es wurde nichts geschrieben.')
        return 0

    auslassen: set[str] = set()
    if args.ohne_laufzeit:
        auslassen = set(laufzeit.get('teile', []))
        print('Laufzeit-Kopien werden ausgelassen: %d Dateien' % len(auslassen))
    belegt = ziel_belegt(ziel, manifest['staende'])
    if belegt and not args.ueberschreiben:
        abbruch(4, 'Ziel %s enthält bereits Daten (z. B. %s). Mit --ueberschreiben '
                    'oder --ziel auf einen leeren Ordner wiederholen.' % (ziel, belegt[0]))

    print('Spiele nach %s zurück …' % ziel, flush=True)
    geschrieben = entpacke(archiv, ziel, manifest['staende'], auslassen)
    ergebnis = pruefe_ziel(ziel, manifest, auslassen)
    print()
    print('Zurückgespielt: %d Dateien nach %s' % (geschrieben, ziel))
    for ident, werte in ergebnis.items():
        print('  %-10s %7d Dateien  %9s  geprüft' % (ident, werte['dateien'], groesse(werte['bytes'])))
    print('Prüfsummen und Stand-IDs stimmen. Der Atlas startet ohne Neubau mit:')
    print('  python3 experimente/weltkarte/3d/serve_welt.py')
    return 0


if __name__ == '__main__':
    sys.exit(main())
