#!/usr/bin/env python3
"""One identity per NPC: proven roles, quests and placements.

The neutral NPC export (`npcs.json`, written by `llb.catalogue.npcs`) names
every NPC the client knows, the services its record carries, the quests it
hands out or takes part in, and every placement with its content layer. The
website so far read the older raw export twice, once per page type; this
generator turns the export into the single source both page builders join on.
Two service flags the catalogue drops (*inanimate*, *buys items*) come from the
full record of the raw export and are stored here.

Two rules decide what a placement is, and both come from fields of the export,
never from a name or a coordinate:

* ``instance`` other than 0 is a copy inside an instance. It repeats a place of
  the open world and is not a placement of its own.
* ``layer`` tells the landscape generation from a content-layer variant. The
  client keeps the ordinary landscapes under the small layer ids (0, 1, 2) and
  marks a variant with the ``0x10000000`` bit (the "King's Gondor" states of the
  same areas, housing copies, a battle version of a town). Only a placement in
  a landscape layer is a regular place; an NPC whose placement exists only in a
  content-layer variant has no regular place and therefore no regular pin.
  Layers are not shown and not offered as a filter.

The identity is written once and read by `build_auftraggeber.py` and
`build_haendler.py`. It carries no page of its own: the quest-giver and vendor
pages stay the places a player visits.

    python3 tools/build_npc_identitaeten.py
    python3 tools/build_npc_identitaeten.py --quelle ~/.cache/llb-catalogue/npcs.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATEN = ROOT / 'daten'
KATALOG = Path(os.environ.get('LLB_CATALOGUE', Path.home() / '.cache/llb-catalogue'))
QUELLE = KATALOG / 'npcs.json'
# The catalogue keeps only what a page shows. The `NPC_IsInanimate` flag (a
# bulletin board, a barrel or a reflecting pool is no person) stays in the
# full record of the older raw export and is the only fact read from it; the
# curated raw export of the current run does not carry the property set.
DATENORDNER = Path(os.environ.get('MQL_DATA', Path.home() / 'Developer/Lotro/lotro-data'))
MERKMALE = DATENORDNER / 'npcs-2026-11-03' / 'raw.jsonl'
# `Vendor_BuysItems` is a service flag of the same property set: 1 where the
# NPC buys goods from the player, absent everywhere else. The neutral vendor
# catalogue does not carry it (it names stock and barter offers only), so the
# newest full NPC export supplies it, the same way the older one supplies the
# inanimate flag.
KAUFQUELLE = (Path(os.environ.get('LLB_NPCS_RAW'))
              if os.environ.get('LLB_NPCS_RAW') else None)
NPC_CLASS = 1724
SCHEMA = 1
LANGUAGES = ('de', 'en', 'fr')
# Layer ids of the ordinary landscapes are small; a content-layer variant
# carries this bit. The exporter keeps the raw id, so the bit is the only
# explicit mark of a variant.
LAYER_FLAG = 0x10000000
ROLES = ('quest_giver', 'vendor', 'barterer', 'stable_master', 'vault',
         'shared_storage', 'wardrobe', 'trainer')


def ident(value) -> str:
    """A game id in the eight-digit uppercase spelling the site uses."""
    return '%08X' % (int(value) & 0xffffffff)


def ist_regulaer(ort: dict) -> bool:
    """A regular placement: open world, no instance copy, no layer variant."""
    if int(ort.get('instance') or 0) != 0:
        return False
    return int(ort.get('layer') or 0) < LAYER_FLAG


def orte(eintrag: dict) -> list[dict]:
    """Every regular placement of one NPC, one per point.

    Two rows of the export with the same coordinates are the same place (the
    client may record it in the world and in a landscape layer); they become
    one placement, so a single NPC never yields two identical pins.
    """
    out, seen = [], set()
    for ort in eintrag.get('positions') or []:
        if not ist_regulaer(ort):
            continue
        lat, lon = ort.get('latitude'), ort.get('longitude')
        if lat is None or lon is None:
            continue
        region = int(ort.get('region') or 0)
        schluessel = (region, round(float(lat), 5), round(float(lon), 5))
        if schluessel in seen:
            continue
        seen.add(schluessel)
        out.append({
            'region': region,
            'lat': round(float(lat), 5),
            'lon': round(float(lon), 5),
            'block': [region, int(ort.get('block_x') or 0),
                      int(ort.get('block_y') or 0),
                      int(str(ort.get('cell') or '0'), 16)],
            **({'area': int(ort['area_id'])} if ort.get('area_id') else {}),
        })
    out.sort(key=lambda row: (row['region'], row['lat'], row['lon']))
    return out


def zaehle(eintrag: dict) -> tuple[int, int]:
    """(content-layer placements, instance copies), one per point."""
    phase, instanz = set(), set()
    for ort in eintrag.get('positions') or []:
        lat, lon = ort.get('latitude'), ort.get('longitude')
        if lat is None or lon is None:
            continue
        schluessel = (int(ort.get('region') or 0), round(float(lat), 5), round(float(lon), 5))
        if int(ort.get('instance') or 0) != 0:
            instanz.add(schluessel)
        elif not ist_regulaer(ort):
            phase.add(schluessel)
    return len(phase), len(instanz)


def eintrag(ident_, roh: dict, inanimiert: set[str],
            beschreibung: dict[str, dict], kaeufer: set[str] | None = None) -> dict:
    """The identity: what the export proves, in the site's spelling."""
    row = {}
    for feld in ('name', 'title', 'greeting'):
        if roh.get(feld):
            row[feld] = {lang: (roh[feld] or {}).get(lang) for lang in LANGUAGES
                         if (roh[feld] or {}).get(lang)}
    for feld in ('gender', 'bestower', 'trainer'):
        if roh.get(feld) is not None:
            row[feld] = roh[feld]
    # Every record of the NPC export is class 1724; only a bestower keeps its
    # own client class (a creature or a quest object). The inanimate flag of
    # the raw record turns a placed board into an object, not a person.
    klasse = int(roh.get('class') or NPC_CLASS)
    row['class'] = klasse
    if ident_ in inanimiert:
        row['inanimate'] = True
    # An evidenced service flag: the client says this NPC buys goods.
    if ident_ in (kaeufer or ()):
        row['buys'] = True
    if beschreibung.get(ident_):
        row['description'] = beschreibung[ident_]
    rollen = [rolle for rolle in ROLES if rolle in (roh.get('roles') or [])]
    if rollen:
        row['roles'] = rollen
    for feld in ('gives', 'part_of'):
        werte = [ident(value) for value in roh.get(feld) or []]
        if werte:
            row[feld] = sorted(werte)
    stellen = orte(roh)
    if stellen:
        row['places'] = stellen
    phase, instanz = zaehle(roh)
    if phase:
        row['phase_places'] = phase
    if instanz:
        row['instance_places'] = instanz
    return row


