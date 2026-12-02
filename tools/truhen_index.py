#!/usr/bin/env python3
"""Which chest yields which set piece, and which chests an instance holds.

Reads ``daten/beute-truhen.json`` (built by ``tools/build_truhen.py``) and
answers the two questions the set page and the instance page ask:

- *Set piece*: from which chest does this piece drop, for which class, how
  likely? (`gegenstand()`)
- *Instance*: which chests stand here, and which sets do they yield?
  (`instanz()`)

The chest names come from the client's own item labels, so they are already
localized ("Schatz der Spinnenkönigin (Stufe 3)"). Nothing is translated here.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATEN = ROOT / 'daten'

# The tier suffix of a chest name in any of the three languages:
# "… (Stufe 3)", "… - Tier 3+", "… - Niveau 3".
REIHE = re.compile(r'\s*[\(\-–]?\s*(?:Stufe|Tier|Level|Niveau)\s*\d+\+?\s*\)?$', re.I)

# Kinds of source a set page summarises, in the order a player looks for them.
ARTEN = (('truhen', 'truhen'), ('tausch', 'barter'), ('haendler', 'vendor'),
         ('aufgaben', 'quests'), ('herstellung', 'crafting'))


class Truhen:
    """Chest data, indexed for the pages. Load once per language build."""

    def __init__(self, truhen: Path | None = None, instanzen: Path | None = None,
                 sets: Path | None = None):
        self.daten = json.loads((truhen or DATEN / 'beute-truhen.json').read_text(encoding='utf-8'))
        self.truhen = self.daten['truhen']
        self.klassen = self.daten['klassen']
        seiten = json.loads((instanzen or DATEN / 'instanzen.json').read_text(encoding='utf-8'))
        self.instanzen = seiten['instanzen']
        self.setdaten = json.loads((sets or DATEN / 'sets.json').read_text(encoding='utf-8'))['sets']
        self.mitglied = {}
        for sid, page in self.setdaten.items():
            for member in page['members']:
                self.mitglied.setdefault(member['id'], set()).add(sid)
        self._rueck = {}
        for kennung, truhe in self.truhen.items():
            for klasse, rows in truhe['klassen'].items():
                for row in rows:
                    self._rueck.setdefault(row['i'], []).append(
                        (kennung, klasse, row['p']))
        self._chest_instanzen = {}
        for ident, ids in self.daten['instanzen'].items():
            for kennung in ids:
                self._chest_instanzen.setdefault(kennung, []).append(ident)
        self._namen = {lang: {self.truhenname(kennung, lang) for kennung in self.truhen}
                       for lang in ('de', 'en', 'fr')}

    # -- names -----------------------------------------------------------
    def truhenname(self, kennung: str, lang: str) -> str:
        truhe = self.truhen[kennung]
        return (truhe['namen'].get(lang) or truhe['n'] or '').strip()

    def reihe(self, kennung: str, lang: str) -> str:
        """The chest name without its tier, localized ("… (Stufe 3)" -> "…")."""
        name = self.truhenname(kennung, lang)
        ohne = REIHE.sub('', name).strip(' -–·')
        return ohne or name

    def instanzname(self, kennung: str, lang: str) -> str:
        return ((self.instanzen.get(kennung) or {}).get('name') or {}).get(lang) or ''

    def klassenname(self, key: str, lang: str) -> str:
        if not key:
            return ''
        return (self.klassen.get(key) or {}).get(lang) or (self.klassen.get(key) or {}).get('name') or key

    def instanzen_von(self, kennung: str) -> list[str]:
        """Every instance whose room holds this chest."""
        return self._chest_instanzen.get(kennung, [])

    # -- set pieces ------------------------------------------------------
    def ist_truhengruppe(self, entries, lang) -> bool:
        """Whether a source group lists chests (the item page's cost sources).

        The item page names the chests a barter cost drops from; on a set card
        that would read as if the piece itself lay in those chests. The group is
        recognised by its entries being chest names, not by its label.
        """
        namen = [str(entry.get('text') or '').strip() for entry in entries
                 if str(entry.get('text') or '').strip()]
        if not namen:
            return False
        bekannt = self._namen[lang]
        return all(name in bekannt for name in namen)
    def gegenstand(self, item_id: str, lang: str) -> list[dict]:
        """One row per instance that yields this piece, with tier, class and chance.

        A piece sits in several chests of the same instance (one per boss and
        tier). The set page needs the place, not every chest: the detailed
        chest list belongs to the instance page.
        """
        nach = {}
        for kennung, klasse, p in self._rueck.get(item_id, []):
            for instanz in self.instanzen_von(kennung) or ['']:
                # A chest's class-bound pool and its class-neutral table are two
                # different statements about the same place: keep them apart so
                # "Jäger only" never covers a row every class can get.
                eintrag = nach.setdefault((instanz, klasse),
                                          {'tiers': set(), 'chance': [], 'truhen': set()})
                eintrag['truhen'].add(kennung)
                eintrag['chance'].append(p)
                eintrag['tiers'].add(self.truhen[kennung]['tier'])
        rows = []
        for (instanz, klasse), eintrag in nach.items():
            rows.append({
                'instanz': instanz,
                'instanz_name': self.instanzname(instanz, lang),
                'truhen': len(eintrag['truhen']),
                'tiers': sorted(tier for tier in eintrag['tiers'] if tier),
                'klassen': [self.klassenname(klasse, lang)] if klasse else [],
                'chance': (min(eintrag['chance']), max(eintrag['chance'])),
            })
        rows.sort(key=lambda row: (row['instanz_name'], row['tiers']))
        return rows

    def _klassen_gruppen(self, truhe: dict, lang: str) -> list[dict]:
        """One entry per class with the sets that class can get from this chest.

        A chest with class tables also carries a class-neutral table of scaled
        gear at a fraction of a percent. That table repeats the same class sets,
        so only the sets that no class group already names stay in the neutral
        group — otherwise one boss chest would list 30 class sets as "all
        classes".
        """
        klassen = []
        gesehen = set()
        leer = None
        for key, rows in truhe['klassen'].items():
            sets = {}
            for row in rows:
                for sid in self.mitglied.get(row['i'], ()):
                    eintrag = sets.setdefault(sid, {'pieces': set(), 'chance': []})
                    eintrag['pieces'].add(row['i'])
                    eintrag['chance'].append(row['p'])
            eintraege = []
            for sid, eintrag in sets.items():
                page = self.setdaten[sid]
                eintraege.append({
                    'id': sid,
                    'name': (page.get('name') or {}).get(lang)
                            or (page.get('name') or {}).get('en') or sid,
                    'pieces': len(eintrag['pieces']),
                    'total': len(page['members']),
                    'chance': (min(eintrag['chance']), max(eintrag['chance'])),
                })
                if key:
                    gesehen.add(sid)
            eintraege.sort(key=lambda row: (-row['pieces'], row['name']))
            eintrag = {'key': key, 'label': self.klassenname(key, lang), 'sets': eintraege}
            if key:
                if eintraege:
                    klassen.append(eintrag)
            else:
                leer = eintrag
        if leer is not None:
            uebrig = [entry for entry in leer['sets'] if entry['id'] not in gesehen]
            if uebrig:
                leer['sets'] = uebrig
                klassen.insert(0, leer)
        klassen.sort(key=lambda row: (row['key'] != '', row['label']))
        # Identical content for every class (a class-neutral loot table behind
        # twelve class entries) is one line, not twelve.
        signaturen = {tuple(entry['id'] for entry in gruppe['sets']) for gruppe in klassen
                      if gruppe['key']}
        if len(klassen) > 1 and len(signaturen) == 1 and len(klassen) == len(
                [gruppe for gruppe in klassen if gruppe['key']]):
            return [{'key': '', 'label': '', 'sets': klassen[0]['sets']}]
        return klassen

    def instanz(self, instanz: str, lang: str) -> list[dict]:
        """The instance's chests, grouped by series when their content matches.

        Tier 3 to 5 of one boss share the same table, so they would repeat the
        same 36 sets three times. Identical content of one series becomes one
        entry that names its tiers.
        """
        gruppen = {}
        for kennung in self.daten['instanzen'].get(instanz, []):
            truhe = self.truhen[kennung]
            klassen = self._klassen_gruppen(truhe, lang)
            if not klassen:
                continue
            signatur = tuple((klasse['key'], tuple(entry['id'] for entry in klasse['sets']))
                             for klasse in klassen)
            name = truhe['reihe'] or self.truhenname(kennung, lang)
            name = self.reihe(kennung, lang)
            eintrag = gruppen.setdefault((name, signatur), {
                'name': name, 'tiers': [], 'klassen': klassen})
            eintrag['tiers'].append(truhe['tier'])
        rows = []
        for eintrag in gruppen.values():
            rows.append({'name': eintrag['name'],
                         'tiers': sorted((tier for tier in eintrag['tiers'] if tier),
                                         key=int),
                         'klassen': eintrag['klassen']})
        rows.sort(key=lambda row: (row['name'], row['tiers']))
        return rows
