"""Render-ready set records. Reuse item models; never calculate stats twice."""
try:  # build_php_data inserts tools/ on sys.path; tests import the package.
    import seo
    from eignung_teile import anforderungen, gruppiere
except ImportError:  # pragma: no cover - import path of the test suite
    from . import seo
    from .eignung_teile import anforderungen, gruppiere

SEGMENT = {'de': 'set', 'en': 'set', 'fr': 'ensemble'}
ITEM = {'de': 'gegenstand', 'en': 'item', 'fr': 'objet'}
INSTANCE = {'de': 'instanz', 'en': 'instance', 'fr': 'instance'}

# The chest group and its labels; the other source kinds keep the words their
# own group already carries on the item page.
WORDS = {
    'de': {'chests': 'Truhenbeute aus Instanzen', 'class': 'nur %s', 'tier': 'Stufe %s',
           'each': 'je %s'},
    'en': {'chests': 'Instance chest loot', 'class': '%s only', 'tier': 'Level %s',
           'each': '%s each'},
    'fr': {'chests': 'Butin des coffres d’instances', 'class': '%s uniquement', 'tier': 'Niveau %s',
           'each': '%s chacune'},
}


def prozent(wert, lang):
    """A chance as the page writes it: 5,6 % in German and French.

    Below one percent two decimals are kept, so "0,1 %–0,1 %" cannot stand for
    two different chances.
    """
    proz = 100 * wert
    text = ('%.2f' % proz if proz < 1 else '%.1f' % proz).rstrip('0').rstrip('.')
    return (text.replace('.', ',') if lang != 'en' else text) + '\u00a0%'


def spanne(werte):
    """['3', '4', '5'] -> '3–5'; ['3'] -> '3'; gaps stay visible as '3, 5'."""
    if not werte:
        return ''
    if len(werte) == 1:
        return werte[0]
    return '%s–%s' % (werte[0], werte[-1]) if (
        werte == [str(n) for n in range(int(werte[0]), int(werte[-1]) + 1)]) \
        else ', '.join(werte)


def chance_spanne(werte, lang):
    """(0.055, 0.055) -> "5,6 %"; (0.001, 0.056) -> "0,1 %–5,6 %".

    Equal *texts* collapse too: two chances that differ only beyond the shown
    decimals would otherwise read as "1,5 %–1,5 %".
    """
    unten, oben = werte
    text_unten, text_oben = prozent(unten, lang), prozent(oben, lang)
    return text_unten if text_unten == text_oben else '%s–%s' % (text_unten, text_oben)


def truhen_gruppe(rows, lang):
    """The card's chest group: one row per instance that yields the piece."""
    woerter = WORDS[lang]
    eintraege = []
    for row in rows:
        teile = []
        if row['tiers']:
            teile.append(woerter['tier'] % spanne(row['tiers']))
        if row['klassen']:
            teile.append(woerter['class'] % ' / '.join(row['klassen']))
        teile.append(chance_spanne(row['chance'], lang))
        eintraege.append({
            'text': row['instanz_name'] or woerter['chests'],
            'extra': ' · '.join(teil for teil in teile if teil),
            'url': '/%s/%s/%s/' % (lang, INSTANCE[lang], row['instanz']) if row['instanz'] else '',
        })
    return {'label': woerter['chests'], 'filter': None, 'entries': eintraege}


def herkunft(sammlung, lang):
    """Grouped places per source kind, with the number of pieces they give."""
    rows = []
    for (label, text, url), teile in sammlung.items():
        eintrag = next((row for row in rows if row['label'] == label), None)
        if eintrag is None:
            eintrag = {'label': label, 'places': []}
            rows.append(eintrag)
        if eintrag['places'] and eintrag['places'][-1]['text'] == text:
            eintrag['places'][-1]['pieces'] += len(teile)
        else:
            eintrag['places'].append({'text': text, 'url': url or '',
                                      'pieces': len(teile)})
    # Chests first: for set gear that is the source players ask for.
    truhen_label = WORDS[lang]['chests']
    rows.sort(key=lambda row: (row['label'] != truhen_label,))
    return rows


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


def set_pages(source, lang, item_pages, gegenstaende=None, truhen=None):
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
        sammlung = {}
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
            quellen = quellen_fuer_karte(card) if card else []
            if truhen is not None:
                # The item page names the chests a barter cost drops from; on a
                # set card that reads as if the piece itself lay there.
                quellen = [gruppe for gruppe in quellen
                           if not truhen.ist_truhengruppe(gruppe.get('entries') or [], lang)]
            # The chest is the first thing a player wants to know about a set
            # piece, so its rows and its summary line come before the rest.
            truhen_rows = truhen.gegenstand(member['id'], lang) if (truhen and card) else []
            if truhen_rows:
                for row in truhen_rows:
                    schluessel = (WORDS[lang]['chests'], row['instanz_name'],
                                  '/%s/%s/%s/' % (lang, INSTANCE[lang], row['instanz'])
                                  if row['instanz'] else '')
                    sammlung.setdefault(schluessel, set()).add(member['id'])
                quellen = [truhen_gruppe(truhen_rows, lang)] + quellen
            for gruppe in quellen:
                label = (gruppe.get('label') or '').strip()
                for eintrag in gruppe.get('entries') or []:
                    text = (eintrag.get('text') or '').strip()
                    if label and text:
                        sammlung.setdefault((label, text, eintrag.get('url') or ''),
                                            set()).add(member['id'])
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
                        'sources': quellen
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
                      'herkunft': herkunft(sammlung, lang),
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
