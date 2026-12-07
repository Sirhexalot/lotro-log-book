#!/usr/bin/env python3
"""One compact search file per language for the item browser.

The item pages stay as they are; this file only carries what a shop-like list
needs: id, name, symbol, category, quality, slot, type, level, class/race,
minimum level and further conditions for the class profile. Filter values
are numbers into small label arrays so a language file stays small; nothing is
guessed, unknown values stay empty.

Category, slot and type come from the client item export, not from the older
equipment file: the client knows legendary weapons, legendary items and essences
as their own kinds, and it names each item's class and equipment category. Those
two enums are what the game itself calls "Geschmeide" or "Ring", so the browser
groups by the game's words instead of inventing buckets.

    python3 build_gegenstandssuche.py
"""
import json
import os
import re
from pathlib import Path
from tools.sortierung import schluessel

from itemnamen import sauberer_name
from instanzbeute_items import beute_ergaenzen, lade_beute, truhen_ids

HIER = Path(__file__).resolve().parent
WEB = HIER / 'web'
DATEN = HIER / 'daten'
SPRACHEN = ('de', 'en', 'fr')

QUALITY = {'COMMON': 1, 'UNCOMMON': 2, 'RARE': 3, 'INCOMPARABLE': 4, 'LEGENDARY': 5}
# Die Gegenstandsarten des Clients, nicht nur die drei der Ausrüstungsdatei:
# legendäre Waffen und Gegenstände sowie Essenzen sind eigene Arten. Schmuck
# ("Geschmeide") ist keine eigene Art im Export, sondern die ItemClass 49 –
# 14.016 Gegenstände, die sonst unter "Sonstiges" verschwinden.
KATEGORIEN = ('ARMOUR', 'WEAPON', 'LEGENDARY_WEAPON', 'LEGENDARY_ITEM', 'ESSENCE', 'ITEM', 'JEWELLERY')
KATEGORIE_LABEL = {
    'de': {'ARMOUR': 'Rüstung', 'WEAPON': 'Waffe', 'LEGENDARY_WEAPON': 'Legendäre Waffe',
           'LEGENDARY_ITEM': 'Legendärer Gegenstand', 'ESSENCE': 'Essenz', 'ITEM': 'Sonstiges'},
    'en': {'ARMOUR': 'Armour', 'WEAPON': 'Weapon', 'LEGENDARY_WEAPON': 'Legendary weapon',
           'LEGENDARY_ITEM': 'Legendary item', 'ESSENCE': 'Essence', 'ITEM': 'Other'},
    'fr': {'ARMOUR': 'Armure', 'WEAPON': 'Arme', 'LEGENDARY_WEAPON': 'Arme légendaire',
           'LEGENDARY_ITEM': 'Objet légendaire', 'ESSENCE': 'Essence', 'ITEM': 'Divers'},
}
# Zwei Schreibweisen derselben Art (Stufe 100 aufwärts) gehören zusammen.
KATEGORIE_ALIAS = {'LEGENDARY_WEAPON2': 'LEGENDARY_WEAPON', 'LEGENDARY_ITEM2': 'LEGENDARY_ITEM',
                   'CARRY_ALL': 'ITEM'}
KLASSENWERKZEUG_KLASSEN = {
    'Weapon Oils', 'Trap', 'Potion', 'Healing Potion', 'Food', 'Thrown',
    'Weapon Auras', 'Instrument', 'Socketed Instrument',
    'Shield-spikes', 'Champion Horns', 'Word of Mastery', 'Mariner Items',
}

