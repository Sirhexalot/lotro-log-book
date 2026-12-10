#!/usr/bin/env python3
"""Compare the finder filters: published site against the preview, in a browser.

The finder pages fill their filter with JavaScript, so the HTML alone does not
show it. This tool loads each page in Chromium, reads every filter group with
its subgroups and options, and compares live with the preview: groups, options
and the result count.

    ~/.cache/llb-pw/bin/python tools/filter_vergleich_finder.py
    ~/.cache/llb-pw/bin/python tools/filter_vergleich_finder.py --lokal http://127.0.0.1:8818

Playwright is not a dependency of the website; the tool needs it installed in
some interpreter (the project keeps one under `~/.cache/llb-pw`) and says so
when it is missing. Only the German pages are compared.
"""
from __future__ import annotations

import argparse
import re

LIVE = 'https://llb.sirhexalot.de'
LOKAL = 'http://127.0.0.1:8817'

SEITEN = [
    ('Aufgaben', '/de/finden/'),
    ('Taten', '/de/finden/taten/'),
    ('Tatenindex', '/de/tat/'),
    ('Gegenstände', '/de/gegenstandssuche/'),
    ('Rezepte', '/de/handwerk/rezepte/'),
    ('Belohnungen', '/de/belohnungen/'),
]

LESEN = """
() => {
  const saeubere = (t) => (t || '').replace(/\\s+/g, ' ').trim();
  const gruppen = [];
  document.querySelectorAll('details.filter-group').forEach(g => {
    const kopf = saeubere((g.querySelector(':scope > summary') || {}).innerText);
    const zweige = [];
    g.querySelectorAll('details.filter-branch').forEach(b => {
      const bk = saeubere((b.querySelector(':scope > summary') || {}).innerText);
      const optionen = [...b.querySelectorAll('input[type=checkbox]')].map(i => {
        const lab = i.closest('label');
        return saeubere(lab ? lab.innerText : (i.value || ''));
      });
      if (optionen.length) zweige.push({name: bk, optionen});
    });
    const direkt = [...g.querySelectorAll('input[type=checkbox]')]
      .filter(i => !i.closest('details.filter-branch'))
      .map(i => saeubere(i.closest('label') ? i.closest('label').innerText : (i.value || '')));
    gruppen.push({name: kopf, zweige, direkt});
  });
  const stand = document.querySelector('#gs-stand, .filter-count, [role=status]');
  return {gruppen, stand: saeubere(stand ? stand.innerText : '')};
}
"""


def zahl(text: str) -> tuple[str, str]:
    """'Eriador 1.037' -> ('Eriador', '1.037'); no number stays empty."""
    text = text.strip()
    treffer = re.match(r'^(.*?)[\s\u00a0]+([\d][\d.,]*)$', text)
    if treffer and len(treffer.group(1).strip()) > 1:
        return treffer.group(1).strip(), treffer.group(2)
    return text, ''


def sammle(daten: dict) -> dict[str, tuple[dict[str, str], list[str]]]:
    """groups -> ({option: count}, [subgroup names])"""
    ergebnis = {}
    for gruppe in daten['gruppen']:
        name = gruppe['name'] or '(ohne Namen)'
        werte, zweige = {}, []
        for zweig in gruppe['zweige']:
            zweige.append(zweig['name'])
            for option in zweig['optionen']:
                beschriftung, stand = zahl(option)
                werte[beschriftung] = stand
        for option in gruppe['direkt']:
            beschriftung, stand = zahl(option)
            werte[beschriftung] = stand
        ergebnis[name] = (werte, zweige)
    return ergebnis


def vergleiche(name: str, pfad: str, browser, live: str, lokal: str) -> int:
    seite = browser.new_page()
    try:
        first = lese(seite, live + pfad)
        second = lese(seite, lokal + pfad)
    except Exception as ausnahme:  # noqa: BLE001
        print('%s: nicht lesbar: %s' % (pfad, ausnahme))
        return 1
    finally:
        seite.close()

    fehler = 0
    print('\n%s  (%s)' % (name, pfad))
    print('  Trefferzahl live: %r  lokal: %r'
          % (first['stand'][:40], second['stand'][:40]))
    a, b = sammle(first), sammle(second)
    print('  Gruppen live %d, lokal %d' % (len(a), len(b)))
    for gruppe in list(a) + [g for g in b if g not in a]:
        if gruppe not in b:
            print('  NUR LIVE: Gruppe %s (%d Optionen)' % (gruppe, len(a[gruppe][0])))
            fehler += 1
            continue
        if gruppe not in a:
            print('  NUR LOKAL: Gruppe %s (%d Optionen)' % (gruppe, len(b[gruppe][0])))
            continue
        wa, za = a[gruppe]
        wb, zb = b[gruppe]
        nur_live = sorted(set(wa) - set(wb))
        nur_lokal = sorted(set(wb) - set(wa))
        anders = [(k, wa[k], wb[k]) for k in wa
                  if k in wb and wa[k] and wb[k] and wa[k] != wb[k]]
        stand = 'gleich' if not nur_live and not nur_lokal and not anders else 'ABWEICHUNG'
        print('  %-32s %3d/%3d Optionen, %2d/%2d Untergruppen  %s'
              % (gruppe, len(wa), len(wb), len(za), len(zb), stand))
        if nur_live:
            fehler += 1
            print('      nur live: %s' % ', '.join(nur_live[:8]))
        if nur_lokal:
            print('      nur lokal: %s' % ', '.join(nur_lokal[:8]))
        for k, x, y in anders[:5]:
            print('      Zahl %s: live %s, lokal %s' % (k, x, y))
        if len(anders) > 5:
            print('      … %d weitere Zahlen' % (len(anders) - 5))
    return fehler


def lese(seite, adresse: str) -> dict:
    seite.goto(adresse, wait_until='networkidle', timeout=120000)
    seite.wait_for_timeout(4000)
    return seite.evaluate(LESEN)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--live', default=LIVE, help='published site')
    parser.add_argument('--lokal', default=LOKAL, help='preview server')
    args = parser.parse_args()
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print('Playwright fehlt. Einmalig einrichten:\n'
              '    python3 -m venv ~/.cache/llb-pw\n'
              '    ~/.cache/llb-pw/bin/pip install playwright\n'
              '    ~/.cache/llb-pw/bin/python -m playwright install chromium',
              file=__import__('sys').stderr)
        return 2
    fehler = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for name, pfad in SEITEN:
            fehler += vergleiche(name, pfad, browser, args.live, args.lokal)
        browser.close()
    print('\nSeiten mit Abweichung: %d von %d' % (fehler, len(SEITEN)))
    return 1 if fehler else 0


if __name__ == '__main__':
    raise SystemExit(main())
