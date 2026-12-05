#!/usr/bin/env python3
"""One text catalogue per language: `i18n/<sprache>.json`.

The site's own wording has one home. A generator that needs a word reads it
from here; a generator that produces words writes them here once and then reads
them like everyone else. The browser gets its filter words from the same file
(`tools/build_texte.py --js` writes `web/filter-texte.js`), and PHP reads the
copy under `phpdata/i18n/` through `php/src/Texte.php`.

Keys are namespaced and flat:

    app.suche                 our browser dictionary (web/texte*.js, imported)
    filter.reset              the filter component's control word
    word.qlabel               catalogue wording (build_katalogseiten.WORDS)
    extra.menue_karte         catalogue additions (build_katalogseiten.EXTRA)
    vendors.title             a server list's own vocabulary (Vendors::words)
    craft.bucket.waffen       crafting category bucket (rezeptkategorien.BUENDEL)
    title.kind.Crafting       title kind (titelarten.KINDS)
    seo.noun.quest.one        a search-engine noun (tools/seo.py)

A key belongs to exactly one owner. `merge` reports a key that two owners fill
with different text instead of silently letting the last one win.

    python3 tools/texte_i18n.py <schlüssel>      einen Text anzeigen (alle Sprachen)
    python3 tools/texte_i18n.py --pruefen        Vollständigkeit prüfen
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ZIEL = ROOT / 'i18n'
LANGS = ('de', 'en', 'fr')
KEY = re.compile(r'^[a-z][a-z0-9_]*(?:\.[A-Za-z0-9_]+)+$')


def pfad(lang: str, ziel: Path | None = None) -> Path:
    return (ziel or ZIEL) / ('%s.json' % lang)


def laden(lang: str, ziel: Path | None = None) -> dict:
    """All texts of one language: key -> text."""
    datei = pfad(lang, ziel)
    if not datei.is_file():
        return {}
    return json.loads(datei.read_text(encoding='utf-8')).get('texte') or {}


def katalog(ziel: Path | None = None) -> dict:
    """The complete catalogue: language -> key -> text."""
    return {lang: laden(lang, ziel) for lang in LANGS}


class Sammlung:
    """Texts from several owners on their way to `i18n/<sprache>.json`."""

    def __init__(self) -> None:
        self.texte: dict[str, dict[str, str]] = {lang: {} for lang in LANGS}
        self.herkunft: dict[str, str] = {}
        self.kollisionen: list[str] = []

    def merge(self, namespace: str, quelle: str, texte: dict, warnen: bool = True) -> None:
        """`texte` is language -> key -> text; every key lands under `namespace`."""
        for lang in LANGS:
            for key, wert in (texte.get(lang) or {}).items():
                if not isinstance(wert, str) or not wert.strip():
                    continue
                voll = ('%s.%s' % (namespace, key)) if namespace else key
                if not KEY.match(voll):
                    self.kollisionen.append('ungültiger Schlüssel: %s (%s)' % (voll, quelle))
                    continue
                vorhanden = self.texte[lang].get(voll)
                if vorhanden is not None and vorhanden != wert:
                    if warnen:
                        self.kollisionen.append(
                            '%s: %r (%s) vs %r (%s)' % (voll, vorhanden, self.herkunft.get(voll),
                                                         wert, quelle))
                    continue
                if vorhanden is None and lang == 'de':
                    self.herkunft[voll] = quelle
                self.texte[lang][voll] = wert

    def set(self, key: str, werte: dict, quelle: str) -> None:
        """A single key with one value per language."""
        self.merge('', quelle, {lang: {key: werte[lang]} for lang in LANGS if lang in werte})

    def pruefen(self) -> list[str]:
        """Keys missing in a language or empty in one."""
        fehler = []
        for lang in LANGS:
            if not self.texte[lang]:
                fehler.append('keine Texte für %s' % lang)
        alle = set().union(*(set(t) for t in self.texte.values()))
        for key in sorted(alle):
            fehlt = [lang for lang in LANGS if key not in self.texte[lang]]
            if fehlt:
                fehler.append('%s fehlt in %s' % (key, ', '.join(fehlt)))
        return fehler

    def schreiben(self, ziel: Path | None = None, herkunft: bool = False) -> None:
        for lang in LANGS:
            datei = pfad(lang, ziel)
            datei.parent.mkdir(parents=True, exist_ok=True)
            inhalt = {'schema': 1, 'sprache': lang, 'texte': dict(sorted(self.texte[lang].items()))}
            datei.write_text(json.dumps(inhalt, ensure_ascii=False, indent=1) + '\n',
                             encoding='utf-8')
        if herkunft:
            datei = (ziel or ZIEL) / '_herkunft.json'
            datei.write_text(json.dumps(dict(sorted(self.herkunft.items())), ensure_ascii=False,
                                        indent=1) + '\n', encoding='utf-8')


_cache: dict[str, dict] = {}


def text(lang: str, key: str, ersatz: str | None = None) -> str:
    """One word for the running generator; a missing key is an error by default."""
    if lang not in _cache:
        _cache[lang] = laden(lang)
    wert = _cache[lang].get(key)
    if wert is not None:
        return wert
    if ersatz is not None:
        return ersatz
    raise KeyError('Text fehlt in i18n/%s.json: %s' % (lang, key))


def texte(lang: str, praefix: str) -> dict:
    """All texts of a namespace, without the prefix: `texte('de', 'title.kind')`."""
    if lang not in _cache:
        _cache[lang] = laden(lang)
    kopf = praefix.rstrip('.') + '.'
    return {key[len(kopf):]: wert for key, wert in _cache[lang].items() if key.startswith(kopf)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('schluessel', nargs='?', help='Schlüssel, z. B. filter.reset')
    parser.add_argument('--pruefen', action='store_true', help='Vollständigkeit prüfen')
    options = parser.parse_args()
    if options.pruefen:
        fehler = []
        for lang in LANGS:
            if not pfad(lang).is_file():
                fehler.append('fehlt: i18n/%s.json' % lang)
        if not fehler:
            daten = katalog()
            alle = set().union(*(set(d) for d in daten.values()))
            for key in sorted(alle):
                fehlt = [lang for lang in LANGS if key not in daten[lang]]
                if fehlt:
                    fehler.append('%s fehlt in %s' % (key, ', '.join(fehlt)))
        for zeile in fehler[:40]:
            print(zeile)
        if len(fehler) > 40:
            print('… %d weitere' % (len(fehler) - 40))
        print('i18n: %d Schlüssel, %d Fehler' % (len(set().union(*(set(laden(l)) for l in LANGS))),
                                                 len(fehler)))
        return 1 if fehler else 0
    if not options.schluessel:
        parser.print_help()
        return 0
    for lang in LANGS:
        print('%-3s %s' % (lang, laden(lang).get(options.schluessel, '—')))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
