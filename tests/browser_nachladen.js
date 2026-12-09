'use strict';
/* Progressive loading on the public catalogue lists.
 *
 *   NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_nachladen.js http://127.0.0.1:8817
 *
 * One run follows the shared behaviour: the next server block while scrolling,
 * the focusable button, the announced rows, the end state, direct `?page=`
 * addresses, filter reset and mobile width. The client lists (sets, vendor
 * sources) and the plain alphabetical indexes are their own cases.
 */
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');

const SERVER = [
	{ name: 'Reittiere', path: '/de/reittier/', rows: 30, page: 2 },
	{ name: 'Titel', path: '/de/titel/', rows: 30, page: 2 },
	{ name: 'Auftraggeber', path: '/de/auftraggeber/', rows: 30, page: 2 },
	{ name: 'Händler', path: '/de/haendler/', rows: 30, page: 2 },
	{ name: 'Tauschwaren', path: '/de/tausch/', rows: 30, page: 2 },
	{ name: 'Fraktionen', path: '/de/fraktion/', rows: 30, page: 2 },
	{ name: 'Vorkommen', path: '/de/vorkommen/', rows: 30, page: 2 },
	{ name: 'Landmarken', path: '/de/landmarke/', rows: 30, page: 2 },
];

async function context(browser, options) {
	const ctx = await browser.newContext(Object.assign({ viewport: { width: 1280, height: 800 } }, options));
	await ctx.route(/googletagmanager|google-analytics|goatcounter|gc\.zgo\.at/, (r) => r.abort());
	return ctx;
}
async function ready(page) {
	await page.waitForSelector('.filter-ui [data-filter-results]');
	await page.waitForFunction(() => {
		const target = document.querySelector('.filter-ui [data-filter-results]');
		return target && target.getAttribute('aria-busy') !== 'true' && window.MQL_SERVER_FILTER;
	});
}
async function scrollEnd(page) {
	await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
}

