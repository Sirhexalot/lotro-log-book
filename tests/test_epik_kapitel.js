'use strict';
/* Chapter grouping for the epic story: one story step per chapter, not per
 * catalogue row. The test uses synthetic rows so it stays independent of the
 * generated epic data. */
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
const done = new Set();

/* --- Side content and chapter keys ------------------------------------- */
assert.equal(K.istNebeninhalt(quest('C1', 'Chronik: Der Gefangene')), true);
assert.equal(K.istNebeninhalt(quest('I1', 'Instanz: Die Falle')), true);
assert.equal(K.istNebeninhalt(quest('I2', 'Solo-Instanz "Der Rotpass"')), true);
assert.equal(K.istNebeninhalt(quest('I3', '4. Zwischenspiel: Willensstärke')), true);
assert.equal(K.istNebeninhalt(quest('S1', 'Arbeit für die Waldläufer')), true);
assert.equal(K.istNebeninhalt(quest('P1', 'Prolog: Ein Krieg', { pr: 1 })), false);
assert.equal(K.istNebeninhalt(quest('A1', 'Buch 1, Kapitel 1: Anfang')), false);
assert.equal(K.istNebeninhalt(quest('V1', 'Buch 1, Vorwort: Einstieg')), false);
assert.equal(K.istNebeninhalt(quest('E1', 'Band I, Epilog: Ende')), false);

assert.equal(K.schluessel(quest('A1', 'Buch 1, Kapitel 1: Anfang')).k, 'K1');
assert.equal(K.schluessel(quest('A2', 'Kapitel 4.1: Tiefe')).k, 'K4.1');
assert.equal(K.schluessel(quest('V1', 'Buch 1, Vorwort: Einstieg')).k, 'V');
assert.equal(K.schluessel(quest('E1', 'Band I, Epilog: Ende')).k, 'E');
assert.equal(K.schluessel(quest('C1', 'Chronik: Der Gefangene')), null);

/* --- One chapter, several variants -------------------------------------- */
const chapterRows = [
	quest('A1', 'Buch 1, Kapitel 1: Anfang'),
	quest('A1S', 'Buch 1, Kapitel 1: Anfang (Solo)', { e: ['A1'] }),
	quest('A2G', 'Buch 1, Kapitel 2: Weiter (Gruppe)'),
	quest('A2S', 'Buch 1, Kapitel 2: Weiter (Solo)'),
	quest('A2S2', 'Buch 1, Kapitel 2: Weiter (Solo)'),
	quest('A3', 'Buch 1, Kapitel 3: Offen'),
	quest('C1', 'Chronik: Der Gefangene'),
	quest('I1', 'Instanz: Die Falle'),
	quest('S1', 'Arbeit für die Waldläufer')
];
done.add('A1');
done.add('A2S');
done.add('C1');
done.add('S1');

const counted = K.zaehle(chapterRows, function (q) { return done.has(q.i); });
assert.equal(counted.erledigt, 2, 'Kapitel 1 und 2 erledigt');
assert.equal(counted.gesamt, 3, 'Kapitel 3 offen');

const groups = K.gruppiere(chapterRows);
assert.equal(groups.length, 3, 'nur Kapitel, kein Nebeninhalt');
assert.equal(groups[0].rows.length, 2, 'Kapitel 1 fasst die Alternative zusammen');
assert.equal(groups[1].rows.length, 3, 'Kapitel 2 fasst Name und Nummer zusammen');
assert.equal(groups[2].rows[0].i, 'A3');

/* --- Foreword linked to chapter 1 --------------------------------------- */
const foreword = [
	quest('F1', 'Buch 4, Vorwort: Ärger', { e: ['K1'] }),
	quest('K1', 'Buch 4, Kapitel 1: Aufbruch'),
	quest('K2', 'Buch 4, Kapitel 2: Weiter')
];
const forewordDone = new Set(['K1']);
const forewordCount = K.zaehle(foreword, function (q) { return forewordDone.has(q.i); });
assert.equal(forewordCount.erledigt, 1, 'Vorwort ist kein eigenes offenes Kapitel');
assert.equal(forewordCount.gesamt, 2);

/* --- Epilogue variants -------------------------------------------------- */
const epilogue = [
	quest('E1', 'Band II, Epilog: Alfirimbes'),
	quest('E2', 'Band II, Epilog: Achardors Schicksal'),
	quest('E3', 'Band II, Epilog: Zigilburks Rückkehr')
];
const epilogueCount = K.zaehle(epilogue, function (q) { return q.i === 'E3'; });
assert.equal(epilogueCount.erledigt, 1, 'eine Epilog-Variante erledigt den Epilog');
assert.equal(epilogueCount.gesamt, 1);

/* --- The next chapter --------------------------------------------------- */
const daten = {
	gruppen: [
		{ name: 'Band I', buecher: [{ name: 'Buch 1', ids: ['A1', 'A2G', 'A2S', 'A2S2', 'A3', 'C1'] }] },
		{ name: 'Vor dem Schatten', start: 1, buecher: [{ name: 'Buch 1', ids: ['S1'] }] }
	],
	quests: {
		A1: quest('A1', 'Buch 1, Kapitel 1: Anfang'),
		A2G: quest('A2G', 'Buch 1, Kapitel 2: Weiter (Gruppe)'),
		A2S: quest('A2S', 'Buch 1, Kapitel 2: Weiter (Solo)'),
		A2S2: quest('A2S2', 'Buch 1, Kapitel 2: Weiter (Solo)'),
		A3: quest('A3', 'Buch 1, Kapitel 3: Offen'),
		C1: quest('C1', 'Chronik: Der Gefangene'),
		S1: quest('S1', 'Buch 1, Kapitel 1: Start')
	}
};
const next = K.naechste(daten, function (q) { return done.has(q.i); });
assert.ok(next, 'es gibt ein nächstes Kapitel');
assert.equal(next.gruppe.name, 'Band I');
assert.equal(next.rows[0].i, 'A3', 'Nebeninhalt und Startstrang werden übersprungen');

assert.equal(K.waehleZeile(next.rows).i, 'A3');
assert.equal(K.waehleZeile([quest('G', 'Kapitel 1 (Gruppe)'), quest('S', 'Kapitel 1 (Solo)')]).i, 'S');
assert.equal(K.kapitelName(quest('X', 'Buch 2, Kapitel 5 (Solo): Die Wetterspitze')),
	'Buch 2, Kapitel 5: Die Wetterspitze');
assert.equal(K.kapitelName(quest('Y', 'Kapitel 3: Lumul-nar (Solo)')), 'Kapitel 3: Lumul-nar');

/* With the main story complete, the separate start epic is still skipped. */
const mainDone = new Set(['A1', 'A2S', 'A3']);
assert.equal(K.naechste(daten, function (q) { return mainDone.has(q.i); }), null,
	'Vor dem Schatten ohne Fortschritt wird nicht vorgeschlagen');

/* Its own progress makes it eligible. */
const startDone = new Set(['A1', 'A2S', 'A3', 'S1']);
const startNext = K.naechste(daten, function (q) { return startDone.has(q.i); });
assert.equal(startNext, null, 'kein offenes Kapitel mehr');

console.log('PASS: epik-kapitel.js unit tests (chapters, alternatives, side content, start epic)');
