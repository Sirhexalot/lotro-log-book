'use strict';

/*
 * Deed finder: only evidenced facets.
 *
 * The deed side of the shared finder must not invent filters. A deed without a
 * kind keeps no kind option, a reward kind appears only when a deed grants one.
 * Place comes from the deed's own catalogue path, progress from the imported
 * character or a manual status.
 */

const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function fakeElement(tag) {
	return {
		tagName: tag,
		children: [],
		className: '',
		textContent: '',
		append(...children) { this.children.push(...children); },
		appendChild(child) { this.children.push(child); },
		addEventListener() {},
		replaceChildren(...children) { this.children = children; }
	};
}

function finder(deeds, imported) {
	let captured;
	const events = {};
	let reads = 0;
	let character = imported ? { quests: [], deeds: ['DONE0001'], level: '20',
		laufend: { RUN00001: [] }, manuell: {} } : null;
	const window = {
		MQL_REPLACED: {},
		addEventListener: (name, listener) => { events[name] = listener; },
		MQL_SPEICHER: {
			aktiv: () => { reads++; return character; }
		},
		// The page's words come from the catalogue (texte-i18n.js); the progress
		// words from status.js. Both are real script inputs, not a page dictionary.
		MQL_TEXTE: { de: {
			tatenfinder_suche: 'Taten suchen', tatenfinder_platzhalter: 'Tat oder Gebiet',
			tatenfinder_anzahl: '%s Taten', tatenfinder_gebiet: 'Region und Landschaft',
			tatenfinder_art: 'Tatenart', tatenfinder_belohnung: 'Belohnung',
			tatenfinder_name: 'Name', tatenfinder_keine: 'Keine passenden Taten gefunden.',
			tatenfinder_tugend: 'Tugend', tatenfinder_titel: 'Titel', tatenfinder_punkte: 'LOTRO-Punkte'
		} },
		MQL_STATUS_UI: { words: () => ({progress: 'Fortschritt', all: 'Alle', open: 'Nicht begonnen',
			running: 'Begonnen', done: 'Erledigt'}) },
		MQL_FILTERADAPTER: { codec: (fields, defaults) => ({ fields, defaults, ownedParams: fields.map((f) => f.param) }), client: options => options },
		MQL_FILTER_UI: { mount: (root, options) => { captured = options; return { setCharacterContext: () => {} }; } }
	};
	const document = { documentElement: { lang: 'de' }, createElement: fakeElement };
	const context = {
		window, document, location: { origin: 'https://example.test', pathname: '/de/finden/taten/' },
		URL, Set, Array, String, Number, Object, Math, JSON
	};
	vm.runInNewContext(fs.readFileSync('web/sortierung.js', 'utf8'), context);
	context.MQL_SORT = window.MQL_SORT;
	vm.runInNewContext(fs.readFileSync('web/karten-tatenfilter.js', 'utf8'), context);
	window.MQL_KARTEN_TATENFILTER.mount({}, deeds, () => {});
	return { config: captured.config, adapter: captured.adapter, reads: () => reads,
		setCharacter: (next) => { character = next; events['mql-status'](); } };
}

const deeds = [
	// Evidenced kind and two reward kinds.
	{i:'DEED0001', n:'Die Klingenkunde', a:'Klasse', r:'Eriador', z:'Trollhöhen', l:'44',
	 f:['Eriador','Trollhöhen'], rw:[['v','Tugend',1],['i','Gegenstand',1]], lp:10,
	 th:'class', tp:[['theme:class','Klassenaufgaben'],['category:37','Jäger']]},
	// Kind but only one reward.
	{i:'DEED0002', n:'Ein Fest im Auenland', a:'Ruf', r:'Eriador', z:'Das Auenland', l:'10',
	 f:['Eriador','Das Auenland'], rw:[['v','Tugend',1]]},
	// No kind: the vocabulary of the data does not name one.
	{i:'DEED0003', n:'Ohne Art', r:'Rohan', z:'Die Steppe', l:'75',
	 f:['Rohan','Die Steppe'], rw:[]},
	// For progress.
	{i:'DONE0001', n:'Erledigt', a:'Ruf', r:'Eriador', z:'Das Auenland', l:'10', f:['Eriador','Das Auenland'], rw:[]},
	{i:'RUN00001', n:'Läuft', a:'Ruf', r:'Eriador', z:'Das Auenland', l:'10', f:['Eriador','Das Auenland'], rw:[]},
	{i:'OPEN0001', n:'Offen', a:'Ruf', r:'Eriador', z:'Das Auenland', l:'10', f:['Eriador','Das Auenland'], rw:[]},
];

const unimported = finder(deeds, false);
const groups = Object.fromEntries(unimported.config.groups.map(group => [group.id, group]));
assert.deepEqual(Array.from(unimported.config.groups, group => group.id),
	['status', 'geography', 'kind', 'reward'],
	'the deed finder offers place, kind, reward and progress - nothing else');
