#!/usr/bin/env python3
"""Trager-Voraussetzungen eines Gegenstands, aus dem neutralen Item-Katalog.

Eine Quelle, eine Form: `min_level`, `required_class`, `required_race`,
`armour_type`, `weapon_type`, weitere Voraussetzung und Skalierung stehen in
`items-meta.json` (lotro-dat-exporter). Wer sie braucht – Gegenstandssuche,
Katalog, Belohnungen, Rezepte, Sätze, Instanzbeute – holt sie hier, statt die
Datei erneut zu deuten.

    from tools.gegenstand_anforderungen import lade
    req = lade(ITEM_META)['70052A0F']
    # {'ml': 120, 'wt': 'CROSSBOW', 'sc': 1}

Kurze Schlüssel, weil dieselbe Form im Browser an jeder Gegenstandszeile hängt:
`ml` Mindeststufe, `rk` Klassenbindung (mit `;` getrennt), `rr` Volksbindung,
`at` Rüstungsart, `wt` Waffenart, `ex` weitere Voraussetzung, `sc` skalierbar.
Fehlt ein Schlüssel, gilt die Voraussetzung als nicht vorhanden.
"""
from __future__ import annotations

import json
from pathlib import Path

# Diese Felder sperren einen Gegenstand zusätzlich, ohne dass der Client sagt,
# welche Stufe, Fraktion oder Tugend dahintersteht. Mehr als "prüfen" geht
# daraus nicht hervor.
WEITERE = ('required_effect', 'required_faction', 'required_glory_rank',
           'required_profession', 'required_trait')

_ZWISCHENSPEICHER: dict[str, dict[str, dict]] = {}


def lade(pfad: Path) -> dict[str, dict]:
    """id (8 Hexziffern) -> Voraussetzungen. Leer, wenn der Katalog fehlt."""
    schluessel = str(pfad)
    if schluessel in _ZWISCHENSPEICHER:
        return _ZWISCHENSPEICHER[schluessel]
    ergebnis: dict[str, dict] = {}
    if not pfad.is_file():
        _ZWISCHENSPEICHER[schluessel] = ergebnis
        return ergebnis
    for eintrag in json.loads(pfad.read_text(encoding='utf-8')).get('items') or []:
        ident = '%08X' % eintrag['id']
        req: dict = {}
        stufe = eintrag.get('min_level') or 0
        if stufe > 0:
            req['ml'] = stufe
        for feld, kurz in (('required_class', 'rk'), ('required_race', 'rr'),
                           ('armour_type', 'at'), ('weapon_type', 'wt')):
            wert = (eintrag.get(feld) or '').strip()
            if wert:
                req[kurz] = wert
        if any(eintrag.get(feld) for feld in WEITERE):
            req['ex'] = 1
        if eintrag.get('scaling'):
            req['sc'] = 1
        ergebnis[ident] = req
    _ZWISCHENSPEICHER[schluessel] = ergebnis
    return ergebnis
