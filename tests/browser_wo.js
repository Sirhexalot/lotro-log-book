'use strict';
/* Places: the component on the detail pages, in a source and on the map.
 *
 * One rule everywhere: exactly one place is a block, two or more are the
 * picker. An item's vendor source carries the same component under its row,
 * because "where do I get this?" is answered there. A recipe's short source
 * list keeps its compact "Wo" without a map - a recipe can name a dozen
 * sources, and a map per source would take over its page.
 *
 *   node tests/browser_wo.js http://127.0.0.1:8817
 */
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');

async function open(page, path) {
	await page.goto(base + path, { waitUntil: 'domcontentloaded' });
	await page.waitForTimeout(1200);
}

/** Rows of the compact source list: name, coordinates, both actions. */
const leseQuelle = (root) => root.evaluateAll((lis) => lis.map((li) => {
	const metas = [...li.querySelectorAll('.wo-ort-meta')].map((m) => m.textContent.trim());
	return {
		name: li.querySelector('.wo-ort-name').textContent.replace(/\s+/g, ' ').trim(),
		coords: metas.length ? metas[metas.length - 1] : '',
		hrefs: [...li.querySelectorAll('.wo-ort-aktionen a')].map((a) => a.getAttribute('href')),
	};
}));

/** Rows of the place picker on a detail page. */
const leseZeilen = (root) => root.evaluateAll((lis) => lis.map((li) => {
	const metas = [...li.querySelectorAll('.ort-meta')].map((m) => m.textContent.trim());
	return {
		name: li.querySelector('.ort-name').textContent.replace(/\s+/g, ' ').trim(),
		coords: metas.length ? metas[metas.length - 1] : '',
		hrefs: [...li.querySelectorAll('.ort-aktionen a')].map((a) => a.getAttribute('href')),
	};
}));

