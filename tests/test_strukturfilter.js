'use strict';
/* Explicit place and type fields in the finders (deed finder, quest finder,
 * shared deed index): separate area and type facets, multi-zone matching,
 * consistent facet counts and the still-working class/origin filters. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function fakeElement(tag) {
	return { tagName: tag, children: [], className: '', textContent: '',
		append(...children) { this.children.push(...children); },
		appendChild(child) { this.children.push(child); },
		addEventListener() {}, replaceChildren(...children) { this.children = children; } };
}
function load(script, context, globals) {
	vm.runInNewContext(fs.readFileSync(script, 'utf8'), context);
	Object.assign(context.window, globals || {});
}

// --- Deed finder ---------------------------------------------------------
const deedWindow = {
	MQL_REPLACED: {}, addEventListener() {},
	MQL_SPEICHER: { aktiv: () => null },
	MQL_TEXTE: { de: { tatenfinder_suche: 'Taten suchen', tatenfinder_platzhalter: 'Tat oder Gebiet',
		tatenfinder_anzahl: '%s Taten', tatenfinder_gebiet: 'Gebiet', tatenfinder_art: 'Taten-Typ',
		tatenfinder_belohnung: 'Belohnung', tatenfinder_name: 'Name',
		tatenfinder_keine: 'Keine passenden Taten gefunden.', tatenfinder_tugend: 'Tugend',
		tatenfinder_titel: 'Titel', tatenfinder_punkte: 'LOTRO-Punkte' } },
	MQL_STATUS_UI: { words: () => ({ progress: 'Fortschritt', all: 'Alle', open: 'Nicht begonnen',
		running: 'Begonnen', done: 'Erledigt' }) },
	MQL_FILTERADAPTER: { codec: (fields, defaults) => ({ fields, defaults, ownedParams: fields.map(f => f.param) }),
		client: options => options },
	MQL_FILTER_UI: { mount: (root, options) => { deedWindow.captured = options; return { setCharacterContext() {} }; } }
};
let deedContext = { window: deedWindow, document: { documentElement: { lang: 'de' }, createElement: fakeElement },
	location: { origin: 'https://example.test', pathname: '/de/finden/taten/' }, URL, Set, Array, String, Number, Object, Math, JSON };
vm.runInNewContext(fs.readFileSync('web/sortierung.js', 'utf8'), deedContext);
deedContext.MQL_SORT = deedWindow.MQL_SORT;
load('web/karten-tatenfilter.js', deedContext);
const deedRows = [
	{ i: 'D1', n: 'Multi', a: 'Kategorie-Alt', type: 'Bezwinger', dtype: 'slayer', l: '10',
	  reg: ['Rohan', 'Eriador'], zon: ['Ackerland', 'Das Auenland'],
	  gpl: [['Rohan', 'Ackerland'], ['Eriador', 'Das Auenland']],
	  rw: [['v', 'Tugend', 1]], lp: 5 },
	{ i: 'D2', n: 'Zwei Zonen', a: 'Kategorie-Alt', type: 'Entdecker', dtype: 'explorer', l: '20',
	  reg: ['Rohan'], zon: ['Ackerland', 'Rohan - Ost-Emnet'],
	  gpl: [['Rohan', 'Ackerland'], ['Rohan', 'Rohan - Ost-Emnet']],
	  rw: [['t', 'Titel', 1]] },
	{ i: 'D3', n: 'Ohne Gebiet', a: 'Kategorie-Alt', type: 'Klasse', dtype: 'class', l: '30',
	  reg: [], zon: [], gpl: [], rw: [] },
];
deedWindow.MQL_KARTEN_TATENFILTER.mount({}, deedRows, () => {});
const deedGroups = Object.fromEntries(deedWindow.captured.config.groups.map(group => [group.id, group]));
assert.deepEqual(Array.from(deedWindow.captured.config.groups, g => g.id),
	['status', 'geography', 'kind', 'reward']);
assert.deepEqual(Array.from(deedGroups.kind.options, o => o.value),
	['Bezwinger', 'Entdecker', 'Klasse'], 'Taten-Typ comes from type, not category a');
assert.deepEqual(Array.from(deedGroups.geography.options, o => o.path.region),
	['Eriador', 'Rohan']);
const rau = deedGroups.geography.options.find(o => o.path.region === 'Rohan');
assert.deepEqual(Array.from(rau.children, o => o.path.area), ['Ackerland', 'Rohan - Ost-Emnet']);
const deedAdapter = deedWindow.captured.adapter;
const deedState = filters => ({ q: '', filters: Object.assign({ status: 'all', geography: [],
	kind: [], reward: [] }, filters) });
for (const path of [{ region: 'Rohan', area: 'Rohan - Ost-Emnet' }, { region: 'Rohan', area: 'Ackerland' }]) {
	assert.equal(deedAdapter.matches(deedRows[1], deedState({ geography: [path] })), true,
		'a multi-zone deed matches every affected area');
}
assert.equal(deedAdapter.matches(deedRows[0], deedState({ geography: [{ region: 'Eriador', area: 'Das Auenland' }] })), true);
assert.equal(deedAdapter.matches(deedRows[2], deedState({ geography: [{ region: 'Rohan' }] })), false);
assert.equal(deedAdapter.matches(deedRows[2], deedState({ kind: ['Klasse'] })), true);
const facets = deedAdapter.facets(deedRows, deedState({ kind: ['Bezwinger'] }));
const fCount = (list, value) => list.find(f => JSON.stringify(f.value) === JSON.stringify(value)).count;
assert.equal(fCount(facets.kind, 'Bezwinger'), 1);
assert.equal(fCount(facets.kind, 'Entdecker'), 1);
const geoFacets = deedAdapter.facets(deedRows, deedState({})).geography;
assert.equal(fCount(geoFacets, { region: 'Rohan' }), 2, 'region facet counts each matching deed once');
assert.equal(fCount(geoFacets, { region: 'Rohan', area: 'Ackerland' }), 2);
assert.equal(fCount(geoFacets, { region: 'Rohan', area: 'Rohan - Ost-Emnet' }), 1);
assert.equal(fCount(geoFacets, { region: 'Eriador' }), 1);

// --- Quest finder: new topic/event fields, class/origin remain -----------
const questWindow = {
	MQL_REPLACED: {}, addEventListener() {},
	MQL_SPEICHER: { aktiv: () => null },
	MQL_FILTERADAPTER: { codec: (fields, defaults) => ({ fields, defaults, ownedParams: fields.map(f => f.param) }),
		client: options => options },
	MQL_FILTER_UI: { mount: (root, options) => { questWindow.captured = options; return { setCharacterContext() {} }; } }
};
let questContext = { window: questWindow, document: { documentElement: { lang: 'de' }, createElement: fakeElement },
	location: { origin: 'https://example.test', pathname: '/de/finden/' }, URL, Set, Array, String, Number, Object, Math, JSON };
vm.runInNewContext(fs.readFileSync('web/sortierung.js', 'utf8'), questContext);
questContext.MQL_SORT = questWindow.MQL_SORT;
load('web/karten-aufgabenfilter.js', questContext);
const questRows = [
	{ i: 'Q1', n: 'Klassenaufgabe', th: 'class', topic: 'class', cls: ['Hunter'],
	  tp: [['theme:class', 'Klassenaufgaben'], ['category:37', 'Jäger']],
	  f: ['Eriador', 'Breeland'], r: 'Eriador', z: 'Breeland', l: '10' },
	{ i: 'Q2', n: 'Julfest', th: 'other', topic: 'event', event: 'yule',
	  f: ['Eriador', 'Breeland'], r: 'Eriador', z: 'Breeland', l: '10' },
	{ i: 'Q3', n: 'Herkunft', th: 'origin', topic: 'origin', origin: 'Hobbit',
	  tp: [['theme:origin', 'Herkunftsaufgaben'], ['category:210', 'Hobbit']],
	  f: ['Eriador', 'Breeland'], r: 'Eriador', z: 'Breeland', l: '10' },
];
questWindow.MQL_KARTEN_AUFGABENFILTER.mount({}, questRows, () => {});
const questGroups = Object.fromEntries(questWindow.captured.config.groups.map(group => [group.id, group]));
assert.ok(questGroups.topic.options.some(o => o.value === 'festivals'),
	'event quests make the Feste und Ereignisse topic available');
const questAdapter = questWindow.captured.adapter;
const questState = filters => ({ q: '', filters: Object.assign({ status: 'all', level: { min: null, max: null },
	geography: [], topic: [], class: [], origin: [], flag: [] }, filters) });
assert.equal(questAdapter.matches(questRows[1], questState({ topic: ['festivals'] })), true,
	'catalogue topic=event is found under the existing festivals URL value');
assert.equal(questAdapter.matches(questRows[1], questState({ topic: ['event'] })), true);
assert.equal(questAdapter.matches(questRows[0], questState({ topic: ['festivals'] })), false);
assert.deepEqual(Array.from(questGroups.class.options, o => o.value), ['category:37']);
assert.deepEqual(Array.from(questGroups.origin.options, o => o.value), ['category:210']);
assert.equal(questAdapter.matches(questRows[0], questState({ class: ['category:37'] })), true,
	'class filter keeps working through the theme path');
assert.equal(questAdapter.matches(questRows[2], questState({ origin: ['category:210'] })), true,
	'origin filter keeps working through the theme path');
const qFacets = questAdapter.facets(questRows, questState({ topic: ['festivals'] }));
assert.equal(qFacets.topic.find(f => f.value === 'festivals').count, 1);
const qGeo = qFacets.geography.find(f => JSON.stringify(f.value) === JSON.stringify({ region: 'Eriador', area: 'Breeland' }));
assert.equal(qGeo.count, 1);

// --- Shared deed index list (PHP filter-d rows) --------------------------
const indexWindow = {
	MQL_SPEICHER: { aktiv: () => null },
	MQL_FILTERADAPTER: { codec: (fields, defaults) => ({ fields, defaults, ownedParams: fields.map(f => f.param) }),
		client: options => options },
	MQL_FILTER_UI: { mount: (root, options) => { indexWindow.captured = options; return { setCharacterContext() {} }; } }
};
let indexContext = { window: indexWindow, document: { documentElement: { lang: 'de' }, createElement: fakeElement },
	location: { origin: 'https://example.test', pathname: '/de/tat/' }, URL, Set, Array, String, Number, Object, Math, JSON };
vm.runInNewContext(fs.readFileSync('web/sortierung.js', 'utf8'), indexContext);
indexContext.MQL_SORT = indexWindow.MQL_SORT;
load('web/aufgaben-filter.js', indexContext);
const indexRows = [
	{ id: 'I1', name: 'Multi', type: 'Bezwinger', type_key: 'slayer', flags: [], rewards: ['v'], points: 5,
	  region: 'Rohan', area: 'Ackerland', level: 10,
	  places: [{ region: 'Rohan', area: 'Ackerland' }, { region: 'Rohan', area: 'Rohan - Ost-Emnet' }] },
	{ id: 'I2', name: 'Klasse', type: 'Klasse', type_key: 'class', flags: [], rewards: [], points: 0,
	  region: '', area: '', level: 20, places: [] },
];
const setup = indexWindow.MQL_TASK_FILTER_SETUP(indexRows, 'd');
indexWindow.MQL_FILTER_UI.mount({}, setup);
const indexGroups = Object.fromEntries(indexWindow.captured.config.groups.map(group => [group.id, group]));
assert.equal(indexGroups.type.label, 'Taten-Typ');
assert.equal(indexGroups.geography.label, 'Gebiet');
assert.equal(indexWindow.captured.adapter.matches(indexRows[0],
	{ q: '', filters: { status: 'all', level: { min: null, max: null }, type: [], reward: [],
		geography: [{ region: 'Rohan', area: 'Rohan - Ost-Emnet' }] } }), true,
	'shared deed list matches each explicit place of a multi-zone deed');
assert.equal(indexWindow.captured.adapter.matches(indexRows[1],
	{ q: '', filters: { status: 'all', level: { min: null, max: null }, type: [], reward: [],
		geography: [{ region: 'Rohan' }] } }), false);

console.log('Strukturfilter: Gebiet, Taten-Typ, Mehrzonen und Facettenzahlen ok');
