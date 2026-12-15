'use strict';
/* Schema-2 geography in the finder and shared list filters: full
 * region → zone → area paths, colon-bearing zone names, multi-zone rows,
 * hidden nodes filtered and persisted old keys resolved through area_aliases. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const codec = require('../web/filteradapter.js').codec;

const plain = value => JSON.parse(JSON.stringify(value));

function fakeElement(tag) {
	return { tagName: tag, children: [], className: '', textContent: '',
		append(...children) { this.children.push(...children); },
		appendChild(child) { this.children.push(child); },
		addEventListener() {}, replaceChildren(...children) { this.children = children; } };
}

function baseContext(window, pathname) {
	return { window, document: { documentElement: { lang: 'de' }, createElement: fakeElement },
		location: { origin: 'https://example.test', pathname }, URL, URLSearchParams,
		Set, Array, String, Number, Object, Math, JSON };
}

// --- Shared geography helper over the generated browser tree -------------
const treeSource = fs.readFileSync('web/areatree-de.js', 'utf8');
const treeWindow = {};
const treeContext = { window: treeWindow };
vm.runInNewContext(treeSource, treeContext);
vm.runInNewContext(fs.readFileSync('web/geografie.js', 'utf8'), treeContext);
const GEO = treeWindow.MQL_GEO;
const tree = treeWindow.MQL_AREATREE;
assert.equal(tree.counts.regions, 8);
assert.equal(tree.counts.zones, 77);
assert.equal(tree.counts.areas, 626);
assert.equal(Object.keys(tree.aliases).length, 21);
assert.equal(tree.nodes['zone:Festival Grounds'], undefined);
assert.deepEqual(plain(tree.excluded_zones.map(zone => zone.key)), ['zone:Festival Grounds']);
assert.ok(tree.excluded_zones[0].maps.includes(268454775));
assert.equal(GEO.node('area:Bree-land:Test'), null, 'hidden client node is not exposed');
for (const oldKey of Object.keys(tree.aliases)) {
	const expected = GEO.pathForKey(tree.aliases[oldKey]);
	assert.deepEqual(plain(GEO.normalizePath({ region: oldKey })), plain(expected),
		'old alias key resolves to its canonical path: ' + oldKey);
	// A stale old prefix before the old area key is replaced by the alias chain.
	const embedded = GEO.normalizePath({ region: 'Attrappe', area: 'Attrappe', teil: oldKey });
	assert.deepEqual(plain(embedded), plain(expected), 'embedded alias key: ' + oldKey);
}
const colonZoneKey = 'zone:Tales of Yore: Azanulbizar';
const colonZone = tree.nodes[colonZoneKey];
assert.equal(colonZone.label, 'Alte Geschichten: Azanulbizar');
assert.deepEqual(plain(GEO.normalizePath({
	region: 'Alte Geschichten', area: colonZone.label, teil: 'Azanulbizar, 2799 D.Z.'
})), { region: 'Alte Geschichten', area: 'Alte Geschichten: Azanulbizar', teil: 'Azanulbizar, 2799 D.Z.' });
const edorasPaths = Object.keys(tree.nodes).filter(k => tree.nodes[k].label === 'Edoras' && tree.nodes[k].level === 2);
assert.ok(edorasPaths.length >= 2, 'Edoras exists under both client zones');
for (const key of edorasPaths) {
	const path = GEO.pathForKey(key);
	assert.deepEqual(plain(GEO.normalizePath(path)), plain(path));
	assert.deepEqual(plain(GEO.normalizePath({
		region: path.region, zone: path.area, area: path.teil
	})), plain(path), 'new-shaped {region, zone, area} is accepted');
}
const aliasTarget = tree.aliases["area:King's Gondor:Lamedon"];
const aliasPath = GEO.pathForKey(aliasTarget);
assert.match(GEO.normalizePathString("area:King's Gondor:Lamedon"),
	new RegExp(aliasPath.region.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')));

// --- Quest finder: region → zone → area, colon zone, multi-zone ----------
const qWindow = {
	MQL_AREATREE: tree, MQL_GEO: GEO, MQL_REPLACED: {}, addEventListener() {},
	MQL_SPEICHER: { aktiv: () => null },
	MQL_FILTERADAPTER: { codec, client: options => options },
	MQL_FILTER_UI: { mount: (root, options) => { qWindow.captured = options; return { setCharacterContext() {} }; } }
};
const qContext = baseContext(qWindow, '/de/finden/');
vm.runInNewContext(fs.readFileSync('web/sortierung.js', 'utf8'), qContext);
qContext.MQL_SORT = qWindow.MQL_SORT;
vm.runInNewContext(fs.readFileSync('web/karten-aufgabenfilter.js', 'utf8'), qContext);
const westKey = 'area:Rohan - Westemnet:Edoras';
const westLabel = tree.nodes[westKey] && tree.nodes[westKey].label;
assert.ok(westLabel, 'Rohan - Westemnet has an Edoras node');
const eastLabel = tree.nodes['area:Eastfold:Edoras'].label;
const questRows = [
	{ i: 'Q1', n: 'Ostfold', geo: [['Rohan', 'Ostfold', eastLabel]], r: 'Rohan', l: '10' },
	{ i: 'Q2', n: 'Mehrzonig', geo: [['Rohan', 'Ostfold', eastLabel],
		['Rohan', tree.nodes[tree.nodes[westKey].parent].label, westLabel]], r: 'Rohan', l: '10' },
	{ i: 'Q3', n: 'Azanulbizar', geo: [['Alte Geschichten', colonZone.label, 'Azanulbizar, 2799 D.Z.']], l: '10' },
	{ i: 'Q4', n: 'Lamedon', geo: [[aliasPath.region, aliasPath.area, aliasPath.teil]], l: '10' },
];
qWindow.MQL_KARTEN_AUFGABENFILTER.mount({}, questRows, () => {});
const qGroups = Object.fromEntries(qWindow.captured.config.groups.map(g => [g.id, g]));
const rohan = qGroups.geography.options.find(o => o.path.region === 'Rohan');
const ostfold = rohan.children.find(o => o.path.area === 'Ostfold');
assert.ok(ostfold.children.some(o => o.path.teil === eastLabel),
	'third facet level carries the client area');
const tales = qGroups.geography.options.find(o => o.path.region === 'Alte Geschichten');
assert.ok(tales.children.some(o => o.label === colonZone.label),
	'a colon-bearing zone stays one label');
assert.equal(tales.children.length, 1, 'the colon zone is not split into a false nested branch');
const qAdapter = qWindow.captured.adapter;
const qState = filters => ({ q: '', filters: Object.assign({ status: 'all', level: { min: null, max: null },
	geography: [], topic: [], class: [], origin: [], flag: [] }, filters) });
const pathOst = { region: 'Rohan', area: 'Ostfold', teil: eastLabel };
const pathWest = { region: 'Rohan', area: tree.nodes[tree.nodes[westKey].parent].label, teil: westLabel };
assert.equal(qAdapter.matches(questRows[1], qState({ geography: [pathOst] })), true);
assert.equal(qAdapter.matches(questRows[1], qState({ geography: [pathWest] })), true,
	'a multi-zone area matches every affected zone');
assert.equal(qAdapter.matches(questRows[0], qState({ geography: [pathWest] })), false);
assert.equal(qAdapter.matches(questRows[2], qState({
	geography: [{ region: 'Alte Geschichten', area: colonZone.label, teil: 'Azanulbizar, 2799 D.Z.' }]
})), true, 'colon zone matches its exact label');
const facets = qAdapter.facets(questRows, qState({})).geography;
const facet = path => facets.find(f => JSON.stringify(f.value) === JSON.stringify(path));
assert.equal(facet(pathOst).count, 2);
assert.equal(facet(pathWest).count, 1);

// Old persisted area key in a finder address resolves and still filters.
const oldUrl = new URL('https://example.test/de/finden/?gebiet[]=' +
	encodeURIComponent(JSON.stringify({ region: aliasTarget })));
const decoded = qWindow.captured.config.urlCodec.decode(oldUrl);
assert.deepEqual(plain(decoded.state.filters.geography), [plain(aliasPath)]);
assert.equal(qAdapter.matches(questRows[3], qState({ geography: decoded.state.filters.geography })), true);

// --- Deed finder: explicit area paths and old links ----------------------
const dWindow = {
	MQL_AREATREE: tree, MQL_GEO: GEO, MQL_REPLACED: {}, addEventListener() {},
	MQL_SPEICHER: { aktiv: () => null },
	MQL_TEXTE: { de: { tatenfinder_suche: 'Taten suchen', tatenfinder_platzhalter: 'Tat oder Gebiet',
		tatenfinder_anzahl: '%s Taten', tatenfinder_gebiet: 'Gebiet', tatenfinder_art: 'Taten-Typ',
		tatenfinder_belohnung: 'Belohnung', tatenfinder_name: 'Name',
		tatenfinder_keine: 'Keine passenden Taten gefunden.', tatenfinder_tugend: 'Tugend',
		tatenfinder_titel: 'Titel', tatenfinder_punkte: 'LOTRO-Punkte' } },
	MQL_STATUS_UI: { words: () => ({ progress: 'Fortschritt', all: 'Alle', open: 'Nicht begonnen',
		running: 'Begonnen', done: 'Erledigt' }) },
	MQL_FILTERADAPTER: { codec, client: options => options },
	MQL_FILTER_UI: { mount: (root, options) => { dWindow.captured = options; return { setCharacterContext() {} }; } }
};
const dContext = baseContext(dWindow, '/de/finden/taten/');
vm.runInNewContext(fs.readFileSync('web/sortierung.js', 'utf8'), dContext);
dContext.MQL_SORT = dWindow.MQL_SORT;
vm.runInNewContext(fs.readFileSync('web/karten-tatenfilter.js', 'utf8'), dContext);
const deedRows = [
	{ i: 'D1', n: 'Mehrzonig', geo: [['Rohan', 'Ostfold', eastLabel],
		['Rohan', tree.nodes[tree.nodes[westKey].parent].label, westLabel]], rw: [], l: '20' },
	{ i: 'D2', n: 'Lamedon', geo: [[aliasPath.region, aliasPath.area, aliasPath.teil]], rw: [], l: '20' },
	{ i: 'D3', n: 'Ohne', geo: [], rw: [], l: '20' },
];
dWindow.MQL_KARTEN_TATENFILTER.mount({}, deedRows, () => {});
const dGroups = Object.fromEntries(dWindow.captured.config.groups.map(g => [g.id, g]));
const dRohan = dGroups.geography.options.find(o => o.path.region === 'Rohan');
const dOstfold = dRohan.children.find(o => o.path.area === 'Ostfold');
assert.ok(dOstfold.children.some(o => o.path.teil === eastLabel));
const dAdapter = dWindow.captured.adapter;
const dState = filters => ({ q: '', filters: Object.assign({ status: 'all', geography: [], kind: [], reward: [] }, filters) });
assert.equal(dAdapter.matches(deedRows[0], dState({ geography: [pathOst] })), true);
assert.equal(dAdapter.matches(deedRows[0], dState({ geography: [pathWest] })), true);
assert.equal(dAdapter.matches(deedRows[1], dState({ geography: [{ region: aliasPath.region, area: aliasPath.area, teil: aliasPath.teil }] })), true);
assert.equal(dAdapter.matches(deedRows[2], dState({ geography: [{ region: 'Rohan' }] })), false);
const oldDeedUrl = new URL('https://example.test/de/finden/taten/?gebiet[]=' +
	encodeURIComponent(JSON.stringify({ region: aliasTarget })));
const deedDecoded = dWindow.captured.config.urlCodec.decode(oldDeedUrl);
assert.deepEqual(plain(deedDecoded.state.filters.geography), [plain(aliasPath)]);

// --- Shared task list (PHP rows): rich zone/area places ------------------
const iWindow = {
	MQL_AREATREE: tree, MQL_GEO: GEO, MQL_SPEICHER: { aktiv: () => null },
	MQL_FILTERADAPTER: { codec, client: options => options },
	MQL_FILTER_UI: { mount: (root, options) => { iWindow.captured = options; return { setCharacterContext() {} }; } }
};
const iContext = baseContext(iWindow, '/de/tat/');
vm.runInNewContext(fs.readFileSync('web/sortierung.js', 'utf8'), iContext);
iContext.MQL_SORT = iWindow.MQL_SORT;
vm.runInNewContext(fs.readFileSync('web/aufgaben-filter.js', 'utf8'), iContext);
const indexRows = [
	{ id: 'I1', name: 'Mehrzonig', type: 'Entdecker', type_key: 'explorer', flags: [], rewards: [], points: 0,
		region: 'Rohan', area: 'Ostfold › ' + eastLabel, level: 10,
		places: [{ region: 'Rohan', zone: 'Ostfold', area: eastLabel,
			region_key: 'region:Rohan', zone_key: 'zone:Eastfold', area_key: 'area:Eastfold:Edoras' }] },
	{ id: 'I2', name: 'Alt', type: 'Entdecker', type_key: 'explorer', flags: [], rewards: [], points: 0,
		region: 'Rohan', area: 'Ackerland', level: 10,
		places: [{ region: 'Rohan', area: 'Ackerland' }] },
];
const setup = iWindow.MQL_TASK_FILTER_SETUP(indexRows, 'd');
iWindow.MQL_FILTER_UI.mount({}, setup);
const iGroups = Object.fromEntries(iWindow.captured.config.groups.map(g => [g.id, g]));
const iRohan = iGroups.geography.options.find(o => o.path.region === 'Rohan');
const iOstfold = iRohan.children.find(o => o.path.area === 'Ostfold');
assert.ok(iOstfold.children.some(o => o.path.teil === eastLabel), 'shared list reaches the area level');
assert.equal(iWindow.captured.adapter.matches(indexRows[0], { q: '', filters: { status: 'all',
	level: { min: null, max: null }, type: [], reward: [],
	geography: [{ region: 'Rohan', area: 'Ostfold', teil: eastLabel }] } }), true);
assert.equal(iWindow.captured.adapter.matches(indexRows[0], { q: '', filters: { status: 'all',
	level: { min: null, max: null }, type: [], reward: [],
	geography: [{ region: 'Rohan', area: 'Ostfold' }] } }), true);
assert.equal(iWindow.captured.adapter.matches(indexRows[1], { q: '', filters: { status: 'all',
	level: { min: null, max: null }, type: [], reward: [],
	geography: [{ region: 'Rohan', area: 'Ackerland' }] } }), true, 'legacy rows stay filterable');
// All 21 persisted alias keys resolve in every URL/state surface: the map
// path helper, the quest finder, the deed finder and the shared deed list.
const aliasUrl = pathValue => new URL('https://example.test/de/?gebiet[]=' +
	encodeURIComponent(JSON.stringify(pathValue)));
for (const [oldKey, targetKey] of Object.entries(tree.aliases)) {
	const expected = plain(GEO.pathForKey(targetKey));
	assert.equal(GEO.normalizePathString(oldKey),
		[expected.region, expected.area, expected.teil].filter(Boolean).join('|'),
		'pipe path alias: ' + oldKey);
	assert.equal(GEO.normalizePathString('Bogus|Bogus|' + oldKey),
		[expected.region, expected.area, expected.teil].filter(Boolean).join('|'),
		'embedded pipe path alias: ' + oldKey);
	assert.deepEqual(plain(qWindow.captured.config.urlCodec.decode(aliasUrl({ region: oldKey }))
		.state.filters.geography), [expected], 'quest finder alias URL: ' + oldKey);
	assert.deepEqual(plain(dWindow.captured.config.urlCodec.decode(aliasUrl({ region: oldKey }))
		.state.filters.geography), [expected], 'deed finder alias URL: ' + oldKey);
	assert.deepEqual(plain(iWindow.captured.config.urlCodec.decode(aliasUrl({ region: oldKey }))
		.state.filters.geography), [expected], 'shared deed list alias URL: ' + oldKey);
}
// The canonical state encodes back to the same labels, never to the old key.
const canonicalUrl = qWindow.captured.config.urlCodec.encode(qState({
	geography: [{ region: aliasPath.region, area: aliasPath.area, teil: aliasPath.teil }]
}), new URL('https://example.test/de/finden/'));
assert.ok(!decodeURIComponent(canonicalUrl.href).includes('Wildermore'));
assert.match(decodeURIComponent(canonicalUrl.href), /King's Gondor|Lamedon/);
console.log('Geografie: Schema 2, Aliasse, Doppelpunkt-Zone, Mehrfachzonen und Area-Facetten ok');
