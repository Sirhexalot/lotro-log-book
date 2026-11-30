'use strict';
/* The four remaining server lists on the PHP filter model and shared table:
 * landmarks, vendors, instances, quest givers.
 *
 *   node tests/browser_serverlisten_tabelle.js http://127.0.0.1:8817
 */
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');

const LISTEN = [
	{name: 'Landmarken', pfad: '/de/landmarke/', area: 'landmarke',
		groups: ['region', 'area', 'mit'], head: 1},
	{name: 'Händler', pfad: '/de/haendler/', area: 'haendler',
		groups: ['region', 'area', 'type', 'level'], head: 2},
	{name: 'Instanzen', pfad: '/de/instanz/', area: 'instanzen',
		groups: ['cluster', 'art', 'level', 'dauer', 'spieler', 'tier'], head: 1},
	{name: 'Auftraggeber', pfad: '/de/auftraggeber/', area: 'auftraggeber',
		groups: ['region', 'area', 'kind', 'level', 'tag'], head: 2},
];

async function sortiere(page) {
	await page.evaluate(() => document.querySelector('.filter-ui table.llb-tabelle thead [data-sort-key]').click());
}

(async () => {
	const browser = await chromium.launch();
	try {
		for (const liste of LISTEN) {
			const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
			await context.route(/googletagmanager|google-analytics|goatcounter|gc\.zgo\.at/, (r) => r.abort());
			const page = await context.newPage();
			const fehler = [];
			page.on('pageerror', (e) => fehler.push(e.message));

			await page.goto(base + liste.pfad, { waitUntil: 'networkidle' });
			await page.waitForSelector('.filter-ui table.llb-tabelle tbody tr');

			const model = await page.evaluate(() => JSON.parse(
				document.querySelector('.sets-browser script[data-filter-model]').textContent));
			assert.equal(model.definition.area, liste.area, liste.name + ': Bereich');
			assert.deepEqual(model.definition.groups.map((g) => g.id), liste.groups, liste.name + ': Gruppen');
			assert.equal(model.definition.pagination.kind, 'page', liste.name + ': Seitenmodus');

			assert.equal(await page.locator('.filter-ui table.llb-tabelle thead th').count(), liste.head, liste.name + ': Spalten');
			assert.equal(await page.locator('.filter-ui table.llb-tabelle thead th').first().getAttribute('aria-sort'), 'ascending', liste.name + ': Ausgangsrichtung');
			assert.ok(await page.locator('.filter-ui table.llb-tabelle tbody tr').count() >= 30, liste.name + ': Zeilen');

			await sortiere(page);
			await page.waitForFunction(() => document.querySelector('.filter-ui table.llb-tabelle thead th')?.getAttribute('aria-sort') === 'descending');
			assert.match(page.url(), /[?&]sort=-name(&|#|$)/, liste.name + ': Sortieradresse');

			const filter = page.locator('.filter-ui .filter-option input').first();
			assert.equal(await filter.count(), 1, liste.name + ': erster Filter');
			await filter.check();
			await page.waitForTimeout(900);
			const selected = await page.evaluate(() => {
				const filters = window.MQL_SERVER_FILTER.getState().filters;
				return Object.values(filters).some((value) => Array.isArray(value) ? value.length > 0
					: value && typeof value === 'object' ? value.min !== null || value.max !== null : value === true);
			});
			assert.ok(selected, liste.name + ': Filter nicht gesetzt');
			assert.match(await page.locator('.filter-result-toolbar [role=status]').innerText(), /\d/, liste.name + ': Zähler');

			await page.setViewportSize({ width: 390, height: 844 });
			assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, liste.name + ': Mobilbreite');

			assert.deepEqual(fehler, [], liste.name + ': JavaScript-Fehler: ' + fehler.join(' | '));
			await context.close();
			console.log(liste.name + ': Filtermodel, Tabelle, Sortierung, Filter und Mobilansicht ok');
		}

		/* Duration filter: the client default decides the row, a template
		 * without a positive default never matches an active range. */
		for (const [lang, seg] of [['de', 'instanz'], ['en', 'instance'], ['fr', 'instance']]) {
			const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
			await context.route(/googletagmanager|google-analytics|goatcounter|gc\.zgo\.at/, (r) => r.abort());
			const page = await context.newPage();
			await page.goto(`${base}/${lang}/${seg}/?spieler%5B0%5D=24&dauer_bis=45`, { waitUntil: 'networkidle' });
			await page.waitForSelector('.filter-ui table.llb-tabelle tbody tr');
			const zeilen = await page.locator('.filter-ui table.llb-tabelle tbody tr').allInnerTexts();
			assert.equal(zeilen.length, 1, lang + ': Dauerfilter Zeilen');
			// Only the 45-minute raid is left: the 50-minute one is filtered out.
			assert.match(zeilen[0], /24/, lang + ': Dauerfilter Spieler');
			assert.match(zeilen[0], /45/, lang + ': Dauerfilter Clientwert');
			const dauer = await page.evaluate(() => {
				const model = JSON.parse(document.querySelector('.sets-browser script[data-filter-model]').textContent);
				return model.definition.groups.find((g) => g.id === 'dauer') || null;
			});
			assert.equal(dauer.kind, 'range', lang + ': Dauer ist ein Bereich');
			assert.equal(dauer.paramMin, 'dauer_von', lang + ': Dauer-Parameter');
			assert.equal(dauer.paramMax, 'dauer_bis', lang + ': Dauer-Parameter');
			await context.close();
		}
		console.log('Dauerfilter: Bereich, Clientwert und fehlende Dauer ok');

		/* Boss list: search only, one row per proven boss, the instance as the
		 * target page. Boss names also feed the instance finder's search. */
		for (const [lang, seg, query] of [['de', 'boss', 'balhest'], ['en', 'bosses', 'balhest'],
			['fr', 'bosses', 'balhest']]) {
			const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
			await context.route(/googletagmanager|google-analytics|goatcounter|gc\.zgo\.at/, (r) => r.abort());
			const page = await context.newPage();
			const fehler = [];
			page.on('pageerror', (e) => fehler.push(e.message));
			await page.goto(`${base}/${lang}/${seg}/`, { waitUntil: 'networkidle' });
			await page.waitForSelector('.filter-ui table.llb-tabelle tbody tr');
			const model = await page.evaluate(() => JSON.parse(
				document.querySelector('.sets-browser script[data-filter-model]').textContent));
			assert.equal(model.definition.area, 'boss', lang + ': Bosse-Bereich');
			assert.deepEqual(model.definition.groups.map((g) => g.id), ['instanz', 'gattung'],
				lang + ': Bosse-Filtergruppen');
			assert.equal(await page.locator('.filter-ui table.llb-tabelle thead th').count(), 2, lang + ': Bosse-Spalten');
			assert.ok(await page.locator('.filter-ui table.llb-tabelle tbody tr').count() >= 40, lang + ': Bosse-Zeilen');

			/* One instance narrows the list to its own bosses. */
			await page.locator('.filter-ui .filter-option input').first().check();
			await page.waitForTimeout(900);
			const eigene = await page.locator('.filter-ui table.llb-tabelle tbody tr').count();
			assert.ok(eigene > 0 && eigene < 40, lang + ': Instanzfilter greift');
			assert.match(page.url(), /instanz%5B/, lang + ': Instanzfilter in der Adresse');
			/* The filter memory would restore the instance; clear it so the
			 * search check starts from the full list. */
			await page.evaluate(() => {
				try {
					Object.keys(localStorage).filter((k) => k.startsWith('mql.filter.boss'))
						.forEach((k) => localStorage.removeItem(k));
				} catch (_) {}
			});
			await page.goto(`${base}/${lang}/${seg}/`, { waitUntil: 'networkidle' });
			await page.waitForSelector('.filter-ui table.llb-tabelle tbody tr');

			await page.locator('.filter-ui input[type=search]').fill(query);
			await page.locator('.filter-ui input[type=search]').press('Enter');
			await page.waitForTimeout(900);
			const treffer = await page.locator('.filter-ui table.llb-tabelle tbody tr').allInnerTexts();
			assert.equal(treffer.length, 1, lang + ': Boss-Suche Zeilen');
			assert.match(treffer[0], /balhest/i, lang + ': Boss-Suche Treffer');

			await page.setViewportSize({ width: 390, height: 844 });
			assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, lang + ': Bossliste Mobilbreite');
			assert.deepEqual(fehler, [], lang + ': Bossliste JavaScript-Fehler: ' + fehler.join(' | '));
			await context.close();
		}
		console.log('Bosse: Suche, Spalten und Mobilbreite ok');

		/* Without JavaScript the head is a link and the server sorts. */
		for (const liste of [LISTEN[0], LISTEN[3]]) {
			const context = await browser.newContext({ javaScriptEnabled: false });
			const page = await context.newPage();
			await page.goto(base + liste.pfad, { waitUntil: 'domcontentloaded' });
			assert.ok(await page.locator('table.llb-tabelle tbody tr').count() >= 30, liste.name + ': no-JS Zeilen');
			await page.locator('table.llb-tabelle thead a[data-sort-key]').first().click();
			await page.waitForLoadState('domcontentloaded');
			assert.equal(await page.locator('table.llb-tabelle thead th').first().getAttribute('aria-sort'), 'descending', liste.name + ': no-JS Richtung');
			assert.match(page.url(), /sort=-name/, liste.name + ': no-JS Adresse');
			await context.close();
		}
		console.log('ohne JavaScript: Kopf ist ein Link, der Server sortiert');
	} finally {
		await browser.close();
	}
})().catch((error) => { console.error(error); process.exitCode = 1; });
