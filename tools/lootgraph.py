#!/usr/bin/env python3
"""The client's loot graph: which table yields which item, and for whom.

The graph is read from the neutral export of the client DAT
(``lotro-data/loot-tables.json``, written by ``export_loot.py`` and
``catalogue/loot.py`` in ``lotro-dat-exporter``); containers come from
``containers.json`` and item names from ``items-meta.json``. The loaders keep
the attribute names of the former Companion XML, so the builders below did not
change.

Five kinds of table reference each other:

- `itemsTable` - the items themselves, each with a weight.
- `trophyList`, `treasureList`, `weightedTreasureTable` - weighted pools.
- `filteredTrophyTable` - **alternatives**. Each entry names the condition it
  applies to (`requiredClass`, `requiredDifficulty`, `requiredRace`,
  `requiredLevelCap`, `requiredMinLevel`/`requiredMaxLevel`, `requiredWorldEvent`).
  Exactly the matching entry applies, so its content is certain, not weighted.

Two rules decide the numbers:

- `weight` is a share inside its own table.
- `dropFrequency` is the chance of that one roll per chest and overrides the
  weight; independent rolls may add up past 1 (a chest always holds its bounty
  and may hold a scroll).

`requiredClass` is a semicolon list ("Burglar;Hunter;Warden") and mixes player
and monster-player classes. Only the entries of the neutral class catalogue are
playable; the
client keys them in English (`Corsair`) and shows another name (`Mariner`).

Instance chests and world containers use the same resolver (`build_truhen.py`,
`build_behaelter.py`); no second implementation of the probability rules.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from zonen import LORE

# Client tables that carry loot rows.
TABELLEN = ('itemsTable', 'trophyList', 'treasureList', 'weightedTreasureTable',
            'filteredTrophyTable', 'relicsList', 'relicsTreasureGroup')

# Neutral client export; `MQL_DATA` names another download folder.
DATEN = Path(os.environ.get('MQL_DATA')
             or Path.home() / 'Developer' / 'Lotro' / 'lotro-data')
LOOTS = DATEN / 'loot-tables.json'
CONTAINERS = DATEN / 'containers.json'
ITEMS = DATEN / 'items-meta.json'
INSTANZ_BEUTE = DATEN / 'instance-loots.json'

# The application folder's own dump is newer than the Companion-Test copy the
# other builders read. Use whichever file is newer, like `zonen.landdatei()`.
WEITERE = Path('/Users/adrian/Applications/LotRO Companion/app/data/lore')

ARTEN = ('de', 'en', 'fr')


def quelle(name: str, verzeichnis: Path | None = None) -> Path:
    """The newer of the known copies of one lore file."""
    if verzeichnis is not None:
        return Path(verzeichnis) / name
    kandidaten = [pfad for pfad in (LORE / name, WEITERE / name) if pfad.is_file()]
    if not kandidaten:
        raise SystemExit('MISSING: %s (Companion lore dump)' % name)
    return max(kandidaten, key=lambda pfad: pfad.stat().st_mtime)


class Eintrag:
    """One row of a neutral file, read like an XML element's attributes."""

    def __init__(self, werte: dict):
        self._werte = werte

    def get(self, name: str, default=None):
        return self._werte.get(name, default)


class Tabelle:
    """One loot table: a kind and its rows, read like an XML element."""

    def __init__(self, tag: str, rows: list[dict]):
        self.tag = tag
        # The former XML wrote every attribute as text; keep that spelling.
        self.rows = [Eintrag({name: (None if value is None else str(value))
                              for name, value in row.items()})
                     for row in rows]

    def __iter__(self):
        return iter(self.rows)

    def __len__(self):
        return len(self.rows)


class InstanzLoot:
    """One instance of a skirmish loot table, read like the XML element."""

    def __init__(self, ident, rows: list[dict]):
        self._id = str(ident)
        self._rows = [Eintrag({name: str(value) for name, value in row.items()})
                      for row in rows]

    def get(self, name: str, default=None):
        return self._id if name == 'id' else default

    def findall(self, tag: str):
        return self._rows if tag == 'lootEntry' else []


