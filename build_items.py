#!/usr/bin/env python3
"""One item namespace for the whole site.

Merges the three sources that describe items today into `daten/items.json`:

* `daten/gegenstand-details.json` – equipment with quality, level, slot, stats
* `web/belohnungen-<sprache>.js`   – items that quests and deeds hand out
* the recipe export                – results and ingredients, with item IDs
* `web/vorkommen-<sprache>.js`     – where crafting resources spawn

Everything is keyed by the item ID (8 hex digits). Names are never used as a key:
520 item names exist two or three times. Names are only used where the game
itself has no ID (the resource spawn table), and then only as a hint.

    python3 build_items.py            # writes daten/items.json
"""
import json
import os
import re
from pathlib import Path

from itemnamen import sauberer_name
from build_rezepte import result_variants
from tools.gegenstand_anforderungen import lade

HIER = Path(__file__).resolve().parent
WEB = HIER / 'web'
DATEN = HIER / 'daten'
SPRACHEN = ('de', 'en', 'fr')
KATALOG = Path(os.environ.get('LLB_CATALOGUE', Path.home() / '.cache/llb-catalogue'))
REZEPTE = KATALOG / 'recipes.json'
VENDOR_ITEMS = Path('/Users/adrian/Developer/Lotro/lotro-data'
                    '/vendor-items-2026-11-08/vendor-items.json')
# Neutral item catalogue from lotro-dat-exporter: names, icon, category,
# slot, quality and the minimum level for every item.
KATALOG = Path(os.environ.get('LLB_CATALOGUE', Path.home() / '.cache/llb-catalogue'))
VOLL = KATALOG / 'items.json'
ITEM_META = Path('/Users/adrian/Developer/Lotro/lotro-data/items-meta.json')
# Der neutrale Händlerkatalog (llb.catalogue.vendors) trägt die Tauschhändler,
# ihre Profile und Angebote; die Tauschzeilen der Gegenstände kommen von dort.
VENDORS = KATALOG / 'vendors.json'


def ohne_marken(text: str) -> str:
    """Drop the client's gender/number marks (`[m]`, `[f]`, `[mv]`, …)."""
    vorher = None
    while vorher != text:
        vorher = text
        text = re.sub(r'\[[^\]]*\]', '', text)
    return re.sub(r'\s+', ' ', text).strip()


def tausch_quellen() -> dict:
    """Gegenstand → Tauschhändler, aus dem neutralen Händlerkatalog.

    Das Empfangene ist der Gegenstand, das Gegebene die Währung. Ein Profil
    sammelt mehrere Einträge und wird von mehreren Händlern genutzt; deshalb
    wird pro (Titel, Profilname) eine Zeile behalten. Händler ohne eigene Seite
    (reine Tauschhändler) tragen Name und Titel aus `vendor_texts`.
    """
    if not VENDORS.is_file():
        return {}
    daten = json.loads(VENDORS.read_text(encoding='utf-8'))
    haendler = daten.get('vendors') or {}
    barter = daten.get('barter') or {}
    profile = barter.get('profiles') or {}
    texte = barter.get('vendor_texts') or {}

    def name_of(ident, field):
        row = haendler.get(ident) or {}
        fallback = texte.get(ident) or {}
        namen = row.get(field) or fallback.get(field) or {}
        return ohne_marken(namen.get('en') or namen.get('de') or '')

    quellen = {}
    for haendler_id, profil_ids in (barter.get('vendors') or {}).items():
        name = name_of(haendler_id, 'name') or haendler_id
        title = name_of(haendler_id, 'title')
        for profil_id in profil_ids:
            profil = profile.get(profil_id) or {}
            pname = ohne_marken((profil.get('name') or {}).get('en')
                                or (profil.get('name') or {}).get('de') or '')
            for angebot in profil.get('offers') or []:
                for teil in angebot.get('receive') or []:
                    iid = str(teil[0] if isinstance(teil, list) else teil).upper()
                    schluessel = (title, pname)
                    eintrag = quellen.setdefault(iid, {})
                    if schluessel in eintrag:
                        eintrag[schluessel]['weitere'] = eintrag[schluessel].get('weitere', 1) + 1
                        continue
                    eintrag[schluessel] = {
                        # Die Kennung bleibt dezimal, wie in den Tauschzeilen
                        # bisher: der Händlerbau erwartet sie so.
                        'id': str(int(haendler_id, 16)),
                        'name': name,
                        'title': title,
                        'area': pname,
                    }
    return {iid: list(rows.values()) for iid, rows in quellen.items()}


