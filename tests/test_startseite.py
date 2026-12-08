"""Start page: catalogue numbers keep their labels apart; the hero shows the map.

Old Safari ignored `gap` in flex rows, so "15.118Aufgaben" ran together; the
spacing must survive without flex gap. The hero uses the game's whole
Middle-earth map, faded so every line stays readable, and only where it can be
seen (not on phones).
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / 'web' / 'start.css').read_text()
LIGHT_CSS = (ROOT / 'web' / 'theme-light.css').read_text()


class ZahlenTest(unittest.TestCase):
    def test_labels_are_separated_without_flex_gap(self):
        # The number and its label are separated by the span's margin, not by a
        # second gap inside the link (two gaps would double the space).
        span = CSS.split('.zahlen span {', 1)[1].split('}', 1)[0]
        link = CSS.split('.zahlen a {', 1)[1].split('}', 1)[0]
        self.assertIn('margin-right: 6px', span)
        self.assertNotIn('gap:', link)

    def test_numbers_stay_left_aligned_in_the_hero_column(self):
        # The figures are not centred; they use the same left edge as the text.
        self.assertNotIn('body.landing .zahlen { justify-content: center', CSS)

    def test_both_rules_belong_to_the_row_and_space_is_equal(self):
        # The hero spans the full main width, its content does not: a rule
        # borrowed from the hero was longer than the row's own rule below.
        row = CSS.split('.zahlen {', 1)[1].split('}', 1)[0]
        hero = CSS.split('body.landing .hero {', 1)[1].split('}', 1)[0]
        self.assertIn('border-top: 1px solid var(--rand)', row)
        self.assertIn('border-bottom: 1px solid var(--rand)', row)
        self.assertIn('padding: 20px 0', row)
        self.assertNotIn('border-bottom', hero)

    def test_figures_come_from_the_build(self):
        # The data build writes the counts, the page only formats them; a
        # literal number would go stale with the next catalogue run.
        for lang in ('de', 'en', 'fr'):
            with self.subTest(lang=lang):
                seite = (ROOT / 'php' / 'templates' / 'app' / ('start-%s.twig' % lang)).read_text()
                zeilen = [line for line in seite.splitlines() if 'data-katalogzahl=' in line]
                self.assertEqual(len(zeilen), 7)
                for line in zeilen:
                    self.assertRegex(line, r'data-katalogzahl="[a-z]+">\{\{ zahlen\.[a-z]+ \}\}')

    def test_every_figure_links_to_its_page(self):
        for lang in ('de', 'en', 'fr'):
            with self.subTest(lang=lang):
                seite = (ROOT / 'php' / 'templates' / 'app' / ('start-%s.twig' % lang)).read_text()
                zeilen = [line for line in seite.splitlines() if 'data-katalogzahl=' in line]
                self.assertEqual(len(zeilen), 7)
                for line in zeilen:
                    self.assertRegex(line, r'^\s*<li><a href="/%s/[^"]*"' % lang)


class HeroTest(unittest.TestCase):
    def test_each_language_points_at_its_own_map(self):
        for lang in ('de', 'en', 'fr'):
            with self.subTest(lang=lang):
                seite = (ROOT / 'php' / 'templates' / 'app' / ('start-%s.twig' % lang)).read_text()
                self.assertIn("--hero-bild: url('/karten/%s/268437554.webp')" % lang, seite)
                self.assertTrue((ROOT / 'webp' / lang / '268437554.webp').is_file(), lang)

    def test_map_is_only_shown_where_it_helps(self):
        # The band follows the breakpoint scale (docs/oberflaeche/breakpoints.md):
        # the wide hero starts at 1000 px, the middle band ends at 999.
        self.assertIn('@media (min-width: 1000px)', CSS)
        self.assertIn('@media (min-width: 701px) and (max-width: 999px)', CSS)
        self.assertIn('body.landing .hero::before', CSS)
        # A readable page needs an overlay over the picture.
        self.assertIn('body.landing .hero::after', CSS)
        self.assertIn('linear-gradient(90deg, var(--llb-palette-14110e) 0%', CSS)

    def test_hero_stays_inside_main_content(self):
        hero = CSS.split('body.landing .hero {', 1)[1].split('}', 1)[0]
        self.assertNotIn('margin: 0 -20px', hero)
        self.assertNotIn('margin: 0 -16px', CSS)

    def test_light_theme_uses_a_light_overlay_for_readable_text(self):
        self.assertIn('html[data-theme="light"] body.landing .hero::after', LIGHT_CSS)
        self.assertIn('--llb-palette-rgba-255-253-248-p98', LIGHT_CSS)
        self.assertIn('opacity: .78;', LIGHT_CSS)
        self.assertIn('--llb-palette-rgba-255-253-248-p12) 78%', LIGHT_CSS)
        self.assertIn('--llb-palette-transparent) 100%', LIGHT_CSS)


if __name__ == '__main__':
    unittest.main()
