<?php

declare(strict_types=1);

/**
 * Daily MCP usage report: which tools were used, what the searches returned.
 *
 * Run by the host's cron manager (konsoleH → Cronjob-Manager) at 09:00 UTC+1:
 *
 *   /usr/bin/php84 /usr/www/users/<konto>/public_html/mm/php/cron/mcp-bericht.php
 *
 * Flags: `--trocken` prints instead of sending, `--html` prints only the HTML,
 * `--tag=2026-11-26` reads another day, `--tage=14` another trend length.
 *
 * Every run writes `phptmp/llb-mcp-bericht.json` for the morning evaluation
 * session. Stored are aggregates only: no address or query text.
 */

use Llb\Feedback;
use Llb\McpNutzung;
use PHPMailer\PHPMailer\PHPMailer;

if (PHP_SAPI !== 'cli') {
    http_response_code(404);
    exit;
}

$root = getenv('LLB_ROOT') ?: dirname(__DIR__, 2);
require $root . '/vendor/autoload.php';

$optionen = ['trocken' => false, 'html' => false, 'tag' => null, 'tage' => 7];
foreach (array_slice($argv ?? [], 1) as $argument) {
    if ($argument === '--trocken') {
        $optionen['trocken'] = true;
    } elseif ($argument === '--html') {
        $optionen['html'] = true;
    } elseif (str_starts_with($argument, '--tag=')) {
        $optionen['tag'] = substr($argument, 6);
    } elseif (str_starts_with($argument, '--tage=')) {
        $optionen['tage'] = max(1, min(31, (int) substr($argument, 7)));
    } else {
        fwrite(STDERR, 'Unbekannte Option: ' . $argument . PHP_EOL);
        exit(2);
    }
}
$tag = $optionen['tag'] ?? gmdate('Y-m-d', time() - 86400);
if (!preg_match('/^\d{4}-\d{2}-\d{2}$/', $tag)
    || date('Y-m-d', (int) strtotime($tag . ' 00:00:00 UTC')) !== $tag) {
    fwrite(STDERR, 'Ungültiger Tag: ' . $tag . PHP_EOL);
    exit(2);
}

$envFile = getenv('LLB_FEEDBACK_ENV') ?: $root . '/phptmp/llb-feedback.env';
if (!is_file($envFile)) {
    protokoll($root, $tag, 'Zugangsdatei fehlt: ' . $envFile);
    fwrite(STDERR, 'MISSING: ' . $envFile . PHP_EOL);
    exit(1);
}

$nutzung = new McpNutzung($envFile);
if (!$nutzung->verbunden()) {
    protokoll($root, $tag, 'Datenbank nicht erreichbar');
    echo 'Datenbank nicht erreichbar – keine Auswertung.' . PHP_EOL;
    exit(1);
}
$bericht = $nutzung->bericht($tag, $optionen['tage']);
$berichteWerte = $nutzung->valueReport($tag);
$bericht['werte'] = $berichteWerte;
if (!$optionen['trocken']) {
    $nutzung->pruneValues();
}

$WERKZEUG = ['search_catalog' => 'Suche', 'get_entry' => 'Detail', 'plan_travel' => 'Reise',
              'error' => 'Fehler'];
$ERGEBNIS = ['treffer' => 'Treffer', 'leer' => 'ohne Treffer', 'fehler' => 'Fehler'];
$TYP = ['quest' => 'Aufgabe', 'deed' => 'Tat', 'item' => 'Gegenstand',
        'recipe' => 'Rezept', 'title' => 'Titel', 'virtue' => 'Tugend', 'set' => 'Set',
        'quest-giver' => 'Auftraggeber', 'vendor' => 'Händler', 'faction' => 'Fraktion',
        'landmark' => 'Landmarke', 'instance' => 'Instanz', 'area' => 'Gebiet',
        'region' => 'Region', 'default' => 'ohne Typ', '' => 'ohne Typ'];
$FILTER = ['query' => 'Textsuche', 'type' => 'Typ', 'area' => 'Gebiet',
           'reward' => 'Belohnung', 'min_level' => 'Stufe ab', 'max_level' => 'Stufe bis'];
$SPRACHE = ['de' => 'Deutsch', 'en' => 'Englisch', 'fr' => 'Französisch'];
$WERTFELD = [
    'accept_language' => 'Gemeldete Sprache (HTTP-Anfragen)',
    'initialize_client' => 'Verbindungsaufbauten nach gemeldetem Client',
    'area' => 'Gebiet (Katalog-ID)', 'class' => 'Klasse', 'category' => 'Gegenstandskategorie',
    'item_type' => 'Gegenstandsart', 'slot' => 'Ausrüstungsplatz', 'profession' => 'Beruf',
    'tier' => 'Handwerksstufe', 'cluster' => 'Instanzgruppe', 'players' => 'Gruppengröße',
    'max_duration' => 'Dauer bis (Minuten)', 'min_level' => 'Stufe ab',
    'max_level' => 'Stufe bis', 'id' => 'Eintrags-ID', 'from' => 'Reise: Startstation',
    'to' => 'Reise: Zielstation',
];

