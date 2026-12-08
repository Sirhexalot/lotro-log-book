"""One breakpoint scale for the components.

The stylesheets grew eighteen almost identical phone values (600, 640, 641,
720, 760, 768 …). A value now belongs to one of three groups, and the test
refuses anything else:

- **component scale**: 700, 900, 1000, 1200, 1400 (with 701/901/999 as the
  upper bounds of a band, not as separate steps),
- **shell widths**: 768 and 992 set `--huelle` (720/960 px). They stay on their
  own axis: pulling them onto 700/900 would give a 720-px window a 720-px shell
  plus padding,
- **single cases** with a reason: 359 (narrowest map bar), 420 (advisor
  column), 520 (adventure legend).

The test reads every `@media` condition in `web/*.css`. A new value needs an
entry here and a reason in `docs/oberflaeche/breakpoints.md`.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / 'web'

MEDIA = re.compile(r'@media([^{]*)\{')
PX = re.compile(r'(\d+)px')

ERLAUBT = {
    359: 'schmalste Kartenleiste',
    420: 'Ratgeber-Spalte',
    520: 'Abenteuer-Legende',
    700: 'Telefon/Tablet — Komponenten',
    701: 'Obergrenze eines Bandes ab 700',
    768: 'Hülle: 720 px Inhaltsbreite',
    900: 'kompakter Desktop — Komponenten',
    901: 'Obergrenze eines Bandes ab 900',
    992: 'Hülle: 960 px Inhaltsbreite',
    999: 'Obergrenze des Startseiten-Bandes',
    1000: 'Desktop — Komponenten',
    1200: 'breit — Komponenten',
    1400: 'Hülle: 1320 px',
}
KOMPONENTEN = (700, 900, 1000, 1200, 1400)


def werte() -> dict[int, list[str]]:
    """Every px value in a media condition, with the files that use it."""
    gefunden: dict[int, set[str]] = {}
    for datei in sorted(WEB.glob('*.css')):
        for treffer in MEDIA.finditer(datei.read_text(encoding='utf-8')):
            for px in PX.findall(treffer.group(1)):
                gefunden.setdefault(int(px), set()).add(datei.name)
    return {px: sorted(dateien) for px, dateien in gefunden.items()}


class Breakpoints(unittest.TestCase):
    def test_only_the_documented_values(self):
        unbekannt = {px: dateien for px, dateien in werte().items() if px not in ERLAUBT}
        self.assertEqual(unbekannt, {}, 'Media-Query-Wert ohne Eintrag in ERLAUBT '
                         '(docs/oberflaeche/breakpoints.md)')

    def test_component_scale_is_complete(self):
        vorhanden = set(werte())
        fehlend = [px for px in KOMPONENTEN if px not in vorhanden]
        self.assertEqual(fehlend, [], 'Komponenten-Breakpoint fehlt im CSS')

    def test_shell_axis_stays(self):
        huelle = (WEB / 'gemeinsam.css').read_text(encoding='utf-8')
        for px in (768, 992, 1200, 1400):
            self.assertIn('min-width: %dpx' % px, huelle,
                          'Hüllen-Breite %d fehlt in gemeinsam.css' % px)

    def test_no_old_phone_value_remains(self):
        alt = {600, 640, 641, 720, 760, 980, 1099, 1100, 1240}
        self.assertEqual(sorted(alt & set(werte())), [], 'alter Breakpoint geblieben')


if __name__ == '__main__':
    unittest.main()