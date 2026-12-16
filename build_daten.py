#!/usr/bin/env python3
"""Builds the data for the map view from the neutral catalogue.

Reads `catalogue.json` and `daten/karten.json` and writes:

- `web/daten-<language>.js` – loaded by the page via <script> (no
                    fetch, so the page also works via file://)
- `daten/quests-<language>.json` – the same data as plain JSON, for reading

Only quests with a recorded position are included. No position is invented:
what has no target in the catalogue does not appear on the map.

Usage:

    python3 build_daten.py --sprache de
    python3 build_daten.py --sprache en

The catalogue is a build input: `lotro-dat-exporter`'s catalogue CLI writes
it (default `~/.cache/llb-catalogue`); `--katalog` points elsewhere.
"""
import argparse
import functools
import hashlib
import html
import json
import re
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent
BASIS = Path.home() / 'Developer/Lotro'
sys.path.insert(0, str(HIER / 'tools'))
STANDARD_FORTSCHRITT = BASIS / 'MagicQuestLog/plugin/MagicQuestLog/Data/Progress.lua'
STANDARD_KARTEN = HIER / 'daten/karten.json'
KARTENDATEN = Path.home() / 'Developer' / 'Lotro' / 'lotro-data' / 'map-definitions.json'
sys.path.insert(0, str(BASIS / 'MagicQuestLog/tools'))
from game_maps import GameMaps  # noqa: E402
import texte_i18n  # noqa: E402

# Maps, bounds and hierarchy come from the game (game_maps.py); MoorMap is not read.
# Maps whose bounds do not hold for the places below them show only their own dots
# (checked by drawing each sub-map's bounds onto the image, 03.11.2026): the
# Rivendell steadings' bounds are far too large, Erebor's sub-map lies outside.
OHNE_UNTERPUNKTE_NAMEN = ('Rivendell', 'Erebor')


@functools.lru_cache(maxsize=None)
def spielkarten():
    return GameMaps()


@functools.lru_cache(maxsize=None)
def kartennamen(sprache):
    """Map id -> map name in this language, from the neutral map definitions
    (the same names the client prints in its map menu). Empty when the file is
    missing."""
    if not KARTENDATEN.is_file():
        return {}
    daten = json.loads(KARTENDATEN.read_text(encoding='utf-8'))
    namen = {}
    for eintrag in daten['maps'] + daten['interiors']:
        texte = eintrag.get('name') or {}
        name = texte.get(sprache) or texte.get('en')
        if name:
            namen[str(eintrag['id'])] = kartenname_putzen(
                html.unescape(name).replace('\\q', '"'))
    return namen


def kartenname_putzen(name):
    """Game markup ("[fp]") and MoorMap's image ids (",0x4114…") out of a map name."""
    name = re.sub(r'\[[a-z]{1,3}\]', '', name or '')
    name = re.sub(r'\s*,\s*0x[0-9A-Fa-f].*$', '', name)
    return name.strip()


def name_ueber_englisch(name, sprache):
    """A map our labels miss by id: find its English name among the English labels
    and take the same label in this language ("helm's deep" -> "Helms Klamm")."""
    name = kartenname_putzen(name)
    # "Glittering Caves (before dawn)": the base name is translated, the
    # parenthesis has no game label and stays.
    treffer = re.match(r'^(.*?)(\s*\([^)]*\))?$', name)
    grund, zusatz = treffer.group(1), treffer.group(2) or ''

    def gleich(a, b):
        a, b = a.lower().strip(), b.lower().strip()
        return a == b or re.sub(r'^the ', '', a) == re.sub(r'^the ', '', b) or a.endswith(': ' + b)

    for schluessel, wert in kartennamen('en').items():
        if gleich(wert, grund):
            return kartennamen(sprache).get(schluessel, wert) + zusatz
    for englisch, sprachen in gebietsnamen().items():
        if gleich(englisch, grund):
            return sprachen.get(sprache, englisch) + zusatz
    return name[:1].upper() + name[1:]


GEBIETSNAMEN = None


@functools.lru_cache(maxsize=None)
def gebietsnamen():
    """English area name -> its names in all languages.

    Preferred source is the neutral catalogue's area tree, so website and plugin
    use the same names. Without a loaded catalogue the DAT export is read
    directly (same data, same rule).
    """
    if GEBIETSNAMEN is not None:
        return GEBIETSNAMEN
    datei = Path.home() / 'Developer/Lotro/lotro-data/full-dat-en-de-fr-2026-11-03/areas.json'
    namen = {}
    if datei.is_file():
        for gebiet in json.loads(datei.read_text(encoding='utf-8')):
            texte = (gebiet.get('title') or {}).get('texts') or {}
            if texte.get('en'):
                namen.setdefault(texte['en'], texte)
    return namen


@functools.lru_cache(maxsize=None)
def karten_ueberschreibungen():
    """Reviewed DAT-area labels and optional presentation parents, keyed by map ID."""
    from gebietssicht import configuration
    return {int(ident): dict(row)
            for ident, row in configuration().get('map_overrides', {}).items()}


def gebietsname(englisch, sprache):
    """Localized DAT area name, cleaned with the same rules as map labels."""
    texte = gebietsnamen().get(englisch) or {}
    name = texte.get(sprache) or texte.get('en') or ''
    return kartenname_putzen(html.unescape(name).replace('\\q', '"'))


def kartenname(ident, sprache):
    """A game map's name in this language. A map the labels miss takes the part
    before ':' its children share ("Ost-Rohan: Die Steppe" -> "Ost-Rohan"), then its
    English name looked up among the area names."""
    spiel = spielkarten()
    name = kartennamen(sprache).get(str(ident))
    if name:
        return name
    kinder = [kartennamen(sprache).get(str(anderer)) or '' for anderer, eintrag in spiel.maps.items()
              if eintrag['parent'] == ident]
    vorsilben = {re.sub(r'\s+', ' ', name.replace('\xa0', ' ').split(':', 1)[0]).strip()
                 for name in kinder if ':' in name}
    if len(vorsilben) == 1:
        return vorsilben.pop()
    name = name_ueber_englisch(spiel.maps[ident]['name'], sprache)
    if name and not re.fullmatch(r'(?:Karte|Map|Carte)\s+\d+', name, re.IGNORECASE):
        return name
    override = karten_ueberschreibungen().get(int(ident), {})
    area_name = gebietsname(override.get('area', ''), sprache)
    if area_name:
        return area_name
    fallback = {'de': 'Karte', 'en': 'Map', 'fr': 'Carte'}.get(sprache, 'Map')
    return '%s %d' % (fallback, ident)


def kartenpfad(ident, pfad, baum, mit_bild, sprache):
    """Presentation path for a map, optionally placed under a sibling overview.

    The actual map ID remains the final path element; only the visible parent
    path is redirected. This lets variant maps share a landscape without
    changing their geometry or the game's map hierarchy.
    """
    override = karten_ueberschreibungen().get(int(ident), {})
    target = override.get('merge_into')
    if target is None:
        return ([baum[index]['name'] for index in pfad],
                [index if index in mit_bild else None for index in pfad])

    target_chain = spielkarten().chain(int(target))
    if not target_chain or not pfad or target_chain[0] != pfad[0]:
        return ([baum[index]['name'] for index in pfad],
                [index if index in mit_bild else None for index in pfad])

    siblings = [
        map_id for map_id, row in karten_ueberschreibungen().items()
        if row.get('merge_into') == target and row.get('area') == override.get('area')
    ]
    localized = gebietsname(override.get('area', ''), sprache)
    if len(siblings) > 1:
        variant = siblings.index(int(ident)) + 1
        suffix = {'de': 'Kartenvariante', 'en': 'Map variant',
                  'fr': 'Variante de carte'}.get(sprache, 'Map variant')
        label = '%s · %s %d' % (localized, suffix, variant)
    else:
        label = localized
    display_ids = target_chain + [int(ident)]
    labels = [baum[index]['name'] for index in target_chain] + [label]
    map_ids = [index if index in mit_bild else None for index in display_ids]
    return labels, map_ids


# Area names of the catalogue that name a map under another name, the same in all
# languages: Imlad Morgul is the Morgul Vale, Umbar the Cape of Umbar. Given by the
# maps' English names in the game data.
NAMENSBEZUG = {'imladmorgul': 'Morgul Vale', 'umbar': 'Cape of Umbar'}


