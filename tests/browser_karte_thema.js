'use strict';
/* Kartenansicht: flache Liste ohne quest.a-Gruppen, Thema-Filter mit Zahlen
 * und Detailspalte mit Thema statt quest.a. Der Epik-Sonderzweig bleibt sein
 * eigener Baum.
 *
 *   node tests/browser_karte_thema.js http://127.0.0.1:8817
 */
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');
const KARTE = '#map-268437678';

async function zeilen(page) {
	return page.locator('#liste > li .qname').count();
}

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
		const page = await context.newPage();
		const fehler = [];
		page.on('pageerror', (e) => fehler.push(e.message));
		await page.addInitScript(() => {
			try { localStorage.removeItem('mql.kartenfilter.de'); } catch (e) { /* egal */ }
		});

		await page.goto(base + '/de/karte/' + KARTE, { waitUntil: 'load' });
		await page.waitForFunction(() => document.querySelectorAll('#liste > li .qname').length > 100,
			null, { timeout: 30000 });

		/* The old category folders are gone: rows stand directly under #liste. */
		const form = await page.evaluate(() => ({
			direkt: document.querySelectorAll('#liste > li .qname').length,
			verschachtelt: document.querySelectorAll('#liste ul').length,
			gruppen: document.querySelectorAll('#liste > li.abschnitt, #liste > li > .listen-abschnitt').length,
		}));
		assert.ok(form.direkt > 100, 'flache Liste fehlt: ' + form.direkt);
		assert.equal(form.verschachtelt, 0, 'alte Listengruppierung noch vorhanden');
		assert.equal(form.gruppen, 0, 'alte Abschnittszeile noch vorhanden');
		const sichtbarErst = form.direkt;

		/* Quest list without imported progress: the topic filter is still there. */
		assert.equal(await page.locator('#filter-knopf').isHidden(), false,
			'Thema-Filterknopf ist ohne Fortschritt versteckt');
		await page.click('#filter-knopf');
		await page.locator('#kartenfilter-themen label').first().waitFor();
		assert.equal(await page.locator('#kartenfilter-themen').isHidden(), false,
			'Themengruppe ist versteckt');
		assert.equal(await page.locator('#kartenfilter-status').isHidden(), true,
			'Fortschrittsgruppe ohne Import sichtbar');

		const themen = await page.$$eval('#kartenfilter-themen label', (labels) => labels.map((label) => ({
			name: label.querySelector('span')?.textContent?.trim() || '',
			zahl: Number(label.querySelector('[data-themazahl]')?.textContent || 'NaN'),
		})));
		assert.ok(themen.length >= 10, 'zu wenige Themen auf der Karte: ' + themen.length);
		for (const name of ['Regional', 'Epische Geschichte', 'Klassenaufgaben', 'Herkunftsaufgaben',
			'Handwerk', 'Missionen', 'Feste und Ereignisse', 'Aufgabenbrett',
			'Nachbarn', 'Unterkunft', 'Spezial', 'Ruf']) {
			assert.ok(themen.some((t) => t.name === name), 'Thema fehlt: ' + name);
		}
		const gesamt = themen.reduce((summe, t) => summe + t.zahl, 0);
		assert.ok(gesamt > sichtbarErst, 'Themenzahlen decken die Liste nicht');
		assert.ok(themen.every((t) => Number.isInteger(t.zahl) && t.zahl >= 0), 'Themenzahl ungültig');

		/* Selecting a topic narrows list and markers, keeps the facet numbers and
		   writes the choice into localStorage. Both test topics stay below the
		   initial page size of 200 rows, so the whole result is measurable here. */
		const aufgaben = themen.find((t) => t.name === 'Aufgabenbrett');
		const nachbarn = themen.find((t) => t.name === 'Nachbarn');
		assert.ok(aufgaben.zahl > 0 && nachbarn.zahl > 0 && aufgaben.zahl + nachbarn.zahl <= 200,
			'Testthemen ohne passende Größe');
		await page.locator('#kartenfilter-themen label').filter({ hasText: /^Aufgabenbrett/ })
			.locator('input').check();
		assert.equal(await zeilen(page), aufgaben.zahl, 'Thema filtert die Liste nicht');
		let gespeichert = await page.evaluate(() => JSON.parse(localStorage.getItem('mql.kartenfilter.de') || '{}'));
		assert.deepEqual(gespeichert.thema, ['task'], 'Thema wird nicht gespeichert');
		assert.equal(await page.locator('#filter-anzahl').innerText(), '· 1', 'Filterzahl am Knopf');
		assert.equal(await page.locator('#filter-zuruecksetzen').isHidden(), false, 'Zurücksetzen fehlt');

		await page.locator('#kartenfilter-themen label').filter({ hasText: /^Nachbarn/ })
			.locator('input').check();
		assert.equal(await zeilen(page), aufgaben.zahl + nachbarn.zahl, 'zwei Themen sind nicht ODER-verknüpft');
		const zahlenNach = await page.$$eval('#kartenfilter-themen [data-themazahl]', (felder) =>
			Object.fromEntries(felder.map((feld) => [feld.parentElement.querySelector('span').textContent.trim(), feld.textContent])));
		assert.equal(Number(zahlenNach['Aufgabenbrett']), aufgaben.zahl, 'Themenzahl ändert sich beim Filtern');
		assert.equal(Number(zahlenNach['Nachbarn']), nachbarn.zahl, 'Themenzahl ändert sich beim Filtern');

		/* A selected topic filters and the detail names it, without quest.a. */
		await page.click('#filter-knopf');
		await page.locator('#liste > li .qname').first().click();
		await page.waitForFunction(() => document.querySelector('#detail .detail-titel')?.textContent?.trim().length > 0,
			null, { timeout: 20000 });
		const fakten = await page.$$eval('#detail .llb-fakten dt, #detail .llb-fakten dd', (nodes) => nodes.map((n) => n.textContent.trim()));
		assert.ok(fakten.includes('Thema'), 'Detailspalte nennt das Thema nicht: ' + fakten.join(' | '));
		const themaIndex = fakten.indexOf('Thema');
		const themaWert = fakten[themaIndex + 1];
		assert.ok(['Aufgabenbrett', 'Nachbarn'].includes(themaWert),
			'Detailthema gehört nicht zur Filterauswahl: ' + themaWert);

		/* Reset clears selection, list, storage and the filter count. */
		await page.click('#filter-zuruecksetzen');
		assert.equal(await zeilen(page), sichtbarErst, 'Zurücksetzen stellt die Liste nicht wieder her');
		assert.equal(await page.locator('#filter-anzahl').isHidden(), true, 'Filterzahl bleibt nach Zurücksetzen');
		gespeichert = await page.evaluate(() => JSON.parse(localStorage.getItem('mql.kartenfilter.de') || '{}'));
		assert.deepEqual(gespeichert.thema, [], 'Thema bleibt nach Zurücksetzen gespeichert');
		await page.click('#filter-knopf');
		assert.equal(await page.locator('#kartenfilter-themen input:checked').count(), 0, 'Thema bleibt angehakt');
		await page.click('#filter-knopf');

		/* Deeds keep their reward filter and have no topic group. */
		await page.goto(base + '/de/karte/taten/#map-268437678', { waitUntil: 'load' });
		await page.waitForFunction(() => document.querySelectorAll('#liste > li .qname').length > 20,
			null, { timeout: 30000 });
		assert.equal(await page.locator('#filter-knopf').isHidden(), false, 'Tatenfilter versteckt');
		await page.click('#filter-knopf');
		assert.equal(await page.locator('#kartenfilter-themen').isHidden(), true, 'Themengruppe bei Taten sichtbar');
		assert.equal(await page.locator('#belohnungsfilter-feld').isHidden(), false, 'Belohnungsfilter fehlt');
		await page.click('#filter-knopf');

		/* Phone width: the topic grid does not overflow the dialog. */
		await page.setViewportSize({ width: 390, height: 844 });
		await page.goto(base + '/de/karte/' + KARTE, { waitUntil: 'load' });
		await page.waitForFunction(() => document.querySelectorAll('#liste > li .qname').length > 100,
			null, { timeout: 30000 });
		await page.click('#filter-knopf');
		await page.locator('#kartenfilter-themen label').first().waitFor();
		const ueberlauf = await page.evaluate(() => {
			const dialog = document.getElementById('filter');
			return dialog.scrollWidth > dialog.clientWidth + 1 ||
				document.documentElement.scrollWidth > innerWidth + 1;
		});
		assert.equal(ueberlauf, false, 'Themenfilter läuft mobil über');

		/* The epic special view keeps its own tree and ignores the map topic filter
		   (a previously selected map topic must not empty the epic tree). */
		await page.setViewportSize({ width: 1280, height: 900 });
		await page.goto(base + '/de/karte/', { waitUntil: 'load' });
		await page.evaluate(() => localStorage.setItem('mql.kartenfilter.de',
			JSON.stringify({ v: 1, thema: ['event'], q: '' })));
		await page.goto(base + '/de/karte/?gebiet=Epische+Geschichte', { waitUntil: 'load' });
		await page.waitForFunction(() => document.querySelectorAll('#liste li.epik-band').length === 10,
			null, { timeout: 30000 });
		const epik = await page.evaluate(() => ({
			baender: document.querySelectorAll('#liste li.epik-band').length,
			thema: document.getElementById('kartenfilter-themen')?.hidden,
		}));
		assert.equal(epik.baender, 10, 'Epik-Baum fehlt oder wird vom Themenspeicher gefiltert');
		assert.equal(epik.thema, true, 'Themengruppe erscheint im Epik-Sonderzweig');

		assert.deepEqual(fehler, [], 'JS-Fehler: ' + fehler.join(' | '));
		await context.close();
		console.log('Karte: flache Liste, Thema-Filter mit Zahlen, Detail-Thema und Epik-Schutz ok');
	} finally {
		await browser.close();
	}
})().catch((error) => { console.error(error); process.exitCode = 1; });
