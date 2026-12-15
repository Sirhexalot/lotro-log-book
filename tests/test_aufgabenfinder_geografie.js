'use strict';
/* Quest finder geography reads explicit placement paths: task zones, region-only
 * event quests and the explicit empty path of tasks without a zone. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function fakeElement(tag) {
	return { tagName: tag, children: [], className: '', textContent: '',
		append(...children) { this.children.push(...children); },
		appendChild(child) { this.children.push(child); },
		addEventListener() {}, replaceChildren(...children) { this.children = children; } };
}
let captured;
const window = {
	MQL_REPLACED: {}, addEventListener() {},
	MQL_SPEICHER: { aktiv: () => null },
	MQL_FILTERADAPTER: { codec: (fields, defaults) => ({ fields, defaults, ownedParams: fields.map(f => f.param) }),
		client: options => options },
	MQL_FILTER_UI: { mount: (root, options) => { captured = options; return { setCharacterContext() {} }; } }
};
const context = { window, document: { documentElement: { lang: 'de' }, createElement: fakeElement },
	location: { origin: 'https://example.test', pathname: '/de/finden/' }, URL, Set, Array, String, Number, Object, Math, JSON };
vm.runInNewContext(fs.readFileSync('web/sortierung.js', 'utf8'), context);
context.MQL_SORT = window.MQL_SORT;
vm.runInNewContext(fs.readFileSync('web/karten-aufgabenfilter.js', 'utf8'), context);
const rows = [
	{ i: 'TASK01', n: 'Eglain-Auftrag', a: 'Auftrag', topic: 'task', r: 'Eriador', z: 'Breeland',
	  pl: [['Eriador', 'Einsame Lande']], pk: [[268437557, 268437603]], l: 20 },
	{ i: 'TASK02', n: 'Thorins Halle-Auftrag', topic: 'task', r: 'Eriador', z: 'Ered Luin',
	  pl: [], pk: [], gpl: [], l: 37 },
	{ i: 'EVENT1', n: 'Julfest', topic: 'event', event: 'yule', th: 'other',
	  f: ['Eriador', 'Festplatz'], r: 'Eriador', z: 'Festplatz', l: 1,
	  pl: [['Eriador']], pk: [[268437557]] }
];
window.MQL_KARTEN_AUFGABENFILTER.mount({}, rows, () => {});
const groups = Object.fromEntries(captured.config.groups.map(group => [group.id, group]));
const geo = groups.geography.options.find(o => o.path.region === 'Eriador');
assert.ok(geo, 'Eriador region option exists');
const areaNames = Array.from(geo.children || [], o => o.path.area);
assert.ok(areaNames.includes('Einsame Lande'), 'task zone landscape exists');
assert.equal(areaNames.includes('Festplatz'), false, 'Festplatz is no geography area');
const state = filters => ({ q: '', filters: Object.assign({ status: 'all', level: { min: null, max: null },
	geography: [], topic: [], class: [], origin: [], flag: [] }, filters) });
const adapter = captured.adapter;
assert.equal(adapter.matches(rows[0], state({ geography: [{ region: 'Eriador', area: 'Einsame Lande' }] })), true,
	'catalogue task zone is matched');
assert.equal(adapter.matches(rows[0], state({ geography: [{ region: 'Eriador', area: 'Breeland' }] })), false,
	'old map path does not decide the task place');
assert.equal(adapter.matches(rows[1], state({ geography: [{ region: 'Eriador' }] })), false,
	'task without a zone stays unassigned');
assert.equal(adapter.matches(rows[2], state({ geography: [{ region: 'Eriador' }] })), true,
	'event quest stays findable in its region');
assert.equal(adapter.matches(rows[2], state({ geography: [{ region: 'Eriador', area: 'Festplatz' }] })), false);
assert.equal(adapter.matches(rows[1], state({ topic: ['board'] })), true,
	'task board topic includes a task without a zone');
assert.equal(adapter.matches(rows[0], state({ topic: ['board'] })), true);
assert.equal(adapter.matches(rows[2], state({ topic: ['festivals'] })), true);
const facets = adapter.facets(rows, state({}));
const geoCount = path => facets.geography.find(f => JSON.stringify(f.value) === JSON.stringify(path)).count;
assert.equal(geoCount({ region: 'Eriador' }), 2, 'Eriador counts task zone and region-only event, not unassigned task');
assert.equal(geoCount({ region: 'Eriador', area: 'Einsame Lande' }), 1);
console.log('Aufgabenfinder-Geografie: Festplatz, Aufgabenbrett und 239 ohne Zone ok');
