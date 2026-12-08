"""One spacing scale for every stylesheet.

`padding`, `margin` and `gap` use 0, 1, 2, 4, 6, 8, 10, 12, 16, 20, 24, 32,
40, 48 or 64 px. Anything else is drift: 3, 5, 7, 9, 13, 14 or 18 px only look
right next to their one page and never line up with the next component.

The check reads every `web/*.css`. A declaration that wraps its value in
`var()`, `calc()`, `clamp()`, `min()` or `max()` is not judged here: the
computed value is not visible in the source.

`tests/abstaende-baseline.json` freezes the stock of 08.12.2026. A file may keep
the number recorded there but must not add another off-scale value; a cleanup
lowers its number in the same commit. `python3 tests/test_abstaende.py --neu`
rewrites the baseline after such a cleanup, `--liste` prints the findings.
"""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / 'web'
BASELINE = Path(__file__).resolve().parent / 'abstaende-baseline.json'
SKALA = {0, 1, 2, 4, 6, 8, 10, 12, 16, 20, 24, 32, 40, 48, 64}
DEKLARATION = re.compile(
    r'(?:^|[;{])\s*(?P<art>padding|margin|gap)'
    r'(?:-(?:top|right|bottom|left|inline|block|inline-start|inline-end|block-start|block-end))?'
    r'\s*:\s*(?P<wert>[^;}]+)',
    re.MULTILINE,
)
PX = re.compile(r'(?<![-\w.])(\d+)px')
NICHT_PRUEFBAR = re.compile(r'\b(?:var|calc|clamp|min|max)\(')


def verstoesse(text: str) -> list[tuple[str, int]]:
    """Every off-scale px value in a spacing declaration."""
    treffer: list[tuple[str, int]] = []
    for treffer_regel in DEKLARATION.finditer(text):
        wert = treffer_regel.group('wert')
        if NICHT_PRUEFBAR.search(wert):
            continue
        for px in PX.findall(wert):
            if int(px) not in SKALA:
                treffer.append((treffer_regel.group('art'), int(px)))
    return treffer


def zaehle() -> dict[str, int]:
    return {
        datei.name: len(verstoesse(datei.read_text(encoding='utf-8')))
        for datei in sorted(WEB.glob('*.css'))
    }


def baseline() -> dict[str, int]:
    daten = json.loads(BASELINE.read_text(encoding='utf-8'))
    return {k: int(v) for k, v in daten.get('dateien', {}).items()}


class Abstaende(unittest.TestCase):
    def test_keine_neuen_abweichungen(self) -> None:
        soll = baseline()
        ist = {name: anzahl for name, anzahl in zaehle().items() if anzahl}
        neu = {name: (soll.get(name, 0), anzahl) for name, anzahl in ist.items() if anzahl > soll.get(name, 0)}
        self.assertEqual(
            neu, {},
            'Abstand außerhalb der Skala hinzugekommen (Datei: bisherige Werte → jetzt). '
            'Skala: 0, 1, 2, 4, 6, 8, 10, 12, 16, 20, 24, 32, 40, 48, 64 px – '
            'oder var(--abstand-*).',
        )

    def test_skala_tokens(self) -> None:
        gemeinsam = (WEB / 'gemeinsam.css').read_text(encoding='utf-8')
        fehlend = sorted(px for px in SKALA if px and f'--abstand-{px}:' not in gemeinsam)
        self.assertEqual(fehlend, [], 'Skala-Token fehlt in web/gemeinsam.css')

    def test_erkennt_abweichung(self) -> None:
        self.assertEqual(verstoesse('a{padding:7px 8px}'), [('padding', 7)])
        self.assertEqual(verstoesse('a{padding:calc(4px + 3px)}'), [])
        self.assertEqual(verstoesse('a{gap:var(--abstand-24)}'), [])

    def test_baseline_kennt_jede_datei(self) -> None:
        soll = baseline()
        ist = zaehle()
        unbekannt = sorted(name for name, anzahl in ist.items() if anzahl and name not in soll)
        self.assertEqual(unbekannt, [], 'Neue Datei mit Abweichungen: in abstaende-baseline.json aufnehmen')


def main() -> int:
    if '--neu' in sys.argv:
        ist = {name: anzahl for name, anzahl in zaehle().items() if anzahl}
        BASELINE.write_text(
            json.dumps({
                'hinweis': 'Bestand vom 08.12.2026. Zahl darf nur sinken; --neu schreibt sie fort.',
                'dateien': ist,
            }, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
        )
        print(f'{len(ist)} Dateien, {sum(ist.values())} Abweichungen in {BASELINE.name} geschrieben')
        return 0
    if '--liste' in sys.argv:
        for datei in sorted(WEB.glob('*.css')):
            treffer = verstoesse(datei.read_text(encoding='utf-8'))
            if treffer:
                werte = ', '.join(f'{art}:{px}px' for art, px in treffer)
                print(f'{datei.name}: {werte}')
        return 0
    unittest.main(argv=[sys.argv[0]], verbosity=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