def laden(pfad: Path) -> dict:
    """The parsed neutral file, with a hint when the export is missing."""
    if not Path(pfad).is_file():
        raise SystemExit('MISSING: %s (neutral client export, run export_loot.py '
                         'and catalogue/loot.py in lotro-dat-exporter)' % pfad)
    return json.loads(Path(pfad).read_text(encoding='utf-8'))


def lade_graph() -> dict:
    """Every loot table by (kind, id). The ids keep the client's decimal spelling."""
    graph = {}
    for ident, table in laden(LOOTS)['tables'].items():
        graph[(table['kind'], str(int(ident, 16)))] = Tabelle(table['kind'],
                                                              table['entries'])
    return graph


def lade_behaelter(art: str = 'container') -> list[Eintrag]:
    """Containers as the attribute map of the former ``containers.xml``.

    ``art`` selects ``container`` (loot) or ``relicsContainer`` (a relic), the
    two element names the builders iterated.
    """
    kind = 'relics' if art == 'relicsContainer' else 'items'
    wanted = ('trophyListId', 'treasureListId', 'filteredTrophyTableId',
              'filteredTrophyTableId2', 'filteredTrophyTableId3',
              'barterTrophyListId', 'weightedTreasureTableId',
              'customSkirmishLootTableId', 'openPolicy', 'bindingPolicy',
              'relicId', 'relicsListId')
    ergebnis = []
    for ident, eintrag in laden(CONTAINERS)['containers'].items():
        if eintrag['kind'] != kind:
            continue
        werte = {'id': str(int(ident, 16)),
                 'name': (eintrag.get('name') or {}).get('en') or ''}
        for feld in wanted:
            if feld in eintrag:
                werte[feld] = str(eintrag[feld])
        if eintrag.get('useCharacterForScaling'):
            werte['useCharacterForScaling'] = 'true'
        ergebnis.append(Eintrag(werte))
    return ergebnis


def lade_namen(sprache: str) -> dict:
    """Item id as the client writes it (decimal) -> name in one language."""
    namen = {}
    for eintrag in laden(ITEMS)['items']:
        name = (eintrag.get('name') or {}).get(sprache)
        if name:
            namen[str(eintrag['id'])] = name
    return namen


def lade_instanz_beute() -> list[InstanzLoot]:
    """Every instance of the skirmish loot tables, in table and instance order."""
    ergebnis = []
    for tabelle in laden(INSTANZ_BEUTE)['tables']:
        for instanz in tabelle['instances']:
            ergebnis.append(InstanzLoot(instanz['id'], instanz['loot']))
    return ergebnis


def gewicht(eintrag) -> float:
    if eintrag.get('weight') is not None:
        return float(eintrag.get('weight') or 0)
    if eintrag.get('dropFrequency') is not None:
        return float(eintrag.get('dropFrequency') or 0)
    return 1.0


def chance(eintrag, gesamt: float) -> float:
    if eintrag.get('dropFrequency') is not None:
        return float(eintrag.get('dropFrequency') or 0)
    return (float(eintrag.get('weight') or 0) / gesamt) if gesamt else 0.0


def kennung(roh) -> str:
    """Eight-digit hex id; the client writes decimal."""
    try:
        return '%08X' % (int(roh) & 0xffffffff)
    except (TypeError, ValueError):
        return ''


def klassen(verzeichnis: Path | None = None) -> dict[str, dict]:
    """Playable class key -> id, English name and the three labels.

    Reads the neutral class catalogue. Monster-player classes
    (`Blackarrow`, `Reaver`, …) appear in loot conditions but not there.
    """
    datei = (Path(verzeichnis) / 'classes.json') if verzeichnis is not None else (
        Path.home() / 'Developer' / 'Lotro' / 'lotro-data' / 'classes.json')
    if not datei.is_file():
        raise SystemExit('MISSING: %s (neutral class catalogue)' % datei)
    ergebnis = {}
    for entry in json.loads(datei.read_text(encoding='utf-8'))['classes']:
        key = entry.get('key')
        if not key:
            continue
        namen = {art: ((entry.get('name') or {}).get(art) or '').strip() for art in ARTEN}
        ergebnis[key] = {'key': key, 'id': str(entry['id']),
                         'namen': {art: name for art, name in namen.items() if name}}
    for eintrag in ergebnis.values():
        eintrag['name'] = eintrag['namen'].get('en') or eintrag['key']
    return ergebnis


