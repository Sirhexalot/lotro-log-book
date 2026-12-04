"""SEO foundation without building the complete data/map catalogue."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_seo import BASE, PAGES, build, llms_text
from PIL import Image


class SeoTest(unittest.TestCase):
    def test_static_metadata_and_discovery(self):
        web = Path(__file__).resolve().parents[1] / 'web'
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            # Only the three start images; web/bild/items holds thousands of
            # item symbols and copying them makes this test needlessly slow.
            (target / 'bild').mkdir()
            for name in ('start.jpg', 'start-en.jpg', 'start-fr.jpg'):
                shutil.copy2(web / 'bild' / name, target / 'bild' / name)
            for name in PAGES:
                shutil.copy2(web / name, target / name)
            build(target)
            for name in PAGES:
                text = (target / name).read_text()
                self.assertEqual(text.count('name="description"'), 1, name)
                self.assertIn('property="og:image"', text)
                self.assertIn('content="1200"', text)
                self.assertIn('summary_large_image', text)
                self.assertIn('https://llb.sirhexalot.de/bild/vorschau-', text)
                if name.startswith('start'):
                    self.assertIn('rel="canonical"', text)
                    self.assertEqual(text.count('hreflang='), 4)
                else:
                    self.assertNotIn('hreflang=', text)
                if name == 'gegenstand.html':
                    self.assertNotIn('rel="canonical"', text)
            for lang in ('de', 'en', 'fr'):
                with Image.open(target / 'bild' / ('vorschau-' + lang + '.jpg')) as image:
                    self.assertEqual(image.size, (1200, 630))
            index = ET.parse(target / 'sitemap.xml')
            self.assertEqual(index.getroot().tag, '{http://www.sitemaps.org/schemas/sitemap/0.9}sitemapindex')
            self.assertEqual([e.text for e in index.iter('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')], [BASE + '/sitemap-seiten.xml'])
            locations = [e.text for e in ET.parse(target / 'sitemap-seiten.xml').iter('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')]
            self.assertEqual(len(locations), len(PAGES) - 2)  # ohne Gegenstand und Suche
            self.assertNotIn(BASE + '/gegenstand.html', locations)
            self.assertTrue(all(url.startswith(BASE + '/') for url in locations))
            robots = (target / 'robots.txt').read_text()
            self.assertIn('Sitemap: ' + BASE + '/sitemap.xml', robots)
            # One public site: the default group allows everything, and the
            # crawlers that collect training and link data are refused by name
            # (the same list the host refuses with 403).
            self.assertIn('User-agent: *\nAllow: /', robots)
            for agent in ('GPTBot', 'ClaudeBot', 'meta-externalagent', 'Amazonbot',
                          'Bytespider', 'MJ12bot', 'Scrapy', 'SemrushBot'):
                self.assertIn('User-agent: %s\n' % agent, robots)
            self.assertIn('Disallow: /', robots)
            # Search and user-triggered fetches must not be named as blocked.
            for agent in ('OAI-SearchBot', 'ChatGPT-User', 'Claude-SearchBot',
                          'Claude-User', 'PerplexityBot', 'Googlebot', 'bingbot'):
                self.assertNotIn('User-agent: %s' % agent, robots)
            llms = (target / 'llms.txt').read_text()
            self.assertEqual(llms, llms_text())
            self.assertTrue(llms.startswith('# LOTRO Log Book\n'))
            self.assertIn('## Deutsch\n', llms)
            self.assertIn('## English\n', llms)
            self.assertIn('## Français\n', llms)
            links = re.findall(r'\]\((https://[^)]+)\)', llms)
            # 42 entry points; with the guide public, llms.txt adds its link.
            from feature import ki_seiten
            self.assertEqual(len(links), 45 if ki_seiten() else 42)
            self.assertTrue(all(url.startswith(BASE + '/') for url in links))
            self.assertIn(BASE + '/de/karte/', links)
            self.assertIn(BASE + '/en/map/', links)
            self.assertIn(BASE + '/fr/carte/', links)
            self.assertIn('`plan_travel`', llms)
            self.assertIn('stable masters', llms)
            self.assertIn('no walking routes', llms)


if __name__ == '__main__':
    unittest.main()
