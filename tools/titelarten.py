"""Title kinds from the client, named with our own words.

`titles.xml` carries a raw English category per title ("Crafting", "Kinship",
"Slayer Deed - Beast", …). The client does not translate that field, so the
filter needs a word of ours. The slayer variants share one label: in the game
the genus belongs to the deed that awards the title, not to the title itself.

The keys stay the English client keys; only the display text is ours, and it
lives in the text catalogue (`i18n/<sprache>.json`, `title.kind.<key>`). Titles
without a labelled kind get no filter entry and no line on the page — an
unknown kind is not shown as "other".
"""

SPRACHEN = ('de', 'en', 'fr')

# The client categories that have a label of their own. The value is the key
# under `title.kind.` in the text catalogue.
KINDS = {
    'Deed': 'Deed',
    'Quest': 'Quest',
    'Crafting': 'Crafting',
    'Event': 'Event',
    'Social': 'Social',
    'Kinship': 'Kinship',
    'Hobby': 'Hobby',
    'Skirmish': 'Skirmish',
    'Heritage': 'Heritage',
    'Slayer Deed': 'Slayer Deed',
}


def kind_key(category: str) -> str:
    """The filter key for a client category; '' when it has no label."""
    category = (category or '').strip()
    if category.startswith('Slayer Deed'):
        return 'Slayer Deed'
    return category if category in KINDS else ''


def label(category: str, lang: str) -> str:
    """The kind as the catalogue names it for this language."""
    key = kind_key(category)
    if not key:
        return ''
    try:
        from texte_i18n import texte
    except ModuleNotFoundError:  # pragma: no cover - package import
        from .texte_i18n import texte

    return texte(lang, 'title.kind').get(key.replace(' ', '_'), '')