# Bündel im „Sonstigen“. Der Client kennt 209 Item-Klassen und keine gröbere
# Ebene; diese zehn Bündel sind unsere Ordnung darüber. Zugeordnet wird über den
# englischen Klassennamen des Clients – der ist sprachunabhängig stabil, die
# deutschen Namen sind Übersetzungen. Die genaue Klasse bleibt darunter sichtbar.
# Reihenfolge = Anzeigereihenfolge.
BUENDEL = (
    ('tracery', {'de': 'Legendäre Schrift', 'en': 'Legendary traceries',
                 'fr': 'Joyaux légendaires'},
     ('word of ', 'tracery')),
    ('crafting', {'de': 'Handwerk', 'en': 'Trade goods', 'fr': 'Artisanat'},
     ('craft:', 'craft ', 'ingredient', 'component', 'resource', 'tool', 'recipe')),
    ('housing', {'de': 'Haus und Einrichtung', 'en': 'Housing', 'fr': 'Logement'},
     ('home:', 'housing', 'furniture', 'wall', 'yard', 'structural', 'paints')),
    ('consume', {'de': 'Verbrauch und Aufwertung',
                 'en': 'Consumables and upgrades', 'fr': 'Consommables et améliorations'},
     ('food', 'potion', 'healing', 'oil', 'scroll', 'torch', 'pipeweed', 'firework',
      'festival', 'consumable')),
    ('cosmetic', {'de': 'Kleidung und Kosmetik', 'en': 'Clothing and cosmetics',
                  'fr': 'Vêtements et cosmétiques'},
     ('outfit:', 'clothing', 'cosmetic', 'dye')),
    ('class_tool', {'de': 'Klassenwerkzeug', 'en': 'Class items',
                    'fr': 'Objets de classe'},
     ('class items', 'instrument', 'banner', 'pennant', 'trap', 'thrown')),
    ('quest', {'de': 'Aufgabe und Zugang', 'en': 'Quest and access',
               'fr': 'Quête et accès'},
     ('quest', 'key')),
    ('currency', {'de': 'Tauschwährung', 'en': 'Barter currency',
                  'fr': 'Monnaie d’échange'},
     ('barter', 'exchange')),
    ('mount', {'de': 'Reittiere', 'en': 'Mounts', 'fr': 'Montures'},
     ('mount', 'bridle')),
    ('trophy', {'de': 'Trophäen und Sammeln', 'en': 'Trophies and collectibles',
                'fr': 'Trophées et collections'},
     ('trophy', 'collect', 'relic', 'treasure')),
    ('rest', {'de': 'Ohne Zuordnung', 'en': 'Unassigned', 'fr': 'Non classé'},
     ()),
)
BUENDEL_REIHENFOLGE = [eintrag[0] for eintrag in BUENDEL]


def buendel_von(klasse_englisch: str) -> str:
    """Bündel eines Gegenstands aus dem englischen Klassennamen des Clients."""
    text = (klasse_englisch or '').strip().lower()
    for schluessel, _namen, muster in BUENDEL:
        if any(m in text for m in muster):
            return schluessel
    return 'rest'


# Das neutrale Item-Objekt aus lotro-dat-exporter kennt die Art jedes
# Gegenstands; die Ausrüstungsdatei nur Rüstung, Waffe und den Rest.
KATALOG = Path(os.environ.get('LLB_CATALOGUE', Path.home() / '.cache/llb-catalogue'))
EXPORT_ITEMS = KATALOG / 'items.json'
# Der neutrale Item-Katalog (lotro-dat-exporter) trägt Klasse, Gattung,
# Voraussetzungen, Schadensart und Skalierung; die Enums und Kurven liegen
# daneben, damit für die Suche keine Companion-Datei mehr nötig ist.
LOTRO_DATA = Path(os.environ.get('MQL_DATA', Path.home() / 'Developer' / 'Lotro' / 'lotro-data'))
ITEM_META = LOTRO_DATA / 'items-meta.json'
ENUMS = LOTRO_DATA / 'enums' / 'enum-names.json'
PROGRESSIONS = LOTRO_DATA / 'progressions.json'
SCHMUCK_KLASSE = '49'

