#!/usr/bin/env python3
"""Build one landscape navigation shared by the quest and the deed map.

The quest catalogue reaches down to sub-maps (Bree, Archet), the deed
catalogue mostly stops at the landscape. Taken alone, each tree showed a
different number of landscapes and map tabs, which made the deed overview look
like another product rather than the same world with other entries.

This tool merges the labels and map ids of both catalogues into one small list.
`app.js` fills missing landscapes and map tabs from it, so both views show the
same navigation; a landscape without entries simply counts zero.

    python3 tools/build_gebiete.py            # all three languages

Result: `web/gebiete-<sprache>.js`, loaded by the map before `app.js`.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.sortierung import schluessel

HIER = Path(__file__).resolve().parents[1]
SPRACHEN = ('de', 'en', 'fr')
sys.path.insert(0, str(HIER / 'tools'))
from gebietssicht import map_group_data, validate_configuration


def kataloge(sprache):
    for art in ('quests', 'taten'):
        pfad = HIER / 'daten' / ('%s-%s.json' % (art, sprache))
        if not pfad.is_file():
            continue
        yield art, json.loads(pfad.read_text())


def pfade_des_eintrags(eintrag, art='quests'):
    """Place paths of an entry: explicit catalogue fields plus old map tabs.

    Entries with explicit `pl`/`pk` (deeds and catalogue-evidenced quest
    zones) place through those paths; an explicit empty list means the entry
    has no landscape or area (a task-board quest without a zone), so it must
    not fall back to its old map path. A deed keeps its old `f`/`fk` map path
    beside the explicit paths, because its sub-area map tabs belong to the
    shared navigation too (pseudo sections without a map id are skipped).
    Records without `pl` keep the old `f`/`fk` map path.
    """
    if isinstance(eintrag.get('pl'), list):
        karten_liste = eintrag.get('pk') or []
        gesehen = set()
        for nummer, labels in enumerate(eintrag['pl']):
            labels = labels or []
            karten = list(karten_liste[nummer]) if nummer < len(karten_liste) else []
            if len(karten) < len(labels):
                karten += [None] * (len(labels) - len(karten))
            schluessel = (tuple(labels), tuple(karten))
            if schluessel in gesehen:
                continue
            gesehen.add(schluessel)
            yield labels, karten, True
        if art != 'taten':
            return
        labels = eintrag.get('f') or []
        karten = list(eintrag.get('fk') or [])
        schluessel = (tuple(labels), tuple(karten))
        if schluessel not in gesehen:
            yield labels, karten, False
        return
    labels = eintrag.get('f') or []
    karten = eintrag.get('fk') or []
    yield labels, list(karten), False


def sammle(sprache):
    regionen = {}
    for art, daten in kataloge(sprache):
        for eintrag in daten.get('quests', []):
            for labels, karten, explizit in pfade_des_eintrags(eintrag, art):
                # Both lists describe the same levels; without them there is no
                # landscape to file this entry under.
                if len(labels) < 2 or len(karten) < 2:
                    continue
                region = regionen.setdefault(labels[0], {})
                gebiet = region.setdefault(labels[1], {'karte': None, 'unter': {}, 'zone': False})
                if karten[1] and not gebiet['karte']:
                    gebiet['karte'] = karten[1]
                if explizit and not karten[1]:
                    gebiet['zone'] = True
                for nummer in range(2, min(len(labels), len(karten))):
                    if karten[nummer]:
                        gebiet['unter'].setdefault(karten[nummer], labels[nummer])
    liste = []
    for name in sorted(regionen, key=schluessel):
        gebiete = []
        for gebiet_name in sorted(regionen[name], key=schluessel):
            gebiet = regionen[name][gebiet_name]
            if not gebiet['karte'] and not gebiet['unter'] and not gebiet.get('zone'):
                continue
            eintrag = {
                'name': gebiet_name,
                'karte': gebiet['karte'],
                'unter': [[nummer, regionen[name][gebiet_name]['unter'][nummer]]
                          for nummer in sorted(regionen[name][gebiet_name]['unter'])],
            }
            if gebiet.get('zone'):
                eintrag['zone'] = True
            gebiete.append(eintrag)
        if gebiete:
            liste.append({'name': name, 'gebiete': gebiete})
    return liste


def main() -> int:
    validate_configuration()
    for sprache in SPRACHEN:
        liste = sammle(sprache)
        if not liste:
            raise SystemExit('Keine Katalogdaten für %s; zuerst build_daten.py laufen lassen' % sprache)
        ziel = HIER / 'web' / ('gebiete-%s.js' % sprache)
        ziel.write_text('/* Generated by tools/build_gebiete.py. Do not edit. */\n'
                        'window.MQL_GEBIETE = '
                        + json.dumps({'schema': 2, 'regionen': liste,
                                      'anzeige': map_group_data(sprache)},
                                     ensure_ascii=False, separators=(',', ':'))
                        + ';\n', encoding='utf-8')
        gebiete = sum(len(region['gebiete']) for region in liste)
        unter = sum(len(gebiet['unter']) for region in liste for gebiet in region['gebiete'])
        print('%s: %d Regionen, %d Landschaften, %d Untergebiete -> %s'
              % (sprache, len(liste), gebiete, unter, ziel.name))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
