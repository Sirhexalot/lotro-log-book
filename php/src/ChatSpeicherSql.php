<?php

declare(strict_types=1);

namespace Llb;

use PDO;
use Throwable;

/**
 * MySQL (or SQLite for tests) through PDO: accounts, codes, sessions, quota
 * and history as rows.
 *
 * The statements are portable: no MySQL-only upserts, no stored procedures.
 * Only the begin of a reservation differs — MySQL locks the day row with
 * `FOR UPDATE`, SQLite locks the file with `BEGIN IMMEDIATE`. Schema:
 * deploy/chat-schema.sql.
 */
final class ChatSpeicherSql implements ChatSpeicher
{
    private string $treiber;

    public function __construct(private PDO $pdo)
    {
        $this->treiber = (string) $pdo->getAttribute(PDO::ATTR_DRIVER_NAME);
        $pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
        $pdo->setAttribute(PDO::ATTR_DEFAULT_FETCH_MODE, PDO::FETCH_ASSOC);
    }

    private function transaktion(callable $arbeit): mixed
    {
        if ($this->treiber === 'sqlite') {
            $this->pdo->exec('BEGIN IMMEDIATE');
            try {
                $ergebnis = $arbeit();
                $this->pdo->exec('COMMIT');
                return $ergebnis;
            } catch (Throwable $fehler) {
                $this->pdo->exec('ROLLBACK');
                throw $fehler;
            }
        }
        $this->pdo->beginTransaction();
        try {
            $ergebnis = $arbeit();
            $this->pdo->commit();
            return $ergebnis;
        } catch (Throwable $fehler) {
            if ($this->pdo->inTransaction()) {
                $this->pdo->rollBack();
            }
            throw $fehler;
        }
    }

    /** @return array<string,mixed>|null */
    private function eine(string $sql, array $werte): ?array
    {
        $stmt = $this->pdo->prepare($sql);
        $stmt->execute($werte);
        $zeile = $stmt->fetch();
        return is_array($zeile) ? $zeile : null;
    }

    private function ausfuehren(string $sql, array $werte): void
    {
        $this->pdo->prepare($sql)->execute($werte);
    }

    public function otpHolen(string $email): ?array
    {
        return $this->eine('SELECT email, code_hash AS hash, ablauf, versuche, gesendet, ip'
            . ' FROM llb_chat_otp WHERE email = ?', [$email]);
    }

    public function otpSetzen(string $email, array $eintrag): void
    {
        $this->ausfuehren('DELETE FROM llb_chat_otp WHERE email = ?', [$email]);
        $this->ausfuehren('INSERT INTO llb_chat_otp (email, code_hash, ablauf, versuche, gesendet, ip)'
            . ' VALUES (?, ?, ?, ?, ?, ?)',
            [$email, (string) ($eintrag['hash'] ?? ''), (int) ($eintrag['ablauf'] ?? 0),
             (int) ($eintrag['versuche'] ?? 0), (int) ($eintrag['gesendet'] ?? 0),
             (string) ($eintrag['ip'] ?? '')]);
    }

    public function otpWeg(string $email): void
    {
        $this->ausfuehren('DELETE FROM llb_chat_otp WHERE email = ?', [$email]);
    }

    public function otpStempel(string $email, int $seit): array
    {
        $stmt = $this->pdo->prepare('SELECT zeit FROM llb_chat_otp_stempel WHERE email = ? AND zeit >= ? ORDER BY zeit');
        $stmt->execute([$email, $seit]);
        return array_map('intval', $stmt->fetchAll(PDO::FETCH_COLUMN));
    }

    public function otpStempelSetzen(string $email, int $zeit): void
    {
        $this->ausfuehren('INSERT INTO llb_chat_otp_stempel (email, zeit) VALUES (?, ?)', [$email, $zeit]);
    }

    public function otpAufraeumen(int $vor): void
    {
        $this->ausfuehren('DELETE FROM llb_chat_otp WHERE ablauf < ?', [$vor]);
        $this->ausfuehren('DELETE FROM llb_chat_otp_stempel WHERE zeit < ?', [$vor - 3600]);
    }

    public function nutzerPerEmail(string $email): ?array
    {
        return $this->eine('SELECT id, email, angelegt AS created, zuletzt AS last, status'
            . ' FROM llb_chat_nutzer WHERE email = ?', [$email]);
    }

    public function nutzerPerId(string $id): ?array
    {
        return $this->eine('SELECT id, email, angelegt AS created, zuletzt AS last, status'
            . ' FROM llb_chat_nutzer WHERE id = ?', [$id]);
    }

    public function nutzerAnlegen(array $nutzer): void
    {
        $this->ausfuehren('INSERT INTO llb_chat_nutzer (id, email, angelegt, zuletzt, status)'
            . ' VALUES (?, ?, ?, ?, ?)',
            [(string) $nutzer['id'], (string) $nutzer['email'], (int) $nutzer['created'],
             (int) $nutzer['last'], (string) ($nutzer['status'] ?? 'aktiv')]);
    }

