'use strict';
/* Adler 3D viewer integration on the local preview.
 *
 *   NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_adler.js http://127.0.0.1:8817
 *
 * Covers the start-page information links, the map toolbar's third link, new tab and
 * keyboard focus, resolution on desktop/mobile and light/dark, map switches,
 * event/indoor/ambiguous maps without false links, adventure, travel planner,
 * resources, landmark and the shared place component. Writes screenshots to
 * ~/.cache/llb-screens/adler-<datum>/.
 */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const http = require('node:http');
const https = require('node:https');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');
const viewerBase = 'http://127.0.0.1:8946/prototyp/adler-kompakt-eriador.html';
const screens = path.join(os.homedir(), '.cache', 'llb-screens', 'adler-2026-12-18');
fs.mkdirSync(screens, { recursive: true });

const coverage = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'web', 'adler-gebiete.json'), 'utf8'));
const texts = {
	de: { infoAction: 'Adlerflug entdecken', action: 'In 3D ansehen', aria: 'In 3D ansehen – öffnet in einem neuen Tab', start: 'Flieg wie ein Adler durch Mittelerde.', worldLink: 'Adler 3D', info: '/de/adler/' },
	en: { infoAction: 'Explore eagle flight', action: 'View in 3D', aria: 'View in 3D – opens in a new tab', start: 'Fly like an eagle through Middle-earth.', worldLink: 'Eagle 3D', info: '/en/eagle/' },
	fr: { infoAction: 'Découvrir le vol d’aigle', action: 'Voir en 3D', aria: 'Voir en 3D – ouvre dans un nouvel onglet', start: 'Envolez-vous comme un aigle à travers la Terre du Milieu.', worldLink: 'Aigle 3D', info: '/fr/eagle/' },
};
const ROUTES = {
	de: { map: 'karte', adventure: 'abenteuer', travel: 'reise', resources: 'vorkommen', landmark: 'landmarke', item: 'gegenstand', vendor: 'haendler' },
	en: { map: 'map', adventure: 'adventure', travel: 'travel', resources: 'resources', landmark: 'landmark', item: 'item', vendor: 'vendor' },
	fr: { map: 'carte', adventure: 'aventure', travel: 'voyage', resources: 'ressources', landmark: 'site', item: 'objet', vendor: 'marchand' },
};

function decodeViewer(href) {
	assert.ok(href && href.startsWith(viewerBase), 'not a viewer URL: ' + href);
	const url = new URL(href);
	assert.equal(url.origin + url.pathname, viewerBase);
	return url;
}
function queryKeys(href) {
	return [...new URL(href).searchParams.keys()];
}

async function kontext(browser, width, height, theme) {
	const context = await browser.newContext({ viewport: { width, height } });
	if (theme) {
		await context.addInitScript((wert) => {
			try { localStorage.setItem('mql.theme', wert); } catch (e) { /* egal */ }
		}, theme);
	}
	return context;
}

async function karteBereit(page, mapId) {
	await page.waitForFunction((id) => document.querySelector('#welt')?.dataset.karte === String(id),
		mapId, { timeout: 30000 });
	await page.waitForTimeout(250);
}

