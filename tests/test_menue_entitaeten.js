/* Every catalogue entity that has a list page appears in the menu, in both
 * renderers. The server menu (Shell.php) and the client menu (menue.js) are
 * separate files; one of them losing an entry hid the vendors for a while and
 * the Vorkommen page for another. */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.join(__dirname, '..');

const menue = fs.readFileSync(path.join(root, 'web/menue.js'), 'utf8');
const shell = fs.readFileSync(path.join(root, 'php/src/Shell.php'), 'utf8');

// The entities with their own list page, their label and their menu description.
const eintraege = [
	{ key: 'vendor', texte: 'menue_haendler', desc: 'd_haendler', href: '/de/haendler/' },
	{ key: 'giver', texte: 'menue_auftraggeber', desc: 'd_auftraggeber', href: '/de/auftraggeber/' },
	{ key: 'set', texte: 'menue_sets', desc: 'd_sets', href: '/de/set/' },
	{ key: 'vorkommen', texte: 'menue_vorkommen', desc: 'd_vorkommen', href: '/de/vorkommen/' },
	{ key: 'mount', texte: 'menue_reittiere', desc: 'd_reittiere', href: '/de/reittier/' },
	{ key: 'housing', texte: 'menue_haeuser', desc: 'd_haeuser', href: '/de/haus/' },
];

for (const eintrag of eintraege) {
	assert.match(shell, new RegExp("\\['" + eintrag.key + "'"), 'Shell.php ohne ' + eintrag.key);
}

// The client menu must know the segment, the entry and its label.
const context = { window: {} };
vm.createContext(context);
for (const file of ['texte-i18n.js']) {
	vm.runInContext(fs.readFileSync(path.join(root, 'web', file), 'utf8'), context);
}
const texte = context.window.MQL_TEXTE;
for (const lang of ['de', 'en', 'fr']) {
	for (const eintrag of eintraege) {
		assert.ok(texte[lang][eintrag.texte], lang + ': ' + eintrag.texte + ' fehlt');
		assert.ok(texte[lang][eintrag.desc], lang + ': ' + eintrag.desc + ' fehlt');
	}
}

const APP = { de: 'vorkommen', en: 'resources', fr: 'ressources' };
for (const lang of ['de', 'en', 'fr']) {
	assert.match(menue, new RegExp("vorkommen:\\s*'" + APP[lang] + "'"),
		lang + ': Adresse für Vorkommen fehlt');
}
assert.match(menue, /seite:\s*'vorkommen'[^}]*app\('vorkommen'\)/, 'Menüeintrag Vorkommen fehlt');
assert.match(menue, /vorkommen:\s*'gegenstaende'/, 'Vorkommen ist keiner Familie zugeordnet');

assert.match(menue, /vendor:\s*'(haendler|vendor|marchand)'/, 'Segment für Händler fehlt');
assert.match(menue, /seite:\s*'vendor'[^}]*pfad\('vendor'\)/, 'Menüeintrag Händler fehlt');
assert.match(menue, /vendor:\s*'gegenstaende'/, 'Händler ist keiner Familie zugeordnet');
assert.match(menue, /seite:\s*'giver'|seite:\s*'auftraggeber'/, 'Auftraggeber fehlt im Clientmenü');
assert.match(menue, /reittier:\s*'reittier'/, 'Segment für Reittiere fehlt');
assert.match(menue, /housing:\s*'(haus|housing|maison)'/, 'Segment für Häuser fehlt');
assert.match(menue, /seite:\s*'housing'[^}]*app\('housing'\)/, 'Menüeintrag Häuser fehlt');
assert.match(menue, /housing:\s*'welt'/, 'Häuser ist keiner Familie zugeordnet');
assert.match(menue, /seite:\s*'reittier'[^}]*pfad\('reittier'\)/, 'Menüeintrag Reittiere fehlt');
assert.match(menue, /reittier:\s*'belohnungen'/, 'Reittiere ist keiner Familie zugeordnet');
console.log('Menü: Server- und Clientmenü führen dieselben Entitäten.');