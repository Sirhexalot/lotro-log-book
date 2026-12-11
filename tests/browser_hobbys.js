'use strict';
/* Hobby overview, hobby page and the Hobby group on an item page.
 *
 * Usage: node tests/browser_hobbys.js [http://127.0.0.1:8817]
 */
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const basis = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');
const SPRACHEN = [['de', 'hobby', 'gegenstand'], ['en', 'hobby', 'item'], ['fr', 'passe-temps', 'objet']];

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		for (const [lang, segment, itemSegment] of SPRACHEN) {
			const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
			const errors = [];
			page.on('pageerror', (e) => errors.push(e.message));
			await page.goto(`${basis}/${lang}/${segment}/`, { waitUntil: 'networkidle' });
			assert.equal(await page.locator('table tbody tr').count(), 2, lang + ': Hobby-Liste ohne zwei Einträge');
			const href = await page.locator('table tbody tr a.gs-zeile').first().getAttribute('href');
			assert.ok(href && href.includes('/' + segment + '/'), lang + ': Listenlink');
			await page.goto(basis + href, { waitUntil: 'networkidle' });
			assert.ok((await page.locator('h1').innerText()).trim().length > 0, lang + ': Detail ohne Titel');
			assert.ok(await page.locator('h2').count() >= 2, lang + ': Detail ohne Abschnitte');
			assert.ok(await page.locator('.katalog-liste li, .mql-row').count() > 0, lang + ': Detail ohne Einträge');
			// Ab sechs Einträgen trägt die Liste den gemeinsamen Filter.
			if (await page.locator('[data-hobby-filter]').count()) {
				await page.waitForSelector('.filter-ui', { timeout: 10000 });
				assert.ok(await page.locator('.filter-group[data-key="region"]').count() > 0,
					lang + ': Gebietsfacette fehlt');
				// Die Fundgebiete stehen in der Facette, nicht mehr als eigene Liste.
				const ueberschriften = await page.locator('article h2').allInnerTexts();
				assert.ok(!ueberschriften.some((text) => /fundgebiet|find area|zone de trouvaille/i.test(text)),
					lang + ': Fundgebiete stehen doppelt auf der Seite');
				assert.ok(await page.locator('.filter-group[data-key="region"] input[type=checkbox]').count() > 10,
					lang + ': Facette zeigt nicht alle Fundgebiete');
				const suche = page.locator('.filter-ui input[type=search]');
				await suche.fill('zzzz');
				await suche.press('Enter');
				await page.waitForTimeout(600);
				assert.equal(await page.locator('[data-filter-results] .mql-row').count(), 0,
					lang + ': Suche filtert nicht');
				await suche.fill('');
				await suche.press('Enter');
				await page.waitForTimeout(400);
			}
			await page.goto(`${basis}/${lang}/${itemSegment}/7006E351/`, { waitUntil: 'networkidle' });
			const text = await page.locator('body').innerText();
			assert.match(text, lang === 'fr' ? /Passe-temps/ : /Hobby/, lang + ': Gegenstand ohne Hobby-Gruppe');
			assert.match(text, /1–250/, lang + ': Fertigkeitsfenster fehlt');
			assert.deepEqual(errors, [], lang + ': JavaScript-Fehler');
			await page.close();
		}
		const mobil = await browser.newPage({ viewport: { width: 390, height: 844 } });
		await mobil.goto(`${basis}/de/hobby/`, { waitUntil: 'networkidle' });
		const ueberlauf = await mobil.evaluate(() =>
			document.documentElement.scrollWidth > document.documentElement.clientWidth + 1);
		assert.equal(ueberlauf, false, 'Hobby-Liste läuft mobil über');
		await mobil.close();
		console.log('Hobby-Liste, Hobby-Seite und Hobby-Gruppe am Gegenstand: DE/EN/FR, mobil ok');
	} finally {
		await browser.close();
	}
})().catch((e) => { console.error(e); process.exitCode = 1; });
