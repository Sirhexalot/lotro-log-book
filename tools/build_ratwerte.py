#!/usr/bin/env python3
"""Stat values for the advisor's comparison (Ratgeber).

The advisor compares a worn item with catalogue candidates. Until now it could
only use the item level, because the finder catalogue carries no stats. This
generator writes them as a separate file that the page loads only when the
player asks for candidates:

    daten/gegenstand-werte.json            lookup with labels and checks
    web/gegenstand-werte.js                window.MQL_GEGENSTAND_WERTE
    web/gegenstand-wertarten-<sprache>.js  window.MQL_WERTARTEN (labels)

Sources and limits:

* Values come from the Companion exporter's ``items-stats.json`` (DAT-derived
  from items.xml, stats.xml and progressions.xml). Its stat keys are the same
  symbolic keys the Companion import writes for a worn item, so both sides of a
  comparison speak one vocabulary — no mapping table, no translation.
* Only items of the finder catalogue (``daten/items.json``) are kept; the
  advisor can only suggest what has a page.
* ``DPS`` is not part of the exporter's stat block. It comes from
  ``daten/items.json`` (``w.dps``) and becomes its own key, because a weapon is
  compared by damage first.
* Scalable items carry the values of their stated item level (``l`` in the
  export), not of the character's effective level: the client gives no stat
  curve, only an item-level curve. The advisor labels that basis instead of
  inventing scaled numbers.
* Direction: nearly every stat is better when higher. Only a few say it in
  their own name (durations, power costs, inductions); they are marked
  ``niedriger`` so the comparison can flip the sign. Percentages are marked
  ``prozent`` from ``_PERCENTAGE`` in the key, plus the one multiplier the
  client labels as percent.

    python3 tools/build_ratwerte.py [--quelle DATEI]

Generated files never enter the repository (see .gitignore).
"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

HIER = Path(__file__).resolve().parents[1]
DATEN = HIER / 'daten'
WEB = HIER / 'web'
SPRACHEN = ('de', 'en', 'fr')

# The exporter's stat export; like build_gegenstaende.py it lives in the iCloud
# archive and is only read, never written.
QUELLE = Path('/Users/adrian/Documents/07_Hobbys/Lotro/Companion-Test/source-exporter'
              '/items-stats-2026-11-08/items-stats.json')

# The client's own label for ARMOUR is untranslated in the export (“Armour”).
# The website names the value the way its item pages do (build_katalogseiten.py).
RUESTUNG = {'de': 'Rüstung', 'en': 'Armour', 'fr': 'Armure'}
DPS_WORT = 'DPS'


def niedriger_besser(key: str) -> bool:
    """A higher number is not always better – the key itself says so."""
    return (key.endswith(('_DURATION', '_POWER_COST', '_INDUCTION',
                          '_WEAR_CHANCE_ON_HIT'))
            or key == 'ALL_SKILL_INDUCTION')


def prozentwert(key: str) -> bool:
    """Percentage values: the key ends in _PERCENTAGE, or the client says so."""
    return key.endswith('_PERCENTAGE') or key == 'TACTICAL_CRITICAL_MULTIPLIER'


def dps_wert(item: dict) -> float | int:
    roh = (item.get('w') or {}).get('dps')
    try:
        wert = float(roh or 0)
    except (TypeError, ValueError):
        return 0
    return round(wert, 1) if wert > 0 else 0


def baue(quelle: Path, items: dict) -> dict:
    """Build the lookup from the exporter's stats and the finder catalogue."""
    roh = json.loads(quelle.read_text(encoding='utf-8'))
    export = roh.get('items') or {}
    beschriftung = roh.get('labels') or {}

    behalten = {}
    # Weapons may carry a DPS value in the catalogue while the stat export has
    # no block for them, so both sides name the ids.
    for ident in sorted(set(export) | set(items)):
        item = items.get(ident)
        if item is None:
            continue
        roh_werte = (export.get(ident) or {}).get('s') or []
        werte = [(str(key), wert) for key, wert in roh_werte
                 if isinstance(wert, (int, float)) and wert]
        dps = dps_wert(item)
        if not werte and not dps:
            continue
        behalten[ident] = (werte, dps, (export.get(ident) or {}).get('l'))

    schluessel = sorted({key for werte, _, _ in behalten.values() for key, _ in werte})
    if any(dps for _, dps, _ in behalten.values()):
        schluessel.append(DPS_WORT)
    index = {key: nummer for nummer, key in enumerate(schluessel)}

    namen = {}
    for sprache in SPRACHEN:
        eigene = beschriftung.get(sprache) or {}
        namen[sprache] = {key: (DPS_WORT if key == DPS_WORT
                                else RUESTUNG[sprache] if key == 'ARMOUR'
                                else eigene.get(key) or key)
                          for key in schluessel}
    for sprache in SPRACHEN:
        fehlend = [key for key, name in namen[sprache].items() if name == key
                   and key not in (DPS_WORT,)]
        if fehlend:
            raise SystemExit('Ohne Beschriftung in %s: %s' % (sprache, ', '.join(fehlend[:5])))

    eintraege = {}
    for ident, (werte, dps, stufe) in behalten.items():
        paare = [[index[key], wert] for key, wert in werte]
        if dps:
            paare.append([index[DPS_WORT], dps])
        paare.sort(key=lambda paar: paar[0])
        eintraege[ident] = [stufe if isinstance(stufe, int) and stufe > 0 else None, paare]

    return {
        'schema': 1,
        'created_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'source': '%s (%s), DPS aus daten/items.json' % (quelle.name, roh.get('manifest', {}).get('created_utc', '?')),
        'note': ('Werte je Gegenstand: [Gegenstandsstufe der Werte, [[Schlüssel-Index, Wert], …]]. '
                 'Skalierende Stücke tragen die Werte ihrer genannten Stufe, nicht der wirksamen.'),
        'keys': schluessel,
        'labels': namen,
        'prozent': [key for key in schluessel if prozentwert(key)],
        'niedriger': [key for key in schluessel if niedriger_besser(key)],
        'items': eintraege,
    }


