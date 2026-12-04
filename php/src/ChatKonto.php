<?php

declare(strict_types=1);

namespace Llb;

use PDO;
use RuntimeException;
use Throwable;

/**
 * Accounts for the catalogue chat: e-mail codes, sessions, quota, history.
 *
 * The domain rules live here, the persistence in a ChatSpeicher: JSON files
 * for the local build (ChatSpeicherDatei), MySQL through PDO for the host
 * (ChatSpeicherSql) as soon as CHAT_DB_DSN is set. Codes and sessions are only
 * ever stored as HMAC/SHA-256, never in clear text.
 */
final class ChatKonto
{
    private const CODE_MINUTEN = 10;
    private const CODE_VERSUCHE = 5;
    private const CODE_ABSTAND = 60;
    private const CODE_STUNDE = 5;
    private const SESSION_TAGE = 30;
    private const VERLAUF_TAGE = 90;
    private const MAX_FRAGE = 2000;

    private ChatSpeicher $speicher;
    private string $pfeffer;
    private ?string $letzteAnfrage = null;

    public function __construct(
        private string $verzeichnis,
        private array $einstellungen = [],
        private string $basis = 'https://llb.sirhexalot.de',
        ?ChatSpeicher $speicher = null,
    ) {
        if (!is_dir($this->verzeichnis)) {
            @mkdir($this->verzeichnis, 0775, true);
        }
        @chmod($this->verzeichnis, 0775);
        $this->speicher = $speicher ?? $this->waehleSpeicher();
        $this->pfeffer = $this->liesPfeffer();
    }

    private function waehleSpeicher(): ChatSpeicher
    {
        $dsn = trim((string) ($this->einstellungen['CHAT_DB_DSN'] ?? ''));
        if ($dsn === '') {
            return new ChatSpeicherDatei($this->verzeichnis);
        }
        try {
            $pdo = new PDO($dsn, (string) ($this->einstellungen['CHAT_DB_USER'] ?? ''),
                (string) ($this->einstellungen['CHAT_DB_PASSWORD'] ?? ''),
                [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]);
        } catch (Throwable $fehler) {
            error_log('llb-chat: Datenbank nicht erreichbar: ' . $fehler->getMessage());
            throw new RuntimeException('Datenbank nicht erreichbar');
        }
        return new ChatSpeicherSql($pdo);
    }

    private function liesPfeffer(): string
    {
        $datei = $this->verzeichnis . '/pfeffer';
        if (!is_file($datei)) {
            @file_put_contents($datei, bin2hex(random_bytes(32)), LOCK_EX);
            @chmod($datei, 0600);
        }
        $wert = trim((string) @file_get_contents($datei));
        return $wert !== '' ? $wert : 'llb-chat';
    }

    private function normalisiere(string $email): string
    {
        return mb_strtolower(trim($email));
    }

    private function gueltigeEmail(string $email): bool
    {
        return (bool) preg_match('/^[^@\s]{1,64}@[^@\s.]{1,190}\.[a-z]{2,24}$/', $email)
            && filter_var($email, FILTER_VALIDATE_EMAIL) !== false;
    }

    /** @return array{ok:bool, grund:string, code:?string} */
    public function codeAnfordern(string $email, string $ip, string $sprache = 'de'): array
    {
        $email = $this->normalisiere($email);
        if (!$this->gueltigeEmail($email)) {
            return ['ok' => false, 'grund' => 'email', 'code' => null];
        }
        $jetzt = time();
        $alt = $this->speicher->otpHolen($email);
        if (is_array($alt) && $jetzt - (int) ($alt['gesendet'] ?? 0) < self::CODE_ABSTAND) {
            return ['ok' => false, 'grund' => 'abstand', 'code' => null];
        }
        if (count($this->speicher->otpStempel($email, $jetzt - 3600)) >= self::CODE_STUNDE) {
            return ['ok' => false, 'grund' => 'stunde', 'code' => null];
        }
        $code = (string) random_int(100000, 999999);
        $this->speicher->otpSetzen($email, [
            'hash' => hash_hmac('sha256', $code, $this->pfeffer),
            'ablauf' => $jetzt + self::CODE_MINUTEN * 60,
            'versuche' => 0,
            'gesendet' => $jetzt,
            'ip' => hash('sha256', $ip . '|' . $this->pfeffer),
        ]);
        $this->speicher->otpStempelSetzen($email, $jetzt);
        if (($this->einstellungen['CHAT_OTP_TESTMODUS'] ?? '0') === '1') {
            return ['ok' => true, 'grund' => '', 'code' => $code];
        }
        $this->sendeCode($email, $code, $sprache);
        return ['ok' => true, 'grund' => '', 'code' => null];
    }

