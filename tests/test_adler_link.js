'use strict';
/* URL helper of the Adler viewer: only region and area, exact
 * encodeURIComponent, general link without query, generous validation.
 *
 *   node tests/test_adler_link.js
 */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

const ROOT = path.join(__dirname, '..');
const VIEWER = 'http://127.0.0.1:8946/prototyp/adler-kompakt-eriador.html';

function laden(config, mitGebieten) {
	const context = {
		window: { MQL_ADLER_KONFIG: config },
		encodeURIComponent, String, RegExp, Object, Array,
	};
	context.window.window = context.window;
	context.window.encodeURIComponent = encodeURIComponent;
	context.encodeURIComponent = encodeURIComponent;
	if (mitGebieten) {
		vm.runInNewContext(fs.readFileSync(path.join(ROOT, 'web/adler-gebiete.js'), 'utf8'),
			{ window: context.window });
	}
	vm.runInNewContext(fs.readFileSync(path.join(ROOT, 'web/adler-link.js'), 'utf8'), context);
	return context.window.MQL_ADLER;
}

const aktiv = laden({
	aktiv: true, basis: 'http://127.0.0.1:8946/',
	viewer: '/prototyp/adler-kompakt-eriador.html',
}, true);

assert.equal(aktiv.allgemein(), VIEWER, 'general link without query');
assert.ok(!aktiv.allgemein().includes('?'));
assert.equal(aktiv.link('region:Eriador', 'area:Bree-land:Bree'),
	VIEWER + '?region=region%3AEriador&area=area%3ABree-land%3ABree');

// Exact encodeURIComponent: apostrophe, ampersand, parentheses, spaces and
// accents are encoded once, never double-encoded.
const region = 'region:King\'s Gondor';
const area = 'area:King\'s Gondor:Brünen & (Süd)';
const url = aktiv.link('  ' + region + '  ', '  ' + area + '  ');
assert.equal(url, VIEWER + '?region=' + encodeURIComponent(region)
	+ '&area=' + encodeURIComponent(area));
assert.ok(!url.includes('%253A'), 'not double encoded');
assert.ok(!url.includes('%2520'), 'not double encoded');
assert.equal(new URL(url).searchParams.get('region'), region.trim());
assert.equal(new URL(url).searchParams.get('area'), area.trim());

// Only region and area ever appear as parameter names.
assert.deepEqual([...new URL(url).searchParams.keys()], ['region', 'area']);
assert.deepEqual([...new URL(aktiv.link('region:Eriador', 'area:Bree-land:Bree')).searchParams.keys()],
	['region', 'area']);

// Generous validation falls back to the general link without query.
for (const paar of [[null, 'area:Bree-land:Bree'], ['region:Eriador', undefined],
	['', 'area:Bree-land:Bree'], ['   ', '   '], [123, 'area:Bree-land:Bree'],
	['region:Eriador\n', 'area:Bree-land:Bree'], ['x'.repeat(501), 'area:Bree-land:Bree']]) {
	assert.equal(aktiv.link(paar[0], paar[1]), VIEWER, JSON.stringify(paar));
	assert.ok(!aktiv.link(paar[0], paar[1]).includes('?'));
}

// Coverage lookups pass only the stored region and area.
assert.equal(aktiv.linkFuerKarte(268437716),
	VIEWER + '?region=region%3AEriador&area=area%3ABree-land%3ABree');
assert.equal(aktiv.linkFuerKarte('268437713'),
	VIEWER + '?region=region%3AEriador&area=area%3AThe%20Trollshaws%3ARivendell%20Valley');
assert.equal(aktiv.linkFuerKarte('268437678'),
	VIEWER + '?region=region%3AEriador&area=area%3AThe%20Shire%3AThe%20Hill');
assert.equal(aktiv.linkFuerKarte('268445611'), null, 'event map excluded');
assert.equal(aktiv.linkFuerKarte('268437557'), null, 'Eriador overview map excluded');
assert.equal(aktiv.linkFuerArea('area:The Trollshaws:Rivendell Valley'),
	VIEWER + '?region=region%3AEriador&area=area%3AThe%20Trollshaws%3ARivendell%20Valley');
assert.equal(aktiv.linkFuerArea('area:Rohan - Eastemnet:Dwergfant'), null);
assert.equal(aktiv.linkFuerArea('nope'), null);
assert.equal(aktiv.gebietFuerKarte('268437716').key, 'area:Bree-land:Bree');

// Anchor helper hides the link and drops href when no area context exists.
const attrs = {};
const anker = {
	hidden: true,
	setAttribute(k, v) { attrs[k] = v; },
	getAttribute(k) { return attrs[k]; },
	removeAttribute(k) { delete attrs[k]; },
};
assert.equal(aktiv.setzeLink(anker, aktiv.linkFuerKarte('268437716')), true);
assert.equal(anker.hidden, false);
assert.equal(attrs.href, aktiv.linkFuerKarte('268437716'));
assert.equal(aktiv.setzeLink(anker, null), false);
assert.equal(anker.hidden, true);
assert.equal(attrs.href, undefined);

// Public/inactive configuration never builds a viewer URL.
const aus = laden({ aktiv: false, basis: 'http://127.0.0.1:8946',
	viewer: '/prototyp/adler-kompakt-eriador.html' }, false);
assert.equal(aus.aktiv, false);
assert.equal(aus.allgemein(), null);
assert.equal(aus.link('region:Eriador', 'area:Bree-land:Bree'), null);
assert.equal(aus.linkFuerKarte(268437716), null);

console.log('Adler URL helper: region+area only, exact encoding, coverage lookups OK');
