<?php

declare(strict_types=1);

/**
 * POST endpoint of the hidden chat probe.
 *
 * Body: {"verlauf": [{"role": "user"|"assistant", "content": "..."}], "sprache": "de"}
 * Answer: {"antwort": "...", "werkzeuge": ["search_catalog"], "kosten": {...}}
 *
 * Counts only; the conversation is not stored. The model sees no character
 * progress and no visitor data.
 */

use Llb\Catalogue;
use Llb\ChatProbe;
use Llb\Data;

require __DIR__ . '/basis.php';

$chat = new ChatProbe($einstellungen, new Catalogue($dataDir . '/labels.json', $base),
                      new Data($dataDir));

// Two tool rounds and a final answer can take half a minute; a shared host's
// default of 30 seconds ended such a question as a bare error bubble.
@set_time_limit(120);

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    chat_abbrechen(405, 'Nur POST.', ['Allow: POST']);
}
$herkunft = (string) ($_SERVER['HTTP_ORIGIN'] ?? '');
if ($herkunft !== '') {
    $erwartet = (isset($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off' ? 'https' : 'http')
        . '://' . ($_SERVER['HTTP_HOST'] ?? '');
    if (rtrim($herkunft, '/') !== rtrim($erwartet, '/')) {
        chat_abbrechen(403, 'Fremde Herkunft.');
    }
}
if (!str_starts_with((string) ($_SERVER['CONTENT_TYPE'] ?? ''), 'application/json')) {
    chat_abbrechen(415, 'JSON erwartet.');
}
$roh = file_get_contents('php://input', false, null, 0, 65536);
$daten = is_string($roh) ? json_decode($roh, true) : null;
if (!is_array($daten)) {
    chat_abbrechen(400, 'Unlesbare Anfrage.');
}
$verlauf = $daten['verlauf'] ?? null;
if (!is_array($verlauf) || $verlauf === []) {
    chat_abbrechen(400, 'Keine Frage.');
}
if (count($verlauf) > 30) {
    $verlauf = array_slice($verlauf, -30);
}
$sprache = is_string($daten['sprache'] ?? null) && in_array($daten['sprache'], Catalogue::LANGS, true)
    ? $daten['sprache'] : 'de';

$spielstand = ChatProbe::spielstandSaeubern($daten['spielstand'] ?? null, $sprache);

$ip = (string) ($_SERVER['REMOTE_ADDR'] ?? '');
$grenze = $chat->kontingent($ip, $root . '/phptmp');
if (!$grenze['erlaubt']) {
    chat_abbrechen(429, $grenze['grund'] === 'minute'
        ? 'Kurz warten: zu viele Fragen in einer Minute.'
        : 'Für heute ist die Chatprobe aufgebraucht.');
}

$beginn = microtime(true);
// A host that kills the request leaves no catch block behind; note the fatal.
register_shutdown_function(static function () use ($root, $beginn): void {
    $fehler = error_get_last();
    if ($fehler === null || !in_array($fehler['type'], [E_ERROR, E_PARSE, E_CORE_ERROR, E_COMPILE_ERROR], true)) {
        return;
    }
    @file_put_contents($root . '/phptmp/llb-chat.log',
        json_encode(['zeit' => gmdate('c'), 'dauer' => round(microtime(true) - $beginn, 1),
                     'fehler' => mb_substr((string) $fehler['message'], 0, 300)],
                    JSON_UNESCAPED_UNICODE) . "\n", FILE_APPEND | LOCK_EX);
});
try {
    $ergebnis = $chat->frage($verlauf, $sprache, $spielstand);
} catch (Throwable $fehler) {
    // Reason only, never the question or the character: for the operator's log.
    $meldung = mb_substr($fehler->getMessage(), 0, 300);
    error_log('llb-chat: ' . $meldung);
    @file_put_contents($root . '/phptmp/llb-chat.log',
        json_encode(['zeit' => gmdate('c'), 'dauer' => round(microtime(true) - $beginn, 1),
                     'fehler' => $meldung], JSON_UNESCAPED_UNICODE) . "\n",
        FILE_APPEND | LOCK_EX);
    chat_abbrechen(502, 'Der Assistent antwortet gerade nicht. Bitte noch einmal versuchen.');
}

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
echo json_encode($ergebnis, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
