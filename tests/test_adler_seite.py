"""Adler landing page: one unified hero with slider, copy and Bree Westgate CTA."""
from __future__ import annotations

import json
import struct
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = (ROOT / 'php' / 'templates' / 'app' / 'adler.twig').read_text(encoding='utf-8')
CSS = (ROOT / 'web' / 'adler.css').read_text(encoding='utf-8')
SCRIPT = (ROOT / 'web' / 'adler.js').read_text(encoding='utf-8')
PAGE = (ROOT / 'php' / 'src' / 'Page.php').read_text(encoding='utf-8')
BILDER = {
    'adler-bree.webp': (1600, 900),
    'adler-bruchtal.webp': (1600, 1000),
    'adler-isengart.webp': (1600, 1000),
    'adler-forochel.webp': (1600, 900),
}
ROUTES = {'de': '/de/adler/3d/eriador/bree-land/bree/',
          'en': '/en/eagle/3d/eriador/bree-land/bree/',
          'fr': '/fr/eagle/3d/eriador/bree-land/bree/'}
WESTGATE = {'de': 'Westtor', 'en': 'Westgate', 'fr': 'porte Ouest'}

TEXTS = {lang: json.loads((ROOT / 'i18n' / (lang + '.json')).read_text(encoding='utf-8'))['texte']
         for lang in ROUTES}


def webp_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if data[:4] != b'RIFF' or data[8:12] != b'WEBP':
        raise AssertionError('not a WebP file: ' + str(path))
    chunk = data[12:16]
    if chunk == b'VP8X':
        return (1 + int.from_bytes(data[24:27], 'little'),
                1 + int.from_bytes(data[27:30], 'little'))
    if chunk == b'VP8 ':
        width, height = struct.unpack('<HH', data[26:30])
        return width & 0x3fff, height & 0x3fff
    if chunk == b'VP8L':
        bits = int.from_bytes(data[21:25], 'little')
        return (bits & 0x3fff) + 1, ((bits >> 14) & 0x3fff) + 1
    raise AssertionError('unknown WebP chunk ' + repr(chunk))


