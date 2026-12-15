#!/usr/bin/env python3
"""Titles and virtues with stable IDs for the catalogue pages.

Titles come from two sources that are joined by ID:

* the reward index (`web/belohnungen-<sprache>.js`) names the titles that a
  quest or a deed awards, and the reward export supplies their IDs;
* the neutral title export (`lotro-data/titles.json`) supplies every title with
  its German, English and French name and its client category.

The reward export still carries the client's template for 1 988 titles
(`${RANK}${NAME}${SURNAME}, …`), because the game fills rank, name and gender at
runtime. The template is rendered the same way the reward index did.

A title that is only in the client (crafting, event, kinship, hobby …) has no
quest or deed as its source today. It still gets a page: the name in three
languages and the kind are proven, and the missing source section simply stays
away. Titles whose displayed name needs the character's surname (pedigree
titles such as "Vater / Mutter von …"), internal admin titles and test
placeholders are left out.

Two titles may share one displayed name (several kinship ranks, both sides of a
PvMP title). They become one page, because a player looks the title up by its
name; the sources and kinds of all of them are kept.

    python3 build_titel.py            # writes daten/titel.json, daten/tugenden.json

The newest dated `rewards-<JJJJ-MM-TT>` export under lotro-data is the reward
source, so a new run needs no code edit; `LLB_REWARDS` names a different file.
"""
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from html import unescape
from pathlib import Path

import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parent / 'tools'))
from itemnamen import sauberer_name  # noqa: E402
from titelarten import kind_key  # noqa: E402

HIER = Path(__file__).resolve().parent
WEB = HIER / 'web'
DATEN = HIER / 'daten'
SPRACHEN = ('de', 'en', 'fr')
DATEN_ORDNER = Path('/Users/adrian/Developer/Lotro/lotro-data')
REWARDS_MUSTER = re.compile(r'rewards-\d{4}-\d{2}-\d{2}')


def neueste_rewards(ordner=DATEN_ORDNER):
    """Newest dated reward export.

    `rewards-stats-*` is a diagnostic export with extra stat fields; it sorts
    after the dated folders and is never the catalogue's reward source.
    """
    kandidaten = sorted(p for p in Path(ordner).glob('rewards-*')
                        if REWARDS_MUSTER.fullmatch(p.name))
    return (kandidaten[-1] / 'rewards.json') if kandidaten else Path('/nonexistent')


EXPORT = Path(os.environ.get('LLB_REWARDS') or neueste_rewards())
# The neutral catalogue of the published build. Older runs kept the client
# export in lotro-data; that fallback stays for a checkout without a catalogue.
KATALOG = Path(os.environ.get('LLB_CATALOGUE', Path.home() / '.cache' / 'llb-catalogue'))
DATEN_QUELLE = (KATALOG if (KATALOG / 'titles.json').is_file()
                else Path('/Users/adrian/Developer/Lotro/lotro-data'))
# The pages that already exist. Their IDs stay, so old addresses and search
# entries keep working; new titles join them or bring their own ID.
ID_LISTE = HIER / 'referenz' / 'titel-ids.json'

TAG = re.compile(r'\[[A-Za-z]{1,4}\]')
# Test entries of the client, not titles a player can wear.
AUSGESCHLOSSEN = {'TBD', 'JUBILÄUMS-TITEL', '--'}


def tugendname(text):
    # The client wraps long labels with an encoded line break.
    text = re.sub(r'(?<=\w)-[ \t]*\r?\n[ \t]*(?=\w)', '', unescape(text))
    return ' '.join(text.split())


def js_datei(pfad, variable):
    text = Path(pfad).read_text(encoding='utf-8')
    treffer = re.search(r'window\.' + re.escape(variable) + r'\s*=\s*', text)
    if not treffer:
        raise SystemExit('MISSING %s in %s' % (variable, pfad))
    return json.JSONDecoder().raw_decode(text[treffer.end():])[0]


