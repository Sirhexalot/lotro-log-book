<?php

declare(strict_types=1);

namespace Llb;

use Throwable;

/**
 * The catalogue chat with a real account: e-mail code, session, daily quota,
 * own history. Reached at /de/chat/, /en/chat/, /fr/chat/.
 *
 * The page is its own small application: it does not use the Twig shell because
 * it owns a session, must never be cached and is not part of the navigation
 * yet. It keeps the site's look through the shared tokens and Deep Chat.
 */
final class ChatSeite
{
    private const COOKIE = 'llbchat';
    private const PENDING = 'llbchat_mail';

    private ChatKonto $konto;
    private array $config;
    private ?string $token;
    private ?array $benutzer = null;

    public function __construct(
        private Catalogue $catalogue,
        private Data $data,
        private string $root,
        private string $web,
        private string $lang,
        private string $basis,
    ) {
        $this->config = array_merge(
            ChatProbe::konfiguration($root . '/phptmp/llb-chat.env'),
            ChatProbe::konfiguration($root . '/phptmp/llb-chat-konto.env'),
        );
        $this->konto = new ChatKonto($root . '/phptmp/chat', $this->config, $basis);
        $this->token = isset($_COOKIE[self::COOKIE]) && is_string($_COOKIE[self::COOKIE])
            ? $_COOKIE[self::COOKIE] : null;
        $this->benutzer = $this->konto->benutzer($this->token);
        if ($this->benutzer !== null) {
            $this->konto->beruehren($this->token);
        }
    }

    /** Handle one request below /<lang>/chat/. */
    public function handle(string $sub, array $server, array $post): void
    {
        header('Cache-Control: private, no-store, max-age=0, must-revalidate');
        header('X-Robots-Tag: noindex, nofollow, noarchive');
        header('Referrer-Policy: same-origin');
        if ($sub === 'api') {
            $this->api($server);
            return;
        }
        if (($server['REQUEST_METHOD'] ?? 'GET') === 'POST') {
            if (!$this->herkunftPasst($server)) {
                $this->fehler(403, 'Fremde Herkunft.');
                return;
            }
            $aktion = (string) ($post['aktion'] ?? '');
            if ($aktion === 'code_anfordern') {
                $this->codeAnfordern($post);
                return;
            }
            if ($aktion === 'code_bestaetigen') {
                $this->codeBestaetigen($post, $server);
                return;
            }
            if ($aktion === 'abmelden') {
                $this->konto->abmelden($this->token);
                $this->loescheCookies();
                $this->weiter('/' . $this->lang . '/chat/');
                return;
            }
            if ($this->benutzer !== null) {
                if ($aktion === 'verlauf_loeschen') {
                    $this->konto->loescheEintrag($this->benutzer['id'], (string) ($post['id'] ?? ''));
                    $this->weiter('/' . $this->lang . '/chat/verlauf/');
                    return;
                }
                if ($aktion === 'verlauf_alles') {
                    $this->konto->loescheVerlauf($this->benutzer['id']);
                    $this->weiter('/' . $this->lang . '/chat/verlauf/');
                    return;
                }
                if ($aktion === 'alle_geraete') {
                    $this->konto->alleAbmelden($this->benutzer['id']);
                    $this->loescheCookies();
                    $this->weiter('/' . $this->lang . '/chat/anmelden/');
                    return;
                }
                if ($aktion === 'konto_loeschen') {
                    $this->konto->loescheKonto($this->benutzer['id']);
                    $this->loescheCookies();
                    $this->weiter('/' . $this->lang . '/chat/');
                    return;
                }
            }
        }
        match ($sub) {
            '' => $this->benutzer === null ? $this->anmeldeseite() : $this->chatseite(),
            'anmelden' => $this->anmeldeseite(),
            'code' => $this->codeseite(),
            'verlauf' => $this->benutzer === null ? $this->anmeldeseite() : $this->verlaufsseite(),
            'konto' => $this->benutzer === null ? $this->anmeldeseite() : $this->kontoseite(),
            'abmelden' => $this->anmeldeseite(),
            default => $this->fehler(404, 'Nicht gefunden.'),
        };
    }

    // ------------------------------------------------------------- actions

