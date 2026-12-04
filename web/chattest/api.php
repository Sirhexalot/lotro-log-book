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

try {
    $ergebnis = $chat->frage($verlauf, $sprache, $spielstand);
} catch (Throwable $fehler) {
    error_log('llb-chat: ' . $fehler->getMessage());
    chat_abbrechen(502, 'Der Assistent antwortet gerade nicht. Bitte noch einmal versuchen.');
}

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
echo json_encode($ergebnis, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