def schreibe(daten: dict, daten_ziel: Path | None = None,
             web_ziel: Path | None = None) -> None:
    daten_ziel = daten_ziel or DATEN
    web_ziel = web_ziel or WEB
    daten_ziel.mkdir(parents=True, exist_ok=True)
    web_ziel.mkdir(parents=True, exist_ok=True)
    (daten_ziel / 'gegenstand-werte.json').write_text(
        json.dumps(daten, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    kopf = ('/* Generated by tools/build_ratwerte.py. Do not edit by hand. */\n'
            'window.MQL_GEGENSTAND_WERTE = %s;\n')
    (web_ziel / 'gegenstand-werte.js').write_text(
        kopf % json.dumps({'keys': daten['keys'], 'items': daten['items']},
                          ensure_ascii=False, separators=(',', ':')),
        encoding='utf-8')
    for sprache in SPRACHEN:
        inhalt = {'namen': daten['labels'][sprache],
                  'prozent': {key: 1 for key in daten['prozent']},
                  'niedriger': {key: 1 for key in daten['niedriger']}}
        (web_ziel / ('gegenstand-wertarten-%s.js' % sprache)).write_text(
            ('/* Generated by tools/build_ratwerte.py. Do not edit by hand. */\n'
             'window.MQL_WERTARTEN = %s;\n')
            % json.dumps(inhalt, ensure_ascii=False, separators=(',', ':')),
            encoding='utf-8')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--quelle', type=Path, default=QUELLE)
    optionen = parser.parse_args()
    if not optionen.quelle.is_file():
        raise SystemExit('Stat-Export fehlt: %s' % optionen.quelle)
    items_datei = DATEN / 'items.json'
    if not items_datei.is_file():
        raise SystemExit('Katalog fehlt: %s (build_items.py)' % items_datei)
    items = json.loads(items_datei.read_text(encoding='utf-8')).get('items') or {}
    daten = baue(optionen.quelle, items)
    schreibe(daten)
    groesse = (WEB / 'gegenstand-werte.js').stat().st_size
    print('Ratwerte: %d Gegenstände, %d Wertarten, %.1f MB'
          % (len(daten['items']), len(daten['keys']), groesse / (1024 * 1024)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
