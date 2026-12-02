'use strict';
/* Kartenansichten tragen denselben Titel im Tab und in der Analyse.
 *
 *   node tests/browser_karte_titel.js http://127.0.0.1:8817
 *
 * A landscape used to report only its bare name ("Cardolan") as the page
 * title, while every other page ends in "– LOTRO Log Book".
 */
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');

const SPRACHEN = [
	{ lang: 'de', pfad: 'de/karte/', art: 'Karte', basis: 'HdRO Aufgaben und Karten – LOTRO Log Book' },
	{ lang: 'en', pfad: 'en/map/', art: 'Map', basis: 'LOTRO quests and maps – LOTRO Log Book' },
	{ lang: 'fr', pfad: 'fr/carte/', art: 'Carte', basis: 'Quêtes et cartes de SdAO – LOTRO Log Book' },
];

async function letzterSeitenaufruf(page) {
	return page.evaluate(() => {
		const eintraege = (window.dataLayer || []).filter((eintrag) => eintrag.event === 'llb_virtual_page_view');
		return eintraege[eintraege.length - 1] || null;
	});
}

/* Switches from the Cardolan map to another landscape in the tree. */
async function landschaftWechseln(page, art) {
	await page.waitForSelector('#baum button.blatt', { state: 'attached', timeout: 20000 });
	await page.waitForFunction(() => (window.MQL_KARTEN || []).length > 0);
	await page.evaluate(() => {
		const knoepfe = Array.from(document.querySelectorAll('#baum button.blatt'));
		const ziel = knoepfe.find((knopf) => !/Cardolan/.test(knopf.dataset.key || '')) || knoepfe[0];
		ziel.click();
	});
	await page.waitForFunction((wort) => document.title.includes(' – ' + wort + ' – LOTRO Log Book'),
		art, { timeout: 15000 });
	return page.title();
}

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		for (const sprache of SPRACHEN) {
			const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
			const page = await context.newPage();
			const fehler = [];
			page.on('pageerror', (e) => fehler.push(sprache.lang + ': ' + e.message));

			await page.goto(`${base}/${sprache.pfad}cardolan/`, { waitUntil: 'domcontentloaded' });
			const titel = await landschaftWechseln(page, sprache.art);
			assert.match(titel, new RegExp(` – ${sprache.art} – LOTRO Log Book$`));

			const aufruf = await letzterSeitenaufruf(page);
			assert.ok(aufruf, 'kein llb_virtual_page_view: ' + sprache.pfad);
			assert.equal(aufruf.page_title, titel, 'Analytics-Titel: ' + sprache.pfad);
			assert.match(aufruf.page_path, /^\/[a-z]{2}\/(karte|map|carte)\//, 'Analytics-Pfad: ' + aufruf.page_path);

			// Back to the overview restores the page's own title.
			await page.goto(`${base}/${sprache.pfad}`, { waitUntil: 'domcontentloaded' });
			await page.waitForFunction((basis) => document.title === basis, sprache.basis, { timeout: 15000 });
			assert.equal(await page.title(), sprache.basis);

			assert.deepEqual(fehler, [], 'JavaScript-Fehler: ' + fehler.join('; '));
			await context.close();
			console.log('title check passed:', sprache.lang);
		}

		// The deeds view keeps its own suffix.
		const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
		const page = await context.newPage();
		await page.goto(`${base}/de/karte/taten/cardolan/`, { waitUntil: 'domcontentloaded' });
		const titel = await landschaftWechseln(page, 'Taten');
		assert.match(titel, / – Taten – LOTRO Log Book$/);
		const aufruf = await letzterSeitenaufruf(page);
		assert.equal(aufruf.page_title, titel);
		console.log('title check passed: de/taten');
		await context.close();
	} finally {
		await browser.close();
	}
	console.log('map title check passed');
})().catch((e) => { console.error(e); process.exit(1); });
