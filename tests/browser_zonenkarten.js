'use strict';
/* Map overview for territories without one own map tile (15.12.2026):
 * evidenced single maps get an image card; multi-map territories render without
 * an empty image area and link their sub-maps from the schema-2 area tree.
 *
 *   node tests/browser_zonenkarten.js [http://127.0.0.1:8817]
 */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');
const root = path.resolve(__dirname, '..');
const shots = path.join(process.env.HOME || '/tmp', '.cache', 'llb-area-screenshots');
fs.mkdirSync(shots, { recursive: true });

const SP = {
	de: {
		map: 'karte',
		zone: 'Ackerland', zoneLink: 268448419, zoneMaps: [268448416, 268448419, 268448422, 268448941],
		east: 'Rohan - Ost-Emnet', west: 'Rohan - West-Emnet',
		eastMaps: [268448407, 268448410, 268448413, 268448416, 268448419, 268448422, 268448916, 268448941],
		westMaps: [268449746, 268449752, 268449758, 268449755, 268449749, 268449767, 268449761],
		ownMap: 'Großer Fluss',
	},
	en: {
		map: 'map',
		zone: 'Croftlands', zoneLink: 268448419, zoneMaps: [268448416, 268448419, 268448422, 268448941],
		east: 'Rohan - Eastemnet', west: 'Rohan - Westemnet',
		eastMaps: [268448407, 268448410, 268448413, 268448416, 268448419, 268448422, 268448916, 268448941],
		westMaps: [268449746, 268449752, 268449758, 268449755, 268449749, 268449767, 268449761],
		ownMap: 'Great River',
	},
	fr: {
		map: 'carte',
		zone: 'Les Crofts', zoneLink: 268448419, zoneMaps: [268448416, 268448419, 268448422, 268448941],
		east: 'Rohan – Estemnet', west: 'Rohan – Ouestemnet',
		eastMaps: [268448407, 268448410, 268448413, 268448416, 268448419, 268448422, 268448916, 268448941],
		westMaps: [268449746, 268449752, 268449758, 268449755, 268449749, 268449767, 268449761],
		ownMap: 'Grand Fleuve',
	},
};

async function waitOverview(page) {
	await page.waitForFunction(() => document.querySelectorAll('.landschaft-kachel').length > 20
		&& !document.querySelector('main').classList.contains('karte-laedt'), null, { timeout: 60000 });
	await page.waitForTimeout(800);
}