def abstand(a, b):
    """Edit distance (insert, delete, replace)."""
    vorher = list(range(len(b) + 1))
    for i, zeichen in enumerate(a, 1):
        jetzt = [i]
        for j, anderes in enumerate(b, 1):
            jetzt.append(min(vorher[j] + 1, jetzt[j - 1] + 1, vorher[j - 1] + (zeichen != anderes)))
        vorher = jetzt
    return vorher[-1]


def kartenpfade(quests, karten, sprache, art):
    """The tree follows the game's maps: Eriador > Breeland > Bree.

    A quest hangs on the map of its quest giver, or of its first objective; a deed
    on the most detailed map that holds three quarters of its objectives (the ruins of Bree-land
    on Bree-land, not on Archet). Each level carries its map index in `fk` (None
    for a map without an image, which only groups). Quests the catalogue files
    under a section (epic story, instances, festivals …) keep that section, and a
    quest without any place goes to the map that bears its area's name."""
    spiel = spielkarten()
    mit_bild = {karte['idx'] for karte in karten}
    baum = {ident: {'name': kartenname(ident, sprache)} for ident in spiel.maps}

    def normal(name):
        name = re.sub(r'^.*?:\s*', '', (name or '').replace('\xa0', ' ').lower())
        name = name.split(',')[0]
        name = re.sub(r"^(der|die|das|the|le|la|les|l')\s*", '', name)
        return re.sub(r'[^0-9a-zà-ÿ]', '', name)

    def kette(index):
        return spiel.chain(index)

    def gemeinsam(ketten):
        erste = ketten[0]
        laenge = 0
        while laenge < len(erste) and all(len(k) > laenge and k[laenge] == erste[laenge] for k in ketten):
            laenge += 1
        return erste[:laenge]

    # Every map of the tree can be found by name (also the ones no entry hangs on yet).
    je_name = {}
    for index in sorted(baum, key=lambda i: -spiel.depth(i)):
        glieder = kette(index)
        if glieder:
            je_name.setdefault(normal(baum[index]['name']),
                               ([baum[i]['name'] for i in glieder], [i if i in mit_bild else None for i in glieder]))

    def finde(name):
        schluessel = normal(name)
        if len(schluessel) < 4:
            return je_name.get(schluessel)
        if schluessel in je_name:
            return je_name[schluessel]
        if schluessel in NAMENSBEZUG:
            index = next(i for i, e in spiel.maps.items() if e['name'] == NAMENSBEZUG[schluessel])
            return ([baum[i]['name'] for i in kette(index)], [i if i in mit_bild else None for i in kette(index)])
        # Inflection only ("Einsamen Lande" / "Einsame Lande"): at most two letters
        # apart, same start.
        for anderer, wert in je_name.items():
            if len(anderer) >= 6 and anderer[:4] == schluessel[:4] and abstand(anderer, schluessel) <= 2:
                return wert
        return None
    # Interior maps hang under the area whose quests play there: their own frame
    # lies in reserved space, so the geometry cannot tie them to a landscape.
    orte_je_karte = {}
    for quest in quests:
        for ziel in quest.get('t') or []:
            orte_je_karte.setdefault(ziel[0], []).append(quest)
    for ident, eintrag in spiel.maps.items():
        if not eintrag.get('interior') or eintrag.get('parent'):
            continue
        belegt = orte_je_karte.get(ident) or []
        if not belegt:
            continue
        zaehlung = {}
        for quest in belegt:
            schluessel = (quest.get('r') or '', quest.get('z') or '')
            zaehlung[schluessel] = zaehlung.get(schluessel, 0) + 1
        (_, zone), _ = max(zaehlung.items(), key=lambda paar: paar[1])
        pfad = finde(zone) if zone else None
        keys = [index for index in (pfad[1] if pfad else []) if index is not None]
        if keys:
            eintrag['parent'] = keys[-1]

    zaehler = {'karte': 0, 'name': 0, 'sektion': 0, 'ohne': 0}
    ohne_ort = []
    for quest in quests:
        if quest.get('_sek'):
            zaehler['sektion'] += 1
            continue
        if art == 'taten' and (quest['t'] or quest.get('h')):
            # The most detailed map that holds at least three quarters of the
            # objectives: a few stray ones on the overview must not lift the ruins
            # of Bree-land up to Eriador.
            ketten = [kette(ziel[0]) for ziel in (quest['t'] or quest.get('h', []))] or [[]]
            pfad = gemeinsam(ketten)
            for laenge in range(max(len(k) for k in ketten), len(pfad), -1):
                zaehlung = {}
                for k in ketten:
                    if len(k) >= laenge:
                        zaehlung[tuple(k[:laenge])] = zaehlung.get(tuple(k[:laenge]), 0) + 1
                bester = max(zaehlung.items(), key=lambda paar: paar[1]) if zaehlung else None
                if bester and bester[1] >= 0.75 * len(ketten):
                    pfad = list(bester[0])
                    break
        else:
            ort = quest.get('gt') or (quest['t'][0] if quest['t'] else None)
            pfad = kette(ort[0]) if ort else []
        if not pfad:
            ohne_ort.append(quest)
            continue
        quest['f'], quest['fk'] = kartenpfad(pfad[-1], pfad, baum, mit_bild, sprache)
        zaehler['karte'] += 1
    for quest in ohne_ort:
        treffer, stelle = None, -1
        for stelle in range(len(quest['f']) - 1, -1, -1):
            treffer = finde(quest['f'][stelle])
            if treffer and (stelle > 0 or len(quest['f']) == 1):
                break
            treffer = None
        if treffer:
            # Found only by a coarser name: the finer old area stays as a section.
            # Drop parts that only repeat the place ("Täler des Anduin: Laerlad"
            # under Täler des Anduin becomes "Laerlad").
            rest = []
            for teil in quest['f'][stelle + 1:]:
                teil = re.sub(r'^' + re.escape(quest['f'][stelle]) + r'\s*:\s*', '', teil)
                if teil and normal(teil) != normal(quest['f'][stelle]) and (not rest or rest[-1] != teil):
                    rest.append(teil)
            if rest:
                quest['a'] = ' › '.join(rest + ([quest['a']] if quest.get('a') else []))
                quest['ak'] = 1
            quest['f'], quest['fk'] = list(treffer[0]), list(treffer[1])
            zaehler['name'] += 1
        else:
            zaehler['ohne'] += 1
    for quest in quests:
        quest.pop('_sek', None)
        if quest.get('a') and quest.get('f') and quest['a'] == quest['f'][-1]:
            # The old area became the node itself; a section of the same name repeats it.
            quest.pop('a', None)
            quest.pop('ak', None)
        if quest.get('fk'):
            # The place names in the details follow the same path as the tree.
            pfad = quest['f']
            quest['r'] = pfad[0]
            quest['z'] = pfad[1] if len(pfad) > 1 else pfad[0]
            quest['u'] = ' › '.join(pfad[2:])
    print('Map tree: %(karte)d on a map, %(name)d by area name, %(sektion)d in sections, '
          '%(ohne)d keep their old place' % zaehler)


# Game markup like <rgb=#FF0000>…</rgb>, plus the rare <b>/<i>/<u>/<br>.
# The old patterns contained "%s" placeholders that were never filled in, so
# they matched nothing and the tags ended up in the JSON.
MARKUP = re.compile(r'</?(?:rgb|b|i|u|br)\b[^>]*>', re.IGNORECASE)
COUNTER = re.compile(r'\(\s*\$\{NUMBER\}\s*/\s*\$\{TOTAL\}\s*\)')
# The client writes gendered nouns as "{Freund[m]|Freundin[f]}". The catalogue
# has always shown both forms ("Räuber-Bezwinger / Räuber-Bezwingerin"), so the
# deed names follow the same style instead of showing the raw template.
GESCHLECHT = re.compile(r'\{([^{}|]*)\[m\]\|([^{}|]*)\[f\]\}')
# A few deeds arrive with the client's own list marker in front ("-1:…", "1…").
LISTENMARKE = re.compile(r'^\s*-?\d+:?\s*')
# One deed name carries an opening brace without a template behind it. Removing
# the brace keeps the client's own words; nothing is guessed into it.
BRESTE = re.compile(r'[{}]')

