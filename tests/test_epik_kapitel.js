'use strict';
/* Station status, variants, implications and the next chapter from the
 * catalogue model. Synthetic data keeps this independent of generated files. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

const context = { window: {} };
vm.runInNewContext(fs.readFileSync(path.join(__dirname, '..', 'web', 'epik-kapitel.js'), 'utf8'), context);
const K = context.window.MQL_EPIK_KAPITEL;

function quest(id, name, extra) {
	return Object.assign({ i: id, n: name }, extra || {});
}

const stationen = [
	{ id: 's0', kind: 'chapter', counts_progress: true, members: ['A1G', 'A1S'], implies: [] },
	{ id: 's1', kind: 'chapter', counts_progress: true, members: ['A2G', 'A2S'], implies: [0] },
	{ id: 's2', kind: 'chapter', counts_progress: true, members: ['A3'], implies: [0, 1] },
	{ id: 's3', kind: 'chapter', counts_progress: true, members: ['A4'], implies: [0, 1, 2] },
	{ id: 'p1', kind: 'prologue', counts_progress: false, members: ['P1'], implies: [] },
	{ id: 'start1', kind: 'chapter', counts_progress: true, members: ['S1'], implies: [] }
];
const quests = {
	A1G: quest('A1G', 'Buch 1, Kapitel 1: Anfang (Gruppe)'),
	A1S: quest('A1S', 'Buch 1, Kapitel 1: Anfang (Solo)'),
	A2G: quest('A2G', 'Buch 1, Kapitel 2: Weiter (Gruppe)'),
	A2S: quest('A2S', 'Buch 1, Kapitel 2: Weiter (Solo)'),
	A3: quest('A3', 'Buch 1, Kapitel 3: Offen'),
	A4: quest('A4', 'Buch 1, Kapitel 4: Später'),
	P1: quest('P1', 'Prolog: Einstieg'),
	I1: quest('I1', 'Instanz: Die Falle'),
	SIDE1: quest('SIDE1', 'Chronik: Der Gefangene'),
	S1: quest('S1', 'Buch 1, Kapitel 1: Start')
};
const daten = {
	gruppen: [
		{ name: 'Band I', buecher: [
			{ name: 'Prolog', kind: 'prologue', stationen: [4], seiten: [] },
			{ name: 'Buch 1', kind: 'book', stationen: [0, 1, 2, 3], seiten: ['SIDE1'] }
		] },
		{ name: 'Vor dem Schatten', start: 1, buecher: [
			{ name: 'Buch 1', kind: 'book', stationen: [5], seiten: [] }
		] }
	],
	stationen: stationen,
	quests: quests
};

/* --- Direct completion, variants and side content ---------------------- */
const done = new Set(['A1S', 'A2S', 'SIDE1']);
let z = K.zustand(daten, q => done.has(q.i));
assert.equal(z[0].erledigt, true, 'a completed variant fulfils its station');
assert.equal(z[0].impliziert, false);
assert.equal(z[1].erledigt, true, 'the second variant fulfils station 2');
assert.equal(z[1].impliziert, false, 'direct station is not marked implied');
assert.equal(z[2].erledigt, false, 'later station stays open');
assert.equal(z[3].erledigt, false, 'later station stays open');
assert.equal(z[4].erledigt, false, 'prologue is not completed by chain implication');
assert.equal(z[5].erledigt, false, 'start epic has no implication from the main chain');

/* Side content never creates or completes a station. */
assert.equal(z.filter(s => s.erledigt).length, 2);

/* --- Progress counts only counts_progress stations --------------------- */
const f = K.fortschritt(daten, q => done.has(q.i));
assert.equal(f.gesamt, 5, 'prologue and side entries do not count');
assert.equal(f.erledigt, 2, 'both directly completed stations count');

/* --- Explicit completion of a later station implies its predecessors --- */
const late = new Set(['A4']);
z = K.zustand(daten, q => late.has(q.i));
assert.deepEqual(z.slice(0, 4).map(s => s.erledigt), [true, true, true, true]);
assert.deepEqual(z.slice(0, 4).map(s => s.impliziert), [true, true, true, false]);

/* --- The next chapter --------------------------------------------------- */
const next = K.naechste(daten, q => done.has(q.i));
assert.ok(next, 'there is a next chapter');
assert.equal(next.gruppe.name, 'Band I');
assert.equal(next.buch.name, 'Buch 1');
assert.equal(next.station.id, 's2');
assert.equal(next.rows[0].i, 'A3');

assert.equal(K.waehleZeile(next.rows).i, 'A3');
assert.equal(K.waehleZeile([quest('G', 'Kapitel 1 (Gruppe)'), quest('S', 'Kapitel 1 (Solo)')]).i, 'S');
assert.equal(K.waehleZeile([quest('I', 'Instanz: X'), quest('C', 'Kapitel 1: X')]).i, 'C');
assert.equal(K.kapitelName(quest('X', 'Buch 2, Kapitel 5 (Solo): Die Wetterspitze')),
	'Buch 2, Kapitel 5: Die Wetterspitze');
assert.equal(K.kapitelName(quest('Y', 'Kapitel 3: Lumul-nar (Solo)')), 'Kapitel 3: Lumul-nar');

/* With the main story complete, the separate start epic is skipped. */
const mainDone = new Set(['A1S', 'A2S', 'A3', 'A4']);
assert.equal(K.naechste(daten, q => mainDone.has(q.i)), null,
	'Before the Shadow without progress is not suggested');

/* Its own progress makes it eligible and it becomes the next station. */
const startDone = new Set(['A1S', 'A2S', 'A3', 'A4', 'S1']);
assert.equal(K.naechste(daten, q => startDone.has(q.i)), null, 'no open station remains');

/* A side row alone does not open the start epic. */
const sideOnly = K.naechste(daten, q => q.i === 'SIDE1');
assert.equal(sideOnly.station.id, 's0', 'main story is still suggested first');

console.log('PASS: epik-kapitel.js unit tests (stations, variants, implications, counts, start epic)');