    public function nutzerAktualisieren(string $id, array $felder): void
    {
        foreach (['email' => 'email', 'last' => 'zuletzt', 'status' => 'status'] as $key => $spalte) {
            if (array_key_exists($key, $felder)) {
                $this->ausfuehren('UPDATE llb_chat_nutzer SET ' . $spalte . ' = ? WHERE id = ?',
                    [$felder[$key], $id]);
            }
        }
    }

    public function nutzerWeg(string $id): void
    {
        $this->ausfuehren('DELETE FROM llb_chat_nutzer WHERE id = ?', [$id]);
    }

    public function sitzungHolen(string $hash): ?array
    {
        return $this->eine('SELECT token_hash AS hash, nutzer AS uid, angelegt AS created,'
            . ' gesehen AS seen, ablauf AS exp, geraet, ip'
            . ' FROM llb_chat_sitzung WHERE token_hash = ?', [$hash]);
    }

    public function sitzungSetzen(string $hash, array $sitzung): void
    {
        $this->ausfuehren('DELETE FROM llb_chat_sitzung WHERE token_hash = ?', [$hash]);
        $this->ausfuehren('INSERT INTO llb_chat_sitzung'
            . ' (token_hash, nutzer, angelegt, gesehen, ablauf, geraet, ip) VALUES (?, ?, ?, ?, ?, ?, ?)',
            [$hash, (string) $sitzung['uid'], (int) ($sitzung['created'] ?? 0),
             (int) ($sitzung['seen'] ?? 0), (int) ($sitzung['exp'] ?? 0),
             (string) ($sitzung['geraet'] ?? ''), (string) ($sitzung['ip'] ?? '')]);
    }

    public function sitzungWeg(string $hash): void
    {
        $this->ausfuehren('DELETE FROM llb_chat_sitzung WHERE token_hash = ?', [$hash]);
    }

    public function sitzungenFuer(string $uid): array
    {
        $stmt = $this->pdo->prepare('SELECT token_hash AS hash, nutzer AS uid, angelegt AS created,'
            . ' gesehen AS seen, ablauf AS exp, geraet, ip FROM llb_chat_sitzung WHERE nutzer = ?');
        $stmt->execute([$uid]);
        return $stmt->fetchAll();
    }

    public function sitzungenWegFuer(string $uid): void
    {
        $this->ausfuehren('DELETE FROM llb_chat_sitzung WHERE nutzer = ?', [$uid]);
    }

    public function sitzungenAufraeumen(int $jetzt): void
    {
        $this->ausfuehren('DELETE FROM llb_chat_sitzung WHERE ablauf < ?', [$jetzt]);
    }

    private function zaehle(string $wo, array $werte): int
    {
        $stmt = $this->pdo->prepare('SELECT COUNT(*) FROM llb_chat_anfrage WHERE ' . $wo);
        $stmt->execute($werte);
        return (int) $stmt->fetchColumn();
    }

    public function reservieren(string $uid, string $tag, int $jetzt,
                                int $maxTag, int $maxMinute, int $global): array
    {
        return $this->transaktion(function () use ($uid, $tag, $jetzt, $maxTag, $maxMinute, $global): array {
            $dieserTag = $this->eine($this->treiber === 'mysql'
                ? 'SELECT anfragen FROM llb_chat_global WHERE tag = ? FOR UPDATE'
                : 'SELECT anfragen FROM llb_chat_global WHERE tag = ?', [$tag]);
            if ($dieserTag === null) {
                $this->ausfuehren($this->treiber === 'mysql'
                    ? 'INSERT IGNORE INTO llb_chat_global (tag, anfragen) VALUES (?, 0)'
                    : 'INSERT OR IGNORE INTO llb_chat_global (tag, anfragen) VALUES (?, 0)', [$tag]);
            }
            $n = $this->zaehle('nutzer = ? AND tag = ?', [$uid, $tag]);
            $minute = $this->zaehle('nutzer = ? AND zeit >= ?', [$uid, $jetzt - 60]);
            $gesamt = $this->zaehle('tag = ?', [$tag]);
            $rest = max(0, $maxTag - $n);
            if ($minute >= $maxMinute) {
                return ['ok' => false, 'grund' => 'minute', 'rest' => $rest, 'id' => null];
            }
            if ($n >= $maxTag) {
                return ['ok' => false, 'grund' => 'tag', 'rest' => 0, 'id' => null];
            }
            if ($gesamt >= $global) {
                return ['ok' => false, 'grund' => 'global', 'rest' => $rest, 'id' => null];
            }
            $id = bin2hex(random_bytes(8));
            $this->ausfuehren('INSERT INTO llb_chat_anfrage'
                . ' (id, nutzer, tag, zeit, token_ein, token_aus, token_cache, kosten_mikro)'
                . ' VALUES (?, ?, ?, ?, 0, 0, 0, 0)', [$id, $uid, $tag, $jetzt]);
            $this->ausfuehren($this->treiber === 'mysql'
                ? 'INSERT INTO llb_chat_global (tag, anfragen) VALUES (?, 1)'
                . ' ON DUPLICATE KEY UPDATE anfragen = anfragen + 1'
                : 'INSERT INTO llb_chat_global (tag, anfragen) VALUES (?, 1)'
                . ' ON CONFLICT(tag) DO UPDATE SET anfragen = anfragen + 1', [$tag]);
            return ['ok' => true, 'grund' => '', 'rest' => max(0, $maxTag - ($n + 1)), 'id' => $id];
        });
    }

