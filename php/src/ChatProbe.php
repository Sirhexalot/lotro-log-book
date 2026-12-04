<?php

declare(strict_types=1);

namespace Llb;

use RuntimeException;

/**
 * A small chat probe on top of the MCP tools.
 *
 * The page is a test surface, protected by HTTP Basic auth and kept out of the
 * navigation. It calls an OpenAI-compatible endpoint (OpenRouter) and lets the
 * model use the catalog tools in process, so no second HTTP hop is needed. Only
 * counts are stored; the conversation stays in the browser and in memory.
 */
final class ChatProbe
{
    /** Stable client keys; the model must not guess a translation from them. */
    private const BERUF_NAME = [
        'SCHOLAR' => ['de' => 'Gelehrter', 'en' => 'Scholar', 'fr' => 'Erudit'],
        'METALSMITH' => ['de' => 'Schmied', 'en' => 'Metalsmith', 'fr' => 'Ferronnier'],
        'JEWELLER' => ['de' => 'Goldschmied', 'en' => 'Jeweller', 'fr' => 'Bijoutier'],
        'TAILOR' => ['de' => 'Schneider', 'en' => 'Tailor', 'fr' => 'Tailleur'],
        'WEAPONSMITH' => ['de' => 'Waffenschmied', 'en' => 'Weaponsmith', 'fr' => "Fabricant d'armes"],
        'WOODWORKER' => ['de' => 'Drechsler', 'en' => 'Woodworker', 'fr' => 'Menuisier'],
        'COOK' => ['de' => 'Koch', 'en' => 'Cook', 'fr' => 'Cuisinier'],
        'FARMER' => ['de' => 'Bauer', 'en' => 'Farmer', 'fr' => 'Fermier'],
        'FORESTER' => ['de' => 'Förster', 'en' => 'Forester', 'fr' => 'Forestier'],
        'PROSPECTOR' => ['de' => 'Schürfer', 'en' => 'Prospector', 'fr' => 'Prospecteur'],
    ];

    private array $protokoll = [];

    public function __construct(
        private array $einstellungen,
        private Catalogue $catalogue,
        private Data $data,
        private string $sprache = 'de',
    ) {
    }

    /** `KEY=value` lines, `#` starts a comment. Missing file returns []. */
    public static function konfiguration(string $pfad): array
    {
        if (!is_file($pfad)) {
            return [];
        }
        $werte = [];
        foreach (file($pfad, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) ?: [] as $zeile) {
            $zeile = trim($zeile);
            if ($zeile === '' || str_starts_with($zeile, '#')) {
                continue;
            }
            $teile = explode('=', $zeile, 2);
            if (count($teile) !== 2) {
                continue;
            }
            $werte[trim($teile[0])] = trim($teile[1]);
        }
        return $werte;
    }

    public static function passwortHash(string $passwort): string
    {
        return password_hash($passwort, PASSWORD_DEFAULT);
    }

    /**
     * Count one question against the per-address and daily limits.
     *
     * @return array{erlaubt:bool, grund:string, rest:int}
     */
    public function kontingent(string $ip, string $verzeichnis): array
    {
        return self::kontingentFuer($this->einstellungen, $ip, $verzeichnis);
    }