async function adlerZustand(page) {
	return page.evaluate(() => {
		const a = document.getElementById('adler-link');
		if (!a) { return null; }
		const st = getComputedStyle(a);
		return { hidden: a.hidden, display: st.display, href: a.getAttribute('href'),
			target: a.target, rel: a.rel, text: a.textContent.trim(),
			box: a.getBoundingClientRect().toJSON(), groupHidden: document.getElementById('kartenansicht').hidden };
	});
}

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		/* Production enables the released viewer and localized information
		   route; local preview hosts keep the feature disabled unless opted in. */
		const productionHost = new URL(base).hostname === 'llb.sirhexalot.de';
		const publicHost = await new Promise((resolve, reject) => {
			const adresse = new URL(base);
			const transport = adresse.protocol === 'https:' ? https : http;
			const anfrage = transport.request({
				hostname: adresse.hostname, port: adresse.port || (adresse.protocol === 'https:' ? 443 : 80),
				path: '/de/karte/?vorkarte=268437716', headers: { Host: 'llb.sirhexalot.de' },
			}, (antwort) => {
				let inhalt = '';
				antwort.setEncoding('utf8');
				antwort.on('data', (teil) => { inhalt += teil; });
				antwort.on('end', () => resolve(inhalt));
			});
			anfrage.on('error', reject);
			anfrage.end();
		});
		assert.ok(!publicHost.includes('127.0.0.1:8946'), 'public HTML must not embed local viewer URL');
		assert.equal(publicHost.includes('"aktiv":true'), productionHost,
			'public configuration follows the production rollout; local preview stays inactive');
		const publicStart = await new Promise((resolve, reject) => {
			const adresse = new URL(base);
			const transport = adresse.protocol === 'https:' ? https : http;
			const anfrage = transport.request({
				hostname: adresse.hostname, port: adresse.port || (adresse.protocol === 'https:' ? 443 : 80), path: '/de/',
				headers: { Host: 'llb.sirhexalot.de' },
			}, (antwort) => {
				let inhalt = '';
				antwort.setEncoding('utf8');
				antwort.on('data', (teil) => { inhalt += teil; });
				antwort.on('end', () => resolve(inhalt));
			});
			anfrage.on('error', reject);
			anfrage.end();
		});
		assert.equal(publicStart.includes('start-adler'), productionHost,
			'start-page feature matches production rollout');
		assert.ok(!publicStart.includes('127.0.0.1:8946'),
			'start page must never expose the local viewer URL');

		/* The local terrain cache is linked for the preview. */
		const terrainAntwort = await fetch(base + '/gelaende/manifest.json');
		assert.equal(terrainAntwort.status, 200, 'local terrain manifest must answer 200');
		const terrainManifest = await terrainAntwort.json();
		assert.match(String(terrainManifest.version || ''), /^[a-f0-9]{12}$/);

		/* Viewer and local preview both answer. */
		for (const [regionKey, areaKey] of [['region:Eriador', 'area:Bree-land:Bree']]) {
			const antwort = await fetch(viewerBase + '?region=' + encodeURIComponent(regionKey)
				+ '&area=' + encodeURIComponent(areaKey));
			assert.equal(antwort.status, 200, 'Adler viewer on 8946 must answer');
		}

		/* Start page: DE/EN/FR, feature and World card lead to the information page. */
		for (const lang of ['de', 'en', 'fr']) {
			const context = await kontext(browser, 1280, 900, lang === 'de' ? 'light' : 'dark');
			const page = await context.newPage();
			const fehler = [];
			page.on('pageerror', (e) => fehler.push(e.message));
			await page.goto(`${base}/${lang}/`, { waitUntil: 'domcontentloaded' });
			const box = page.locator('.start-adler');
			await box.waitFor();
			await page.locator('.familien').waitFor();
			const lage = await page.evaluate(() => {
				const hero = document.querySelector('.hero').getBoundingClientRect();
				const adler = document.querySelector('.start-adler').getBoundingClientRect();
				const familien = document.querySelector('.familien').getBoundingClientRect();
				return { heroBottom: hero.bottom, adlerTop: adler.top, adlerBottom: adler.bottom,
					familienTop: familien.top, viewport: innerHeight };
			});
			assert.ok(lage.adlerTop >= lage.heroBottom - 1, lang + ': feature stands after the hero');
			assert.ok(lage.adlerBottom <= lage.familienTop + 1, lang + ': feature stands before the families');
			assert.ok(lage.adlerTop < lage.viewport,
				lang + ': feature starts visible at 1280x900');
			assert.match(await box.locator('h2').innerText(), new RegExp(texts[lang].start.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')));
			assert.equal(await box.locator('a').count(), 1, lang + ': exactly one start action');
			const bild = box.locator('img');
			assert.equal(await bild.count(), 1, lang + ': feature carries a real image');
			assert.equal(await bild.getAttribute('src'), '/start-bilder/adler-start.webp');
			assert.equal(await bild.getAttribute('width'), '1200');
			assert.equal(await bild.getAttribute('height'), '675');
			const alt = (await bild.getAttribute('alt') || '').trim();
			assert.ok(alt.length > 20, lang + ': localized alt text present');
			if (lang === 'de') { assert.match(alt, /Bree/); }
			if (lang === 'en') { assert.match(alt, /Bree/); }
			if (lang === 'fr') { assert.match(alt, /Bree/); }
			await bild.evaluate((img) => img.decode ? img.decode().catch(() => {}) : null);
			const bildMasse = await bild.evaluate((img) => ({ w: img.naturalWidth, h: img.naturalHeight }));
			assert.deepEqual(bildMasse, { w: 1200, h: 675 });
			const a = box.locator('a').first();
			assert.equal(await a.getAttribute('target'), null);
			assert.equal(await a.getAttribute('rel'), null);
			assert.equal((await a.innerText()).trim(), texts[lang].infoAction);
			assert.equal(await a.getAttribute('href'), texts[lang].info,
				lang + ': feature opens the localized information page');
			const worldLabel = { de: 'Welt', en: 'World', fr: 'Monde' }[lang];
			const weltLink = await page.evaluate(({ label, route }) => {
				const card = [...document.querySelectorAll('.familie-karte')]
					.find((entry) => entry.querySelector('h3')?.textContent.trim() === label);
				const link = card && [...card.querySelectorAll('a')]
					.find((entry) => entry.getAttribute('href') === route);
				return link ? { text: link.textContent.trim(), target: link.target, rel: link.rel } : null;
			}, { label: worldLabel, route: texts[lang].info });
			assert.deepEqual(weltLink, { text: texts[lang].worldLink, target: '', rel: '' },
				lang + ': World card carries the localized information-page link');
			assert.deepEqual(fehler, []);
			await page.screenshot({ path: path.join(screens, `start-${lang}.png`) });
			await context.close();
		}

		/* Start page on mobile: the feature follows the hero before the families. */
		{
			const context = await kontext(browser, 390, 844, 'dark');
			const page = await context.newPage();
			await page.goto(`${base}/de/`, { waitUntil: 'domcontentloaded' });
			await page.locator('.start-adler').waitFor();
			const lage = await page.evaluate(() => {
				const hero = document.querySelector('.hero').getBoundingClientRect();
				const adler = document.querySelector('.start-adler').getBoundingClientRect();
				const familien = document.querySelector('.familien').getBoundingClientRect();
				return { heroBottom: hero.bottom, adlerTop: adler.top, adlerBottom: adler.bottom,
					familienTop: familien.top, scroll: document.documentElement.scrollWidth > innerWidth };
			});
			assert.ok(lage.adlerTop >= lage.heroBottom - 1, 'mobile feature after hero');
			assert.ok(lage.adlerBottom <= lage.familienTop + 1, 'mobile feature before families');
			assert.equal(lage.scroll, false, 'mobile start page has no horizontal overflow');
			const bildBox = await page.locator('.start-adler-bild img').boundingBox();
			assert.ok(bildBox && bildBox.width > 200 && Math.abs(bildBox.width / bildBox.height - 16 / 9) < 0.03,
				'mobile image keeps 16:9 without layout shift');
			await page.screenshot({ path: path.join(screens, 'start-de-mobil.png') });
			await context.close();
		}

		/* Main map with the real terrain manifest: third link, themes, languages. */
		for (const lang of ['de', 'en', 'fr']) {
			for (const theme of (lang === 'de' ? ['dark', 'light'] : ['dark'])) {
				const context = await kontext(browser, 1280, 900, theme);
				const page = await context.newPage();
				const fehler = [];
				page.on('pageerror', (e) => fehler.push(e.message));
				await page.goto(`${base}/${lang}/${ROUTES[lang].map}/?vorkarte=268437716`, { waitUntil: 'domcontentloaded' });
				await karteBereit(page, 268437716);
				await page.waitForFunction(() => {
					const g = document.querySelector('#kartenansicht [data-kartenansicht="gelaende"]');
					return g && !g.hidden && !g.disabled;
				});
				const zustand = await adlerZustand(page);
				assert.equal(zustand.hidden, false, lang + ': Bree map link visible');
				assert.notEqual(zustand.display, 'none');
				assert.equal(zustand.target, '_blank');
				assert.equal(zustand.rel, 'noopener');
				assert.equal(zustand.text, '3D');
				assert.equal(await page.locator('#adler-link').getAttribute('aria-label'), texts[lang].aria);
				// All three controls stay visible on one desktop row with terrain data.
				const alteKnoepfe = await page.evaluate(() => {
					const box = (el) => {
						const rect = el.getBoundingClientRect();
						return { hidden: el.hidden, display: getComputedStyle(el).display,
							disabled: el.disabled, pressed: el.getAttribute('aria-pressed'),
							title: el.title, aria: el.getAttribute('aria-label') || '',
							top: Math.round(rect.top), height: Math.round(rect.height) };
					};
					const gruppe = document.getElementById('kartenansicht');
					const gelaende = document.querySelector('#kartenansicht [data-kartenansicht="gelaende"]');
					const spielkarte = document.querySelector('#kartenansicht [data-kartenansicht="karte"]');
					const adler = document.getElementById('adler-link');
					return { groupHidden: gruppe.hidden,
						gelaende: box(gelaende), spielkarte: box(spielkarte), adler: box(adler) };
				});
				assert.equal(alteKnoepfe.groupHidden, false, lang + ': map view group stays visible');
				assert.equal(alteKnoepfe.gelaende.hidden, false, lang + ': Gelände stays visible');
				assert.notEqual(alteKnoepfe.gelaende.display, 'none');
				assert.equal(alteKnoepfe.gelaende.disabled, false, lang + ': Gelände usable with manifest');
				assert.equal(alteKnoepfe.gelaende.title, '', lang + ': no disabled hint with manifest');
				assert.equal(alteKnoepfe.gelaende.aria, '', lang + ': no disabled aria-label with manifest');
				assert.equal(alteKnoepfe.spielkarte.hidden, false, lang + ': Spielkarte stays visible');
				assert.notEqual(alteKnoepfe.spielkarte.display, 'none');
				assert.equal(alteKnoepfe.spielkarte.disabled, false);
				assert.equal(alteKnoepfe.spielkarte.pressed, 'true', lang + ': game map stays active');
				assert.equal(new Set([alteKnoepfe.gelaende.top, alteKnoepfe.spielkarte.top, alteKnoepfe.adler.top]).size, 1,
					lang + ': old buttons and 3D share one row');
				const url = decodeViewer(zustand.href);
				assert.equal(url.searchParams.get('region'), 'region:Eriador');
				assert.equal(url.searchParams.get('area'), 'area:Bree-land:Bree');
				assert.deepEqual(queryKeys(zustand.href), ['region', 'area']);
				assert.ok(zustand.box.height >= 28 && zustand.box.right <= 1280, 'toolbar intact');
				assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
				// Focusable keyboard link and a new tab target.
				await page.locator('#adler-link').focus();
				assert.equal(await page.evaluate(() => document.activeElement && document.activeElement.id), 'adler-link');
				assert.deepEqual(fehler, []);
				await page.screenshot({ path: path.join(screens, `karte-bree-${lang}-${theme}.png`) });
				await context.close();
			}
		}

		/* Without the manifest (explicit 404) both old buttons stay visible:
		   game map active, terrain visibly disabled with its localized hint. */
		for (const lang of ['de', 'en', 'fr']) {
			const context = await kontext(browser, 1280, 900, 'dark');
			await context.route('**/gelaende/manifest.json', (route) =>
				route.fulfill({ status: 404, contentType: 'text/plain', body: '' }));
			const page = await context.newPage();
			await page.goto(`${base}/${lang}/${ROUTES[lang].map}/?vorkarte=268437716`, { waitUntil: 'domcontentloaded' });
			await karteBereit(page, 268437716);
			const zustand = await adlerZustand(page);
			assert.equal(zustand.hidden, false, lang + ': fallback keeps the 3D link');
			const alte = await page.evaluate(() => {
				const g = document.querySelector('#kartenansicht [data-kartenansicht="gelaende"]');
				const k = document.querySelector('#kartenansicht [data-kartenansicht="karte"]');
				const box = (el) => {
					const r = el.getBoundingClientRect();
					return { hidden: el.hidden, display: getComputedStyle(el).display,
						disabled: el.disabled, pressed: el.getAttribute('aria-pressed'),
						title: el.title, aria: el.getAttribute('aria-label') || '',
						top: Math.round(r.top), height: Math.round(r.height) };
				};
				return { groupHidden: document.getElementById('kartenansicht').hidden,
					gelaende: box(g), spielkarte: box(k), adler: box(document.getElementById('adler-link')) };
			});
			assert.equal(alte.groupHidden, false, lang + ': group visible without manifest');
			assert.equal(alte.gelaende.hidden, false, lang + ': Gelände visible without manifest');
			assert.notEqual(alte.gelaende.display, 'none');
			assert.equal(alte.gelaende.disabled, true, lang + ': Gelände disabled without manifest');
			assert.ok(alte.gelaende.title.length > 0, lang + ': Gelände hint present');
			assert.ok(alte.gelaende.aria.includes(alte.gelaende.title), lang + ': aria repeats hint');
			assert.equal(alte.spielkarte.hidden, false, lang + ': Spielkarte visible without manifest');
			assert.notEqual(alte.spielkarte.display, 'none');
			assert.equal(alte.spielkarte.disabled, false);
			assert.equal(alte.spielkarte.pressed, 'true', lang + ': game map active without manifest');
			assert.equal(new Set([alte.gelaende.top, alte.spielkarte.top, alte.adler.top]).size, 1,
				lang + ': fallback group stays on one row');
			if (lang === 'de') {
				await page.screenshot({ path: path.join(screens, 'karte-bree-ohne-terrain.png') });
			}
			await context.close();
		}

		/* Mobile: 3D hidden below 1000px, both old buttons visible. */
		{
			const context = await kontext(browser, 390, 844, 'dark');
			const page = await context.newPage();
			await page.goto(`${base}/de/karte/?vorkarte=268437716`, { waitUntil: 'domcontentloaded' });
			await karteBereit(page, 268437716);
			const zustand = await adlerZustand(page);
			assert.equal(zustand.display, 'none', 'mobile hides the 3D link');
			assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
			await page.locator('#mobil-reiter [data-pane="karte"]').click();
			await page.waitForTimeout(200);
			await page.screenshot({ path: path.join(screens, 'karte-bree-mobil.png') });
			await context.close();
		}

		/* With terrain data present the group keeps Gelände | Spielkarte | 3D
		   on one desktop row without overflow; the link itself simply says 3D. */
		{
			const context = await kontext(browser, 1280, 900, 'dark');
			await context.route('**/gelaende/manifest.json', (route) => route.fulfill({
				status: 200, contentType: 'application/json',
				body: JSON.stringify({
					schema: 2, version: 'abcdef123456',
					maps: { '268437716': [1, -54.633327, -28.08, -47.80666, -33.2, 0, 0] },
					regions: {},
				}),
			}));
			const page = await context.newPage();
			await page.goto(`${base}/de/karte/?vorkarte=268437716`, { waitUntil: 'domcontentloaded' });
			await karteBereit(page, 268437716);
			await page.waitForFunction(() => {
				const gruppe = document.getElementById('kartenansicht');
				const gelaende = document.querySelector('#kartenansicht [data-kartenansicht="gelaende"]');
				const karte = document.querySelector('#kartenansicht [data-kartenansicht="karte"]');
				return gruppe && !gruppe.hidden && !gelaende.hidden && !karte.hidden
					&& !document.getElementById('adler-link').hidden;
			});
			const gruppe = await page.evaluate(() => {
				const box = document.getElementById('kartenansicht').getBoundingClientRect();
				const kopf = document.querySelector('.kartenkopf').getBoundingClientRect();
				const kinder = [...document.querySelectorAll('#kartenansicht > :not([hidden])')].map((el) => {
					const rect = el.getBoundingClientRect();
					return { text: el.textContent.trim(), top: Math.round(rect.top),
						height: Math.round(rect.height), left: rect.left, right: rect.right,
						display: getComputedStyle(el).display };
				});
				return { box: box.toJSON(), kopf: kopf.toJSON(), kinder,
					overflow: document.documentElement.scrollWidth > innerWidth };
			});
			assert.deepEqual(gruppe.kinder.map((k) => k.text), ['Gelände', 'Spielkarte', '3D']);
			assert.equal(new Set(gruppe.kinder.map((k) => k.top)).size, 1, 'group stays on one row');
			assert.equal(new Set(gruppe.kinder.map((k) => k.height)).size, 1, 'group shares one height');
			assert.ok(gruppe.kinder.every((k) => k.display !== 'none'));
			assert.ok(gruppe.box.right <= gruppe.kopf.right - 2 && gruppe.box.left >= gruppe.kopf.left,
				'toolbar group stays inside the toolbar');
			assert.equal(gruppe.overflow, false, 'no horizontal overflow with visible map buttons');
			const link = page.locator('#adler-link');
			assert.equal((await link.innerText()).trim(), '3D');
			assert.ok((await link.getAttribute('aria-label') || '').includes('In 3D ansehen'));
			const aktiv = await page.evaluate(() => ({
				gelaendeDisabled: document.querySelector('#kartenansicht [data-kartenansicht="gelaende"]').disabled,
				gelaendePressed: document.querySelector('#kartenansicht [data-kartenansicht="gelaende"]').getAttribute('aria-pressed'),
				spielkartePressed: document.querySelector('#kartenansicht [data-kartenansicht="karte"]').getAttribute('aria-pressed'),
			}));
			assert.equal(aktiv.gelaendeDisabled, false, 'terrain button usable with manifest');
			assert.equal(aktiv.gelaendePressed, 'false');
			assert.equal(aktiv.spielkartePressed, 'true');
			await page.screenshot({ path: path.join(screens, 'karte-bree-de-toolbar.png') });

			// Mobile: 3D stays hidden, but both old buttons remain visible and usable.
			await page.setViewportSize({ width: 390, height: 844 });
			await page.locator('#mobil-reiter [data-pane="karte"]').click();
			await page.waitForTimeout(350);
			const mobil = await page.evaluate(() => {
				const sicht = (el) => {
					const r = el.getBoundingClientRect();
					return { hidden: el.hidden, display: getComputedStyle(el).display,
						width: r.width, height: r.height };
				};
				return {
					gruppe: sicht(document.getElementById('kartenansicht')),
					gelaende: sicht(document.querySelector('#kartenansicht [data-kartenansicht="gelaende"]')),
					spielkarte: sicht(document.querySelector('#kartenansicht [data-kartenansicht="karte"]')),
					adler: sicht(document.getElementById('adler-link')),
					overflow: document.documentElement.scrollWidth > innerWidth,
				};
			});
			assert.equal(mobil.gruppe.hidden, false);
			assert.equal(mobil.adler.display, 'none', 'mobile hides the 3D link');
			assert.notEqual(mobil.gelaende.display, 'none', 'mobile keeps Gelände');
			assert.notEqual(mobil.spielkarte.display, 'none', 'mobile keeps Spielkarte');
			assert.ok(mobil.gelaende.width > 0 && mobil.spielkarte.width > 0);
			assert.equal(mobil.overflow, false);
			await page.locator('#kartenansicht [data-kartenansicht="gelaende"]').click();
			await page.waitForFunction(() => document.querySelector('#kartenansicht [data-kartenansicht="gelaende"]').getAttribute('aria-pressed') === 'true');
			await page.locator('#kartenansicht [data-kartenansicht="karte"]').click();
			await page.waitForFunction(() => document.querySelector('#kartenansicht [data-kartenansicht="karte"]').getAttribute('aria-pressed') === 'true');
			await context.close();
		}

		/* Real terrain cache: Gelände active and tiles loaded on Auenland and Bree. */
		{
			const context = await kontext(browser, 1280, 900, 'dark');
			const page = await context.newPage();
			const tileFehler = [];
			page.on('response', (response) => {
				if (response.url().includes('/gelaende/') && response.status() >= 400) {
					tileFehler.push(response.status() + ' ' + response.url());
				}
			});
			await page.goto(`${base}/de/karte/?vorkarte=268437678`, { waitUntil: 'domcontentloaded' });
			await karteBereit(page, 268437678);
			await page.waitForFunction(() => {
				const g = document.querySelector('#kartenansicht [data-kartenansicht="gelaende"]');
				return g && !g.hidden && !g.disabled;
			});
			const shireLink = await adlerZustand(page);
			assert.equal(shireLink.hidden, false);
			assert.equal(decodeViewer(shireLink.href).searchParams.get('area'), 'area:The Shire:The Hill');
			const gruppe = await page.evaluate(() => {
				const kids = [...document.querySelectorAll('#kartenansicht > :not([hidden])')].map((el) => {
					const rect = el.getBoundingClientRect();
					return { text: el.textContent.trim(), top: Math.round(rect.top),
						height: Math.round(rect.height), display: getComputedStyle(el).display };
				});
				return { kids, overflow: document.documentElement.scrollWidth > innerWidth };
			});
			assert.deepEqual(gruppe.kids.map((k) => k.text), ['Gelände', 'Spielkarte', '3D']);
			assert.equal(new Set(gruppe.kids.map((k) => k.top)).size, 1, 'Auenland group one row');
			assert.equal(new Set(gruppe.kids.map((k) => k.height)).size, 1, 'Auenland group one height');
			assert.equal(gruppe.overflow, false);

			await page.locator('#kartenansicht [data-kartenansicht="gelaende"]').click();
			await page.waitForFunction(() => {
				const g = document.querySelector('#kartenansicht [data-kartenansicht="gelaende"]');
				return g.getAttribute('aria-pressed') === 'true'
					&& document.getElementById('welt').dataset.kartenansicht === 'gelaende';
			}, null, { timeout: 20000 });
			await page.waitForFunction(() => {
				const imgs = [...document.querySelectorAll('.gelaende-kacheln img')];
				return imgs.length > 0 && imgs.some((img) => img.complete && img.naturalWidth > 0);
			}, null, { timeout: 20000 });
			await page.waitForTimeout(500);
			const tile = await page.evaluate(() => {
				const imgs = [...document.querySelectorAll('.gelaende-kacheln img')];
				return { count: imgs.length, loaded: imgs.filter((img) => img.complete && img.naturalWidth > 0).length };
			});
			assert.ok(tile.loaded > 0, 'Auenland terrain tiles load');
			assert.deepEqual(tileFehler, [], 'no terrain tile errors');
			await page.screenshot({ path: path.join(screens, 'karte-aueland-gelaende.png') });

			await page.locator('#kartenansicht [data-kartenansicht="karte"]').click();
			await page.waitForFunction(() => {
				const k = document.querySelector('#kartenansicht [data-kartenansicht="karte"]');
				return k.getAttribute('aria-pressed') === 'true'
					&& document.getElementById('welt').dataset.kartenansicht === 'karte';
			}, null, { timeout: 20000 });

			await page.goto(`${base}/de/karte/?vorkarte=268437716`, { waitUntil: 'domcontentloaded' });
			await karteBereit(page, 268437716);
			await page.waitForFunction(() => {
				const g = document.querySelector('#kartenansicht [data-kartenansicht="gelaende"]');
				return g && !g.hidden && !g.disabled;
			});
			await page.locator('#kartenansicht [data-kartenansicht="gelaende"]').click();
			await page.waitForFunction(() => {
				const g = document.querySelector('#kartenansicht [data-kartenansicht="gelaende"]');
				return g.getAttribute('aria-pressed') === 'true'
					&& document.getElementById('welt').dataset.kartenansicht === 'gelaende';
			}, null, { timeout: 20000 });
			await page.waitForFunction(() => {
				const imgs = [...document.querySelectorAll('.gelaende-kacheln img')];
				return imgs.length > 0 && imgs.some((img) => img.complete && img.naturalWidth > 0);
			}, null, { timeout: 20000 });
			assert.equal(decodeViewer((await adlerZustand(page)).href).searchParams.get('area'),
				'area:Bree-land:Bree');
			await page.locator('#kartenansicht [data-kartenansicht="karte"]').click();
			await page.waitForFunction(() => {
				const k = document.querySelector('#kartenansicht [data-kartenansicht="karte"]');
				return k.getAttribute('aria-pressed') === 'true';
			}, null, { timeout: 20000 });
			await page.screenshot({ path: path.join(screens, 'karte-bree-de-toolbar.png') });
			await context.close();
		}

		/* Map changes, ambiguous/event/overview maps and indoor maps. */
		{
			const context = await kontext(browser, 1280, 900, 'dark');
			const page = await context.newPage();
			await page.goto(`${base}/de/karte/#map-268437716`, { waitUntil: 'domcontentloaded' });
			await karteBereit(page, 268437716);
			assert.equal((await adlerZustand(page)).hidden, false);
			// Switch to the Breeland zone map -> deterministic Bree-land representative.
			await page.goto(`${base}/de/karte/#map-268437653`, { waitUntil: 'domcontentloaded' });
			await karteBereit(page, 268437653);
			const breeland = await adlerZustand(page);
			assert.equal(breeland.hidden, false, 'zone map resolves to a covered area');
			assert.match(decodeViewer(breeland.href).searchParams.get('area'), /^area:Bree-land:/);
			// Switch to Archet (exact level-2 area) -> Archet's key.
			await page.goto(`${base}/de/karte/#map-268437719`, { waitUntil: 'domcontentloaded' });
			await karteBereit(page, 268437719);
			const archet = await adlerZustand(page);
			assert.equal(archet.hidden, false);
			assert.equal(decodeViewer(archet.href).searchParams.get('area'), 'area:Bree-land:Archet');
			// Switch to the Shire zone map -> covered Shire representative.
			await page.goto(`${base}/de/karte/#map-268437678`, { waitUntil: 'domcontentloaded' });
			await karteBereit(page, 268437678);
			const shire = await adlerZustand(page);
			assert.equal(shire.hidden, false, 'Auenland map gets a 3D link');
			const shireUrl = decodeViewer(shire.href);
			assert.equal(shireUrl.searchParams.get('region'), 'region:Eriador');
			assert.equal(shireUrl.searchParams.get('area'), 'area:The Shire:The Hill');
			// Switch to the Bruchtal main map -> Rivendell Valley.
			await page.goto(`${base}/de/karte/#map-268437713`, { waitUntil: 'domcontentloaded' });
			await karteBereit(page, 268437713);
			const bruchtal = await adlerZustand(page);
			assert.equal(bruchtal.hidden, false, 'Bruchtal main map gets a 3D link');
			const bruchtalUrl = decodeViewer(bruchtal.href);
			assert.equal(bruchtalUrl.searchParams.get('region'), 'region:Eriador');
			assert.equal(bruchtalUrl.searchParams.get('area'), 'area:The Trollshaws:Rivendell Valley');
			// Another level-1 zone map resolves to a valid area in its zone.
			await page.goto(`${base}/de/karte/?vorkarte=268437615`, { waitUntil: 'domcontentloaded' });
			await karteBereit(page, 268437615);
			const angmar = await adlerZustand(page);
			assert.equal(angmar.hidden, false, 'Angmar zone map gets a 3D link');
			assert.match(decodeViewer(angmar.href).searchParams.get('area'), /^area:Angmar:/);

			for (const [mapId, label] of [[268445611, 'event Frostbluff'],
				[268437557, 'overview Eriador']]) {
				await page.goto(`${base}/de/karte/?vorkarte=${mapId}`, { waitUntil: 'domcontentloaded' });
				await karteBereit(page, mapId);
				const z = await adlerZustand(page);
				assert.equal(z.hidden, true, label + ' must not show a 3D link');
				assert.equal(z.href, null, label + ' must not keep an href');
			}

			// Gondor and Mordor covered maps.
			for (const [mapId, region, area, datei] of [
				[268450932, 'region:Gondor', 'area:Eastern Gondor:Osgiliath', 'karte-gondor.png'],
				[268452254, 'region:Mordor', 'area:Mordor:Udûn', 'karte-mordor.png'],
			]) {
				await page.goto(`${base}/de/karte/?vorkarte=${mapId}`, { waitUntil: 'domcontentloaded' });
				await karteBereit(page, mapId);
				const z = await adlerZustand(page);
				assert.equal(z.hidden, false, datei);
				const url = decodeViewer(z.href);
				assert.equal(url.searchParams.get('region'), region);
				assert.equal(url.searchParams.get('area'), area);
				await page.screenshot({ path: path.join(screens, datei) });
			}

			// Indoor room over a covered map: hide while the room is open, restore
			// when it closes.
			await page.goto(`${base}/de/karte/?vorkarte=268437716&innenkarte=1879048557&umgebung=268437716`,
				{ waitUntil: 'domcontentloaded' });
			await page.locator('.innenkarte-ansicht').waitFor({ timeout: 20000 });
			const innen = await adlerZustand(page);
			assert.equal(innen.hidden, true, 'indoor map hides the 3D link');
			assert.equal(innen.href, null);
			await page.locator('.innenkarte-schliessen').click();
			await page.waitForTimeout(250);
			const zurueck = await adlerZustand(page);
			assert.equal(zurueck.hidden, false, 'closing the indoor view restores the link');
			assert.equal(decodeViewer(zurueck.href).searchParams.get('area'), 'area:Bree-land:Bree');
			await context.close();
		}

		/* Adventure overview: link follows selected area; Bruchtal resolves, an
		   uncovered area keeps no link. */
		{
			const context = await kontext(browser, 1440, 1000, 'dark');
			const page = await context.newPage();
			const fehler = [];
			page.on('pageerror', (e) => fehler.push(e.message));
			await page.goto(`${base}/de/abenteuer/`, { waitUntil: 'domcontentloaded' });
			await page.waitForFunction(() => window.MQL_ABENTEUER_KARTE && window.MQL_ABENTEUER_STAND);
			await page.locator('[data-region="268437557"]').click();
			await page.locator('.region-liste .welt-gebiet').filter({ hasText: 'Bruchtal' }).first().locator('.wg-details').click();
			await page.waitForTimeout(150);
			let link = page.locator('[data-adler-link]');
			assert.equal(await link.isVisible(), true, 'Bruchtal adventure area resolves');
			assert.equal(decodeViewer(await link.getAttribute('href')).searchParams.get('area'),
				'area:The Trollshaws:Rivendell Valley');
			await page.locator('[data-zurueck]').click();
			await page.locator('[data-region="268437557"]').click();
			await page.locator('.region-liste .welt-gebiet').filter({ hasText: 'Ring von Isengart' }).first().locator('.wg-details').click();
			await page.waitForTimeout(150);
			link = page.locator('[data-adler-link]');
			assert.equal(await link.isVisible(), false, 'uncovered adventure area keeps no link');
			await page.locator('[data-zurueck]').click();
			await page.locator('[data-region="268437557"]').click();
			await page.locator('.region-liste .welt-gebiet').filter({ hasText: 'Bree' }).first().locator('.wg-details').click();
			await page.waitForTimeout(150);
			link = page.locator('[data-adler-link]');
			assert.equal(await link.isVisible(), true);
			assert.equal(decodeViewer(await link.getAttribute('href')).searchParams.get('area'), 'area:Bree-land:Bree');
			assert.equal(await link.getAttribute('target'), '_blank');
			assert.equal(await link.getAttribute('rel'), 'noopener');
			assert.deepEqual(fehler, []);
			await page.screenshot({ path: path.join(screens, 'abenteuer-bree.png') });
			await context.close();
		}

		/* Travel planner: general link without query and specific map links. */
		{
			const context = await kontext(browser, 1400, 950, 'dark');
			const page = await context.newPage();
			await page.goto(`${base}/de/reise/?von=S%C3%BCdbree&nach=Magh%20Ashtu`, { waitUntil: 'domcontentloaded' });
			await page.waitForSelector('.reise-karte', { timeout: 20000 });
			const allgemein = await page.locator('.reise-adler a').getAttribute('href');
			assert.equal(allgemein, viewerBase, 'general travel link has no query');
			assert.equal(queryKeys(allgemein).length, 0);
			assert.equal(await page.locator('.reise-adler a').getAttribute('target'), '_blank');
			const karten = await page.locator('.reise-karte').evaluateAll((nodes) => nodes.map((node) => {
				const katalog = node.querySelector('.reise-karte-link')?.getAttribute('href') || '';
				const mapId = (katalog.match(/\/gebiet\/(\d+)\//) || [])[1];
				const a = node.querySelector('.reise-adler-link');
				return { mapId, href: a?.getAttribute('href') || null,
					target: a?.target || '', rel: a?.rel || '', text: a?.textContent.trim() || '' };
			}));
			assert.equal(karten.length, 2);
			for (const karte of karten) {
				const covered = coverage.maps[karte.mapId];
				if (!covered) {
					assert.equal(karte.href, null, 'uncovered route map keeps no link');
					continue;
				}
				assert.ok(karte.href, 'covered route map gets a specific link');
				assert.deepEqual(queryKeys(karte.href), ['region', 'area']);
				const url = decodeViewer(karte.href);
				assert.equal(url.searchParams.get('region'), covered.region);
				assert.equal(url.searchParams.get('area'), covered.area);
				assert.equal(karte.target, '_blank');
				assert.equal(karte.rel, 'noopener');
				assert.equal(karte.text, texts.de.action);
			}
			await page.screenshot({ path: path.join(screens, 'reise.png') });
			await context.close();
		}

		/* Resource detail: one link per unambiguously covered map section. */
		{
			const context = await kontext(browser, 1280, 1000, 'dark');
			const page = await context.newPage();
			await page.goto(`${base}/de/vorkommen/7002E9FD/`, { waitUntil: 'domcontentloaded' });
			await page.waitForSelector('[data-vorkommen-karte]');
			const sections = await page.locator('[data-vorkommen-karte]').evaluateAll((nodes) => nodes.map((node) => ({
				id: node.dataset.map,
				href: node.querySelector('a[href*="8946"]')?.getAttribute('href') || null,
			})));
			assert.ok(sections.length >= 10);
			for (const row of sections) {
				const covered = coverage.maps[row.id];
				if (covered) {
					assert.ok(row.href, 'covered map missing link: ' + row.id);
					const url = decodeViewer(row.href);
					assert.equal(url.searchParams.get('region'), covered.region);
					assert.equal(url.searchParams.get('area'), covered.area);
				} else {
					assert.equal(row.href, null, 'ambiguous map got a link: ' + row.id);
				}
			}
			await page.screenshot({ path: path.join(screens, 'vorkommen.png') });
			await context.close();
		}

		/* Landmark detail: place block and sibling map section resolve Old Forest;
		   an ambiguous Breeland landmark gets no link. */
		{
			const context = await kontext(browser, 1280, 1000, 'dark');
			const page = await context.newPage();
			await page.goto(`${base}/de/landmarke/70003BCA/`, { waitUntil: 'domcontentloaded' });
			const links = page.locator('main a[href*="8946"]');
			assert.equal(await links.count(), 2, 'place block and landmark map section');
			for (let i = 0; i < 2; i++) {
				const a = links.nth(i);
				assert.equal(await a.getAttribute('target'), '_blank');
				assert.equal(await a.getAttribute('rel'), 'noopener');
				const url = decodeViewer(await a.getAttribute('href'));
				assert.equal(url.searchParams.get('area'), 'area:Bree-land:Old Forest');
				assert.equal((await a.innerText()).trim(), texts.de.action);
			}
			assert.equal(await page.locator('.llb-ort .llb-aktionen a.llb-ort-adler').count(), 1);
			assert.equal(await page.locator('.landmarken-ansicht a.llb-ort-adler').count(), 1);
			await page.screenshot({ path: path.join(screens, 'landmarke.png') });
			await page.goto(`${base}/de/landmarke/70024FFA/`, { waitUntil: 'domcontentloaded' });
			assert.equal(await page.locator('main a[href*="8946"]').count(), 0,
				'event map landmark must not link');
			await context.close();
		}

		/* Place component: single covered place, interior place without link,
		   and picker updates the shared link when the row changes. */
		{
			const context = await kontext(browser, 1280, 1000, 'dark');
			const page = await context.newPage();
			await page.goto(`${base}/de/gegenstand/700308E8/`, { waitUntil: 'domcontentloaded' });
			const direkt = page.locator('.llb-ort .llb-aktionen a.llb-ort-adler');
			assert.equal(await direkt.count(), 1);
			assert.equal(decodeViewer(await direkt.getAttribute('href')).searchParams.get('area'),
				'area:Croftlands:Sutcrofts');
			assert.equal(await direkt.getAttribute('target'), '_blank');
			await page.goto(`${base}/de/gegenstand/70000D75/`, { waitUntil: 'domcontentloaded' });
			assert.equal(await page.locator('main a[href*="8946"]').count(), 0,
				'interior place must not get a 3D link');

			await page.goto(`${base}/de/haendler/70025780/`, { waitUntil: 'load' });
			const woTab = page.locator('[data-reiter-knopf="wo"]');
			await woTab.click();
			await page.waitForTimeout(300);
			if (!(await page.locator('#haendler-tab-wo').isVisible())) {
				await woTab.click();
			}
			await page.locator('#haendler-tab-wo').waitFor({ state: 'visible', timeout: 10000 });
			const shared = page.locator('[data-ort-adler]');
			assert.equal(await shared.isHidden(), true, 'first place is interior -> hidden');
			await page.locator('.llb-ort-wahl-liste button.ort-zeile').nth(1).click();
			await page.waitForTimeout(200);
			assert.equal(await shared.isVisible(), true);
			assert.equal(decodeViewer(await shared.getAttribute('href')).searchParams.get('area'),
				"area:Moria:Durin's Way");
			assert.equal(await shared.getAttribute('target'), '_blank');
			await page.screenshot({ path: path.join(screens, 'ort-wahl.png') });
			await page.locator('.llb-ort-wahl-liste button.ort-zeile').nth(0).click();
			await page.waitForTimeout(200);
			assert.equal(await shared.isHidden(), true);
			await context.close();
		}

		console.log('Adler integration: start, map, surfaces and screenshots OK -> ' + screens);
	} finally {
		await browser.close();
	}
})().catch((error) => { console.error(error); process.exitCode = 1; });
