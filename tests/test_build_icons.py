import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import build_icons


class BuildIconsTest(unittest.TestCase):
    def test_png_conversion_and_missing_symbol(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source, target, data = root / 'source', root / 'target', root / 'data'
            source.mkdir()
            data.mkdir()
            Image.new('RGBA', (32, 32), (20, 40, 60, 128)).save(source / '1.png')
            with patch.object(build_icons, 'DATEN', data), \
                 patch.object(build_icons, 'symbole', return_value=(
                     {'1': 'item-a', '2': 'item-b'}, {'item-a': {}, 'item-b': {}})), \
                 patch('sys.argv', ['build_icons.py', '--quelle', str(source),
                                    '--ziel', str(target)]), \
                 contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(build_icons.main(), 1)

            output = target / '1.webp'
            self.assertTrue(output.is_file())
            with Image.open(source / '1.png') as original, Image.open(output) as converted:
                self.assertEqual(original.convert('RGBA').tobytes(),
                                 converted.convert('RGBA').tobytes())
            manifest = __import__('json').loads((data / 'icons.json').read_text())
            self.assertEqual(manifest['missing'], [{'symbol': '2', 'item': 'item-b'}])


if __name__ == '__main__':
    unittest.main()
