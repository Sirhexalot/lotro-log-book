'use strict';
/* Houses and homesteads page: new catalogue fields, menu entry, DE/EN/FR.
 *
 * Usage: node tests/browser_haeuser.js [http://127.0.0.1:8817]
 */
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const basis = (process.argv[2] || 'http://127.0.0.1:8817').replace(/\/$/, '');

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		for (const [lang, pfad, titel, status] of [
			['de', '/de/haus/', 'Häuser & Siedlungen', 'Hausplätze'],
			['en', '/en/housing/', 'Houses & Homesteads', 'House plots'],
			['fr', '/fr/maison/', 'Maisons et domaines', 'Parcelles'],
		]) {
			const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
			await context.route('**/*', route =>
				route.request().url().startsWith(basis + '/') ? route.continue() : route.abort());
			const page = await context.newPage();
			const errors = [];
			page.on('pageerror', error => errors.push(error.message));
			const response = await page.goto(basis + pfad, { waitUntil: 'networkidle' });
			assert.equal(response.status(), 200, lang + ': Status');
			assert.equal((await page.locator('h1').innerText()).trim(), titel, lang + ': Titel');
			assert.ok(await page.locator('h2').count() >= 11, lang + ': Siedlungen');
			const text = await page.locator('main').innerText();
			assert.match(text, new RegExp(status), lang + ': Hausplätze');
			assert.match(text, /Sturmstraße 2|2 Rubin Road|2, route Grondante/, lang + ': Haus');
			assert.match(text, /80 %/, lang + ': Auslastungsschwelle');
			assert.doesNotMatch(text, /Estate Test Template|Kinship Keep Prototype/, lang + ': Testvorlage');
			assert.equal(await page.locator('main table.llb-tabelle tbody tr').count(), 224, lang + ': Häuser');
			assert.ok(await page.locator('#menue a[href="' + pfad + '"]').count() > 0, lang + ': Menü');
			await page.setViewportSize({ width: 390, height: 844 });
			assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, lang + ': mobile width');
			assert.deepEqual(errors, [], lang + ': JavaScript errors');
			await context.close();
		}
		console.log('Häuser & Siedlungen: Felder, Menü und Mobilbreite ok');
	} finally {
		await browser.close();
	}
})().catch(error => {
	console.error(error);
	process.exitCode = 1;
});