    private function codeAnfordern(array $post): void
    {
        $email = trim((string) ($post['email'] ?? ''));
        $ergebnis = $this->konto->codeAnfordern($email, (string) ($_SERVER['REMOTE_ADDR'] ?? ''), $this->lang);
        if (!$ergebnis['ok']) {
            $this->seite($this->t('anmelden'), $this->anmeldeformular($email, $ergebnis['grund']));
            return;
        }
        $dieses = ['email' => mb_strtolower($email), 'zeit' => time()];
        if (($this->config['CHAT_OTP_TESTMODUS'] ?? '0') === '1' && $ergebnis['code'] !== null) {
            $dieses['code'] = $ergebnis['code'];
        }
        $this->setzeCookie(self::PENDING, $this->konto->signiere((string) json_encode($dieses)), 1800);
        $this->weiter('/' . $this->lang . '/chat/code/');
    }

    private function codeBestaetigen(array $post, array $server): void
    {
        $ausstehend = $this->ausstehend();
        if ($ausstehend === null) {
            $this->weiter('/' . $this->lang . '/chat/anmelden/');
            return;
        }
        $ergebnis = $this->konto->codeBestaetigen(
            (string) $ausstehend['email'], (string) ($post['code'] ?? ''),
            (string) ($server['REMOTE_ADDR'] ?? ''), $this->geraet($server));
        if (!$ergebnis['ok']) {
            $this->seite($this->t('code'), $this->codeformular($ergebnis['grund']));
            return;
        }
        // A fresh token gets a fixed name so it cannot be fixated from outside.
        setcookie(self::COOKIE, (string) $ergebnis['token'], [
            'expires' => time() + 30 * 86400, 'path' => '/', 'secure' => $this->istHttps(),
            'httponly' => true, 'samesite' => 'Lax',
        ]);
        $this->setzeCookie(self::PENDING, '', -3600);
        $this->weiter('/' . $this->lang . '/chat/');
    }

    private function api(array $server): void
    {
        header('Content-Type: application/json; charset=utf-8');
        if (($server['REQUEST_METHOD'] ?? '') !== 'POST') {
            $this->json(405, ['fehler' => 'Nur POST.']);
            return;
        }
        if (!$this->herkunftPasst($server)) {
            $this->json(403, ['fehler' => 'Fremde Herkunft.']);
            return;
        }
        if ($this->benutzer === null) {
            $this->json(401, ['fehler' => 'Bitte anmelden.', 'anmelden' => '/' . $this->lang . '/chat/anmelden/']);
            return;
        }
        $roh = file_get_contents('php://input', false, null, 0, 65536);
        $daten = is_string($roh) ? json_decode($roh, true) : null;
        if (!is_array($daten) || !is_array($daten['verlauf'] ?? null) || $daten['verlauf'] === []) {
            $this->json(400, ['fehler' => 'Keine Frage.']);
            return;
        }
        $verlauf = array_slice($daten['verlauf'], -30);
        $sprache = is_string($daten['sprache'] ?? null) && in_array($daten['sprache'], Catalogue::LANGS, true)
            ? $daten['sprache'] : $this->lang;
        $grenze = $this->konto->kontingent($this->benutzer['id']);
        if (!$grenze['ok']) {
            $this->json(429, ['fehler' => $this->kontingentText($grenze['grund']), 'rest' => $grenze['rest']]);
            return;
        }
        $spielstand = ChatProbe::spielstandSaeubern($daten['spielstand'] ?? null, $sprache);
        @set_time_limit(120);
        $beginn = microtime(true);
        try {
            $chat = new ChatProbe($this->config, $this->catalogue, $this->data);
            $ergebnis = $chat->frage($verlauf, $sprache, $spielstand);
        } catch (Throwable $fehler) {
            $meldung = mb_substr($fehler->getMessage(), 0, 300);
            error_log('llb-chat-konto: ' . $meldung);
            @file_put_contents($this->root . '/phptmp/chat/fehler.log',
                json_encode(['zeit' => gmdate('c'), 'fehler' => $meldung], JSON_UNESCAPED_UNICODE) . "\n",
                FILE_APPEND | LOCK_EX);
            $this->json(502, ['fehler' => 'Der Assistent antwortet gerade nicht. Bitte noch einmal versuchen.']);
            return;
        }
        $frage = '';
        foreach (array_reverse($verlauf) as $beitrag) {
            if (($beitrag['role'] ?? '') === 'user') {
                $frage = (string) ($beitrag['content'] ?? '');
                break;
            }
        }
        $this->konto->abbuchen($this->benutzer['id'], [
            'ein' => (int) ($ergebnis['kosten']['ein'] ?? 0),
            'aus' => (int) ($ergebnis['kosten']['aus'] ?? 0),
            'cache' => (int) ($ergebnis['kosten']['cache'] ?? 0),
            'cent' => (float) ($ergebnis['kosten']['cent'] ?? 0.0),
        ]);
        $this->konto->protokolliere($this->benutzer['id'], $frage, (string) $ergebnis['antwort'],
            $ergebnis['werkzeuge'], $ergebnis['kosten'], microtime(true) - $beginn);
        $stand = $this->konto->stand($this->benutzer['id']);
        $ergebnis['rest'] = $stand['rest'];
        $this->json(200, $ergebnis);
    }