def js_datei(pfad, variable):
    text = Path(pfad).read_text(encoding='utf-8')
    treffer = re.search(r'window\.' + re.escape(variable) + r'\s*=\s*', text)
    if not treffer:
        raise SystemExit('MISSING %s in %s' % (variable, pfad))
    return json.JSONDecoder().raw_decode(text[treffer.end():])[0]


# Seltenheit: der Client-Enum zählt 1 = legendär … 5 = gewöhnlich, die
# Ausrüstungsdatei hat daraus Zahlen gemacht. Gelesen wird überall der Name.
QUALITAET_TEXT = {1: 'LEGENDARY', 2: 'RARE', 3: 'INCOMPARABLE', 4: 'UNCOMMON', 5: 'COMMON'}
QUALITAET_NAMEN = set(QUALITAET_TEXT.values())


def seltenheit(wert):
    """Immer der Client-Name, nie eine Zahl: Seiten, Suche und Finder erwarten Text."""
    if isinstance(wert, int) and not isinstance(wert, bool):
        return QUALITAET_TEXT.get(wert)
    text = str(wert or '').strip().upper()
    return text if text in QUALITAET_NAMEN else None


def leeres_item():
    return {'n': {}, 'q': None, 'l': None, 'b': None, 'bm': None, 'kat': None, 'slot': None,
            'sub': None, 'ic': None, 'val': None, 'icl': None, 'icb': None,
            'ics': None, 'icu': None,
            'w': {}, 'quellen': [], 'rezepte': [], 'herstellung': [],
            'zutat': [], 'verwendung': [], 'vor': [], 'haendler': [], 'tausch': []}


_META = None


def item_meta() -> dict:
    """The neutral item catalogue by id, parsed once."""
    global _META
    if _META is None:
        eintraege = json.loads(ITEM_META.read_text(encoding='utf-8')).get('items') or []
        _META = {'%08X' % entry['id']: entry for entry in eintraege}
    return _META


def binding_modes():
    """Read the client's explicit binding enum without changing legacy `b`."""
    return {ident: entry['binding'] for ident, entry in item_meta().items()
            if entry.get('binding')}


def rohstoff_schluessel(text):
    """Case/ß-insensitive key for a resource or item name."""
    text = re.sub(r'\[[^\]]*\]', '', text or '')
    return re.sub(r'\s+', ' ', text.casefold().replace('ß', 'ss')).strip()


def rohstoff_kandidaten(name):
    """Possible node stems behind a crafted material, and its material kind."""
    key = rohstoff_schluessel(name)
    if not key.startswith(('stück ', 'klumpen ')):
        return [], ''
    rest = key.split(' ', 1)[1]
    material = ''
    for suffix, kind in (('-holz', 'holz'), ('holz', 'holz'), ('-erz', 'erz'), ('erz', 'erz'),
                         ('metall', 'erz'), ('rinde', 'holz'), ('wachs', ''), ('torf', ''), ('kohle', '')):
        if rest.endswith(suffix):
            rest = rest[:-len(suffix)].strip(' -')
            material = kind
            break
    if not material:
        return [], ''
    rest = re.sub(r'\b(reines|reiner|reine|hochwertiges|hochwertige|uraltes|uralte|mit|durchsetztes|durchsetzte)\b',
                  ' ', rest)
    return [token for token in re.split(r'[\s\-]+', rest) if len(token) >= 4], material


def sammelholz_kandidaten(name):
    """Names of gathered wood/logs whose harvest-node labels use another noun.

    The resource table describes the node (for example "Langflood Branches"),
    while the item catalogue describes what the forester gets ("Langflood Log").
    Require a specific wood/region stem; the caller also constrains profession
    and tier, so ordinary equipment names cannot become resource sources.
    """
    key = rohstoff_schluessel(name)
    prefixes = ('bûche ', 'bûches ', 'branche ', 'branches ', 'stamm ')
    for prefix in prefixes:
        if key.startswith(prefix):
            stem = key[len(prefix):]
            tokens = [token for token in re.split(r'[\s\-]+', stem)
                      if len(token) >= 4 and token not in {
                          'starker', 'starke', 'starkes', 'dicker', 'dicke', 'dickes',
                      }]
            return tokens, 'holz'
    suffixes = (
        'baumstamm', 'baum', 'stamm', 'ast', 'zweig', 'holzspan',
        'log', 'logs', 'branch', 'branches', 'wood chip', 'wood chips',
    )
    for suffix in sorted(suffixes, key=len, reverse=True):
        if key.endswith(suffix):
            stem = key[:-len(suffix)].strip(' -')
            tokens = [token for token in re.split(r'[\s\-]+', stem)
                      if len(token) >= 4 and token not in {
                          'starker', 'starke', 'starkes', 'dicker', 'dicke', 'dickes',
                      }]
            return tokens, 'holz'
    return [], ''


