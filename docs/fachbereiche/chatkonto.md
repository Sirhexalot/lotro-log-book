# Chat accounts (local build)

**Stand:** 04.12.2026. **Status:** gebaut und lokal geprüft; **nicht
veröffentlicht** — weder Navigation noch Sitemap noch Server. `chattest/`
bleibt die Basic-Auth-Bühne, bis diese Seite freigegeben wird.

Der Chat liegt unter `/de/chat/`, `/en/chat/`, `/fr/chat/` und antwortet in der
Sprache des Pfads. Ohne Konto gibt es nur die Anmeldeseite; der Katalog bleibt
offen. Der Guard sitzt in `php/src/ChatSeite.php` vor jeder Frage und jedem
Verlauf, nicht in der `.htaccess`.

## Anmeldung ohne Passwort

E-Mail eintragen, sechsstelliger Code per Mail, Code eingeben — beim ersten
Code entsteht das Konto. Kein Passwort, keine Registrierung, kein Google.

| Regel | Wert |
|---|---|
| Code | sechs Ziffern, nur als HMAC-Hash gespeichert |
| Gültigkeit | 10 Minuten, einmalig, alter Code wird beim Neuen entwertet |
| Versuche | 5 je Code, danach neu anfordern |
| Abstand | 60 Sekunden, höchstens 5 Codes je Adresse und Stunde |
| Mehrfachanfrage | gleiche Antwort, egal ob die Adresse bekannt ist |
| Session | Zufallstoken im Cookie `llbchat`, serverseitig nur als SHA-256 |
| Cookie | `HttpOnly`, `Secure` unter HTTPS, `SameSite=Lax`, 30 Tage rollierend |

`Referrer-Policy: same-origin` statt `no-referrer`: mit `no-referrer` schickt
der Browser bei eigenen POSTs `Origin: null`, und die Herkunftsprüfung hätte
jede Anmeldung abgewiesen.

## Kontingent

`llb_quota` liegt als JSON unter `phptmp/chat/quota.json`, ein Tagesschlüssel
mit UTC-Datum. Gezählt wird vor der Frage (Reserve) und nach der Antwort
abgebucht (Token, Kosten). Grenzen aus `phptmp/llb-chat.env`:
`CHAT_MAX_FRAGEN_TAG` (30), `CHAT_MAX_FRAGEN_MINUTE` (3),
`CHAT_MAX_GLOBAL_TAG` (500). 429 mit eigener Meldung, nie ein stiller Abbruch.

## Verlauf und Konto

`phptmp/chat/log/<konto>.jsonl` hält je Frage: Zeit, Frage, Antwort,
Werkzeuge, Token, Kosten, Dauer. Der Nutzer sieht seine Fragen unter
`/de/chat/verlauf/` und löscht einzeln oder alles; das Konto nennt E-Mail,
Dabei-seit, Verbrauch und Geräte, kann alle Geräte abmelden und das Konto
samt Verlauf löschen. Die Charakter-Zusammenfassung wird nie protokolliert.
Aufbewahrung 90 Tage, `ChatKonto::aufraeumen()` räumt Codes, Sessions und alte
Einträge ab; der Cron ruft es mit auf.

## Die Mail

`ChatKonto::mailHtml()` baut eine schlichte HTML-Mail im Seitenlook: warme
Fläche, Karte mit Rand, Serif-Überschrift, Code in großer Monospace-Type, ein
goldener Knopf zum Chat, Fußzeile mit Adresse und Hinweis „nicht angefordert?
ignorieren“. Dazu eine Textfassung (`mailText`) für Clients ohne HTML. Keine
Bilder, kein Tracking, alles inline — Mailprogramme laden nichts nach. Texte
in DE/EN/FR, passend zur Sprache der Anmeldeseite.

## Dateien

| Datei | Aufgabe |
|---|---|
| `php/src/ChatSeite.php` | Seiten und API, Anmeldung, Guard, Kontingent, Protokoll |
| `php/src/ChatKonto.php` | Speicher, Codes, Sessions, Kontingent, Verlauf, Mail |
| `web/katalogchat.js` | Deep Chat, Spielstand-Schalter, Kostenzeile |
| `web/katalogchat.css` | Look der Seiten |
| `web/deep-chat/` | Deep Chat 2.5.1 (MIT), unverändert mit Lizenz und Herkunft |
| `php/public/index.php` | fängt `/<lang>/chat/…` vor dem Router ab |

## Lokal prüfen

```bash
python3 tools/lokalserver.py
python3 -m unittest tests.test_chatkonto
node tests/browser_chat_konto.js http://127.0.0.1:8817      # Testmodus, zeigt den Code
```

`CHAT_OTP_TESTMODUS=1` in `phptmp/llb-chat.env` zeigt den Code auf der
Code-Seite statt ihn zu mailen; ohne Schalter wird gemailt (SMTP aus
`phptmp/llb-feedback.env`). Die Seite ist `noindex`, steht nicht in der
Navigation und nicht in der Sitemap.