    /** @param array<string,string> $einstellungen */
    public static function kontingentFuer(array $einstellungen, string $ip, string $verzeichnis): array
    {
        $tag = gmdate('Y-m-d');
        $jetzt = time();
        $maxTag = (int) ($einstellungen['CHAT_MAX_FRAGEN_TAG'] ?? 200);
        $maxMinute = (int) ($einstellungen['CHAT_MAX_FRAGEN_MINUTE'] ?? 6);
        if (!is_dir($verzeichnis)) {
            @mkdir($verzeichnis, 0775, true);
        }
        $datei = $verzeichnis . '/llb-chat-grenzen.json';
        $handle = @fopen($datei, 'c+');
        if ($handle === false || !flock($handle, LOCK_EX)) {
            return ['erlaubt' => true, 'grund' => '', 'rest' => $maxTag];
        }
        try {
            rewind($handle);
            $roh = stream_get_contents($handle);
            $stand = is_string($roh) && $roh !== '' ? json_decode($roh, true) : [];
            $stand = is_array($stand) ? $stand : [];
            if (($stand['tag'] ?? '') !== $tag) {
                $stand = ['tag' => $tag, 'gesamt' => 0, 'adressen' => []];
            }
            $schluessel = hash('sha256', $ip . '|llb-chat');
            $stempel = array_values(array_filter(
                is_array($stand['adressen'][$schluessel] ?? null) ? $stand['adressen'][$schluessel] : [],
                static fn ($wert): bool => is_int($wert) && $jetzt - $wert < 60,
            ));
            if (count($stempel) >= $maxMinute) {
                return ['erlaubt' => false, 'grund' => 'minute', 'rest' => $maxTag - (int) $stand['gesamt']];
            }
            if ((int) $stand['gesamt'] >= $maxTag) {
                return ['erlaubt' => false, 'grund' => 'tag', 'rest' => 0];
            }
            $stempel[] = $jetzt;
            $stand['adressen'][$schluessel] = $stempel;
            $stand['gesamt'] = (int) $stand['gesamt'] + 1;
            // Keep the file small: drop buckets older than the minute window.
            foreach ($stand['adressen'] as $key => $liste) {
                $frisch = array_values(array_filter(is_array($liste) ? $liste : [],
                    static fn ($wert): bool => is_int($wert) && $jetzt - $wert < 60));
                if ($frisch === []) {
                    unset($stand['adressen'][$key]);
                } else {
                    $stand['adressen'][$key] = $frisch;
                }
            }
            rewind($handle);
            ftruncate($handle, 0);
            fwrite($handle, (string) json_encode($stand));
            fflush($handle);
            @chmod($datei, 0600);
            return ['erlaubt' => true, 'grund' => '', 'rest' => $maxTag - (int) $stand['gesamt']];
        } finally {
            flock($handle, LOCK_UN);
            fclose($handle);
        }
    }