def ressourcen_schluessel(text):
    """Strip rarity words so "Schwere Eichenzweige" becomes "eichenzweige"."""
    key = rohstoff_schluessel(text)
    prefixe = ('schwere ', 'schwerer ', 'reiches ', 'reicher ', 'reichhaltige ', 'reichhaltiger ',
               'ader: ', 'stapel ', 'haufen ', 'zurückgelassene ', 'zurückgelassenes ',
               'reifbedeckte ', 'reifbedeckter ', 'schneebedeckte ', 'schneebedeckter ',
               'windgepeitschte ', 'windgepeitschter ', 'kräftige ', 'kräftiger ',
               'abgebrochene ', 'abgebrochener ', 'ungebrannte ', 'ungebrannte ', 'makelloser ', 'makellose ')
    changed = True
    while changed:
        changed = False
        for prefix in prefixe:
            if key.startswith(prefix):
                key = key[len(prefix):]
                changed = True
    return key.strip()


def baue():
    items = {}
    modes = binding_modes()

    def eintrag(iid):
        return items.setdefault(str(iid).upper(), leeres_item())

    # 1. Ausrüstung mit Werten
    details = json.loads((DATEN / 'gegenstand-details.json').read_text(encoding='utf-8'))
    for iid, row in details['items'].items():
        e = eintrag(iid)
        e['n'] = row.get('name') or {}
        e['q'] = seltenheit(row.get('quality'))
        e['l'] = row.get('level') or None
        e['b'] = row.get('binding')
        e['bm'] = modes.get(str(iid).upper())
        e['kat'] = row.get('category')
        e['slot'] = row.get('slot')
        e['sub'] = row.get('subtype')
        for feld in ('armour', 'dps', 'damage', 'speed', 'damageType'):
            if row.get(feld):
                e['w'][feld] = row[feld]

    # 2. Belohnungen aus Aufgaben und Taten
    for sprache in SPRACHEN:
        pfad = WEB / ('belohnungen-%s.js' % sprache)
        if not pfad.is_file():
            raise SystemExit('MISSING %s (build_belohnungen.py)' % pfad)
        daten = js_datei(pfad, 'MQL_BELOHNUNGEN')
        for row in daten.get('g', []):
            iid, name = str(row[0]).upper(), row[1]
            e = eintrag(iid)
            if not e['n'].get(sprache):
                e['n'][sprache] = name
            if row[2] and not e['q']:
                e['q'] = seltenheit(row[2])
            if row[3] and not e['l']:
                e['l'] = row[3]
            for quelle in row[5] or []:
                art, qid, qname = quelle[0], quelle[1], quelle[2]
                if (art, qid) not in [(q[0], q[1]) for q in e['quellen']]:
                    e['quellen'].append([art, qid, qname, quelle[3] or '', quelle[4] or ''])

    # 3. Rezepte: Ergebnis und Zutaten, mit IDs
    item_stufen = {}
    if REZEPTE.is_file():
        rezepte = json.loads(REZEPTE.read_text(encoding='utf-8'))
        variants = result_variants(rezepte)
        for rezept_id, zeile in rezepte['items'].items():
            e = eintrag(rezept_id)
            namen = zeile.get('name') if isinstance(zeile, dict) else None
            if isinstance(namen, dict):
                for sprache in SPRACHEN:
                    if namen.get(sprache):
                        e['n'].setdefault(sprache, namen[sprache])
        for rezept in rezepte['recipes']:
            recipe_id = str(rezept['id']).upper()
            stufe = int(rezept.get('tier') or 0)
            variant_rows = variants.get(recipe_id) or []
            if not variant_rows:
                variant_rows = []
                if rezept.get('result') and rezept['result'][0]:
                    variant_rows.append({'id': rezept['result'][0], 'normal': True, 'critical': False})
                if rezept.get('critical_result') and rezept['critical_result'][0]:
                    variant_rows.append({'id': rezept['critical_result'][0], 'normal': False, 'critical': True})
            seen = set()
            for variant in variant_rows:
                result_id = str(variant.get('id') or '').upper()
                if not result_id or result_id in seen or result_id not in items:
                    continue
                seen.add(result_id)
                result = eintrag(result_id)
                if recipe_id not in result['rezepte']:
                    result['rezepte'].append(recipe_id)
                for role, flag in (('regular_result', 'normal'), ('critical_result', 'critical')):
                    if not variant.get(flag):
                        continue
                    entry = {'recipe': recipe_id, 'role': role,
                             'quantity': 1, 'result': result_id}
                    if entry not in result['herstellung']:
                        result['herstellung'].append(entry)

            for teil in rezept.get('ingredients') or []:
                if teil and teil.get('item_id'):
                    ingredient = eintrag(teil['item_id'])
                    ingredient['zutat'].append(recipe_id)
                    ingredient['verwendung'].append({
                        'recipe': recipe_id, 'role': 'ingredient',
                        'quantity': teil.get('quantity'),
                    })
                    item_stufen.setdefault(str(teil['item_id']).upper(), set()).add(stufe)
            for teil in rezept.get('optional_ingredients') or []:
                if teil and teil.get('item_id'):
                    ingredient = eintrag(teil['item_id'])
                    ingredient['zutat'].append(recipe_id)
                    ingredient['verwendung'].append({
                        'recipe': recipe_id, 'role': 'optional_ingredient',
                        'quantity': teil.get('quantity'),
                        'criticalBonus': teil.get('chance'),
                    })
                    item_stufen.setdefault(str(teil['item_id']).upper(), set()).add(stufe)

    # 3b. Concrete vendor sources from the Companion exports.
    if VENDOR_ITEMS.is_file():
        vendor_data = json.loads(VENDOR_ITEMS.read_text(encoding='utf-8'))
        vendors = vendor_data.get('vendors') or {}
        for iid, vendor_ids in (vendor_data.get('items') or {}).items():
            if str(iid).upper() not in items:
                continue
            item = eintrag(iid)
            for vendor_id in vendor_ids:
                vendor = vendors.get(str(vendor_id).upper())
                if not vendor:
                    continue
                item['haendler'].append({
                    'id': str(vendor_id).upper(),
                    'name': vendor.get('n') or {},
                })

    # 3c. Tausch: was ein Spieler an einem Tauschhändler gezielt bekommt.
    # Das ist die einzige Quelle, die solche Gegenstände bisher nicht kannte.
    for iid, quellen in tausch_quellen().items():
        if iid not in items:
            eintrag(iid)
        items[iid]['tausch'].extend(quellen)

    # 4. Ressourcen: Spawn-Tabelle nennt keine Item-IDs, nur Namen und Beruf.
    # Direct names cover the few exact matches. Wood logs and ore are named
    # after their node ("Stück Eichenholz" -> "Eichenzweige"), so the node is
    # matched by its stem; no match is invented when the name is ambiguous.
    vor = js_datei(WEB / 'vorkommen-de.js', 'MQL_VORKOMMEN')
    nach_name = {}
    for spalte in vor.get('k', []):
        art_id, name, beruf, stufe = (list(spalte) + [None, None, None, None])[:4]
        if name:
            nach_name.setdefault(rohstoff_schluessel(name), []).append((str(art_id), name, beruf, stufe))
    for iid, e in items.items():
        gefunden = {}
        for name in e['n'].values():
            # exact resource name
            for spalte in nach_name.get(rohstoff_schluessel(name), []):
                gefunden[spalte[0]] = spalte
            # crafted material -> node name
            tokens, material = rohstoff_kandidaten(name)
            if not tokens or not material:
                tokens, material = sammelholz_kandidaten(name)
                gesammelt = bool(tokens and material == 'holz')
            else:
                gesammelt = False
            if not tokens or not material:
                continue
            erlaubt = ('zweig', 'holz', 'äst', 'stapel', 'haufen', 'brett') if material == 'holz' else (
                'ader', 'erz', 'skarn', 'vorkommen', 'metall')
            for schluessel, spalten in nach_name.items():
                if not any(word in schluessel for word in erlaubt):
                    continue
                sauber = ressourcen_schluessel(schluessel)
                passt = (all(token in sauber for token in tokens) if gesammelt
                         else any(sauber.startswith(token) for token in tokens))
                if passt:
                    for spalte in spalten:
                        if gesammelt and spalte[2] != 'FORESTER':
                            continue
                        gefunden[spalte[0]] = spalte
        # A wood/ore family exists at several tiers; keep the tier the item is
        # actually used at, not every later node of the same family.
        stufen = item_stufen.get(iid, set())
        for spalte in gefunden.values():
            if stufen and spalte[3] not in stufen:
                continue
            e['vor'].append(list(spalte))

    # 5. Icon and name: the full item export knows every item, the equipment
    # file only a part of them and with the export's markup still in the name.
    voll = json.loads(VOLL.read_text(encoding='utf-8')).get('items', {}) if VOLL.is_file() else {}
    for iid, e in items.items():
        eintrag = voll.get(iid) or {}
        e['bm'] = modes.get(iid)
        symbol = eintrag.get('icon')
        if symbol:
            e['ic'] = int(symbol)
        # 2026-12-15 catalogue: vendor value in copper, localized item class
        # and the icon background layer the client composes behind the symbol.
        if isinstance(eintrag.get('value'), int) and not isinstance(eintrag.get('value'), bool):
            e['val'] = eintrag['value']
        klasse = eintrag.get('item_class_label')
        if isinstance(klasse, dict) and any(klasse.values()):
            e['icl'] = {sprache: klasse.get(sprache) or klasse.get('en') or klasse.get('de') or ''
                        for sprache in SPRACHEN if klasse.get(sprache) or klasse.get('en') or klasse.get('de')}
        for feld, kurz in (('icon_background', 'icb'), ('icon_shadow', 'ics'),
                           ('icon_underlay', 'icu')):
            if eintrag.get(feld):
                e[kurz] = int(eintrag[feld])
        # Items that only a barter source knows have no equipment record: the
        # page and the search still need their category, slot, quality and level.
        if not e.get('kat'):
            e['kat'] = eintrag.get('category') or None
        if not e.get('slot'):
            e['slot'] = eintrag.get('slot') or None
        if not e.get('q'):
            e['q'] = seltenheit(eintrag.get('quality'))
        if not e.get('l'):
            e['l'] = eintrag.get('item_level') or None
        # The client catalogue leaves the minimum level of ~7.600 items empty;
        # the full export carries it as `min_level`. Same fallback as the item
        # index, so the eignung check is not blind for a seventh of the catalogue.
        if not e.get('ml'):
            try:
                ersatz = int(eintrag.get('min_level') or 0)
            except (TypeError, ValueError):
                ersatz = 0
            if ersatz > 0:
                e['ml'] = ersatz
        namen = eintrag.get('name') or {}
        for sprache in SPRACHEN:
            sauber = sauberer_name(namen.get(sprache), sprache)
            if sauber:
                e['n'][sprache] = sauber
        # Eine Trophäe ohne Beschreibung wäre eine leere Seite. Der Export
        # liefert sie in allen drei Sprachen; nur ergänzen, nie überschreiben.
        if 'besch' not in e:
            beschreibung = {}
            for sprache in SPRACHEN:
                text = sauberer_name((eintrag.get('description') or {}).get(sprache) or '', sprache)
                if text:
                    beschreibung[sprache] = text
            if beschreibung:
                e['besch'] = beschreibung

    # 6. Trage-Voraussetzungen. Die Eignungsfarbe im Browser hängt an der
    # Mindeststufe, nicht an der Gegenstandsstufe: ein Stufe-123-Charakter trägt
    # einen Gegenstand mit Mindeststufe 120 und Gegenstandsstufe 388.
    for iid, req in lade(ITEM_META).items():
        if iid in items and req:
            items[iid].update(req)

    # 5b. Fehlende Übersetzungen aus dem neutralen Item-Katalog. Manche
    # Gegenstände kommen nur über eine deutsch benannte Quelle herein, obwohl der
    # Katalog den englischen und französischen Namen längst kennt. Nur Lücken
    # füllen, nie überschreiben: der Export bleibt die erste Quelle.
    for iid, e in items.items():
        if all(e['n'].get(sprache) for sprache in SPRACHEN):
            continue
        namen = (item_meta().get(iid) or {}).get('name') or {}
        for sprache in SPRACHEN:
            if e['n'].get(sprache) or not e['n'].get('de'):
                continue
            text = sauberer_name(namen.get(sprache) or '', sprache)
            if text:
                e['n'][sprache] = text

    # 7. Hobby-Gegenstände: Der Client belegt eine Quelle (Fundprofil), aber
    # keine Belohnung, kein Händler und kein Rezept. Name und Grunddaten kommen
    # aus dem neutralen Item-Katalog, damit die Seite stehen kann.
    hobby_datei = DATEN / 'hobbys.json'
    if hobby_datei.is_file():
        funde = (json.loads(hobby_datei.read_text(encoding='utf-8'))
                 .get('item_sources') or {})
        for iid in funde:
            # `eintrag` is shadowed by a later loop variable here; use the map.
            e = items.setdefault(str(iid).upper(), leeres_item())
            meta = item_meta().get(iid) or {}
            namen = meta.get('name') or {}
            for sprache in SPRACHEN:
                if not e['n'].get(sprache):
                    sauber = sauberer_name(namen.get(sprache), sprache)
                    if sauber:
                        e['n'][sprache] = sauber
            if not e['q']:
                e['q'] = seltenheit(meta.get('quality'))
            if not e['l'] and meta.get('item_level'):
                e['l'] = meta.get('item_level')
        print('  Hobby-Gegenstände ergänzt: %d' % len(funde))

    for e in items.values():
        # Eine einzige Schreibweise für die Seltenheit, egal aus welcher Quelle.
        e['q'] = seltenheit(e.get('q'))
        e['zutat'] = sorted(set(e['zutat']))
        e['rezepte'] = sorted(set(e['rezepte']))
        e['herstellung'] = sorted(e['herstellung'], key=lambda row: (
            row['recipe'], row['role'], row.get('quantity') or 0))
        e['verwendung'] = sorted(e['verwendung'], key=lambda row: (
            row['recipe'], row['role'], row.get('quantity') or 0))
        e['haendler'] = sorted(
            {json.dumps(row, ensure_ascii=False, sort_keys=True): row
             for row in e['haendler']}.values(),
            key=lambda row: (row.get('name', {}).get('de', ''), row['id']))
        e['tausch'] = sorted(
            {json.dumps(row, ensure_ascii=False, sort_keys=True): row
             for row in e['tausch']}.values(),
            key=lambda row: (row.get('name', ''), row['id']))

    # Ohne Namen ist ein Gegenstand nirgends zeigbar: keine Seite, keine Suche,
    # kein Finder-Eintrag. Solche Kennungen (etwa Tauschware, die weder Client
    # noch Export benennen) fallen hier heraus, statt leere Zeilen zu erzeugen.
    namenlos = [iid for iid, e in items.items() if not any(e.get('n', {}).values())]
    for iid in namenlos:
        del items[iid]
    if namenlos:
        print('  ohne Namen verworfen: %d' % len(namenlos))

    return items


