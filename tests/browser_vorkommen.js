'use strict';
/* Vorkommen: list filters and a detail page with stacked maps.
 *
 *   node tests/browser_vorkommen.js http://127.0.0.1:8817
 */
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');
const SEITE = { de: 'vorkommen', en: 'resources', fr: 'ressources' };
const SUCHE = { de: 'Eichen', en: 'Oak', fr: 'Chêne' };
const SUCHSEITE = { de: 'suche', en: 'search', fr: 'recherche' };
const VOLLNAME = { de: 'Eichenzweige', en: 'Oak Branches', fr: 'Branches de chêne' };

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		for (const [lang, pfad] of Object.entries(SEITE)) {
			const context = await browser.newContext({ viewport: { width: 1400, height: 1100 } });
			const page = await context.newPage();
			const fehler = [];
			page.on('pageerror', (e) => fehler.push(lang + ': ' + e.message));

			await page.goto(`${base}/${lang}/${pfad}/`, { waitUntil: 'domcontentloaded' });
			await page.waitForSelector('.llb-tabelle tbody tr', { timeout: 20000 });
			const zeilen = await page.locator('.llb-tabelle tbody tr').count();
			assert.equal(zeilen, 30, 'erste Seite zeigt 30 Vorkommen: ' + lang);
			assert.ok(await page.locator('input[name="profession[]"]').count() > 0,
				'Berufsfilter fehlt: ' + lang);
			assert.ok(await page.locator('input[name="tier[]"]').count() > 0,
				'Stufenfilter fehlt: ' + lang);

			await page.goto(`${base}/${lang}/${pfad}/?q=` + encodeURIComponent(SUCHE[lang]), { waitUntil: 'domcontentloaded' });
			await page.waitForSelector('.llb-tabelle tbody tr', { timeout: 20000 });
			const text = await page.locator('.llb-tabelle tbody').innerText();
			assert.match(text, new RegExp(SUCHE[lang], 'i'), 'Suche nach ' + SUCHE[lang] + ': ' + lang);
			const listenPruefung = async (breite) => {
				const liste = await context.newPage();
				await liste.setViewportSize({ width: breite, height: 900 });
				await liste.goto(`${base}/${lang}/${pfad}/`, { waitUntil: 'domcontentloaded' });
				await liste.waitForSelector('.vorkommen-tabelle tbody tr', { timeout: 20000 });
				const layout = await liste.evaluate(() => {
					const table = document.querySelector('.vorkommen-tabelle');
					const row = table.querySelector('tbody tr');
					const name = row.querySelector('.gs-name');
					const meta = row.querySelector('.vorkommen-meta');
					const cells = [...row.cells].map((cell) => {
						const rect = cell.getBoundingClientRect();
						return { left: rect.left, right: rect.right, display: getComputedStyle(cell).display };
					});
					const textRect = name.getBoundingClientRect();
					return {
						viewport: document.documentElement.clientWidth,
						scroll: document.documentElement.scrollWidth,
						name: { left: textRect.left, right: textRect.right, height: textRect.height },
						meta: { display: getComputedStyle(meta).display, text: meta.innerText },
						cells
					};
				});
				assert.ok(layout.scroll <= layout.viewport + 1,
					`${breite}px: horizontales Überlaufen (${layout.scroll}/${layout.viewport})`);
				if (breite <= 700) {
					assert.equal(layout.cells[1].display, 'none', 'Berufsspalte auf Mobil verborgen');
					assert.equal(layout.cells[2].display, 'none', 'Stufenspalte auf Mobil verborgen');
					assert.equal(layout.cells[4].display, 'none', 'Kartenspalte auf Mobil verborgen');
					assert.equal(layout.meta.display, 'block', 'Mobil-Metazeile sichtbar');
					assert.ok(layout.meta.text.length > 0, 'Mobil-Metazeile enthält Beruf, Stufe und Kartenanzahl');
					assert.ok(layout.name.right <= layout.viewport, 'Name bleibt im sichtbaren Bereich');
				} else {
					assert.notEqual(layout.cells[1].display, 'none', 'Berufsspalte auf Desktop sichtbar');
					assert.notEqual(layout.cells[2].display, 'none', 'Stufenspalte auf Desktop sichtbar');
					assert.notEqual(layout.cells[4].display, 'none', 'Kartenspalte auf Desktop sichtbar');
					assert.equal(layout.meta.display, 'none', 'Mobil-Metazeile auf Desktop verborgen');
				}
				await liste.close();
			};
			await listenPruefung(390);
			await listenPruefung(1280);

			// The central search leads to the resource page under the language
			// segment; /en/vorkommen/ and /fr/vorkommen/ answer 404.
			await page.goto(`${base}/${lang}/${SUCHSEITE[lang]}/?q=` + encodeURIComponent(VOLLNAME[lang]),
				{ waitUntil: 'domcontentloaded' });
			await page.waitForFunction((ziel) => [...document.querySelectorAll('a')]
				.some((a) => {
					const href = a.getAttribute('href') || '';
					return href.startsWith(ziel) && /[0-9A-F]{8}\/$/.test(href);
				}), `/${lang}/${pfad}/`, { timeout: 20000 });
			const treffer = await page.locator(`a[href^="/${lang}/${pfad}/"]`)
				.evaluateAll((links) => links.map((a) => a.getAttribute('href')).find((href) =>
					/[0-9A-F]{8}\/$/.test(href)));
			assert.match(treffer, new RegExp('^/' + lang + '/' + pfad + '/[0-9A-F]{8}/$'),
				'Suchtreffer zeigt auf die Vorkommen-Seite: ' + lang);

			await page.goto(`${base}/${lang}/${pfad}/7002E9FD/`, { waitUntil: 'domcontentloaded' });
			await page.waitForSelector('[data-vorkommen-karte]', { timeout: 20000 });
			const karten = await page.locator('[data-vorkommen-karte]').count();
			assert.equal(karten, 13, 'Eichenzweige hat 13 Karten: ' + lang);
			const bild = page.locator('[data-vorkommen-karte] img').first();
			await page.waitForFunction(() => {
				const img = document.querySelector('[data-vorkommen-karte] img');
				return img && img.complete && img.naturalWidth > 0;
			}, null, { timeout: 20000 });
			const spiel = await bild.getAttribute('src');
			assert.match(spiel, /\/karten\//);
			await page.locator('[data-vorkommen-art="gelaende"]').click();
			await page.waitForFunction((alt) => {
				const img = document.querySelector('[data-vorkommen-karte] img');
				return img && img.getAttribute('src') !== alt;
			}, spiel, { timeout: 10000 });
			const gelaende = await bild.getAttribute('src');
			assert.match(gelaende, /\/gelaende\/[^/]+\/gross\/[0-9A-F]+\.webp$/);
			const pixels = await page.evaluate(() => {
				const canvas = document.querySelector('[data-vorkommen-karte] canvas');
				if (!canvas) { return 0; }
				const data = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height).data;
				let count = 0;
				for (let i = 3; i < data.length; i += 4) { if (data[i]) { count += 1; } }
				return count;
			});
			assert.ok(pixels > 1000, 'keine Vorkommen auf der Karte gezeichnet: ' + lang);

			assert.deepEqual(fehler, [], 'JavaScript-Fehler: ' + fehler.join('; '));
			await context.close();
			console.log('vorkommen check passed:', lang);
		}
	} finally {
		await browser.close();
	}
	console.log('vorkommen browser check passed');
})().catch((e) => { console.error(e); process.exit(1); });
