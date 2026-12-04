#!/usr/bin/env python3
"""Upload the chat trial's private environment file (key, password hash).

The file holds the OpenRouter key and the Basic-auth hash; it must never land
in the repository or the release folder. This tool reads `phptmp/llb-chat.env`
from the checkout and writes the same path on the server, using the FTP access
from `~/.config/mql-upload.conf`.

    python3 tools/chat_umgebung.py            # upload
    python3 tools/chat_umgebung.py --dry-run  # only report what would happen
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import upload  # noqa: E402

LOKAL = ROOT / 'phptmp' / 'llb-chat.env'
ZIEL = 'phptmp/llb-chat.env'


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--quelle', type=Path, default=LOKAL)
    parser.add_argument('--ziel', default=ZIEL)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()

    if not args.quelle.is_file():
        raise SystemExit('MISSING: %s' % args.quelle)
    inhalt = args.quelle.read_text(encoding='utf-8')
    if 'OPENROUTER_API_KEY=' not in inhalt or inhalt.count('OPENROUTER_API_KEY=') != 1:
        raise SystemExit('Kein OPENROUTER_API_KEY in %s' % args.quelle)
    if 'CHAT_PASSWORT_HASH=' not in inhalt:
        raise SystemExit('Kein CHAT_PASSWORT_HASH in %s' % args.quelle)
    rechte = args.quelle.stat().st_mode & 0o777
    if rechte & 0o077:
        print('WARNUNG: %s ist für andere lesbar (chmod 600 empfohlen).' % args.quelle)

    if args.dry_run:
        print('Würde %s nach %s hochladen (%d Bytes).' % (args.quelle, args.ziel, len(inhalt)))
        return 0

    daten = upload.lies_konfig()
    ftp = upload.verbinde(daten)
    try:
        # The FTP account starts at the home directory; the site lives below it.
        ftp.cwd(str(daten['path']).rstrip('/'))
        ziel = Path(args.ziel)
        upload.stelle_sicher(ftp, str(ziel.parent))
        with args.quelle.open('rb') as quelle:
            ftp.storbinary('STOR ' + ziel.name, quelle)
        try:
            ftp.sendcmd('SITE CHMOD 600 ' + ziel.name)
        except Exception:  # noqa: BLE001 - some servers refuse SITE CHMOD
            pass
        groesse = upload.vorhandene_groesse(ftp, ziel.name)
        print('Hochgeladen: %s (%s Bytes)' % (args.ziel, groesse))

        # The host keeps private env files next to public_html; the page
        # searches there too, so a copy survives a changed document root.
        try:
            ftp.cwd('/')
            with args.quelle.open('rb') as quelle:
                ftp.storbinary('STOR llb-chat.env', quelle)
            try:
                ftp.sendcmd('SITE CHMOD 600 llb-chat.env')
            except Exception:  # noqa: BLE001
                pass
            print('Hochgeladen: /llb-chat.env (%s Bytes)'
                  % upload.vorhandene_groesse(ftp, 'llb-chat.env'))
        except Exception as fehler:  # noqa: BLE001 - the copy is optional
            print('Hinweis: kein Zugriff auf /llb-chat.env (%s)' % fehler)
    finally:
        try:
            ftp.quit()
        except Exception:  # noqa: BLE001
            ftp.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
