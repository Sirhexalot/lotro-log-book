'use strict';
/* Kartenebenen: gruppierter Filter, gespeicherte Auswahl und gezeichnete Ebene.
 *
 *   NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_kartenebenen.js http://127.0.0.1:8817
 */
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');
/* Ered Luin carries every layer: plants, animals, enemies and finds. */
const KARTE = '#map-268437576';
const GRUPPEN = ['Kartenzeichen'];
const EBENEN = ['Pflanzen', 'Tiere', 'Gegner', 'Truhen', 'Funde',
	'Marksteine', 'Jäger-Lagerfeuerstätten'];

async function ebeneStand(page) {
	return page.evaluate(() => {
		const bild = document.querySelector('.ebenen-ebene');
		if (!bild) { return null; }
		const daten = bild.getContext('2d').getImageData(0, 0, bild.width, bild.height).data;
		let farbig = 0;
		for (let i = 0; i < daten.length; i += 4) { if (daten[i + 3] > 200) { farbig += 1; } }
		return {
			gemalt: farbig,
			legende: !document.getElementById('legende-ebenen').hidden,
			gespeichert: JSON.parse(window.localStorage.getItem('mql.ebenen') || 'null'),
		};
	});
}

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		for (const design of ['dark', 'light']) {
			const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
			const page = await context.newPage();
			const fehler = [];
			page.on('pageerror', (e) => fehler.push(design + ': ' + e.message));
			await page.addInitScript((thema) => {
				try { localStorage.setItem('mql.theme', thema); } catch (e) { /* egal */ }
			}, design);

			await page.goto(base + '/de/karte/' + KARTE, { waitUntil: 'networkidle' });
			await page.waitForTimeout(1200);

			await page.click('#notizen-knopf');
			await page.waitForTimeout(1000);
			const gruppen = await page.$$eval('.ebenen-gruppe', (knoten) => knoten.map((k) => ({
				titel: k.querySelector('summary span').textContent.trim(),
				zahl: (k.querySelector('.ebenen-zahl') || {}).textContent || '',
				offen: k.open,
			})));
			assert.deepEqual(gruppen.map((g) => g.titel), GRUPPEN, design);
			assert.ok(gruppen.every((g) => !g.offen), design + ': Gruppen starten zugeklappt');
			const zeilen = await page.$$eval('.ebenen-zeile', (knoten) => knoten.map((k) => ({
				titel: k.querySelector('.ebenen-name').textContent.trim(),
				zahl: k.querySelector('.ebenen-zahl').textContent,
				versteckt: k.hidden,
			})));
			assert.deepEqual(zeilen.filter((z) => !z.versteckt).map((z) => z.titel), EBENEN, design);
			assert.ok(zeilen.every((z) => z.versteckt || z.zahl.length > 0), design + ': jede Ebene nennt ihre Zahl');
			const hoehe = await page.$eval('#notizen-feld', (n) => n.getBoundingClientRect().height);
			assert.ok(hoehe < 380, design + ': Panel bleibt kurz (' + Math.round(hoehe) + ' px)');

			/* Eine Ebene einschalten und prüfen, dass sie zeichnet und sich merkt. */
			const tiere = page.locator('.ebenen-zeile[data-ebene="tiere"]');
			await tiere.locator('input[type="checkbox"]').check();
			await page.waitForTimeout(2500);
			await page.keyboard.press('Escape');
			await page.waitForTimeout(500);
			const stand = await ebeneStand(page);
			assert.ok(stand && stand.gemalt > 200, design + ': Leinwand wurde gezeichnet');
			assert.equal(stand.gespeichert.tiere, true, design + ': Auswahl gespeichert');

			/* Ausschalten räumt die Punkte wieder ab. */
			await page.click('#notizen-knopf');
			await page.waitForTimeout(300);
			await tiere.locator('input[type="checkbox"]').uncheck();
			await page.waitForTimeout(900);
			const leer = await ebeneStand(page);
			assert.equal(leer.gespeichert.tiere, false, design + ': Auswahl gelöscht');
			assert.equal(leer.gemalt, 0, design + ': Leinwand ist leer');

			const arten = await page.evaluate(() => {
				const grund = document.getElementById('notizen');
				return {
					an: grund.classList.contains('an'),
					hinweis: document.querySelectorAll('.ebenen-hinweis').length,
				};
			});
			assert.equal(arten.hinweis, 1, design + ': ein Hinweis im Panel');

			console.log(design + ': ' + gruppen.length + ' Gruppen, Panel ' +
				Math.round(hoehe) + ' px, ' + stand.gemalt + ' Bildpunkte');
			assert.deepEqual(fehler, []);
			await context.close();
		}
	} finally {
		await browser.close();
	}
	/* A previously selected combined finds layer meant chests and other finds. */
	const migBrowser = await chromium.launch({ channel: 'chrome' });
	try {
		const context = await migBrowser.newContext({ viewport: { width: 1440, height: 1000 } });
		await context.addInitScript(() => {
			localStorage.setItem('mql.ebenen', JSON.stringify({ funde: true }));
		});
		const page = await context.newPage();
		await page.goto(base + '/de/karte/' + KARTE, { waitUntil: 'networkidle' });
		await page.waitForTimeout(700);
		const auswahl = await page.evaluate(() => JSON.parse(localStorage.getItem('mql.ebenen')));
		assert.equal(auswahl.truhen, true, 'alte Funde-Auswahl schaltet auch Truhen ein');
		assert.equal(auswahl.funde, true, 'alte Funde-Auswahl bleibt erhalten');
		await context.close();
	} finally {
		await migBrowser.close();
	}
	const innenBrowser = await chromium.launch({ channel: 'chrome' });
	try {
		const context = await innenBrowser.newContext({ viewport: { width: 1440, height: 1000 } });
		const page = await context.newPage();
		await page.goto(base + '/de/karte/#map-268437653/268437716', { waitUntil: 'networkidle' });
		await page.waitForTimeout(1000);
		await page.click('#notizen-knopf');
		await page.waitForTimeout(500);
		const innen = page.locator('.ebenen-zeile[data-ebene="innenkarten"]');
		assert.equal(await innen.isVisible(), true, 'Innenkarten ist auf Bree verfügbar');
		assert.equal(await innen.locator('.ebenen-zahl').textContent(), '46');
		assert.equal(await innen.locator('input').isChecked(), false, 'Innenkarten startet ausgeschaltet');
		await innen.locator('input').check();
		await page.waitForTimeout(1200);
		const stand = await ebeneStand(page);
		const markerAnzahl = await page.locator('.innenkarten-punkt').count();
		assert.ok(markerAnzahl > 0 && markerAnzahl <= 46,
			'Innenkarten-Eingänge werden als gruppierte klickbare Marker gezeichnet');
		assert.equal(stand.gespeichert.innenkarten, true);
		await page.keyboard.press('Escape');
		const marker = page.locator('.innenkarten-punkt[title*="Halle der Gelehrten"]');
		const groesse = await marker.boundingBox();
		assert.ok(groesse.width >= 24 && groesse.height >= 24, 'Marker ist so groß wie ein Aufgabenpunkt');
		await marker.click();
		const innenAnsicht = page.locator('.innenkarte-ansicht');
		await innenAnsicht.waitFor({ state: 'visible' });
		const ziel = innenAnsicht.getByRole('button', { name: 'Die Halle der Gelehrten' });
		await ziel.click();
		assert.match(await innenAnsicht.locator('h2').innerText(), /Die Halle der Gelehrten/);
		await innenAnsicht.locator('img').evaluate((bild) => bild.decode());
		assert.equal(await innenAnsicht.locator('img').evaluate((bild) => bild.naturalWidth > 0), true,
			'Innenkarte wird in der Kartenfläche geladen');
		const umgebung = innenAnsicht.getByRole('link', { name: 'Karte der Umgebung' });
		assert.match(await umgebung.getAttribute('href'), /vorkarte=268437716/,
			'Rückweg nennt die Außenkarte mit dem Eingang');
		assert.match(await umgebung.getAttribute('href'), /#map-268437716/);
		await context.close();
	} finally {
		await innenBrowser.close();
	}
	const direktBrowser = await chromium.launch({ channel: 'chrome' });
	try {
		for (const [lang, route, vendor, back] of [
			['de', 'karte', '70000002', 'Karte der Umgebung'],
			['en', 'map', '70000002', 'Surrounding map'],
			['fr', 'carte', '70000002', 'Carte des environs'],
		]) {
			const context = await direktBrowser.newContext({
				viewport: lang === 'de' ? { width: 1440, height: 1000 } : { width: 390, height: 844 },
			});
			const page = await context.newPage();
			const fehler = [];
			page.on('pageerror', (e) => fehler.push(e.message));
			await page.goto(base + '/' + lang + '/' + route +
				'/?innenkarte=1879048193&haendler=' + vendor +
				'&umgebung=268454625', { waitUntil: 'networkidle' });
			const innenAnsicht = page.locator('.innenkarte-ansicht');
			await innenAnsicht.waitFor({ state: 'visible' });
			await innenAnsicht.locator('img').evaluate((bild) => bild.decode());
			assert.match(await innenAnsicht.locator('img').getAttribute('src'), /1879048193\.webp/,
				lang + ': Händlerlink öffnet seine belegte Innenkarte');
			const punkt = innenAnsicht.locator('.innenkarte-haendlerpunkt.ausgewaehlt');
			await punkt.waitFor({ state: 'visible' });
			assert.equal(await punkt.getAttribute('href'), '/' + lang + '/' +
				(lang === 'de' ? 'haendler' : lang === 'en' ? 'vendor' : 'marchand') +
				'/' + vendor + '/');
			assert.equal(await innenAnsicht.locator('.innenkarte-filter input').isChecked(), false,
				lang + ': optionale Händlerfilter starten ausgeschaltet');
			const umgebung = innenAnsicht.getByRole('link', { name: back });
			assert.ok(await umgebung.count(), lang + ': direkter Händlerlink hat den Eingang als Rückweg');
			if (lang !== 'de') {
				assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
					true, lang + ': Innenkarte läuft mobil nicht horizontal über');
			}
			assert.deepEqual(fehler, [], lang);
			await context.close();
		}
	} finally {
		await direktBrowser.close();
	}
	/* Room layers: people, enemies and other points the client records inside
	   the room, drawn on the room picture and offered only where they exist. */
	const raumBrowser = await chromium.launch({ channel: 'chrome' });
	try {
		const context = await raumBrowser.newContext({ viewport: { width: 1440, height: 1000 } });
		const page = await context.newPage();
		const fehler = [];
		page.on('pageerror', (e) => fehler.push(e.message));
		await page.addInitScript(() => {
			try { localStorage.removeItem('mql.ebenen'); } catch (e) { /* egal */ }
		});
		await page.goto(base + '/de/karte/?innenkarte=1879223137&umgebung=268437716',
			{ waitUntil: 'networkidle' });
		const ansicht = page.locator('.innenkarte-ansicht');
		await ansicht.waitFor({ state: 'visible' });
		const schalter = await ansicht.locator('.innenkarte-ebene-schalter').allInnerTexts();
		assert.deepEqual(schalter.map((text) => text.split('\n')[0]),
			['Personen', 'Funde'], 'nur belegte Ebenen werden angeboten');
		assert.equal(await ansicht.locator('.innenkarte-ebene-schalter input:checked').count(), 0,
			'Raumebenen starten ausgeschaltet');
		await ansicht.locator('.innenkarte-ebene-schalter', { hasText: 'Personen' })
			.locator('input').check();
		await page.waitForTimeout(900);
		const gezeichnet = await page.evaluate(() => {
			const bild = document.querySelector('.innenkarte-ebene');
			const daten = bild.getContext('2d').getImageData(0, 0, bild.width, bild.height).data;
			let farbig = 0;
			for (let i = 3; i < daten.length; i += 4) { if (daten[i] > 0) { farbig += 1; } }
			return { farbig, gespeichert: JSON.parse(localStorage.getItem('mql.ebenen') || '{}') };
		});
		assert.ok(gezeichnet.farbig > 50, 'Personenpunkte werden auf der Innenkarte gezeichnet');
		assert.equal(gezeichnet.gespeichert.personen, true, 'Auswahl wird gespeichert');
		/* A dot names its kind and never a world coordinate. */
		const stelle = await page.evaluate(() => {
			const bild = document.querySelector('.innenkarte-ebene');
			const daten = bild.getContext('2d').getImageData(0, 0, bild.width, bild.height).data;
			const rahmen = bild.getBoundingClientRect();
			const sx = rahmen.width / bild.width, sy = rahmen.height / bild.height;
			for (let y = 0; y < bild.height; y += 1) {
				for (let x = 0; x < bild.width; x += 1) {
					if (daten[(y * bild.width + x) * 4 + 3] > 0) {
						return { x: rahmen.left + (x + 0.5) * sx, y: rahmen.top + (y + 0.5) * sy };
					}
				}
			}
			return null;
		});
		await page.mouse.click(stelle.x, stelle.y);
		await page.waitForTimeout(400);
		const tip = await page.locator('.ebenen-tip').innerText();
		assert.match(tip, /Personen|Stadtbewohner|Wächter|Händler/i, 'Punkt nennt seine Art');
		assert.doesNotMatch(tip, /[NSEW]\s*\d/, 'keine Weltkoordinate in einer Innenkarte');
		assert.deepEqual(fehler, []);
		await context.close();

		/* A room without any layer point keeps no empty switch bar. */
		const leer = await raumBrowser.newContext({ viewport: { width: 1440, height: 1000 } });
		const leerSeite = await leer.newPage();
		await leerSeite.goto(base + '/de/karte/?innenkarte=1879342514&umgebung=268437716',
			{ waitUntil: 'networkidle' });
		await leerSeite.locator('.innenkarte-ansicht').waitFor({ state: 'visible' });
		await leerSeite.waitForTimeout(600);
		assert.equal(await leerSeite.locator('.innenkarte-ebene-schalter').count(), 0,
			'ohne belegte Punkte keine leeren Schalter');
		await leer.close();
	} finally {
		await raumBrowser.close();
	}
	console.log('Kartenebenen: alle Prüfungen bestanden.');
})().catch((fehler) => { console.error(fehler); process.exit(1); });
