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
APP = ROOT / 'php' / 'templates' / 'app'
START = (APP / 'start.twig').read_text()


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
        zeilen = [line for line in START.splitlines() if 'data-katalogzahl=' in line]
        self.assertEqual(len(zeilen), 7)
        for line in zeilen:
            self.assertRegex(line, r'data-katalogzahl="[a-z]+">\{\{ zahlen\.[a-z]+ \}\}')

    def test_every_figure_links_to_its_page(self):
        for lang in ('de', 'en', 'fr'):
            with self.subTest(lang=lang):
                seite = (APP / ('start-%s.twig' % lang)).read_text()
                for target in ('map', 'deeds', 'items', 'recipes', 'titles', 'virtues', 'travel'):
                    self.assertIn(f'href="{{{{ links.{target} }}}}"><span data-katalogzahl=', START)
                    self.assertRegex(seite, rf"\b{target}: '/{lang}/[^']+'")

    def test_mounts_keep_their_entry_and_announcement(self):
        # The achievements card names the mounts for good; the news item links
        # straight to the catalogue segment of its language.
        self.assertIn('href="{{ links.mounts }}"', START)
        for lang, segment in (('de', 'reittier'), ('en', 'mount'), ('fr', 'monture')):
            with self.subTest(lang=lang):
                seite = (APP / ('start-%s.twig' % lang)).read_text()
                self.assertRegex(seite, rf"mounts: '/{lang}/{segment}/'")
                self.assertIn('url: links.mounts', seite)
                self.assertIn("date: '2026-12-09'", seite)


class HeroTest(unittest.TestCase):
    def test_each_language_points_at_its_own_map(self):
        self.assertIn("--hero-bild: url('/karten/{{ lang }}/268437554.webp')", START)
        for lang in ('de', 'en', 'fr'):
            with self.subTest(lang=lang):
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


class BeliebtTest(unittest.TestCase):
    """The "most opened" block sits between the news and the extras.

    It comes from the monthly counter (`llb_aufrufe`), so the page shows names
    and links only: a number would look like a visitor count and would go stale
    between two releases.
    """

    def test_block_sits_between_the_news_and_the_extras(self):
        neu = START.index('class="neuigkeiten"')
        beliebt = START.index('class="beliebt"')
        extras = START.index('class="start-extras"')
        self.assertLess(neu, beliebt)
        self.assertLess(beliebt, extras)

    def test_block_is_left_out_when_the_counter_cannot_answer(self):
        abschnitt = START.split('{% if beliebt %}', 1)[1].split('{% endif %}', 1)[0]
        self.assertIn('class="beliebt"', abschnitt)
        self.assertIn('{% for gruppe in beliebt %}', abschnitt)

    def test_four_groups_with_rank_boxes_and_no_numbers(self):
        abschnitt = START.split('{% if beliebt %}', 1)[1].split('{% endif %}', 1)[0]
        self.assertIn('{{ start[gruppe.titel] }}', abschnitt)
        self.assertIn('{{ loop.index }}', abschnitt)
        self.assertIn('{{ eintrag.name }}', abschnitt)
        self.assertIn('href="{{ eintrag.url }}"', abschnitt)
        self.assertNotIn('zahl', abschnitt)

    def test_every_language_names_the_block_and_its_groups(self):
        for lang in ('de', 'en', 'fr'):
            with self.subTest(lang=lang):
                seite = (APP / ('start-%s.twig' % lang)).read_text()
                for key in ('beliebt', 'landscapes', 'items', 'quests', 'deeds'):
                    self.assertRegex(seite, r"\b%s: '[^']+'" % key)

    def test_the_block_carries_no_explanatory_line(self):
        # Heading, rank boxes and links only: no sentence under the heading.
        self.assertNotIn('beliebt-stand', START)
        self.assertNotIn('Seit Beginn der Aufzeichnung', START)
        self.assertNotIn('beliebt-stand', CSS)
        for lang in ('de', 'en', 'fr'):
            with self.subTest(lang=lang):
                self.assertNotIn('beliebtSeit',
                                 (APP / ('start-%s.twig' % lang)).read_text())

    def test_styles_follow_the_start_page_sections(self):
        # The block belongs to the landing rhythm, not beside it.
        self.assertIn('main > :is(.familien, .beliebt, .neuigkeiten, .start-extras)',
                      CSS)
        self.assertIn('grid-template-columns: repeat(auto-fit, minmax(min(100%, 14rem), 1fr))',
                      CSS)
        # The whole name is the link, so the anchor is the box.
        box = CSS.split('.beliebt-gruppe a {', 1)[1].split('}', 1)[0]
        self.assertIn('display: grid', box)
        self.assertIn('background: var(--fläche-hell)', box)
        self.assertNotIn('text-decoration: underline', box)


if __name__ == '__main__':
    unittest.main()
