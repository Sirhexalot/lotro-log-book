<?php

declare(strict_types=1);

/**
 * Bootstrap for the hidden chat probe: config, Basic auth, paths.
 *
 * The page is a test surface. It is not part of the navigation, not in the
 * sitemap and blocked by an HTTP Basic challenge. Credentials and the API key
 * live in phptmp/llb-chat.env, never in the repository.
 */

use Llb\ChatProbe;

$root = getenv('LLB_ROOT') ?: dirname(__DIR__);
$vendor = getenv('LLB_VENDOR') ?: $root . '/vendor';
$dataDir = getenv('LLB_DATA') ?: $root . '/phpdata';
$base = getenv('LLB_BASE') ?: 'https://llb.sirhexalot.de';

require $vendor . '/autoload.php';

/** The private env file can sit in phptmp/ or one level above the web root. */
function chat_env_pfad(string $root): string
{
    $kandidaten = [];
    $fest = getenv('LLB_CHAT_ENV');
    if (is_string($fest) && $fest !== '') {
        $kandidaten[] = $fest;
    }
    $documentRoot = (string) ($_SERVER['DOCUMENT_ROOT'] ?? '');
    foreach (array_unique(array_filter([$root, $documentRoot])) as $start) {
        $cursor = rtrim((string) $start, DIRECTORY_SEPARATOR);
        for ($tiefe = 0; $tiefe < 4 && $cursor !== ''; $tiefe++) {
            $kandidaten[] = $cursor . '/phptmp/llb-chat.env';
            $kandidaten[] = $cursor . '/llb-chat.env';
            $naechster = dirname($cursor);
            if ($naechster === $cursor) {
                break;
            }
            $cursor = $naechster;
        }
    }
    foreach (array_unique($kandidaten) as $pfad) {
        if (is_file($pfad) && is_readable($pfad)) {
            return $pfad;
        }
    }
    return $root . '/phptmp/llb-chat.env';
}

$envPfad = chat_env_pfad($root);
$einstellungen = ChatProbe::konfiguration($envPfad);

/** Answer with a status code and a short line, then stop. */
function chat_abbrechen(int $status, string $meldung, array $kopf = []): never
{
    http_response_code($status);
    header('Content-Type: text/plain; charset=utf-8');
    header('Cache-Control: no-store');
    foreach ($kopf as $zeile) {
        header($zeile);
    }
    echo $meldung;
    exit;
}

$benutzer = (string) ($einstellungen['CHAT_BENUTZER'] ?? 'llb');
$hash = (string) ($einstellungen['CHAT_PASSWORT_HASH'] ?? '');
if ($hash === '') {
    chat_abbrechen(503, 'Die Chatprobe ist noch nicht eingerichtet (' . $envPfad . ').');
}

$paar = $_SERVER['PHP_AUTH_USER'] ?? null;
$passwort = $_SERVER['PHP_AUTH_PW'] ?? '';
if ($paar === null && isset($_SERVER['HTTP_AUTHORIZATION'])
    && preg_match('/^Basic\s+(\S+)$/i', (string) $_SERVER['HTTP_AUTHORIZATION'], $treffer)) {
    $klartext = base64_decode($treffer[1], true);
    if (is_string($klartext) && str_contains($klartext, ':')) {
        [$paar, $passwort] = explode(':', $klartext, 2);
    }
}
if (!is_string($paar) || !hash_equals($benutzer, $paar) || !password_verify($passwort, $hash)) {
    chat_abbrechen(401, 'Anmeldung nötig.', ['WWW-Authenticate: Basic realm="LOTRO Log Book Chat"']);
}

header('X-Robots-Tag: noindex, nofollow, noarchive');
header('Referrer-Policy: same-origin');