    public function abbuchen(string $id, array $werte): void
    {
        $this->ausfuehren('UPDATE llb_chat_anfrage SET token_ein = ?, token_aus = ?,'
            . ' token_cache = ?, kosten_mikro = ? WHERE id = ?',
            [(int) ($werte['ein'] ?? 0), (int) ($werte['aus'] ?? 0),
             (int) ($werte['cache'] ?? 0), (int) round((float) ($werte['cent'] ?? 0.0) * 10000),
             $id]);
    }

    public function stand(string $uid, string $tag, int $maxTag, int $global): array
    {
        $zeile = $this->eine('SELECT COUNT(*) AS n, COALESCE(SUM(token_ein), 0) AS ein,'
            . ' COALESCE(SUM(token_aus), 0) AS aus, COALESCE(SUM(kosten_mikro), 0) AS mikro'
            . ' FROM llb_chat_anfrage WHERE nutzer = ? AND tag = ?', [$uid, $tag]);
        $n = (int) ($zeile['n'] ?? 0);
        return ['n' => $n, 'in' => (int) ($zeile['ein'] ?? 0), 'aus' => (int) ($zeile['aus'] ?? 0),
                'kosten' => (float) ($zeile['mikro'] ?? 0) / 1000000,
                'rest' => max(0, $maxTag - $n), 'max' => $maxTag,
                'global' => $this->zaehle('tag = ?', [$tag]) >= $global];
    }

    public function verlaufSchreiben(array $eintrag): void
    {
        $this->ausfuehren('INSERT INTO llb_chat_verlauf'
            . ' (id, nutzer, zeit, frage, antwort, werkzeuge, token_ein, token_aus, token_cache,'
            . ' kosten_mikro, dauer) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
            [(string) $eintrag['id'], (string) $eintrag['uid'], (int) $eintrag['zeit'],
             (string) $eintrag['frage'], (string) $eintrag['antwort'],
             json_encode($eintrag['werkzeuge'] ?? [], JSON_UNESCAPED_UNICODE),
             (int) ($eintrag['ein'] ?? 0), (int) ($eintrag['aus'] ?? 0),
             (int) ($eintrag['cache'] ?? 0), (int) round((float) ($eintrag['cent'] ?? 0.0) * 10000),
             (float) ($eintrag['dauer'] ?? 0.0)]);
    }

    public function verlaufLesen(string $uid, int $max): array
    {
        $stmt = $this->pdo->prepare('SELECT id, zeit, frage, antwort, werkzeuge,'
            . ' token_ein AS ein, token_aus AS aus, token_cache AS cache,'
            . ' kosten_mikro, dauer FROM llb_chat_verlauf WHERE nutzer = ?'
            . ' ORDER BY zeit DESC, id DESC LIMIT ' . max(1, $max));
        $stmt->execute([$uid]);
        $liste = [];
        foreach ($stmt->fetchAll() as $zeile) {
            $zeile['werkzeuge'] = json_decode((string) $zeile['werkzeuge'], true) ?: [];
            $zeile['cent'] = (float) $zeile['kosten_mikro'] / 10000;
            unset($zeile['kosten_mikro']);
            $liste[] = $zeile;
        }
        return $liste;
    }

    public function verlaufWeg(string $uid, string $id): void
    {
        $this->ausfuehren('DELETE FROM llb_chat_verlauf WHERE nutzer = ? AND id = ?', [$uid, $id]);
    }

    public function verlaufLeeren(string $uid): void
    {
        $this->ausfuehren('DELETE FROM llb_chat_verlauf WHERE nutzer = ?', [$uid]);
    }

    public function verlaufAufraeumen(int $grenze): void
    {
        $this->ausfuehren('DELETE FROM llb_chat_verlauf WHERE zeit < ?', [$grenze]);
    }

    public function kontoWeg(string $uid): void
    {
        $this->transaktion(function () use ($uid): void {
            $this->ausfuehren('DELETE FROM llb_chat_anfrage WHERE nutzer = ?', [$uid]);
            $this->ausfuehren('DELETE FROM llb_chat_sitzung WHERE nutzer = ?', [$uid]);
            $this->ausfuehren('DELETE FROM llb_chat_verlauf WHERE nutzer = ?', [$uid]);
            $this->ausfuehren('DELETE FROM llb_chat_nutzer WHERE id = ?', [$uid]);
        });
    }
}
