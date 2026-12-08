/* Local component gallery: every section renders, the widths view embeds the
 * page itself, tabs and the theme switch work.
 *
 *   LLB_BAUSTEINE=1 python3 tools/lokalserver.py
 *   NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_bausteine.js http://127.0.0.1:8817
 *
 * The page exists only with the switch on; without it the route answers 404
 * (tests/test_bausteine.py). Browser check only, no unit test.
 */
'use strict';
const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const base = (process.argv[2] || 'http://127.0.0.1:8817').replace(/\/$/, '');
const SEKTIONEN = ['flaechen', 'fakten', 'knoepfe', 'kacheln', 'hinweise', 'tabelle',
	'reiter', 'belohnungen', 'ziele', 'karte', 'ort', 'setkarte', 'tausch',
	'eignung', 'breiten'];

(async () => {
	const browser = await chromium.launch();
	try {
		const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
		const page = await context.newPage();
		const fehler = [];
		page.on('pageerror', (e) => fehler.push(String(e)));

		const antwort = await page.goto(base + '/de/bausteine/', { waitUntil: 'load' });
		assert.equal(antwort.status(), 200,
			'Bausteine nicht erreichbar — Vorschau mit LLB_BAUSTEINE=1 starten');
		assert.equal(await page.locator('meta[name=robots]').getAttribute('content'), 'noindex,follow');

		const ids = await page.locator('.bausteine-abschnitt').evaluateAll(
			(ns) => ns.map((n) => n.id));
		for (const id of SEKTIONEN) {
			assert.ok(ids.includes(id), 'Abschnitt fehlt: ' + id);
		}

		/* Each section shows its source, so a change knows where to look. */
		assert.equal(await page.locator('.bausteine-quelle').count() >= SEKTIONEN.length - 1, true,
			'Quellenzeile fehlt');

		/* Reiter: two tabs, exactly one panel visible after a switch. */
		const reiter = page.locator('#reiter .llb-reiter');
		assert.equal(await reiter.count(), 1);
		await page.locator('#reiter [data-reiter-knopf="b"]').click();
		assert.equal(await page.locator('#demo-panel-b').isVisible(), true, 'zweiter Reiter öffnet nicht');
		assert.equal(await page.locator('#demo-panel-a').isVisible(), false, 'erster Reiter bleibt offen');

		/* Hell/dunkel: the shared switch is present and flips the document. */
		const thema = page.locator('.theme-toggle');
		assert.equal(await thema.count(), 1, 'Hell/Dunkel-Schalter fehlt');
		const vorher = await page.evaluate(() => document.documentElement.getAttribute('data-theme'));
		await thema.click();
		const nachher = await page.evaluate(() => document.documentElement.getAttribute('data-theme'));
		assert.notEqual(vorher, nachher, 'Darstellung wechselt nicht');

		/* Breiten: four iframes, each the page itself without the widths view. */
		await page.locator('#breiten').scrollIntoViewIfNeeded();
		await page.waitForTimeout(2000);
		const rahmen = await page.locator('#breiten iframe').evaluateAll(
			(ns) => ns.map((n) => ({ breite: Number(n.getAttribute('width')), src: n.src })));
		assert.deepEqual(rahmen.map((r) => r.breite), [390, 768, 1000, 1280]);
		for (const rahmenTeil of rahmen) {
			assert.ok(rahmenTeil.src.endsWith('/de/bausteine/?nur=1'), 'iframe-Ziel: ' + rahmenTeil.src);
		}
		const eingebettet = await page.locator('#breiten .bausteine-breite').first().locator('iframe');
		const innen = page.frameLocator('#breiten iframe >> nth=0');
		assert.equal(await innen.locator('main.bausteine').count(), 1, 'iframe lädt die Galerie nicht');
		assert.equal(await innen.locator('#breiten').count(), 0, 'iframe bettet sich selbst ein');

		/* Telefonbreite: die Galerie selbst darf nicht seitlich überlaufen. */
		await page.setViewportSize({ width: 390, height: 844 });
		await page.waitForTimeout(300);
		assert.equal(await page.evaluate(
			() => document.documentElement.scrollWidth > window.innerWidth + 1), false,
			'Galerie läuft mobil seitlich über');

		/* Tailwind-Pilot: dieselben Bausteine, andere Umsetzung. */
		const pilot = await page.goto(base + '/de/bausteine/tailwind/', { waitUntil: 'load' });
		assert.equal(pilot.status(), 200, 'Tailwind-Pilot nicht erreichbar');
		const masse = await page.evaluate(() => ({
			ueberlauf: document.documentElement.scrollWidth - window.innerWidth,
			h1: parseFloat(getComputedStyle(document.querySelector('main h1')).fontSize),
			sektionen: document.querySelectorAll('main section').length,
			css: [...document.styleSheets].some((s) => (s.href || '').includes('bausteine-tailwind.css')),
		}));
		assert.ok(masse.css, 'Tailwind-CSS nicht geladen');
		assert.ok(masse.h1 >= 24, 'Tailwind-Textgröße greift nicht (h1 ' + masse.h1 + 'px)');
		assert.ok(masse.sektionen >= 7, 'Pilot-Abschnitte fehlen: ' + masse.sektionen);
		assert.equal(masse.ueberlauf <= 0, true, 'Pilot läuft seitlich über');

		assert.deepEqual(fehler, [], 'JavaScript-Fehler: ' + fehler.join(' | '));
		console.log('Bausteine: ' + SEKTIONEN.length + ' Abschnitte, Reiter, Darstellung, 4 Breiten, mobil ok; Tailwind-Pilot ok');
	} finally {
		await browser.close();
	}
})().catch((fehler) => { console.error(fehler); process.exitCode = 1; });