# Die sechs Item-Klassen der Essenzen-Schrift (Worte der Macht, der Meisterschaft,
# des Handwerks, Schriftrollen, Boxen), die der Client nicht in seiner
# ItemClass-Tabelle führt: LOTRO Companion vergibt sie selbst und gibt ihnen
# diese Namen. Reihenfolge wie dort, damit die Filter-Indizes stabil bleiben.
ZUSATZ_KLASSEN = (
    ('2350700', {'de': 'Box of Essences', 'en': 'Box of Essences', 'fr': "Boîte d'essences"}),
    ('2350100', {'de': 'Enhancement Rune', 'en': 'Enhancement Rune', 'fr': "Rune d'amélioration"}),
    ('2350200', {'de': 'Heraldric Tracery', 'en': 'Heraldric Tracery', 'fr': 'Gravure héraldique'}),
    ('2350300', {'de': 'Word of Power', 'en': 'Word of Power', 'fr': 'Gravure de pouvoir'}),
    ('2350400', {'de': 'Word of Mastery', 'en': 'Word of Mastery', 'fr': 'Gravure de maîtrise'}),
    ('2350500', {'de': 'Word of Craft', 'en': 'Word of Craft', 'fr': "Gravure d'artisanat"}),
)


def roh_export() -> dict:
    if not EXPORT_ITEMS.is_file():
        return {}
    daten = json.loads(EXPORT_ITEMS.read_text(encoding='utf-8')).get('items') or {}
    return {str(ident): eintrag for ident, eintrag in daten.items()}


def roh_klassen() -> dict:
    """id -> ItemClass-Code, Gattung und Voraussetzungen aus dem neutralen Katalog."""
    if not ITEM_META.is_file():
        return {}
    ergebnis = {}
    for eintrag in json.loads(ITEM_META.read_text(encoding='utf-8')).get('items') or []:
        ident = '%08X' % eintrag['id']
        ergebnis[ident] = {
            'klasse': '' if eintrag.get('class') is None else str(eintrag['class']),
            'gattung': '' if eintrag.get('equipment_category') is None
            else str(eintrag['equipment_category']),
            'requiredClass': eintrag.get('required_class') or '',
            'requiredRace': eintrag.get('required_race') or '',
            'armourType': eintrag.get('armour_type') or '',
            'weaponType': eintrag.get('weapon_type') or '',
            'minLevel': '' if eintrag.get('min_level') is None else str(eintrag['min_level']),
            # Die Schadensart steht nur bei Waffen. Sie ist ein belegtes
            # Merkmal, kein aus dem Namen geratener Wert.
            'damageType': eintrag.get('damage_type') or '',
            'damageTypeCode': '' if eintrag.get('damage_type_code') is None
            else str(eintrag['damage_type_code']),
            'scalable': bool(eintrag.get('scaling')),
            # Die Kurve hinter der Skalierung: Angabe steht in `scaling_spec`.
            'scaling': eintrag.get('scaling_spec') or '',
            'hasExtraRequirement': any(eintrag.get(name) for name in (
                'required_effect', 'required_faction', 'required_glory_rank',
                'required_profession', 'required_trait')),
        }
    return ergebnis


def klassen_labels() -> dict:
    """Localized player class names from the neutral class catalogue."""
    datei = KATALOG / 'classes.json'
    if not datei.is_file():
        return {}
    klassen = json.loads(datei.read_text(encoding='utf-8')).get('classes') or []
    return {str(klasse.get('key')): klasse.get('name') or {}
            for klasse in klassen if klasse.get('key')}


def ohne_marken(text: str) -> str:
    """Drop the client's gender/number marks (`[m]`, `[f]`, `[mv]`, …)."""
    vorher = None
    while vorher != text:
        vorher = text
        text = re.sub(r'\[[^\]]*\]', '', text)
    return text.strip()


def enum_namen(name: str) -> dict:
    """Code -> {Sprache: Name} aus dem neutralen Enum-Export.

    Der Client führt in jedem Enum den Code 0 als „Undef“; nur die
    ItemClass-Tabelle braucht ihn, weil Gegenstände die Klasse 0 tragen.
    Die sechs Essenzen-Schrift-Klassen fehlen in der Client-Tabelle und
    kommen aus `ZUSATZ_KLASSEN`.
    """
    if not ENUMS.is_file():
        return {}
    alle = json.loads(ENUMS.read_text(encoding='utf-8'))
    codes = {}
    for code, namen in (alle.get(name) or {}).items():
        if code == '0' and name != 'ItemClass':
            continue
        codes[code] = {sprache: ohne_marken(wert)
                       for sprache, wert in (namen or {}).items() if wert}
    if name == 'ItemClass':
        for code, namen in ZUSATZ_KLASSEN:
            codes[code] = dict(namen)
    return codes