SEKTIONEN = {
    'de': {
        'story': 'Epische Geschichte', 'shadow': 'Epische Geschichte',
        'themeEpic': 'Epische Geschichte', 'themeClass': 'Klassenaufgaben',
        'themeOrigin': 'Herkunftsaufgaben', 'themeOther': 'Ohne Gebiet',
        'missions': 'Missionen', 'craft': 'Handwerk', 'festivals': 'Feste',
        'instances': 'Instanzen', 'other': 'Ohne Gebiet', 'more': 'Weitere Inhalte',
    },
    'en': {
        'story': 'Epic Story', 'shadow': 'Epic Story',
        'themeEpic': 'Epic Story', 'themeClass': 'Class quests',
        'themeOrigin': 'Origin quests', 'themeOther': 'No region',
        'missions': 'Missions', 'craft': 'Crafting', 'festivals': 'Festivals',
        'instances': 'Instances', 'other': 'No region', 'more': 'More content',
    },
    'fr': {
        'story': 'Histoire épique', 'shadow': 'Histoire épique',
        'themeEpic': 'Histoire épique', 'themeClass': 'Quêtes de classe',
        'themeOrigin': 'Quêtes d’origine', 'themeOther': 'Sans région',
        'missions': 'Missions', 'craft': 'Artisanat', 'festivals': 'Festivals',
        'instances': 'Instances', 'other': 'Sans région', 'more': 'Autres contenus',
    },
}

TOKENS = {
    'de': {'PLAYER': 'Ihr', 'PLAYERNAME': 'Ihr', 'SURNAME': 'Ihr',
           'CLASS': 'Eure Klasse', 'RACE': 'Euer Volk',
           'band': 'Band', 'zaehler': '(Anzahl im Spiel)', 'wert': '[Spielwert]'},
    'en': {'PLAYER': 'you', 'PLAYERNAME': 'you', 'SURNAME': 'you',
           'CLASS': 'your class', 'RACE': 'your race',
           'band': 'Book', 'zaehler': '(count in game)', 'wert': '[game value]'},
    'fr': {'PLAYER': 'vous', 'PLAYERNAME': 'vous', 'SURNAME': 'vous',
           'CLASS': 'votre classe', 'RACE': 'votre race',
           'band': 'Livre', 'zaehler': '(nombre en jeu)', 'wert': '[valeur du jeu]'},
}


# The game's reward table names an item but carries no ID; the reward index
# built by build_belohnungen.py lists every item with the quests/deeds that
# award it. That pair (source id, name) is the key — names alone are ambiguous
# (520 item names exist two or three times).
_REWARD_IDS = {}


def belohnungs_ids(sprache):
    """(source id, item name) -> item ID, read once per run."""
    if sprache in _REWARD_IDS:
        return _REWARD_IDS[sprache]
    index = {}
    datei = HIER / 'web' / ('belohnungen-%s.js' % sprache)
    if datei.is_file():
        text = datei.read_text(encoding='utf-8')
        marke = 'window.MQL_BELOHNUNGEN = '
        if marke in text:
            daten = json.loads(text[text.index(marke) + len(marke):text.rindex(';')])
            for eintrag in daten.get('g') or []:
                kennung, name = str(eintrag[0]), eintrag[1]
                for quelle in eintrag[5] or []:
                    index[(str(quelle[1]), name)] = kennung
    _REWARD_IDS[sprache] = index
    return index


def ortswert(eintrag, index):
    """Position `index` (1..n) of a Lua reward row or a plain Python list."""
    if isinstance(eintrag, list):
        return eintrag[index - 1] if 0 < index <= len(eintrag) else None
    return eintrag[index]


def belohnungen(wert, kennung=None, sprache='de'):
    """Normalise a catalogue reward list for the page.

    Always seven fields so the page can read them by position: kind, name,
    quality, item level, count, bound, item ID. The ID is empty where the
    reward index does not know the pair. Non-item kinds leave the numbers at 0.
    """
    ids = belohnungs_ids(sprache) if kennung else {}
    liste = []
    for eintrag in step_list(wert):
        art = str(ortswert(eintrag, 1) or '')
        name = str(ortswert(eintrag, 2) or '')
        if not art or not name:
            continue
        if art == 'i':
            werte = [int(ortswert(eintrag, 3) or 0), int(ortswert(eintrag, 4) or 0),
                     int(ortswert(eintrag, 5) or 1), int(ortswert(eintrag, 6) or 0)]
        elif art == 'c':
            werte = [int(ortswert(eintrag, 3) or 0), int(ortswert(eintrag, 4) or 0),
                     1, int(ortswert(eintrag, 5) or 0)]
        else:
            werte = [0, 0, 1, 0]
        liste.append([art, name] + werte + [ids.get((str(kennung), name), '')])
    return liste


def label(schluessel, name, sprache):
    """Display name of a path part. "@volume:I" becomes "Band I" / "Book I"."""
    name = str(name or '')
    if not name.startswith('@'):
        return name
    koerper = name[1:]
    if koerper.startswith('volume:'):
        return '%s %s' % (TOKENS[sprache]['band'], koerper.split(':', 1)[1])
    return SEKTIONEN[sprache].get(koerper.split(':', 1)[0], koerper)


def clean(text, zaehler, sprache, *, keep_numbered_title=False):
    """Make game text readable: strip markup, replace placeholders.

    For objectives `zaehler` is passed empty, because the page appends the
    count itself behind the text – otherwise it would appear twice.
    """
    if not text:
        return ''
    text = str(text)
    text = MARKUP.sub('', text)
    text = COUNTER.sub(zaehler, text)
    # Quest chapter names such as "01. Die weiteren Abenteuer …" have a
    # real numeric title prefix, unlike technical list markers such as "-1:".
    if not keep_numbered_title or not re.match(r'^\s*\d+\.\s', text):
        text = LISTENMARKE.sub('', text)
    text = GESCHLECHT.sub(lambda treffer: '%s / %s' % (treffer.group(1), treffer.group(2)), text)
    text = BRESTE.sub('', text)
    for key in ('PLAYER', 'PLAYERNAME', 'SURNAME', 'CLASS', 'RACE'):
        text = text.replace('${%s}' % key, TOKENS[sprache][key])
    text = re.sub(r'\$\{[^}]*\}', TOKENS[sprache]['wert'], text)
    return (text.replace('\\n', '\n').replace('\\q', '"').replace('\r\n', '\n')).strip()


def step_list(container):
    """Lua table 1..n or a plain list as a list, nil-safe."""
    if container is None:
        return []
    if isinstance(container, list):
        return container
    return [container[index] for index in range(1, len(container) + 1)]


def field(record, name, default=None):
    value = record[name] if name in record else default
    return default if value is None else value


def ortsgruppen(karten_datei):
    """Codes of the quest groups that are real places (see baue_geografie.py).

    If the file is missing, the set stays empty: then all `category:` levels
    outside the sections disappear. Better no grouping than a wrong geography.
    """
    datei = Path(karten_datei).parent / 'geografie.json'
    if not datei.is_file():
        return set()
    inhalt = json.loads(datei.read_text(encoding='utf-8'))
    return {str(code) for code in inhalt.get('codes', {})}


MERKMALE = None