function card(page, name) {
	return page.locator('.landschaft-mit-orten').filter({
		has: page.locator('.landschaft-kachel strong', { hasText: new RegExp('^' + name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '$') }),
	}).first();
}

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	const errors = [];
	try {
		for (const lang of ['de', 'en', 'fr']) {
			const sp = SP[lang];
			const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
			const page = await context.newPage();
			const konsole = [];
			page.on('pageerror', error => konsole.push(String(error)));
			page.on('console', message => {
				if (message.type() === 'error' && !/googletagmanager|goatcounter|Failed to load resource/.test(message.text())) {
					konsole.push(message.text());
				}
			});
			await page.goto(`${base}/${lang}/${sp.map}/`, { waitUntil: 'domcontentloaded' });
			await waitOverview(page);

			// No empty image slot remains; every card has an image or is a
			// deliberately image-less multi-map territory card.
			const summary = await page.evaluate(() => {
				const cards = [...document.querySelectorAll('.landschaft-mit-orten')];
				return {
					total: cards.length,
					empty: document.querySelectorAll('.landschaft-bild-leer').length,
					withoutImage: cards.filter(k => k.querySelector('.landschaft-kachel.ohne-bild')).length,
					bad: cards.filter(k => {
						const button = k.querySelector('.landschaft-kachel');
						const image = button.querySelector('img');
						const marked = button.classList.contains('ohne-bild');
						if (marked) {
							return !!image || !!button.querySelector('.landschaft-bild-leer')
								|| !k.querySelector('.landschaft-untergebiete a');
						}
						return !image;
					}).map(k => k.querySelector('strong')?.textContent || '?'),
				};
			});
			assert.equal(summary.empty, 0, lang + ': leere Bildfläche in der Übersicht');
			assert.equal(summary.withoutImage, 12, lang + ': Zahl der Mehrkarten-Territorien verändert');
			assert.deepEqual(summary.bad, [], lang + ': Kacheldarstellung fehlerhaft');

			const zoneCard = card(page, sp.zone);
			assert.equal(await zoneCard.locator('.landschaft-kachel.ohne-bild').count(), 1, lang + ': Territoriumskarte nicht bildlos');
			assert.equal(await zoneCard.locator('.landschaft-bild-leer').count(), 0, lang + ': leere Bildfläche');
			const zoneMaps = await zoneCard.locator('.landschaft-untergebiete a').evaluateAll(
				links => links.map(link => Number(link.dataset.karte)));
			for (const id of sp.zoneMaps) {
				assert.ok(zoneMaps.includes(id), `${lang}: Unterkarte ${id} fehlt an ${sp.zone}`);
			}
			const eastMaps = await card(page, sp.east).locator('.landschaft-untergebiete a').evaluateAll(
				links => links.map(link => Number(link.dataset.karte)));
			for (const id of sp.eastMaps) {
				assert.ok(eastMaps.includes(id), `${lang}: Ost-Emnet-Unterkarte ${id} fehlt`);
			}
			const westMaps = await card(page, sp.west).locator('.landschaft-untergebiete a').evaluateAll(
				links => links.map(link => Number(link.dataset.karte)));
			for (const id of sp.westMaps) {
				assert.ok(westMaps.includes(id), `${lang}: West-Emnet-Unterkarte ${id} fehlt`);
			}
			// Regions with an evidenced own map keep their image card.
			assert.equal(await page.locator(`.landschaft-kachel[data-karte="268437634"]:not(.ohne-bild) img`).count() > 0, true,
				lang + ': Nordhöhen-Karte fehlt');
			assert.equal(await page.locator(`.landschaft-kachel[data-karte="268447390"]:not(.ohne-bild) img`).count() > 0, true,
				lang + ': Großer Fluss fehlt');
			assert.equal(await page.locator(`.landschaft-kachel[data-karte="268455274"]:not(.ohne-bild) img`).count() > 0, true,
				lang + ': Heledhris-Karte fehlt');

			// A sub-area link opens its existing map, not the image-less zone shell.
			await zoneCard.locator(`a[data-karte="${sp.zoneLink}"]`).click();
			await page.waitForFunction(id => document.getElementById('welt')?.getAttribute('data-karte') === String(id),
				sp.zoneLink, { timeout: 30000 });
			await page.waitForTimeout(300);
			assert.equal(await page.locator('#welt').getAttribute('data-karte'), String(sp.zoneLink));
			assert.deepEqual(konsole, [], lang + ': JS-Fehler: ' + konsole.join(' | '));
			await context.close();
		}

		// Layout and screenshots: DE/EN/FR, light/dark, desktop/mobile.
		for (const lang of ['de', 'en', 'fr']) {
			for (const design of ['light', 'dark']) {
				for (const width of [1280, 390]) {
					const context = await browser.newContext({ viewport: { width, height: width > 700 ? 900 : 844 } });
					const page = await context.newPage();
					await page.addInitScript((theme) => {
						try { localStorage.setItem('mql.theme', theme); } catch (e) {}
					}, design);
					await page.goto(`${base}/${lang}/${SP[lang].map}/`, { waitUntil: 'domcontentloaded' });
					await waitOverview(page);
					const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
					assert.equal(overflow, false, `${lang}/${design}/${width}: horizontaler Überlauf`);
					await page.screenshot({ path: path.join(shots, `zonen-${lang}-${design}-${width}.png`), fullPage: false });
					await context.close();
				}
			}
		}
		console.log('Zonenkarten: DE/EN/FR, Alias-Karten, Unterkarten-Links und Layout hell/dunkel/mobil ok');
	} finally {
		await browser.close();
		if (errors.length) { console.error(errors.join('\n')); }
	}
})().catch(error => { console.error(error); process.exitCode = 1; });