    // -------------------------------------------------------------- pages

    private function chatseite(): void
    {
        $stand = $this->konto->stand($this->benutzer['id']);
        $kopf = $this->kopf($this->t('chat'));
        $inhalt = '<section class="kchat-flaeche"><deep-chat id="chat"></deep-chat></section>'
            . '<p class="kchat-meta" id="meta" hidden></p>'
            . '<p class="kchat-quote" id="quote" data-max="' . (int) $stand['max'] . '">'
            . htmlspecialchars(sprintf($this->t('rest'), $stand['rest'], $stand['max'])) . '</p>'
            . '<label class="kchat-opt" id="spielstand-opt" hidden>'
            . '<input type="checkbox" id="spielstand" checked>'
            . '<span><strong id="spielstand-name">' . htmlspecialchars($this->t('stand')) . '</strong>'
            . '<span class="kchat-opt-hinweis">' . htmlspecialchars($this->t('stand_hinweis')) . '</span></span></label>'
            . '<div class="kchat-beispiele">' . $this->beispiele() . '</div>';
        $this->seite($this->t('chat'), $kopf . $inhalt, true);
    }

    private function anmeldeseite(): void
    {
        $this->seite($this->t('anmelden'), $this->anmeldeformular('', ''));
    }

    private function codeseite(): void
    {
        $ausstehend = $this->ausstehend();
        if ($ausstehend === null) {
            $this->weiter('/' . $this->lang . '/chat/anmelden/');
            return;
        }
        $this->seite($this->t('code'), $this->codeformular(''));
    }

    private function verlaufsseite(): void
    {
        $eintraege = $this->konto->verlauf($this->benutzer['id']);
        $html = $this->kopf($this->t('verlauf'));
        if ($eintraege === []) {
            $html .= '<p class="kchat-leer">' . htmlspecialchars($this->t('leer')) . '</p>';
        } else {
            $html .= '<form method="post" class="kchat-aktion">'
                . $this->csrfFeld() . '<input type="hidden" name="aktion" value="verlauf_alles">'
                . '<button class="llb-knopf" data-art="rand" type="submit">'
                . htmlspecialchars($this->t('alles_loeschen')) . '</button></form>';
            foreach ($eintraege as $eintrag) {
                $html .= '<article class="kchat-verlauf"><div class="kchat-verlauf-kopf">'
                    . '<strong>' . htmlspecialchars(mb_substr((string) $eintrag['frage'], 0, 120)) . '</strong>'
                    . '<span>' . htmlspecialchars(date('d.m.Y H:i', (int) $eintrag['zeit'])) . '</span></div>'
                    . '<div class="kchat-verlauf-text">' . $this->miniMarkdown((string) $eintrag['antwort']) . '</div>'
                    . '<form method="post" class="kchat-aktion">' . $this->csrfFeld()
                    . '<input type="hidden" name="aktion" value="verlauf_loeschen">'
                    . '<input type="hidden" name="id" value="' . htmlspecialchars((string) $eintrag['id']) . '">'
                    . '<button class="kchat-chip" type="submit">' . htmlspecialchars($this->t('loeschen')) . '</button>'
                    . '</form></article>';
            }
        }
        $this->seite($this->t('verlauf'), $html);
    }