def schadensarten(klassen: dict) -> dict:
    """Schadensart-Schlüssel (z. B. ``WESTERNESSE``) → übersetzter Name.

    Der Katalog nennt die Schadensart als Schlüssel und ihren Code; die
    Übersetzung steht im DamageType-Enum des Clients. Nur Arten mit einem Namen
    werden angeboten; eine rohe Kennung ist kein Filterwert für Spieler.
    """
    if not ENUMS.is_file():
        return {}
    namen = json.loads(ENUMS.read_text(encoding='utf-8')).get('DamageType') or {}
    codes = {}
    for eintrag in klassen.values():
        schluessel = eintrag.get('damageType')
        code = eintrag.get('damageTypeCode')
        if schluessel and code:
            codes[schluessel] = code
    ergebnis = {}
    for schluessel, code in codes.items():
        wert = namen.get(code) or {}
        for sprache in SPRACHEN:
            name = wert.get(sprache)
            if name:
                ergebnis.setdefault(schluessel, {})[sprache] = name.strip()
    return {k: v for k, v in ergebnis.items() if v.get('de') or v.get('en')}


SKALIERUNG = HIER / 'web' / 'skalierung.js'
SKALIERUNG_INDEX = HIER / 'daten' / 'skalierung-index.json'


def progressions_id(spec: str) -> str:
    """Die Progressions-Kennung aus einer Skalierungsangabe.

    `Advancement_Level#50-:1879381078;1:0.3` → `1879381078`; `Item_Level#120-`
    hat keine Kurve.
    """
    treffer = re.search(r':(\d+)(?:;|$)', spec or '')
    return treffer.group(1) if treffer else ''


def skalierung_kurven(specs) -> dict:
    """Angabe aus `scaling` → Kurve (Stufe → Gegenstandsstufe).

    Der Client schreibt die Kurve als Progression; nur die Stellen, an denen die
    Gegenstandsstufe steigt, werden gebraucht. Ohne Kurve gilt die
    Gegenstandsstufe aus dem Katalog (etwa `Item_Level#120-`). Nur die
    Array-Progressionen (eine Stufe, ein Wert) tragen eine solche Kurve; lineare
    Progressions mit Stützpunkten bleiben wie bisher ohne.
    """
    benoetigt = {}
    for spec in specs:
        kennung = progressions_id(spec)
        if kennung:
            benoetigt[kennung] = None
    if not benoetigt or not PROGRESSIONS.is_file():
        return {}
    daten = json.loads(PROGRESSIONS.read_text(encoding='utf-8'))
    schaetze = daten.get('progressions') or {}
    arten = daten.get('kinds') or {}
    for ident in benoetigt:
        key = '%08X' % int(ident)
        if arten.get(key) != 'array':
            continue
        steigend, letzte = [], None
        for stufe, gegenstand in schaetze.get(key) or []:
            gegenstand = int(gegenstand)
            if gegenstand != letzte:
                steigend.append([int(stufe), gegenstand])
                letzte = gegenstand
        benoetigt[ident] = steigend
    ergebnis = {}
    for spec in specs:
        kennung = progressions_id(spec)
        if kennung and benoetigt.get(kennung):
            ergebnis[spec] = benoetigt[kennung]
    return ergebnis


def qualitaet(wert):
    if isinstance(wert, int):
        return wert if 1 <= wert <= 5 else 0
    if wert in (None, ''):
        return 0
    if isinstance(wert, str) and wert.isdigit():
        zahl = int(wert)
        return zahl if 1 <= zahl <= 5 else 0
    return QUALITY.get(str(wert).upper(), 0)


