'use strict';
const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const base = process.argv[2] || 'http://127.0.0.1:8817';

(async () => {
	const browser = await chromium.launch();
	try {
		for (const [lang, startPath, progressPath] of [
			['de', 'de', 'de/spielstand'], ['en', 'en', 'en/progress'], ['fr', 'fr', 'fr/progression']
		]) {
			for (const imported of [false, true]) {
				const context = await browser.newContext({ viewport: { width: 390, height: 844 } });
				await context.route(/googletagmanager|google-analytics|goatcounter/, route => route.abort());
				if (imported) {
					await context.addInitScript(() => {
						if (localStorage.getItem('mql.charaktere') !== null) { return; }
						localStorage.setItem('mql.charaktere', JSON.stringify({
						aktiv: 'audit', liste: { audit: { key: 'audit', name: 'Testheld', server: 'Test',
							level: '10', klasse: 'Hunter', race: 'hobbit',
							quests: ['70000003', 'FAKEEPIC1', 'FAKECHAP2S'],
							deeds: ['700001DA'], rezepte: [], laufend: { FAKE0001: [
								[1, 0, 1, null], [1, 1, 1, null], [1, 2, 1, null],
								[1, 3, 0, null], [1, 4, 0, null]
							] }, handwerk: { WOODWORKER: [[1, 0, 1, 0, 1]] },
							ruf: [['7000A88C', 3, 28000]],
							importMeta: { quests: true, deeds: true, crafting: true, recipes: true } },
							partial: { key: 'partial', name: 'Teilimport', level: '20',
								deeds: [], importMeta: { quests: false, deeds: true, crafting: false } } }
						}));
					});
					const index = {
						quests: [['70000003', '1', 'Eriador'], ['70000006', '12', 'Eriador']],
						deeds: [['700001DA', '1', 'Eriador'], ['FAKE0001', '1', 'Eriador']],
						regionen: [['268437557', 'Eriador', 38, 24]],
						stufen: { WOODWORKER: 17 }
					};
					const advice = {
						deeds: [['FAKE0001', 'Almost done', [[1, [0, 1, 2, 3, 4]]]]],
						recipes: [['FAKE0002', 'Test recipe', 'WOODWORKER', 1, 5],
							['FAKE0003', 'Way too high', 'WOODWORKER', 1, 150]],
						reputation: { '7000A88C': { '3': 20000, '4': 30000 } }
					};
					const epic = {
						gruppen: [
							{ name: 'Band I', buecher: [{ name: 'Buch 1', kind: 'book',
								stationen: [0, 1, 2, 3], seiten: ['FAKECHRONIK'] }] },
							{ name: 'Vor dem Schatten', start: 1, buecher: [{ name: 'Buch 1', kind: 'book',
								stationen: [4], seiten: [] }] }
						],
						stationen: [
							{ id: 's0', kind: 'chapter', counts_progress: true, implies: [], members: ['FAKEEPIC1'] },
							{ id: 's1', kind: 'chapter', counts_progress: true, implies: [0],
								members: ['FAKECHAP2G', 'FAKECHAP2S', 'FAKECHAP2S2'] },
							{ id: 's2', kind: 'chapter', counts_progress: true, implies: [0, 1], members: ['FAKECHAP3'] },
							{ id: 's3', kind: 'chapter', counts_progress: true, implies: [0, 1, 2], members: ['FAKECHAP4'] },
							{ id: 's4', kind: 'chapter', counts_progress: true, implies: [], members: ['FAKESTART'] }
						],
						quests: {
							FAKEEPIC1: { i: 'FAKEEPIC1', n: 'Buch 1, Kapitel 1: Epic recommendation' },
							FAKECHAP2G: { i: 'FAKECHAP2G', n: 'Buch 1, Kapitel 2: Next chapter (Gruppe)' },
							FAKECHAP2S: { i: 'FAKECHAP2S', n: 'Buch 1, Kapitel 2: Next chapter (Solo)' },
							FAKECHAP2S2: { i: 'FAKECHAP2S2', n: 'Buch 1, Kapitel 2: Next chapter (Solo)' },
							FAKECHAP3: { i: 'FAKECHAP3', n: 'Buch 1, Kapitel 3: Later chapter' },
							FAKECHAP4: { i: 'FAKECHAP4', n: 'Buch 1, Kapitel 4: Even later' },
							FAKECHRONIK: { i: 'FAKECHRONIK', n: 'Chronik: Not a chapter' },
							FAKESTART: { i: 'FAKESTART', n: 'Buch 1, Kapitel 1: Start' }
						}
					};
					await context.route('**/fortschritt-index-*.js', route => route.fulfill({
						contentType: 'application/javascript', body: 'window.MQL_DASHBOARD_INDEX=' + JSON.stringify(index) + ';'
					}));
					await context.route('**/fortschritt-empfehlungen-*.js', route => route.fulfill({
						contentType: 'application/javascript', body: 'window.MQL_DASHBOARD_EMPFEHLUNGEN=' + JSON.stringify(advice) + ';'
					}));
					await context.route('**/landmarken-karte/index-*.js', route => route.fulfill({
						contentType: 'application/javascript',
						body: 'window.MQL_LANDMARKEN_FORTSCHRITT = {"1":[["quests","70000003",0,0,true]]};'
					}));
					await context.route('**/epik-*.js', route => {
						// The chapter module is real code, not the generated epic data.
						if (/epik-kapitel\.js/.test(route.request().url())) { return route.continue(); }
						return route.fulfill({
							contentType: 'application/javascript', body: 'window.MQL_EPIK_DATEN=' + JSON.stringify(epic) + ';'
						});
					});
				}
				const page = await context.newPage();
				await page.goto(`${base}/${startPath}/`, { waitUntil: 'domcontentloaded' });
				assert.equal(await page.locator('#start-suche').isVisible(), true);
				assert.equal(await page.locator('[data-start-karte]').isVisible(), true);
				assert.equal(await page.locator('.zahlen-stand').count(), 1);
				assert.equal(await page.locator('footer .footer-stand').count(), 0);
				assert.ok(await page.locator('.familien').evaluate(el => el.nextElementSibling.matches('.zahlen')));
				await page.locator('.familien .bild img').scrollIntoViewIfNeeded();
				await page.locator('.familien .bild img').evaluate(img => img.decode());
				if (imported) {
					await page.waitForFunction(() => !document.querySelector('[data-start-persoenlich]').hidden);
					await page.locator('[data-start-landmarks]').waitFor();
					assert.equal(await page.locator('[data-start-standard]').isVisible(), false);
					assert.match(await page.locator('[data-start-quests]').textContent(), /3/);
					assert.equal(await page.locator('[data-start-landmarks]').textContent(), '1');
					assert.equal(await page.locator('[data-start-kacheln] .fortschritt-kachel:visible').count(), 4);
					await page.waitForFunction(() => !document.querySelector('[data-start-schritte]').hidden);
					assert.match(await page.locator('[data-start-schritte]').textContent(), /Later chapter/);
					await page.evaluate(() => {
						MQL_SPEICHER.setzeAktiv('partial');
						window.dispatchEvent(new Event('mql:charakter-gewechselt'));
					});
					assert.equal(await page.locator('[data-persoenlich-name]').textContent(), 'Teilimport');
					assert.equal(await page.locator('[data-start-kacheln] .fortschritt-kachel:visible').count(), 1, 'only a known zero is shown');
					assert.equal(await page.locator('[data-start-deeds]').textContent(), '0');
					assert.equal(await page.locator('[data-start-schritte]').isVisible(), false, 'previous character’s suggestions are cleared');
					await page.evaluate(() => {
						MQL_SPEICHER.setzeAktiv(null);
						window.dispatchEvent(new Event('mql:charakter-gewechselt'));
					});
					assert.equal(await page.locator('[data-start-standard]').isVisible(), true);
					assert.equal(await page.locator('[data-start-kacheln]').isVisible(), false);
					await page.evaluate(() => MQL_SPEICHER.setzeAktiv('audit'));
				} else {
					assert.equal(await page.locator('[data-start-standard]').isVisible(), true);
					assert.equal(await page.locator('[data-start-persoenlich]').isVisible(), false);
					assert.equal(await page.locator('[data-start-schritte]').isVisible(), false);
				}
				await page.goto(`${base}/${progressPath}/`, { waitUntil: 'domcontentloaded' });
				if (imported) {
					await page.waitForFunction(() => document.querySelector('[data-dashboard-inhalt]')?.textContent.includes('Testheld'));
					await page.waitForFunction(() => document.querySelector('[data-dashboard-inhalt]')?.textContent.includes('0–10'));
					assert.equal(await page.locator('[data-fortschritt-dashboard]').isVisible(), true);
					assert.equal(await page.locator('[data-dashboard-inhalt] .fortschritt-kachel').count(), 4);
					assert.equal(await page.locator('[data-fortschritt-karte] .fortschritt-region').count(), 1);
					assert.equal(await page.locator('[data-fortschritt-karte] .fortschritt-bild').isVisible(), false, 'list is the default');
					assert.match(await page.locator('[data-dashboard-inhalt] .fortschritt-kachel').first().textContent(),
						/(von|of|sur)\s*2/i, 'tile names the catalogue total');
					await page.locator('[data-ansicht="karte"]').click();
					assert.equal(await page.locator('[data-fortschritt-karte] .fortschritt-bild').isVisible(), true);
					assert.equal(await page.locator('[data-fortschritt-karte] .fortschritt-ring').count(), 1);
					await page.locator('[data-ansicht="liste"]').click();
					assert.equal(await page.locator('[data-fortschritt-karte] .fortschritt-region').isVisible(), true);
					assert.equal(await page.locator('[data-fortschritt-karte] .fortschritt-bild').isVisible(), false);
					await page.waitForFunction(() => document.querySelector('[data-dashboard-empfehlungen-inhalt]')?.textContent.includes('Later chapter'));
					const advice = await page.locator('[data-dashboard-empfehlungen-inhalt]').textContent();
					assert.match(advice, /Later chapter/);
					assert.match(advice, /Almost done/);
					// Chapter 2 is done through its solo variant; side content and the
					// separate start epic must not be suggested.
					assert.doesNotMatch(advice, /Not a chapter/);
					assert.doesNotMatch(advice, /: Start/);
					assert.match(advice, /2.{0,1}000/);
					assert.match(advice, /Test recipe/);
					assert.doesNotMatch(advice, /Way too high/, 'recipe above the character level is not suggested');
				} else {
					assert.equal(await page.locator('[data-fortschritt-dashboard]').isVisible(), false);
				}
				assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
				await page.setViewportSize({ width: 1280, height: 900 });
				assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
				await context.close();
				console.log(`${lang}: ${imported ? 'imported character' : 'no import'}, mobile and desktop OK`);
			}
		}
	} finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
