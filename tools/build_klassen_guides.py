#!/usr/bin/env python3
"""Build the class guides from the client's own texts.

The LOTRO client ships the class description, its trait trees and every trait
with a localized tooltip. The Companion checkout resolves those string keys, so
the guide can quote the game instead of writing new prose.

    python3 tools/build_klassen_guides.py --sprache alle
"""
from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

HIER = Path(__file__).resolve().parents[1]
STANDARD_LORE = Path.home() / 'Developer' / 'Lotro' / 'companion' / 'lotro-data' / 'lore'
SPRACHEN = ('de', 'en', 'fr')


def labels(path: Path) -> dict:
    if not path.is_file():
        return {}
    return {entry.get('key'): entry.get('value') or ''
            for entry in ET.parse(path).getroot()}


def lines_of(text: str) -> list[str]:
    """Plain paragraphs from a client tooltip, without the rank suffix."""
    if not text:
        return []
    text = re.sub(r'<[^>]+>', '', text)
    text = text.replace('\u00a0', ' ')
    out = []
    for line in text.split('\n'):
        line = re.sub(r'[ \t]+', ' ', line).strip()
        if not line:
            continue
        # "Ihr habt Euch ${NUM} Ränge verdient." / "You have earned ${NUM} ranks."
        if '${NUM}' in line or re.search(r'(ranks?|ränge|rangs?)\s*(verdient|earned|gagnés)', line, re.I):
            continue
        out.append(line)
    return out


def build(lore: Path, ziel: Path, sprachen: tuple) -> int:
    classes = ET.parse(lore / 'classes.xml').getroot()
    trees = ET.parse(lore / 'traitTrees.xml').getroot()
    traits = {entry.get('identifier'): entry
              for entry in ET.parse(lore / 'traits.xml').getroot()}
    branch_codes = {entry.get('code'): entry.get('name')
                    for entry in ET.parse(lore / 'enums' / 'TraitTreeBranchType.xml').getroot()}
    counts = 0
    for lang in sprachen:
        base = lore / 'labels' / lang
        class_labels = labels(base / 'classes.xml')
        tree_labels = labels(base / 'traitTrees.xml')
        trait_labels = labels(base / 'traits.xml')
        branch_labels = labels(base / 'enum-TraitTreeBranchType.xml')
        out = {}
        for entry in classes:
            key = entry.get('key')
            if not key:
                continue
            description = lines_of(class_labels.get(entry.get('description') or '', ''))
            tree = next((node for node in trees
                         if node.get('id') == entry.get('traitTreeID')), None)
            specs = []
            for branch in (tree if tree is not None else []):
                code = branch.get('code') or ''
                name_key = branch_codes.get(code) or ''
                name = branch_labels.get(name_key) or branch.get('name') or ''
                spec = {
                    'code': code,
                    'name': name,
                    'description': ' '.join(lines_of(tree_labels.get(branch.get('description') or '', ''))),
                    'traits': [],
                }
                cells = branch.find('cells')
                for cell in (cells if cells is not None else []):
                    trait = traits.get(cell.get('traitId') or '')
                    if trait is None:
                        continue
                    trait_name = trait_labels.get(trait.get('identifier') or '') or trait.get('name') or ''
                    spec['traits'].append({
                        'id': trait.get('identifier') or '',
                        'name': trait_name,
                        'description': ' '.join(lines_of(trait_labels.get(trait.get('description') or '', ''))),
                    })
                specs.append(spec)
            out[key] = {'name': key, 'description': description, 'specs': specs}
        (ziel / ('klassen-guide-%s.json' % lang)).write_text(
            json.dumps({'classes': out}, ensure_ascii=False, separators=(',', ':')),
            encoding='utf-8')
        counts += len(out)
    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--lore', type=Path, default=STANDARD_LORE)
    parser.add_argument('--ziel', type=Path, default=HIER / 'daten')
    parser.add_argument('--sprache', choices=(*SPRACHEN, 'alle'), default='alle')
    options = parser.parse_args()
    if not (options.lore / 'classes.xml').is_file():
        raise SystemExit('Klassendaten fehlen: %s' % options.lore)
    sprachen = SPRACHEN if options.sprache == 'alle' else (options.sprache,)
    total = build(options.lore, options.ziel, sprachen)
    print('%d Klassen in %s' % (total, ', '.join(sprachen)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
