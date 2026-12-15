"""Join localized enemy names, enemy groups and boss chests to encounters.

The client has no boss flag. What it does have is a chest marker placed on the
boss's position; 86 of those even carry the boss name ("Dolguzigir's Chest").
Bosses are therefore only named where a chest proves the position, never by
guessing from a name or a species.
"""
from __future__ import annotations

import json
import math
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

if __package__:
    from .build_instanz_beute import block_referenzen
else:
    from build_instanz_beute import block_referenzen

DATEN = Path('/Users/adrian/Developer/Lotro/lotro-data')
KATALOG = Path(os.environ.get('LLB_CATALOGUE', Path.home() / '.cache' / 'llb-catalogue'))
LAND = DATEN / 'landblock-rooms.json'
MARKER = DATEN / 'map-markers.json'
QUESTS = DATEN / 'full-dat-en-de-fr-2026-11-03/raw.jsonl'
# A chest and the enemy that drops it share one position in the map data.
BOSS_DISTANZ = 0.05
SPRACHEN = ('de', 'en', 'fr')


def kampfziele(value):
    if isinstance(value, list):
        for child in value:
            yield from kampfziele(child)
    elif isinstance(value, dict):
        if value.get('QuestEvent_ID') == 22 and not value.get('QuestEvent_RoleConstraint'):
            did = value.get('QuestEvent_MonsterDID')
            if isinstance(did, int) and did:
                yield str(did & 0xffffffff)
        for child in value.values():
            yield from kampfziele(child)


def eindeutige_dungeons(bloecke, landblocks):
    je_instanz = {ident: {landblocks[block] for block in blocks if block in landblocks}
                  for ident, blocks in bloecke.items()}
    besitzer = defaultdict(set)
    for ident, dungeons in je_instanz.items():
        for dungeon in dungeons:
            besitzer[dungeon].add(ident)
    return {dungeon: ident for dungeon, owners in besitzer.items()
            if len(owners) == 1 for ident in owners if je_instanz[ident] == {dungeon}}


def marker_daten(instanzen, roh: Path):
    """Enemy and chest markers per instance, joined over unique dungeon blocks."""
    feinde = defaultdict(list)
    kisten = defaultdict(list)
    if not (roh.is_file() and LAND.is_file() and MARKER.is_file()):
        return feinde, kisten
    rooms = json.loads(LAND.read_text(encoding='utf-8'))['regions']
    landblocks = {}
    for region, bloecke_ in rooms.items():
        for kennung, eintrag in bloecke_.items():
            if eintrag.get('dungeon'):
                x, y = (int(teil) for teil in kennung.split(','))
                landblocks[(region, x, y)] = str(eintrag['dungeon'])
    dungeon_instanz = eindeutige_dungeons(block_referenzen(roh, set(instanzen)), landblocks)
    daten = json.loads(MARKER.read_text(encoding='utf-8'))
    kinds = daten['kinds']
    for _region, _x, _y, lon, lat, did, category, zone in daten['markers']:
        if category not in (71, 72):
            continue
        ident = dungeon_instanz.get(str(zone))
        if not ident:
            continue
        if category == 72:
            names = (kinds.get('%08X' % did) or {}).get('name') or {}
            kisten[ident].append((names.get('en') or '', (lon, lat)))
        else:
            feinde[ident].append((str(did), (lon, lat)))
    return feinde, kisten


def boss_dids(feinde, kisten, namen):
    """Chest position plus one matching enemy is the only boss evidence we accept."""
    je_instanz = defaultdict(list)
    for ident, rows in feinde.items():
        for did, position in rows:
            name = namen.get(did)
            if name:
                je_instanz[ident].append((did, position, name))
    platzierung = Counter((ident, name) for ident, rows in je_instanz.items()
                          for _, _, name in rows)
    name_instanz = defaultdict(set)
    for ident, rows in je_instanz.items():
        for _, _, name in rows:
            name_instanz[name].add(ident)
    ergebnis = {}
    for ident, truhen in kisten.items():
        gefunden = set()
        for label, position in truhen:
            nah = [(did, name) for did, pos, name in je_instanz.get(ident, [])
                   if math.dist(position, pos) < BOSS_DISTANZ]
            if not nah:
                continue
            kandidaten = sorted({name for _, name in nah})
            ziel = None
            match = re.match(r"^(.*?)'s ", label)
            if match:
                # "Dolguzigir's Chest" names its boss; no further proof needed.
                treffer = [name for name in kandidaten
                           if name.casefold().startswith(match[1].casefold())]
                if len(treffer) == 1:
                    ziel = treffer[0]
            if ziel is None:
                # Otherwise only an enemy placed once in this instance and in no
                # other one is distinctive enough; anything else stays unknown.
                einzeln = [name for name in kandidaten
                           if platzierung[(ident, name)] == 1 and len(name_instanz[name]) == 1]
                if len(einzeln) == 1:
                    ziel = einzeln[0]
            if ziel is not None:
                gefunden.add(next(did for did, name in nah if name == ziel))
        if gefunden:
            ergebnis[ident] = sorted(gefunden)
    return ergebnis