    private function kontoseite(): void
    {
        $stand = $this->konto->stand($this->benutzer['id']);
        $sitzungen = $this->konto->sitzungen($this->benutzer['id']);
        $html = $this->kopf($this->t('konto'))
            . '<dl class="llb-fakten"><dt>' . htmlspecialchars($this->t('email')) . '</dt><dd>'
            . htmlspecialchars((string) $this->benutzer['email']) . '</dd>'
            . '<dt>' . htmlspecialchars($this->t('dabei_seit')) . '</dt><dd>'
            . htmlspecialchars(date('d.m.Y', (int) $this->benutzer['created'])) . '</dd>'
            . '<dt>' . htmlspecialchars($this->t('heute')) . '</dt><dd>'
            . htmlspecialchars(sprintf($this->t('verbraucht'), $stand['n'], $stand['max'])) . '</dd>'
            . '<dt>' . htmlspecialchars($this->t('geraete')) . '</dt><dd>' . count($sitzungen) . '</dd></dl>'
            . '<form method="post" class="kchat-aktion">' . $this->csrfFeld()
            . '<input type="hidden" name="aktion" value="alle_geraete">'
            . '<button class="llb-knopf" data-art="rand" type="submit">'
            . htmlspecialchars($this->t('alle_geraete')) . '</button></form>'
            . '<form method="post" class="kchat-aktion kchat-gefahr">' . $this->csrfFeld()
            . '<input type="hidden" name="aktion" value="konto_loeschen">'
            . '<label><input type="checkbox" name="sicher" value="1" required> '
            . htmlspecialchars($this->t('loeschen_bestaetigen')) . '</label>'
            . '<button class="llb-knopf" data-art="gefahr" type="submit">'
            . htmlspecialchars($this->t('konto_loeschen')) . '</button></form>';
        $this->seite($this->t('konto'), $html);
    }

    private function anmeldeformular(string $email, string $grund): string
    {
        $meldung = match ($grund) {
            'abstand' => $this->t('zu_schnell'),
            'stunde' => $this->t('zu_viele'),
            'email' => $this->t('email_falsch'),
            default => '',
        };
        return '<section class="kchat-karte"><h1>' . htmlspecialchars($this->t('anmelden')) . '</h1>'
            . '<p>' . htmlspecialchars($this->t('anmelden_text')) . '</p>'
            . ($meldung !== '' ? '<p class="kchat-fehler">' . htmlspecialchars($meldung) . '</p>' : '')
            . '<form method="post" class="kchat-form">' . $this->csrfFeld()
            . '<input type="hidden" name="aktion" value="code_anfordern">'
            . '<label>' . htmlspecialchars($this->t('email')) . '<input type="email" name="email" required '
            . 'autocomplete="email" value="' . htmlspecialchars($email) . '"></label>'
            . '<button class="llb-knopf" data-art="haupt" type="submit">'
            . htmlspecialchars($this->t('code_senden')) . '</button></form>'
            . '<p class="kchat-klein">' . htmlspecialchars($this->t('kein_konto')) . '</p></section>';
    }

    private function codeformular(string $grund): string
    {
        $ausstehend = $this->ausstehend() ?? ['email' => ''];
        $meldung = match ($grund) {
            'falsch' => $this->t('code_falsch'),
            'abgelaufen' => $this->t('code_abgelaufen'),
            'versuche' => $this->t('code_versuche'),
            'gesperrt' => $this->t('gesperrt'),
            default => '',
        };
        $test = isset($ausstehend['code'])
            ? '<p class="kchat-test">' . htmlspecialchars(sprintf($this->t('testcode'), (string) $ausstehend['code'])) . '</p>'
            : '';
        return '<section class="kchat-karte"><h1>' . htmlspecialchars($this->t('code')) . '</h1>'
            . '<p>' . htmlspecialchars(sprintf($this->t('code_text'), (string) $ausstehend['email'])) . '</p>'
            . $test
            . ($meldung !== '' ? '<p class="kchat-fehler">' . htmlspecialchars($meldung) . '</p>' : '')
            . '<form method="post" class="kchat-form">' . $this->csrfFeld()
            . '<input type="hidden" name="aktion" value="code_bestaetigen">'
            . '<label>' . htmlspecialchars($this->t('code')) . '<input type="text" name="code" inputmode="numeric" '
            . 'pattern="[0-9]{6}" maxlength="6" autocomplete="one-time-code" required autofocus></label>'
            . '<button class="llb-knopf" data-art="haupt" type="submit">'
            . htmlspecialchars($this->t('anmelden')) . '</button></form>'
            . '<form method="post" class="kchat-aktion">' . $this->csrfFeld()
            . '<input type="hidden" name="aktion" value="code_anfordern">'
            . '<input type="hidden" name="email" value="' . htmlspecialchars((string) $ausstehend['email']) . '">'
            . '<button class="kchat-chip" type="submit">' . htmlspecialchars($this->t('neu_senden')) . '</button></form>'
            . '</section>';
    }