def aus_vorlage(text):
    """Render the client's title into the form the reward index shows.

    Two shapes arrive from the export: a template
    (`${RANK}${NAME}${SURNAME}, ${NAME:der[m]|die[f]} Verlockende`) and, when no
    gendered choice was involved, the same text with the placeholders already
    spelled out (`RANK NAME SURNAME the Alluring`). Both are reduced to what the
    player sees: the epithet, with both gendered forms kept.
    """
    text = text or ''
    text = re.sub(r'^\$\{RANK\}.*?,\s*', '', text)       # template with rank
    text = re.sub(r'^RANK NAME SURNAME[,;]?\s*', '', text)  # already spelled out
    text = re.sub(r'\$\{NAME:([^}|]+)\|([^}]+)\}', lambda m: '%s / %s' % (m.group(1), m.group(2)), text)
    text = re.sub(r'\$\{NAME:([^}]+)\}', lambda m: m.group(1), text)
    text = re.sub(r'\$\{[^}]*\}', '', text)
    return TAG.sub('', text).strip()


def titelname(text, sprache):
    """A displayed title without export markup or client leftovers.

    The client labels carry the same `\\q` quote marker as item names, plus a few
    broken brackets, a leading dash and repeated gender halves. Quotes follow the
    language's typography; nothing is reworded.
    """
    name = sauberer_name(text, sprache)
    name = re.sub(r'\](?=\s|$| /)', '', name)
    name = name.lstrip('-\u2013\u2014 ').strip()
    halb = [teil.strip() for teil in name.split(' / ')]
    if len(halb) == 2 and halb[0] and halb[0] == halb[1]:
        name = halb[0]
    elif len(halb) == 2 and halb[0] and halb[1].startswith(halb[0] + ' '):
        # "thane / thane d'Hytbold": the label repeats the surname part once.
        name = halb[1]
    return re.sub(r'\s{2,}', ' ', name).strip()


QUOTES = {'de': ('\u201e', '\u201c'),
          'en': ('\u201c', '\u201d'),
          'fr': ('\u00ab\u00a0', '\u00a0\u00bb')}


def vorlage_text(text, sprache):
    """The client's title template, cleaned of its quote markup only.

    Placeholders such as ``${RANK}``, ``${NAME}`` and ``${SURNAME}`` carry the
    game's own syntax, so nothing is removed from them. Only the export's
    ``\\q`` quote marker becomes the language's typographic quotes, as it does
    for item names.
    """
    text = str(text or '').replace('\u00a0', ' ')
    if not text:
        return ''
    offen, zu = QUOTES.get(sprache, QUOTES['de'])
    aus, naechste_offen, i = [], True, 0
    while i < len(text):
        if text[i] == '\\' and i + 1 < len(text) and text[i + 1].isalpha():
            folge = text[i + 1]
            if folge == 'n':
                aus.append(' ')
                i += 2
                continue
            aus.append(offen if naechste_offen else zu)
            naechste_offen = not naechste_offen
            i += 2 if folge == 'q' else 1
            continue
        aus.append(text[i])
        i += 1
    return re.sub(r'\s{2,}', ' ', ''.join(aus)).strip()


def norm(name):
    """Matching key: case, quotes and spaces must not hide the same title."""
    text = unicodedata.normalize('NFKC', str(name or '')).casefold()
    text = re.sub(r'[\u201e\u201c\u201d\u00ab\u00bb"\'\u2018\u2019\u201a`]', '', text)
    return re.sub(r'\s+', ' ', text).strip()


def hex_id(value):
    text = str(value or '').strip()
    if not text:
        return ''
    return text.upper() if re.fullmatch(r'[0-9A-Fa-f]{8}', text) else '%08X' % int(text)


def client_titles():
    """Every title of the client: ID -> names per language and kind key.

    The names come from the neutral client export (`titles.json`); only the
    category is English by design.
    """
    quelle = DATEN_QUELLE / 'titles.json'
    if not quelle.is_file():
        print('WARNUNG: %s fehlt – Titel nur aus dem Belohnungsexport' % quelle)
        return {}
    titel = {}
    for row in json.loads(quelle.read_text(encoding='utf-8'))['titles'].values():
        ident = hex_id(row.get('id'))
        if not ident:
            continue
        namen = {}
        for sprache in SPRACHEN:
            name = titelname((row.get('name') or {}).get(sprache) or '', sprache)
            if name:
                namen[sprache] = name
        if not namen:
            continue
        # A title the client ships untranslated carries one language only; the
        # page still needs three names. Use the existing text, cleaned for the
        # target language, instead of leaving the page out.
        roh = next(((row.get('name') or {}).get(sprache)
                    for sprache in SPRACHEN if (row.get('name') or {}).get(sprache)), '')
        for sprache in SPRACHEN:
            if not namen.get(sprache):
                name = titelname(roh, sprache)
                if name:
                    namen[sprache] = name
        eintrag = {'n': namen, 'k': kind_key(row.get('category') or '')}
        placement = row.get('placement')
        if placement in ('before', 'after'):
            eintrag['pl'] = placement
        vorlagen = row.get('template') or {}
        if isinstance(vorlagen, dict):
            sauber = {sprache: vorlage_text(vorlagen.get(sprache), sprache)
                      for sprache in SPRACHEN if vorlagen.get(sprache)}
            sauber = {sprache: wert for sprache, wert in sauber.items() if wert}
            if sauber:
                eintrag['tpl'] = sauber
        titel[ident] = eintrag
    return titel