def lade_mobs() -> dict:
    """Every mob by decimal client id, from the neutral catalogue when present.

    The 2026-12-15 catalogue carries the localised classification labels,
    gender, trophy flag and faction on each creature. An older catalogue or the
    former lotro-data export still works; the new fields simply stay absent.
    """
    pfad = KATALOG / 'mobs.json'
    if not pfad.is_file():
        pfad = DATEN / 'mobs.json'
    if not pfad.is_file():
        raise SystemExit('MISSING: %s (neutral mob catalogue)' % pfad)
    ergebnis = {}
    for ident, eintrag in json.loads(pfad.read_text(encoding='utf-8'))['mobs'].items():
        eintrag = dict(eintrag or {})
        ergebnis[str(eintrag['id'])] = {
            'id': eintrag.get('id'),
            'name': eintrag.get('name') or {},
            'genus': ','.join(str(code) for code in (eintrag.get('genus') or [])),
            'species': str(eintrag['species']) if eintrag.get('species') is not None else '',
            'genus_labels': eintrag.get('genus_labels') or [],
            'species_label': eintrag.get('species_label'),
            'sub_species_label': eintrag.get('sub_species_label'),
            'alignment_label': eintrag.get('alignment_label'),
            'class_label': eintrag.get('class_label'),
            'class_filter_label': eintrag.get('class_filter_label'),
            'gender': eintrag.get('gender'),
            'trophies': eintrag.get('trophies'),
            'faction': eintrag.get('faction'),
            'areas': eintrag.get('areas') or [],
        }
    return ergebnis


def lade_enum_namen(name: str) -> dict:
    """Enum code to localized label, from the neutral enum export.

    The client texts carry display marks (`Man[U]`, `Dwarf[D]`); the labels
    Companion writes strip them, so they are stripped here too.
    """
    pfad = DATEN / 'enums' / 'enum-names.json'
    if not pfad.is_file():
        raise SystemExit('MISSING: %s (neutral enum export)' % pfad)
    tabelle = json.loads(pfad.read_text(encoding='utf-8')).get(name) or {}
    return {lang: {code: re.sub(r'\[[^\]]*\]', '', texte.get(lang) or '').strip()
                   for code, texte in tabelle.items()}
            for lang in SPRACHEN}


def _quest_ziele(instanzen, quests: Path):
    """Direct combat targets of quests that belong to exactly one encounter."""
    quest_instanz = defaultdict(set)
    for ident, row in instanzen.items():
        for qid in set(row.get('quests') or ([row['quest']] if row.get('quest') else [])):
            quest_instanz[qid].add(ident)
    ziele = defaultdict(set)
    # A quest reused by several encounters does not prove where its target is.
    if not (quests.is_file() and quest_instanz):
        return ziele
    quer = re.compile(r'^\s*\{\s*"id"\s*:\s*"([0-9A-F]{8})"')
    with quests.open(encoding='utf-8') as stream:
        for line in stream:
            match = quer.match(line)
            if not match or len(owners := quest_instanz.get(match[1], ())) != 1:
                continue
            row = json.loads(line)
            for objective in row['properties'].get('Quest_ObjectiveArray') or []:
                ziele[next(iter(owners))].update(
                    kampfziele(objective.get('Quest_CompletionConditionArray') or []))
    return ziele


def _gruppen(dids, mobs, genus_namen, species_namen, namen):
    """Group one instance's enemies by genus and species, counting unique names."""
    gruppen = defaultdict(lambda: defaultdict(set))
    for did in dids:
        name = namen.get(did)
        if not name:
            continue
        eintrag = mobs.get(did) or {}
        gattung = genus_namen.get(eintrag.get('genus')) or ''
        art = species_namen.get(eintrag.get('species')) or ''
        gruppen[gattung][art].add(name)
    ergebnis = []
    for gattung in sorted(gruppen, key=lambda key: (-sum(len(v) for v in gruppen[key].values()),
                                                    key.casefold())):
        arten = [{'art': art, 'namen': sorted(gruppen[gattung][art], key=str.casefold)}
                 for art in sorted(gruppen[gattung],
                                   key=lambda key: (-len(gruppen[gattung][key]), key.casefold()))]
        ergebnis.append({'gattung': gattung, 'arten': arten})
    return ergebnis


