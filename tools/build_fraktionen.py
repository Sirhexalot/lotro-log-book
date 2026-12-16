#!/usr/bin/env python3
"""Faction records for the catalogue pages.

Three sources, each for the part it knows best:

* the DAT export (`reputation-crafting-2026-11-03`) for names and the
  descriptions the game shows,
* `web/referenz.js` for the tier names and the starting tier (it is built from
  the same export, but resolves the progression tables),
* `web/ruf-quellen-<language>.js` for the quests and deeds that award reputation
  (`t` in that file is a deed, not a title),
* the neutral catalogue (`reputation-modifiers.json`, from `--katalog` or
  `LLB_CATALOGUE`) for the faction's standing bonus and its tier steps.

Output is `daten/fraktionen.json`; `tools/build_php_data.py` turns it into shards
and page models. Nothing is estimated: a faction without sources keeps an empty
list, and a faction without a modifier gets no bonus block.

    python3 tools/build_fraktionen.py [--ziel daten/fraktionen.json]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parents[1]
WEB = HIER / 'web'
EXPORT = Path('/Users/adrian/Developer/Lotro/lotro-data'
              '/reputation-crafting-2026-11-03/raw.jsonl')
KATALOG = Path(os.environ.get('LLB_CATALOGUE',
                              Path.home() / '.cache/llb-catalogue'))
SPRACHEN = ('de', 'en', 'fr')
FRAKTION = 1889

sys.path.insert(0, str(HIER))
sys.path.insert(0, str(HIER / 'tools'))
# One implementation for the game's gender choice: "${PLAYERNAME:Feind[m]|Feindin[f]}"
# becomes "Feind / Feindin". The same function builds the factions of referenz.js.
from build_referenz import aufloesen  # noqa: E402
from platzhalter import ist_platzhalter  # noqa: E402


def js_datei(pfad: Path, name: str) -> dict:
    text = pfad.read_text(encoding='utf-8')
    marker = 'window.%s = ' % name
    start = text.index(marker) + len(marker)
    return json.JSONDecoder().raw_decode(text[start:])[0]


def sauber_text(text: str) -> str:
    """Running text: keep paragraph breaks, tidy spaces and blank lines.

    The export writes the paragraph breaks as literal `\\n` sequences, so they
    are turned into real line breaks before the text is tidied."""
    text = (text or '').replace('\\n', '\n').replace('\r\n', '\n').replace('\r', '\n')
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return '\n'.join(zeile.strip() for zeile in text.split('\n')).strip()


def sauber_ort(text: str) -> str:
    """The game's place labels carry internal keys ("@other") as segments."""
    teile = [re.sub(r'\s+', ' ', teil).strip() for teil in str(text or '').split(' · ')]
    return ' · '.join(teil for teil in teile if teil and not teil.startswith('@'))


def texte(wert, umwandeln=sauber_text) -> dict:
    """Localized property as {de, en, fr}, empty strings where it is missing."""
    if not isinstance(wert, dict):
        return {sprache: '' for sprache in SPRACHEN}
    texts = wert.get('texts') or {}
    return {sprache: umwandeln(str(texts.get(sprache) or '')) for sprache in SPRACHEN}


def modifikatoren(katalog: Path | None = None) -> dict[str, dict]:
    """Faction id -> standing bonus record from `reputation-modifiers.json`."""
    datei = Path(katalog or KATALOG) / 'reputation-modifiers.json'
    if not datei.is_file():
        return {}
    daten = json.loads(datei.read_text(encoding='utf-8'))
    modifiers = daten.get('modifiers') or {}
    out = {}
    for faktion, link in (daten.get('factions') or {}).items():
        if not isinstance(link, dict):
            continue
        raw_id = link.get('modifier')
        if raw_id is None:
            continue
        key = ('%08X' % (int(raw_id) & 0xffffffff)
               if isinstance(raw_id, int) or str(raw_id).isdigit() else str(raw_id).upper())
        mod = modifiers.get(key) or modifiers.get(key.lower())
        if not isinstance(mod, dict):
            mod = next((row for row in modifiers.values()
                        if isinstance(row, dict) and row.get('id') == raw_id), None)
        if not isinstance(mod, dict):
            continue
        if not key or key not in modifiers:
            key = ('%08X' % (mod['id'] & 0xffffffff)
                   if isinstance(mod.get('id'), int) else str(mod.get('id') or key))
        tiers = [{'tier': int(t['tier']), 'modifier': float(t['modifier'])}
                 for t in mod.get('tiers') or []
                 if isinstance(t, dict) and isinstance(t.get('tier'), int)
                 and isinstance(t.get('modifier'), (int, float))]
        if not tiers:
            continue
        out[str(faktion).upper()] = {
            'id': str(mod.get('id') or key),
            'name': {lang: str((mod.get('name') or {}).get(lang) or '')
                     for lang in SPRACHEN},
            'desc': {lang: str((mod.get('description') or {}).get(lang) or '')
                     for lang in SPRACHEN},
            'vip_exclusive': bool(mod.get('vip_exclusive')),
            'tiers': sorted(tiers, key=lambda row: row['tier']),
        }
    return out


