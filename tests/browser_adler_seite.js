'use strict';
/* Adler landing page: real-image slider, localized 3D CTA and no 2D map link,
 * in DE/EN/FR, desktop and mobile, dark and light.
 *
 *   NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_adler_seite.js http://127.0.0.1:8817
 */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');
const screens = path.join(os.homedir(), '.cache', 'llb-screens', 'adler-2026-12-19');
fs.mkdirSync(screens, { recursive: true });

const SPRACHEN = {
	de: { info: '/de/adler/', route3d: '/de/adler/3d/eriador/bree-land/bree/', westgate: /Westtor/i, cta: 'Erste Tour am Westtor von Bree starten' },
	en: { info: '/en/eagle/', route3d: '/en/eagle/3d/eriador/bree-land/bree/', westgate: /Westgate/i, cta: 'Start your first tour at Bree’s Westgate' },
	fr: { info: '/fr/eagle/', route3d: '/fr/eagle/3d/eriador/bree-land/bree/', westgate: /porte Ouest/i, cta: 'Commencer la première tour à la porte Ouest de Bree' },
};
const VIEWPORTS = [
	{ name: 'desktop', width: 1280, height: 900, theme: 'dark' },
	{ name: 'desktop-light', width: 1280, height: 900, theme: 'light' },
	{ name: 'mobil', width: 390, height: 844, theme: 'dark' },
	{ name: 'mobil-light', width: 390, height: 844, theme: 'light' },
];

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	const fehler = [];
	try {
		for (const [lang, daten] of Object.entries(SPRACHEN)) {
			for (const vp of VIEWPORTS) {
				const context = await browser.newContext({ viewport: { width: vp.width, height: vp.height } });
				await context.addInitScript((wert) => {
					try { localStorage.setItem('mql.theme', wert); } catch (e) { /* egal */ }
				}, vp.theme);
				const page = await context.newPage();
				page.on('pageerror', (error) => fehler.push(`${lang}/${vp.name}: ${error.message}`));
				page.on('response', (response) => {
					if (response.status() >= 400) fehler.push(`${lang}/${vp.name}: HTTP ${response.status()} ${response.url()}`);
				});
				await page.goto(base + daten.info, { waitUntil: 'networkidle' });

				const zustand = await page.evaluate(() => {
					const bild = document.querySelector('.adler-slide[data-aktiv] img');
					const bildBox = bild?.getBoundingClientRect();
					const cta = document.querySelector('.adler-fliegen-link');
					const ctaBox = cta?.getBoundingClientRect();
					const slider = document.querySelector('[data-adler-slider]');
					const hinweis = document.querySelector('.adler-desktop-hinweis');
					const titel = document.querySelector('.adler-hero-text h2');
					const lead = document.querySelector('.adler-lead');
					const geschichte = document.querySelectorAll('.adler-geschichte-text p');
					const sichtbar = (el) => !!el && el.getClientRects().length > 0
						&& getComputedStyle(el).display !== 'none' && getComputedStyle(el).visibility !== 'hidden';
					return {
						titel: titel?.textContent.trim() || '',
						lead: lead?.textContent.trim() || '',
						bild: bild ? { src: bild.getAttribute('src'), alt: bild.getAttribute('alt'),
							naturalWidth: bild.naturalWidth, naturalHeight: bild.naturalHeight,
							width: bildBox.width, height: bildBox.height, visible: sichtbar(bild),
							loading: bild.getAttribute('loading'), fetchpriority: bild.getAttribute('fetchpriority') } : null,
						cta: cta ? { href: cta.getAttribute('href'), target: cta.target, rel: cta.rel,
							text: cta.textContent.trim(), visible: sichtbar(cta),
							box: ctaBox.toJSON() } : null,
						slides: [...document.querySelectorAll('[data-adler-slide]')].map((slide) => ({
							active: slide.hasAttribute('data-aktiv'),
							hidden: slide.getAttribute('aria-hidden'),
							src: slide.querySelector('img')?.getAttribute('src'),
						})),
						dots: [...document.querySelectorAll('[data-adler-punkt]')].map((dot) => ({
							current: dot.getAttribute('aria-current') === 'true',
							label: dot.getAttribute('aria-label'),
						})),
						sliderFocusable: slider?.getAttribute('tabindex') === '0',
						prev: !!document.querySelector('[data-adler-zurueck]'),
						next: !!document.querySelector('[data-adler-weiter]'),
						mapLinks: [...document.querySelectorAll('.adler-hero a')].filter((a) => /karte|map/i.test(a.href)),
						hinweis: hinweis ? { text: hinweis.textContent.trim(), visible: sichtbar(hinweis) } : null,
						geschichte: [...geschichte].map((p) => p.textContent.trim()),
						overflow: document.documentElement.scrollWidth - innerWidth,
						scrollY: scrollY,
					};
				});

				const label = `${lang}/${vp.name}`;
				assert.ok(zustand.titel.length > 10, label + ': heading present');
				assert.ok(zustand.lead.length > 40, label + ': intro present');
				assert.match(zustand.lead, /Bree/, label + ': intro names Bree');
				assert.match(zustand.lead, daten.westgate, label + ': intro names the Westgate');
				assert.ok(zustand.bild, label + ': hero image exists');
				assert.equal(zustand.bild.src, '/start-bilder/adler-bree.webp');
				assert.equal(zustand.bild.naturalWidth, 1600, label + ': hero image loaded at full width');
				assert.equal(zustand.bild.naturalHeight, 900, label + ': hero image loaded at full height');
				assert.equal(zustand.bild.visible, true, label + ': hero image visible');
				assert.ok(zustand.bild.width >= (vp.width < 700 ? 300 : 500),
					label + ': hero image is wide: ' + zustand.bild.width);
				assert.ok(zustand.bild.height >= 150, label + ': hero image has height');
				assert.ok(zustand.bild.alt && zustand.bild.alt.length > 30, label + ': meaningful alt text');
				assert.match(zustand.bild.alt, daten.westgate, label + ': alt names the Westgate');
				assert.equal(zustand.bild.fetchpriority, 'high', label + ': hero image has high fetch priority');

				assert.ok(zustand.cta, label + ': start CTA exists');
				assert.equal(zustand.cta.visible, true, label + ': start CTA visible');
				assert.equal(zustand.cta.href, daten.route3d, label + ': CTA points at the new 3D route');
				assert.equal(zustand.cta.target, '_blank', label + ': CTA opens the viewer in a new tab');
				assert.equal(zustand.cta.rel, 'noopener', label + ': new viewer tab is isolated');
				assert.equal(zustand.cta.text, daten.cta, label + ': CTA names the Westgate tour');
				assert.ok(zustand.cta.box.width > 120 && zustand.cta.box.height >= 40, label + ': CTA has usable size');
				assert.ok(zustand.cta.box.right <= vp.width + 1 && zustand.cta.box.left >= -1,
					label + ': CTA stays inside the viewport');

				assert.equal(zustand.mapLinks.length, 0, label + ': no 2D map link on the page');
				assert.equal(zustand.slides.length, 4, label + ': all four viewer slides exist');
				assert.equal(zustand.dots.length, 4, label + ': four slider controls exist');
				assert.equal(zustand.slides.filter((slide) => slide.active).length, 1, label + ': exactly one slide active');
				assert.equal(zustand.dots.filter((dot) => dot.current).length, 1, label + ': exactly one dot current');
				assert.ok(zustand.sliderFocusable && zustand.prev && zustand.next, label + ': slider keyboard and buttons available');
				await page.screenshot({ path: path.join(screens, `infoseite-${lang}-${vp.name}.png`), fullPage: true });
				await page.locator('[data-adler-weiter]').click();
				assert.equal(await page.locator('[data-adler-slide][data-aktiv] img').getAttribute('src'),
					'/start-bilder/adler-bruchtal.webp', label + ': next button advances to Rivendell');
				await page.locator('[data-adler-punkt="3"]').click();
				assert.equal(await page.locator('[data-adler-slide][data-aktiv] img').getAttribute('src'),
					'/start-bilder/adler-forochel.webp', label + ': dots select the requested image');
				await page.locator('[data-adler-slider]').focus();
				await page.keyboard.press('ArrowLeft');
				assert.equal(await page.locator('[data-adler-slide][data-aktiv] img').getAttribute('src'),
					'/start-bilder/adler-isengart.webp', label + ': keyboard changes slides');
				assert.ok(zustand.hinweis && zustand.hinweis.visible, label + ': desktop hint visible');
				assert.ok(zustand.hinweis.text.length > 30, label + ': desktop hint readable');
				assert.equal(zustand.geschichte.length, 3, label + ': three short personal paragraphs');
				assert.ok(zustand.geschichte.every((p) => p.length > 30), label + ': paragraphs filled');
				assert.ok(zustand.geschichte.some((p) => /Moria/.test(p)), label + ': Moria outlook present');
				assert.ok(zustand.overflow <= 0, label + ': no horizontal overflow (' + zustand.overflow + ')');

				await context.close();
			}
		}
		assert.deepEqual(fehler, [], 'no console/page/HTTP errors');
		console.log('Adler-Infoseite: 3 Sprachen x 4 Ansichten, Slider/CTA/Hinweis OK -> ' + screens);
	} finally {
		await browser.close();
	}
})().catch((error) => { console.error(error); process.exitCode = 1; });