    /** @return array{ok:bool, grund:string, token:?string, benutzer:?array} */
    public function codeBestaetigen(string $email, string $code, string $ip, string $geraet): array
    {
        $email = $this->normalisiere($email);
        $code = preg_replace('/\D+/', '', $code) ?? '';
        if (!$this->gueltigeEmail($email) || strlen($code) !== 6) {
            return ['ok' => false, 'grund' => 'eingabe', 'token' => null, 'benutzer' => null];
        }
        $jetzt = time();
        $eintrag = $this->speicher->otpHolen($email);
        if (!is_array($eintrag) || $jetzt > (int) ($eintrag['ablauf'] ?? 0)) {
            return ['ok' => false, 'grund' => 'abgelaufen', 'token' => null, 'benutzer' => null];
        }
        if ((int) ($eintrag['versuche'] ?? 0) >= self::CODE_VERSUCHE) {
            return ['ok' => false, 'grund' => 'versuche', 'token' => null, 'benutzer' => null];
        }
        $erwartet = (string) ($eintrag['hash'] ?? '');
        if (!hash_equals($erwartet, hash_hmac('sha256', $code, $this->pfeffer))) {
            $eintrag['versuche'] = (int) ($eintrag['versuche'] ?? 0) + 1;
            $this->speicher->otpSetzen($email, $eintrag);
            return ['ok' => false, 'grund' => 'falsch', 'token' => null, 'benutzer' => null];
        }
        $this->speicher->otpWeg($email);

        $benutzer = $this->speicher->nutzerPerEmail($email);
        if ($benutzer === null) {
            $benutzer = ['id' => bin2hex(random_bytes(8)), 'email' => $email, 'created' => $jetzt,
                         'last' => $jetzt, 'status' => 'aktiv'];
            $this->speicher->nutzerAnlegen($benutzer);
        } else {
            $this->speicher->nutzerAktualisieren((string) $benutzer['id'], ['last' => $jetzt]);
            $benutzer['last'] = $jetzt;
        }
        if (($benutzer['status'] ?? 'aktiv') !== 'aktiv') {
            return ['ok' => false, 'grund' => 'gesperrt', 'token' => null, 'benutzer' => null];
        }

        $token = bin2hex(random_bytes(32));
        $hash = hash('sha256', $token);
        foreach ($this->speicher->sitzungenFuer((string) $benutzer['id']) as $sitzung) {
            if (($sitzung['geraet'] ?? '') === $geraet) {
                $this->speicher->sitzungWeg((string) ($sitzung['hash'] ?? ''));
            }
        }
        $this->speicher->sitzungSetzen($hash, [
            'uid' => (string) $benutzer['id'], 'created' => $jetzt, 'seen' => $jetzt,
            'exp' => $jetzt + self::SESSION_TAGE * 86400,
            'geraet' => $geraet, 'ip' => hash('sha256', $ip . '|' . $this->pfeffer),
        ]);
        return ['ok' => true, 'grund' => '', 'token' => $token, 'benutzer' => $benutzer];
    }

    public function signiere(string $wert): string
    {
        $makro = hash_hmac('sha256', $wert, $this->pfeffer);
        return rtrim(strtr(base64_encode($wert . '|' . $makro), '+/', '-_'), '=');
    }

    public function pruefe(string $signiert, int $maxAlter = 1800): ?array
    {
        $roh = base64_decode(strtr($signiert, '-_', '+/'), true);
        if (!is_string($roh) || !str_contains($roh, '|')) {
            return null;
        }
        [$wert, $makro] = explode('|', $roh, 2);
        if (!hash_equals(hash_hmac('sha256', $wert, $this->pfeffer), $makro)) {
            return null;
        }
        $daten = json_decode($wert, true);
        if (!is_array($daten) || (int) ($daten['zeit'] ?? 0) + $maxAlter < time()) {
            return null;
        }
        return $daten;
    }