    /**
     * One question with at most N tool rounds.
     *
     * @param list<array{role:string, content:string}> $verlauf
     * @return array{antwort:string, werkzeuge:list<string>, kosten:array<string,float|int>}
     */
    public function frage(array $verlauf, string $sprache, ?array $spielstand = null): array
    {
        $schluessel = (string) ($this->einstellungen['OPENROUTER_API_KEY'] ?? '');
        if ($schluessel === '') {
            throw new RuntimeException('Kein Schlüssel hinterlegt');
        }
        $this->sprache = in_array($sprache, Catalogue::LANGS, true) ? $sprache : 'de';
        $modell = (string) ($this->einstellungen['CHAT_MODELL'] ?? 'deepseek/deepseek-v4.1-flash-1017');
        $runden = max(1, min(6, (int) ($this->einstellungen['CHAT_MAX_RUNDEN'] ?? 4)));
        $maxToken = max(200, min(2000, (int) ($this->einstellungen['CHAT_MAX_TOKEN'] ?? 900)));
        $tools = $this->werkzeuge();
        $anweisung = $this->anweisung();
        $stand = self::spielstandSaeubern($spielstand, $this->sprache);
        if ($stand !== null) {
            $anweisung .= "\n\n<spielstand>\n"
                . json_encode($stand, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES)
                . "\n</spielstand>";
        }
        $nachrichten = [['role' => 'system', 'content' => $anweisung]];
        foreach ($verlauf as $beitrag) {
            $rolle = $beitrag['role'] ?? '';
            $text = is_string($beitrag['content'] ?? null) ? $beitrag['content'] : '';
            if (($rolle !== 'user' && $rolle !== 'assistant') || $text === '') {
                continue;
            }
            $nachrichten[] = ['role' => $rolle, 'content' => mb_substr($text, 0, 4000)];
        }

        $ein = 0;
        $aus = 0;
        $cache = 0;
        $kosten = 0.0;
        $this->protokoll = [];
        $gesehen = [];
        $beginn = microtime(true);
        for ($runde = 0; $runde < $runden; $runde++) {
            // Leave room for the final answer before a host kills the request.
            if (microtime(true) - $beginn > 55) {
                break;
            }
            $antwort = $this->anfrage($schluessel, $modell, $nachrichten, $tools, $maxToken);
            $ein += (int) ($antwort['usage']['prompt_tokens'] ?? 0);
            $aus += (int) ($antwort['usage']['completion_tokens'] ?? 0);
            $cache += (int) ($antwort['usage']['prompt_tokens_details']['cached_tokens'] ?? 0);
            $kosten += (float) ($antwort['usage']['cost'] ?? 0);
            $nachricht = $antwort['choices'][0]['message'] ?? [];
            $aufrufe = $nachricht['tool_calls'] ?? [];
            if (!is_array($aufrufe) || $aufrufe === []) {
                return [
                    'antwort' => trim((string) ($nachricht['content'] ?? '')),
                    'werkzeuge' => array_values(array_unique($this->protokoll)),
                    'kosten' => $this->kosten($ein, $aus, $cache, $kosten),
                ];
            }
            $nachrichten[] = ['role' => 'assistant', 'content' => $nachricht['content'] ?? null,
                              'tool_calls' => $aufrufe];
            foreach ($aufrufe as $aufruf) {
                $name = (string) ($aufruf['function']['name'] ?? '');
                $argumente = json_decode((string) ($aufruf['function']['arguments'] ?? '{}'), true);
                $argumente = is_array($argumente) ? $argumente : [];
                if (!isset($argumente['language'])) {
                    $argumente['language'] = $this->sprache;
                }
                $this->protokoll[] = $name;
                $abdruck = $name . '|' . json_encode($argumente, JSON_UNESCAPED_UNICODE);
                if (isset($gesehen[$abdruck])) {
                    $ergebnis = "Bereits abgefragt, unverändertes Ergebnis:\n" . $gesehen[$abdruck];
                } else {
                    $ergebnis = $this->ausfuehren($name, $argumente);
                    $gesehen[$abdruck] = $ergebnis;
                }
                $nachrichten[] = [
                    'role' => 'tool',
                    'tool_call_id' => (string) ($aufruf['id'] ?? ''),
                    'content' => $ergebnis,
                ];
            }
        }
        /* The model kept asking for tools. One last round without them turns
         * what it already has into an answer instead of an error. */
        $nachrichten[] = ['role' => 'user', 'content' =>
            'Beantworte die Frage jetzt mit den Ergebnissen, die du hast. '
            . 'Wenn etwas fehlt, sag es kurz.'];
        $antwort = $this->anfrage($schluessel, $modell, $nachrichten, [], $maxToken);
        $ein += (int) ($antwort['usage']['prompt_tokens'] ?? 0);
        $aus += (int) ($antwort['usage']['completion_tokens'] ?? 0);
        $cache += (int) ($antwort['usage']['prompt_tokens_details']['cached_tokens'] ?? 0);
        $kosten += (float) ($antwort['usage']['cost'] ?? 0);
        return [
            'antwort' => trim((string) ($antwort['choices'][0]['message']['content'] ?? '')),
            'werkzeuge' => array_values(array_unique($this->protokoll)),
            'kosten' => $this->kosten($ein, $aus, $cache, $kosten),
        ];
    }