class AdlersSeiteTest(unittest.TestCase):
    def test_slider_images_are_wide_compressed_webp_assets(self):
        for name, expected in BILDER.items():
            with self.subTest(image=name):
                image = ROOT / 'web' / 'start-bilder' / name
                self.assertTrue(image.is_file(), 'missing slide image: ' + name)
                self.assertEqual(webp_size(image), expected)
                self.assertLess(image.stat().st_size, 400_000)
                self.assertIn('src="/start-bilder/' + name + '"', TEMPLATE)

    def test_one_block_with_slider_and_inline_text_no_second_box(self):
        self.assertEqual(TEMPLATE.count('llb-flaeche'), 1)
        self.assertNotIn('adler-geschichte llb-flaeche', TEMPLATE)
        self.assertIn('class="adler-hero llb-flaeche"', TEMPLATE)
        self.assertIn('class="adler-slider" data-adler-slider', TEMPLATE)
        self.assertIn('class="adler-hero-text"', TEMPLATE)
        self.assertEqual(TEMPLATE.count('class="adler-slide"'), 4)
        self.assertEqual(TEMPLATE.count('data-adler-punkt="'), 4)
        self.assertIn('data-adler-zurueck', TEMPLATE)
        self.assertIn('data-adler-weiter', TEMPLATE)
        self.assertIn('<figcaption>', TEMPLATE)
        self.assertIn('aria-roledescription="carousel"', TEMPLATE)

    def test_first_slide_loads_eagerly_others_lazy_with_dimensions(self):
        self.assertIn('fetchpriority="high"', TEMPLATE)
        self.assertEqual(TEMPLATE.count('loading="lazy"'), 3)
        self.assertEqual(TEMPLATE.count('decoding="async"'), 4)
        for width in ('width="1600"',):
            self.assertIn(width, TEMPLATE)
        for height in ('height="900"', 'height="1000"'):
            self.assertIn(height, TEMPLATE)

    def test_2d_map_link_is_gone_and_cta_uses_bree_3d_route(self):
        self.assertNotIn('adler-karten-link', TEMPLATE)
        self.assertNotIn('links.map', TEMPLATE)
        self.assertNotIn('2D-Karte', TEMPLATE)
        self.assertNotIn("'map' =>", PAGE.split("$page === 'adler'", 1)[1].split('}', 1)[0])
        self.assertIn("'adler3d' => $this->catalogue->appRoute($lang, 'adler') . '3d/eriador/bree-land/bree/'", PAGE)
        self.assertIn('href="{{ links.adler3d }}"', TEMPLATE)
        self.assertIn('target="_blank" rel="noopener"', TEMPLATE)

    def test_copy_is_compact_first_person_and_mentions_bree_westgate(self):
        for lang in ROUTES:
            with self.subTest(lang=lang):
                texte = TEXTS[lang]
                for key in ('app.adler_titel', 'app.adler_intro', 'app.adler_fliegen',
                            'app.adler_desktop_hinweis', 'app.adler_entdecken_text',
                            'app.adler_geschichte_2', 'app.adler_geschichte_3',
                            'app.adler_bild_alt', 'app.adler_bild_alt_rivendell',
                            'app.adler_bild_alt_isengard', 'app.adler_bild_alt_forochel',
                            'app.adler_slider_vorher', 'app.adler_slider_nachher'):
                    self.assertTrue(texte.get(key), key + ' missing in ' + lang)
                self.assertIn('Bree', texte['app.adler_intro'])
                self.assertIn(WESTGATE[lang], texte['app.adler_intro'])
                self.assertIn(WESTGATE[lang], texte['app.adler_fliegen'])
                self.assertIn('Moria', texte['app.adler_geschichte_2'])
                self.assertEqual(texte['app.adler_titel'], {
                    'de': 'Flieg wie ein Adler durch Mittelerde.',
                    'en': 'Fly like an eagle through Middle-earth.',
                    'fr': 'Envolez-vous comme un aigle à travers la Terre du Milieu.',
                }[lang])
        self.assertIn('dir ', TEXTS['de']['app.adler_intro'])
        self.assertIn('vous ', TEXTS['fr']['app.adler_intro'])
        self.assertIn('I ', TEXTS['en']['app.adler_entdecken_text'])
        self.assertIn('Ich ', TEXTS['de']['app.adler_entdecken_text'])
        self.assertIn('J’ai ', TEXTS['fr']['app.adler_entdecken_text'])

    def test_slider_has_accessible_controls_and_localized_alts(self):
        for lang in ROUTES:
            for key in ('app.adler_bild_alt', 'app.adler_bild_alt_rivendell',
                        'app.adler_bild_alt_isengard', 'app.adler_bild_alt_forochel'):
                self.assertGreater(len(TEXTS[lang][key]), 40, key + '/' + lang)
        for key in ('app.adler_slider_aria', 'app.adler_slider_vorher',
                    'app.adler_slider_nachher', 'app.adler_bild_bree',
                    'app.adler_bild_rivendell', 'app.adler_bild_isengard',
                    'app.adler_bild_forochel'):
            self.assertIn("t('" + key + "')", TEMPLATE)
        self.assertIn('aria-label=', TEMPLATE)
        self.assertIn('aria-current="true"', TEMPLATE)
        self.assertIn("event.key === 'ArrowLeft'", SCRIPT)
        self.assertIn("event.key === 'ArrowRight'", SCRIPT)
        self.assertIn('prefers-reduced-motion', CSS)
        self.assertIn('prefers-reduced-motion', SCRIPT)
        self.assertIn("show(index - 1)", SCRIPT)
        self.assertIn("show(index + 1)", SCRIPT)

    def test_landing_page_keeps_shared_shell_and_slider_script(self):
        for needle in ('<main class="adler-seite">', 'adler-fliegen-link',
                       'adler-desktop-hinweis', 'adler-geschichte-text'):
            self.assertIn(needle, TEMPLATE)
        for stylesheet in ('gemeinsam.css', 'flaeche.css', 'adler.css'):
            self.assertIn(f'href="/{stylesheet}?v={{{{ asset_stand }}}}"', TEMPLATE)
        self.assertNotIn('href="/style.css?', TEMPLATE)
        for script in ('texte-i18n.js', 'sprache.js', 'speicher.js', 'menue.js',
                       'familienmenue.js', 'adler.js'):
            self.assertIn(f'src="/{script}?v={{{{ asset_stand }}}}"', TEMPLATE)


if __name__ == '__main__':
    unittest.main()
