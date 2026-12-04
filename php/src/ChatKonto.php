<?php

declare(strict_types=1);

namespace Llb;

use RuntimeException;

/**
 * Accounts for the catalogue chat, kept in files under phptmp/chat.
 *
 * Login is a six-digit code sent by mail; there are no passwords and no
 * external provider. A session is a random token in a cookie, stored as its
 * SHA-256 hash. The store writes whole JSON documents behind an exclusive
 * lock, which is enough for one host and a handful of testers; the SQL schema
 * for a busy site is a separate step.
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

    public function __construct(
        private string $verzeichnis,
        private array $einstellungen = [],
        private string $basis = 'https://llb.sirhexalot.de',
    ) {
        if (!is_dir($this->verzeichnis)) {
            @mkdir($this->verzeichnis, 0775, true);
        }
        @chmod($this->verzeichnis, 0775);
        foreach (['log'] as $unter) {
            if (!is_dir($this->verzeichnis . '/' . $unter)) {
                @mkdir($this->verzeichnis . '/' . $unter, 0775, true);
            }
        }
    }

    private function pfeffer(): string
    {
        $datei = $this->verzeichnis . '/pfeffer';
        if (!is_file($datei)) {
            @file_put_contents($datei, bin2hex(random_bytes(32)), LOCK_EX);
            @chmod($datei, 0600);
        }
        $wert = trim((string) @file_get_contents($datei));
        return $wert !== '' ? $wert : 'llb-chat';
    }

    private function lies(string $name, array $vorgabe = []): array
    {
        $datei = $this->verzeichnis . '/' . $name . '.json';
        if (!is_file($datei)) {
            return $vorgabe;
        }
        $roh = @file_get_contents($datei);
        $daten = is_string($roh) && $roh !== '' ? json_decode($roh, true) : null;
        return is_array($daten) ? $daten : $vorgabe;
    }

    /** Read-modify-write under one lock per document. */
    private function aendere(string $name, callable $aenderung): mixed
    {
        $sperre = @fopen($this->verzeichnis . '/' . $name . '.lock', 'c');
        if ($sperre === false || !flock($sperre, LOCK_EX)) {
            if (is_resource($sperre)) {
                fclose($sperre);
            }
            throw new RuntimeException('Speicher nicht erreichbar');
        }
        try {
            $daten = $this->lies($name);
            $ergebnis = $aenderung($daten);
            $datei = $this->verzeichnis . '/' . $name . '.json';
            $temp = $datei . '.' . bin2hex(random_bytes(4));
            file_put_contents($temp, (string) json_encode($daten, JSON_UNESCAPED_UNICODE));
            @chmod($temp, 0600);
            rename($temp, $datei);
            return $ergebnis;
        } finally {
            flock($sperre, LOCK_UN);
            fclose($sperre);
        }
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
        $ipHash = hash('sha256', $ip . '|' . $this->pfeffer());
        $antwort = $this->aendere('otp', function (array &$daten) use ($email, $ipHash, $jetzt): array {
            $alt = $daten[$email] ?? null;
            if (is_array($alt)) {
                if ($jetzt - (int) ($alt['gesendet'] ?? 0) < self::CODE_ABSTAND) {
                    return ['ok' => false, 'grund' => 'abstand', 'code' => null];
                }
                $stunde = array_values(array_filter($alt['stempel'] ?? [],
                    static fn ($t): bool => is_int($t) && $jetzt - $t < 3600));
                if (count($stunde) >= self::CODE_STUNDE) {
                    return ['ok' => false, 'grund' => 'stunde', 'code' => null];
                }
            } else {
                $stunde = [];
            }
            $stunde[] = $jetzt;
            $code = (string) random_int(100000, 999999);
            $daten[$email] = [
                'hash' => hash_hmac('sha256', $code, $this->pfeffer()),
                'ablauf' => $jetzt + self::CODE_MINUTEN * 60,
                'versuche' => 0,
                'gesendet' => $jetzt,
                'stempel' => $stunde,
                'ip' => $ipHash,
            ];
            return ['ok' => true, 'grund' => '', 'code' => $code];
        });
        if (!$antwort['ok']) {
            return $antwort;
        }
        // Only the test mode hands the code back; the live page mails it.
        if (($this->einstellungen['CHAT_OTP_TESTMODUS'] ?? '0') === '1') {
            return $antwort;
        }
        $this->sendeCode($email, (string) $antwort['code'], $sprache);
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
        $geprueft = $this->aendere('otp', function (array &$daten) use ($email, $code, $jetzt): string {
            $eintrag = $daten[$email] ?? null;
            if (!is_array($eintrag) || $jetzt > (int) ($eintrag['ablauf'] ?? 0)) {
                return 'abgelaufen';
            }
            if ((int) ($eintrag['versuche'] ?? 0) >= self::CODE_VERSUCHE) {
                return 'versuche';
            }
            $erwartet = (string) ($eintrag['hash'] ?? '');
            $passt = hash_equals($erwartet, hash_hmac('sha256', $code, $this->pfeffer()));
            if (!$passt) {
                $daten[$email]['versuche'] = (int) ($eintrag['versuche'] ?? 0) + 1;
                return 'falsch';
            }
            unset($daten[$email]);
            return 'ok';
        });
        if ($geprueft !== 'ok') {
            return ['ok' => false, 'grund' => $geprueft, 'token' => null, 'benutzer' => null];
        }

        $benutzer = $this->aendere('users', function (array &$daten) use ($email, $jetzt): array {
            foreach ($daten as $id => $eintrag) {
                if (($eintrag['email'] ?? '') === $email) {
                    $daten[$id]['last'] = $jetzt;
                    return $daten[$id];
                }
            }
            $id = bin2hex(random_bytes(8));
            $daten[$id] = ['id' => $id, 'email' => $email, 'created' => $jetzt,
                           'last' => $jetzt, 'status' => 'aktiv'];
            return $daten[$id];
        });
        if (($benutzer['status'] ?? 'aktiv') !== 'aktiv') {
            return ['ok' => false, 'grund' => 'gesperrt', 'token' => null, 'benutzer' => null];
        }

        $token = bin2hex(random_bytes(32));
        $hash = hash('sha256', $token);
        $dieser = $this->aendere('sessions', function (array &$daten) use ($hash, $benutzer, $jetzt, $geraet, $ip): string {
            foreach ($daten as $key => $sitzung) {
                if (($sitzung['uid'] ?? '') === $benutzer['id'] && ($sitzung['geraet'] ?? '') === $geraet) {
                    unset($daten[$key]);
                }
            }
            $daten[$hash] = ['uid' => $benutzer['id'], 'created' => $jetzt, 'seen' => $jetzt,
                             'exp' => $jetzt + self::SESSION_TAGE * 86400,
                             'geraet' => $geraet, 'ip' => hash('sha256', $ip . '|' . $this->pfeffer())];
            return $hash;
        });
        return ['ok' => true, 'grund' => '', 'token' => $token, 'benutzer' => $benutzer];
    }

    public function signiere(string $wert): string
    {
        $makro = hash_hmac('sha256', $wert, $this->pfeffer());
        return rtrim(strtr(base64_encode($wert . '|' . $makro), '+/', '-_'), '=');
    }

    public function pruefe(string $signiert, int $maxAlter = 1800): ?array
    {
        $roh = base64_decode(strtr($signiert, '-_', '+/'), true);
        if (!is_string($roh) || !str_contains($roh, '|')) {
            return null;
        }
        [$wert, $makro] = explode('|', $roh, 2);
        if (!hash_equals(hash_hmac('sha256', $wert, $this->pfeffer()), $makro)) {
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
        $hash = hash('sha256', $token);
        $sitzung = $this->lies('sessions')[$hash] ?? null;
        if (!is_array($sitzung) || (int) ($sitzung['exp'] ?? 0) < time()) {
            return null;
        }
        $benutzer = $this->lies('users')[$sitzung['uid']] ?? null;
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
        $jetzt = time();
        $this->aendere('sessions', function (array &$daten) use ($hash, $jetzt): void {
            if (isset($daten[$hash]) && $jetzt - (int) ($daten[$hash]['seen'] ?? 0) > 300) {
                $daten[$hash]['seen'] = $jetzt;
                $daten[$hash]['exp'] = $jetzt + self::SESSION_TAGE * 86400;
            }
        });
    }

    public function abmelden(?string $token): void
    {
        if (!is_string($token) || $token === '') {
            return;
        }
        $hash = hash('sha256', $token);
        $this->aendere('sessions', function (array &$daten) use ($hash): void {
            unset($daten[$hash]);
        });
    }

    public function alleAbmelden(string $uid): void
    {
        $this->aendere('sessions', function (array &$daten) use ($uid): void {
            foreach ($daten as $key => $sitzung) {
                if (($sitzung['uid'] ?? '') === $uid) {
                    unset($daten[$key]);
                }
            }
        });
    }

    /** @return list<array<string,mixed>> */
    public function sitzungen(string $uid): array
    {
        $liste = [];
        foreach ($this->lies('sessions') as $hash => $sitzung) {
            if (($sitzung['uid'] ?? '') !== $uid) {
                continue;
            }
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
        $tag = gmdate('Y-m-d');
        $maxTag = (int) ($this->einstellungen['CHAT_MAX_FRAGEN_TAG'] ?? 30);
        $maxMinute = (int) ($this->einstellungen['CHAT_MAX_FRAGEN_MINUTE'] ?? 3);
        $global = (int) ($this->einstellungen['CHAT_MAX_GLOBAL_TAG'] ?? 500);
        $jetzt = time();
        return $this->aendere('quota', function (array &$daten) use ($uid, $tag, $jetzt, $maxTag, $maxMinute, $global): array {
            if (($daten['tag'] ?? '') !== $tag) {
                $daten = ['tag' => $tag, 'global' => 0, 'nutzer' => []];
            }
            $eintrag = $daten['nutzer'][$uid] ?? ['n' => 0, 'in' => 0, 'aus' => 0, 'kosten' => 0.0, 'stempel' => []];
            $stempel = array_values(array_filter($eintrag['stempel'] ?? [],
                static fn ($t): bool => is_int($t) && $jetzt - $t < 60));
            if (count($stempel) >= $maxMinute) {
                return ['ok' => false, 'grund' => 'minute', 'rest' => max(0, $maxTag - (int) $eintrag['n'])];
            }
            if ((int) $eintrag['n'] >= $maxTag) {
                return ['ok' => false, 'grund' => 'tag', 'rest' => 0];
            }
            if ((int) $daten['global'] >= $global) {
                return ['ok' => false, 'grund' => 'global', 'rest' => max(0, $maxTag - (int) $eintrag['n'])];
            }
            $stempel[] = $jetzt;
            $eintrag['n'] = (int) $eintrag['n'] + 1;
            $eintrag['stempel'] = $stempel;
            $daten['nutzer'][$uid] = $eintrag;
            $daten['global'] = (int) $daten['global'] + 1;
            return ['ok' => true, 'grund' => '', 'rest' => max(0, $maxTag - (int) $eintrag['n'])];
        });
    }

    public function abbuchen(string $uid, int $ein, int $aus, float $kosten): void
    {
        $tag = gmdate('Y-m-d');
        $this->aendere('quota', function (array &$daten) use ($uid, $tag, $ein, $aus, $kosten): void {
            if (($daten['tag'] ?? '') !== $tag) {
                $daten = ['tag' => $tag, 'global' => 0, 'nutzer' => []];
            }
            $eintrag = $daten['nutzer'][$uid] ?? ['n' => 0, 'in' => 0, 'aus' => 0, 'kosten' => 0.0, 'stempel' => []];
            $eintrag['in'] = (int) $eintrag['in'] + $ein;
            $eintrag['aus'] = (int) $eintrag['aus'] + $aus;
            $eintrag['kosten'] = (float) $eintrag['kosten'] + $kosten;
            $daten['nutzer'][$uid] = $eintrag;
        });
    }

    /** @return array{n:int, in:int, aus:int, kosten:float, rest:int, max:int, global:bool} */
    public function stand(string $uid): array
    {
        $daten = $this->lies('quota');
        $tag = gmdate('Y-m-d');
        $eintrag = ($daten['tag'] ?? '') === $tag ? ($daten['nutzer'][$uid] ?? []) : [];
        $max = (int) ($this->einstellungen['CHAT_MAX_FRAGEN_TAG'] ?? 30);
        $n = (int) ($eintrag['n'] ?? 0);
        return ['n' => $n, 'in' => (int) ($eintrag['in'] ?? 0), 'aus' => (int) ($eintrag['aus'] ?? 0),
                'kosten' => (float) ($eintrag['kosten'] ?? 0.0), 'rest' => max(0, $max - $n), 'max' => $max,
                'global' => ($daten['tag'] ?? '') === $tag && (int) ($daten['global'] ?? 0)
                    >= (int) ($this->einstellungen['CHAT_MAX_GLOBAL_TAG'] ?? 500)];
    }

    public function protokolliere(string $uid, string $frage, string $antwort, array $werkzeuge,
                                 array $kosten, float $dauer): void
    {
        $eintrag = [
            'id' => bin2hex(random_bytes(6)),
            'zeit' => time(),
            'frage' => mb_substr($frage, 0, self::MAX_FRAGE),
            'antwort' => mb_substr($antwort, 0, 6000),
            'werkzeuge' => array_values(array_unique(array_map('strval', $werkzeuge))),
            'ein' => (int) ($kosten['ein'] ?? 0), 'aus' => (int) ($kosten['aus'] ?? 0),
            'cache' => (int) ($kosten['cache'] ?? 0), 'cent' => (float) ($kosten['cent'] ?? 0.0),
            'dauer' => round($dauer, 1),
        ];
        $pfad = $this->verzeichnis . '/log/' . preg_replace('/[^a-f0-9]/', '', $uid) . '.jsonl';
        @file_put_contents($pfad, json_encode($eintrag, JSON_UNESCAPED_UNICODE) . "\n",
                           FILE_APPEND | LOCK_EX);
        @chmod($pfad, 0600);
    }

    /** @return list<array<string,mixed>> newest first */
    public function verlauf(string $uid, int $max = 100): array
    {
        $pfad = $this->verzeichnis . '/log/' . preg_replace('/[^a-f0-9]/', '', $uid) . '.jsonl';
        if (!is_file($pfad)) {
            return [];
        }
        $zeilen = file($pfad, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) ?: [];
        $liste = [];
        foreach (array_reverse($zeilen) as $zeile) {
            $eintrag = json_decode($zeile, true);
            if (is_array($eintrag)) {
                $liste[] = $eintrag;
            }
            if (count($liste) >= $max) {
                break;
            }
        }
        return $liste;
    }

    public function loescheEintrag(string $uid, string $id): void
    {
        $pfad = $this->verzeichnis . '/log/' . preg_replace('/[^a-f0-9]/', '', $uid) . '.jsonl';
        if (!is_file($pfad)) {
            return;
        }
        $behalten = [];
        foreach (file($pfad, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) ?: [] as $zeile) {
            $eintrag = json_decode($zeile, true);
            if (!is_array($eintrag) || ($eintrag['id'] ?? '') !== $id) {
                $behalten[] = $zeile;
            }
        }
        file_put_contents($pfad, $behalten === [] ? '' : implode("\n", $behalten) . "\n", LOCK_EX);
    }

    public function loescheVerlauf(string $uid): void
    {
        $pfad = $this->verzeichnis . '/log/' . preg_replace('/[^a-f0-9]/', '', $uid) . '.jsonl';
        @unlink($pfad);
    }

    /** Remove the account with everything it owns. */
    public function loescheKonto(string $uid): void
    {
        $this->alleAbmelden($uid);
        $this->loescheVerlauf($uid);
        $this->aendere('users', function (array &$daten) use ($uid): void {
            unset($daten[$uid]);
        });
        $this->aendere('quota', function (array &$daten) use ($uid): void {
            unset($daten['nutzer'][$uid]);
        });
    }

    /** Expired codes and sessions, and log entries older than the retention. */
    public function aufraeumen(): void
    {
        $jetzt = time();
        $this->aendere('otp', function (array &$daten) use ($jetzt): void {
            foreach ($daten as $email => $eintrag) {
                if ((int) ($eintrag['ablauf'] ?? 0) + 3600 < $jetzt) {
                    unset($daten[$email]);
                }
            }
        });
        $this->aendere('sessions', function (array &$daten) use ($jetzt): void {
            foreach ($daten as $hash => $sitzung) {
                if ((int) ($sitzung['exp'] ?? 0) < $jetzt) {
                    unset($daten[$hash]);
                }
            }
        });
        $grenze = $jetzt - self::VERLAUF_TAGE * 86400;
        foreach (glob($this->verzeichnis . '/log/*.jsonl') ?: [] as $pfad) {
            $behalten = [];
            foreach (file($pfad, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) ?: [] as $zeile) {
                $eintrag = json_decode($zeile, true);
                if (is_array($eintrag) && (int) ($eintrag['zeit'] ?? 0) >= $grenze) {
                    $behalten[] = $zeile;
                }
            }
            file_put_contents($pfad, $behalten === [] ? '' : implode("\n", $behalten) . "\n", LOCK_EX);
        }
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