def sprache_datei(sprache, items, typen, roh, klassen, klasse_namen, gattung_namen,
                  schadensart_namen, kurven_index, truhen=()):
    namen = typen['slot'].get(sprache) or {}
    ruestung = typen['armour'].get(sprache) or {}
    waffen = typen['weapon'].get(sprache) or {}

    # Klassen und Gattungen in der Reihenfolge des Client-Enums: derselbe Index
    # bedeutet in jeder Sprache dieselbe Sache, ein Link bleibt also gültig.
    klasse_liste = [klasse_namen[code].get(sprache) or klasse_namen[code].get('en') or ''
                    for code in klasse_namen]
    klasse_index = {code: nummer for nummer, code in enumerate(klasse_namen)}
    klassenwerkzeug_klassen = [
        code for code, names in klasse_namen.items()
        if 'Class Items' in (names.get('en') or '')
        or (names.get('en') or '') in KLASSENWERKZEUG_KLASSEN
    ]
    gattung_liste = [gattung_namen[code].get(sprache) or gattung_namen[code].get('en') or ''
                     for code in gattung_namen]
    gattung_index = {code: nummer for nummer, code in enumerate(gattung_namen)}

    KAT = {name: KATEGORIEN.index(name) for name in KATEGORIEN}
    # Bündel im Sonstigen: Beschriftung je Sprache, Zuordnung über den englischen
    # Klassennamen. Die genaue Klasse bleibt die Ebene darunter.
    buendel_liste = [namen.get(sprache) or namen.get('en')
                     for _schluessel, namen, _muster in BUENDEL]
    buendel_index = {schluessel: nummer
                     for nummer, schluessel in enumerate(BUENDEL_REIHENFOLGE)}
    buendel_je_klasse = {code: buendel_index[buendel_von(namen.get('en') or '')]
                         for code, namen in klasse_namen.items()}
    schmuck = klasse_index.get(SCHMUCK_KLASSE, -1)
    kategorien = []
    for kategorie in KATEGORIEN:
        if kategorie == 'JEWELLERY':
            kategorien.append(klasse_liste[schmuck] if schmuck >= 0 else '')
        else:
            kategorien.append(KATEGORIE_LABEL[sprache].get(kategorie, kategorie))

    plaetze, platz_index = [], {}
    arten, art_index = [], {}
    # Schadensart: nur die Arten, die der Bestand belegt und der Client benennt.
    # Sie ist kein Ersatz für die Kategorie, sondern ein eigener Filter, weil sie
    # quer zu Waffenart und Hand liegt.
    beschriftet = []
    for code in sorted({(klassen.get(ident) or {}).get('damageType') or '' for ident in items} - {''}):
        namen_der_art = schadensart_namen.get(code) or {}
        beschriftung = namen_der_art.get(sprache) or namen_der_art.get('en') or ''
        if beschriftung:
            beschriftet.append((schluessel(beschriftung), code, beschriftung))
    beschriftet.sort()
    schaden_liste = [beschriftung for _, _, beschriftung in beschriftet]
    schaden_index = {code: nummer for nummer, (_, code, _) in enumerate(beschriftet)}
    eintraege = []
    for ident, item in items.items():
        quelle = roh.get(ident) or {}
        klasse_code = (klassen.get(ident) or {}).get('klasse') or ''
        gattung_code = (klassen.get(ident) or {}).get('gattung') or ''

        name = sauberer_name((quelle.get('name') or {}).get(sprache)
                             or (item.get('n') or {}).get(sprache)
                             or (quelle.get('name') or {}).get('en')
                             or (item.get('n') or {}).get('en')
                             or (quelle.get('name') or {}).get('de')
                             or (item.get('n') or {}).get('de') or '', sprache)
        if item.get('instanztruhe_neu'):
            name = sauberer_name((item.get('n') or {}).get(sprache), sprache)
        if not name:
            continue

        # A few valid client items (currently quest-specific frames) have no
        # equipment record at all. Keep them searchable as ordinary items
        # instead of losing them from the catalogue.
        kat = (quelle.get('category') or item.get('kat') or 'ITEM').upper()
        kat = KATEGORIE_ALIAS.get(kat, kat)
        if kat == 'ITEM' and klasse_code == SCHMUCK_KLASSE:
            kat = 'JEWELLERY'
        kat = KATEGORIEN.index(kat) if kat in KATEGORIEN else -1
        if kat < 0:
            continue

        platz = (quelle.get('slot') or item.get('slot') or '').strip()
        platz = ' '.join(platz.split())
        # Right-hand and left-hand jewellery share one label; two entries for
        # "Finger" would split the same thing.
        for seite in ('RIGHT_', 'LEFT_'):
            if platz.startswith(seite):
                platz = platz[len(seite):]
        platz_id = -1
        # Every kind carries its slot, not only armour and weapons: jewellery
        # and cosmetic gear are told apart by it.
        if platz:
            if platz not in platz_index:
                platz_index[platz] = len(plaetze)
                plaetze.append(namen.get(platz) or platz.replace('_', ' ').title())
            platz_id = platz_index[platz]

        art = ''
        if kat == KAT['ARMOUR']:
            art = (quelle.get('armour_type') or item.get('sub') or '').strip()
            art_quelle = ruestung
        elif kat in (KAT['WEAPON'], KAT['LEGENDARY_WEAPON']):
            art = (quelle.get('weapon_type') or item.get('sub') or '').strip()
            art_quelle = waffen
        else:
            art_quelle = {}
        art_id = -1
        if art and art_quelle is not None:
            if art not in art_index:
                art_index[art] = len(arten)
                arten.append(art_quelle.get(art) or art.replace('_', ' ').title())
            art_id = art_index[art]

        klasse_id = klasse_index.get(klasse_code, -1) if kat == KAT['ITEM'] else -1
        if kat == KAT['ITEM'] and klasse_id < 0:
            # The client enum reserves index 0 for an unclassified item.
            klasse_id = 0
        gattung_id = gattung_index.get(gattung_code, -1) if kat == KAT['JEWELLERY'] else -1

        stufe = quelle.get('item_level')
        if not isinstance(stufe, int):
            stufe = item.get('l')
        if not isinstance(stufe, int) or stufe <= 0:
            stufe = 0

        # Die Mindeststufe fehlt im Client-Katalog bei 7.495 Gegenständen, im
        # vollständigen Export steht sie als "ml". Der Katalog bleibt erste
        # Quelle, weil die Detailseite ihn ebenfalls zeigt; der Export füllt
        # nur die Lücke. 0 heißt danach: keine Mindeststufe belegt.
        min_stufe = klassen.get(ident, {}).get('minLevel') or 0
        try:
            min_stufe = int(min_stufe)
        except (TypeError, ValueError):
            min_stufe = 0
        if min_stufe <= 0:
            ersatz = quelle.get('min_level') or item.get('ml') or 0
            try:
                ersatz = int(ersatz)
            except (TypeError, ValueError):
                ersatz = 0
            if ersatz > 0:
                min_stufe = ersatz

        eintraege.append([ident, name, quelle.get('icon') or item.get('ic') or 0, kat,
                          qualitaet(quelle.get('quality') or item.get('q')),
                          platz_id, art_id, stufe, klasse_id, gattung_id,
                          klassen.get(ident, {}).get('requiredClass', ''),
                          klassen.get(ident, {}).get('requiredRace', ''),
                          klassen.get(ident, {}).get('armourType', ''),
                          klassen.get(ident, {}).get('weaponType', ''),
                          min_stufe,
                          bool(klassen.get(ident, {}).get('hasExtraRequirement')),
                          bool(klassen.get(ident, {}).get('scalable')),
                          schaden_index.get((klassen.get(ident) or {}).get('damageType') or '', -1),
                          kurven_index.get((klassen.get(ident) or {}).get('scaling') or '', -1),
                          buendel_je_klasse.get(klasse_code, buendel_index['rest'])
                          if kat == KAT['ITEM'] else -1])

    eintraege.sort(key=lambda zeile: (schluessel(zeile[1]), zeile[0]))
    daten = {
        'sprache': sprache,
        'kat': kategorien,
        'katKey': list(KATEGORIEN),
        'platz': plaetze,
        'art': arten,
        # Keys let a catalogue page link straight to "Alle Helme" without
        # depending on the label text of a language.
        'platzKey': list(platz_index),
        'artKey': list(art_index),
        'klasse': klasse_liste,
        'klasseKey': list(klasse_index),
        'classToolKeys': klassenwerkzeug_klassen,
        'classNames': klassen_labels(),
        'gattung': gattung_liste,
        'gattungKey': list(gattung_index),
        # Mittlere Ebene unter „Sonstiges“; die Client-Klasse bleibt darunter.
        'buendel': buendel_liste,
        'buendelKey': list(BUENDEL_REIHENFOLGE),
        # Filter "Schadensart": Schlüssel für die Adresse, Namen für die Anzeige.
        'schaden': schaden_liste,
        'schadenKey': [code for _, code, _ in beschriftet],
        'instanceChest': sorted(zeile[0] for zeile in eintraege if zeile[0] in truhen),
        'e': eintraege,
    }
    text = ('/* Generated by build_gegenstandssuche.py. Do not edit by hand. */\n'
            'window.MQL_GEGENSTAENDE = %s;\n' % json.dumps(daten, ensure_ascii=False,
                                                           separators=(',', ':')))
    (WEB / ('gegenstaende-%s.js' % sprache)).write_text(text, encoding='utf-8')
    return len(eintraege), (WEB / ('gegenstaende-%s.js' % sprache)).stat().st_size


