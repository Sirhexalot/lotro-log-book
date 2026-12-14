#!/usr/bin/env python3
"""Archive the local 3D-atlas state so it can be restored without a rebuild.

    python3 experimente/weltkarte/3d/stand_sichern.py
    python3 experimente/weltkarte/3d/stand_sichern.py --ziel /Volumes/backup
    python3 experimente/weltkarte/3d/stand_sichern.py --kompression gzip

One archive plus ``manifest.json`` (date, source paths, file count, size,
SHA-256 of the archive, stand ids and a full inventory of every ``~/.cache/llb-*``
entry with size) go into the target folder. Members are stored relative to the
home directory, so ``stand_zurueckspielen.py`` can restore into any root, not
only ``$HOME``.

What goes in: the terrain tiles and raw stands, the world viewer output, the
baked ground images, the house/mesh probes and the measurement folders that are
small enough or not reproducible without a rerun. What stays out is listed in
the manifest with size and reason: website release/build dirs, PHP, Twig and
browser caches (pure runtime copies) and helper files.

The generator inputs (client DATs) and the generators themselves are not part
of the archive: the archive holds what the generators produced.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = Path.home()
CACHE = HOME / '.cache'
TERRAIN = CACHE / 'llb-terrain'
WELTKARTE = CACHE / 'llb-weltkarte-3d'
BODEN = CACHE / 'llb-boden-back'
HAUSPROBE = CACHE / 'llb-haus-probe'
BODENPROBE = CACHE / 'llb-boden-probe'
ADLERPROBE = CACHE / 'llb-adler-probe'
STREAMPROBE = CACHE / 'llb-stream-probe'
STANDARD_ZIEL = CACHE / 'llb-stand'

# Included stands: generated atlas data plus the small probe/measurement
# folders. Order is the order of the manifest.
STAENDE = [
    ('gelaende', TERRAIN, 'Gelände-Kacheln, Rohstände und Stand-Manifest'),
    ('weltkarte', WELTKARTE, 'Viewer-Ausgaben: Welt, Einzelgebiete, Prüfbilder'),
    ('boden', BODEN, 'Gebackene Bodenbilder, meta.json, Vergleichsbilder'),
    ('hausprobe', HAUSPROBE, 'Mesh-Proben, Belege, Texturen'),
    ('bodenprobe', BODENPROBE, 'Materialproben des Bodens, Zellrohdaten'),
    ('adlerprobe', ADLERPROBE, 'Messbelege der Adler-/LOD-Probe'),
    ('streamprobe', STREAMPROBE, 'Messbilder der Streaming-Probe'),
]

# Runtime parts inside the archived stands: copies of the viewer bundle from
# the repository. The builders write them again without touching the client
# DATs, so a restore can leave them out (--ohne-laufzeit).
LAUFZEIT_NAMEN = {'welt.html', 'welt.css', 'welt.js',
                  'viewer.html', 'viewer.css', 'viewer.js'}

# Subfolders of included stands that are caches of other work, not atlas data.
UNTER_AUSSCHLUSS = {
    'gelaende': {
        'twig-test': 'Twig-Cache des Vorschauservers (Laufzeit)',
        'twig-preview': 'Twig-Cache des Vorschauservers (Laufzeit)',
        'twig-browser-test': 'Twig-Cache des Vorschauservers (Laufzeit)',
        'browser': 'Browser-Prüfbilder der Website, nicht Atlas',
    },
}

AUSGESCHLOSSEN = {'.DS_Store', '__pycache__'}
KOMPRESSION = {
    'zstd': ('.tar.zst', ['zstd', '-q', '-T0', '-3', '-c'], 'zstd -3, alle Kerne'),
    'gzip': ('.tar.gz', ['gzip', '-1', '-c'], 'gzip -1'),
    'keine': ('.tar', None, 'ohne Kompression'),
}

# Everything under ~/.cache/llb-* that is not part of the atlas. The inventory
# lists all of it with size; these texts say why it stays out.
NICHT_GESICHERT = {
    'llb-backup': ('Sicherungen fremder Arbeitsstände (Patches, Plugin-Exporte), kein Atlasstand', False),
    'llb-catalogue': ('Katalog-Build der Website, aus den Repo-Generatoren neu baubar', True),
    'llb-catalogue-reference': ('Referenzkatalog der Website, neu baubar', True),
    'llb-check-abenteuer': ('Prüfbilder der Abenteuerübersicht (Website)', True),
    'llb-check-abenteuer2': ('Prüfbilder der Abenteuerübersicht (Website)', True),
    'llb-datenlauf': ('Datenlauf der Website, neu baubar', True),
    'llb-gegenstand-luecken': ('Gegenstands-Lückenbericht der Website', True),
    'llb-innenkarten': ('Innenkarten der Website-Vendoren, aus dem DAT neu baubar', True),
    'llb-instance-icons': ('Instanz-Symbole der Website', True),
    'llb-instance-map-export': ('Instanzkarten der Website, aus dem DAT neu baubar', True),
    'llb-instance-map-preview': ('Instanzkarten-Vorschau der Website', True),
    'llb-instanz-beute': ('Instanzbeute-Daten der Website', True),
    'llb-lupa': ('Lua-Laufzeitumgebung der Daten-Generatoren', False),
    'llb-php': ('PHP-Daten, Twig- und Composer-Cache des Vorschauservers (Laufzeit, neu baubar)', True),
    'llb-plugin': ('Plugin-Datenexport, nicht Atlas', True),
    'llb-pw': ('Playwright-Browser-Cache (reine Laufzeit-Kopie)', True),
    'llb-release': ('Website-Release-Build, mit build_release.py neu baubar', True),
    'llb-tailwind': ('Tailwind-Werkzeug der Website', True),
    'llb-truhen': ('Truhendaten der Website', True),
    'llb-wine': ('Wine-Umgebung (Laufzeit)', False),
    'llb-wine-bin': ('Wine-Startskript (Laufzeit)', False),
    'llb-wine-dist': ('Wine-Verteilung (Laufzeit)', False),
    'llb-wine-prefix': ('Wine-Präfix (Laufzeit)', False),
    'llb-stand': ('Zielordner dieses Archivs, wird nicht rekursiv gesichert', None),
}
DATEI_GRUND = {
    'llb-datenlauf-2026-12-08.sh': 'Hilfsskript im Cache, kein Datenstand',
    'llb-facet-vergleich.py': 'Vergleichsskript der Website, kein Datenstand',
    'llb-filter-vergleich.py': 'Vergleichsskript der Website, kein Datenstand',
    'llb-htaccess': 'Konfigurationskopie, kein Datenstand',
    'llb-items-build-scoped.py': 'Hilfsskript im Cache, kein Datenstand',
    'llb-items-verify-live.py': 'Hilfsskript im Cache, kein Datenstand',
    'llb-noscript-live-check.py': 'Hilfsskript der Website, kein Datenstand',
    'llb-noscript-release.py': 'Hilfsskript der Website, kein Datenstand',
    'llb-ratgeber-live.js': 'Messskript der Website, kein Datenstand',
    'llb-relation-vergleich.py': 'Vergleichsskript der Website, kein Datenstand',
    'llb-status-fehler.txt': 'Prüfbericht der Website, kein Datenstand',
}
DATEI_PRAEFIX = [
    ('llb-marksteine-', 'Kartenprüfbilder der Website (Marker)'),
    ('llb-dot-', 'Markerprüfbilder der Website'),
    ('llb-map-check', 'Kartenprüfbild der Website'),
]
ORDNER_PRAEFIX = [
    ('llb-terrain-repro-', 'Reproduktionstest des Geländes, regenerierbarer Prüfstand'),
]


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


def messe(pfad: Path) -> tuple[int, int]:
    """Files and bytes below a path (all files, no exclusions)."""
    if pfad.is_file():
        return 1, pfad.lstat().st_size
    dateien = bytes_wert = 0
    for wurzel, _, namen in os.walk(pfad, followlinks=False):
        for name in namen:
            try:
                bytes_wert += (Path(wurzel) / name).lstat().st_size
                dateien += 1
            except OSError:
                pass
    return dateien, bytes_wert


def sammle(quelle: Path, ausschluss: dict[Path, str]) -> tuple[list[Path], list[Path], list[dict]]:
    """Files and directories of one stand, minus caches and macOS metadata.

    ``ausschluss`` maps an exact absolute path to its reason; a name alone is
    not enough because the processed stand ``public/<id>`` shares its name with
    the raw stand ``<id>``.
    """
    dateien: list[Path] = []
    ordner: list[Path] = []
    ausgelassen: list[dict] = []
    for eintrag in sorted(quelle.iterdir()) if quelle.is_dir() else []:
        if eintrag.name in AUSGESCHLOSSEN:
            continue
        if eintrag.is_dir() and eintrag in ausschluss:
            zahl, groesse_wert = messe(eintrag)
            ausgelassen.append({'name': eintrag.name, 'pfad': str(eintrag),
                                'mitglied': mitglied(eintrag),
                                'dateien': zahl, 'bytes': groesse_wert,
                                'grund': ausschluss[eintrag]}
            )
    for wurzel, unterordner, namen in os.walk(quelle, followlinks=False):
        unterordner[:] = sorted(d for d in unterordner
                                if d not in AUSGESCHLOSSEN
                                and (Path(wurzel) / d) not in ausschluss)
        ordner.append(Path(wurzel))
        for name in sorted(namen):
            if name in AUSGESCHLOSSEN:
                continue
            dateien.append(Path(wurzel) / name)
    return dateien, ordner, ausgelassen


def mitglied(pfad: Path) -> str:
    """Archive member: the path relative to the home directory."""
    try:
        return pfad.relative_to(HOME).as_posix()
    except ValueError:
        raise SystemExit('Quelle liegt nicht unter %s: %s' % (HOME, pfad))


def unter(pfad: str, wurzel: str) -> bool:
    return pfad == wurzel or pfad.startswith(wurzel.rstrip('/') + '/')


def ist_laufzeit(name: str) -> bool:
    return name in LAUFZEIT_NAMEN


def stand_ids() -> dict:
    """The ids that identify the state: terrain stand, navigation, houses."""
    ids: dict = {}
    terrain_manifest = TERRAIN / 'public' / 'manifest.json'
    if terrain_manifest.is_file():
        daten = json.loads(terrain_manifest.read_text(encoding='utf-8'))
        ids['gelaende_version'] = daten.get('version')
        ids['gelaende_schema'] = daten.get('schema')
        ids['gelaende_origin'] = daten.get('origin')
        ids['gelaende_kachelgroesse'] = daten.get('tileSize')
    if (TERRAIN / 'public').is_dir():
        ids['gelaende_public_staende'] = sorted(
            p.name for p in (TERRAIN / 'public').iterdir()
            if p.is_dir() and re.fullmatch(r'[0-9a-f]{12}', p.name))
    ids['gelaende_rohstaende'] = sorted(
        p.name for p in TERRAIN.iterdir()
        if p.is_dir() and re.fullmatch(r'[0-9a-f]{12}', p.name))
    navigation = WELTKARTE / 'navigation-de.json'
    if navigation.is_file():
        ids['navigation_sha256'], _ = sha256_datei(navigation)
        nav = json.loads(navigation.read_text(encoding='utf-8'))
        ids['navigation_regionen'] = len(nav)
        ids['navigation_gebiete'] = sum(len(region.get('maps', [])) for region in nav)
    haeuser = WELTKARTE / 'welt' / 'haeuser-1.json'
    if haeuser.is_file():
        ids['haeuser_sha256'], _ = sha256_datei(haeuser)
        ids['haeuser_anzahl'] = len(json.loads(haeuser.read_text(encoding='utf-8')))
    meta = WELTKARTE / 'welt' / 'meta.json'
    if meta.is_file():
        ids['welt_meta_sha256'], _ = sha256_datei(meta)
        daten = json.loads(meta.read_text(encoding='utf-8'))
        ids['welt_marker'] = daten.get('regions')
        ids['welt_hausregionen'] = daten.get('houseRegions')
    boden_meta = BODEN / 'meta.json'
    if boden_meta.is_file():
        ids['boden_meta_sha256'], _ = sha256_datei(boden_meta)
        daten = json.loads(boden_meta.read_text(encoding='utf-8'))
        ids['boden_bloecke'] = len(daten.get('blocks', {}))
    for name in ('befund.py', 'befund2.py', 'befund3.py', 'mesh-evidence.txt'):
        if (HAUSPROBE / name).is_file():
            ids.setdefault('hausprobe_belege', []).append(name)
    return ids


def einstufung(pfad: Path) -> tuple[bool, bool | None, str]:
    """Is this llb-* entry archived? Reason, and whether it is regenerable."""
    name = pfad.name
    if name in {pfad.name for _, pfad, _ in STAENDE}:
        return True, False, ''
    if name in NICHT_GESICHERT:
        return False, NICHT_GESICHERT[name][1], NICHT_GESICHERT[name][0]
    if pfad.is_file():
        if name.endswith('.log'):
            return False, True, 'Server-Log der lokalen Vorschau (Laufzeit)'
        for praefix, grund in DATEI_PRAEFIX:
            if name.startswith(praefix):
                return False, True, grund
        grund = DATEI_GRUND.get(name, 'Hilfsdatei im Cache, kein Datenstand')
        return False, False, grund
    for praefix, grund in ORDNER_PRAEFIX:
        if name.startswith(praefix):
            return False, True, grund
    return False, None, 'nicht als Atlas-Stand erkannt, nicht aufgenommen'


def inventar(ausgelassen: list[dict]) -> list[dict]:
    """Every ~/.cache/llb-* entry with size and decision."""
    zeilen = []
    for eintrag in sorted(CACHE.glob('llb-*')):
        zahl, groesse_wert = messe(eintrag)
        gesichert, regenerierbar, grund = einstufung(eintrag)
        zeilen.append({
            'name': eintrag.name,
            'pfad': str(eintrag),
            'mitglied': mitglied(eintrag) if gesichert else '',
            'art': 'datei' if eintrag.is_file() else 'ordner',
            'dateien': zahl,
            'bytes': groesse_wert,
            'gesichert': gesichert,
            'regenerierbar': regenerierbar,
            'grund': grund,
        })
    zeilen.extend({'art': 'ordner', 'regenerierbar': True, 'gesichert': False, **teil}
                  for teil in ausgelassen)
    return zeilen


def archiv_name(ziel: Path, endung: str) -> Path:
    stempel = datetime.now().strftime('%Y%m%d-%H%M')
    kandidat = ziel / ('weltkarte-stand-%s%s' % (stempel, endung))
    nummer = 2
    while kandidat.exists():
        kandidat = ziel / ('weltkarte-stand-%s-%d%s' % (stempel, nummer, endung))
        nummer += 1
    return kandidat


def schreibe_archiv(archiv: Path, kompression: str,
                    dateien: list[Path], ordner: list[Path],
                    staende: list[dict]) -> dict:
    """Pack the archive and count what actually went in.

    The counts come from the very members written, so manifest and archive
    cannot drift apart when a file changes between scanning and packing.
    """
    endung, befehl, _ = KOMPRESSION[kompression]
    if not archiv.name.endswith(endung):
        raise SystemExit('Endung passt nicht: %s' % archiv)
    teil = archiv.with_name(archiv.name + '.part')
    ziel_datei = teil.open('wb')
    prozess = None
    strom = ziel_datei
    if befehl is not None:
        if shutil.which(befehl[0]) is None:
            ziel_datei.close()
            raise SystemExit('%s nicht gefunden; --kompression gzip oder keine' % befehl[0])
        prozess = subprocess.Popen(befehl, stdin=subprocess.PIPE, stdout=ziel_datei)
        strom = prozess.stdin
    zaehler = {
        'dateien': 0,
        'bytes': 0,
        'je_stand': {s['mitglied']: {'dateien': 0, 'bytes': 0} for s in staende},
        'laufzeit': {'dateien': 0, 'bytes': 0},
        'fehlend': [],
    }
    fehler = None
    try:
        with tarfile.open(fileobj=strom, mode='w|', format=tarfile.PAX_FORMAT) as tar:
            for pfad in ordner:
                try:
                    tar.add(str(pfad), arcname=mitglied(pfad), recursive=False)
                except FileNotFoundError:
                    zaehler['fehlend'].append(str(pfad))
            for nummer, pfad in enumerate(dateien, 1):
                name = mitglied(pfad)
                try:
                    info = tar.gettarinfo(str(pfad), arcname=name)
                    if info.isreg():
                        # Read first, then declare the real length: a file that
                        # another run rewrites mid-flight cannot corrupt the
                        # stream or drift from the manifest.
                        daten = pfad.read_bytes()
                        info.size = len(daten)
                        tar.addfile(info, io.BytesIO(daten))
                    else:
                        tar.addfile(info)
                except FileNotFoundError:
                    zaehler['fehlend'].append(str(pfad))
                    continue
                if info.isreg():
                    zaehler['dateien'] += 1
                    zaehler['bytes'] += info.size
                    for mitglied_name in zaehler['je_stand']:
                        if unter(name, mitglied_name):
                            zaehler['je_stand'][mitglied_name]['dateien'] += 1
                            zaehler['je_stand'][mitglied_name]['bytes'] += info.size
                            break
                    if ist_laufzeit(pfad.name):
                        zaehler['laufzeit']['dateien'] += 1
                        zaehler['laufzeit']['bytes'] += info.size
                if nummer % 20000 == 0:
                    print('  %d Dateien gepackt …' % nummer, flush=True)
    except BaseException as ausnahme:  # noqa: BLE001 - re-raised below
        fehler = ausnahme
    finally:
        if prozess is not None:
            try:
                prozess.stdin.close()
            except BrokenPipeError:
                pass
            code = prozess.wait()
            ziel_datei.close()
            if fehler is None and code != 0:
                fehler = SystemExit('%s endete mit Code %d' % (befehl[0], code))
        else:
            ziel_datei.close()
    if fehler is not None:
        print('Unvollständiges Archiv liegt als %s' % teil, file=sys.stderr)
        raise fehler
    os.replace(teil, archiv)
    return zaehler


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--ziel', type=Path, default=STANDARD_ZIEL,
                        help='Zielordner für Archiv und manifest.json (Standard: %(default)s)')
    parser.add_argument('--kompression', choices=sorted(KOMPRESSION), default='zstd',
                        help='Archivformat (Standard: %(default)s)')
    parser.add_argument('--ohne-rohstaende', action='store_true',
                        help='Rohstände (heruntergeladene Kacheln) nicht mitsichern, nur die verarbeiteten Stände')
    args = parser.parse_args()

    fehlend = [str(pfad) for _, pfad, _ in STAENDE if not pfad.exists()]
    if fehlend:
        raise SystemExit('Fehlende Stände:\n  ' + '\n  '.join(fehlend))

    ziel = args.ziel.expanduser().resolve()
    ziel.mkdir(parents=True, exist_ok=True)
    endung = KOMPRESSION[args.kompression][0]

    print('Sichere 3D-Atlas nach %s' % ziel)
    beginn = time.monotonic()
    eintraege = []
    alle_dateien: list[Path] = []
    alle_ordner: list[Path] = []
    ausgelassen: list[dict] = []
    laufzeit: list[str] = []
    for ident, pfad, beschreibung in STAENDE:
        ausschluss = {pfad / name: grund
                      for name, grund in UNTER_AUSSCHLUSS.get(ident, {}).items()}
        if args.ohne_rohstaende and ident == 'gelaende':
            for kind in pfad.iterdir():
                if kind.is_dir() and re.fullmatch(r'[0-9a-f]{12}', kind.name):
                    ausschluss[kind] = 'Rohstand (heruntergeladene Kacheln), mit --ohne-rohstaende ausgelassen'
        dateien, ordner, weg = sammle(pfad, ausschluss)
        ausgelassen.extend(weg)
        bytes_wert = sum(d.lstat().st_size for d in dateien)
        eigen_laufzeit = [mitglied(d) for d in dateien if ist_laufzeit(d.name)]
        eigen_laufzeit_bytes = sum((HOME / m).lstat().st_size for m in eigen_laufzeit)
        laufzeit.extend(eigen_laufzeit)
        eintraege.append({
            'id': ident,
            'pfad': str(pfad),
            'mitglied': mitglied(pfad),
            'art': 'ordner',
            'beschreibung': beschreibung,
            'dateien': len(dateien),
            'bytes': bytes_wert,
            'laufzeit_teile': eigen_laufzeit,
            'laufzeit_bytes': eigen_laufzeit_bytes,
        })
        alle_dateien.extend(dateien)
        alle_ordner.extend(o for o in ordner if o != pfad)
        print('  %-10s %7d Dateien  %9s  %s'
              % (ident, len(dateien), groesse(bytes_wert), mitglied(pfad)))
    archiv = archiv_name(ziel, endung)
    print('Schreibe %s (%s) …' % (archiv.name, KOMPRESSION[args.kompression][2]), flush=True)
    zaehler = schreibe_archiv(archiv, args.kompression, alle_dateien, alle_ordner, eintraege)
    dauer = time.monotonic() - beginn
    for eintrag in eintraege:
        ist = zaehler['je_stand'][eintrag['mitglied']]
        if ist['dateien'] != eintrag['dateien'] or ist['bytes'] != eintrag['bytes']:
            print('  Hinweis: %s hat sich während des Laufs geändert (%d Dateien statt %d)'
                  % (eintrag['id'], ist['dateien'], eintrag['dateien']))
        eintrag['dateien'] = ist['dateien']
        eintrag['bytes'] = ist['bytes']
    gesamt_bytes = zaehler['bytes']
    if zaehler['fehlend']:
        print('  Hinweis: %d Dateien verschwanden während des Laufs und fehlen im Archiv'
              % len(zaehler['fehlend']))

    print('Berechne SHA-256 …', flush=True)
    archiv_sha, archiv_bytes = sha256_datei(archiv)
    ids = stand_ids()
    zeilen = inventar(ausgelassen)
    nicht_gesichert = [z for z in zeilen if not z['gesichert']]
    manifest = {
        'schema': 2,
        'werkzeug': 'stand_sichern.py',
        'erstellt': datetime.now().astimezone().isoformat(timespec='seconds'),
        'wurzel': str(HOME),
        'archiv': archiv.name,
        'archiv_pfad': str(archiv),
        'archiv_bytes': archiv_bytes,
        'archiv_sha256': archiv_sha,
        'kompression': KOMPRESSION[args.kompression][2],
        'dauer_sekunden': round(dauer, 1),
        'dateien': zaehler['dateien'],
        'bytes': gesamt_bytes,
        'fehlend_anzahl': len(zaehler['fehlend']),
        'fehlend_waehrend_sicherung': zaehler['fehlend'][:50],
        'ausgeschlossen': sorted(AUSGESCHLOSSEN),
        'ohne_rohstaende': args.ohne_rohstaende,
        'stand_ids': ids,
        'staende': eintraege,
        'laufzeit': {
            'hinweis': ('Kopien des Viewer-Bundles aus dem Repository; build_welt.py und '
                        'build_bree.py schreiben sie ohne DAT-Lauf neu. Beim Zurückspielen '
                        'mit --ohne-laufzeit auslassen.'),
            'teile': sorted(laufzeit),
            'dateien': zaehler['laufzeit']['dateien'],
            'bytes': zaehler['laufzeit']['bytes'],
        },
        'inventar': zeilen,
        'nicht_gesichert': nicht_gesichert,
    }
    manifest_pfad = ziel / 'manifest.json'
    manifest_pfad.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + '\n',
                             encoding='utf-8')

    print()
    print('Prüfung aller ~/.cache/llb-* (%d Einträge):' % len(zeilen))
    for zeile in zeilen:
        if zeile['gesichert']:
            print('  gesichert      %-28s %9s  %s' % (zeile['name'], groesse(zeile['bytes']), zeile['mitglied']))
        else:
            print('  nicht gesichert %-28s %9s  %s' % (zeile['name'], groesse(zeile['bytes']), zeile['grund']))
    print()
    print('Fertig in %.1f s' % dauer)
    print('Archiv:    %s (%s)' % (archiv, groesse(archiv_bytes)))
    print('SHA-256:   %s' % archiv_sha)
    print('Inhalt:    %d Dateien, %s (unkomprimiert)' % (zaehler['dateien'], groesse(gesamt_bytes)))
    print('Laufzeit:  %d Kopien, %s (beim Zurückspielen mit --ohne-laufzeit auslassbar)'
          % (len(laufzeit), groesse(zaehler['laufzeit']['bytes'])))
    print('Manifest:  %s' % manifest_pfad)
    print('Stand:     Gelände %s · navigation %s… · Häuser %s…'
          % (ids.get('gelaende_version', '?'), str(ids.get('navigation_sha256', '?'))[:12],
             str(ids.get('haeuser_sha256', '?'))[:12]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