def name_key(eintrag):
    """The displayed name of a title, used to merge equal names."""
    namen = eintrag.get('n') or {}
    return (namen.get('de') or namen.get('en') or namen.get('fr') or '').strip().lower()


def brauchbar(eintrag):
    name = (eintrag.get('n') or {}).get('de') or (eintrag.get('n') or {}).get('en') or ''
    name = name.strip()
    if not name or name.upper() in AUSGESCHLOSSEN or '${' in name:
        return False
    # Without a label the kind is either internal (Admin) or needs the
    # character's surname (Pedigree); neither belongs in the catalogue.
    return bool(eintrag.get('k'))


def quelle_anhaengen(eintrag, sprache, quellen):
    liste = eintrag['q'].setdefault(sprache, [])
    for quelle in quellen:
        wert = [quelle[0], quelle[1], quelle[2], quelle[3] or '', quelle[4] or '', quelle[5] or '']
        if wert not in liste:
            liste.append(wert)


def geschuetzte_ids():
    """IDs of pages that already exist; written after each build."""
    if not ID_LISTE.is_file():
        return set()
    try:
        daten = json.loads(ID_LISTE.read_text(encoding='utf-8'))
    except ValueError:
        return set()
    return {str(ident).upper() for ident in daten.get('ids') or []}


