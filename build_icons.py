#!/usr/bin/env python3
"""Collect the item symbols the site needs, one WebP file per symbol ID.

The client stores an item's artwork as a 32×32 symbol. Decoded PNG files live
in `../lotro-data/item-icons/`; this script takes the
IDs from our own item export, so only symbols the site actually shows are
copied. One file serves every item with that symbol and all three languages.

    python3 build_icons.py             # writes web/bild/items/
    python3 build_icons.py --pruefen   # only report missing symbols

Output: `web/bild/items/<symbol>.webp` (lossless, 32×32) and
`daten/icons.json` with the source, counts and every missing ID.
Missing symbols are reported, never replaced by a made-up picture. The script
is read-only towards the client, Companion and the other data files.
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from instanzbeute_items import lade_beute, truhen_ids

HIER = Path(__file__).resolve().parent
DATEN = HIER / 'daten'
ZIEL = HIER / 'web' / 'bild' / 'items'
QUELLE = HIER.parent / 'lotro-data' / 'item-icons'


def symbole():
    """Symbol ID -> one example ID, from every item, mount and virtue shown."""
    items = json.loads((DATEN / 'items.json').read_text(encoding='utf-8'))['items']
    gefunden = {}
    for iid, eintrag in items.items():
        symbol = eintrag.get('ic')
        if symbol:
            gefunden.setdefault(str(symbol), iid)
    # Mounts carry skill icons, not item symbols; the same 32×32 tile folder
    # serves them, so one exporter fills both.
    reittiere = DATEN / 'reittiere.json'
    if reittiere.is_file():
        for ident, eintrag in json.loads(reittiere.read_text(encoding='utf-8'))['reittiere'].items():
            for symbol in [eintrag.get('icon')] + [v.get('icon') for v in eintrag.get('variants') or []]:
                if symbol:
                    gefunden.setdefault(str(symbol), ident)
    # Virtue icons come from the trait record of the 2026-12-15 catalogue.
    tugenden = DATEN / 'tugenden.json'
    if tugenden.is_file():
        for ident, eintrag in json.loads(tugenden.read_text(encoding='utf-8')).get('eintraege', {}).items():
            symbol = eintrag.get('ic')
            if symbol:
                gefunden.setdefault(str(symbol), ident)
    return gefunden, items


def main():
    optionen = argparse.ArgumentParser(description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    optionen.add_argument('--quelle', type=Path, default=QUELLE)
    optionen.add_argument('--ziel', type=Path, default=ZIEL)
    optionen.add_argument('--pruefen', action='store_true',
                          help='write nothing, only compare the needed IDs with the source')
    optionen.add_argument('--nur-instanzbeute', action='store_true',
                          help='export chest loot icons only, without changing the catalogue manifest')
    args = optionen.parse_args()

    try:
        from PIL import Image
    except ImportError:
        print('Pillow missing: python3 -m pip install pillow', file=sys.stderr)
        return 2
    if not args.quelle.is_dir():
        print('MISSING: %s' % args.quelle, file=sys.stderr)
        return 2

    if args.nur_instanzbeute:
        from build_gegenstandssuche import roh_export
        ids = truhen_ids(lade_beute())
        benoetigt = {str(row['ic']): iid for iid, row in roh_export().items()
                     if iid in ids and row.get('ic')}
        items = ids
    else:
        benoetigt, items = symbole()
    if not args.pruefen:
        args.ziel.mkdir(parents=True, exist_ok=True)

    vorhanden, geschrieben, fehlend = set(), 0, []
    gesamt = 0
    for nummer, (symbol, beispiel) in enumerate(sorted(benoetigt.items()), 1):
        quelle = args.quelle / (symbol + '.png')
        datei = args.ziel / (symbol + '.webp')
        if not quelle.is_file():
            fehlend.append({'symbol': symbol, 'item': beispiel})
            continue
        if datei.is_file() and datei.stat().st_size:
            vorhanden.add(symbol)
            gesamt += datei.stat().st_size
            continue
        if args.pruefen:
            vorhanden.add(symbol)
            continue
        with Image.open(quelle) as bild:
            bild = bild.convert('RGBA')
            if bild.size != (32, 32):
                print('  %s: unexpected size %s' % (symbol, bild.size), file=sys.stderr)
            bild.save(datei, 'WEBP', lossless=True, method=6)
        vorhanden.add(symbol)
        geschrieben += 1
        gesamt += datei.stat().st_size
        if nummer % 500 == 0:
            print('  %d/%d' % (nummer, len(benoetigt)))

    if fehlend:
        print('MISSING SYMBOLS: %d (first: %s)' % (len(fehlend), fehlend[:3]), file=sys.stderr)
    if args.pruefen:
        print('Symbols needed: %d, available: %d, missing: %d' %
              (len(benoetigt), len(vorhanden), len(fehlend)))
        return 1 if fehlend else 0

    print('Symbols: %d needed, %d present (%d new, %d skipped), %d missing' %
          (len(benoetigt), len(vorhanden), geschrieben,
           len(vorhanden) - geschrieben, len(fehlend)))
    print('  %.1f MB in %s' % (gesamt / 1048576, args.ziel))
    if args.nur_instanzbeute:
        return 1 if fehlend else 0

    manifest = {
        'created_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'source': str(args.quelle),
        'source_sha256': hashlib.sha256(b''.join(
            p.name.encode() + b'\0' + p.read_bytes()
            for p in sorted(args.quelle.glob('*.png')))).hexdigest(),
        'items': len(items),
        'symbols': len(benoetigt),
        'written': len(vorhanden),
        'new': geschrieben,
        'bytes': gesamt,
        'missing': fehlend,
    }
    (DATEN / 'icons.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + '\n',
                                     encoding='utf-8')
    return 1 if fehlend else 0


if __name__ == '__main__':
    raise SystemExit(main())
