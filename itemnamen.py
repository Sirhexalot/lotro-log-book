#!/usr/bin/env python3
"""Item names from the client export, made readable.

The DAT renderer leaves its markup in the strings: `${PLAYERNAME:…|…}` choices,
`\\q` quote markers, `[n]`/`[mp]` tags and occasional broken leftovers. The
game shows a clean name, so every place that displays an item name cleans it the
same way – the item catalogue, the search list and the PHP data build.
The quote marker itself arrives in more than one spelling; `MARKE` holds the
observed ones (`\\q`, `/q`, `q\\`, and the lost separator at the end).

Nothing here guesses wording: a choice takes its first (male) variant, exactly
as the plugin and the reward builder already do, and the quote marks follow the
language's typography.
"""
import re

# Typographic pairs per language. Nearly all marked strings are German, but
# the marker reaches English and French item names too ("Titre : /q…/q"), so
# the pair is defined for all three.
QUOTES = {
    'de': ('\u201e', '\u201c'),          # „ … “
    'en': ('\u201c', '\u201d'),          # “ … ”
    'fr': ('\u00ab\u00a0', '\u00a0\u00bb'),  # « … »
}

TAG = re.compile(r'\[[^\]]{0,8}\]')       # complete tag: [n], [mp], [n=ps], []
TAG_REST = re.compile(r'\[[A-Za-z]{0,4}$')  # export cut the closing bracket
CHOICE = re.compile(r'\$\{[A-Za-z_]+:([^}]*)\}')
PLACEHOLDER = re.compile(r'\$\{[A-Za-z_]+\}')

# The quote marker is a `q` with a separator, and the client does not always
# write it the same way. `\q` is the normal spelling (7,569 item names), but
# `/q` occurs too — `Titre : /qBienveillance incarnée/q` (700708F3),
# `Meloden /qJulfeierq` (7007811B) and five French descriptions — and twice
# the two characters stand in the other order, `Melodie q\Düsterwald\q`
# (7004DCEE, 7004DCF8). All of them mean the same quotation mark, so they are
# folded into the normal spelling before the quote pass.
# A slash is also the client's path separator ("entity/item/quest/…"), so a
# `/q` counts as a marker only when no lowercase word follows it; and a `q`
# belongs to its word ("Iraq/Iran"), so the reversed form needs the q at a
# word start and no line break behind the separator.
MARKE = re.compile(r'\\q|/q(?![a-zäöüß])|(?<![A-Za-zÄÖÜäöüß])q[\\/](?![n\\/])')
# A name can also lose the separator of its closing marker and end in a bare
# `q` ("Meloden /qJulfeierq"); "Julfeier" + q is no word, and the quote is
# still open. Exactly one name in the whole catalogue looks like this, so the
# rule only fires while a marker stands open and only on the last character.
MARKE_ENDE = re.compile(r'(?<=[A-Za-zÄÖÜäöüß])q$')


def sauberer_name(text, sprache='de'):
    """One item name without export markup.

    `${PLAYERNAME:a|b}` becomes `a`; where the export forgot a space around the
    placeholder it is added, because two words would otherwise run together
    ("Gantelets de tueurde trolls", "Grèvesdu Tueur de dragon").
    """
    text = str(text or '').replace('\u00a0', ' ')

    def wahl(treffer):
        gewaehlt = TAG.sub('', treffer.group(1).split('|')[0]).strip()
        davor = treffer.string[treffer.start() - 1:treffer.start()]
        danach = treffer.string[treffer.end():treffer.end() + 1]
        if gewaehlt and davor.isalpha() and gewaehlt[0].isalpha():
            gewaehlt = ' ' + gewaehlt
        if gewaehlt and danach.isalpha() and gewaehlt[-1].isalpha():
            gewaehlt += ' '
        return gewaehlt

    text = CHOICE.sub(wahl, text)
    text = PLACEHOLDER.sub('', text)
    text = TAG.sub('', text)
    text = TAG_REST.sub('', text)

    text = MARKE.sub(lambda treffer: '\\q', text)
    if len(MARKE.findall(text)) % 2:
        text = MARKE_ENDE.sub(lambda treffer: '\\q', text)

    offen, zu = QUOTES.get(sprache, QUOTES['de'])
    aus = []
    naechste_offen = True
    i = 0
    while i < len(text):
        zeichen = text[i]
        # Some reward strings contain ordinary ASCII quote characters instead
        # of the client's \q marker. Treat them as the same paired quotes.
        if zeichen == '"':
            aus.append(offen if naechste_offen else zu)
            naechste_offen = not naechste_offen
            i += 1
            continue
        # \q is the marker; a lone backslash before a letter is the same marker
        # with its q lost in the export ("\Essenz …", "\Stechen\q").
        if zeichen == '\\' and i + 1 < len(text) and text[i + 1].isalpha():
            folge = text[i + 1]
            if folge == 'n':                     # line break inside the string
                aus.append(' ')
                i += 2
                continue
            aus.append(offen if naechste_offen else zu)
            naechste_offen = not naechste_offen
            i += 2 if folge == 'q' else 1
            continue
        aus.append(zeichen)
        i += 1

    text = ''.join(aus)
    # Anything left in square brackets is broken markup, not part of the name.
    text = text.replace('[', '').replace(']', '')
    return re.sub(r'\s{2,}', ' ', text).strip()


def saubere_namen(namen):
    """A {language: name} map, cleaned in place for the given languages."""
    if not isinstance(namen, dict):
        return {}
    for sprache in list(namen):
        namen[sprache] = sauberer_name(namen.get(sprache), sprache)
    return namen


# Set names carry markers the item names do not: a gender/plural hint the
# exporter leaves as "/n", a "[p]" tag and a level note that belongs on the set
# page, not in its name ("Jäger-Gewand des toten Herzens/n(Höchststufe: 134)").
# Setzplatzhalter sind keine Spielnamen ("DNT", "key:…").
SETZEN_MARKER = re.compile(
    r'/n(?=\(|\s*$)'
    r'|\s*\[[a-z]{1,3}\]'
    r'|\s*\((?:Höchststufe|Niveau max\.|Highest [Ll]evel|max\.? [Ll]evel)[^)]*\)',
    re.I)
SETZEN_PLATZHALTER = re.compile(r'\bDNT\b|^key:', re.I)


def sauberer_setname(text, sprache='de'):
    """One set name without export markers; empty when it is no game name."""
    sauber = sauberer_name(text or '', sprache).strip()
    sauber = re.sub(r'\s{2,}', ' ', SETZEN_MARKER.sub('', sauber)).strip(' -–·')
    return '' if SETZEN_PLATZHALTER.search(sauber) else sauber