    public function benutzer(?string $token): ?array
    {
        if (!is_string($token) || $token === '') {
            return null;
        }
        $sitzung = $this->speicher->sitzungHolen(hash('sha256', $token));
        if (!is_array($sitzung) || (int) ($sitzung['exp'] ?? 0) < time()) {
            return null;
        }
        $benutzer = $this->speicher->nutzerPerId((string) $sitzung['uid']);
        if (!is_array($benutzer) || ($benutzer['status'] ?? '') !== 'aktiv') {
            return null;
        }
        return $benutzer;
    }

    public function beruehren(?string $token): void
    {
        if (!is_string($token) || $token === '') {
            return;
        }
        $hash = hash('sha256', $token);
        $sitzung = $this->speicher->sitzungHolen($hash);
        $jetzt = time();
        if (!is_array($sitzung) || $jetzt - (int) ($sitzung['seen'] ?? 0) <= 300) {
            return;
        }
        $sitzung['seen'] = $jetzt;
        $sitzung['exp'] = $jetzt + self::SESSION_TAGE * 86400;
        $this->speicher->sitzungSetzen($hash, $sitzung);
    }

    public function abmelden(?string $token): void
    {
        if (!is_string($token) || $token === '') {
            return;
        }
        $this->speicher->sitzungWeg(hash('sha256', $token));
    }

    public function alleAbmelden(string $uid): void
    {
        $this->speicher->sitzungenWegFuer($uid);
    }

    /** @return list<array<string,mixed>> */
    public function sitzungen(string $uid): array
    {
        $liste = [];
        foreach ($this->speicher->sitzungenFuer($uid) as $sitzung) {
            $liste[] = ['geraet' => (string) ($sitzung['geraet'] ?? ''),
                        'seit' => (int) ($sitzung['created'] ?? 0),
                        'gesehen' => (int) ($sitzung['seen'] ?? 0)];
        }
        usort($liste, static fn (array $a, array $b): int => $b['gesehen'] <=> $a['gesehen']);
        return $liste;
    }

    /** @return array{ok:bool, grund:string, rest:int} */
    public function kontingent(string $uid): array
    {
        $maxTag = (int) ($this->einstellungen['CHAT_MAX_FRAGEN_TAG'] ?? 30);
        $maxMinute = (int) ($this->einstellungen['CHAT_MAX_FRAGEN_MINUTE'] ?? 3);
        $global = (int) ($this->einstellungen['CHAT_MAX_GLOBAL_TAG'] ?? 500);
        $ergebnis = $this->speicher->reservieren($uid, gmdate('Y-m-d'), time(),
            $maxTag, $maxMinute, $global);
        $this->letzteAnfrage = $ergebnis['id'];
        return ['ok' => $ergebnis['ok'], 'grund' => $ergebnis['grund'], 'rest' => $ergebnis['rest']];
    }

    public function abbuchen(string $uid, array $werte): void
    {
        if ($this->letzteAnfrage === null) {
            return;
        }
        $this->speicher->abbuchen($this->letzteAnfrage, $werte);
        $this->letzteAnfrage = null;
    }

    /** @return array{n:int, in:int, aus:int, kosten:float, rest:int, max:int, global:bool} */
    public function stand(string $uid): array
    {
        return $this->speicher->stand($uid, gmdate('Y-m-d'),
            (int) ($this->einstellungen['CHAT_MAX_FRAGEN_TAG'] ?? 30),
            (int) ($this->einstellungen['CHAT_MAX_GLOBAL_TAG'] ?? 500));
    }

    public function protokolliere(string $uid, string $frage, string $antwort, array $werkzeuge,
                                 array $kosten, float $dauer): void
    {
        $this->speicher->verlaufSchreiben([
            'id' => bin2hex(random_bytes(6)),
            'uid' => $uid,
            'zeit' => time(),
            'frage' => mb_substr($frage, 0, self::MAX_FRAGE),
            'antwort' => mb_substr($antwort, 0, 6000),
            'werkzeuge' => array_values(array_unique(array_map('strval', $werkzeuge))),
            'ein' => (int) ($kosten['ein'] ?? 0), 'aus' => (int) ($kosten['aus'] ?? 0),
            'cache' => (int) ($kosten['cache'] ?? 0), 'cent' => (float) ($kosten['cent'] ?? 0.0),
            'dauer' => round($dauer, 1),
        ]);
    }