    /**
     * The browser sends a small summary of the imported character, never the
     * raw save: class, race, level, professions with their tiers and counts.
     * Everything unknown is dropped; the server stores nothing of it.
     *
     * @return array<string,mixed>|null
     */
    public static function spielstandSaeubern(mixed $roh, string $sprache = 'de'): ?array
    {
        if (!is_array($roh)) {
            return null;
        }
        $text = static function (mixed $wert, int $laenge): string {
            return is_string($wert) ? mb_substr(trim(strip_tags($wert)), 0, $laenge) : '';
        };
        $zahl = static function (mixed $wert, int $min, int $max): int {
            return is_numeric($wert) ? max($min, min($max, (int) $wert)) : $min;
        };
        $stufe = $zahl($roh['stufe'] ?? 0, 0, 200);
        $klasse = $text($roh['klasse'] ?? '', 40);
        $volk = $text($roh['volk'] ?? '', 40);
        if ($stufe < 1 && $klasse === '' && $volk === '') {
            return null;
        }
        $berufe = [];
        foreach (array_slice(is_array($roh['berufe'] ?? null) ? $roh['berufe'] : [], 0, 12) as $beruf) {
            if (!is_array($beruf)) {
                continue;
            }
            $key = strtoupper($text($beruf['key'] ?? '', 20));
            if (!preg_match('/^[A-Z]{2,20}$/', $key)) {
                continue;
            }
            $name = $text($beruf['name'] ?? '', 40);
            if ($name === '') {
                $name = self::BERUF_NAME[$key][$sprache] ?? self::BERUF_NAME[$key]['de'] ?? '';
            }
            $berufe[] = ['key' => $key, 'name' => $name,
                         'stufe' => $zahl($beruf['stufe'] ?? 0, 0, 16),
                         'meister' => $zahl($beruf['meister'] ?? 0, 0, 16)];
        }
        $fortschritt = is_array($roh['fortschritt'] ?? null) ? $roh['fortschritt'] : [];
        $stand = [
            'stufe' => $stufe,
            'klasse' => $klasse,
            'volk' => $volk,
            'berufe' => $berufe,
            'fortschritt' => [
                'aufgaben' => $zahl($fortschritt['aufgaben'] ?? 0, 0, 100000),
                'taten' => $zahl($fortschritt['taten'] ?? 0, 0, 100000),
                'ruf' => $zahl($fortschritt['ruf'] ?? 0, 0, 1000),
                'importiert' => ($fortschritt['importiert'] ?? false) === true,
            ],
        ];
        // A hostile or broken client cannot blow up the prompt.
        if (mb_strlen((string) json_encode($stand, JSON_UNESCAPED_UNICODE)) > 1500) {
            return null;
        }
        return $stand;
    }

    /** @return list<array<string,mixed>> OpenAI tool definitions from the MCP. */
    private function werkzeuge(): array
    {
        $mcp = $this->mcp();
        $liste = $mcp->handle(['jsonrpc' => '2.0', 'id' => 1, 'method' => 'tools/list'])['body']['result']['tools'] ?? [];
        $tools = [];
        foreach ($liste as $werkzeug) {
            $tools[] = [
                'type' => 'function',
                'function' => [
                    'name' => $werkzeug['name'],
                    'description' => $werkzeug['description'],
                    'parameters' => $werkzeug['inputSchema'],
                ],
            ];
        }
        return $tools;
    }

    private function ausfuehren(string $name, array $argumente): string
    {
        $antwort = $this->mcp()->handle([
            'jsonrpc' => '2.0', 'id' => 2, 'method' => 'tools/call',
            'params' => ['name' => $name, 'arguments' => $argumente],
        ]);
        $ergebnis = $antwort['body']['result'] ?? null;
        if (!is_array($ergebnis)) {
            return 'Fehler: Werkzeug nicht ausführbar';
        }
        $text = '';
        foreach ($ergebnis['content'] ?? [] as $teil) {
            if (($teil['type'] ?? '') === 'text') {
                $text .= (string) ($teil['text'] ?? '');
            }
        }
        // A very broad search can be long; the model needs the names, not the
        // whole page. Keep the beginning and note the cut.
        if (mb_strlen($text) > 6000) {
            $text = mb_substr($text, 0, 6000) . "\n… gekürzt";
        }
        return $text;
    }

    private function mcp(): Mcp
    {
        return new Mcp($this->catalogue, $this->data, $this->sprache);
    }

