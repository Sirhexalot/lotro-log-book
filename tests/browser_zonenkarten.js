'use strict';
/* Map overview for multi-map territories (15.12.2026):
 * every geographic territory gets an evidenced cover image (its first
 * sub-map), keeps its explicit sub-map links and is marked as multi-map.
 * Theme-only Festival Grounds stays out of the geographic overview/tree.
 * Deed placements open the same count in the map list.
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
		map: 'karte', deedsMap: 'karte/taten',
		multi: 'Mehrere Karten · Unterkarten unten',
		zone: 'Ackerland', zoneCover: 268448416,
		zoneLink: 268448419, zoneMaps: [268448416, 268448419, 268448422, 268448941],
		east: 'Rohan - Ost-Emnet', eastCover: 268448407,
		west: 'Rohan - West-Emnet', westCover: 268449746,
		eastMaps: [268448407, 268448410, 268448413, 268448416, 268448419, 268448422, 268448916, 268448941],
		westMaps: [268449746, 268449752, 268449758, 268449755, 268449749, 268449767, 268449761, 268453893, 268453919],
		ownMap: 'Großer Fluss',
		deedRegion: 'Dunland', deedRegionCount: 88,
		deedArea: 'Nan Curunír', deedAreaCount: 10,
	},
	en: {
		map: 'map', deedsMap: 'map/deeds',
		multi: 'Multiple maps · sub-maps below',
		zone: 'Croftlands', zoneCover: 268448416,
		zoneLink: 268448419, zoneMaps: [268448416, 268448419, 268448422, 268448941],
		east: 'Rohan - Eastemnet', eastCover: 268448407,
		west: 'Rohan - Westemnet', westCover: 268449746,
		eastMaps: [268448407, 268448410, 268448413, 268448416, 268448419, 268448422, 268448916, 268448941],
		westMaps: [268449746, 268449752, 268449758, 268449755, 268449749, 268449767, 268449761, 268453893, 268453919],
		ownMap: 'Great River',
		deedRegion: 'Dunland', deedRegionCount: 88,
		deedArea: 'Nan Curunír', deedAreaCount: 10,
	},
	fr: {
		map: 'carte', deedsMap: 'carte/prouesses',
		multi: 'Plusieurs cartes · sous-cartes ci-dessous',
		zone: 'Les Crofts', zoneCover: 268448416,
		zoneLink: 268448419, zoneMaps: [268448416, 268448419, 268448422, 268448941],
		east: 'Rohan – Estemnet', eastCover: 268448407,
		west: 'Rohan – Ouestemnet', westCover: 268449746,
		eastMaps: [268448407, 268448410, 268448413, 268448416, 268448419, 268448422, 268448916, 268448941],
		westMaps: [268449746, 268449752, 268449758, 268449755, 268449749, 268449767, 268449761, 268453893, 268453919],
		ownMap: 'Grand Fleuve',
		deedRegion: 'Pays de Dun', deedRegionCount: 88,
		deedArea: 'Nan Curunír', deedAreaCount: 10,
	},
};

function treeFor(lang) {
	const text = fs.readFileSync(path.join(root, 'web', `areatree-${lang}.js`), 'utf8');
	const marker = 'window.MQL_AREATREE = ';
	return JSON.parse(text.slice(text.indexOf(marker) + marker.length).trim().replace(/;$/, ''));
}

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

async function mapCard(page, id) {
	return page.locator(`.landschaft-mit-orten:has(.landschaft-kachel[data-karte="${id}"])`).first();
}

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	const errors = [];
	try {
		for (const lang of ['de', 'en', 'fr']) {
			const sp = SP[lang];
			const tree = treeFor(lang);
			const excludedLabels = (tree.excluded_zones || []).flatMap(zone => Object.values(zone.labels || {}));
			const excludedMaps = (tree.excluded_zones || []).flatMap(zone => zone.maps || []);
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

			// No image-less card remains; every multi-map card has a real cover
			// image, the multi-map note and its sub-map links.
			const summary = await page.evaluate(({ multi, excludedLabels, excludedMaps }) => {
				const cards = [...document.querySelectorAll('.landschaft-mit-orten')];
				const labels = new Set(excludedLabels);
				const maps = new Set(excludedMaps.map(Number));
				return {
					total: cards.length,
					empty: document.querySelectorAll('.landschaft-bild-leer').length,
					withoutImage: cards.filter(k => k.querySelector('.landschaft-kachel.ohne-bild')).length,
					multi: cards.filter(k => k.querySelector('.landschaft-kachel.mehrkarten')).map(k => {
						const button = k.querySelector('.landschaft-kachel');
						return {
							name: button.querySelector('strong')?.textContent || '',
							cover: Number(button.dataset.bildKarte),
							hasImage: !!button.querySelector('img'),
							note: [...button.querySelectorAll('small')].map(s => s.textContent).includes(multi),
							links: k.querySelectorAll('.landschaft-untergebiete a').length,
						};
					}),
					bad: cards.filter(k => {
						const button = k.querySelector('.landschaft-kachel');
						const image = button.querySelector('img');
						if (!image || !image.getAttribute('data-vorschau')) { return true; }
						return button.classList.contains('mehrkarten') && !k.querySelector('.landschaft-untergebiete a');
					}).map(k => k.querySelector('strong')?.textContent || '?'),
					festivalCards: cards.filter(k => {
						const name = k.querySelector('strong')?.textContent || '';
						const id = Number(k.querySelector('.landschaft-kachel')?.dataset.karte || 0);
						return labels.has(name) || maps.has(id);
					}).map(k => k.querySelector('strong')?.textContent || '?'),
				};
			}, { multi: sp.multi, excludedLabels, excludedMaps });
			assert.equal(summary.empty, 0, lang + ': leere Bildfläche in der Übersicht');
			assert.equal(summary.withoutImage, 0, lang + ': Karte ohne Bild');
			assert.equal(summary.multi.length, 11, lang + ': Zahl der Mehrkarten-Territorien verändert');
			assert.equal(summary.multi.filter(x => x.links < 2).length, 0, lang + ': Mehrkarten-Karte ohne Unterkarten-Links');
			assert.deepEqual(summary.multi.filter(x => !x.hasImage || !x.note).map(x => x.name), [],
				lang + ': Mehrkarten-Hinweis oder Titelbild fehlt');
			assert.deepEqual(summary.festivalCards, [], lang + ': Festplatz erscheint in der geografischen Übersicht');
			assert.deepEqual(summary.bad, [], lang + ': Kacheldarstellung fehlerhaft');

			const multiByCover = Object.fromEntries(summary.multi.map(x => [x.cover, x.name]));
			for (const [cover, name] of [[sp.zoneCover, sp.zone], [sp.eastCover, sp.east], [sp.westCover, sp.west]]) {
				assert.equal(multiByCover[cover], name, `${lang}: Titelbild ${cover} gehört nicht zu ${name}`);
			}

			const zoneCard = card(page, sp.zone);
			assert.equal(Number(await zoneCard.locator('.landschaft-kachel').getAttribute('data-bild-karte')), sp.zoneCover,
				lang + ': Ackerland-Titelbild falsch');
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

			// Theme-only Festival Grounds stays out of the geographic tree; the
			// topic branch remains reachable from "Other content".
			const treeInfo = await page.evaluate(() => ({
				keys: [...document.querySelectorAll('#baum .zweig')].map(node => node.dataset.key || ''),
				names: [...document.querySelectorAll('#baum .zweig')].map(node => node.textContent || ''),
				themes: [...document.querySelectorAll('.aufgaben-thema')].map(a => ({ label: a.querySelector('strong')?.textContent || '', href: a.getAttribute('href') || '' })),
			}));
			for (const label of excludedLabels) {
				assert.equal(treeInfo.keys.some(key => key.includes(label)), false,
					lang + ': Festplatz im geografischen Baum: ' + label);
			}
			assert.equal(treeInfo.themes.length, 9, lang + ': thematische Zweige verändert');
			assert.ok(treeInfo.themes.some(theme => /\?topic=festivals$/.test(theme.href)),
				lang + ': Themenzweig Feste fehlt');

			// A click on a multi-map territory opens its evidenced cover map and
			// the entries on that map.
			await zoneCard.locator('.landschaft-kachel').click();
			await page.waitForFunction(id => document.getElementById('welt')?.getAttribute('data-karte') === String(id),
				sp.zoneCover, { timeout: 30000 });
			await page.waitForTimeout(400);
			assert.equal(await page.locator('#welt').getAttribute('data-karte'), String(sp.zoneCover));
			assert.ok((await page.locator('#liste > li.offen, #liste > li.erledigt').count()) > 0, lang + ': Hauptkarte öffnet keine Einträge');
			assert.deepEqual(konsole, [], lang + ': JS-Fehler: ' + konsole.join(' | '));
			await context.close();
		}

		// Deed cards and map lists agree after evidenced map placement.
		for (const lang of ['de', 'en', 'fr']) {
			const sp = SP[lang];
			const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
			const page = await context.newPage();
			await page.goto(`${base}/${lang}/${sp.deedsMap}/`, { waitUntil: 'domcontentloaded' });
			await waitOverview(page);
			const dunland = await mapCard(page, 268447030);
			const dunlandText = await dunland.locator('.landschaft-kachel .inhalt').innerText();
			assert.ok(dunlandText.includes(String(sp.deedRegionCount)), `${lang}: Dunland-Tatenzahl verändert: ${dunlandText}`);
			await dunland.locator('.landschaft-kachel').click();
			await page.waitForFunction(() => document.querySelectorAll('#liste > li.offen, #liste > li.erledigt').length > 1 && !document.querySelector('#liste .listen-hinweis'), null, { timeout: 30000 });
			assert.equal(await page.locator('#liste > li.offen, #liste > li.erledigt').count(), sp.deedRegionCount,
				lang + ': Dunland-Kartenliste weicht von der Kachelzahl ab');
			await page.goto(`${base}/${lang}/${sp.deedsMap}/`, { waitUntil: 'domcontentloaded' });
			await waitOverview(page);
			const area = await mapCard(page, 268447045);
			const areaText = await area.locator('.landschaft-kachel .inhalt').innerText();
			assert.ok(areaText.includes(String(sp.deedAreaCount)), `${lang}: Nan-Curunír-Tatenzahl verändert: ${areaText}`);
			await area.locator('.landschaft-kachel').click();
			await page.waitForFunction(() => document.querySelectorAll('#liste > li.offen, #liste > li.erledigt').length > 1 && !document.querySelector('#liste .listen-hinweis'), null, { timeout: 30000 });
			assert.equal(await page.locator('#liste > li.offen, #liste > li.erledigt').count(), sp.deedAreaCount,
				lang + ': Nan-Curunír-Kartenliste weicht von der Kachelzahl ab');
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
		console.log('Zonenkarten: DE/EN/FR, Titelbilder, Unterkarten-Links, Festplatz-Ausschluss, Tatenzahlen und Layout hell/dunkel/mobil ok');
	} finally {
		await browser.close();
		if (errors.length) { console.error(errors.join('\n')); }
	}
})().catch(error => { console.error(error); process.exitCode = 1; });
