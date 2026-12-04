<?php

declare(strict_types=1);

/**
 * Front controller of the catalogue site.
 *
 * Every public page goes through here: one small PHP entry, shared Twig
 * templates, prepared data shards. Nothing is written and no session is used.
 */

use Llb\Catalogue;
use Llb\Data;
use Llb\Feedback;
use Llb\Mcp;
use Llb\McpNutzung;
use Llb\Sprache;
use Llb\Page;
use Llb\Router;
use Llb\Shell;
use Llb\Sitemap;
use Llb\View;

// A release lays the app into the web root; the local checkout keeps it one
// level above. Both define the root before this file runs.
$root = getenv('LLB_ROOT') ?: (defined('LLB_ROOT') ? LLB_ROOT : dirname(__DIR__, 2));

// A failing page must never look like a successful one.
set_exception_handler(static function (Throwable $fehler): void {
    http_response_code(500);
    header('Content-Type: text/plain; charset=utf-8');
    error_log('llb: ' . $fehler->getMessage() . ' @ ' . $fehler->getFile() . ':' . $fehler->getLine());
    echo 'Interner Fehler';
});
register_shutdown_function(static function (): void {
    $fehler = error_get_last();
    if ($fehler !== null && in_array($fehler['type'], [E_ERROR, E_PARSE, E_CORE_ERROR, E_COMPILE_ERROR], true)
        && !headers_sent()) {
        http_response_code(500);
        header('Content-Type: text/plain; charset=utf-8');
        echo 'Interner Fehler';
    }
});
// iCloud evicts files in the repository; the local checkouts keep vendor/ out
// of it. A release bundle carries its own vendor/ next to this file.
$vendor = getenv('LLB_VENDOR') ?: $root . '/vendor';
require $vendor . '/autoload.php';

$dataDir = getenv('LLB_DATA') ?: $root . '/phpdata';
$webRoot = getenv('LLB_WEB')
    ?: (defined('LLB_WEB_ROOT') ? LLB_WEB_ROOT : $root . '/web');
$base = getenv('LLB_BASE') ?: 'https://llb.sirhexalot.de';
$cacheDir = getenv('LLB_CACHE') ?: $root . '/phptmp/twig';

if (!is_dir($cacheDir)) {
    @mkdir($cacheDir, 0775, true);
}

$catalogue = new Catalogue($dataDir . '/labels.json', $base);
$data = new Data($dataDir);
// Addresses without a language (root, old flat files) follow the visitor:
// chosen language, then the browser's list, then English.
$sprache = Sprache::ausRequest($_COOKIE, (string) ($_SERVER['HTTP_ACCEPT_LANGUAGE'] ?? ''));
header('Vary: Accept-Language');
$router = new Router($catalogue, $data, $sprache, $webRoot);
$view = new View($root . '/php/templates', is_writable($cacheDir) ? $cacheDir : null);

$path = parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?: '/';

// The catalogue chat with accounts. Not part of the navigation and not in the
// sitemap; it owns a session and must never be cached.
if (preg_match('~^/(de|en|fr)/chat(/.*)?$~', $path, $chatTreffer)) {
    if (!str_ends_with($path, '/')) {
        header('Location: ' . $path . '/', true, 301);
        header('X-Robots-Tag: noindex');
        return;
    }
    $chatSub = trim($chatTreffer[2] ?? '', '/');
    if (!in_array($chatSub, ['', 'anmelden', 'code', 'api', 'verlauf', 'konto', 'abmelden'], true)) {
        http_response_code(404);
        header('Content-Type: text/plain; charset=utf-8');
        echo 'Nicht gefunden.';
        return;
    }
    $chatSeite = new \Llb\ChatSeite($catalogue, $data, $root, $webRoot, $chatTreffer[1], $base);
    $chatSeite->handle($chatSub, $_SERVER, $_POST);
    return;
}

// One access file for everything that talks to the database (feedback, page
// views). A checkout without it keeps those features quiet.
$documentRoot = (string) ($_SERVER['DOCUMENT_ROOT'] ?? '');
$envFile = getenv('LLB_FEEDBACK_ENV')
    ?: (is_file($root . '/phptmp/llb-feedback.env')
        ? $root . '/phptmp/llb-feedback.env'
        : Feedback::defaultEnvPath($documentRoot ?: $root, dirname($root, 2)));

