#!/usr/bin/env python3
"""Check that every page loads the stylesheets its own markup needs.

    python3 tools/pruefe_css_seiten.py [--basis http://127.0.0.1:8817]
                                      [--sprache de|en|fr] [--max-probleme 20]

The catalogue shell links the same component files on most pages, and since
08.12.2026 the result browser (list pages) skips the nine files it cannot use.
That split is safe only while every class a page actually renders is defined
in one of the files that page links. This tool renders the pages of a running
preview and reports a class that the page uses and that is defined in a
stylesheet the page does not link — the reverse of a missing-stylesheet bug.

A class that no stylesheet defines at all is fine: it is a JavaScript hook or
a state class toggled later.

The tool never starts a server. Without a running preview it ends with exit 2.
"""
from __future__ import annotations

import argparse
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'
SPRACHEN = ('de', 'en', 'fr')

# Every result browser of the catalogue: one address per language from the
# route table, plus the two list profiles that build their own pages.
LISTEN = ('vendors', 'givers', 'landmarks', 'factions', 'instances', 'bosses',
          'barter', 'vorkommen', 'sets', 'titles')


def klassen_je_datei() -> dict[str, set[str]]:
    ergebnis: dict[str, set[str]] = {}
    for pfad in sorted(WEB.glob('*.css')):
        text = re.sub(r'/\*.*?\*/', '', pfad.read_text(encoding='utf-8'), flags=re.S)
        ergebnis[pfad.name] = set(re.findall(r'\.([a-zA-Z_][\w-]*)', text))
    return ergebnis


def app_pfade() -> dict[str, list[str]]:
    """Application paths per language, read from the route table."""
    quelle = (ROOT / 'php' / 'src' / 'Catalogue.php').read_text(encoding='utf-8')
    bloecke = re.findall(r"'(\w{2})' => \[(.*?)\],\n", quelle, re.S)
    pfade: dict[str, list[str]] = {}
    for lang, block in bloecke:
        if lang not in SPRACHEN:
            continue
        paare = re.findall(r"'(\w+)' => '([^']*)'", block)
        pfade[lang] = ['/' + lang + '/' + (pfad + '/' if pfad else '')
                       for _, pfad in paare]
    return pfade


def detail_pfade(basis: str, sprache: str, pro_art: int = 2) -> list[str]:
    """A few detail addresses per entity kind, taken from the preview's sitemaps."""
    status, text = hole(basis, '/sitemap.xml')
    if status != 200:
        return []
    abschnitte = [
        re.sub(r'https?://[^/]+', '', treffer)
        for treffer in re.findall(r'<loc>([^<]+)</loc>', text)
        if f'/{sprache}/' in treffer
    ]
    gewaehlt: dict[str, list[str]] = {}
    for abschnitt in abschnitte:
        status, xml = hole(basis, abschnitt)
        if status != 200:
            continue
        art = abschnitt.strip('/').split('/')[1]
        for adresse in re.findall(r'<loc>([^<]+)</loc>', xml):
            pfad = re.sub(r'https?://[^/]+', '', adresse)
            if f'/{sprache}/{art}/' not in pfad:
                continue
            liste = gewaehlt.setdefault(art, [])
            if pfad not in liste and len(liste) < pro_art:
                liste.append(pfad)
    return [pfad for liste in gewaehlt.values() for pfad in liste]


def hole(basis: str, pfad: str) -> tuple[int, str]:
    try:
        with urllib.request.urlopen(basis + pfad, timeout=30) as antwort:
            return antwort.status, antwort.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as fehler:
        return fehler.code, ''
    except urllib.error.URLError as fehler:
        raise SystemExit(f'Vorschau nicht erreichbar unter {basis}: {fehler.reason}')


def pruefe(basis: str, sprache: str, maximum: int) -> int:
    klassen = klassen_je_datei()
    pfade = app_pfade().get(sprache, []) + detail_pfade(basis, sprache)
    probleme = 0
    geprueft = 0
    for pfad in pfade:
        status, html = hole(basis, pfad)
        if status != 200:
            print(f'{status} {pfad}')
            probleme += 1
            continue
        verlinkt = {d.split('?')[0] for d in re.findall(r'href="(/[^"]+\.css)', html)}
        benutzt: set[str] = set()
        for treffer in re.findall(r'class="([^"]*)"', html):
            benutzt.update(treffer.split())
        definiert: set[str] = set()
        for datei in verlinkt:
            definiert |= klassen.get(datei.lstrip('/'), set())
        fehlt: dict[str, list[str]] = {}
        for name in benutzt - definiert:
            for datei, dateiklassen in klassen.items():
                if name in dateiklassen and '/' + datei not in verlinkt:
                    fehlt.setdefault(datei, []).append(name)
        geprueft += 1
        if fehlt:
            probleme += 1
            print(f'{pfad}: fehlende Datei(en) '
                  + ', '.join(f'{d} ({", ".join(sorted(set(k)))})'
                              for d, k in sorted(fehlt.items())))
            if probleme >= maximum:
                print(f'… abgebrochen nach {maximum} Funden')
                break
    print(f'{geprueft} Seiten geprüft, {probleme} mit fehlender Datei')
    return 1 if probleme else 0


def main() -> int:
    zerleger = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    zerleger.add_argument('--basis', default='http://127.0.0.1:8817')
    zerleger.add_argument('--sprache', choices=SPRACHEN, default='de')
    zerleger.add_argument('--max-probleme', type=int, default=20)
    args = zerleger.parse_args()
    return pruefe(args.basis.rstrip('/'), args.sprache, args.max_probleme)


if __name__ == '__main__':
    sys.exit(main())