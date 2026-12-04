<?php

declare(strict_types=1);

namespace Llb;

/**
 * Persistence of the chat accounts: codes, users, sessions, quota, history.
 *
 * Two implementations exist: `ChatSpeicherDatei` (JSON under phptmp/chat, the
 * local build) and `ChatSpeicherSql` (MySQL/SQLite through PDO, the production
 * way). The domain rules — code hashing, limits, mail — sit in ChatKonto and
 * are the same for both.
 */
interface ChatSpeicher
{
    /** @return array<string,mixed>|null */
    public function otpHolen(string $email): ?array;

    /** @param array<string,mixed> $eintrag */
    public function otpSetzen(string $email, array $eintrag): void;

    public function otpWeg(string $email): void;

    /** Timestamps of the codes sent since `$seit` for this address. */
    public function otpStempel(string $email, int $seit): array;

    public function otpStempelSetzen(string $email, int $zeit): void;

    public function otpAufraeumen(int $vor): void;

    /** @return array<string,mixed>|null */
    public function nutzerPerEmail(string $email): ?array;

    /** @return array<string,mixed>|null */
    public function nutzerPerId(string $id): ?array;

    /** @param array<string,mixed> $nutzer */
    public function nutzerAnlegen(array $nutzer): void;

    /** @param array<string,mixed> $felder */
    public function nutzerAktualisieren(string $id, array $felder): void;

    public function nutzerWeg(string $id): void;

    /** @return array<string,mixed>|null */
    public function sitzungHolen(string $hash): ?array;

    /** @param array<string,mixed> $sitzung */
    public function sitzungSetzen(string $hash, array $sitzung): void;

    public function sitzungWeg(string $hash): void;

    public function sitzungenFuer(string $uid): array;

    public function sitzungenWegFuer(string $uid): void;

    public function sitzungenAufraeumen(int $jetzt): void;

    /**
     * Reserve one question: check minute, day and global, then write the row.
     *
     * @return array{ok:bool, grund:string, rest:int, id:?string}
     */
    public function reservieren(string $uid, string $tag, int $jetzt,
                                int $maxTag, int $maxMinute, int $global): array;

    /** @param array<string,mixed> $werte ein, aus, cache, mikro */
    public function abbuchen(string $id, array $werte): void;

    /** @return array{n:int, in:int, aus:int, rest:int, max:int, global:bool} */
    public function stand(string $uid, string $tag, int $maxTag, int $global): array;

    /** @param array<string,mixed> $eintrag */
    public function verlaufSchreiben(array $eintrag): void;

    public function verlaufLesen(string $uid, int $max): array;

    public function verlaufWeg(string $uid, string $id): void;

    public function verlaufLeeren(string $uid): void;

    public function verlaufAufraeumen(int $grenze): void;

    public function kontoWeg(string $uid): void;
}