def mob_label(value, lang: str) -> str:
    """Localized name of a mob enum label ({code, name} or a name map)."""
    if not isinstance(value, dict):
        return ''
    names = value.get('name') if isinstance(value.get('name'), dict) else value
    return str((names or {}).get(lang) or (names or {}).get('en')
               or (names or {}).get('de') or '').strip()


def instanzdaten(instanzen, roh: Path, quests: Path = QUESTS):
    """Enemies, their genus/species groups and proven bosses, per language."""
    feinde, kisten = marker_daten(instanzen, roh)
    for ident, dids in _quest_ziele(instanzen, quests).items():
        bekannt = {did for did, _ in feinde[ident]}
        feinde[ident].extend((did, None) for did in dids if did not in bekannt)

    mobs = lade_mobs()
    namen = {lang: {did: eintrag['name'].get(lang) or ''
                    for did, eintrag in mobs.items()}
             for lang in SPRACHEN}
    namen_en = namen['en']
    boss_ids = boss_dids({ident: [(did, pos) for did, pos in rows if pos is not None]
                          for ident, rows in feinde.items()}, kisten, namen_en)

    enum_namen = {name: lade_enum_namen(name) for name in ('Genus', 'Species')}
    ergebnis = {'gegner': {}, 'gruppen': {}, 'bosse': {}, 'bosse_details': {}}
    for lang in SPRACHEN:
        genus_namen = enum_namen['Genus'][lang]
        species_namen = enum_namen['Species'][lang]
        je_sprache = namen[lang]
        ergebnis['gegner'][lang] = {
            ident: sorted({je_sprache[did] for did, _ in rows if je_sprache.get(did)},
                          key=str.casefold)
            for ident, rows in feinde.items()}
        ergebnis['gruppen'][lang] = {
            ident: _gruppen({did for did, _ in rows}, mobs, genus_namen, species_namen, je_sprache)
            for ident, rows in feinde.items()}
        ergebnis['bosse'][lang] = {
            ident: list(dict.fromkeys(je_sprache[did] for did in dids if je_sprache.get(did)))
            for ident, dids in boss_ids.items()}
        # One row per proven boss with the client's genus and species names.
        # The id stays the client's creature id, so a second instance with the
        # same boss keeps its own row.
        details = {}
        for ident, dids in boss_ids.items():
            rows = []
            for did in dids:
                name = je_sprache.get(did)
                if not name:
                    continue
                eintrag = mobs.get(did) or {}
                row = {
                    'id': did,
                    'name': name,
                    'genus': genus_namen.get(eintrag.get('genus')) or '',
                    'species': species_namen.get(eintrag.get('species')) or '',
                    'genus_key': eintrag.get('genus'),
                    'species_key': eintrag.get('species'),
                }
                for feld, quelle in (('subspecies', 'sub_species_label'),
                                     ('alignment', 'alignment_label'),
                                     ('class', 'class_label'),
                                     ('class_filter', 'class_filter_label')):
                    text = mob_label(eintrag.get(quelle), lang)
                    if text:
                        row[feld] = text
                faction = eintrag.get('faction') or {}
                if isinstance(faction, dict):
                    name = mob_label(faction.get('name'), lang)
                    if name:
                        row['faction'] = name
                if eintrag.get('gender') in ('male', 'female'):
                    row['gender'] = eintrag['gender']
                if eintrag.get('trophies') is not None:
                    row['trophies'] = bool(eintrag['trophies'])
                orte = []
                for area in eintrag.get('areas') or []:
                    text = mob_label(area, lang)
                    if text and text not in orte:
                        orte.append(text)
                if orte:
                    row['areas'] = orte
                rows.append(row)
            if rows:
                details[ident] = sorted(rows, key=lambda row: row['name'].casefold())
        ergebnis['bosse_details'][lang] = details
    return ergebnis


def instanzgegner(instanzen, roh: Path, quests: Path = QUESTS):
    """Localized enemy names only; kept for callers that need nothing else."""
    return instanzdaten(instanzen, roh, quests)['gegner']