def main():
    items = baue()
    ziel = DATEN / 'items.json'
    ziel.write_text(json.dumps({'schema': 1, 'items': items}, ensure_ascii=False,
                               separators=(',', ':')), encoding='utf-8')
    mit_quelle = sum(1 for e in items.values() if e['quellen'])
    mit_rezept = sum(1 for e in items.values() if e['rezepte'])
    als_zutat = sum(1 for e in items.values() if e['zutat'])
    mit_vor = sum(1 for e in items.values() if e['vor'])
    mit_symbol = sum(1 for e in items.values() if e['ic'])
    mit_stufe = sum(1 for e in items.values() if e.get('ml'))
    mit_klasse = sum(1 for e in items.values() if e.get('rk'))
    print('Gegenstände: %d (%.1f MB)' % (len(items), ziel.stat().st_size / 1048576))
    print('  mit Quelle (Aufgabe/Tat): %d' % mit_quelle)
    print('  herstellbar: %d' % mit_rezept)
    print('  als Zutat gebraucht: %d' % als_zutat)
    print('  mit Vorkommen auf der Karte: %d' % mit_vor)
    print('  mit Symbol: %d' % mit_symbol)
    print('  mit Mindeststufe: %d' % mit_stufe)
    print('  mit Klassenbindung: %d' % mit_klasse)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
