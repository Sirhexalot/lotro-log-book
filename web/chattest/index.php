<?php

declare(strict_types=1);

/** The hidden chat probe page. Not in the navigation, not in the sitemap. */

require __DIR__ . '/basis.php';

$sprache = is_string($_GET['lang'] ?? null) && in_array($_GET['lang'], ['de', 'en', 'fr'], true)
    ? $_GET['lang'] : 'de';

$t = [
    'de' => [
        'titel' => 'Chatprobe', 'unter' => 'Frag den Katalog',
        'hinweis' => 'Nicht verlinkte Testseite. Die Antworten stammen aus dem Katalog, Fehler sind möglich.',
        'platzhalter' => 'Zum Beispiel: Welche Aufgaben in Bree geben auf Stufe 20 bis 30 einen Bogen?',
        'du' => 'Du', 'intro' => 'Frag nach Aufgaben, Taten, Gegenständen, Rezepten, Händlern, Vorkommen oder einer Reise.',
        'neu' => 'Neues Gespräch', 'fehler' => 'Das hat nicht geklappt:',
        'genutzt' => 'Nachgeschlagen', 'kosten' => 'Kosten',
        'beispiele' => 'Beispiele', 'anleitung' => 'Du willst deinen eigenen Chat verbinden?',
        'anleitung_link' => 'Anleitung für Claude, Codex und ChatGPT',
        'fuss' => 'Der Spielstand bleibt lokal. Die Probe speichert nur Zähler, keinen Gesprächsinhalt.',
        'stand' => 'Meinen Spielstand mitsenden',
        'stand_hinweis' => 'Stufe, Klasse, Berufe und Zähler aus deinem lokalen Import gehen mit der Frage an OpenRouter. Der Server speichert sie nicht.',
        'zu_langsam' => 'Die Antwort hat zu lange gebraucht. Bitte noch einmal fragen.',
    ],
    'en' => [
        'titel' => 'Chat trial', 'unter' => 'Ask the catalogue',
        'hinweis' => 'Unlinked test page. Answers come from the catalogue; mistakes are possible.',
        'platzhalter' => 'For example: which quests in Bree give a bow at level 20 to 30?',
        'du' => 'You', 'intro' => 'Ask about quests, deeds, items, recipes, vendors, resources or a journey.',
        'neu' => 'New conversation', 'fehler' => 'That did not work:',
        'genutzt' => 'Looked up', 'kosten' => 'Cost',
        'beispiele' => 'Examples', 'anleitung' => 'Want to connect your own chat?',
        'anleitung_link' => 'Guide for Claude, Codex and ChatGPT',
        'fuss' => 'Character progress stays local. The trial stores counters only, never the conversation.',
        'stand' => 'Send my character along',
        'stand_hinweis' => 'Level, class, professions and counters from your local import go with the question to OpenRouter. The server does not store them.',
        'zu_langsam' => 'The answer took too long. Please ask again.',
    ],
    'fr' => [
        'titel' => 'Essai de chat', 'unter' => 'Interrogez le catalogue',
        'hinweis' => 'Page de test non liée. Les réponses viennent du catalogue ; des erreurs sont possibles.',
        'platzhalter' => 'Par exemple : quelles quêtes à Bree donnent un arc du niveau 20 à 30 ?',
        'du' => 'Vous', 'intro' => 'Posez une question sur les quêtes, prouesses, objets, recettes, marchands, gisements ou un voyage.',
        'neu' => 'Nouvelle conversation', 'fehler' => 'Cela n’a pas fonctionné :',
        'genutzt' => 'Consulté', 'kosten' => 'Coût',
        'beispiele' => 'Exemples', 'anleitung' => 'Vous voulez connecter votre propre chat ?',
        'anleitung_link' => 'Guide pour Claude, Codex et ChatGPT',
        'fuss' => 'La progression reste locale. L’essai ne stocke que des compteurs, jamais la conversation.',
        'stand' => 'Envoyer mon personnage avec la question',
        'stand_hinweis' => 'Niveau, classe, métiers et compteurs de votre import local partent avec la question vers OpenRouter. Le serveur ne les stocke pas.',
        'zu_langsam' => 'La réponse a mis trop de temps. Veuillez redemander.',
    ],
][$sprache];

