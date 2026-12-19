"""The switch script must replace the URL block, not append a second one."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from umschalten import (ALTE_ADLER_VORSCHAU, ALTE_ENDE, ALTE_START,
                        MARKE_ENDE, MARKE_START, neuer_inhalt)


class UmschaltenTest(unittest.TestCase):
    def test_old_entity_block_is_replaced(self):
        alt = '\n'.join([
            'RewriteEngine On',
            '# host redirect',
            ALTE_START,
            'RewriteRule ^(de|en|fr)/.+ /$1.html [END]',
            ALTE_ENDE,
            '# compression',
        ])
        neu = neuer_inhalt(alt)
        self.assertNotIn(ALTE_START, neu)
        self.assertNotIn('.html [END]', neu)
        self.assertIn(MARKE_START, neu)
        self.assertIn('RewriteRule ^(de|en|fr)(/|$) /index.php [END]', neu)
        self.assertIn('RewriteRule ^(phpdata|php|vendor|phptmp)(/|$) - [F]', neu)
        self.assertIn('SetEnv LLB_ADLER_AKTIV 1', neu)
        self.assertIn(
            'SetEnv LLB_ADLER_VIEWER_URL '
            'https://llb.sirhexalot.de/adler/preview/code/'
            'e78916c21aff2e0fe08c282a94cb066fefe81901fcfa9365b08844026eaf294d/',
            neu,
        )
        self.assertIn(
            'SetEnv LLB_ADLER_3D_BASIS '
            'https://llb.sirhexalot.de/adler/preview/code/'
            '82f5878bc826e6edfd5f6031a61135ac847ea0a94b417948446e48dc1aa0ed13/',
            neu,
        )
        self.assertLess(neu.index('SetEnv LLB_ADLER_AKTIV'),
                        neu.index('RewriteRule ^(de|en|fr)(/|$)'))
        # Everything around the block is left alone.
        self.assertIn('# host redirect', neu)
        self.assertIn('# compression', neu)

    def test_running_twice_changes_nothing_more(self):
        alt = 'RewriteEngine On\n' + ALTE_START + '\nRewriteRule ^x$ /x.html [END]\n' + ALTE_ENDE + '\n'
        einmal = neuer_inhalt(alt)
        zweimal = neuer_inhalt(einmal)
        self.assertEqual(einmal, zweimal)
        self.assertEqual(einmal.count(MARKE_START), 1)

    def test_legacy_adler_loader_exception_is_removed_but_viewer_asset_rule_stays(self):
        alt = '\n'.join([
            'RewriteEngine On',
            'RewriteRule ^adler/npc-direct-batch-data/assets/(meshes|textures)/(.*)$ /adler/npc-direct-batch-data/$1/$2 [END]',
            ALTE_ADLER_VORSCHAU,
            MARKE_START,
            'old block',
            MARKE_ENDE,
        ])
        neu = neuer_inhalt(alt)
        self.assertNotIn(ALTE_ADLER_VORSCHAU, neu)
        self.assertIn('RewriteRule ^adler/npc-direct-batch-data/assets/', neu)
        self.assertLess(neu.index('SetEnv LLB_ADLER_AKTIV 1'),
                        neu.index('RewriteRule ^(de|en|fr)(/|$)'))

    def test_file_without_a_block_gets_one_appended(self):
        neu = neuer_inhalt('RewriteEngine On\n')
        self.assertIn('RewriteEngine On', neu)
        self.assertTrue(neu.index(MARKE_START) > 0)
        self.assertIn(MARKE_ENDE, neu)


if __name__ == '__main__':
    unittest.main()
