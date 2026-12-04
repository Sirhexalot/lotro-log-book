# Chat probe (hidden test page)

**Status as of:** 04.12.2026. **Status:** built, not published in navigation,
sitemap or search engines; needs a key and a password on the server.

`/chattest/` (EN/FR likewise `/chattest/?lang=en|fr`, the language only changes
the interface labels and the model's default answer language) is a trial chat on
top of the MCP tools and catalogues. It answers questions about quests, deeds,
items, recipes, vendors, resources, areas and travel, with links to the pages.
It is not part of the navigation and not in any sitemap.

## Access

The page challenges with HTTP Basic auth, sent by PHP (`basis.php`) before any
work happens. Credentials come from `phptmp/llb-chat.env`, which never enters
the repository or a release folder:

```
OPENROUTER_API_KEY=sk-or-v1-…
CHAT_BENUTZER=llb
CHAT_PASSWORT_HASH=$2y$…        # password_hash(), bcrypt
CHAT_MODELL=deepseek/deepseek-v4.1-flash-1017
CHAT_MAX_FRAGEN_TAG=200
CHAT_MAX_FRAGEN_MINUTE=6
CHAT_MAX_RUNDEN=4
CHAT_MAX_TOKEN=900
CHAT_PREIS_EIN=0.02
CHAT_PREIS_AUS=0.20
CHAT_PREIS_CACHE=0.001
```

`tools/chat_umgebung.py` uploads the file to `phptmp/llb-chat.env` (chmod 600,
one `SIZE` check) and, as a best-effort copy, next to `public_html`, because the
host's private env file lives there. `basis.php` searches both places (and the
ancestors of the document root) before it gives up; the 503 text names the path
it tried. Without the hash the page answers 503; without the key the API
answers 502 and logs the reason.

PHP does the Basic check instead of Apache because `AuthUserFile` needs the
absolute server path, which does not belong in the repository. The folder's
`.htaccess` only keeps directory listings off and sends `X-Robots-Tag:
noindex, nofollow, noarchive`.

## Chat and tools

- `index.php` renders the page; `chat.js` configures the Deep Chat element.
- The page sends `Referrer-Policy: same-origin`. With `no-referrer` the browser
  turns `Origin` into `null` for its own POSTs and the origin check would refuse
  every question.
- `api.php` takes `{verlauf: [{role: "user"|"assistant", content}], sprache}`,
  at most 30 messages, and answers `{antwort, werkzeuge[], kosten{…}}`.
- `php/src/ChatProbe.php` asks OpenRouter (`deepseek/deepseek-v4.1-flash-1017`,
  1M context) and lets the model call the MCP tools in process
  (`search_catalog`, `get_entry`, `plan_travel`) for up to four rounds. A model
  that keeps asking gets one last round without tools, so a question always ends
  in an answer. Repeated identical calls reuse their result.
- The system prompt: evidence only, no invented prices or respawn times, every
  hit as a Markdown link, objectives are spoilers (`include_objectives=false`
  unless asked), no talk about tools or MCP, progress stays local.
- Counts only: a JSON state file under `phptmp/` (per-address minute and daily
  budget, global daily budget). No conversation, no address, no query text.

## The imported character

The site already holds the Companion import in `localStorage`
(`mql.charaktere`, written by `web/speicher.js`). The chat page loads that
script and offers **„Meinen Spielstand mitsenden“** above the chat, on by
default when a character exists and remembered in
`mql.chattest.spielstand`.

What travels is a **summary, never the save**: level, class, race, the highest
crafting tier per profession plus the number of mastered tiers, and the counts
of completed quests, deeds and reputation entries (`ChatProbe::spielstandSaeubern`).
Strings are trimmed and capped, numbers clamped, unknown keys dropped, the
whole block capped at 1.500 characters; profession keys get the client's label
for the question's language, so `FORESTER` becomes Förster/Forester/Forestier
and the model does not invent „Waldhüter“.

The block is appended to the system prompt as `<spielstand>`. It answers
questions about level, class and professions; **individual completed quests and
deeds are not part of it** (the import holds thousands of ids and they would
travel on every question). For those lists the model points to the progress
filter of the site. Without the switch no character data is sent at all.

Privacy: the summary goes with the question to OpenRouter for that one request;
the PHP side stores none of it and logs none of it. The note beside the switch
says so.

Measured on 04.12.2026: instructions 1.407 tokens, tool schemas 1.618, a typical
answer with two tool calls around 10.700 input and 300 output tokens — about
0,027 Cent per question without cache, 0,008 with the prompt cache.

## Long answers and failures

Two tool rounds take 15–40 seconds. The first live failure was a bare
„Error, please try again.“ because the host ended the request at its default
30-second limit and Deep Chat hides service messages by default. Since then:
`api.php` raises the limit to 120 s, `ChatProbe` opens no new tool round after
55 s and always leaves room for the final answer, `chat.js` aborts after 115 s
and `errorMessages.displayServiceErrorMessages` makes the real reason visible.
A failure writes one line to `phptmp/llb-chat.log` — time, duration, reason;
never the question, the character or the answer.

## The UI component

The message list is **Deep Chat 2.5.1** (MIT), vendored unchanged as
`web/chattest/deep-chat.js` with `deep-chat.LICENSE.txt` and
`deep-chat.HERKUNFT.txt`. It brings bubbles, Markdown with links, loading state
and the input; Deep Chat runs in a shadow tree, so the theme reaches it through
`chatStyle`, `textInput` and one `auxiliaryStyle` stylesheet built from the
site's tokens. Its internal texts are English-only; the page itself and all
prompts are German, English or French.

## Tests

- `tests/test_chatprobe.py`: config parsing, minute and daily limits, noindex
  in page and `.htaccess`, no sitemap or navigation entry, licence present.
- `tests/browser_chattest.js` (needs a running preview, `LLB_CHAT_USER` and
  `LLB_CHAT_PASS`, optional `LLB_CHAT_API_KEY`): 401 without credentials, page
  and mocked answer with credentials, Markdown links, meta line, phone width,
  and on request one real model answer.

## Limits and open points

- Basic auth is one shared test password; there is no per-person quota. A public
  chat needs a real login (Google/OIDC or magic link) plus a quota table, see
  the notes in the release entry.
- No streaming: Deep Chat shows its loading state, the answer arrives at once.
  PHP could stream SSE later; the tool loop stays server-side either way.
- The model is a general chat model with catalog tools, not a LOTRO rules
  engine. It must not invent stats, prices, respawn times or mechanics.