    /** @return list<array<string,mixed>> */
    public function verlauf(string $uid, int $max = 100): array
    {
        return $this->speicher->verlaufLesen($uid, $max);
    }

    public function loescheEintrag(string $uid, string $id): void
    {
        $this->speicher->verlaufWeg($uid, $id);
    }

    public function loescheVerlauf(string $uid): void
    {
        $this->speicher->verlaufLeeren($uid);
    }

    public function loescheKonto(string $uid): void
    {
        $this->speicher->kontoWeg($uid);
    }

    public function aufraeumen(): void
    {
        $jetzt = time();
        $this->speicher->otpAufraeumen($jetzt);
        $this->speicher->sitzungenAufraeumen($jetzt);
        $this->speicher->verlaufAufraeumen($jetzt - self::VERLAUF_TAGE * 86400);
    }

    private function sendeCode(string $email, string $code, string $sprache): void
    {
        $env = Feedback::readEnv($this->verzeichnis . '/../llb-feedback.env');
        if (!isset($env['LLB_FEEDBACK_SMTP_HOST']) || !isset($env['LLB_FEEDBACK_SMTP_USER'])) {
            throw new RuntimeException('Kein Mailversand eingerichtet');
        }
        $mailer = new \PHPMailer\PHPMailer\PHPMailer(true);
        $mailer->isSMTP();
        $mailer->Host = $env['LLB_FEEDBACK_SMTP_HOST'];
        $mailer->Port = (int) ($env['LLB_FEEDBACK_SMTP_PORT'] ?? 587);
        $mailer->SMTPAuth = true;
        $mailer->Username = $env['LLB_FEEDBACK_SMTP_USER'];
        $mailer->Password = $env['LLB_FEEDBACK_SMTP_PASSWORD'] ?? '';
        $mailer->SMTPSecure = ($env['LLB_FEEDBACK_SMTP_SECURE'] ?? 'tls') === 'ssl'
            ? \PHPMailer\PHPMailer\PHPMailer::ENCRYPTION_SMTPS
            : \PHPMailer\PHPMailer\PHPMailer::ENCRYPTION_STARTTLS;
        $mailer->CharSet = 'UTF-8';
        $mailer->setFrom($env['LLB_FEEDBACK_FROM'] ?? 'llb@sirhexalot.de', 'LOTRO Log Book');
        $mailer->addAddress($email);
        $mailer->isHTML(true);
        $mailer->Subject = self::MAIL[$sprache]['betreff'] ?? self::MAIL['de']['betreff'];
        $mailer->Body = $this->mailHtml($code, $sprache);
        $mailer->AltBody = $this->mailText($code, $sprache);
        $mailer->send();
    }

