"""The "look it up in chat" page: routes, texts and entry points.

The page is plain PHP/Twig, not an application with data. The checks pin the
language addresses, the setup material (address, both terminal commands, the
three prompts), the start-page block and the footer link in both layouts.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))
TEMPLATES = ROOT / 'php' / 'templates'

PAGES = {
    'de': ('im-chat', 'Dein KI-Gefährte für Mittelerde'),
    'en': ('in-chat', 'Your AI companion for Middle-earth'),
    'fr': ('dans-le-chat', 'Votre compagnon IA pour la Terre du Milieu'),
}


class ChatPageTest(unittest.TestCase):
    def test_language_addresses(self):
        catalogue = (ROOT / 'php' / 'src' / 'Catalogue.php').read_text(encoding='utf-8')
        for lang, (segment, _) in PAGES.items():
            self.assertIn("'chat' => '%s'" % segment, catalogue)
        from tools.php_viewmodel import APP_SEGMENTS
        for lang, (segment, _) in PAGES.items():
            self.assertEqual(APP_SEGMENTS[lang]['chat'], segment)

    def test_each_template_carries_its_own_text(self):
        for lang, (segment, heading) in PAGES.items():
            text = (TEMPLATES / 'app' / ('chat-%s.twig' % lang)).read_text(encoding='utf-8')
            self.assertIn(heading, text)
            self.assertIn('https://llb.sirhexalot.de/mcp', text)
            self.assertIn('claude mcp add --transport http lotro-log-book', text)
            self.assertIn('codex mcp add lotro-log-book --url', text)
            self.assertIn('data-kopiere=', text)
            self.assertIn('chat.js', text)
            # The local export path never appears in a published page.
            self.assertNotIn('/Users/', text)
            self.assertNotIn('Companion-Daten-2026-11-22', text)

    def test_chatgpt_connection_guide_is_localised_and_grounded(self):
        labels = {
            'de': ('ChatGPT verbinden', 'Benutzerdefinierten MCP-Server hinzufügen'),
            'en': ('Connect ChatGPT', 'Add custom MCP server'),
            'fr': ('Connecter ChatGPT', 'Ajouter un serveur MCP personnalisé'),
        }
        for lang, (heading, action) in labels.items():
            text = (TEMPLATES / 'app' / ('chat-%s.twig' % lang)).read_text(encoding='utf-8')
            self.assertIn(heading, text)
            self.assertIn(action, text)
            self.assertIn('https://llb.sirhexalot.de/mcp', text)
            self.assertIn('help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt', text)
            self.assertIn('keine Authentifizierung' if lang == 'de' else
                          'no authentication' if lang == 'en' else 'absence d’authentification', text)

    def test_topic_examples_for_class_travel_and_sets(self):
        for lang in PAGES:
            text = (TEMPLATES / 'app' / ('chat-%s.twig' % lang)).read_text(encoding='utf-8')
            for ident in ('chat-klasse', 'chat-reise', 'chat-spielstand-set'):
                self.assertIn('id="%s"' % ident, text)
                self.assertIn('data-kopiere="#%s"' % ident, text)

    def test_feedback_button_on_each_guide(self):
        feedback = {
            'de': ('/de/feedback/', 'Was soll die KI noch können?'),
            'en': ('/en/feedback/', 'What should the AI be able to do?'),
            'fr': ('/fr/retour/', 'Que devrait pouvoir faire l’IA ?'),
        }
        for lang, (address, heading) in feedback.items():
            text = (TEMPLATES / 'app' / ('chat-%s.twig' % lang)).read_text(encoding='utf-8')
            self.assertIn(heading, text)
            self.assertIn('href="%s"' % address, text)
            self.assertIn('data-feedback-link', text)
            self.assertIn('data-feedback-bezug=', text)
            self.assertIn('data-art="chat"', text)

    def test_feedback_link_names_its_context(self):
        js = (ROOT / 'web' / 'menue.js').read_text(encoding='utf-8')
        self.assertIn('data-feedback-bezug', js)
        css = (ROOT / 'web' / 'chat.css').read_text(encoding='utf-8')
        self.assertIn('.chat-feedback', css)

    def test_connect_buttons(self):
        claude = ('https://claude.ai/customize/connectors?modal=add-custom-connector'
                  '&amp;connectorName=LOTRO%20Log%20Book'
                  '&amp;connectorUrl=https%3A%2F%2Fllb.sirhexalot.de%2Fmcp')
        for lang in PAGES:
            text = (TEMPLATES / 'app' / ('chat-%s.twig' % lang)).read_text(encoding='utf-8')
            self.assertIn(claude, text)
            self.assertIn('rel="noopener"', text)
            self.assertIn('data-kopiere="#cmd-codex"', text)
            # Codex has no install link; its button only copies the command.
            self.assertNotIn('codex://', text)

    def test_nav_link_to_the_guide(self):
        shell = (ROOT / 'php' / 'src' / 'Shell.php').read_text(encoding='utf-8')
        self.assertIn('chat-nav-link', shell)
        js = (ROOT / 'web' / 'menue.js').read_text(encoding='utf-8')
        self.assertIn('chat-nav-link', js)
        self.assertIn('data-ki-seiten', js)

    def test_start_page_names_the_ai_companion(self):
        for lang, (segment, heading) in PAGES.items():
            start = (TEMPLATES / 'app' / ('start-%s.twig' % lang)).read_text(encoding='utf-8')
            self.assertIn('ki-gefaehrte', start)
            self.assertIn(heading, start)
            self.assertIn('href="/%s/%s/"' % (lang, segment), start)
            # The block belongs to the landing page, before the news list.
            self.assertLess(start.index('ki-gefaehrte'), start.index('class="neuigkeiten"'))

    def test_footer_links_the_page_in_both_layouts(self):
        for name in ('layout.twig', 'app/layout.twig'):
            text = (TEMPLATES / name).read_text(encoding='utf-8')
            self.assertIn("'de': 'im-chat'", text)
            self.assertIn("'en': 'in-chat'", text)
            self.assertIn("'fr': 'dans-le-chat'", text)
            self.assertIn('chat_texte[lang]', text)
            self.assertIn('chat_segmente[lang]', text)

    def test_guide_follows_the_feature_switch(self):
        from feature import ki_seiten
        import build_seo
        self.assertIn('KI_SEITEN', (ROOT / 'php' / 'src' / 'Feature.php').read_text(encoding='utf-8'))
        self.assertEqual('## MCP' in build_seo.llms_text(), ki_seiten())
        for lang in PAGES:
            start = (TEMPLATES / 'app' / ('start-%s.twig' % lang)).read_text(encoding='utf-8')
            self.assertIn('{% if ki_sichtbar %}', start)

    def test_copy_material_is_shipped(self):
        css = (ROOT / 'web' / 'chat.css').read_text(encoding='utf-8')
        self.assertIn('.chat-prompt', css)
        js = (ROOT / 'web' / 'chat.js').read_text(encoding='utf-8')
        self.assertIn('[data-kopiere]', js)
        self.assertIn('navigator.clipboard', js)
        guard = (ROOT / 'tools' / 'build_release.py').read_text(encoding='utf-8')
        for name in ('chat-de.twig', 'chat-en.twig', 'chat-fr.twig', 'chat.css', 'chat.js'):
            self.assertIn(name, guard)


if __name__ == '__main__':
    unittest.main()