    private function kopf(string $titel): string
    {
        $post = fn (string $weg): string => '<form method="post" class="kchat-navform">' . $this->csrfFeld()
            . '<input type="hidden" name="aktion" value="abmelden"><button type="submit" class="kchat-navknopf">'
            . htmlspecialchars($weg) . '</button></form>';
        return '<header class="kchat-kopf"><div><p class="kchat-marke">LOTRO Log Book</p>'
            . '<h1>' . htmlspecialchars($titel) . '</h1></div><nav class="kchat-nav">'
            . '<a href="/' . $this->lang . '/chat/">' . htmlspecialchars($this->t('chat')) . '</a>'
            . '<a href="/' . $this->lang . '/chat/verlauf/">' . htmlspecialchars($this->t('verlauf')) . '</a>'
            . '<a href="/' . $this->lang . '/chat/konto/">' . htmlspecialchars($this->t('konto')) . '</a>'
            . $post($this->t('abmelden')) . '</nav></header>';
    }

    private function beispiele(): string
    {
        $html = '<span>' . htmlspecialchars($this->t('beispiele')) . ':</span>';
        foreach ($this->t('fragen') as $frage) {
            $html .= '<button type="button" class="kchat-chip" data-frage="' . htmlspecialchars($frage) . '">'
                . htmlspecialchars($frage) . '</button>';
        }
        return $html;
    }

    private function seite(string $titel, string $inhalt, bool $chat = false): void
    {
        header('Content-Type: text/html; charset=utf-8');
        $texte = json_encode([
            'fehler' => $this->t('fehler_alle'), 'genutzt' => $this->t('genutzt'),
            'kosten' => $this->t('kosten'), 'platzhalter' => $this->t('platzhalter'),
            'stand' => $this->t('stand'), 'zu_langsam' => $this->t('zu_langsam'),
            'intro' => $this->t('intro'), 'du' => $this->t('du'),
            'rest' => $this->t('rest_js'), 'anmelden' => $this->t('anmelden'),
        ], JSON_UNESCAPED_UNICODE | JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT);
        $api = '/' . $this->lang . '/chat/api/';
        $version = (string) (@filemtime($this->web . '/katalogchat.js') ?: 0);
        echo '<!doctype html><html lang="' . $this->lang . '" data-theme="dark"><head><meta charset="utf-8">'
            . '<meta name="viewport" content="width=device-width, initial-scale=1">'
            . '<meta name="robots" content="noindex, nofollow, noarchive">'
            . '<title>' . htmlspecialchars($titel) . ' – LOTRO Log Book</title>'
            . '<link rel="stylesheet" href="/gemeinsam.css"><link rel="stylesheet" href="/knopf.css">'
            . '<link rel="stylesheet" href="/katalogchat.css">'
            . '<script>(function(){var t="dark";try{var s=localStorage.getItem("mql.theme");'
            . 'if(s==="light"||s==="dark")t=s;}catch(e){}document.documentElement.setAttribute("data-theme",t);})();</script>'
            . '</head><body class="kchat" data-sprache="' . $this->lang . '" data-api="' . $api . '"'
            . ' data-angemeldet="' . ($this->benutzer !== null ? '1' : '0') . '" data-chat="' . ($chat ? '1' : '0') . '">'
            . '<main class="kchat-huelle">' . $inhalt
            . '<footer class="kchat-fuss"><p>' . htmlspecialchars($this->t('fuss')) . '</p>'
            . '<p>' . htmlspecialchars($this->t('ki_hinweis')) . '</p>'
            . '<p><a href="/' . $this->lang . '/im-chat/">' . htmlspecialchars($this->t('guide')) . '</a></p>'
            . '</footer></main>'
            . '<script type="application/json" id="texte">' . $texte . '</script>'
            . '<script src="/speicher.js?v=' . $version . '" defer></script>'
            . '<script type="module" src="/deep-chat/deep-chat.js"></script>'
            . '<script src="/katalogchat.js?v=' . $version . '" defer></script>'
            . '</body></html>';
    }

    // ------------------------------------------------------------- helpers

    private function csrfFeld(): string
    {
        return '';
    }

