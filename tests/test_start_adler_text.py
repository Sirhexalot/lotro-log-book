"""Start page: Adler inspiration text and the World-card 3D link.

The inspiration lives in the start templates, not in a new dictionary. On /en/
the original wording is pinned word for word; DE and FR carry their own
translations in the same paragraph structure. The World card links the new
localized 3D route only while Adler is active on loopback.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'php' / 'templates' / 'app'
START = (APP / 'start.twig').read_text(encoding='utf-8')
CSS = (ROOT / 'web' / 'start.css').read_text(encoding='utf-8')

EN_HEADING = 'Fly like an eagle through Middle-earth.'
EN_PARAGRAPHS = [
    'Ever wanted to fly over LOTRO and see what the world looks like from up there? '
    'That’s the idea behind Adler, a 3D viewer I built for LOTRO Log Book. You can fly '
    'over places you know by heart and spot things you might never have come across on foot.',
    'I’ve had a lot of fun building it, and there’s a first version for you to try. It’s '
    'still early: NPCs and animals are missing, so Middle-earth is a little quieter than usual.',
    'Next up are ground vegetation, animations, the sky, and getting it all to run more '
    'smoothly. And then there’s the question I haven’t answered yet: what does flying look '
    'like indoors? Moria alone should keep me busy for a while.',
    'If you give it a go, I’d love to hear where you flew first and what you noticed. '
    'And if you’d like to help build it, drop me a message.',
    'Have fun flying!',
]

ROUTES = {'de': '/de/adler/3d/', 'en': '/en/eagle/3d/', 'fr': '/fr/eagle/3d/'}
LABELS = {'de': 'Adler 3D', 'en': 'Eagle 3D', 'fr': 'Aigle 3D'}


def template(lang: str) -> str:
    return (APP / ('start-%s.twig' % lang)).read_text(encoding='utf-8')


def value(lang: str, key: str) -> str:
    match = re.search(r"^\t%s: '((?:[^'\\]|\\.)*)',?$" % re.escape(key),
                      template(lang), re.MULTILINE)
    if not match:
        raise AssertionError('missing %s in start-%s.twig' % (key, lang))
    return match.group(1)


def paragraphs(lang: str) -> list[str]:
    text = template(lang)
    block = text.split('\tadlerInspiration: [', 1)[1].split('\n\t],', 1)[0]
    return re.findall(r"^\t\t'((?:[^'\\]|\\.)*)'[,]?$", block, re.MULTILINE)


class InspirationTextTest(unittest.TestCase):
    def test_english_original_is_word_for_word(self):
        self.assertEqual(value('en', 'adlerTitel'), EN_HEADING)
        self.assertEqual(paragraphs('en'), EN_PARAGRAPHS)

    def test_every_language_has_the_same_paragraph_structure(self):
        for lang in ('de', 'en', 'fr'):
            with self.subTest(lang=lang):
                absaetze = paragraphs(lang)
                self.assertEqual(len(absaetze), len(EN_PARAGRAPHS))
                self.assertTrue(all(len(p) > 5 for p in absaetze))
                self.assertEqual(value(lang, 'adlerWeltLink'), LABELS[lang])
                self.assertRegex(template(lang),
                                 r"adler3d: '%s'" % re.escape(ROUTES[lang]))
                self.assertNotIn('%s:', value(lang, 'adlerTitel'))

    def test_german_and_french_are_independent_translations(self):
        for lang in ('de', 'fr'):
            with self.subTest(lang=lang):
                absaetze = paragraphs(lang)
                self.assertNotEqual(absaetze, EN_PARAGRAPHS)
                for english, translated in zip(EN_PARAGRAPHS, absaetze):
                    self.assertNotEqual(english, translated)
                self.assertNotEqual(value(lang, 'adlerTitel'), EN_HEADING)
        self.assertEqual(paragraphs('de')[-1], 'Viel Spaß beim Fliegen!')
        self.assertEqual(paragraphs('fr')[-1], 'Bon vol !')
        self.assertIn('LOTRO', paragraphs('de')[0])
        self.assertIn('LOTRO', paragraphs('fr')[0])

    def test_inspiration_stands_after_the_feature_and_not_a_repeated_heading(self):
        adler = START.index('<section class="start-adler"')
        inspiration = START.index('class="start-adler-inspiration llb-flaeche"')
        familien = START.index('<section class="familien"')
        self.assertLess(adler, inspiration)
        self.assertLess(inspiration, familien)
        block = START.split('class="start-adler-inspiration llb-flaeche"', 1)[1].split(
            '</div>\n\t</div>', 1)[0]
        self.assertNotIn('<h2', block)
        self.assertNotIn('<h3', block)
        self.assertIn('{% for absatz in start.adlerInspiration %}', block)
        self.assertIn('<p>{{ absatz }}</p>', block)
        before = START[:inspiration]
        self.assertRegex(before, r'\{% if adler\.aktiv %\}\s*<div\s*$',
                         'inspiration must be guarded by adler.aktiv')

    def test_feature_keeps_one_action_and_its_image(self):
        section = START.split('<section class="start-adler"', 1)[1].split('</section>', 1)[0]
        self.assertEqual(section.count('<a '), 1)
        self.assertIn('href="{{ adler.bruchtal }}"', section)
        self.assertIn('target="_blank" rel="noopener"', section)
        self.assertIn('src="/start-bilder/adler-start.webp"', section)
        self.assertIn('width="1200" height="675"', section)
        self.assertIn('alt="{{ start.adlerAlt }}"', section)
        self.assertIn('<h2 id="adler-titel">{{ start.adlerTitel }}</h2>', section)

    def test_styles_keep_a_calm_reading_measure(self):
        self.assertIn('.start-adler-inspiration-text {', CSS)
        rule = CSS.split('.start-adler-inspiration-text {', 1)[1].split('}', 1)[0]
        self.assertIn('max-width: 68ch', rule)
        self.assertIn('padding: 16px 20px', CSS.split('.start-adler-inspiration {', 1)[1].split('}', 1)[0])
        self.assertIn('.start-adler-inspiration p:last-child', CSS)


class WorldLinkTest(unittest.TestCase):
    def world_card(self) -> str:
        card = START.split('<h3>{{ start.world }}</h3>', 1)[1].split('</article>', 1)[0]
        return card

    def test_world_card_links_the_localized_3d_route(self):
        card = self.world_card()
        self.assertIn('{% if adler.aktiv %}', card)
        self.assertIn('<a href="{{ links.adler3d }}" target="_blank" rel="noopener"',
                      card)
        self.assertIn('{{ start.adlerWeltLink }}', card)
        for lang in ('de', 'en', 'fr'):
            with self.subTest(lang=lang):
                self.assertNotIn("'%s'" % ROUTES[lang].strip('/'), START)
                self.assertIn("adler3d: '%s'" % ROUTES[lang], template(lang))

    def test_link_is_inside_the_world_card_list_only(self):
        card = self.world_card()
        self.assertEqual(card.count('adler3d'), 1)
        self.assertEqual(card.count('start.adlerWeltLink'), 1)
        body = START.split('{% endif %}', 1)[1]
        self.assertNotIn('links.adler3d', body.split('<section class="familien"', 1)[0])
        self.assertNotIn('adler.allgemein', START)


if __name__ == '__main__':
    unittest.main()