def baue_titel():
    """Every client title, with the award sources of the reward index.

    The build is derived from its sources only: the client's title export and
    label files, the reward export and the reward index. Equal displayed names
    become one page; the page ID follows the ID that the reward export already
    named, otherwise the smallest ID of the group.
    """
    client = client_titles()

    # Rendered reward names per ID and language, for the join with the index.
    rohdaten = json.loads(EXPORT.read_text(encoding='utf-8'))['titles'] if EXPORT.is_file() else {}
    gerendert = {}
    for ident, eintrag in rohdaten.items():
        ident = hex_id(ident)
        if not ident:
            continue
        for sprache in SPRACHEN:
            name = titelname(aus_vorlage((eintrag.get('n') or {}).get(sprache, '')), sprache)
            if name:
                gerendert.setdefault(ident, {}).setdefault(sprache, name)

    eintraege = {}
    for ident, eintrag in client.items():
        zeile = {'n': dict(eintrag['n']),
                 'q': {}, 'k': [eintrag['k']] if eintrag['k'] else []}
        if eintrag.get('pl'):
            zeile['_pl'] = {eintrag['pl']}
        if eintrag.get('tpl'):
            zeile['_tpl'] = {sprache: {wert} for sprache, wert in eintrag['tpl'].items()}
        eintraege[ident] = zeile

    # name -> IDs, in both spellings (client label and rendered reward name).
    namen = {}
    for ident in eintraege:
        for sprache, name in eintraege[ident]['n'].items():
            namen.setdefault((sprache, norm(name)), set()).add(ident)
        for sprache, name in (gerendert.get(ident) or {}).items():
            namen.setdefault((sprache, norm(name)), set()).add(ident)

    statistik = {'quellen': 0, 'ohne_treffer': 0}
    for sprache in SPRACHEN:
        for zeile in js_datei(WEB / ('belohnungen-%s.js' % sprache), 'MQL_BELOHNUNGEN')['t']:
            ident = zeile[0] if len(zeile) == 3 else ''
            name, quellen = zeile[-2], (zeile[-1] if isinstance(zeile[-1], list) else [])
            if ident in eintraege:
                kandidaten = [ident]
            else:
                kandidaten = sorted(namen.get((sprache, norm(name)), set()))
            if not kandidaten:
                statistik['ohne_treffer'] += 1
                continue
            statistik['quellen'] += 1
            for ziel in kandidaten:
                quelle_anhaengen(eintraege[ziel], sprache, quellen)
                if name and norm(name) != norm(eintraege[ziel]['n'].get(sprache) or ''):
                    alias = eintraege[ziel].setdefault('a', {}).setdefault(sprache, [])
                    if name not in alias:
                        alias.append(name)

    # Merge equal displayed names: one page per name a player can look up.
    # A page that already exists keeps its ID and is never merged away.
    geschuetzt = geschuetzte_ids()
    gruppen = {}
    for ident, eintrag in eintraege.items():
        if brauchbar(eintrag) or ident in geschuetzt:
            gruppen.setdefault(name_key(eintrag), []).append(ident)

    def zusammenfuehren(ziel, weitere):
        eintrag = eintraege[ziel]
        for sprache, liste in eintraege[weitere]['q'].items():
            quelle_anhaengen(eintrag, sprache, liste)
        for art in eintraege[weitere]['k']:
            if art not in eintrag.setdefault('k', []):
                eintrag['k'].append(art)
        for pl in eintraege[weitere].get('_pl') or ():
            eintrag.setdefault('_pl', set()).add(pl)
        for sprache, werte in (eintraege[weitere].get('_tpl') or {}).items():
            eintrag.setdefault('_tpl', {}).setdefault(sprache, set()).update(werte)
        for sprache, liste in (eintraege[weitere].get('a') or {}).items():
            alias = eintrag.setdefault('a', {}).setdefault(sprache, [])
            alias.extend(name for name in liste if name not in alias)

    gesamt = {}
    zusammengefuehrt = 0
    for ids in gruppen.values():
        ids.sort()
        bestehend = [k for k in ids if k in geschuetzt]
        if len(bestehend) > 1:
            # Two pages already share this name. Both keep their own sources;
            # only new titles join one of them.
            ziel = max(bestehend, key=lambda k: (len(eintraege[k]['q']), -int(k, 16)))
            for weitere in ids:
                if weitere in geschuetzt:
                    continue
                zusammenfuehren(ziel, weitere)
                zusammengefuehrt += 1
                del eintraege[weitere]
            for k in bestehend:
                gesamt[k] = eintraege[k]
            continue
        if bestehend:
            ziel = bestehend[0]
        else:
            im_export = [k for k in ids if gerendert.get(k)]
            ziel = im_export[0] if im_export else ids[0]
        for weitere in ids:
            if weitere != ziel:
                zusammenfuehren(ziel, weitere)
                zusammengefuehrt += 1
                del eintraege[weitere]
        gesamt[ziel] = eintraege[ziel]

    for eintrag in gesamt.values():
        platzierungen = eintrag.pop('_pl', set())
        if len(platzierungen) == 1:
            eintrag['pl'] = next(iter(platzierungen))
        vorlagen = eintrag.pop('_tpl', {})
        tpl = {sprache: next(iter(werte)) for sprache, werte in vorlagen.items()
               if len(werte) == 1}
        if tpl:
            eintrag['tpl'] = tpl
    verworfen = sum(1 for ident in eintraege if not brauchbar(eintraege[ident]))
    ID_LISTE.parent.mkdir(parents=True, exist_ok=True)
    ID_LISTE.write_text(json.dumps({'ids': sorted(gesamt)}, indent=0) + '\n', encoding='utf-8')
    print('Titel: %d Seiten (neu %d, zusammengeführt %d, verworfen %d, '
          'Quellenzeilen %d, ohne Treffer %d)'
          % (len(gesamt), len(gesamt) - min(len(gesamt), 2500), zusammengefuehrt,
             verworfen, statistik['quellen'], statistik['ohne_treffer']))
    return gesamt