assert.deepEqual(Array.from(groups.kind.options, option => option.value),
	['Klasse', 'Ruf'], 'only kinds the data names become options');
assert.deepEqual(Array.from(groups.reward.options, option => option.value),
	['v', 'lp'], 'only rewards that some deed grants become options');
assert.equal(groups.reward.options.length, 2,
	'the finder offers the three kinds of the deed map view (virtue, title, points); no deed here grants a title');
assert.equal(groups.status.available(), false, 'no progress filter without an imported character or manual status');

const state = filters => ({ q:'', filters:Object.assign({
	status:'all', geography:[], kind:[], reward:[]
}, filters) });
const rows = unimported.adapter.rows;

assert.equal(unimported.adapter.matches(rows[0], state({kind:['Klasse']})), true);
assert.equal(unimported.adapter.matches(rows[1], state({kind:['Klasse']})), false);
assert.equal(unimported.adapter.matches(rows[2], state({kind:['Klasse']})), false,
	'a deed without a kind never matches a kind filter');
assert.equal(unimported.adapter.matches(rows[2], state({kind:['Ruf']})), false);
assert.equal(unimported.adapter.matches(rows[0], state({reward:['v']})), true);
assert.equal(unimported.adapter.matches(rows[4], state({reward:['v']})), false,
	'a reward filter needs the deed to grant that kind');
assert.equal(unimported.adapter.matches(rows[2], state({reward:['v']})), false);
assert.equal(unimported.adapter.matches(rows[0], state({geography:[{region:'Eriador'}]})), true);
assert.equal(unimported.adapter.matches(rows[0], state({geography:[{region:'Eriador', area:'Trollhöhen'}]})), true);
assert.equal(unimported.adapter.matches(rows[0], state({geography:[{region:'Eriador', area:'Das Auenland'}]})), false);
assert.equal(unimported.adapter.matches(rows[2], state({geography:[{region:'Rohan'}]})), true);
assert.equal(unimported.adapter.matches(rows[0], Object.assign(state({}), {q:'KLINGENKUNDE'})), true,
	'the name search ignores case');
assert.equal(unimported.adapter.matches(rows[0], Object.assign(state({}), {q:'trollhöhen'})), true,
	'the place is searchable too');
assert.equal(unimported.adapter.matches(rows[0], Object.assign(state({}), {q:'zzzqqq'})), false);
assert.equal(unimported.adapter.matches(rows[3], state({status:'open'})), false,
	'without progress nothing counts as open');

const facets = unimported.adapter.facets(rows, state({kind:['Klasse']})).kind;
const count = (liste, wert) => liste.find(facet => facet.value === wert).count;
assert.equal(count(facets, 'Klasse'), 1, 'each option counts the rows it would leave');
assert.equal(count(facets, 'Ruf'), 4);
assert.equal(unimported.adapter.facets(rows, state({})).reward.length, 2,
	'every evidenced reward kind gets a facet, even at count zero');

// A row renders without a kind: the column stays empty instead of guessing.
const ziel = fakeElement('ol');
unimported.adapter.renderResults({ payload: [rows[2]] }, ziel);
assert.equal(ziel.children.length, 1);
assert.equal(ziel.children[0].children[0].className, 'finder-treffer');

const imported = finder(deeds, true);
const importedGroups = Object.fromEntries(imported.config.groups.map(group => [group.id, group]));
assert.equal(importedGroups.status.available(), true);
assert.deepEqual(Array.from(importedGroups.status.options, option => option.value),
	['all', 'open', 'running', 'done']);
const importedRows = imported.adapter.rows;
assert.equal(imported.adapter.matches(importedRows[3], state({status:'done'})), true);
assert.equal(imported.adapter.matches(importedRows[4], state({status:'running'})), true);
assert.equal(imported.adapter.matches(importedRows[5], state({status:'open'})), true);
imported.adapter.facets(importedRows, state({}));
assert.equal(imported.reads(), 1, 'all progress facets share one character snapshot');
imported.setCharacter({quests: [], deeds: [], manuell: {deeds: {OPEN0001: 'laufend'}}});
assert.equal(imported.adapter.matches(importedRows[5], state({status:'running'})), true,
	'a manual in-progress status counts as running');
imported.setCharacter({quests: [], deeds: [], manuell: {deeds: {OPEN0001: 'fertig'}}});
assert.equal(imported.adapter.matches(importedRows[5], state({status:'done'})), true,
	'the status event invalidates cached progress');
assert.equal(imported.reads(), 3, 'each status event takes one fresh snapshot');

console.log('Tatenfinder: belegte Facetten, Suche und Fortschritt ok');