$gesamt = (int) $bericht['gesamt'];
$treffer = (int) ($bericht['ergebnisse']['treffer'] ?? 0);
$leer = (int) ($bericht['ergebnisse']['leer'] ?? 0);
$fehler = (int) ($bericht['ergebnisse']['fehler'] ?? 0);
$leerquote = $treffer + $leer > 0 ? round($leer * 100 / ($treffer + $leer)) : 0;

$einleitung = $gesamt === 0
    ? 'Am ' . $tag . ' gab es keine MCP-Werkzeugaufrufe.'
    : 'Am ' . $tag . ' gab es ' . $gesamt . ' MCP-Werkzeugaufrufe: ' . $treffer
        . ' mit Treffern, ' . $leer . ' ohne Treffer (' . $leerquote . ' %) und '
        . $fehler . ' Fehler.';

$html = '<p>' . htmlspecialchars($einleitung, ENT_QUOTES) . '</p>';
if ($gesamt > 0) {
    $html .= tabelle('Werkzeug', $bericht['werkzeuge'], $WERKZEUG);
    $html .= tabelle('Ergebnis', $bericht['ergebnisse'], $ERGEBNIS);
    $html .= tabelle('Sprache', $bericht['sprachen'], $SPRACHE);
    $html .= tabelle('Eintragstyp', $bericht['typen'], $TYP);
    $html .= tabelle('Gesetzte Filter', $bericht['filter'], $FILTER);
    $tage = [];
    foreach ($bericht['verlauf'] as $zeile) {
        $tage[$zeile['tag']][$zeile['werkzeug']] = ($tage[$zeile['tag']][$zeile['werkzeug']] ?? 0)
            + (int) $zeile['zahl'];
        $tage[$zeile['tag']]['__gesamt'] = ($tage[$zeile['tag']]['__gesamt'] ?? 0)
            + (int) $zeile['zahl'];
    }
    if ($tage !== []) {
        $html .= '<h3 style="font-family:sans-serif;font-size:15px">Verlauf</h3>'
            . '<table cellpadding="6" cellspacing="0" border="0" style="border-collapse:collapse;font-family:sans-serif;font-size:14px">'
            . '<tr style="background:#eee;text-align:left"><th>Tag</th><th>Suche</th><th>Detail</th><th>Reise</th><th>Fehler</th><th>gesamt</th></tr>';
        ksort($tage);
        foreach ($tage as $datum => $werte) {
            $html .= '<tr style="border-top:1px solid #ddd">'
                . '<td>' . htmlspecialchars((string) $datum, ENT_QUOTES) . '</td>'
                . '<td>' . (int) ($werte['search_catalog'] ?? 0) . '</td>'
            . '<td>' . (int) ($werte['get_entry'] ?? 0) . '</td>'
            . '<td>' . (int) ($werte['plan_travel'] ?? 0) . '</td>'
                . '<td>' . (int) ($werte['error'] ?? 0) . '</td>'
                . '<td><b>' . (int) ($werte['__gesamt'] ?? 0) . '</b></td></tr>';
        }
        $html .= '</table>';
    }
}
$abschnitte = [['Werkzeug', $bericht['werkzeuge'], $WERKZEUG],
               ['Ergebnis', $bericht['ergebnisse'], $ERGEBNIS],
               ['Sprache', $bericht['sprachen'], $SPRACHE],
               ['Eintragstyp', $bericht['typen'], $TYP],
               ['Filter', $bericht['filter'], $FILTER]];
if ($berichteWerte !== []) {
    $verbindungen = array_sum($berichteWerte['initialize_client'] ?? []);
    $anfragen = array_sum($berichteWerte['accept_language'] ?? []);
    $nutzungsinfo = "HTTP-Anfragen: $anfragen. Verbindungsaufbauten: $verbindungen "
        . '(keine Anzahl eindeutiger Nutzer).';
    $html .= '<p>' . htmlspecialchars($nutzungsinfo, ENT_QUOTES) . '</p>';
    foreach ($WERTFELD as $feld => $titel) {
        if (!isset($berichteWerte[$feld])) {
            continue;
        }
        $namen = $feld === 'accept_language' ? $SPRACHE + ['unknown' => 'Unbekannt']
            : ($feld === 'initialize_client' ? ['other' => 'Sonstige / unbekannt'] : []);
        $html .= tabelle($titel, $berichteWerte[$feld], $namen);
        $abschnitte[] = [$titel, $berichteWerte[$feld], $namen];
    }
}
$html .= '<p style="color:#666;font-size:12px">Aggregate aus llb_mcp_nutzung: Tag (UTC), '
    . 'Werkzeug, Sprache, Typ, gesetzte Filter und Ergebnis. Katalogwerte und HTTP-Zählwerte '
    . 'stammen aus llb_mcp_wert. Keine Suchtexte oder Adressen.</p>';

