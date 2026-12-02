"""Render-ready set records. Reuse item models; never calculate stats twice."""
try:  # build_php_data inserts tools/ on sys.path; tests import the package.
    import seo
    from eignung_teile import anforderungen, gruppiere
except ImportError:  # pragma: no cover - import path of the test suite
    from . import seo
    from .eignung_teile import anforderungen, gruppiere

SEGMENT = {'de': 'set', 'en': 'set', 'fr': 'ensemble'}
ITEM = {'de': 'gegenstand', 'en': 'item', 'fr': 'objet'}


def quellen_fuer_karte(item_page):
    """Keep only the compact, display-ready source fields needed on set cards."""
    groups = []
    for group in item_page.get('where_groups') or []:
        entries = []
        for entry in group.get('entries') or []:
            text = str(entry.get('text') or '').strip()
            if not text:
                continue
            entries.append({
                'text': text,
                'extra': str(entry.get('extra') or '').strip(),
                'url': entry.get('url') or '',
                'barter_offers': entry.get('barter_offers') or [],
            })
        if entries:
            groups.append({'label': str(group.get('label') or '').strip(),
                           'entries': entries})
    return groups


def set_pages(source, lang, item_pages, gegenstaende=None):
    gegenstaende = gegenstaende or {}
    pages = {}
    for sid, entry in source['sets'].items():
        if not entry['listable']:
            continue
        members = []
        # Some pieces exist only as names in the set definition: the client
        # export carries them, but without category or class, so the item
        # catalogue has no page. Listing each one blank repeated the same row
        # dozens of times; identical names collapse into one counted row.
        unresolved = {}
        for member in entry['members']:
            item_page = item_pages.get(member['id'])
            if not item_page:
                name = member['name'][lang]
                bucket = unresolved.setdefault(name, {
                    'id': '', 'name': name, 'url': None, 'card': None,
                    'count': 0, 'missing': True})
                bucket['count'] += 1
                continue
            card = dict(item_page) if member['available'] else None
            if card:
                card['required_class'] = member['class_labels'].get(lang) or None
            members.append({
                'id': member['id'], 'name': member['name'][lang],
                'url': '/%s/%s/%s/' % (lang, ITEM[lang], member['id']),
                'count': 1, 'missing': False,
                # Wear requirements for the set chip in the head; empty when the
                # piece has no minimum level, so nothing is judged without data.
                'eignung': anforderungen(gegenstaende.get(member['id'])) or {},
                'card': {key: card.get(key) for key in (
                    'chips', 'armour', 'values', 'bonuses', 'scale', 'symbol',
                    'values_note', 'head_class', 'required_class')} | {
                        'sources': quellen_fuer_karte(card)
                    } if card else None,
            })
        members += [unresolved[name] for name in sorted(unresolved)]
        bonuses = []
        for group in entry['bonuses']:
            texts, pending = [], []
            for bonus in group['entries']:
                if bonus['display_ready']:
                    text = bonus['display'][lang]
                    if text not in texts:
                        texts.append(text)
                else:
                    label = bonus['labels'].get(lang) or ''
                    pending.append({'label': label, 'scaling': bonus['mode'] == 'scaling'})
            bonuses.append({'pieces': group['pieces'], 'valid': group['valid_threshold'],
                            'texts': texts, 'pending': pending})
        pages[sid] = {'id': sid, 'name': entry['name'][lang], 'members': members,
                      'bonuses': bonuses, 'parts': len(entry['members']),
                      'seo': seo.set_(lang, name=entry['name'][lang], parts=len(members),
                                      first=members[0]['name'] if members else ''),
                      'teile': gruppiere([member['eignung'] for member in members if member.get('eignung')]),
                      'available_parts': sum(bool(m['card']) for m in members)}
    return pages


def link_items(item_pages, source, lang):
    """Replace the legacy, misleading set-level range by the real set link."""
    by_item = {}
    for sid, entry in source['sets'].items():
        if entry['listable']:
            for member in entry['members']:
                by_item.setdefault(member['id'], []).append((sid, entry))
    for iid, page in item_pages.items():
        choices = by_item.get(iid, [])
        page['set_links'] = [{'text': entry['name'][lang],
                              'url': '/%s/%s/%s/' % (lang, SEGMENT[lang], sid)}
                             for sid, entry in choices]
        page['has_overview'] = bool(page.get('has_overview') or page['set_links'])
        if page.get('set'):
            # Full members and bonuses now live on their own set page. Remove
            # the old incomplete mini-renderer, including level 515–154.
            page['set'] = None