    private function anweisung(): string
    {
        $sprache = ['de' => 'Deutsch', 'en' => 'English', 'fr' => 'français'][$this->sprache] ?? 'Deutsch';
        $du = ['de' => 'duze die Person', 'en' => 'address the player as "you"',
               'fr' => 'tutoie la personne'][$this->sprache] ?? 'duze die Person';
        return <<<TEXT
Du bist der Katalogassistent des LOTRO Log Books für Der Herr der Ringe Online.
Antworte in der Sprache der Frage, standardmäßig $sprache, und $du. Sei knapp,
konkret und freundlich, ohne Fachjargon.

Regeln:
- Belege jede Aussage über Aufgaben, Taten, Gegenstände, Rezepte, Händler,
  Vorkommen, Gebiete oder Reisen mit den Werkzeugen. Rate nichts.
- Nenne zu jedem Treffer den Namen als Markdown-Link [Name](https://llb.sirhexalot.de/...)
  mit der vollständigen Adresse aus dem Werkzeugergebnis. Erfinde keine Links.
- Werkzeugargumente immer mit language=$this->sprache aufrufen.
- Ziele und Schritte einer Aufgabe sind Spoiler: nenne sie nur, wenn ausdrücklich
  danach gefragt wird (include_objectives=true).
- Was die Daten nicht hergeben (Respawn-Zeiten, Mengen, Spielmechanik, Preise),
  sagst du offen; erfinde keine Werte.
- Steht ein <spielstand> im Auftrag, ist das der importierte Charakter des
  Besuchers: Stufe, Klasse, Volk, Berufe mit Handwerksstufe und Zähler. `berufe[].stufe`
  ist die höchste Handwerksstufe, `berufe[].meister` die Anzahl gemeisterter
  Stufen, nicht der Rangname. Nutze den Block für Fragen nach der eigenen Stufe,
  Klasse oder den Berufen. Einzelne erledigte Aufgaben und Taten stehen dort
  nicht; für diese Listen verweist du auf den Fortschrittsfilter der Seite,
  statt etwas zu raten.
- Ohne <spielstand> kennst du keinen Spielerfortschritt. Dann sag offen, dass
  dafür ein lokaler Import nötig ist, und rate nichts.
- Sprich nie über Werkzeuge, MCP oder Datenquellen. Sag nicht "laut Katalog",
  sondern nenne die Sache selbst.
- Wenn nichts passt: sag es kurz und schlage eine sinnvolle Nachbarsuche vor.
TEXT;
    }

    /** @return array<string,mixed> */
    private function anfrage(string $schluessel, string $modell, array $nachrichten,
                             array $tools, int $maxToken): array
    {
        $nutzlast = [
            'model' => $modell,
            'messages' => $nachrichten,
            'temperature' => 0.3,
            'max_tokens' => $maxToken,
            'usage' => ['include' => true],
        ];
        if ($tools !== []) {
            $nutzlast['tools'] = $tools;
            $nutzlast['tool_choice'] = 'auto';
        }
        $ch = curl_init('https://openrouter.ai/api/v1/chat/completions');
        curl_setopt_array($ch, [
            CURLOPT_POST => true,
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_CONNECTTIMEOUT => 10,
            CURLOPT_TIMEOUT => 90,
            CURLOPT_HTTPHEADER => [
                'Authorization: Bearer ' . $schluessel,
                'Content-Type: application/json',
                'HTTP-Referer: https://llb.sirhexalot.de/chattest/',
                'X-Title: LOTRO Log Book Chatprobe',
            ],
            CURLOPT_POSTFIELDS => json_encode($nutzlast, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES),
        ]);
        $roh = curl_exec($ch);
        $fehler = curl_error($ch);
        $status = (int) curl_getinfo($ch, CURLINFO_RESPONSE_CODE);
        if (!is_string($roh) || $roh === '') {
            throw new RuntimeException('Modell nicht erreichbar' . ($fehler !== '' ? ': ' . $fehler : ''));
        }
        $daten = json_decode($roh, true);
        if (!is_array($daten)) {
            throw new RuntimeException('Unlesbare Modellantwort');
        }
        if ($status !== 200 || isset($daten['error'])) {
            $meldung = is_array($daten['error'] ?? null)
                ? (string) ($daten['error']['message'] ?? 'Fehler')
                : (string) ($daten['error'] ?? 'Fehler');
            throw new RuntimeException('Modellfehler ' . $status . ': ' . mb_substr($meldung, 0, 200));
        }
        return $daten;
    }

    /** @return array{ ein:int, aus:int, cache:int, usd:float, cent:float } */
    private function kosten(int $ein, int $aus, int $cache, float $gemeldet): array
    {
        $preisEin = (float) ($this->einstellungen['CHAT_PREIS_EIN'] ?? 0.02) / 1_000_000;
        $preisAus = (float) ($this->einstellungen['CHAT_PREIS_AUS'] ?? 0.20) / 1_000_000;
        $preisCache = (float) ($this->einstellungen['CHAT_PREIS_CACHE'] ?? 0.001) / 1_000_000;
        $usd = $gemeldet > 0 ? $gemeldet
            : max(0, $ein - $cache) * $preisEin + $cache * $preisCache + $aus * $preisAus;
        return ['ein' => $ein, 'aus' => $aus, 'cache' => $cache,
                'usd' => round($usd, 6), 'cent' => round($usd * 100, 4)];
    }
}