if ($path === '/mcp' || $path === '/mcp/') {
    // Read-only MCP endpoint (stateless Streamable HTTP). One JSON-RPC request
    // per call; no session, no SSE stream. A GET therefore answers 405 with
    // Allow, which is what the transport allows for a server without streams.
    header('Cache-Control: no-store');
    header('X-Content-Type-Options: nosniff');
    $method = strtoupper((string) ($_SERVER['REQUEST_METHOD'] ?? 'GET'));
    if ($method === 'OPTIONS') {
        http_response_code(204);
        header('Allow: POST');
        return;
    }
    if ($method !== 'POST') {
        http_response_code(405);
        header('Allow: POST');
        header('Content-Type: text/plain; charset=utf-8');
        echo "LOTRO Log Book MCP: send JSON-RPC as POST.\n";
        return;
    }
    header('Content-Type: application/json; charset=utf-8');
    $length = (int) ($_SERVER['CONTENT_LENGTH'] ?? 0);
    if ($length > 65536) {
        http_response_code(413);
        echo json_encode(['jsonrpc' => '2.0', 'id' => null, 'error' => [
            'code' => -32600, 'message' => 'Request body too large',
        ]], JSON_UNESCAPED_UNICODE);
        return;
    }
    $raw = (string) file_get_contents('php://input');
    $request = $raw === '' ? null : json_decode($raw, true, 32);
    if (!is_array($request)) {
        http_response_code(400);
        echo json_encode(['jsonrpc' => '2.0', 'id' => null, 'error' => [
            'code' => -32700, 'message' => 'Parse error',
        ]], JSON_UNESCAPED_UNICODE);
        return;
    }
    // A client may announce a revision we do not speak (claude.ai's connector
    // check sends the newest header before it negotiates). Refusing with 400
    // makes claude.ai read it as "sign-in required", so an unknown header is
    // taken as a hint: initialize negotiates down to the newest version we
    // support, and every other method is version-agnostic here anyway.
    $protocol = (string) ($_SERVER['HTTP_MCP_PROTOCOL_VERSION'] ?? '');
    if ($protocol !== '' && !Mcp::supportsVersion($protocol)) {
        header('MCP-Protocol-Version: ' . Mcp::VERSIONS[0]);
    }
    $mcp = new Mcp($catalogue, $data, $sprache, $root . '/phptmp',
        new McpNutzung($envFile));
    if (!$mcp->allow((string) ($_SERVER['REMOTE_ADDR'] ?? ''))) {
        http_response_code(429);
        header('Retry-After: 60');
        echo json_encode(['jsonrpc' => '2.0', 'id' => $request['id'] ?? null, 'error' => [
            'code' => -32000, 'message' => 'Too many requests',
        ]], JSON_UNESCAPED_UNICODE);
        return;
    }
    $response = $mcp->handle($request);
    http_response_code($response['status']);
    if ($response['body'] !== null) {
        echo json_encode($response['body'],
            JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_INVALID_UTF8_SUBSTITUTE);
    }
    // The answer is out; the counter may take its time and must never fail it.
    if (function_exists('fastcgi_finish_request')) {
        fastcgi_finish_request();
    }
    $mcp->nachzaehlen();
    return;
}

if ($path === '/api/feedback') {
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-store');
    header('X-Content-Type-Options: nosniff');
    $feedback = new Feedback(
        $envFile,
        dirname($envFile) . '/llb-feedback-rate.json',
        'llb.sirhexalot.de',
        $root . '/phptmp/llb-feedback.log',
    );
    $post = $_POST;
    if (str_contains(strtolower((string) ($_SERVER['CONTENT_TYPE'] ?? '')), 'application/json')) {
        $json = json_decode((string) file_get_contents('php://input'), true);
        $post = is_array($json) ? $json : [];
    }
    $response = $feedback->submit($_SERVER, $post);
    http_response_code($response['status']);
    echo json_encode($response['body'], JSON_UNESCAPED_UNICODE | JSON_INVALID_UTF8_SUBSTITUTE);
    return;
}

if ($path === '/api/statistik') {
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-store');
    $input = json_decode((string) file_get_contents('php://input'), true);
    $input = is_array($input) ? $input : [];
    $statsFile = getenv('LLB_STATS_FILE') ?: $root . '/phptmp/statistik.json';
    $statistics = new \Llb\Statistics($statsFile);
    $action = (string) ($input['action'] ?? 'current');
    // No cookie: the presence key is a daily salted hash of address and
    // browser string (Statistics::visitorKey). A crawler never counts as a
    // companion, and a client without cookies counts once, not per request.
    $result = $statistics->current();
    if ($action === 'heartbeat') {
        $crawler = new \Jaybizzle\CrawlerDetect\CrawlerDetect();
        if (!$crawler->isCrawler()) {
            $result = $statistics->heartbeat(\Llb\Statistics::visitorKey($_SERVER));
        }
    } elseif ($action === 'import') {
        $result = $statistics->import((string) ($input['event'] ?? ''));
    }
    echo json_encode($result, JSON_UNESCAPED_UNICODE);
    return;
}