    private function herkunftPasst(array $server): bool
    {
        $herkunft = (string) ($server['HTTP_ORIGIN'] ?? '');
        if ($herkunft === '') {
            return ($server['HTTP_SEC_FETCH_SITE'] ?? '') !== 'cross-site';
        }
        $erwartet = ($this->istHttps() ? 'https' : 'http') . '://'
            . ($server['HTTP_HOST'] ?? 'llb.sirhexalot.de');
        $passt = rtrim($herkunft, '/') === rtrim($erwartet, '/');
        if (!$passt) {
            @file_put_contents($this->root . '/phptmp/chat/origin.log',
                json_encode(['zeit' => gmdate('c'), 'herkunft' => $herkunft,
                             'erwartet' => $erwartet,
                             'site' => (string) ($server['HTTP_SEC_FETCH_SITE'] ?? '')],
                            JSON_UNESCAPED_UNICODE) . "\n", FILE_APPEND | LOCK_EX);
        }
        return $passt;
    }

    private function istHttps(): bool
    {
        return isset($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off';
    }

    private function setzeCookie(string $name, string $wert, int $sekunden): void
    {
        setcookie($name, $wert, [
            'expires' => time() + $sekunden, 'path' => '/', 'secure' => $this->istHttps(),
            'httponly' => true, 'samesite' => 'Lax',
        ]);
    }

    private function loescheCookies(): void
    {
        $this->setzeCookie(self::COOKIE, '', -3600);
        $this->setzeCookie(self::PENDING, '', -3600);
    }

    private function ausstehend(): ?array
    {
        $wert = $_COOKIE[self::PENDING] ?? null;
        return is_string($wert) ? $this->konto->pruefe($wert) : null;
    }

    private function geraet(array $server): string
    {
        $ua = (string) ($server['HTTP_USER_AGENT'] ?? '');
        $art = preg_match('/Mobile|Android|iPhone|iPad/i', $ua) ? 'Mobil' : 'Rechner';
        return $art . ' · ' . mb_substr($ua, 0, 60);
    }

    private function weiter(string $ziel): void
    {
        header('Location: ' . $ziel, true, 303);
    }

    private function fehler(int $status, string $text): void
    {
        http_response_code($status);
        header('Content-Type: text/plain; charset=utf-8');
        echo $text;
    }

    private function json(int $status, array $daten): void
    {
        http_response_code($status);
        echo json_encode($daten, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    }

    private function miniMarkdown(string $text): string
    {
        $sicher = htmlspecialchars($text, ENT_QUOTES, 'UTF-8');
        $sicher = preg_replace('/\[([^\]]{1,120})\]\((https?:\/\/[^\s)]{4,300})\)/',
            '<a href="$2" rel="noopener">$1</a>', $sicher) ?? $sicher;
        $sicher = preg_replace('/\*\*([^*]{1,200})\*\*/', '<strong>$1</strong>', $sicher) ?? $sicher;
        return '<p>' . nl2br($sicher) . '</p>';
    }

    private function kontingentText(string $grund): string
    {
        return match ($grund) {
            'minute' => $this->t('limit_minute'),
            'global' => $this->t('limit_global'),
            default => $this->t('limit_tag'),
        };
    }

    /** @return mixed */
    private function t(string $schluessel): mixed
    {
        return self::TEXTE[$this->lang][$schluessel] ?? self::TEXTE['de'][$schluessel] ?? $schluessel;
    }

    private const TEXTE = [
        'de' => [
            'chat' => 'Frag den Katalog', 'anmelden' => 'Anmelden', 'code' => 'Code eingeben',
            'verlauf' => 'Meine Fragen', 'konto' => 'Konto', 'abmelden' => 'Abmelden',
            'email' => 'E-Mail', 'code_senden' => 'Code senden', 'neu_senden' => 'Neuen Code senden',
            'anmelden_text' => 'Du bekommst einen sechsstelligen Code per E-Mail. Ein Passwort brauchst du nicht.',
            'kein_konto' => 'Beim ersten Code entsteht dein Konto. Kein Passwort, keine Registrierung.',
            'code_text' => 'Wir haben einen Code an %s geschickt. Er gilt 10 Minuten.',
            'testcode' => 'Testmodus: dein Code lautet %s',
            'code_falsch' => 'Der Code passt nicht. Bitte prüfe die Ziffern.',
            'code_abgelaufen' => 'Der Code ist abgelaufen. Fordere einen neuen an.',
            'code_versuche' => 'Zu viele Versuche. Fordere einen neuen Code an.',
            'gesperrt' => 'Dieses Konto ist gesperrt.',
            'zu_schnell' => 'Bitte warte eine Minute, bevor du einen neuen Code anforderst.',
            'zu_viele' => 'Zu viele Codes in der letzten Stunde. Bitte später erneut.',
            'email_falsch' => 'Bitte gib eine gültige E-Mail-Adresse ein.',
            'rest' => 'Noch %s von %s Fragen heute.', 'rest_js' => 'Noch %s von %s Fragen heute.',
            'verbraucht' => '%s von %s Fragen heute', 'heute' => 'Heute', 'dabei_seit' => 'Dabei seit',
            'geraete' => 'Angemeldete Geräte', 'alle_geraete' => 'Alle Geräte abmelden',
            'konto_loeschen' => 'Konto löschen', 'loeschen_bestaetigen' => 'Ich will Konto und Verlauf löschen.',
            'loeschen' => 'Löschen', 'alles_loeschen' => 'Verlauf löschen',
            'leer' => 'Noch keine Fragen. Stell die erste.',
            'limit_minute' => 'Kurz warten: höchstens drei Fragen pro Minute.',
            'limit_tag' => 'Für heute ist dein Kontingent aufgebraucht. Morgen geht es weiter.',
            'limit_global' => 'Der Chat ist heute ausgelastet. Bitte morgen wieder.',
            'platzhalter' => 'Zum Beispiel: Welche Aufgaben in Bree geben auf Stufe 20 bis 30 einen Bogen?',
            'intro' => 'Frag nach Aufgaben, Taten, Gegenständen, Rezepten, Händlern, Vorkommen oder einer Reise.',
            'du' => 'Du', 'beispiele' => 'Beispiele', 'genutzt' => 'Nachgeschlagen', 'kosten' => 'Kosten',
            'fehler_alle' => 'Das hat nicht geklappt:', 'zu_langsam' => 'Die Antwort hat zu lange gebraucht.',
            'stand' => 'Meinen Spielstand mitsenden',
            'stand_hinweis' => 'Stufe, Klasse, Berufe und Zähler aus deinem lokalen Import gehen mit der Frage an OpenRouter. Der Server speichert sie nicht.',
            'ki_hinweis' => 'Die Antworten sind KI-generiert und können falsch sein. Belege stehen als Link daneben.',
            'fuss' => 'Der Spielstand bleibt in deinem Browser. Gespeichert werden Konto, Verlauf und Zähler.',
            'guide' => 'Lieber einen eigenen Chat verbinden? Anleitung für Claude, Codex und ChatGPT',
            'fragen' => ['Welche Aufgaben in Bree geben auf Stufe 20 bis 30 einen Bogen?',
                         'Wo finde ich Eichenzweige?',
                         'Was kostet die Reise von Tinnudir nach Esteldín?'],
        ],
        'en' => [
            'chat' => 'Ask the catalogue', 'anmelden' => 'Sign in', 'code' => 'Enter code',
            'verlauf' => 'My questions', 'konto' => 'Account', 'abmelden' => 'Sign out',
            'email' => 'Email', 'code_senden' => 'Send code', 'neu_senden' => 'Send a new code',
            'anmelden_text' => 'You receive a six-digit code by email. No password needed.',
            'kein_konto' => 'Your account is created with the first code. No password, no registration.',
            'code_text' => 'We sent a code to %s. It is valid for 10 minutes.',
            'testcode' => 'Test mode: your code is %s',
            'code_falsch' => 'The code does not match. Please check the digits.',
            'code_abgelaufen' => 'The code expired. Request a new one.',
            'code_versuche' => 'Too many attempts. Request a new code.',
            'gesperrt' => 'This account is blocked.',
            'zu_schnell' => 'Please wait a minute before requesting another code.',
            'zu_viele' => 'Too many codes in the last hour. Please try later.',
            'email_falsch' => 'Please enter a valid email address.',
            'rest' => '%s of %s questions left today.', 'rest_js' => '%s of %s questions left today.',
            'verbraucht' => '%s of %s questions today', 'heute' => 'Today', 'dabei_seit' => 'Member since',
            'geraete' => 'Signed-in devices', 'alle_geraete' => 'Sign out everywhere',
            'konto_loeschen' => 'Delete account', 'loeschen_bestaetigen' => 'Delete my account and history.',
            'loeschen' => 'Delete', 'alles_loeschen' => 'Delete history',
            'leer' => 'No questions yet. Ask the first one.',
            'limit_minute' => 'Please wait: at most three questions per minute.',
            'limit_tag' => 'Your quota for today is used up. Continue tomorrow.',
            'limit_global' => 'The chat is at capacity today. Please come back tomorrow.',
            'platzhalter' => 'For example: which quests in Bree give a bow at level 20 to 30?',
            'intro' => 'Ask about quests, deeds, items, recipes, vendors, resources or a journey.',
            'du' => 'You', 'beispiele' => 'Examples', 'genutzt' => 'Looked up', 'kosten' => 'Cost',
            'fehler_alle' => 'That did not work:', 'zu_langsam' => 'The answer took too long.',
            'stand' => 'Send my character along',
            'stand_hinweis' => 'Level, class, professions and counters from your local import go with the question to OpenRouter. The server does not store them.',
            'ki_hinweis' => 'Answers are AI-generated and can be wrong. Evidence is linked next to them.',
            'fuss' => 'The character stays in your browser. We store account, history and counters.',
            'guide' => 'Prefer your own chat? Guide for Claude, Codex and ChatGPT',
            'fragen' => ['Which quests in Bree give a bow at level 20 to 30?',
                         'Where do I find Oak Branches?',
                         'What does the journey from Tinnudir to Esteldín cost?'],
        ],
        'fr' => [
            'chat' => 'Interroger le catalogue', 'anmelden' => 'Se connecter', 'code' => 'Saisir le code',
            'verlauf' => 'Mes questions', 'konto' => 'Compte', 'abmelden' => 'Se déconnecter',
            'email' => 'E-mail', 'code_senden' => 'Envoyer le code', 'neu_senden' => 'Envoyer un nouveau code',
            'anmelden_text' => 'Vous recevez un code à six chiffres par e-mail. Aucun mot de passe.',
            'kein_konto' => 'Votre compte naît avec le premier code. Sans mot de passe ni inscription.',
            'code_text' => 'Nous avons envoyé un code à %s. Valable 10 minutes.',
            'testcode' => 'Mode test : votre code est %s',
            'code_falsch' => 'Le code ne correspond pas. Vérifiez les chiffres.',
            'code_abgelaufen' => 'Le code a expiré. Demandez-en un nouveau.',
            'code_versuche' => 'Trop de tentatives. Demandez un nouveau code.',
            'gesperrt' => 'Ce compte est bloqué.',
            'zu_schnell' => 'Attendez une minute avant de demander un autre code.',
            'zu_viele' => 'Trop de codes dans la dernière heure. Réessayez plus tard.',
            'email_falsch' => 'Saisissez une adresse e-mail valide.',
            'rest' => 'Encore %s questions sur %s aujourd’hui.', 'rest_js' => 'Encore %s questions sur %s.',
            'verbraucht' => '%s sur %s questions aujourd’hui', 'heute' => 'Aujourd’hui', 'dabei_seit' => 'Membre depuis',
            'geraete' => 'Appareils connectés', 'alle_geraete' => 'Déconnecter partout',
            'konto_loeschen' => 'Supprimer le compte', 'loeschen_bestaetigen' => 'Supprimer mon compte et l’historique.',
            'loeschen' => 'Supprimer', 'alles_loeschen' => 'Supprimer l’historique',
            'leer' => 'Aucune question pour l’instant.',
            'limit_minute' => 'Patientez : trois questions par minute au maximum.',
            'limit_tag' => 'Votre quota du jour est épuisé. Continuez demain.',
            'limit_global' => 'Le chat est saturé aujourd’hui. Revenez demain.',
            'platzhalter' => 'Par exemple : quelles quêtes à Bree donnent un arc du niveau 20 à 30 ?',
            'intro' => 'Posez une question sur les quêtes, prouesses, objets, recettes, marchands, gisements ou un voyage.',
            'du' => 'Vous', 'beispiele' => 'Exemples', 'genutzt' => 'Consulté', 'kosten' => 'Coût',
            'fehler_alle' => 'Cela n’a pas fonctionné :', 'zu_langsam' => 'La réponse a mis trop de temps.',
            'stand' => 'Envoyer mon personnage',
            'stand_hinweis' => 'Niveau, classe, métiers et compteurs de votre import local partent avec la question vers OpenRouter. Le serveur ne les stocke pas.',
            'ki_hinweis' => 'Les réponses sont générées par une IA et peuvent être fausses. Les preuves sont liées.',
            'fuss' => 'Le personnage reste dans votre navigateur. Nous stockons compte, historique et compteurs.',
            'guide' => 'Vous préférez votre propre chat ? Guide pour Claude, Codex et ChatGPT',
            'fragen' => ['Quelles quêtes à Bree donnent un arc du niveau 20 à 30 ?',
                         'Où trouver des branches de chêne ?',
                         'Combien coûte le voyage de Tinnudir à Esteldín ?'],
        ],
    ];
}