(async () => {
	// No bfcache: the return must rebuild rows and position from history state.
	const browser = await chromium.launch({ args: ['--disable-features=BackForwardCache'] });
	try {
		/* The eight server lists: first block, append on the sentinel, no visible
		   page numbers, the total stays, no duplicate row, announcement once. */
		for (const list of SERVER) {
			const ctx = await context(browser);
			const page = await ctx.newPage(), errors = [], requests = [];
			page.on('pageerror', (e) => errors.push(e.message));
			page.on('request', (r) => {
				if (r.url().startsWith(base + list.path) && /[?&]page=/.test(r.url())) { requests.push(r.url()); }
			});
			await page.goto(base + list.path, { waitUntil: 'networkidle' });
			await ready(page);
			assert.equal(await page.locator('[data-filter-results] tbody tr').count(), list.rows, list.name + ': erster Block');
			assert.equal(await page.locator('.filter-ui nav.sets-pagination').isVisible().catch(() => false), false, list.name + ': keine Seitennummern');
			assert.equal(await page.locator('.filter-more').isVisible(), true, list.name + ': Knopf');
			const total = await page.locator('.filter-result-toolbar [role=status]').innerText();

			await scrollEnd(page);
			await page.waitForFunction((n) => document.querySelectorAll('[data-filter-results] tbody tr').length > n, list.rows);
			assert.equal(await page.locator('[data-filter-results] tbody tr').count(), list.rows * 2, list.name + ': zweiter Block');
			assert.equal(requests.length, 1, list.name + ': genau eine Anfrage');
			assert.match(requests[0], new RegExp('[?&]page=' + list.page + '(&|$)'), list.name + ': Folgeseite');
			assert.equal(await page.locator('.filter-result-toolbar [role=status]').innerText(), total, list.name + ': Zähler unverändert');
			const hrefs = await page.locator('[data-filter-results] tbody tr a[href]').evaluateAll((as) => as.map((a) => a.getAttribute('href')));
			assert.equal(new Set(hrefs).size, hrefs.length, list.name + ': keine doppelte Zeile');
			await page.waitForFunction(() => /[0-9]/.test(document.querySelector('.filter-ui .visuell-versteckt')?.textContent || ''));
			assert.match(await page.locator('.filter-ui .visuell-versteckt').innerText(), /[0-9]/, list.name + ': Ansage');

			/* A new question starts at page 1; the empty result is stable. */
			await page.evaluate(() => window.scrollTo(0, 0));
			await page.evaluate(() => MQL_SERVER_FILTER.dispatch({ type: 'searchSubmit', value: 'zzzz-kein-treffer' }));
			await page.waitForFunction(() => document.querySelectorAll('[data-filter-results] tbody tr').length <= 1);
			assert.equal(await page.locator('.filter-more').isVisible(), false, list.name + ': kein Knopf ohne Treffer');
			assert.deepEqual(errors, [], list.name + ': JavaScript-Fehler');
			await ctx.close();
			console.log(list.name + ': erstes und zweites Paket, Zähler, Ansage und Suche ok');
		}

		/* A direct `?page=N` still answers with that server page; scrolling
		   continues from there. */
		{
			const ctx = await context(browser), page = await ctx.newPage();
			await page.goto(base + '/de/reittier/?page=2', { waitUntil: 'networkidle' });
			await ready(page);
			assert.equal(await page.locator('[data-filter-results] tbody tr').count(), 30, 'Direktlink: eine Seite');
			assert.match(page.url(), /[?&]page=2(&|$)/);
			await scrollEnd(page);
			await page.waitForFunction(() => document.querySelectorAll('[data-filter-results] tbody tr').length > 30);
			assert.equal(await page.locator('[data-filter-results] tbody tr').count(), 60, 'Direktlink: Fortsetzung');
			assert.match(page.url(), /[?&]page=2(&|$)/, 'Direktlink: Adresse bleibt Seite 2');
			assert.equal(await page.evaluate(() => MQL_SERVER_FILTER.getState().pagination.page), 3, 'Direktlink: geladene Tiefe');
			await ctx.close();
			console.log('Direktlink ?page=2 und Fortsetzung ok');
		}

		/* A failed append keeps the rows, the retry appends them. */
		{
			const ctx = await context(browser), page = await ctx.newPage();
			let fail = true;
			await ctx.route(/\/de\/reittier\/\?page=2$/, (route) => {
				if (fail) { route.fulfill({ status: 500, body: 'error' }); } else { route.continue(); }
			});
			await page.goto(base + '/de/reittier/', { waitUntil: 'networkidle' });
			await ready(page);
			await scrollEnd(page);
			await page.waitForTimeout(700);
			assert.equal(await page.locator('[data-filter-results] tbody tr').count(), 30, 'Fehler: Zeilen bleiben');
			assert.equal(await page.locator('.filter-error').isVisible(), true, 'Fehler: Hinweis');
			fail = false;
			await page.locator('.filter-error button').click();
			await page.waitForFunction(() => document.querySelectorAll('[data-filter-results] tbody tr').length > 30);
			assert.equal(await page.locator('.filter-error').isVisible(), false, 'Fehler: wiederhergestellt');
			await ctx.close();
			console.log('Fehler und Wiederholen ok');
		}

		/* The end is stated once and the explicit button takes over after the
		   automatic budget. */
		{
			const ctx = await context(browser), page = await ctx.newPage();
			await page.goto(base + '/de/vorkommen/', { waitUntil: 'networkidle' });
			await ready(page);
			for (let round = 0; round < 12; round++) {
				await scrollEnd(page);
				await page.waitForTimeout(450);
				if (await page.locator('.filter-end').isVisible()) { break; }
				if (await page.locator('.filter-more').isVisible()) { await page.locator('.filter-more').click(); await page.waitForTimeout(450); }
			}
			assert.equal(await page.locator('.filter-end').isVisible(), true, 'Ende: Hinweis');
			assert.equal(await page.locator('.filter-more').isVisible(), false, 'Ende: kein Knopf');
			assert.equal(await page.locator('[data-filter-results] tbody tr').count(), 158, 'Ende: alle Zeilen');
			// The explicit click moved focus into the newest block.
			assert.equal(await page.evaluate(() => !!document.activeElement.closest('tbody tr')), true, 'Ende: Fokus in der neuen Zeile');
			await ctx.close();
			console.log('Ende, Budget und Fokus ok');
		}

		/* Sets: the client list loads another 30 without a request. */
		{
			const ctx = await context(browser), page = await ctx.newPage(), requests = [];
			page.on('request', (r) => { if (r.url().includes('/set/') && /[?&]page=/.test(r.url())) { requests.push(r.url()); } });
			await page.goto(base + '/de/set/', { waitUntil: 'networkidle' });
			await page.waitForFunction(() => document.querySelector('[data-set-browser]')?.dataset.setMounted === '1');
			assert.equal(await page.locator('.filter-ui li.mql-row').count(), 30, 'Sets: erster Block');
			assert.equal(await page.locator('.filter-ui .sets-pagination').count(), 0, 'Sets: keine Seitenzahl');
			await page.locator('.filter-more').click();
			await page.waitForFunction(() => document.querySelectorAll('.filter-ui li.mql-row').length > 30);
			assert.equal(await page.locator('.filter-ui li.mql-row').count(), 60, 'Sets: zweiter Block');
			assert.equal(requests.length, 0, 'Sets: kein Serveraufruf');
			await page.goto(base + '/de/set/?page=3', { waitUntil: 'networkidle' });
			await page.waitForFunction(() => document.querySelector('[data-set-browser]')?.dataset.setMounted === '1');
			assert.equal(await page.locator('.filter-ui li.mql-row').count(), 90, 'Sets: ?page=3');
			assert.equal(page.url().includes('page='), false, 'Sets: Seite nicht in der Adresse');
			await ctx.close();
			console.log('Sets ok');
		}

		/* Vendor sources on an item page: client list, no request. */
		{
			const ctx = await context(browser), page = await ctx.newPage(), requests = [];
			page.on('request', (r) => { if (r.url().includes('/gegenstand/') && /[?&]page=/.test(r.url())) { requests.push(r.url()); } });
			await page.goto(base + '/de/gegenstand/70003674/', { waitUntil: 'networkidle' });
			await page.waitForSelector('[data-vendor-filter-group] .filter-ui');
			const group = page.locator('[data-vendor-filter-group]');
			assert.equal(await group.locator('.mql-row:visible').count(), 30, 'Händlerquellen: erster Block');
			assert.equal(await group.locator('.sets-pagination').count(), 0, 'Händlerquellen: keine Seitenzahl');
			await group.locator('.filter-more').click();
			await page.waitForFunction(() => document.querySelectorAll('[data-vendor-filter-group] .mql-row').length > 30);
			assert.equal(await group.locator('.mql-row:visible').count(), 60, 'Händlerquellen: zweiter Block');
			assert.equal(requests.length, 0, 'Händlerquellen: kein Serveraufruf');
			await ctx.close();
			console.log('Händlerquellen ok');
		}

		/* Plain alphabetical index: 200 -> 400, one request, no page number in
		   the address, the server pager stays in the source. */
		{
			const ctx = await context(browser), page = await ctx.newPage(), requests = [], errors = [];
			page.on('pageerror', (e) => errors.push(e.message));
			page.on('request', (r) => { if (r.url().includes('/de/aufgabe/seite/')) { requests.push(r.url()); } });
			await page.goto(base + '/de/aufgabe/', { waitUntil: 'networkidle' });
			assert.equal(await page.locator('[data-katalog-eintraege] li').count(), 200, 'Verzeichnis: erster Block');
			assert.equal(await page.locator('[data-katalog-navi]').isHidden(), true, 'Verzeichnis: Pager verborgen');
			await scrollEnd(page);
			await page.waitForFunction(() => document.querySelectorAll('[data-katalog-eintraege] li').length > 200);
			assert.equal(await page.locator('[data-katalog-eintraege] li').count(), 400, 'Verzeichnis: zweiter Block');
			assert.equal(requests.length, 1, 'Verzeichnis: eine Anfrage');
			assert.match(requests[0], /\/de\/aufgabe\/seite\/2\/$/, 'Verzeichnis: Seite 2');
			assert.equal(page.url(), base + '/de/aufgabe/', 'Verzeichnis: Adresse bleibt');
			assert.deepEqual(errors, [], 'Verzeichnis: JavaScript-Fehler');
			await ctx.close();
			console.log('Aufgabenverzeichnis ok');
		}

		/* No JavaScript keeps the server page and the pager; the deed index
		   page 1 shows its server list again. */
		{
			const ctx = await context(browser, { javaScriptEnabled: false });
			const page = await ctx.newPage();
			await page.goto(base + '/de/aufgabe/', { waitUntil: 'domcontentloaded' });
			assert.equal(await page.locator('[data-katalog-eintraege] li').count(), 200, 'Ohne JS: Liste');
			assert.equal(await page.locator('[data-katalog-navi]').isVisible(), true, 'Ohne JS: Pager');
			await page.goto(base + '/de/tat/', { waitUntil: 'domcontentloaded' });
			assert.equal(await page.locator('#taten-bisher .katalog-liste li').count(), 200, 'Ohne JS: Tatenliste');
			assert.equal(await page.locator('#taten-bisher').isVisible(), true, 'Ohne JS: Tatenliste sichtbar');
			await ctx.close();
			console.log('Ohne JavaScript ok');
		}

		/* The deed index with JavaScript keeps its filter and hides the server
		   list, without a second loading controller. */
		{
			const ctx = await context(browser), page = await ctx.newPage();
			await page.goto(base + '/de/tat/', { waitUntil: 'networkidle' });
			await page.waitForSelector('#taten-index .filter-ui');
			assert.equal(await page.locator('#taten-bisher').isHidden(), true, 'Tatenindex: Serverliste verborgen');
			assert.equal(await page.locator('.katalog-nachladen').count(), 0, 'Tatenindex: kein zweiter Lader');
			await ctx.close();
			console.log('Tatenindex ok');
		}

		/* Return from a detail page after two appends: the history entry carries
		   the loaded depth and the scroll position, not the address. */
		{
			const ctx = await context(browser), page = await ctx.newPage();
			await page.goto(base + '/de/reittier/', { waitUntil: 'networkidle' });
			await ready(page);
			await scrollEnd(page); await page.waitForTimeout(700);
			await scrollEnd(page); await page.waitForTimeout(700);
			assert.equal(await page.locator('[data-filter-results] tbody tr').count(), 90, 'Zurück: 90 Zeilen vor dem Öffnen');
			const row = page.locator('[data-filter-results] tbody tr').nth(74);
			await row.scrollIntoViewIfNeeded(); await page.waitForTimeout(150);
			const y = await page.evaluate(() => window.scrollY);
			await row.locator('a[href]').first().click();
			await page.waitForLoadState('networkidle');
			await page.goBack({ waitUntil: 'networkidle' });
			await ready(page);
			await page.waitForFunction(() => document.querySelectorAll('[data-filter-results] tbody tr').length >= 90);
			assert.equal(await page.locator('[data-filter-results] tbody tr').count(), 90, 'Zurück: Zeilen wieder da');
			assert.ok(Math.abs(await page.evaluate(() => window.scrollY) - y) <= 8, 'Zurück: Scrollposition');
			assert.equal(page.url().includes('page='), false, 'Zurück: Adresse bleibt die erste Seite');
			await ctx.close();
			console.log('Zurück/Scrollen Serverliste ok');
		}

		/* A filter change stays an ordinary history entry: back returns to the
		   appended list with its rows and its position. */
		{
			const ctx = await context(browser), page = await ctx.newPage();
			await page.goto(base + '/de/reittier/', { waitUntil: 'networkidle' });
			await ready(page);
			await scrollEnd(page); await page.waitForTimeout(700);
			await scrollEnd(page); await page.waitForTimeout(700);
			assert.equal(await page.locator('[data-filter-results] tbody tr').count(), 90, 'Filterverlauf: 90 Zeilen');
			await page.evaluate(() => window.scrollTo(0, 0)); await page.waitForTimeout(300);
			await page.locator('.filter-panel input[type=checkbox]').first().check();
			await page.waitForTimeout(800);
			assert.equal(page.url().includes('art%5B%5D'), true, 'Filterverlauf: Filter in der Adresse');
			await page.goBack({ waitUntil: 'networkidle' });
			await page.waitForFunction(() => document.querySelectorAll('[data-filter-results] tbody tr').length >= 90);
			assert.equal(await page.locator('[data-filter-results] tbody tr').count(), 90, 'Filterverlauf: Zeilen wieder da');
			assert.ok(await page.evaluate(() => window.scrollY) <= 8, 'Filterverlauf: Position oben');
			assert.equal(page.url().includes('art%5B%5D'), false, 'Filterverlauf: Filter wieder weg');
			await ctx.close();
			console.log('Filterverlauf mit Anhang ok');
		}

		/* The client list restores its block count without a request. */
		{
			const ctx = await context(browser), page = await ctx.newPage();
			await page.goto(base + '/de/set/', { waitUntil: 'networkidle' });
			await page.waitForFunction(() => document.querySelector('[data-set-browser]')?.dataset.setMounted === '1');
			await page.locator('.filter-more').click(); await page.waitForTimeout(400);
			await page.locator('.filter-more').click(); await page.waitForTimeout(400);
			assert.equal(await page.locator('.filter-ui li.mql-row').count(), 90, 'Zurück Sets: 90 Zeilen');
			const row = page.locator('.filter-ui li.mql-row').nth(74);
			await row.scrollIntoViewIfNeeded(); await page.waitForTimeout(150);
			const y = await page.evaluate(() => window.scrollY);
			await row.locator('a[href]').first().click();
			await page.waitForLoadState('networkidle');
			await page.goBack({ waitUntil: 'networkidle' });
			await page.waitForFunction(() => document.querySelector('[data-set-browser]')?.dataset.setMounted === '1');
			await page.waitForFunction(() => document.querySelectorAll('.filter-ui li.mql-row').length >= 90);
			assert.equal(await page.locator('.filter-ui li.mql-row').count(), 90, 'Zurück Sets: Zeilen wieder da');
			assert.ok(Math.abs(await page.evaluate(() => window.scrollY) - y) <= 8, 'Zurück Sets: Scrollposition');
			await ctx.close();
			console.log('Zurück/Scrollen Sets ok');
		}

		/* A plain alphabetical index rebuilds its appended server pages. */
		{
			const ctx = await context(browser), page = await ctx.newPage();
			await page.goto(base + '/de/aufgabe/', { waitUntil: 'networkidle' });
			await scrollEnd(page); await page.waitForTimeout(800);
			await scrollEnd(page); await page.waitForTimeout(800);
			assert.equal(await page.locator('[data-katalog-eintraege] li').count(), 600, 'Zurück Verzeichnis: 600 Zeilen');
			const row = page.locator('[data-katalog-eintraege] li').nth(450);
			await row.scrollIntoViewIfNeeded(); await page.waitForTimeout(150);
			const y = await page.evaluate(() => window.scrollY);
			await row.locator('a[href]').first().click();
			await page.waitForLoadState('networkidle');
			await page.goBack({ waitUntil: 'networkidle' });
			await page.waitForFunction(() => document.querySelectorAll('[data-katalog-eintraege] li').length >= 600);
			assert.equal(await page.locator('[data-katalog-eintraege] li').count(), 600, 'Zurück Verzeichnis: Zeilen wieder da');
			assert.ok(Math.abs(await page.evaluate(() => window.scrollY) - y) <= 8, 'Zurück Verzeichnis: Scrollposition');
			await ctx.close();
			console.log('Zurück/Scrollen Verzeichnis ok');
		}

		/* DE/EN/FR and the phone: no horizontal overflow on both controls. */
		for (const [lang, path] of [['de', '/de/reittier/'], ['en', '/en/mount/'], ['fr', '/fr/monture/']]) {
			const ctx = await context(browser, { viewport: { width: 390, height: 844 } }), page = await ctx.newPage();
			await page.goto(base + path, { waitUntil: 'networkidle' });
			await ready(page);
			assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, lang + ': Mobilbreite');
			assert.equal(await page.locator('.filter-more').isVisible(), true, lang + ': Knopf mobil');
			const box = await page.locator('.filter-more').boundingBox();
			assert.ok(box && box.height >= 44, lang + ': Knopfhöhe mobil');
			await ctx.close();
		}
		console.log('DE/EN/FR mobil ok');
	} finally {
		await browser.close();
	}
})().catch((error) => { console.error(error); process.exitCode = 1; });