def main():
    items = json.loads((DATEN / 'items.json').read_text(encoding='utf-8'))['items']
    typen = json.loads((DATEN / 'gegenstand-typen.json').read_text(encoding='utf-8'))
    roh = roh_export()
    truhen = truhen_ids(lade_beute())
    items = beute_ergaenzen(items, roh, truhen)
    klassen = roh_klassen()
    klasse_namen = enum_namen('ItemClass')
    gattung_namen = enum_namen('EquipmentCategory')
    schadensart_namen = schadensarten(klassen)
    # Ohne die Klassen aus dem Katalog fiele Schmuck zurück in "Sonstiges" und
    # die Gruppen wären still falsch. Lieber abbrechen als das ausliefern.
    if roh and not (klassen and klasse_namen and gattung_namen):
        raise SystemExit('Item-Katalog unvollständig: %s und %s mit ItemClass und '
                         'EquipmentCategory erwartet.' % (ITEM_META, ENUMS))

    # Skalierung: je Angabe eine Kurve, jede Kurve nur einmal in der Datei.
    specs = {(klassen.get(i) or {}).get('scaling') or '' for i in items}
    je_spec = skalierung_kurven(specs)
    kurven, kurven_index = [], {}
    for spec in sorted(je_spec):
        schluessel = json.dumps(je_spec[spec], separators=(',', ':'))
        if schluessel not in kurven_index:
            kurven_index[schluessel] = len(kurven)
            kurven.append(je_spec[spec])
    spec_index = {spec: kurven_index[json.dumps(kurve, separators=(',', ':'))]
                  for spec, kurve in je_spec.items()}
    # Which curve turns the character level into the effective item level, per
    # item. The item page evaluates a scalable item's values at that level.
    item_kurven = {}
    for ident in items:
        index = spec_index.get((klassen.get(ident) or {}).get('scaling') or '', -1)
        if index >= 0:
            item_kurven[ident] = index
    SKALIERUNG_INDEX.write_text(
        json.dumps(item_kurven, separators=(',', ':')), encoding='utf-8')
    SKALIERUNG.write_text(
        '/* Written by build_gegenstandssuche.py. Do not edit by hand. */\n'
        'window.MQL_SKALIERUNG = %s;\n'
        % json.dumps({'kurven': kurven}, ensure_ascii=False, separators=(',', ':')),
        encoding='utf-8')

    for sprache in SPRACHEN:
        anzahl, groesse = sprache_datei(sprache, items, typen, roh, klassen,
                                        klasse_namen, gattung_namen,
                                        schadensart_namen, spec_index, truhen)
        print('%s: %d Gegenstände, %.1f MB' % (sprache, anzahl, groesse / 1048576.0))
    print('Skalierung: %d Kurven, %.0f kB'
          % (len(kurven), SKALIERUNG.stat().st_size / 1024))


if __name__ == '__main__':
    main()