(async () => {
	const browser = await chromium.launch();
	try {
		const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
		await context.route(/googletagmanager|google-analytics|goatcounter|gc\.zgo\.at/, (r) => r.abort());
		const page = await context.newPage();
		const fehler = [];
		page.on('pageerror', (e) => fehler.push(e.message));

		/* A filtered source list never carries "Wo": hundreds of vendors behind
		   a filter would repeat it in every row. */
		await open(page, '/de/gegenstand/700005D1/');
		const gefiltert = page.locator('[data-vendor-filter-group]');
		assert.equal(await gefiltert.count(), 1, 'Gefilterte Händlergruppe fehlt');
		assert.equal(await gefiltert.locator('.wo-liste').count(), 0,
			'"Wo" in einer gefilterten Quellenliste');

		/* Exactly one place belongs into the page overview: the description
		   spans the width, the values stand left, the place right. The source
		   row only names the vendor, so the map is not shown twice. */
		await open(page, '/de/gegenstand/7000ABAF/');
		const paar = page.locator('.entity-detail-place-pair').first();
		assert.ok(await paar.count(), 'Einzelner Ort ohne Übersichts-Paar');
		const eineQuelle = paar.locator('.entity-detail-place .llb-ort').first();
		assert.ok(await eineQuelle.count(), 'Händlerquelle ohne Ortsblock');
		assert.equal(await eineQuelle.locator('.llb-ort-wahl').count(), 0,
			'Einzelner Ort als Ortswahl');
		assert.equal(await eineQuelle.locator('.llb-karte').count(), 1, 'Ortsblock ohne Karte');
		assert.ok(await eineQuelle.locator('.llb-karte-pin').count(), 'Ortsblock ohne Pin');
		const eineAktion = await eineQuelle.locator('.llb-aktionen a').first().getAttribute('href');
		assert.match(eineAktion, /haendler=/, 'Ortsblock ohne Kartenlink');
		assert.equal(await page.locator('#item-tab-woher .mql-row-detail .llb-ort').count(), 0,
			'Ort zusätzlich unter der Quellenzeile');
		const stats = await paar.locator('.entity-detail-stats').boundingBox();
		const ort = await paar.locator('.entity-detail-place').boundingBox();
		assert.ok(stats && ort && stats.x + stats.width <= ort.x + 1, 'Werte stehen nicht links vom Ort');

		/* Several places of one vendor are the picker, and a row switches the
		   map - the same component as on the vendor page. */
		await open(page, '/de/gegenstand/70074B81/');
		const ortsWahl = page.locator('#item-tab-woher .mql-row-detail .llb-ort-wahl').first();
		assert.ok(await ortsWahl.count(), 'Mehrere Händlerorte ohne Ortswahl');
		assert.ok(await ortsWahl.locator('.llb-karte').count(), 'Ortswahl ohne Karte');
		const wahlBild = ortsWahl.locator('[data-ort-bild]');
		const wahlReihen = ortsWahl.locator('button.ort-zeile');
		if (await wahlReihen.count() > 1) {
			// Two places may share one map image, so the switched row is the
			// signal, not the file name; the pin moves with it.
			const pinVorher = await ortsWahl.locator('[data-ort-pin]').first().getAttribute('style');
			await wahlReihen.nth(1).click();
			await page.waitForTimeout(300);
			assert.equal(await wahlReihen.nth(1).evaluate(
				(knopf) => knopf.closest('li').classList.contains('ist-aktiv')), true,
				'Ortswahl in der Quelle markiert die gewählte Zeile nicht');
			assert.notEqual(await ortsWahl.locator('[data-ort-pin]').first().getAttribute('style'),
				pinVorher, 'Ortswahl in der Quelle setzt den Pin nicht um');
		}

		/* An item whose single vendor stands in a room opens that room, marks
		   the vendor and offers the way back to its surrounding area. The
		   vendor id is numeric, so this also guards the hex-key lookup. */
		await open(page, '/de/gegenstand/70000D75/');
		const innenOrt = page.locator('.entity-detail-place .llb-ort .llb-karte').first();
		assert.ok(await innenOrt.count(), 'Innenort ohne Kartenbild');
		const innenHref = await page.locator('.entity-detail-place .katalog-ortlink').first().getAttribute('href');
		assert.match(innenHref, /innenkarte=\d+/, 'Innenort ohne Innenkarte');
		assert.match(innenHref, /haendler=70000002/, 'Innenort ohne markierten Händler');
		await page.goto(base + innenHref, { waitUntil: 'networkidle' });
		await page.waitForTimeout(1500);
		assert.equal(await page.locator('.innenkarte-haendlerpunkt.ausgewaehlt').count(), 1,
			'Händler in der Innenkarte nicht markiert');
		assert.equal(await page.locator('a').filter({ hasText: /Karte der Umgebung/ }).count(), 1,
			'Innenkarte ohne Weg zur Umgebung');

		/* The vendor side of the same rule: one place, no tab bar; its details
		   stand left, the place right, the stock follows full width. */
		await open(page, '/de/haendler/70000002/');
		assert.equal(await page.locator('.llb-reiter').count(), 0, 'Einzelner Ort mit Reiterleiste');
		const vendorPaar = page.locator('.vendor-overview').first();
		assert.ok(await vendorPaar.count(), 'Händler ohne Übersichts-Paar');
		const vendorFakten = await vendorPaar.locator('.entity-detail-stats').boundingBox();
		const vendorOrt = await vendorPaar.locator('.entity-detail-place').boundingBox();
		assert.ok(vendorFakten && vendorOrt && vendorFakten.x + vendorFakten.width <= vendorOrt.x + 1,
			'Händlerangaben stehen nicht links vom Standort');
		assert.equal(await page.locator('.llb-ort-wahl').count(), 0, 'Einzelner Händlerort als Ortswahl');

		/* A recipe's short source list stays compact: no map of its own. */
		await open(page, '/de/rezept/7001C145/');
		await page.waitForSelector('.wo-liste', { state: 'attached' });
		const rezeptWo = page.locator('.wo-liste:visible').filter({ has: page.locator('a[href*="haendler="]') }).first();
		await rezeptWo.locator('summary').click();
		const rezeptOrte = await leseQuelle(rezeptWo.locator('li.wo-ort'));
		assert.ok(rezeptOrte.length > 0, 'Kurze Rezeptquelle ohne Standort');
		assert.ok(rezeptOrte.every((ort) => ort.hrefs.some((href) => href && href.includes('haendler='))),
			'Händlerstandort ohne Kartenlink');
		assert.equal(await rezeptWo.locator('.llb-karte').count(), 0, 'Karte in einer Rezeptquelle');

		/* The same place as the vendor page: same coordinates, same actions. */
		const haendlerId = (rezeptOrte[0].hrefs.find((href) => href.includes('haendler=')).match(/haendler=([0-9A-F]+)/) || [])[1];
		assert.ok(haendlerId, 'Quelle ohne Händlerkennung');
		await open(page, '/de/haendler/' + haendlerId + '/');
		const woTab = page.locator('[data-reiter-knopf="wo"]');
		if (await woTab.count()) { await woTab.click(); await page.waitForTimeout(400); }
		const seite = await leseZeilen(page.locator('.llb-ort-wahl-liste li'));
		if (seite.length) {
			assert.ok(seite.some((ort) => ort.coords === rezeptOrte[0].coords),
				'Quellenliste und Händlerseite zeigen nicht denselben Ort');
		}

		/* Detail pages: one place is a block, several are the picker. */
		await open(page, '/de/auftraggeber/700757CF/');
		assert.equal(await page.locator('.llb-ort:not(.llb-ort-wahl)').count(), 1, 'Einzelner Ort ohne Block');
		assert.equal(await page.locator('.llb-ort-wahl').count(), 0, 'Einzelner Ort als Ortswahl');

		await open(page, '/de/auftraggeber/70062287/');
		assert.equal(await page.locator('.llb-ort-wahl').count(), 1, 'Mehrere Orte ohne Ortswahl');
		assert.ok(await page.locator('.llb-ort-wahl .llb-karte').count(), 'Ortswahl ohne Karte');

		await open(page, '/de/haendler/700563B1/');
		/* The vendor page starts on its goods; the places sit in the "Wo" tab. */
		await page.click('[data-reiter-knopf="wo"]');
		const bild = page.locator('[data-ort-bild]').first();
		if (await page.locator('.llb-ort-wahl-liste button.ort-zeile').count() > 1) {
			const vorher = await bild.getAttribute('src');
			await page.locator('.llb-ort-wahl-liste button.ort-zeile').nth(1).click();
			assert.notEqual(await bild.getAttribute('src'), vorher, 'Ortswahl schaltet die Karte nicht');
		}

		/* Landmark: one point on its map. */
		await open(page, '/de/landmarke/7005B460/');
		const landmarkLink = page.locator('.llb-aktionen a').filter({ hasText: /Karte/ }).first();
		const landmarkHref = await landmarkLink.getAttribute('href');
		assert.match(landmarkHref, /[?&]punkt=/);
		assert.match(landmarkHref, /[?&]vorkarte=/);
		await page.goto(base + landmarkHref, { waitUntil: 'networkidle' });
		await page.waitForTimeout(1000);
		assert.equal(await page.locator('.ortspunkt').count(), 1, 'Landmarkenpunkt fehlt');
		assert.ok((await page.locator('.ortspunkt-label').innerText()).length > 0, 'Landmarkenpunkt ohne Name');

		/* Quest giver: the existing "show on map" now marks the giver. */
		await open(page, '/de/auftraggeber/70047E45/');
		const giverHref = await page.locator('.llb-aktionen a').filter({ hasText: /Karte/ }).first().getAttribute('href');
		assert.match(giverHref, /[?&]punkt=/);
		await page.goto(base + giverHref, { waitUntil: 'networkidle' });
		await page.waitForTimeout(1000);
		assert.equal(await page.locator('.ortspunkt').count(), 1, 'Auftraggeberpunkt fehlt');

		/* A plain map has no temporary point. */
		await page.goto(base + '/de/karte/#map-268437678', { waitUntil: 'networkidle' });
		await page.waitForTimeout(800);
		assert.equal(await page.locator('.ortspunkt').count(), 0, 'Punkt ohne punkt-Parameter');

		await page.setViewportSize({ width: 390, height: 844 });
		await open(page, '/de/gegenstand/7004A052/');
		assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false,
			'Quellenliste drückt die Seite mobil auseinander');

		assert.deepEqual(fehler, [], 'JavaScript-Fehler: ' + fehler.join(' | '));
		await context.close();
		console.log('Orte: Übersichts-Paar bei einem Ort, Ortswahl bei mehreren, Innenkarte, Rezeptquelle kompakt, Kartenpunkte ok');
	} finally {
		await browser.close();
	}
})().catch((error) => { console.error(error); process.exitCode = 1; });
