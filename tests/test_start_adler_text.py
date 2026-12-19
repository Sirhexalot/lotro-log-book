"""Start page Adler feature: image, title, short teaser and the info-page link."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'php' / 'templates' / 'app'
START = (APP / 'start.twig').read_text(encoding='utf-8')
CSS = (ROOT / 'web' / 'start.css').read_text(encoding='utf-8')
ROUTES = {'de': '/de/adler/', 'en': '/en/eagle/', 'fr': '/fr/eagle/'}
WESTGATE = {'de': 'Westtor', 'en': 'Westgate', 'fr': 'porte Ouest'}


def template(lang: str) -> str:
    return (APP / ('start-%s.twig' % lang)).read_text(encoding='utf-8')


def value(lang: str, key: str) -> str:
    match = re.search(r"^\t%s: '((?:[^'\\]|\\.)*)',?$" % re.escape(key),
                      template(lang), re.MULTILINE)
    if not match:
        raise AssertionError('missing %s in start-%s.twig' % (key, lang))
    return match.group(1)


class StartFeatureTest(unittest.TestCase):
    def test_no_inspiration_text_block_on_the_start_page(self):
        self.assertNotIn('start-adler-inspiration', START)
        self.assertNotIn('adlerInspiration', START)
        for lang in ROUTES:
            with self.subTest(lang=lang):
                self.assertNotIn('adlerInspiration', template(lang))
        self.assertNotIn('start-adler-inspiration', CSS)

    def test_feature_is_one_compact_tile_with_image_teaser_and_one_action(self):
        section = START.split('<section class="start-adler"', 1)[1].split('</section>', 1)[0]
        self.assertEqual(section.count('<a '), 1)
        self.assertIn('href="{{ links.adlerInfo }}"', section)
        self.assertNotIn('links.adler3d', section)
        self.assertIn('src="/start-bilder/adler-start.webp"', section)
        self.assertIn('width="1200" height="675"', section)
        self.assertIn('<h2 id="adler-titel">{{ start.adlerTitel }}</h2>', section)
        self.assertIn('<p>{{ start.adlerText }}</p>', section)
        self.assertIn('{{ start.adlerAktion }}', section)
        self.assertEqual(section.count('<div class="start-adler-text">'), 1)
        self.assertNotIn('<div class="start-adler-inspiration', section)

    def test_each_language_links_to_its_localized_info_page(self):
        for lang in ROUTES:
            with self.subTest(lang=lang):
                self.assertRegex(template(lang),
                                 r"adlerInfo: '%s'" % re.escape(ROUTES[lang]))
                teaser = value(lang, 'adlerText')
                self.assertIn('Bree', teaser)
                self.assertIn(WESTGATE[lang], teaser)
                self.assertTrue(value(lang, 'adlerAktion'))
                self.assertTrue(value(lang, 'adlerTitel'))
                self.assertEqual(value(lang, 'adlerTitel'), {
                    'de': 'Flieg wie ein Adler durch Mittelerde.',
                    'en': 'Fly like an eagle through Middle-earth.',
                    'fr': 'Envolez-vous comme un aigle à travers la Terre du Milieu.',
                }[lang])

    def test_world_card_uses_the_info_page_link(self):
        card = START.split('<h3>{{ start.world }}</h3>', 1)[1].split('</article>', 1)[0]
        self.assertIn('href="{{ links.adlerInfo }}"', card)
        self.assertIn('{{ start.adlerWeltLink }}', card)
        self.assertEqual(card.count('links.adlerInfo'), 1)
        self.assertNotIn('links.adler3d', START)


if __name__ == '__main__':
    unittest.main()