$text = $einleitung . "\n\n" . (isset($nutzungsinfo) ? $nutzungsinfo . "\n\n" : '');
foreach ($abschnitte as [$titel, $werte, $namen]) {
    if ($werte === []) {
        continue;
    }
    $text .= $titel . ":\n";
    foreach ($werte as $schluessel => $zahl) {
        $text .= sprintf("  %-24s %d\n", $namen[(string) $schluessel] ?? $schluessel, $zahl);
    }
    $text .= "\n";
}

if (!$optionen['trocken']) {
    $ziel = $root . '/phptmp/llb-mcp-bericht.json';
    $json = ['stand' => gmdate('c'), 'tag' => $tag, 'tage' => $optionen['tage']]
        + $bericht;
    if (!is_dir(dirname($ziel))) {
        @mkdir(dirname($ziel), 0775, true);
    }
    @file_put_contents($ziel, json_encode($json, JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT));
}

$betreff = 'LOTRO Log Book · MCP-Nutzung am ' . $tag;
if ($optionen['trocken']) {
    if ($optionen['html']) {
        echo $html . PHP_EOL;
        exit(0);
    }
    echo 'BETREFF: ' . $betreff . PHP_EOL . PHP_EOL . $text . PHP_EOL;
    echo 'HTML: ' . strlen($html) . ' Bytes' . PHP_EOL;
    exit(0);
}

$werte = Feedback::readEnv($envFile);
$empfaenger = getenv('LLB_REPORT_TO') ?: 'llb@sirhexalot.de';
$absender = (string) ($werte['LLB_FEEDBACK_FROM'] ?? $werte['LLB_FEEDBACK_SMTP_USER'] ?? '');
try {
    if ($absender === '' || empty($werte['LLB_FEEDBACK_SMTP_HOST'])) {
        throw new RuntimeException('SMTP ist nicht konfiguriert');
    }
    $mailer = new PHPMailer(true);
    $mailer->isSMTP();
    $mailer->Host = $werte['LLB_FEEDBACK_SMTP_HOST'];
    $mailer->Port = (int) ($werte['LLB_FEEDBACK_SMTP_PORT'] ?? 587);
    $mailer->SMTPAuth = true;
    $mailer->Username = $werte['LLB_FEEDBACK_SMTP_USER'];
    $mailer->Password = $werte['LLB_FEEDBACK_SMTP_PASSWORD'];
    $mailer->SMTPSecure = PHPMailer::ENCRYPTION_STARTTLS;
    $mailer->Timeout = 20;
    $mailer->SMTPDebug = 0;
    $mailer->CharSet = PHPMailer::CHARSET_UTF8;
    $mailer->setFrom($absender, 'LOTRO Log Book');
    $mailer->addAddress($empfaenger);
    $mailer->Subject = $betreff;
    $mailer->isHTML(true);
    $mailer->Body = $html;
    $mailer->AltBody = $text;
    $mailer->send();
} catch (\Throwable $fehler) {
    protokoll($root, $tag, 'Versand fehlgeschlagen: ' . $fehler->getMessage());
    fwrite(STDERR, 'Versand fehlgeschlagen: ' . $fehler->getMessage() . PHP_EOL);
    exit(1);
}

protokoll($root, $tag, $gesamt . ' Aufrufe, ' . $leer . ' ohne Treffer, gesendet an ' . $empfaenger);
echo 'Gesendet an ' . $empfaenger . ': ' . $gesamt . ' Aufrufe, ' . $leer
    . ' ohne Treffer.' . PHP_EOL;

/** One small two-column table; unknown values keep their key. */
function tabelle(string $titel, array $werte, array $namen): string
{
    if ($werte === []) {
        return '';
    }
    $html = '<h3 style="font-family:sans-serif;font-size:15px">'
        . htmlspecialchars($titel, ENT_QUOTES) . '</h3>'
        . '<table cellpadding="6" cellspacing="0" border="0" '
        . 'style="border-collapse:collapse;font-family:sans-serif;font-size:14px">';
    foreach ($werte as $schluessel => $zahl) {
        $html .= '<tr style="border-top:1px solid #ddd"><td>'
            . htmlspecialchars($namen[(string) $schluessel] ?? (string) $schluessel, ENT_QUOTES)
            . '</td><td><b>' . (int) $zahl . '</b></td></tr>';
    }
    return $html . '</table>';
}

function protokoll(string $root, string $tag, string $zeile): void
{
    $verzeichnis = $root . '/phptmp';
    if (!is_dir($verzeichnis)) {
        @mkdir($verzeichnis, 0775, true);
    }
    @file_put_contents($verzeichnis . '/llb-mcp-bericht.log',
        gmdate('Y-m-d H:i:s') . ' UTC · ' . $tag . ' · ' . $zeile . PHP_EOL,
        FILE_APPEND | LOCK_EX);
}
