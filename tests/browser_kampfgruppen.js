'use strict';
/* Die Kampfgruppenliste in DE/EN/FR: Zähler, Typfilter, Suche, Navigation.
 *
 * Die Liste ist eine normale Katalogliste: jede Zeile ist eine Aufgabe oder
 * Tat und verlinkt ihre eigene Seite. Geprüft wird der Zähler (104), der
 * Typfilter über die Adresse (7 Taten), die Suche der gemeinsamen
 * Filterkomponente (Leertreffer), der aktuelle Menüeintrag, das Zeilenziel und
 * der horizontale Überlauf auf Desktop und Telefon.
 *
 * Usage: node tests/browser_kampfgruppen.js [http://127.0.0.1:8817]
 */
const { chromium } = require('playwright');

const basis = (process.argv[2] || 'http://127.0.0.1:8817').replace(/\/$/, '');
const faelle = [
	{ url: '/de/kampfgruppen/', h1: 'Kampfgruppen', suchen: 'Suchen', typ: '/de/kampfgruppen/?kind%5B%5D=deed' },
	{ url: '/en/warbands/', h1: 'Warbands', suchen: 'Search', typ: '/en/warbands/?kind%5B%5D=deed' },
	{ url: '/fr/troupes-de-guerre/', h1: 'Troupes de guerre', suchen: 'Chercher', typ: '/fr/troupes-de-guerre/?kind%5B%5D=deed' },
];

async function laden(page, pfad) {
	// Das Filtergedächtnis merkt sich die letzte Suche; jeder Schritt startet leer.
	await page.goto(basis + pfad, { waitUntil: 'domcontentloaded' });
	await page.evaluate(() => { try { localStorage.clear(); } catch (e) {} });
	await page.goto(basis + pfad, { waitUntil: 'networkidle' });
	await page.waitForSelector('a.gs-zeile', { state: 'attached', timeout: 8000 });
	await page.waitForSelector('.filter-ui', { state: 'attached', timeout: 8000 });
	await page.waitForTimeout(250);
}

const status = (page) => page.locator('.filter-ui [role="status"]').first().innerText();

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	const fehler = [];
	try {
		for (const breite of [1280, 390]) {
			const page = await browser.newPage({ viewport: { width: breite, height: 900 } });
			for (const fall of faelle) {
				await laden(page, fall.url);
				const h1 = await page.innerText('h1');
				if (!h1.includes(fall.h1)) fehler.push(`${fall.url} @${breite}: h1 "${h1}"`);
				if (!/104/.test(await status(page))) fehler.push(`${fall.url} @${breite}: Zähler`);
				if (await page.locator('a.gs-zeile').count() !== 30) fehler.push(`${fall.url} @${breite}: Zeilen`);

				await laden(page, fall.typ);
				if (!/^\s*7\b/.test((await status(page)).trim())) fehler.push(`${fall.url} @${breite}: Typfilter`);
				if (await page.locator('a.gs-zeile').count() !== 7) fehler.push(`${fall.url} @${breite}: Typzeilen`);

				await laden(page, fall.url);
				const suche = page.locator('.filter-ui input[type=search]').filter({ visible: true }).first();
				await suche.fill('zzzqqq');
				await page.locator('.filter-ui button', { hasText: fall.suchen })
					.filter({ visible: true }).first().click();
				await page.waitForFunction(
					() => /^\s*0\b/.test((document.querySelector('.filter-ui [role="status"]') || {}).textContent || ''),
					null, { timeout: 8000 }).catch(() => {});
				if (!/^\s*0\b/.test((await status(page)).trim())) fehler.push(`${fall.url} @${breite}: Leertreffer`);

				const ueberlauf = await page.evaluate(
					() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
				if (ueberlauf > 1) fehler.push(`${fall.url} @${breite}: Überlauf ${ueberlauf}px`);
			}
			await laden(page, '/de/kampfgruppen/');
			const aktuell = await page.getAttribute('a[aria-current="page"]', 'href');
			if (!aktuell || !aktuell.includes('kampfgruppen')) fehler.push(`@${breite}: Menü ohne aria-current`);
			const href = await page.getAttribute('a.gs-zeile', 'href');
			const antwort = await page.request.get(new URL(href, basis).href);
			if (antwort.status() !== 200) fehler.push(`Zeilenlink ${href} -> ${antwort.status()}`);
			await page.close();
		}
	} finally {
		await browser.close();
	}
	if (fehler.length) { console.error(fehler.join('\n')); process.exit(1); }
	console.log('ok: 3 Sprachen × 2 Breiten, Typfilter, Suche, Navigation, Linkziel');
})();
