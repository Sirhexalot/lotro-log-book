'use strict';
/* Tauschwaren list, a barter list and a cost item page.
 *
 *   node tests/browser_tausch.js http://127.0.0.1:8817
 */
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		const context = await browser.newContext({ viewport: { width: 1280, height: 1000 } });
		const page = await context.newPage();
		const fehler = [];
		page.on('pageerror', (e) => fehler.push(e.message));

		await page.goto(`${base}/de/tausch/`, { waitUntil: 'domcontentloaded' });
		assert.equal(await page.title(), 'Tauschwaren – LOTRO Log Book');
		const zeilen = await page.locator('.llb-tabelle tbody tr').count();
		assert.equal(zeilen, 30, 'erste Seite zeigt 30 Tauschlisten');
		const erste = await page.locator('.llb-tabelle tbody tr').first().innerText();
		assert.doesNotMatch(erste.split('\n')[0], /^\d{8}$/, 'rohe Profil-ID statt Name');
		assert.ok(await page.locator('input[name="region[]"]').count() > 0, 'Regionfilter fehlt');

		await page.goto(`${base}/de/tausch/?q=Remmorchant`, { waitUntil: 'domcontentloaded' });
		const text = await page.locator('.llb-tabelle tbody').innerText();
		assert.match(text, /Remmorchant/);

		await page.goto(`${base}/de/tausch/70057278/`, { waitUntil: 'domcontentloaded' });
		assert.match(await page.locator('article').innerText(), /Angebote · 36/);
		assert.match(await page.locator('article').innerText(), /Staub der Verzauberung/);

		await page.goto(`${base}/de/tauschware/7005A002/`, { waitUntil: 'domcontentloaded' });
		const ware = await page.locator('article').innerText();
		assert.match(ware, /Wofür · 216/);
		assert.match(ware, /Truhe des Sturms/);
		assert.match(ware, /Agoroth, die Schmale Senke/);
		assert.match(ware, /Zerlegen|Truhen/);

		await page.goto(`${base}/de/gegenstand/7004A3B7/`, { waitUntil: 'domcontentloaded' });
		const staub = await page.locator('article').innerText();
		assert.match(staub, /Zerlegen/, 'Zerlegungsquelle fehlt');

		for (const [pfad, titel] of [['en/barter/', 'Barter goods'],
			['fr/troc/', 'Marchandises d’échange']]) {
			await page.goto(`${base}/${pfad}`, { waitUntil: 'domcontentloaded' });
			assert.match(await page.title(), new RegExp(titel));
			assert.ok(await page.locator('.llb-tabelle tbody tr').count() > 0,
				'keine Zeilen: ' + pfad);
		}

		assert.deepEqual(fehler, [], 'JavaScript-Fehler: ' + fehler.join('; '));
		await context.close();
	} finally {
		await browser.close();
	}
	console.log('barter browser check passed');
})().catch((e) => { console.error(e); process.exit(1); });