// Old application addresses keep working: one 301 to the language path.
if (preg_match('~^/(start(-(en|fr))?|index|gegenstaende|handwerk|reise|ruf|belohnungen|spielstand|companion|plugin|suche|gegenstand)\.html$~', $path)) {
    $ziel = $router->legacyTarget($path, $_GET);
    if ($ziel !== null) {
        // An explicit ?lang= is permanent; a detected language is not, because
        // the same address answers differently for another browser.
        $code = isset($_GET['lang']) ? 301 : 302;
        header('Location: ' . $ziel, true, $code);
        header('X-Robots-Tag: noindex');
        return;
    }
}
// The reward browser lists items only. Old shared links that opened its title
// or virtue tab keep working and land on that catalogue list instead.
// A language in the path wins over the visitor's detected language.
$pfadsprache = preg_match('~^/(de|en|fr)(/|$)~', $path, $treffer) ? $treffer[1] : $sprache;
if (rtrim($path, '/') === rtrim($catalogue->appRoute($pfadsprache, 'belohnungen'), '/')) {
    $ziel = $catalogue->rewardTabTarget($pfadsprache, $_GET);
    if ($ziel !== null) {
        header('Location: ' . $ziel, true, 301);
        header('X-Robots-Tag: noindex');
        return;
    }
}

$result = $router->resolve($path, $_GET);

if ($result['status'] === 301 || $result['status'] === 302) {
    $code = $result['status'] === 301 ? 301 : 302;
    /* A redirect target without its own query keeps the request's parameters:
       `/de/reise?nach=…` must not lose its destination on the way to the
       trailing-slash address. Targets that carry a query keep it untouched. */
    $ziel = $result['redirect'];
    $query = $_SERVER['QUERY_STRING'] ?? '';
    if ($query !== '' && !str_contains($ziel, '?')) {
        $ziel .= '?' . $query;
    }
    header('Location: ' . $ziel, true, $code);
    header('X-Robots-Tag: noindex');
    return;
}

if ($result['status'] === 404) {
    http_response_code(404);
    header('Content-Type: text/html; charset=utf-8');
    header('X-Robots-Tag: noindex');
    $file = $webRoot . '/404.html';
    if (is_file($file)) {
        readfile($file);
        return;
    }
    echo '<!doctype html><meta charset="utf-8"><title>404</title><h1>404</h1>';
    return;
}

if (isset($result['sitemap'])) {
    $sitemaps = new Sitemap($dataDir, $base);
    $xml = $result['sitemap'] === '/sitemap.xml'
        ? $sitemaps->index()
        : $sitemaps->section($result['sitemap']);
    if ($xml === null) {
        http_response_code(404);
        header('Content-Type: text/plain; charset=utf-8');
        echo 'Unbekannte Sitemap';
        return;
    }
    header('Content-Type: application/xml; charset=utf-8');
    header('Cache-Control: public, max-age=3600');
    echo $xml;
    return;
}

$lang = explode('/', trim($path, '/'))[0];
$shell = new Shell($catalogue, $data, $webRoot, $lang);
$page = new Page($catalogue, $data, $shell, $view, $lang);
if (isset($result['fragment'])) {
    $html = $page->renderFragment($result['fragment'], $result['id']);
    if ($html === null) {
        http_response_code(404);
        header('X-Robots-Tag: noindex');
        return;
    }
    header('Content-Type: text/html; charset=utf-8');
    header('Cache-Control: public, max-age=3600');
    header('X-Robots-Tag: noindex');
    echo $html;
    return;
}
$html = match (true) {
    isset($result['app']) => $page->renderApp($result['lang'], $result['app']),
    isset($result['list']) => $page->renderList($result['list']),
    default => $page->render($result['kind'], $result['id']),
};

if ($html === null) {
    http_response_code(404);
    header('Content-Type: text/html; charset=utf-8');
    readfile($webRoot . '/404.html');
    return;
}

header('Content-Type: text/html; charset=utf-8');
// Revalidate on every navigation: a page cached for minutes kept showing
// a half-written upload long after the data was there.
if (isset($result['app']) && $result['app'] === 'feedback') {
    // The page embeds a per-session token; it must never be reused from cache.
    header('Cache-Control: private, no-store, max-age=0, must-revalidate');
    header('Pragma: no-cache');
    header('Expires: Thu, 01 Jan 1970 00:00:00 GMT');
} elseif (isset($result['app']) && in_array($result['app'], ['karte', 'taten'], true)) {
    // The map shell is frequently updated; do not let the browser reuse old HTML.
    header('Cache-Control: no-cache, no-store, must-revalidate, max-age=0');
    header('Pragma: no-cache');
    header('Expires: Thu, 01 Jan 1970 00:00:00 GMT');
} else {
    header('Cache-Control: public, max-age=0, must-revalidate');
}
echo $html;

// One count per entity view, language-independent. It runs after the response:
// with FastCGI the visitor never waits, and every database failure is swallowed
// inside Aufrufe, so the page cannot break.
if (isset($result['kind'], $result['id'])) {
    if (function_exists('fastcgi_finish_request')) {
        fastcgi_finish_request();
    }
    (new \Llb\Aufrufe($envFile))->zaehle($result['kind'], $result['id'], $_SERVER);
}
