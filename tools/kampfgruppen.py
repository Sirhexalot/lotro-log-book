#!/usr/bin/env python3
"""Kampfgruppen: der Anführer und die Tat einer als Kampfgruppe gekennzeichneten Aufgabe.

Eine Kampfgruppe ist im Client kein Objekt. Der neutrale Katalog trägt deshalb
nur zwei Dinge: das Merkmal `warband_candidate` (englischer Titelpräfix, ein
Hinweis, keine Mitgliedschaft) und zwei belegte Kanten —

- `targets`: Aufgabe/Tat → Gegner (`QuestEvent_MonsterDID`)
- `counts`: Tat → Aufgabe/Tat (`QuestEvent_QuestComplete`)

Gelesen wird der neutrale Katalog (`LLB_CATALOGUE`, sonst
`~/.cache/llb-catalogue`): `catalogue.json` für das Merkmal,
`edges-<sprache>.json` für die Kanten, `mobs.json` für den Gegnernamen. Nichts
wird aus einem Namen geschlossen; fehlt eine Kante, fehlt der Bezug.

Seit dem Katalogschritt `warbands` trägt derselbe Ordner eine kuratierte
Familie (`warbands.json`, Objekt nach Anführer-ID). Sie nennt je Aufgabe und
Tat den Anführer, die Landschaft, den Tagesreset und den Ruf; die Kanten
bleiben als Rückfallebene. Fehlt die Datei, baut alles wie zuvor.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

KATALOG = Path(os.environ.get(
    'LLB_CATALOGUE', Path.home() / '.cache' / 'llb-catalogue'))
LANGS = ('de', 'en', 'fr')
MARKE = re.compile(r'\[[A-Za-z]{1,4}\]')

_caches: dict[str, dict] = {}


def _lies(pfad):
    try:
        return json.loads(Path(pfad).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def _klartext(text):
    text = MARKE.sub('', str(text or ''))
    return re.sub(r'\s{2,}', ' ', text).strip()


def _namen(eintrag):
    namen = (eintrag or {}).get('name')
    if not isinstance(namen, dict):
        return {}
    return {lang: _klartext(namen.get(lang)) for lang in LANGS}


def laden(sprache: str, katalog: Path | str | None = None) -> dict:
    """Kandidaten, ihre belegten Bezüge und die Gegnernamen dieser Sprache.

    Rückgabe::

        {'quests': {id: {'ziele': [gegner_id], 'taten': [tat_id]}},
         'deeds':  {id: {'quests': [aufgaben_id]}},
         'mobs':   {gegner_id: {de, en, fr}}}

    Leere Listen heißen "kein Beleg", nicht "nichts vorhanden"; ein fehlender
    Katalog oder ein alter Katalog ohne die Kanten liefert leere Dicts, damit
    Bestandsseiten ohne die neuen Felder unverändert bauen.
    """
    pfad = Path(katalog) if katalog is not None else KATALOG
    schluessel = (str(pfad), sprache)
    if schluessel in _caches:
        return _caches[schluessel]
    ergebnis = {'quests': {}, 'deeds': {}, 'mobs': {}}
    daten = _lies(pfad / 'catalogue.json')
    kanten = _lies(pfad / ('edges-%s.json' % sprache))
    if not daten or not kanten:
        _caches[schluessel] = ergebnis
        return ergebnis

    quests = (daten.get('quests') or {}).get(sprache) or []
    deeds = (daten.get('deeds') or {}).get(sprache) or []
    kandidaten_q = {row['id'] for row in quests if row.get('warband_candidate')}
    kandidaten_d = {row['id'] for row in deeds if row.get('warband_candidate')}

    for kante in kanten.get('edges') or []:
        art = kante.get('kind')
        von = (kante.get('from') or {})
        nach = (kante.get('to') or {})
        if art == 'targets' and von.get('type') in ('quest', 'deed') \
                and nach.get('type') == 'mob':
            if von['id'] not in kandidaten_q and von['id'] not in kandidaten_d:
                continue
            eintrag = (ergebnis['quests'] if von['type'] == 'quest'
                       else ergebnis['deeds']).setdefault(von['id'], {})
            eintrag.setdefault('ziele', []).append(nach['id'])
        elif art == 'counts' and von.get('type') == 'deed' \
                and nach.get('type') == 'quest' and von['id'] in kandidaten_d:
            ergebnis['deeds'].setdefault(von['id'], {}).setdefault(
                'quests', []).append(nach['id'])
            ergebnis['quests'].setdefault(nach['id'], {}).setdefault(
                'taten', []).append(von['id'])

    for eintrag in ergebnis['quests'].values():
        for schluessel in ('ziele', 'taten'):
            if schluessel in eintrag:
                eintrag[schluessel] = sorted(set(eintrag[schluessel]))
    for eintrag in ergebnis['deeds'].values():
        if 'quests' in eintrag:
            eintrag['quests'] = sorted(set(eintrag['quests']))

    mobs = _lies(pfad / 'mobs.json') or {}
    for eintrag in ergebnis['quests'].values():
        for gegner in eintrag.get('ziele') or []:
            mob = (mobs.get('mobs') or {}).get(gegner)
            if mob:
                ergebnis['mobs'][gegner] = _namen(mob)
    _caches[schluessel] = ergebnis
    return ergebnis


def kuratiert(sprache: str, katalog: Path | str | None = None) -> dict:
    """Die kuratierte Kampfgruppen-Familie, nach Aufgabe und Tat aufgelöst.

    Rückgabe::

        {'quests': {id: {'leiter': str, 'landschaft': str, 'taeglich': bool,
                         'ruf': {'name': str, 'stufe': int} | None}},
         'deeds':  {…}}

    `warbands.json` ist optional, wie die Kanten: ein Katalog ohne die Datei
    liefert leere Dicts, damit Seiten und Liste ohne die Felder bauen. Ein
    fehlendes `daily_reset` heißt „nicht täglich“, ein fehlender `deeds`-
    Schlüssel „keine belegte Tat“, ein fehlendes `reputation` „kein belegter
    Ruf“ — nichts davon wird als 0 oder „unbekannt“ erfunden. Nennt eine Tat
    mehrere Anführer, gilt der erste in ID-Reihenfolge; die Namen sind
    ohnehin dieselben.
    """
    pfad = Path(katalog) if katalog is not None else KATALOG
    schluessel = ('kuratiert', str(pfad), sprache)
    if schluessel in _caches:
        return _caches[schluessel]
    ergebnis = {'quests': {}, 'deeds': {}}
    daten = _lies(pfad / 'warbands.json') or {}
    anfuehrer = daten.get('warbands') if isinstance(daten, dict) else None
    if not isinstance(anfuehrer, dict):
        _caches[schluessel] = ergebnis
        return ergebnis

    def namensfeld(ort):
        namen = (ort or {}).get('name')
        if not isinstance(namen, dict):
            return ''
        return _klartext(namen.get(sprache) or namen.get('en'))

    for ident in sorted(anfuehrer):
        eintrag = anfuehrer[ident]
        if not isinstance(eintrag, dict):
            continue
        ruf = eintrag.get('reputation') or {}
        ruf_name = namensfeld(ruf)
        stufe = ruf.get('tier')
        wert = {
            'leiter': namensfeld(eintrag),
            'landschaft': _klartext(((eintrag.get('area') or {}).get('labels') or {})
                                    .get(sprache)
                                    or ((eintrag.get('area') or {}).get('labels') or {})
                                    .get('en')),
            'taeglich': bool(eintrag.get('daily_reset')),
            'ruf': ({'name': ruf_name, 'stufe': stufe}
                    if ruf_name and stufe else None),
        }
        for quest in eintrag.get('quests') or []:
            ergebnis['quests'].setdefault(str(quest), wert)
        for deed in eintrag.get('deeds') or []:
            ergebnis['deeds'].setdefault(str(deed), wert)
    _caches[schluessel] = ergebnis
    return ergebnis


def gegner_titel(sprache: str, gegner_id: str) -> str:
    """Der lokalisierte Gegnertitel, leer wenn der Katalog ihn nicht kennt."""
    namen = laden(sprache)['mobs'].get(gegner_id) or {}
    return namen.get(sprache) or namen.get('en') or ''


def nennt_gegner(questname: str, gegnertitel: str) -> bool:
    """Steht der Gegner schon im sichtbaren Aufgabentitel?

    Nur dann darf der Name offen im Zusammenhang stehen: der Titel ist der
    sichtbare Text, ein zusätzlicher Name wäre eine neue Spoiler-Aussage.
    """
    name = _klartext(questname).casefold()
    titel = _klartext(gegnertitel).casefold()
    return bool(name and titel and titel in name)


def main():
    sprache = sys.argv[1] if len(sys.argv) > 1 else 'de'
    daten = laden(sprache)
    print('%s: %d Kandidaten-Aufgaben, %d Kandidaten-Taten, %d Gegnernamen'
          % (sprache, len(daten['quests']), len(daten['deeds']),
             len(daten['mobs'])))
    for qid in sorted(daten['quests'])[:3]:
        print(' ', qid, daten['quests'][qid])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