    private function mailHtml(string $code, string $sprache): string
    {
        $w = self::MAIL[$sprache] ?? self::MAIL['de'];
        $code = htmlspecialchars($code, ENT_QUOTES, 'UTF-8');
        $link = htmlspecialchars($this->basis . '/' . $sprache . '/chat/', ENT_QUOTES, 'UTF-8');
        $schrift = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif";
        $adresse = htmlspecialchars('llb@sirhexalot.de', ENT_QUOTES, 'UTF-8');
        return '<!doctype html><html lang="' . $sprache . '"><head><meta charset="utf-8">'
            . '<meta name="viewport" content="width=device-width,initial-scale=1">'
            . '<title>' . htmlspecialchars($w['betreff'], ENT_QUOTES, 'UTF-8') . '</title></head>'
            . '<body style="margin:0;padding:0;background:#f3f0e8;">'
            . '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
            . 'style="background:#f3f0e8;padding:28px 12px;"><tr><td align="center">'
            . '<table role="presentation" width="600" cellpadding="0" cellspacing="0" '
            . 'style="width:600px;max-width:600px;background:#fffdf7;border:1px solid #d7d0c1;'
            . 'border-radius:6px;overflow:hidden;">'
            . '<tr><td style="padding:30px 34px 0;font-family:' . $schrift . ';font-size:12px;'
            . 'letter-spacing:.14em;text-transform:uppercase;color:#6f6557;">LOTRO Log Book</td></tr>'
            . '<tr><td style="padding:10px 34px 0;font-family:Georgia,\'Times New Roman\',serif;'
            . 'font-size:24px;line-height:1.25;color:#29261f;">' . htmlspecialchars($w['titel'], ENT_QUOTES, 'UTF-8') . '</td></tr>'
            . '<tr><td style="padding:12px 34px 0;font-family:' . $schrift . ';font-size:15px;'
            . 'line-height:1.6;color:#4a443a;">' . htmlspecialchars($w['text'], ENT_QUOTES, 'UTF-8') . '</td></tr>'
            . '<tr><td align="center" style="padding:26px 34px 6px;">'
            . '<div style="display:inline-block;padding:16px 30px;background:#f7f2e6;'
            . 'border:1px solid #d7d0c1;border-radius:6px;font-family:\'SF Mono\',Menlo,Consolas,monospace;'
            . 'font-size:34px;font-weight:700;letter-spacing:.24em;color:#29261f;">' . $code . '</div></td></tr>'
            . '<tr><td style="padding:10px 34px 0;font-family:' . $schrift . ';font-size:13px;'
            . 'line-height:1.6;color:#6f6557;text-align:center;">'
            . htmlspecialchars($w['gueltig'], ENT_QUOTES, 'UTF-8') . '</td></tr>'
            . '<tr><td align="center" style="padding:24px 34px 30px;">'
            . '<a href="' . $link . '" style="display:inline-block;padding:11px 22px;background:#76560c;'
            . 'color:#fffdf7;font-family:' . $schrift . ';font-size:14px;font-weight:600;'
            . 'text-decoration:none;border-radius:5px;">' . htmlspecialchars($w['knopf'], ENT_QUOTES, 'UTF-8') . '</a>'
            . '</td></tr>'
            . '<tr><td style="padding:18px 34px 26px;border-top:1px solid #e5dece;font-family:' . $schrift . ';'
            . 'font-size:12px;line-height:1.6;color:#7a7163;">'
            . htmlspecialchars($w['hinweis'], ENT_QUOTES, 'UTF-8') . '<br>'
            . '<a href="' . $link . '" style="color:#76560c;">' . $link . '</a>'
            . ' &middot; <a href="mailto:' . $adresse . '" style="color:#7a7163;">' . $adresse . '</a>'
            . '</td></tr></table></td></tr></table></body></html>';
    }

    private function mailText(string $code, string $sprache): string
    {
        $w = self::MAIL[$sprache] ?? self::MAIL['de'];
        return $w['titel'] . "\n\n" . $code . "\n\n" . $w['gueltig'] . "\n\n"
            . $this->basis . '/' . $sprache . '/chat/' . "\n\n" . $w['hinweis'] . "\n";
    }

    private const MAIL = [
        'de' => [
            'betreff' => 'Dein Code für den LOTRO Log Book Chat',
            'titel' => 'Dein Anmeldecode',
            'text' => 'Gib diesen Code im Katalog-Chat ein. Er beweist, dass diese Adresse dir gehört.',
            'gueltig' => 'Der Code gilt 10 Minuten und nur einmal.',
            'knopf' => 'Zum Chat',
            'hinweis' => 'Du hast keinen Code angefordert? Dann ignoriere diese Mail, es passiert nichts.',
        ],
        'en' => [
            'betreff' => 'Your code for the LOTRO Log Book chat',
            'titel' => 'Your sign-in code',
            'text' => 'Enter this code in the catalogue chat. It proves that this address is yours.',
            'gueltig' => 'The code is valid for 10 minutes and only once.',
            'knopf' => 'Open the chat',
            'hinweis' => 'Did not request a code? Ignore this mail, nothing happens.',
        ],
        'fr' => [
            'betreff' => 'Votre code pour le chat du LOTRO Log Book',
            'titel' => 'Votre code de connexion',
            'text' => 'Saisissez ce code dans le chat du catalogue. Il prouve que cette adresse est la vôtre.',
            'gueltig' => 'Le code est valable 10 minutes et une seule fois.',
            'knopf' => 'Ouvrir le chat',
            'hinweis' => 'Vous n’avez pas demandé de code ? Ignorez ce message, rien ne se passe.',
        ],
    ];
}