$w = ['de' => '/de/im-chat/', 'en' => '/en/in-chat/', 'fr' => '/fr/dans-le-chat/'][$sprache];
$beispiele = [
    'de' => ['Welche Aufgaben in Bree geben auf Stufe 20 bis 30 einen Bogen?',
             'Wo finde ich Eichenzweige?',
             'Was kostet die Reise von Tinnudir nach Esteldín?'],
    'en' => ['Which quests in Bree give a bow at level 20 to 30?',
             'Where do I find Oak Branches?',
             'What does the journey from Tinnudir to Esteldín cost?'],
    'fr' => ['Quelles quêtes à Bree donnent un arc du niveau 20 à 30 ?',
             'Où trouver des branches de chêne ?',
             'Combien coûte le voyage de Tinnudir à Esteldín ?'],
][$sprache];
?>
<!doctype html>
<html lang="<?= $sprache ?>" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow, noarchive">
<title><?= htmlspecialchars($t['titel']) ?> – LOTRO Log Book</title>
<link rel="stylesheet" href="/gemeinsam.css">
<link rel="stylesheet" href="/knopf.css">
<link rel="stylesheet" href="/chattest/chat.css">
<script>
(function(){var t='dark';try{var s=localStorage.getItem('mql.theme');if(s==='light'||s==='dark')t=s;}catch(e){}
document.documentElement.setAttribute('data-theme',t);})();
</script>
</head>
<body class="chatprobe" data-sprache="<?= $sprache ?>">
<main class="chatprobe-huelle">
	<header class="chatprobe-kopf">
		<div>
			<p class="chatprobe-marke">LOTRO Log Book</p>
			<h1><?= htmlspecialchars($t['titel']) ?></h1>
			<p class="chatprobe-unter"><?= htmlspecialchars($t['unter']) ?></p>
		</div>
		<button type="button" class="llb-knopf" data-art="rand" id="neu"><?= htmlspecialchars($t['neu']) ?></button>
	</header>

	<p class="chatprobe-hinweis"><?= htmlspecialchars($t['hinweis']) ?></p>

	<label class="chatprobe-opt" id="spielstand-opt" hidden>
		<input type="checkbox" id="spielstand" checked>
		<span><strong id="spielstand-name"><?= htmlspecialchars($t['stand']) ?></strong>
			<span class="chatprobe-opt-hinweis"><?= htmlspecialchars($t['stand_hinweis']) ?></span></span>
	</label>

	<section class="chatprobe-flaeche" aria-label="<?= htmlspecialchars($t['titel']) ?>">
		<deep-chat id="chat"></deep-chat>
	</section>
	<p class="chatprobe-meta" id="meta" hidden></p>

	<div class="chatprobe-beispiele">
		<span><?= htmlspecialchars($t['beispiele']) ?>:</span>
		<?php foreach ($beispiele as $frage): ?>
		<button type="button" class="chatprobe-chip" data-frage="<?= htmlspecialchars($frage) ?>"><?= htmlspecialchars($frage) ?></button>
		<?php endforeach; ?>
	</div>

	<footer class="chatprobe-fuss">
		<p><?= htmlspecialchars($t['fuss']) ?></p>
		<p><?= htmlspecialchars($t['anleitung']) ?> <a href="<?= htmlspecialchars($w) ?>"><?= htmlspecialchars($t['anleitung_link']) ?></a></p>
	</footer>
</main>

<script type="application/json" id="texte"><?= json_encode([
	'intro' => $t['intro'], 'du' => $t['du'], 'fehler' => $t['fehler'],
	'genutzt' => $t['genutzt'], 'kosten' => $t['kosten'], 'platzhalter' => $t['platzhalter'],
	'stand' => $t['stand'], 'zu_langsam' => $t['zu_langsam'],
], JSON_UNESCAPED_UNICODE | JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT) ?></script>
<script src="/speicher.js?v=<?= htmlspecialchars((string) (@filemtime(__DIR__ . '/../speicher.js') ?: 0)) ?>" defer></script>
<script type="module" src="/chattest/deep-chat.js"></script>
<script src="/chattest/chat.js" defer></script>
</body>
</html>