def tugenden_quelle():
    """Virtues from the neutral catalogue (with trait details), or its fallback.

    The published 2026-12-15 build carries description, maximum rank, minimum
    level, icon and trait id on every virtue. Older catalogues and the reward
    export only carry names; the fields stay absent then.
    """
    quelle = DATEN_QUELLE / 'virtues.json'
    if quelle.is_file():
        daten = json.loads(quelle.read_text(encoding='utf-8'))
        rows = daten.get('virtues') or []
        if isinstance(rows, dict):
            rows = list(rows.values())
        ergebnis = {}
        for row in rows:
            ident = str(row.get('id') or '')
            if not ident:
                continue
            eintrag = {'id': ident, 'n': row.get('name') or {}}
            for schluessel, quell in (('d', 'description'), ('mr', 'max_rank'),
                                      ('ml', 'min_level'), ('ic', 'icon'),
                                      ('tid', 'trait_id')):
                if row.get(quell) is not None:
                    eintrag[schluessel] = row[quell]
            ergebnis[ident] = eintrag
        if ergebnis:
            return ergebnis
    rohdaten = json.loads(EXPORT.read_text(encoding='utf-8'))['virtues']
    return {ident: {'id': ident, 'n': eintrag.get('n') or {}}
            for ident, eintrag in rohdaten.items()}


def baue(art):
    """art: 't' titles, 'v' virtues. Returns id -> {n, q, …}."""
    if art == 't':
        return baue_titel()
    rohdaten = tugenden_quelle()
    ids = {}
    for ident, eintrag in rohdaten.items():
        for sprache in SPRACHEN:
            name = tugendname((eintrag.get('n') or {}).get(sprache, ''))
            if name:
                ids.setdefault(sprache, {}).setdefault(name, []).append(ident)

    gesammelt = {}
    statistik = {'gefunden': 0, 'mehrdeutig': 0, 'ohne_id': 0}
    for sprache in SPRACHEN:
        eintraege = js_datei(WEB / ('belohnungen-%s.js' % sprache), 'MQL_BELOHNUNGEN')[art]
        for zeile in eintraege:
            ident = zeile[0] if len(zeile) == 3 else ''
            name, quellen = zeile[-2:]
            name = tugendname(name)
            kandidaten = [ident] if ident in rohdaten else ids.get(sprache, {}).get(name, [])
            if not kandidaten:
                statistik['ohne_id'] += 1
                continue
            if len(kandidaten) > 1:
                statistik['mehrdeutig'] += 1
                continue
            statistik['gefunden'] += 1
            eintrag = gesammelt.setdefault(kandidaten[0], {'n': {}, 'q': {}})
            eintrag['n'][sprache] = name
            # Sources are localized too: keep one list per language.
            liste = eintrag['q'].setdefault(sprache, [])
            for quelle in quellen:
                wert = [quelle[0], quelle[1], quelle[2], quelle[3] or '', quelle[4] or '', quelle[5] or '']
                if wert not in liste:
                    liste.append(wert)
    # Every catalogue virtue gets its page, even if no award row names it.
    for ident, roh in rohdaten.items():
        if ident not in gesammelt and (roh.get('n') or roh.get('d')):
            gesammelt.setdefault(ident, {'n': {}, 'q': {}})
    for ident, eintrag in gesammelt.items():
        roh = rohdaten.get(ident) or {}
        # A virtue can have a client name even if no quest in that
        # language supplies the link to it.
        for sprache, name in (roh.get('n') or {}).items():
            if sprache in SPRACHEN and name:
                eintrag['n'][sprache] = tugendname(name)
        beschreibung = roh.get('d')
        if isinstance(beschreibung, dict):
            texte = {sprache: tugendname(wert)
                     for sprache, wert in beschreibung.items()
                     if sprache in SPRACHEN and wert}
            if texte:
                eintrag['d'] = texte
        for kurz, lang in (('mr', 'max_rank'), ('ml', 'min_level')):
            if roh.get(kurz) is not None:
                eintrag[kurz] = roh[kurz]
        if roh.get('ic') is not None:
            eintrag['ic'] = roh['ic']
        if roh.get('tid') is not None:
            eintrag['tid'] = roh['tid']
    return gesammelt, statistik


def main():
    titel = baue('t')
    (DATEN / 'titel.json').write_text(json.dumps({'schema': 1, 'eintraege': titel},
                                                ensure_ascii=False, separators=(',', ':')),
                                      encoding='utf-8')
    tugenden, statistik = baue('v')
    (DATEN / 'tugenden.json').write_text(json.dumps({'schema': 1, 'eintraege': tugenden},
                                                   ensure_ascii=False, separators=(',', ':')),
                                         encoding='utf-8')
    print('tugenden.json: %d Einträge (neu %d, mehrdeutig %d, ohne ID %d)'
          % (len(tugenden), statistik['gefunden'], statistik['mehrdeutig'], statistik['ohne_id']))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
