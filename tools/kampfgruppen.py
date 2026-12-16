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
bleiben als Rückfallebene. `profile()` liefert zusätzlich Beschreibung, Gruppe,
Beute, Pfad/Fundorte, Wiederholbarkeit, Abklingzeit und Mindeststufe für die
bestehenden Aufgaben- und Tatseiten. Fehlt die Datei, baut alles wie zuvor.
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


def _text(sprache, key):
    try:
        import texte_i18n
        return texte_i18n.text(sprache, key)
    except (KeyError, ImportError):
        return key


def _arealabels(pfad):
    daten = _lies(pfad / 'catalogue.json') or {}
    return {entry.get('key'): entry.get('labels') or {}
            for entry in daten.get('area_tree') or [] if entry.get('key')}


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


def profile(sprache: str, katalog: Path | str | None = None) -> dict:
    """Vollständige Kampfgruppen-Profile für Aufgaben- und Tatseiten.

    Ergänzt `kuratiert` um die Felder der kuratierten Familie, ohne dessen
    Rückgabestruktur zu verändern. Fehlende Felder bleiben draußen; nichts
    wird als 0 oder „unbekannt“ ergänzt.
    """
    pfad = Path(katalog) if katalog is not None else KATALOG
    schluessel = ('profile', str(pfad), sprache)
    if schluessel in _caches:
        return _caches[schluessel]
    ergebnis = {'quests': {}, 'deeds': {}}
    daten = _lies(pfad / 'warbands.json') or {}
    anfuehrer = daten.get('warbands') if isinstance(daten, dict) else None
    if not isinstance(anfuehrer, dict):
        _caches[schluessel] = ergebnis
        return ergebnis
    area_labels = _arealabels(pfad)

    def loc(wert):
        if not isinstance(wert, dict):
            return ''
        return _klartext(wert.get(sprache) or wert.get('en') or wert.get('de') or '')

    gruppen = {
        'raid': 'detail.group_raid',
        'fellowship': 'detail.group_fellowship',
        'small_fellowship': 'detail.group_small_fellowship',
    }
    for ident in sorted(anfuehrer):
        eintrag = anfuehrer[ident]
        if not isinstance(eintrag, dict):
            continue
        ruf = eintrag.get('reputation') or {}
        ruf_name = loc(ruf.get('name')) if ruf else ''
        ruf_id = str(ruf.get('id') or '') if ruf else ''
        if ruf_id:
            if re.fullmatch(r'[0-9A-Fa-f]{8}', ruf_id):
                ruf_id = ruf_id.upper()
            else:
                try:
                    ruf_id = '%08X' % int(ruf_id)
                except (TypeError, ValueError):
                    ruf_id = ''
        loot = []
        for row in (eintrag.get('loot') or {}).get('rows') or []:
            item = str(row.get('item') or '')
            name = loc(row.get('name'))
            if not item or not name:
                continue
            loot.append({'item': item, 'name': name,
                         'count': row.get('count') or 0,
                         'choice': bool(row.get('choice'))})
        pfad_labels = []
        for key in eintrag.get('path') or []:
            if str(key).startswith(('category:', 'theme:')):
                continue
            labels = area_labels.get(key) or {}
            name = _klartext(labels.get(sprache) or labels.get('en') or '')
            if not name and ':' in str(key):
                name = str(key).split(':', 1)[1]
            name = name or str(key)
            if name and name not in pfad_labels:
                pfad_labels.append(name)
        orte = []
        for ort in eintrag.get('places') or []:
            if ort.get('latitude') is None or ort.get('longitude') is None:
                continue
            orte.append({'lat': ort['latitude'], 'lon': ort['longitude']})
        gruppe = [_text(sprache, gruppen[key]) for key in gruppen
                  if (eintrag.get('group') or {}).get(key)]
        profil = {
            'id': ident,
            'name': loc(eintrag.get('name')),
            'title': loc(eintrag.get('title')) or loc(eintrag.get('name')),
            'description': loc(eintrag.get('description')),
            'group': gruppe,
            'loot': loot,
            'path': pfad_labels,
            'places': orte,
        }
        if eintrag.get('repeatable') is True:
            profil['repeatable'] = True
        if eintrag.get('daily_reset') is True:
            profil['daily'] = True
        if isinstance(eintrag.get('retry_seconds'), int) and eintrag['retry_seconds'] > 0:
            profil['retry_seconds'] = eintrag['retry_seconds']
        if isinstance(eintrag.get('min_level'), int) and eintrag['min_level'] > 0:
            profil['min_level'] = eintrag['min_level']
        if ruf_name and ruf.get('tier'):
            profil['reputation'] = {'id': ruf_id, 'name': ruf_name,
                                    'tier': ruf.get('tier')}
        if eintrag.get('mutually_exclusive'):
            profil['mutually_exclusive'] = [str(x) for x in eintrag['mutually_exclusive']]
        for quest in eintrag.get('quests') or []:
            ergebnis['quests'].setdefault(str(quest), profil)
        for deed in eintrag.get('deeds') or []:
            ergebnis['deeds'].setdefault(str(deed), profil)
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
