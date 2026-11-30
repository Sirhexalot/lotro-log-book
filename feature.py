"""Read the deliberate feature switches from `php/src/Feature.php`.

One source for PHP and the Python generators: the chat guide must not appear
in the sitemap or in `llms.txt` while its pages answer 404. Release 2 flips
the constant in that file.
"""
from __future__ import annotations

import re
from pathlib import Path

HIER = Path(__file__).resolve().parent


def ki_seiten() -> bool:
    """Whether the chat guide is public (Feature::KI_SEITEN)."""
    text = (HIER / 'php' / 'src' / 'Feature.php').read_text(encoding='utf-8')
    return re.search(r'const\s+KI_SEITEN\s*=\s*true\s*;', text) is not None