def baue(export: Path, katalog: Path | None = None) -> dict:
    fraktionen: dict[str, dict] = {}
    with export.open(encoding='utf-8') as strom:
        for zeile in strom:
            eintrag = json.loads(zeile)
            if eintrag.get('class_index') != FRAKTION:
                continue
            properties = eintrag.get('properties') or {}
            name = texte(properties.get('Reputation_Faction_Name'), aufloesen)
            if not name['de'] and not name['en']:
                continue
            # "TBD High Elves" is a developer placeholder, not a faction.
            if ist_platzhalter(name):
                continue
            fraktionen[eintrag['id']] = {
                'name': name,
                'desc': texte(properties.get('Reputation_Faction_Description')),
                'min': properties.get('Reputation_LowestTier') or 1,
                'max': properties.get('Reputation_HighestTier') or 7,
                'start': properties.get('Reputation_Faction_DefaultTier'),
                'tiers': {},
                'sources': {},
            }

    # Tier names and the exact starting tier come from the resolved tables.
    referenz = js_datei(WEB / 'referenz.js', 'MQL_REFERENZ').get('fraktionen') or {}
    for ident, eintrag in fraktionen.items():
        ref = referenz.get(ident) or {}
        if ref.get('s'):
            # The export names some reputation tiers "TBD"/"DNT" (tier 11 of
            # nearly every faction, tiers 1-2 of the two mission factions).
            # Such a step is a placeholder and falls away like every other
            # placeholder: no row, no empty label. The other steps keep their
            # own number, so the ladder may show a gap.
            eintrag['tiers'] = {stufe: name for stufe, name in ref['s'].items()
                                if not ist_platzhalter(name)}
        for feld in ('min', 'max', 'start'):
            if ref.get(feld) is not None:
                eintrag[feld] = ref[feld]

    for sprache in SPRACHEN:
        datei = WEB / ('ruf-quellen-%s.js' % sprache)
        if not datei.is_file():
            continue
        quellen = js_datei(datei, 'MQL_RUF_QUELLEN')
        for ident, zeilen in quellen.items():
            eintrag = fraktionen.get(ident)
            if eintrag is None:
                continue
            eintrag['sources'][sprache] = [
                {'id': z[0], 'name': sauber_ort(z[1]),
                 'kind': z[3],
                 # z[2] is the quest level, z[4] the strength 1-6 the old page
                 # drew as bars. There is no reputation amount in the data.
                 'level': z[2] if len(z) > 2 else None,
                 'strength': z[4] if len(z) > 4 else None,
                 'place': sauber_ort(z[5]) if len(z) > 5 else ''}
                for z in zeilen if not ist_platzhalter(z[1])]

    for ident, modifier in modifikatoren(katalog).items():
        if ident in fraktionen:
            fraktionen[ident]['modifier'] = modifier

    return {'schema': 1, 'fraktionen': fraktionen}


def main() -> int:
    zerleger = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    zerleger.add_argument('--katalog', type=Path, default=KATALOG)
    zerleger.add_argument('--ziel', type=Path, default=HIER / 'daten' / 'fraktionen.json')
    optionen = zerleger.parse_args()
    payload = baue(EXPORT, katalog=optionen.katalog)
    optionen.ziel.parent.mkdir(parents=True, exist_ok=True)
    optionen.ziel.write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                             encoding='utf-8')
    fraktionen = payload['fraktionen']
    mit_quellen = sum(1 for e in fraktionen.values() if e['sources'].get('de'))
    mit_bonus = sum(1 for e in fraktionen.values() if e.get('modifier'))
    print('fraktionen: %d, davon mit Rufquellen: %d, mit Rufbonus: %d'
          % (len(fraktionen), mit_quellen, mit_bonus))
    print('geschrieben: %s' % optionen.ziel)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
