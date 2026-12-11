"""Item pages name the hobby their item can be found in.

Reads the built page model; run `tools/build_php_data.py` first and point
LLB_DATA (or the default ~/.cache/llb-php/phpdata) at its folder.
"""
import hashlib
import json
import os
import unittest
from pathlib import Path


def phpdata() -> Path:
    return Path(os.environ.get('LLB_DATA') or Path.home() / '.cache/llb-php/phpdata')


class ItemHobbyGroupTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ident = '7006E351'
        shard = hashlib.md5(ident.encode()).hexdigest()[:2]
        pfad = phpdata() / 'de' / 'page-i' / (shard + '.json')
        if not pfad.is_file():
            raise unittest.SkipTest('Gegenstands-Seitenmodell fehlt (build_php_data.py)')
        cls.seite = (json.loads(pfad.read_text(encoding='utf-8')).get('entities') or {}).get(ident)

    def test_the_bird_page_exists_with_a_hobby_group(self):
        if not self.seite:
            raise unittest.SkipTest('Ackergans hat kein Seitenmodell in diesem Datenstand')
        gruppen = [group for group in self.seite.get('where_groups') or []
                   if group.get('label') == 'Hobby']
        self.assertEqual(len(gruppen), 1)
        rows = gruppen[0]['entries']
        self.assertTrue(rows)
        self.assertTrue(all(row.get('text') for row in rows))
        self.assertTrue(any('Fertigkeit' in (row.get('extra') or '') for row in rows))

    def test_the_group_names_its_hobby(self):
        gruppe = next(group for group in self.seite['where_groups']
                      if group.get('label') == 'Hobby')
        texte = ' '.join(row.get('extra') or '' for row in gruppe['entries'])
        self.assertIn('Vogelbeobachtung', texte)


if __name__ == '__main__':
    unittest.main()