def merkmale(path: Path) -> tuple[set[str], dict[str, dict]]:
    """Facts the neutral NPC export drops: inanimate flag and description.

    Both live in the property set of the full record. The neutral catalogue
    keeps what a page shows and leaves the property set behind; until it
    carries these two, the full export of 03.11.2026 supplies them.
    """
    if not path or not Path(path).is_file():
        return set(), {}
    inanimiert, beschreibung = set(), {}
    with Path(path).open(encoding='utf-8') as handle:
        for line in handle:
            row = json.loads(line)
            properties = row.get('properties') or {}
            if properties.get('NPC_IsInanimate') == 1:
                inanimiert.add(row.get('id'))
            text = properties.get('Description')
            if isinstance(text, dict):
                texts = text.get('texts') or {}
                werte = {lang: texts.get(lang) for lang in LANGUAGES if texts.get(lang)}
                if werte:
                    beschreibung[row.get('id')] = werte
    return inanimiert, beschreibung


def neueste_npcs(ordner: Path | None = None) -> Path | None:
    """The newest `npcs-<datum>/raw.jsonl` of the local client exports."""
    if KAUFQUELLE is not None:
        return Path(KAUFQUELLE)
    ordner = Path(ordner or DATENORDNER)
    kandidaten = sorted(
        (pfad / 'raw.jsonl' for pfad in ordner.glob('npcs-*')
         if pfad.is_dir() and (pfad / 'raw.jsonl').is_file()),
        key=lambda pfad: pfad.parent.name)
    return kandidaten[-1] if kandidaten else None


def kauft_an(path: Path | None) -> set[str]:
    """NPCs whose record carries `Vendor_BuysItems == 1`.

    A missing property is no statement about the vendor: the flag is only
    shown where the client sets it, never derived from stock or barter offers.
    Most lines of the 320 MB export do not carry the property, so the cheap
    substring test runs first and the JSON parser sees the hits only.
    """
    if not path or not Path(path).is_file():
        return set()
    kaeufer = set()
    with Path(path).open(encoding='utf-8') as handle:
        for line in handle:
            if '"Vendor_BuysItems"' not in line:
                continue
            row = json.loads(line)
            if (row.get('properties') or {}).get('Vendor_BuysItems') == 1:
                kaeufer.add(row.get('id'))
    return kaeufer


