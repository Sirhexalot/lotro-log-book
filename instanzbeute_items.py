"""Allow only positively evidenced chest items into the otherwise curated index."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOOT = ROOT / 'daten' / 'instanz-beute.json'


def lade_beute(path=LOOT):
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}


def truhen_ids(audit):
    pools = audit.get('pools') or []
    used = {row['pool'] for instance in (audit.get('instanzen') or {}).values()
            for row in instance.get('beute', []) if isinstance(row.get('pool'), int)
            and 0 <= row['pool'] < len(pools)}
    return {item['i'] for pos in used for item in pools[pos] if item.get('i') and item.get('p', 0) > 0}


def beute_ergaenzen(items, roh, ids):
    """Keep existing records intact; add new loot items with actual client data."""
    return items | {
        ident: {'n': row['name'], 'ic': row.get('icon'), 'q': row.get('quality'),
                'l': row.get('item_level'), 'kat': row.get('category'), 'instanztruhe_neu': True}
        for ident in sorted(ids - items.keys()) if (row := roh.get(ident)) and row.get('name')
    }