def bedingung(eintrag) -> str:
    """Client conditions that are not evaluated, as they stand in the source."""
    teile = []
    for feld, name in (('requiredRace', 'requiredRace'),
                       ('requiredLevelCap', 'requiredLevelCap'),
                       ('requiredWorldEvent', 'requiredWorldEvent')):
        wert = (eintrag.get(feld) or '').strip()
        if wert:
            teile.append('%s=%s' % (name, wert))
    return ' '.join(teile)


def passt(eintrag, klasse: str | None, tier: str | None) -> bool:
    """Whether a filtered-table entry applies to this class and difficulty."""
    gefordert = [wert for wert in (eintrag.get('requiredClass') or '').split(';') if wert]
    if gefordert and klasse not in gefordert:
        return False
    stufe = (eintrag.get('requiredDifficulty') or '').strip()
    if stufe:
        if not tier:
            # A chest whose name names no tier cannot prove the tier-gated row.
            return False
        try:
            if int(stufe) > int(tier):
                return False
        except ValueError:
            return False
    return True


def loese(graph: dict, kind: str, kennung_id: str, *, klasse: str | None = None,
          tier: str | None = None, faktor: float = 1.0, tiefe: int = 0,
          pfad: frozenset = frozenset()) -> list[dict]:
    """Rows ``{i, qty, p, tier, klasse, bedingung}`` for one table.

    `klasse` restricts a class-filtered table to that class; class-neutral
    entries keep their row without a class. `tier` is the difficulty the chest
    itself names ("Tier 3" -> ``"3"``), so difficulty-gated rows apply only
    where the chest proves them.
    """
    knoten = graph.get((kind, kennung_id))
    if knoten is None or tiefe > 9 or (kind, kennung_id) in pfad:
        return []
    pfad = pfad | {(kind, kennung_id)}
    if knoten.tag in ('relicsList', 'relicsTreasureGroup'):
        # Relics are not items; callers handle them separately.
        return []
    gesamt = sum(gewicht(e) for e in knoten) or 1.0
    rows = []
    for e in knoten:
        if knoten.tag == 'filteredTrophyTable':
            if not passt(e, klasse, tier):
                continue
            anteil = 1.0
        else:
            anteil = chance(e, gesamt)
        eigene_klasse = (e.get('requiredClass') or '').strip() if knoten.tag == 'filteredTrophyTable' else ''
        eigene_stufe = (e.get('requiredDifficulty') or '').strip() if knoten.tag == 'filteredTrophyTable' else ''
        wert = round(faktor * anteil, 6)
        if wert <= 0:
            continue
        if e.get('itemId'):
            rows.append({'i': kennung(e.get('itemId')),
                         'qty': int(e.get('quantity') or 1),
                         'p': wert, 'tier': eigene_stufe, 'klasse': eigene_klasse,
                         'bedingung': bedingung(e)})
            continue
        unter_kind = ('itemsTable' if e.get('treasureGroupProfileId')
                      else 'trophyList' if e.get('trophyListId')
                      else 'weightedTreasureTable' if e.get('weightedTreasureTableId')
                      else 'treasureList' if e.get('treasureListId')
                      else '')
        unter_id = (e.get('treasureGroupProfileId') or e.get('trophyListId')
                    or e.get('weightedTreasureTableId') or e.get('treasureListId'))
        if not unter_kind or not unter_id:
            continue
        for row in loese(graph, unter_kind, unter_id, klasse=klasse, tier=tier,
                         faktor=wert, tiefe=tiefe + 1, pfad=pfad):
            if eigene_klasse:
                row['klasse'] = eigene_klasse
            if eigene_stufe:
                row['tier'] = eigene_stufe
            rows.append(row)
    return rows


def stufe(name: str) -> tuple[str, bool]:
    """"… - Tier 3" -> ("3", False); "… - Tier 3+" -> ("3", True)."""
    treffer = re.search(r'Tier\s*(\d+)\s*(\+)?', name or '', re.I)
    if not treffer:
        return '', False
    return treffer.group(1), bool(treffer.group(2))
