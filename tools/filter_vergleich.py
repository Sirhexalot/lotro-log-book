#!/usr/bin/env python3
"""Compare the filters of every catalogue page: published site against the preview.

The catalogue list pages build their filter server-side (`<fieldset>` with a
`<legend>` and checkbox options that carry their count). This tool reads the
groups, their options and the counts from both sides and reports what only one
side has. For the finder pages, whose filter is built in the browser, use
`tools/filter_vergleich_finder.py`.

    python3 tools/filter_vergleich.py
    python3 tools/filter_vergleich.py --lokal http://127.0.0.1:8818
    python3 tools/filter_vergleich.py /de/haendler/ /de/titel/

Only the German pages are compared: the filter structure is the same in every
language, the labels differ by translation.
"""
from __future__ import annotations

import argparse
import html as htmlmod
import re
import sys
import urllib.request

LIVE = 'https://llb.sirhexalot.de'
LOKAL = 'http://127.0.0.1:8817'

SEITEN = [
    '/de/auftraggeber/',
    '/de/boss/',
    '/de/fraktion/',
    '/de/haendler/',
    '/de/instanz/',
    '/de/landmarke/',
    '/de/set/',
    '/de/tausch/',
    '/de/titel/',
    '/de/vorkommen/',
]

LABEL = re.compile(r'(?is)<label\b([^>]*)>(.*?)</label>')
LEGEND = re.compile(r'(?is)<legend\b[^>]*>(.*?)</legend>')
INPUT = re.compile(r'(?is)<input\b([^>]*)>')
NAME = re.compile(r'name="([^"]*)"')
TYP = re.compile(r'type="([^"]*)"')
KLEIN = re.compile(r'(?is)<small\b[^>]*>(.*?)</small>')
ZWEIG = re.compile(r'(?is)<legend\b[^>]*>(.*?)</legend>|<label\b([^>]*)>(.*?)</label>')


def hole(basis: str, pfad: str) -> str:
    anfrage = urllib.request.Request(basis + pfad, headers={'User-Agent': 'llb-abgleich'})
    with urllib.request.urlopen(anfrage, timeout=60) as antwort:
        return antwort.read().decode('utf-8', 'replace')


def klar(text: str) -> str:
    ohne = re.sub(r'(?s)<[^>]+>', '', text)
    return re.sub(r'\s+', ' ', htmlmod.unescape(ohne)).strip()


def facetten(roh: str) -> dict[str, list[tuple[str, str, str]]]:
    """legend -> [(form name, option label, count)] in page order."""
    gruppen: dict[str, list[tuple[str, str, str]]] = {}
    offen = None
    for treffer in ZWEIG.finditer(roh):
        if treffer.group(1) is not None:
            offen = klar(treffer.group(1)) or 'ohne Überschrift'
            gruppen.setdefault(offen, [])
            continue
        innen = treffer.group(3) or ''
        eingabe = INPUT.search(innen)
        if not eingabe:
            continue
        attribute = eingabe.group(1)
        if (TYP.search(attribute) or [None, 'text'])[1] not in ('checkbox', 'radio'):
            continue
        name = (NAME.search(attribute) or [None, ''])[1]
        beschriftung = klar(re.sub(r'(?is)<small\b.*?</small>', '', innen))
        zahl = (KLEIN.search(innen) or [None, ''])[1]
        gruppen.setdefault(offen or 'ohne Überschrift', [])
        gruppen[offen or 'ohne Überschrift'].append(
            (name, beschriftung, klar(zahl) if zahl else ''))
    return {k: v for k, v in gruppen.items() if v}


def vergleiche(pfad: str, live: str, lokal: str) -> int:
    try:
        a = facetten(hole(live, pfad))
    except Exception as ausnahme:  # noqa: BLE001
        print('%s: live nicht lesbar: %s' % (pfad, ausnahme))
        return 0
    try:
        b = facetten(hole(lokal, pfad))
    except Exception as ausnahme:  # noqa: BLE001
        print('%s: lokal nicht lesbar: %s' % (pfad, ausnahme))
        return 1

    print('\n%s' % pfad)
    print('  Gruppen live %d, lokal %d' % (len(a), len(b)))
    fehler = 0
    for gruppe in list(a) + [g for g in b if g not in a]:
        la, lb = a.get(gruppe), b.get(gruppe)
        if lb is None:
            print('  NUR LIVE: Gruppe %s (%d Optionen)' % (gruppe, len(la or [])))
            fehler += 1
            continue
        if la is None:
            print('  NUR LOKAL: Gruppe %s (%d Optionen)' % (gruppe, len(lb)))
            continue
        sa = {(n, t) for n, t, _ in la}
        sb = {(n, t) for n, t, _ in lb}
        zahl_a = {t: z for _, t, z in la}
        zahl_b = {t: z for _, t, z in lb}
        nur_live = sorted(sa - sb)
        nur_lokal = sorted(sb - sa)
        anders = [(t, zahl_a[t], zahl_b[t]) for (n, t) in sa & sb
                  if zahl_a.get(t) and zahl_b.get(t) and zahl_a[t] != zahl_b[t]]
        if nur_live or nur_lokal or anders:
            fehler += 1
            stand = 'ABWEICHUNG'
        else:
            stand = 'gleich'
        print('  %-38s %3d/%3d Optionen  %s' % (gruppe, len(la), len(lb), stand))
        for n, t in nur_live[:6]:
            print('      nur live: %s (%s)' % (t, n))
        for n, t in nur_lokal[:6]:
            print('      nur lokal: %s (%s)' % (t, n))
        for t, x, y in anders[:8]:
            print('      Zahl %s: live %s, lokal %s' % (t, x, y))
        if len(anders) > 8:
            print('      … %d weitere Zahlen' % (len(anders) - 8))
    return fehler


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('seiten', nargs='*', help='Pfade; ohne Angabe alle bekannten')
    parser.add_argument('--live', default=LIVE, help='published site')
    parser.add_argument('--lokal', default=LOKAL, help='preview server')
    args = parser.parse_args()
    seiten = args.seiten or SEITEN
    betroffen = 0
    for pfad in seiten:
        if vergleiche(pfad, args.live, args.lokal):
            betroffen += 1
    print('\nSeiten mit Abweichung: %d von %d' % (betroffen, len(seiten)))
    return 1 if betroffen else 0


if __name__ == '__main__':
    raise SystemExit(main())