def quest_geber_ids():
    """First recorded giver ID for each quest, when the giver catalogue exists.

    The map client currently carries only the giver's display name. The
    generated giver catalogue already has the exact quest-to-NPC relation, so
    reusing it avoids guessing between same-named NPCs.
    """
    datei = HIER / 'daten' / 'auftraggeber.json'
    if not datei.is_file():
        return {}
    try:
        daten = json.loads(datei.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return {str(quest).upper(): str(geber).upper()
            for quest, geber in (daten.get('quest_giver') or {}).items()}


def questmerkmale():
    """Which instance row belongs to which chapter, and which completion rules a
    quest out (see tools/build_questmerkmale.py). Without the file both stay empty:
    then nothing is folded and nothing is ruled out."""
    global MERKMALE
    if MERKMALE is None:
        datei = HIER / 'daten' / 'questmerkmale.json'
        inhalt = json.loads(datei.read_text(encoding='utf-8')) if datei.is_file() else {}
        MERKMALE = ({str(k).upper(): str(v).upper() for k, v in (inhalt.get('instanzen') or {}).items()},
                    {str(k).upper(): [str(x).upper() for x in v]
                     for k, v in (inhalt.get('ausgeschlossen') or {}).items()})
    return MERKMALE



AREA_LABELS = None
CURRENT_ALIASES = {}
CURRENT_GEOGRAPHY = {}
CURRENT_HIDDEN_KEYS = set()


def resolve_area_key(key):
    """Resolve a persisted or catalogue area key through `area_aliases`."""
    key = str(key or '')
    seen = set()
    while key in CURRENT_ALIASES and key not in seen:
        seen.add(key)
        key = str(CURRENT_ALIASES[key])
    return key


def visible_area_key(key):
    """Canonical key of a visible catalogue node, or '' when hidden/unknown."""
    key = resolve_area_key(key)
    if not key or key in CURRENT_HIDDEN_KEYS:
        return ''
    if CURRENT_AREATREE and key not in CURRENT_AREATREE:
        return ''
    return key


def arealabel(key, sprache):
    """Display name of a visible region/zone/area key from `area_tree`."""
    global AREA_LABELS
    key = resolve_area_key(key)
    if not key or key in CURRENT_HIDDEN_KEYS:
        return ''
    if AREA_LABELS is None:
        AREA_LABELS = dict(CURRENT_AREATREE)
    node = AREA_LABELS.get(key) or {}
    labels = node.get('labels') or {}
    return str(labels.get(sprache) or labels.get('en') or '').replace('\xa0', ' ')


def deed_type_label(key, sprache):
    """Localized deed type from the catalogue's language-neutral type key."""
    if not key:
        key = 'other'
    try:
        return texte_i18n.text(sprache, 'word.deed_type_' + str(key))
    except KeyError:
        return texte_i18n.text(sprache, 'word.deed_type_other')


def normalisiere_ort(name):
    name = re.sub(r'^.*?:\s*', '', (name or '').replace('\xa0', ' ').lower())
    name = name.split(',')[0]
    name = re.sub(r"^(der|die|das|the|le|la|les|l')\s*", '', name)
    return re.sub(r'[^0-9a-zà-ÿ]', '', name)


CURRENT_CATALOGUE = {}
CURRENT_AREATREE = {}


def ortskette_aufloeser(sprache, karten):
    """Label -> (display path, map id path) in the game map tree."""
    spiel = spielkarten()
    mit_bild = {karte['idx'] for karte in karten}
    baum = {ident: {'name': kartenname(ident, sprache)} for ident in spiel.maps}
    je_name = {}
    def kette(index):
        return spiel.chain(index)
    for index in sorted(baum, key=lambda i: -spiel.depth(i)):
        glieder = kette(index)
        if glieder:
            je_name.setdefault(normalisiere_ort(baum[index]['name']),
                               (glieder,))
    def finde(name):
        schluessel = normalisiere_ort(name)
        if len(schluessel) < 4:
            return je_name.get(schluessel)
        if schluessel in je_name:
            return je_name[schluessel]
        if schluessel in NAMENSBEZUG:
            index = next(i for i, e in spiel.maps.items() if e['name'] == NAMENSBEZUG[schluessel])
            return (kette(index),)
        for anderer, wert in je_name.items():
            if len(anderer) >= 6 and anderer[:4] == schluessel[:4] and abstand(anderer, schluessel) <= 2:
                return wert
        return None
    def aufloesen(name):
        treffer = finde(name)
        if not treffer:
            return None
        glieder = treffer[0]
        return kartenpfad(glieder[-1], glieder, baum, mit_bild, sprache)
    return aufloesen


def platzierung(key, sprache, aufloesen, arealabel_fn, region_label):
    """Map placement path for one explicit zone/region key."""
    zone_label = arealabel_fn(key, sprache) if key.startswith(('zone:', 'region:', 'area:')) else key
    treffer = aufloesen(zone_label)
    if treffer:
        return list(treffer[0]), list(treffer[1])
    if key.startswith('region:'):
        label = zone_label
        reg = aufloesen(label)
        if reg:
            return list(reg[0]), list(reg[1])
        return [label], [None]
    labels = [region_label] if region_label and region_label != zone_label else []
    if zone_label:
        labels.append(zone_label)
    reg_treffer = aufloesen(region_label) if region_label else None
    ids = list(reg_treffer[1]) if reg_treffer else [None]
    while len(ids) < len(labels):
        ids.append(None)
    return labels, ids[:len(labels)]


def strukturfelder(record, sprache, art, aufloesen):
    """Explicit place, type and topic fields from the catalogue in web form.

    Place keys resolve through the visible `area_tree` (canonical keys after
    `area_aliases`) to localized names. `reg`/`zon`/`are` keep the display
    name lists; `geo`/`gek` carry the complete region → zone → area paths as
    parallel localized names and stable keys, so duplicate area names stay
    distinct and hidden nodes never reach a filter. `gpl` keeps the historical
    region/zone pairs for older consumers; `pl`/`pk` are the map-tree placement
    paths for deeds. `f`/`fk` stay the original map/dot path.
    """
    reg_keys = []
    for raw in record.get('regions') or []:
        key = visible_area_key(raw)
        if key and key not in reg_keys:
            reg_keys.append(key)
    zon_keys = []
    for raw in record.get('zones') or []:
        key = visible_area_key(raw)
        if key and key not in zon_keys:
            zon_keys.append(key)
    are_keys = []
    for raw in record.get('areas') or []:
        key = visible_area_key(raw)
        if key and key not in are_keys:
            are_keys.append(key)

    def parent_of(key):
        parent = (CURRENT_AREATREE.get(key) or {}).get('parent')
        if not parent:
            return ''
        # Parent keys in the tree are already visible; alias resolution keeps
        # a future catalogue consistent as well.
        return visible_area_key(parent)

    reg = []
    for key in reg_keys:
        name = arealabel(key, sprache)
        if name and name not in reg:
            reg.append(name)
    zon = []
    for key in zon_keys:
        name = arealabel(key, sprache)
        if name and name not in zon:
            zon.append(name)
    are = []
    for key in are_keys:
        name = arealabel(key, sprache)
        if name and name not in are:
            are.append(name)
    gpl = []
    for key in zon_keys:
        parent = parent_of(key)
        region_label = arealabel(parent, sprache) if parent else (reg[0] if reg else '')
        zone_label = arealabel(key, sprache)
        if not region_label and not zone_label:
            continue
        pair = [region_label, zone_label]
        if pair not in gpl:
            gpl.append(pair)
    if not gpl and reg:
        for region_label in reg:
            gpl.append([region_label, ''])

    # Complete explicit paths: region → zone → area (a missing level is '').
    geo, gek = [], []
    represented_zones = set()
    for area_key in are_keys:
        zone_key = parent_of(area_key)
        if not zone_key:
            zone_key = zon_keys[0] if len(zon_keys) == 1 else ''
        region_key = parent_of(zone_key) if zone_key else (reg_keys[0] if reg_keys else '')
        if not region_key:
            continue
        labels = [arealabel(region_key, sprache), arealabel(zone_key, sprache) if zone_key else '',
                  arealabel(area_key, sprache)]
        keys = [region_key, zone_key, area_key]
        if labels[0] and [labels, keys] not in list(zip(geo, gek)):
            geo.append(labels)
            gek.append(keys)
        if zone_key:
            represented_zones.add(zone_key)
    for zone_key in zon_keys:
        if zone_key in represented_zones:
            continue
        region_key = parent_of(zone_key)
        if not region_key:
            continue
        labels = [arealabel(region_key, sprache), arealabel(zone_key, sprache), '']
        keys = [region_key, zone_key, '']
        if labels[0] and labels[1] and [labels, keys] not in list(zip(geo, gek)):
            geo.append(labels)
            gek.append(keys)
    if not geo and reg_keys:
        for region_key in reg_keys:
            labels = [arealabel(region_key, sprache), '', '']
            keys = [region_key, '', '']
            if labels[0] and [labels, keys] not in list(zip(geo, gek)):
                geo.append(labels)
                gek.append(keys)

    out = {}
    if art == 'taten':
        out['reg'] = reg
        out['zon'] = zon
        out['are'] = are
        out['gpl'] = gpl
        if geo:
            out['geo'] = geo
            out['gek'] = gek
        dtype = record.get('type')
        if dtype:
            out['type'] = deed_type_label(dtype, sprache)
            out['dtype'] = str(dtype)
        if record.get('class'):
            out['cls'] = str(record['class'])
        if record.get('deed_filter'):
            out['dfilter'] = str(record['deed_filter'])
        if record.get('deed_tab') is not None:
            out['dtab'] = int(record['deed_tab'])
        if record.get('deed_group') is not None:
            out['dgroup'] = int(record['deed_group'])
        # Placement paths from explicit regions/zones. A deed with several
        # zones is placed in every affected landscape/area tile.
        pl, pk = [], []
        if zon_keys:
            for key in zon_keys:
                parent = parent_of(key)
                region_label = arealabel(parent, sprache) if parent else (reg[0] if reg else '')
                labels, ids = platzierung(key, sprache, aufloesen, arealabel, region_label)
                if labels and [labels, ids] not in list(zip(pl, pk)):
                    pl.append(labels)
                    pk.append(ids)
        elif reg_keys:
            for key in reg_keys:
                labels, ids = platzierung(key, sprache, aufloesen, arealabel, '')
                if labels and [labels, ids] not in list(zip(pl, pk)):
                    pl.append(labels)
                    pk.append(ids)
        if pl:
            out['pl'] = pl
            out['pk'] = pk
    else:
        if reg_keys:
            out['reg'] = reg
        if zon_keys:
            out['zon'] = zon
        if are_keys:
            out['are'] = are
        if gpl:
            out['gpl'] = gpl
        if geo:
            out['geo'] = geo
            out['gek'] = gek
        if record.get('category_id') is not None:
            out['cid'] = int(record['category_id'])
        if record.get('topic'):
            out['topic'] = str(record['topic'])
        if record.get('class'):
            out['cls'] = list(record['class'])
        if record.get('origin'):
            out['origin'] = str(record['origin'])
        if record.get('event'):
            out['event'] = str(record['event'])
        if record.get('world_event_ids'):
            out['wev'] = [int(x) for x in record['world_event_ids']]
    return out

def baue(katalog, karten_datei, orte=None, sprache='de', art='aufgaben'):
    orte = orte or set()
    instanz_kapitel, ausgeschlossen = questmerkmale()
    geber_ids = quest_geber_ids() if art != 'taten' else {}
    bekannt = {karte['idx'] for karte in json.loads(Path(karten_datei).read_text(encoding='utf-8'))}
    umgelegt = verloren = 0
    from catalogue_reader import (geography as katalog_geografie,
                                 load as katalog_laden, load_areas as katalog_flaechen,
                                 records as katalog_eintraege)
    catalogue, detail_dateien = katalog_laden(katalog)
    areas_document = katalog_flaechen(katalog)
    geo_document = katalog_geografie(catalogue, areas_document)
    global GEBIETSNAMEN, AREA_LABELS, CURRENT_CATALOGUE, CURRENT_AREATREE
    global CURRENT_ALIASES, CURRENT_GEOGRAPHY, CURRENT_HIDDEN_KEYS
    CURRENT_CATALOGUE = catalogue
    CURRENT_ALIASES = dict(geo_document.get('aliases') or {})
    CURRENT_GEOGRAPHY = geo_document
    CURRENT_HIDDEN_KEYS = set(geo_document.get('hidden_keys') or [])
    AREA_LABELS = None
    CURRENT_AREATREE = dict(geo_document.get('nodes') or {})
    # Catalogue builds without schema-2 area_tree (older fixtures) fall back to
    # the raw nodes, remaining useful for compatibility checks.
    if not CURRENT_AREATREE:
        CURRENT_AREATREE = {entry['key']: entry for entry in (catalogue.get('area_tree') or [])}
    karten = json.loads(Path(karten_datei).read_text(encoding='utf-8'))
    innenkarten_anmelden(karten)
    aufloesen = ortskette_aufloeser(sprache, karten)
    GEBIETSNAMEN = catalogue.get('area_names') or {}
    gebietsnamen.cache_clear()
    # Description, steps, targets and rewards live in the catalogue's detail
    # container. The reader merges them, so the page needs only one source.
    records = katalog_eintraege(catalogue, detail_dateien, sprache, art)

    quests, ohne_ziel, ziele = [], 0, 0

    def geber_ort(ort):
        if ort is None:
            return None
        # gm: the game map the catalogue attributed the position to.
        karte = int(ort['gm'])
        lat, lon = round(float(ort['lat']), 5), round(float(ort['lon']), 5)
        return [karte, lat, lon] if karte in bekannt else None
    for record in records:
        targets = step_list(record['t'] if 't' in record else None)
        if not targets:
            # Quest without a recorded target: it belongs in the tree and in the
            # counters (as in the plugin), but gets no dot on the map.
            ohne_ziel += 1
        region, zone, untergebiet, pfad = '', '', '', []
        for part in step_list(record['p'] if 'p' in record else None):
            key, name = part['k'], part['n']
            pfad.append(key)
            if key.startswith('region:'):
                region = name
            elif key.startswith('zone:'):
                zone = name
            elif key.startswith('area:'):
                # Sub-region, e.g. "Fornost" within the North Downs. Not in
                # the path of every quest.
                untergebiet = name
        thema = next((key.split(':', 1)[1] for key in pfad
                      if key.startswith('theme:')), None)
        # All levels as readable names, duplicates merged. For the
        # epic story these are the section, book or "Before the Shadow"
        # and the book group – the children were missing entirely before.
        # `category:` is only a level when it means a real place
        # (Wildwood, Fornost …). Groupings like "Festival" or "Captain"
        # do not belong on a map; in the sections they are book
        # and book group and stay.
        # Two tree levels (region or section, then area or book) and one list
        # section below: the sub-area or the quest group, "" for the area itself.
        # abschnitt_art: 1 = sub-area, 0 = quest group (sub-areas are listed first).
        etiketten, arten = [], []
        for part in step_list(record['p'] if 'p' in record else None):
            schluessel = part['k']
            text = label(schluessel, part['n'], sprache)
            if text and not text.startswith('@'):
                # Category names carry game markup as well ("\\q", "[m]").
                text = re.sub(r'\[[a-z]{1,3}\]', '', clean(text, '', sprache)).strip()
            # The two tree levels stay even when an area has the region's name
            # (Mordor > Mordor); merging them pushed groups up into the tree.
            if text and (len(etiketten) < 2 or etiketten[-1] != text):
                etiketten.append(text)
                arten.append(1 if schluessel.startswith('area:') else 0)
        # The theme path (theme → class/race/guild → volume/story/book) stays
        # available with stable keys and their display names. The map path below
        # replaces `etiketten`/`f` for placement, so without this copy the class
        # and origin of a quest would be lost.
        themenpfad = []
        for part in step_list(record['p'] if 'p' in record else None):
            schluessel = str(part['k'])
            if not schluessel.startswith(('theme:', 'category:', 'volume:', 'story:', 'section:')):
                continue
            text = label(schluessel, part['n'], sprache)
            text = re.sub(r'\[[a-z]{1,3}\]', '', clean(text, '', sprache)).strip()
            if text and not text.startswith('@'):
                themenpfad.append([schluessel, text])
        # A deeper name often repeats what is above it ("Imlad Morgul: Cirith Ungol"
        # under Cirith Ungol): the area prefix goes, and a part that only repeats
        # the previous one is dropped.
        teile = []
        for teil in etiketten[2:]:
            for oben in etiketten[:2] + teile:
                if teil.lower().startswith(oben.lower() + ':'):
                    teil = teil[len(oben) + 1:].strip()
            if teil and not (teile and teil.lower() == teile[-1].lower()):
                teile.append(teil)
        abschnitt = ' › '.join(teile)
        abschnitt_art = arten[2] if len(arten) > 2 else 0
        etiketten = etiketten[:2]
        if not zone:
            for key in pfad:
                if key.startswith('section:'):
                    zone = key.split(':', 1)[1]
        positions = []
        for target in targets:
            karte = int(target['gm'])
            lat, lon = round(float(target['lat']), 5), round(float(target['lon']), 5)
            # The client's target condition metadata travels after the map
            # position. The first four values keep their long-standing shape
            # for the map app; the objective/condition index lets a later view
            # match a point to its objective without parsing text.
            oi = target.get('objective_index')
            ci = target.get('condition_index')
            tid = target.get('target_id')
            position = [karte, lat, lon, str(target['step']),
                        int(oi) if isinstance(oi, (int, str)) and str(oi).lstrip('-').isdigit() else None,
                        int(ci) if isinstance(ci, (int, str)) and str(ci).lstrip('-').isdigit() else None,
                        str(tid) if tid else None]
            if karte not in bekannt:
                verloren += 1
                continue
            positions.append(position)
            ziele += 1
        schritte = []
        for step in step_list(record['s'] if 's' in record else None):
            zeilen = [clean(line, TOKENS[sprache]['zaehler'], sprache)
                      for line in step_list(step['n'])]
            ziele_je_schritt = []
            for goal in step_list(step['g']):
                count = goal['c'] if 'c' in goal else None
                # Third value: the condition number ("k") a character's running
                # counter from LOTRO Companion is matched by; -1 when unknown.
                ziele_je_schritt.append([clean(goal['t'], '', sprache),
                                         int(count) if count else 0,
                                         int(goal['k']) if 'k' in goal else -1])
            schritte.append([str(step['i']), zeilen, ziele_je_schritt])
        quests.append({
            'i': record['id'],
            'n': clean(record['name'], TOKENS[sprache]['zaehler'], sprache,
                       keep_numbered_title=art == 'aufgaben'),
            # Requirements: v all completed, vo one of them completed, vl minimum
            # level, vb something else we cannot check (class, race, faction …).
            **({'v': [str(x) for x in step_list(field(record, 'v'))]} if field(record, 'v') else {}),
            **({'vo': [str(x) for x in step_list(field(record, 'vo'))]} if field(record, 'vo') else {}),
            **({'vl': int(field(record, 'vl'))} if field(record, 'vl') else {}),
            **({'vb': 1} if field(record, 'vb') else {}),
            # ls: the level follows the character; l is only a floor.
            **({'ls': 1} if field(record, 'ls') else {}),
            # gt: where the quest giver stands [map, lat, lon], shown by default
            # instead of the objectives (no spoilers until asked).
            **({'gt': geber_ort(field(record, 'gt'))} if geber_ort(field(record, 'gt')) else {}),
            # Facts from the game: next / previous quests, repeatable, daily, time
            # limit, group, instance, LOTRO points (see the catalogue generator).
            **{key: (str(field(record, key)) if key == 'nq' else
                     [str(x) for x in step_list(field(record, key))] if key == 'pq' else
                     int(field(record, key)))
               for key in ('nq', 'pq', 'rp', 'dy', 'tl', 'gr', 'ix', 'lp') if field(record, key)},
            # technical: a list-only entry, no playable task. Boolean on purpose:
            # one_time() checks `is True`, relevant() checks `=== true`.
            **({'technical': True} if field(record, 'technical') is True else {}),
            **({'a': abschnitt, 'ak': abschnitt_art} if abschnitt else {}),
            # g: quest giver (first bestowing NPC), where the game names one.
            **({'g': str(field(record, 'g'))} if field(record, 'g') else {}),
            **({'gi': geber_ids[record['id'].upper()]} if record['id'].upper() in geber_ids else {}),
            'l': str(record['l']) if 'l' in record and record['l'] else '',
            'r': region,
            'z': zone,
            'u': untergebiet,
            'f': etiketten,
            # Stable thematic classification from the client path. Keep it
            # separate from the geographic path used by the map and deeds.
            **({'th': thema} if thema else {}),
            # Theme path as [key, label] pairs: theme, then class/race/guild or
            # volume/story, then the book. The finder reads the class and origin
            # values from here; `f` carries the map path.
            **({'tp': themenpfad} if thema and themenpfad else {}),
            # Internal: the catalogue files this under a section of its own (epic
            # story, instances, festivals, crafting, missions), not under a place.
            **({'_sek': 1} if any(key.startswith('section:') and key != 'section:other' for key in pfad) else {}),
            't': positions,
            # rw: rewards from the game's own reward table. Item entries are
            # [kind, name, quality, level, count, bound]; kind i = fixed,
            # c = one of several, t = title, v = virtue, tr = trait, e = emote.
            **({'rw': belohnungen(field(record, 'rw'), record['id'], sprache)}
               if field(record, 'rw') else {}),
            # Separate from exact objectives: actual base-world enemy placements.
            **({'h': [[int(p['gm']), float(p['lat']), float(p['lon']), str(p['step'])]
                      for p in step_list(field(record, 'h')) if int(p['gm']) in bekannt]}
               if field(record, 'h') else {}),
            # hz: where the quests of a deed happen, for deeds that only say
            # "complete quest X" and name no spot of their own.
            **({'hz': [[int(p['gm']), float(p['lat']), float(p['lon']), str(p['step'])]
                       for p in step_list(field(record, 'hz')) if int(p['gm']) in bekannt]}
               if field(record, 'hz') else {}),
            'd': clean(record['d'] if 'd' in record else '',
                       TOKENS[sprache]['zaehler'], sprache),
            's': schritte,
            # x: session play, e: quests that rule this one out. Passed through as
            # they stand in the catalogue; the page applies the same rule as the
            # plugin, using the progress the visitor loads.
            **({'x': 1} if field(record, 'x', 0) == 1 else {}),
            # mp: monster play. Creep-side content a normal character never has
            # in its journal; visible, but never counted as attainable.
            **({'mp': 1} if field(record, 'mp', 0) == 1 else {}),
            **({'shareable': True} if field(record, 'shareable') else {}),
            **({'raid': True} if field(record, 'raid') else {}),
            # Further quest flags from the client (2026-12-15 catalogue).
            **({'contains_instance_quest': True}
               if field(record, 'contains_instance_quest') else {}),
            **({'can_bestow_inside_instance': True}
               if field(record, 'can_bestow_inside_instance') else {}),
            **({'show_raid_in_journal': True}
               if field(record, 'show_raid_in_journal') else {}),
            **({'auto_share': True} if field(record, 'auto_share') else {}),
            **({'pay_to_repeat_cost': int(field(record, 'pay_to_repeat_cost'))}
               if field(record, 'pay_to_repeat_cost') else {}),
            # e: quests that rule this one out. The catalogue already carries
            # mutually exclusive pairs; the client's own "must not be completed"
            # requirements add the one-sided cases (an alternative version of the
            # same step becomes impossible once the other was played).
            **({'e': sorted({str(mate) for mate in step_list(field(record, 'ex'))} |
                            set(ausgeschlossen.get(str(record['id']).upper(), [])))}
               if (field(record, 'ex') or str(record['id']).upper() in ausgeschlossen) else {}),
            # ie: the chapter this instance row belongs to, from the client's own
            # "contains instance" flag plus the shared title. Shown under the
            # chapter instead of as a row of its own; the chapter keeps its state.
            **({'ie': instanz_kapitel[str(record['id']).upper()]}
               if str(record['id']).upper() in instanz_kapitel else {}),
            **({'replaced_by': str(record['replaced_by'])}
               if art == 'taten' and 'replaced_by' in record else {}),
            **strukturfelder(record, sprache, art, aufloesen),
        })

    if art == 'aufgaben':
        _ergaenze_katalogdaten(quests, katalog, sprache)

    print('%d quests, %d of them without a recorded target (no dot)' %
          (len(quests), ohne_ziel))
    print('%d single objectives, %d maps in the index; %d on a map missing from it'
          % (ziele, len(karten), verloren))
    return quests, karten


def _lokalisiert(wert, sprache):
    if isinstance(wert, dict):
        return str(wert.get(sprache) or wert.get('en') or wert.get('de') or '')
    return str(wert or '')


def _task_objektive(roh, sprache):
    """Localized objective descriptions from the task's objectives block."""
    texte = []

    def sammeln(knoten):
        if isinstance(knoten, dict):
            for schluessel, wert in knoten.items():
                if schluessel == 'Quest_ObjectiveDescription' and isinstance(wert, dict):
                    text = (wert.get('texts') or {}).get(sprache) or wert.get('value') or ''
                    text = clean(str(text), '', sprache)
                    if text and text not in texte:
                        texte.append(text)
                else:
                    sammeln(wert)
        elif isinstance(knoten, list):
            for wert in knoten:
                sammeln(wert)

    sammeln(roh or [])
    return texte


def _ergaenze_katalogdaten(quests, katalog, sprache):
    """Attach mission and task facts from the neutral catalogue.

    These are views on records the quest catalogue already owns; no new entity
    or list is created. Hidden mission records stay out, and task records only
    reach quests that have a published page.
    """
    by_id = {quest['i']: quest for quest in quests}
    missions = json.loads((Path(katalog) / 'missions.json').read_text(encoding='utf-8')) \
        if (Path(katalog) / 'missions.json').is_file() else {}
    for mission in (missions.get('missions') or {}).values():
        if mission.get('hidden'):
            continue
        quest = by_id.get(str(mission.get('quest') or ''))
        if not quest:
            continue
        facts = {'id': mission.get('id')}
        description = _lokalisiert(mission.get('description'), sprache)
        if description:
            facts['description'] = clean(description, '', sprache)
        for key in ('levels', 'group_sizes', 'difficulty_tiers'):
            if mission.get(key):
                facts[key] = list(mission[key])
        if mission.get('max_players') is not None:
            facts['max_players'] = mission['max_players']
        if mission.get('delving_eligible') is True:
            facts['delving_eligible'] = True
        if mission.get('repeatable') is True:
            facts['repeatable'] = True
        if mission.get('daily_reset') is True:
            facts['daily_reset'] = True
        if mission.get('requires'):
            facts['requires'] = dict(mission['requires'])
        loot = []
        for row in mission.get('loot') or []:
            item = str(row.get('item') or '')
            name = _lokalisiert(row.get('name'), sprache)
            if not item or not name:
                continue
            entry = {'item': item, 'name': clean(name, '', sprache)}
            if row.get('probability') is not None:
                entry['probability'] = row['probability']
            loot.append(entry)
        if loot:
            facts['loot'] = loot
        quest['mission'] = facts

    tasks = json.loads((Path(katalog) / 'tasks.json').read_text(encoding='utf-8')) \
        if (Path(katalog) / 'tasks.json').is_file() else {}
    task_rows = tasks.get('tasks') or []
    if isinstance(task_rows, dict):
        task_rows = task_rows.values()
    for task in task_rows:
        quest = by_id.get(str(task.get('id') or ''))
        if not quest:
            continue
        facts = {}
        hand_in = []
        for row in task.get('hand_in') or []:
            ident = str(row.get('id') or '')
            name = _lokalisiert(row.get('name'), sprache)
            if not ident:
                continue
            entry = {'id': ident, 'count': row.get('count') or 0,
                     'name': clean(name, '', sprache) if name else ident}
            hand_in.append(entry)
        if hand_in:
            facts['hand_in'] = hand_in
        faction = task.get('faction')
        if isinstance(faction, dict) and faction.get('id') is not None:
            ruf = {'id': '%08X' % int(faction['id'])}
            if faction.get('tier') is not None:
                ruf['tier'] = faction['tier']
            name = _lokalisiert(faction.get('name'), sprache)
            if name:
                ruf['name'] = clean(name, '', sprache)
            facts['faction'] = ruf
        if task.get('max_times') is not None:
            facts['max_times'] = task['max_times']
        if task.get('level') is not None:
            facts['level'] = task['level']
        objectives = _task_objektive(task.get('objectives'), sprache)
        if objectives:
            facts['objectives'] = objectives
        if facts:
            quest['task'] = facts


def innenkarten_anmelden(karten):
    """Interior maps (inns, jails, caves) from karten.json, so the tree can hang them.

    They are not in the parchment tree, so GameMaps does not know them; the page
    needs them in the same shape. Their parent is set later, from the area of the
    quests that play there (kartenpfade)."""
    spiel = spielkarten()
    for karte in karten:
        if karte['idx'] in spiel.maps:
            continue
        spiel.maps[karte['idx']] = {
            'id': karte['idx'], 'image': int(karte.get('bild_id') or 0), 'factor': 1.0,
            'west': karte['west'], 'south': karte['south'],
            'east': karte['east'], 'north': karte['north'],
            'name': karte.get('name', ''), 'region': 0, 'parent': None,
            'bounds': True, 'overview': False, 'interior': True}


def fortschritt_lesen(pfad):
    """Completed quests from Progress.lua.

    Just a list of IDs, deliberately without evaluation: the file is a
    Lua dump, and a pattern for it is more reliable than an interpreter.
    A foreign character file is not detected – the character name is
    only shown for display next to it.
    """
    if pfad is None or not Path(pfad).is_file():
        return None
    text = Path(pfad).read_text(encoding='utf-8', errors='replace')
    kopf = re.search(r'\["character"\]\s*=\s*"([^"]*)"', text)
    datum = re.search(r'\["date"\]\s*=\s*"([^"]*)"', text)
    block = re.search(r'\["completed"\]\s*=\s*\{(.*?)\n\s*\}', text, re.S)
    ids = re.findall(r'\["([0-9A-F]{8})"\]\s*=\s*true', block.group(1) if block else '')
    return {'character': kopf.group(1) if kopf else '',
            'date': datum.group(1) if datum else '',
            'ids': sorted(set(ids))}


def rahmen_pruefen(karten, positionen):
    """Find maps whose objectives do not lie on the drawing.

    Uses Pillow when available. Without Pillow everything stays as before.
    """
    try:
        from PIL import Image
    except ImportError:
        return []
    unklar = []
    for karte in karten:
        punkte = positionen.get(karte['idx'], [])
        bild = HIER / 'Karten' / karte['bild']
        if len(punkte) < 10 or not bild.is_file():
            continue
        with Image.open(bild) as offen:
            grau = offen.convert('L')
            flaeche = grau.point(lambda wert: 255 if wert > 12 else 0).getbbox()
            breite, hoehe = grau.size
        if not flaeche:
            continue
        x0, y0, x1, y1 = flaeche
        spanne = karte['east'] - karte['west']
        hoehe_spanne = karte['north'] - karte['south']
        if spanne <= 0 or hoehe_spanne <= 0:
            continue
        drin = 0
        for lat, lon in punkte:
            px = (lon - karte['west']) / spanne * breite
            py = (karte['north'] - lat) / hoehe_spanne * hoehe
            if x0 - 8 <= px <= x1 + 8 and y0 - 8 <= py <= y1 + 8:
                drin += 1
        anteil = drin / len(punkte)
        if anteil < 0.75:
            karte['rahmen'] = 'unklar'
            unklar.append((karte['name'], anteil))
    return unklar


def regionen_je_karte(quests):
    """Parent region per map: the most frequent one among quests with their
    first target there."""
    zaehler = {}
    for quest in quests:
        if not quest['t']:
            continue
        index = quest['t'][0][0]
        if quest['r']:
            zaehler.setdefault(index, {})
            zaehler[index][quest['r']] = zaehler[index].get(quest['r'], 0) + 1
    return {index: max(werte, key=werte.get) for index, werte in zaehler.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--sprache', choices=('de', 'en', 'fr'), default='de',
                        help='catalogue language; writes web/daten-<language>.js')
    parser.add_argument('--art', choices=('aufgaben', 'taten'), default='aufgaben',
                        help='quests (web/daten-<language>.js) or deeds (web/daten-taten-<language>.js)')
    parser.add_argument('--katalog', type=Path, default=None,
                        help='catalogue directory (catalogue.json); default: ~/.cache/llb-catalogue')
    parser.add_argument('--karten', type=Path, default=STANDARD_KARTEN)
    parser.add_argument('--fortschritt', type=Path, default=STANDARD_FORTSCHRITT,
                        help='character Progress.lua; if missing, nothing is coloured')
    options = parser.parse_args()
    if options.katalog is None:
        options.katalog = Path.home() / '.cache/llb-catalogue'
    if options.katalog.is_file():
        print('The catalogue is a directory now (catalogue.json + details), not a Lua file: %s'
              % options.katalog, file=sys.stderr)
        print('Build it with: cd ../lotro-dat-exporter && python3 -m llb.catalogue --help', file=sys.stderr)
        return 2

    for name, path in (('catalogue.json', options.katalog / 'catalogue.json'), ('karten.json', options.karten)):
        if not path.is_file():
            print('MISSING: %s -> %s' % (name, path), file=sys.stderr)
            if name == 'karten.json':
                print('Run hole_karten.py first.', file=sys.stderr)
            return 2

    ergebnis = baue(options.katalog, options.karten, ortsgruppen(options.karten),
                    options.sprache, options.art)
    if isinstance(ergebnis, int):
        return ergebnis
    quests, karten = ergebnis

    # Check frames against the real positions. The bounds come from the game
    # (maps.xml, for the Eriador overview fitted from its links). A map whose own
    # objectives mostly lie outside its bounds is not used for dots, and neither is
    # an overview whose links fit no straight line (Rhovanion, Gondor, Rohan …):
    # rather no dots than wrong ones.
    positionen = {}
    for quest in quests:
        for ziel in quest['t']:
            positionen.setdefault(ziel[0], []).append((ziel[1], ziel[2]))

    def anteil_drin(karte, punkte):
        breite = karte['east'] - karte['west']
        hoehe = karte['north'] - karte['south']
        if breite <= 0 or hoehe <= 0 or not punkte:
            return 0.0
        drin = 0
        for lat, lon in punkte:
            nx = (lon - karte['west']) / breite
            ny = (karte['north'] - lat) / hoehe
            if -0.02 <= nx <= 1.02 and -0.02 <= ny <= 1.02:
                drin += 1
        return drin / len(punkte)

    ohne_rahmen = []
    for karte in karten:
        punkte = positionen.get(karte['idx'], [])
        if not karte.get('bounds', True):
            karte['rahmen'] = 'unklar'
            ohne_rahmen.append((karte['name'], 'overview without fitting bounds'))
        elif punkte and anteil_drin(karte, punkte) < 0.9:
            karte['rahmen'] = 'unklar'
            ohne_rahmen.append((karte['name'], '%.0f %% of its objectives in the bounds'
                                % (100 * anteil_drin(karte, punkte))))
        else:
            karte['rahmen'] = 'spiel'
    if ohne_rahmen:
        print('Maps without dots:')
        for name, grund in ohne_rahmen:
            print('  %-32s %s' % (name, grund))

    # Visual check of the frame: many maps have a coloured border, so
    # "objective inside the frame" does not yet mean it lies on the drawing.
    # For each map the painted area is located; if the objectives are mostly
    # beside it, the frame is unusable. Then no dots rather than wrong ones.
    unklar = rahmen_pruefen(karten, positionen)
    if unklar:
        print('Frames unusable (no dots):')
        for name, anteil in unklar:
            print('  %-32s %3.0f%% of the objectives on the drawing' %
                  (name, anteil * 100))

    regionen = regionen_je_karte(quests)
    for karte in karten:
        # mr: the game region number (parchment map), so the page shows an
        # objective on every map of the same region whose bounds hold it.
        karte['mr'] = karte.get('region')
        karte['name'] = kartenname(karte['idx'], options.sprache)
        karte['region'] = regionen.get(karte['idx'], '')
        if spielkarten().maps[karte['idx']]['name'] in OHNE_UNTERPUNKTE_NAMEN:
            karte['eigen'] = 1

    kartenpfade(quests, karten, options.sprache, options.art)

    # Exact duplicate deeds point at their replacement. The list keeps only the
    # current entry; the old ids stay in the map for progress and redirects.
    replaced = {}
    if options.art == 'taten':
        replaced = {q['i']: q['replaced_by'] for q in quests if 'replaced_by' in q}
        if replaced:
            quests = [q for q in quests if 'replaced_by' not in q]
            print('duplicates: %d old deed ids hidden, %d current deeds' % (len(replaced), len(quests)))

    fortschritt = fortschritt_lesen(options.fortschritt)
    if fortschritt is None:
        print('no progress found (%s) – numbers and colours omitted' %
              options.fortschritt)
        fortschritt = {'character': '', 'date': '', 'ids': []}
    else:
        print('Progress: %s, %s, %d completed quests' %
              (fortschritt['character'] or '?', fortschritt['date'] or '?',
               len(fortschritt['ids'])))
    if replaced and fortschritt.get('ids'):
        fortschritt['ids'] = sorted({replaced.get(i, i) for i in fortschritt['ids']})

    (HIER / 'daten').mkdir(parents=True, exist_ok=True)
    (HIER / 'web').mkdir(parents=True, exist_ok=True)

    als_json = json.dumps({'karten': karten, 'quests': quests, 'replaced_by': replaced},
                          ensure_ascii=False, separators=(',', ':'))
    vorsilbe = 'taten-' if options.art == 'taten' else ''
    (HIER / ('daten/%s%s.json' % ('taten-' if options.art == 'taten' else 'quests-', options.sprache))).write_text(
        als_json, encoding='utf-8')

    # Stamp over the map images: otherwise the browser keeps them under the
    # same file name and shows the old ones after a rebuild.
    bildordner = 'Karten' if options.sprache == 'de' else 'Karten_' + options.sprache
    stempel = hashlib.sha256()
    for datei in sorted((HIER / bildordner).glob('*.png')):
        stempel.update(datei.name.encode())
        stempel.update(str(datei.stat().st_size).encode())
        stempel.update(str(int(datei.stat().st_mtime)).encode())
    for datei in sorted((HIER / 'webp' / options.sprache).glob('*.webp')):
        stempel.update(datei.name.encode())
        stempel.update(str(datei.stat().st_size).encode())
        stempel.update(str(int(datei.stat().st_mtime)).encode())
    # Also the project's own files: otherwise a changed app.js stays cached.
    for name in ('app.js', 'style.css', 'texte.js', 'sprache.js',
                 'gebiete-%s.js' % options.sprache):
        datei = HIER / 'web' / name
        if datei.is_file():
            stempel.update(name.encode())
            stempel.update(datei.read_bytes())
    stand = stempel.hexdigest()[:10]

    # Separate file for the stamp: sprache.js loads it first and appends it to
    # data, progress and app.js. Otherwise the browser would keep the old
    # daten-<sprache>.js and show old numbers after a rebuild.
    (HIER / 'web/stand.js').write_text(
        '/* Generated by build_daten.py. */\nwindow.MQL_STAND = %s;\n' %
        json.dumps(stand), encoding='utf-8')

    js = ('/* Generated by build_daten.py. Do not edit by hand. */\n'
          'window.MQL_STAND = %s;\n'
          'window.MQL_KARTEN = %s;\n'
          'window.MQL_REPLACED = %s;\n'
          'window.MQL_QUESTS = %s;\n' %
          (json.dumps(stand, ensure_ascii=False),
           json.dumps(karten, ensure_ascii=False, separators=(',', ':')),
           json.dumps(replaced, ensure_ascii=False, separators=(',', ':')),
           json.dumps(quests, ensure_ascii=False, separators=(',', ':'))))
    datendatei = HIER / ('web/daten-%s%s.js' % (vorsilbe, options.sprache))
    datendatei.write_text(js, encoding='utf-8')
    # A tiny map for catalogue pages, which do not load the whole deed data.
    # Only the deed build owns this file; a later quest build must not empty it.
    if options.art == 'taten':
        (HIER / 'web' / ('ersetzt-%s.js' % options.sprache)).write_text(
            '/* Generated by build_daten.py. */\nwindow.MQL_REPLACED = %s;\n' %
            json.dumps(replaced, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')

    fs = ('/* Generated by build_daten.py. */\n'
          'window.MQL_FORTSCHRITT = %s;\n' %
          json.dumps(fortschritt, ensure_ascii=False, separators=(',', ':')))
    (HIER / 'web/fortschritt.js').write_text(fs, encoding='utf-8')

    groesse = datendatei.stat().st_size / (1024 * 1024)
    print('written: %s (%.1f MB), web/fortschritt.js' %
          (datendatei.relative_to(HIER), groesse))
    return 0


if __name__ == '__main__':
    sys.exit(main())
