<?php

declare(strict_types=1);

namespace Llb;

use RuntimeException;

/**
 * JSON files under phptmp/chat: the local build, one lock per document.
 *
 * One document per kind, whole read-modify-write behind `flock`, atomic
 * replace through a temp file. A broken file counts as empty, which keeps the
 * read-only catalogue reachable instead of taking it down.
 */
final class ChatSpeicherDatei implements ChatSpeicher
{
    public function __construct(private string $verzeichnis)
    {
        if (!is_dir($this->verzeichnis)) {
            @mkdir($this->verzeichnis, 0775, true);
        }
        @chmod($this->verzeichnis, 0775);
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

    public function otpHolen(string $email): ?array
    {
        $eintrag = $this->lies('otp')[$email] ?? null;
        return is_array($eintrag) ? $eintrag : null;
    }

    public function otpSetzen(string $email, array $eintrag): void
    {
        $this->aendere('otp', function (array &$daten) use ($email, $eintrag): void {
            $daten[$email] = $eintrag;
        });
    }

    public function otpWeg(string $email): void
    {
        $this->aendere('otp', function (array &$daten) use ($email): void {
            unset($daten[$email]);
        });
    }

    public function otpStempel(string $email, int $seit): array
    {
        $eintrag = $this->lies('otp')[$email] ?? null;
        $stempel = is_array($eintrag) && is_array($eintrag['stempel'] ?? null)
            ? $eintrag['stempel'] : [];
        return array_values(array_filter($stempel,
            static fn ($t): bool => is_int($t) && $t >= $seit));
    }

    public function otpStempelSetzen(string $email, int $zeit): void
    {
        $this->aendere('otp', function (array &$daten) use ($email, $zeit): void {
            $eintrag = is_array($daten[$email] ?? null) ? $daten[$email] : [];
            $stempel = is_array($eintrag['stempel'] ?? null) ? $eintrag['stempel'] : [];
            $stempel[] = $zeit;
            $eintrag['stempel'] = $stempel;
            $daten[$email] = $eintrag;
        });
    }

    public function otpAufraeumen(int $vor): void
    {
        $this->aendere('otp', function (array &$daten) use ($vor): void {
            foreach ($daten as $email => $eintrag) {
                if ((int) ($eintrag['ablauf'] ?? 0) < $vor) {
                    unset($daten[$email]);
                }
            }
        });
    }

    public function nutzerPerEmail(string $email): ?array
    {
        foreach ($this->lies('users') as $eintrag) {
            if (is_array($eintrag) && ($eintrag['email'] ?? '') === $email) {
                return $eintrag;
            }
        }
        return null;
    }

    public function nutzerPerId(string $id): ?array
    {
        $eintrag = $this->lies('users')[$id] ?? null;
        return is_array($eintrag) ? $eintrag : null;
    }

    public function nutzerAnlegen(array $nutzer): void
    {
        $this->aendere('users', function (array &$daten) use ($nutzer): void {
            $daten[$nutzer['id']] = $nutzer;
        });
    }

    public function nutzerAktualisieren(string $id, array $felder): void
    {
        $this->aendere('users', function (array &$daten) use ($id, $felder): void {
            if (!is_array($daten[$id] ?? null)) {
                return;
            }
            foreach ($felder as $key => $wert) {
                $daten[$id][$key] = $wert;
            }
        });
    }

    public function nutzerWeg(string $id): void
    {
        $this->aendere('users', function (array &$daten) use ($id): void {
            unset($daten[$id]);
        });
    }

    public function sitzungHolen(string $hash): ?array
    {
        $eintrag = $this->lies('sessions')[$hash] ?? null;
        return is_array($eintrag) ? $eintrag : null;
    }

    public function sitzungSetzen(string $hash, array $sitzung): void
    {
        $this->aendere('sessions', function (array &$daten) use ($hash, $sitzung): void {
            $daten[$hash] = $sitzung;
        });
    }

    public function sitzungWeg(string $hash): void
    {
        $this->aendere('sessions', function (array &$daten) use ($hash): void {
            unset($daten[$hash]);
        });
    }

    public function sitzungenFuer(string $uid): array
    {
        $liste = [];
        foreach ($this->lies('sessions') as $sitzung) {
            if (is_array($sitzung) && ($sitzung['uid'] ?? '') === $uid) {
                $liste[] = $sitzung;
            }
        }
        return $liste;
    }

    public function sitzungenWegFuer(string $uid): void
    {
        $this->aendere('sessions', function (array &$daten) use ($uid): void {
            foreach ($daten as $key => $sitzung) {
                if (is_array($sitzung) && ($sitzung['uid'] ?? '') === $uid) {
                    unset($daten[$key]);
                }
            }
        });
    }

    public function sitzungenAufraeumen(int $jetzt): void
    {
        $this->aendere('sessions', function (array &$daten) use ($jetzt): void {
            foreach ($daten as $key => $sitzung) {
                if ((int) ($sitzung['exp'] ?? 0) < $jetzt) {
                    unset($daten[$key]);
                }
            }
        });
    }

    public function reservieren(string $uid, string $tag, int $jetzt,
                                int $maxTag, int $maxMinute, int $global): array
    {
        return $this->aendere('quota', function (array &$daten) use ($uid, $tag, $jetzt, $maxTag, $maxMinute, $global): array {
            if (($daten['tag'] ?? '') !== $tag) {
                $daten = ['tag' => $tag, 'global' => 0, 'nutzer' => [], 'anfragen' => []];
            }
            $eintrag = $daten['nutzer'][$uid] ?? ['n' => 0, 'in' => 0, 'aus' => 0, 'kosten' => 0.0, 'stempel' => []];
            $stempel = array_values(array_filter($eintrag['stempel'] ?? [],
                static fn ($t): bool => is_int($t) && $jetzt - $t < 60));
            $rest = max(0, $maxTag - (int) $eintrag['n']);
            if (count($stempel) >= $maxMinute) {
                return ['ok' => false, 'grund' => 'minute', 'rest' => $rest, 'id' => null];
            }
            if ((int) $eintrag['n'] >= $maxTag) {
                return ['ok' => false, 'grund' => 'tag', 'rest' => 0, 'id' => null];
            }
            if ((int) $daten['global'] >= $global) {
                return ['ok' => false, 'grund' => 'global', 'rest' => $rest, 'id' => null];
            }
            $stempel[] = $jetzt;
            $eintrag['n'] = (int) $eintrag['n'] + 1;
            $eintrag['stempel'] = $stempel;
            $daten['nutzer'][$uid] = $eintrag;
            $daten['global'] = (int) $daten['global'] + 1;
            $id = bin2hex(random_bytes(8));
            $daten['anfragen'][$id] = ['uid' => $uid, 'tag' => $tag, 'zeit' => $jetzt];
            return ['ok' => true, 'grund' => '', 'rest' => max(0, $maxTag - (int) $eintrag['n']), 'id' => $id];
        });
    }

    public function abbuchen(string $id, array $werte): void
    {
        $this->aendere('quota', function (array &$daten) use ($id, $werte): void {
            $anfrage = $daten['anfragen'][$id] ?? null;
            if (!is_array($anfrage)) {
                return;
            }
            $uid = (string) $anfrage['uid'];
            $eintrag = $daten['nutzer'][$uid] ?? ['n' => 0, 'in' => 0, 'aus' => 0, 'kosten' => 0.0, 'stempel' => []];
            $eintrag['in'] = (int) $eintrag['in'] + (int) ($werte['ein'] ?? 0);
            $eintrag['aus'] = (int) $eintrag['aus'] + (int) ($werte['aus'] ?? 0);
            $eintrag['kosten'] = (float) $eintrag['kosten'] + (float) ($werte['cent'] ?? 0.0) / 100;
            $daten['nutzer'][$uid] = $eintrag;
            unset($daten['anfragen'][$id]);
        });
    }

    public function stand(string $uid, string $tag, int $maxTag, int $global): array
    {
        $daten = $this->lies('quota');
        $passend = ($daten['tag'] ?? '') === $tag;
        $eintrag = $passend ? ($daten['nutzer'][$uid] ?? []) : [];
        $max = $maxTag;
        $n = (int) ($eintrag['n'] ?? 0);
        return ['n' => $n, 'in' => (int) ($eintrag['in'] ?? 0), 'aus' => (int) ($eintrag['aus'] ?? 0),
                'kosten' => (float) ($eintrag['kosten'] ?? 0.0), 'rest' => max(0, $max - $n), 'max' => $max,
                'global' => $passend && (int) ($daten['global'] ?? 0) >= $global];
    }

    public function verlaufSchreiben(array $eintrag): void
    {
        $pfad = $this->verzeichnis . '/log/' . preg_replace('/[^a-f0-9]/', '', (string) $eintrag['uid']) . '.jsonl';
        @mkdir(dirname($pfad), 0775, true);
        @file_put_contents($pfad, json_encode($eintrag, JSON_UNESCAPED_UNICODE) . "\n",
                           FILE_APPEND | LOCK_EX);
        @chmod($pfad, 0600);
    }

    public function verlaufLesen(string $uid, int $max): array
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

    public function verlaufWeg(string $uid, string $id): void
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

    public function verlaufLeeren(string $uid): void
    {
        $pfad = $this->verzeichnis . '/log/' . preg_replace('/[^a-f0-9]/', '', $uid) . '.jsonl';
        @unlink($pfad);
    }

    public function verlaufAufraeumen(int $grenze): void
    {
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

    public function kontoWeg(string $uid): void
    {
        $this->aendere('users', function (array &$daten) use ($uid): void {
            unset($daten[$uid]);
        });
        $this->aendere('quota', function (array &$daten) use ($uid): void {
            unset($daten['nutzer'][$uid]);
            foreach ($daten['anfragen'] ?? [] as $id => $anfrage) {
                if (is_array($anfrage) && ($anfrage['uid'] ?? '') === $uid) {
                    unset($daten['anfragen'][$id]);
                }
            }
        });
    }
}
