#!/usr/bin/env python3
"""Compare the relations on detail pages: published site against the preview.

For every entity a few pages are drawn from the local sitemaps, split at their
`sections` and compared by link target. So a relation that the published page
shows and the preview does not (Woher, Belohnungen, Voraussetzungen, Enthält,
Verkauft …) stands out.

    python3 tools/relation_vergleich.py
    python3 tools/relation_vergleich.py --je 10 --lokal http://127.0.0.1:8818
    python3 tools/relation_vergleich.py --entitaet aufgabe,gegenstand

Counts in a heading („Taten (308)“, „Wofür · 261“) are data, not relation, and
are dropped before the comparison. Only the German pages are compared.
"""
from __future__ import annotations

import argparse
import html as htmlmod
import json
import os
import random
import re
import urllib.error
import urllib.request
from pathlib import Path

LIVE = 'https://llb.sirhexalot.de'
LOKAL = 'http://127.0.0.1:8817'
DATEN = Path(os.environ.get('LLB_DATA')
             or (Path.home() / '.cache' / 'llb-php' / 'phpdata'))
SAAT = 20261207

ENTITAETEN = ['aufgabe', 'tat', 'gegenstand', 'rezept', 'titel', 'tugend',
              'fraktion', 'landmarke', 'instanz', 'set', 'haendler',
              'auftraggeber', 'region', 'gebiet', 'tausch', 'tauschware']


def hole(basis: str, pfad: str) -> str:
    anfrage = urllib.request.Request(basis + pfad, headers={'User-Agent': 'llb-abgleich'})
    with urllib.request.urlopen(anfrage, timeout=60) as antwort:
        return antwort.read().decode('utf-8', 'replace')


def klar(text: str) -> str:
    ohne = re.sub(r'(?s)<[^>]+>', '', text)
    return re.sub(r'\s+', ' ', htmlmod.unescape(ohne)).strip()


ABSCHNITT = re.compile(r'(?is)<section\b([^>]*)>(.*?)</section>')
KOPF = re.compile(r'(?is)<h[23]\b[^>]*>(.*?)</h[23]>')
KATALOG = re.compile(r'href="(/de/[a-z][a-z0-9-]*/[^"#?]+/)"')


def abschnitte(roh: str) -> dict[str, list[str]]:
    """heading -> sorted catalogue link targets inside that section."""
    ergebnis: dict[str, list[str]] = {}
    for treffer in ABSCHNITT.finditer(roh):
        koerper = treffer.group(2)
        kopf = KOPF.search(koerper)
        name = klar(kopf.group(1)) if kopf else ''
        name = re.sub(r'\s*(?:\(\d+\)|·\s*\d+)\s*$', '', name)
        if not name:
            continue
        ziele = sorted(set(KATALOG.findall(koerper)))
        if ziele:
            ergebnis[name] = sorted(set(ergebnis.get(name, [])) | set(ziele))
    return ergebnis


def stichproben(je: int, entitaeten: list[str], daten: Path) -> dict[str, list[str]]:
    seiten = json.loads((daten / 'sitemaps.json').read_text(encoding='utf-8'))['sections']
    zufall = random.Random(SAAT)
    ergebnis = {}
    for name in entitaeten:
        pfade = []
        for pfad, liste in seiten.items():
            if pfad.startswith('/de/%s/sitemap' % name):
                pfade += liste
        pfade = [s for s in pfade if re.search(r'/[0-9A-F]{6,}/$', s)]
        ergebnis[name] = zufall.sample(pfade, min(je, len(pfade)))
    return ergebnis


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--je', type=int, default=5, help='Seiten je Entität')
    parser.add_argument('--entitaet', default=','.join(ENTITAETEN),
                        help='Komma-getrennte Entitäten')
    parser.add_argument('--live', default=LIVE, help='published site')
    parser.add_argument('--lokal', default=LOKAL, help='preview server')
    parser.add_argument('--daten', type=Path, default=DATEN,
                        help='preview data directory with sitemaps.json')
    args = parser.parse_args()
    entitaeten = [e.strip() for e in args.entitaet.split(',') if e.strip()]

    probleme = 0
    geprueft = 0
    for name, seiten in stichproben(args.je, entitaeten, args.daten).items():
        print('\n== %s (%d Seiten)' % (name, len(seiten)))
        for pfad in seiten:
            try:
                live = abschnitte(hole(args.live, pfad))
            except urllib.error.HTTPError as ausnahme:
                if ausnahme.code == 404:
                    # A page the published site does not have yet: new locally,
                    # not a gap. Only the other direction is a problem.
                    print('  %s: nur lokal (live 404)' % pfad)
                else:
                    print('  %s: live nicht lesbar: %s' % (pfad, ausnahme))
                continue
            except Exception as ausnahme:  # noqa: BLE001
                print('  %s: live nicht lesbar: %s' % (pfad, ausnahme))
                continue
            try:
                lokal = abschnitte(hole(args.lokal, pfad))
            except Exception as ausnahme:  # noqa: BLE001
                print('  %s: lokal nicht lesbar: %s' % (pfad, ausnahme))
                probleme += 1
                continue
            geprueft += 1
            abweichungen = []
            for abschnitt in list(live) + [a for a in lokal if a not in live]:
                if abschnitt not in lokal:
                    abweichungen.append('Abschnitt nur live: %s' % abschnitt)
                    continue
                if abschnitt not in live:
                    abweichungen.append('Abschnitt nur lokal: %s' % abschnitt)
                    continue
                verloren = sorted(set(live[abschnitt]) - set(lokal[abschnitt]))
                gewonnen = sorted(set(lokal[abschnitt]) - set(live[abschnitt]))
                if verloren:
                    abweichungen.append('%s: %d Ziele fehlen lokal (%s)'
                                        % (abschnitt, len(verloren),
                                           ', '.join(verloren[:3])))
                if gewonnen:
                    abweichungen.append('%s: %d Ziele nur lokal (%s)'
                                        % (abschnitt, len(gewonnen),
                                           ', '.join(gewonnen[:3])))
            if abweichungen:
                probleme += 1
                print('  %s  (%d Abschnitte live, %d lokal)'
                      % (pfad, len(live), len(lokal)))
                for zeile in abweichungen:
                    print('      %s' % zeile)
            else:
                print('  %s  gleich (%d Abschnitte)' % (pfad, len(live)))
    print('\n%d Seiten geprüft, %d mit Abweichung' % (geprueft, probleme))
    return 1 if probleme else 0


if __name__ == '__main__':
    raise SystemExit(main())