def build(payload: dict, inanimiert: set[str] | None = None,
          beschreibung: dict[str, dict] | None = None,
          kaeufer: set[str] | None = None) -> dict:
    """Identity payload from the NPC export.

    An entry needs a role or a quest relation. A placed NPC without any of the
    two has no page on the site and no role to join on; keeping it would only
    make the file large.
    """
    inanimiert = inanimiert or set()
    beschreibung = beschreibung or {}
    kaeufer = kaeufer or set()
    npcs = payload.get('npcs') or {}
    rows = {}
    for ident_, roh in sorted(npcs.items()):
        if not (roh.get('roles') or roh.get('gives') or roh.get('part_of')):
            continue
        row = eintrag(ident_, roh, inanimiert, beschreibung, kaeufer)
        if row:
            rows[ident_] = row
    return {
        'schema': SCHEMA,
        'kind': 'npc-identities',
        'source': {'file': 'npcs.json', 'count': payload.get('count'),
                   'generator_version': payload.get('generator_version')},
        'rules': {
            'regular': 'instance == 0 and layer < 0x10000000',
            'content_layer': 'layer >= 0x10000000 (a variant of the same area)',
            'instance': 'instance != 0 (a copy inside an instance)',
        },
        'count': len(rows),
        'counts': {
            'entries': len(rows),
            'with_roles': sum(1 for row in rows.values() if row.get('roles')),
            'with_places': sum(1 for row in rows.values() if row.get('places')),
            'places': sum(len(row.get('places') or []) for row in rows.values()),
            'phase_only': sum(1 for row in rows.values()
                              if not row.get('places') and row.get('phase_places')),
            'quest_givers': sum(1 for row in rows.values()
                                if 'quest_giver' in (row.get('roles') or [])),
            'vendors': sum(1 for row in rows.values()
                           if 'vendor' in (row.get('roles') or [])),
            'barterers': sum(1 for row in rows.values()
                             if 'barterer' in (row.get('roles') or [])),
            'buyers': sum(1 for row in rows.values() if row.get('buys')),
        },
        'npcs': rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--quelle', type=Path, default=QUELLE,
                        help='neutraler NPC-Export (npcs.json)')
    parser.add_argument('--merkmale', type=Path, default=MERKMALE,
                        help='voller NPC-Roh-Export (nur NPC_IsInanimate)')
    parser.add_argument('--kaufquelle', type=Path, default=None,
                        help='voller NPC-Roh-Export für Vendor_BuysItems '
                             '(Vorgabe: neuester npcs-*/raw.jsonl)')
    parser.add_argument('--ziel', type=Path, default=DATEN / 'npc-identitaeten.json')
    parser.add_argument('--still', action='store_true')
    args = parser.parse_args()
    if not args.quelle.is_file():
        raise SystemExit('MISSING %s (python3 -m llb.catalogue.all --output %s)'
                         % (args.quelle, args.quelle.parent))
    roh = json.loads(args.quelle.read_text(encoding='utf-8'))
    if roh.get('kind') != 'npcs':
        raise SystemExit('%s is no NPC export (kind %r)' % (args.quelle, roh.get('kind')))
    inanimiert, beschreibung = merkmale(args.merkmale)
    kaufquelle = args.kaufquelle or neueste_npcs()
    kaeufer = kauft_an(kaufquelle)
    ergebnis = build(roh, inanimiert, beschreibung, kaeufer)
    ergebnis['source'].update({
        'sha256': hashlib.sha256(args.quelle.read_bytes()).hexdigest(),
        'merkmale': args.merkmale.name if Path(args.merkmale).is_file() else None,
        'inanimate': len(inanimiert) if inanimiert else 0,
        'descriptions': len(beschreibung) if beschreibung else 0,
        'kaufquelle': Path(kaufquelle).parent.name if kaufquelle else None,
        'buyers': len(kaeufer),
    })
    args.ziel.parent.mkdir(parents=True, exist_ok=True)
    temp = args.ziel.with_name(args.ziel.name + '.new')
    temp.write_text(json.dumps(ergebnis, ensure_ascii=False, separators=(',', ':'),
                               sort_keys=True),
                    encoding='utf-8', newline='\n')
    temp.replace(args.ziel)
    if not args.still:
        zahlen = ergebnis['counts']
        print('NPC-Identitäten: %d (%d mit Rollen, %d mit Standort, %d Standorte; '
              '%d nur in einer Spielphase, %d mit Ankauf) -> %s'
              % (zahlen['entries'], zahlen['with_roles'], zahlen['with_places'],
                 zahlen['places'], zahlen['phase_only'], zahlen['buyers'], args.ziel))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())