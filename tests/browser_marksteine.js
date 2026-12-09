'use strict';
/* Marksteine und Jäger-Lagerfeuerstätten als eigene Kartenfilter.
 *
 * Dunland trägt beide Arten: fünf Marksteine und sechs Lagerfeuerstätten.
 * Die alten Kartenzeichen 55/57 dürfen weder als Zeile noch als Marker
 * erscheinen; die beiden Ebenen bleiben die einzigen Schalter. Der Test prüft
 * außerdem die einmalige Übernahme alter `mql.notizen`-Zustände, die
 * Sammelaktionen der Kartenzeichen und den Relaunch.
 *
 *   NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_marksteine.js \
 *       http://127.0.0.1:8817
 */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817')
	.replace(/\/$/, '');
const KARTE = '#map-268447030';
const SPRACHEN = [
	{ lang: 'de', route: 'karte', marksteine: 'Marksteine',
		lagerfeuer: 'Jäger-Lagerfeuerstätten', arten: ['Markstein', 'Lagerfeuerstätte'] },
	{ lang: 'en', route: 'map', marksteine: 'Milestones',
		lagerfeuer: 'Hunter camp sites', arten: ['Milestone', 'Camp Site Fire'] },
	{ lang: 'fr', route: 'carte', marksteine: 'Points de repère',
		lagerfeuer: 'Feux de camp de chasseur', arten: ['Point de repère', 'Feu de camp'] },
];

async function stand(page) {
	return page.evaluate(() => {
		const bild = document.querySelector('.ebenen-ebene');
		if (!bild) { return null; }
		const daten = bild.getContext('2d').getImageData(0, 0, bild.width, bild.height).data;
		let farbig = 0;
		for (let i = 3; i < daten.length; i += 4) { if (daten[i] > 200) { farbig += 1; } }
		return {
			farbig,
			notizen: document.querySelectorAll('.notizen-ebene img.notiz').length,
			altZeichen: [...document.querySelectorAll('.notizen-ebene img.notiz')]
				.filter((bild) => /\/5[57]\.png/.test(bild.getAttribute('src') || '')).length,
			gespeichert: JSON.parse(window.localStorage.getItem('mql.ebenen') || 'null'),
			notizenStand: JSON.parse(window.localStorage.getItem('mql.notizen') || 'null'),
		};
	});
}

/* Die sichtbare Füllfläche der beiden Formen in CSS-Pixeln. Die Karte ist
 * 18-px-Aufgabenpunkten nachempfunden; eine Raute unter 18 px wäre wieder
 * ein Punkt statt eines Symbols. */
async function markerGroessen(page) {
	return page.evaluate(() => {
		const bild = document.querySelector('.ebenen-ebene');
		const rahmen = bild.getBoundingClientRect();
		const daten = bild.getContext('2d').getImageData(0, 0, bild.width, bild.height).data;
		const faktor = rahmen.width / bild.width;
		function groesste(cr, cg, cb) {
			const gesehen = new Uint8Array(bild.width * bild.height);
			let beste = null;
			for (let y = 0; y < bild.height; y += 1) {
				for (let x = 0; x < bild.width; x += 1) {
					const i = y * bild.width + x;
					if (gesehen[i]) { continue; }
					const j = i * 4;
					if (!(daten[j] === cr && daten[j + 1] === cg && daten[j + 2] === cb &&
						daten[j + 3] > 200)) { continue; }
					const stapel = [i];
					let minx = x, maxx = x, miny = y, maxy = y, anzahl = 0;
					gesehen[i] = 1;
					while (stapel.length) {
						const k = stapel.pop(), kx = k % bild.width, ky = (k - kx) / bild.width;
						anzahl += 1;
						minx = Math.min(minx, kx); maxx = Math.max(maxx, kx);
						miny = Math.min(miny, ky); maxy = Math.max(maxy, ky);
						for (const [ox, oy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
							const nx = kx + ox, ny = ky + oy;
							if (nx < 0 || ny < 0 || nx >= bild.width || ny >= bild.height) { continue; }
							const ni = ny * bild.width + nx;
							if (gesehen[ni]) { continue; }
							const nj = ni * 4;
							if (daten[nj] === cr && daten[nj + 1] === cg && daten[nj + 2] === cb &&
								daten[nj + 3] > 200) { gesehen[ni] = 1; stapel.push(ni); }
						}
					}
					const masse = { anzahl, w: (maxx - minx + 1) * faktor,
						h: (maxy - miny + 1) * faktor };
					if (!beste || masse.anzahl > beste.anzahl) { beste = masse; }
				}
			}
			return beste;
		}
		return { raute: groesste(127, 176, 214), dreieck: groesste(226, 112, 58) };
	});
}

async function zeile(page, ebene) {
	const knoten = page.locator('.ebenen-zeile[data-ebene="' + ebene + '"]');
	await knoten.waitFor({ state: 'visible' });
	return {
		name: (await knoten.locator('.ebenen-name').innerText()).trim(),
		zahl: (await knoten.locator('.ebenen-zahl').innerText()).trim(),
		checked: await knoten.locator('input').isChecked(),
	};
}

async function notizCodes(page) {
	return page.$$eval('.ebenen-gruppe input[data-code]',
		(knoten) => knoten.map((haken) => haken.getAttribute('data-code')));
}

async function panelOeffnen(page) {
	// On the phone the map lives behind the "Karte" tab of the one-column shell.
	if (!(await page.locator('#notizen-knopf').isVisible())) {
		const karteTab = page.locator('#mobil-reiter button[data-pane="karte"]');
		if (await karteTab.count()) {
			await karteTab.click();
			await page.waitForTimeout(500);
		}
	}
	await page.click('#notizen-knopf');
	await page.locator('.ebenen-zeile[data-ebene="marksteine"]').waitFor({ state: 'visible' });
	await page.waitForTimeout(300);
}

async function gruppeOeffnen(page) {
	await page.evaluate(() => {
		const gruppe = document.querySelector('.ebenen-gruppe');
		if (gruppe) { gruppe.open = true; }
	});
}

/* A painted dot of the layer canvas: click it and read its tooltip. */
async function punktOeffnen(page) {
	const stelle = await page.evaluate(() => {
		const bild = document.querySelector('.ebenen-ebene');
		const daten = bild.getContext('2d').getImageData(0, 0, bild.width, bild.height).data;
		const rahmen = bild.getBoundingClientRect();
		const sx = rahmen.width / bild.width, sy = rahmen.height / bild.height;
		for (let y = 0; y < bild.height; y += 1) {
			for (let x = 0; x < bild.width; x += 1) {
				if (daten[(y * bild.width + x) * 4 + 3] > 200) {
					return { x: rahmen.left + (x + 0.5) * sx, y: rahmen.top + (y + 0.5) * sy };
				}
			}
		}
		return null;
	});
	assert.ok(stelle, 'eine gezeichnete Stelle gefunden');
	await page.mouse.click(stelle.x, stelle.y);
	await page.waitForTimeout(400);
	return (await page.locator('.ebenen-tip').innerText()).trim();
}

async function karteOeffnen(browser, sprache, ansicht, design, speicher) {
	const context = await browser.newContext({ viewport: ansicht });
	await context.addInitScript(({ thema, speicher }) => {
		try {
			// Clear once per context, not again on the deliberate reload.
			if (!sessionStorage.getItem('llb.test.bereit')) {
				localStorage.removeItem('mql.ebenen');
				localStorage.removeItem('mql.notizen');
				if (speicher) {
					Object.keys(speicher).forEach((schluessel) => {
						localStorage.setItem(schluessel, speicher[schluessel]);
					});
				}
				sessionStorage.setItem('llb.test.bereit', '1');
			}
			localStorage.setItem('mql.theme', thema);
		} catch (e) { /* egal */ }
	}, { thema: design, speicher: speicher || null });
	const page = await context.newPage();
	const fehler = [];
	page.on('pageerror', (e) => fehler.push(e.message));
	await page.goto(base + '/' + sprache.lang + '/' + sprache.route + '/' + KARTE,
		{ waitUntil: 'networkidle' });
	await page.waitForTimeout(1000);
	return { context, page, fehler };
}

async function pruefeKartenzeichen(page, sprache) {
	await page.waitForFunction(
		() => document.querySelectorAll('.ebenen-gruppe input[data-code]').length === 21,
		null, { timeout: 5000 });
	const codes = await notizCodes(page);
	assert.equal(codes.length, 21, sprache.lang + ': 21 Kartenzeichen bleiben');
	assert.ok(!codes.includes('55') && !codes.includes('57'),
		sprache.lang + ': Markstein/Lager sind keine Kartenzeichen mehr');
	const leer = await stand(page);
	assert.equal(leer.altZeichen, 0, sprache.lang + ': keine alten 55/57-Zeichen gezeichnet');
}

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		/* DE, Desktop, dunkel: Zeilen, beide Ebenen, Relaunch, Sammelaktionen. */
		const de = SPRACHEN[0];
		const lauf = await karteOeffnen(browser, de, { width: 1440, height: 1000 }, 'dark');
		const { page } = lauf;
		await panelOeffnen(page);
		await pruefeKartenzeichen(page, de);

		const marksteine = await zeile(page, 'marksteine');
		const lagerfeuer = await zeile(page, 'lagerfeuer');
		assert.equal(marksteine.name, de.marksteine);
		assert.equal(lagerfeuer.name, de.lagerfeuer);
		assert.equal(marksteine.zahl, '5', 'fünf Marksteine auf Dunland');
		assert.equal(lagerfeuer.zahl, '6', 'sechs Lagerfeuerstätten auf Dunland');

		/* Marksteine allein. */
		await page.locator('.ebenen-zeile[data-ebene="marksteine"] input').check();
		await page.waitForTimeout(900);
		const nurMarksteine = await stand(page);
		assert.ok(nurMarksteine.farbig > 100, 'Marksteine werden gezeichnet');
		assert.equal(nurMarksteine.gespeichert.marksteine, true, 'Marksteine gespeichert');
		assert.equal(nurMarksteine.altZeichen, 0);
		await page.screenshot({ path: process.env.HOME + '/.cache/llb-marksteine-de-dunkel.png',
			fullPage: false });

		/* Lagerfeuer dazu: beide zeichnen, Größe und Tooltip stimmen. */
		await page.locator('.ebenen-zeile[data-ebene="lagerfeuer"] input').check();
		await page.waitForTimeout(900);
		const beide = await stand(page);
		assert.ok(beide.farbig > nurMarksteine.farbig, 'beide Ebenen zeichnen');
		assert.equal(beide.gespeichert.lagerfeuer, true, 'Lagerfeuer gespeichert');
		assert.equal(beide.altZeichen, 0);
		const tip = await punktOeffnen(page);
		assert.ok(de.arten.some((art) => tip.includes(art)), 'Punkt nennt seine Art: ' + tip);
		assert.match(tip, /\d+(?:\.\d+)?\s*[NSEW]/, 'Punkt nennt eine Weltkoordinate');
		const groessen = await markerGroessen(page);
		assert.ok(groessen.raute && groessen.raute.w >= 18 && groessen.raute.h >= 18,
			'Markstein-Raute ist kein Punkt mehr: ' + JSON.stringify(groessen.raute));
		assert.ok(groessen.dreieck && groessen.dreieck.w >= 20 && groessen.dreieck.h >= 18,
			'Lagerfeuer-Dreieck ist kein Punkt mehr: ' + JSON.stringify(groessen.dreieck));
		console.log('Markergrößen (Füllfläche, CSS px): Raute ' +
			groessen.raute.w.toFixed(1) + '×' + groessen.raute.h.toFixed(1) + ', Dreieck ' +
			groessen.dreieck.w.toFixed(1) + '×' + groessen.dreieck.h.toFixed(1));
		await page.keyboard.press('Escape');
		await page.screenshot({ path: process.env.HOME + '/.cache/llb-marksteine-de-beide.png',
			fullPage: false });

		/* Relaunch behält beide Ebenen, ohne alte Zeichen zurückzubringen. */
		await page.reload({ waitUntil: 'networkidle' });
		await page.waitForTimeout(900);
		await panelOeffnen(page);
		await pruefeKartenzeichen(page, de);
		assert.equal((await zeile(page, 'marksteine')).checked, true, 'Marksteine nach Relaunch');
		assert.equal((await zeile(page, 'lagerfeuer')).checked, true, 'Lagerfeuer nach Relaunch');
		const nachRelaunch = await stand(page);
		assert.equal(nachRelaunch.altZeichen, 0);

		/* Sammelaktionen wirken nur auf die 21 Kartenzeichen. */
		await gruppeOeffnen(page);
		await page.check('input[data-code="51"]');
		await page.waitForTimeout(300);
		await page.click('#notizen-alle');
		await page.waitForTimeout(500);
		const alle = await page.$$eval('.ebenen-gruppe input[data-code]',
			(ks) => ks.filter((k) => k.checked).length);
		assert.equal(alle, 21, 'Alle Zeichen setzt 21 Kartenzeichen');
		let sammel = await stand(page);
		assert.equal(sammel.gespeichert.marksteine, true, 'Sammelaktion lässt Marksteine unberührt');
		assert.equal(sammel.gespeichert.lagerfeuer, true, 'Sammelaktion lässt Lagerfeuer unberührt');
		assert.equal(sammel.altZeichen, 0);
		await page.click('#notizen-keine');
		await page.waitForTimeout(500);
		const keine = await page.$$eval('.ebenen-gruppe input[data-code]',
			(ks) => ks.filter((k) => k.checked).length);
		assert.equal(keine, 0, 'Zeichen löschen leert 21 Kartenzeichen');
		sammel = await stand(page);
		assert.equal(sammel.gespeichert.marksteine, true);
		assert.equal(sammel.gespeichert.lagerfeuer, true);

		/* Ausschalten räumt die Ebenen ab und bringt keine alten Zeichen. */
		await page.locator('.ebenen-zeile[data-ebene="marksteine"] input').uncheck();
		await page.locator('.ebenen-zeile[data-ebene="lagerfeuer"] input').uncheck();
		await page.waitForTimeout(900);
		const aus = await stand(page);
		assert.equal(aus.farbig, 0, 'keine Ebenenpunkte mehr');
		assert.equal(aus.altZeichen, 0);
		assert.equal(aus.gespeichert.marksteine, false);
		assert.equal(aus.gespeichert.lagerfeuer, false);
		assert.deepEqual(lauf.fehler, []);
		await lauf.context.close();

		/* Migration: alte 55/57-Zustände werden einmalig übernommen. */
		const mig = await karteOeffnen(browser, de, { width: 1440, height: 1000 }, 'dark', {
			'mql.notizen': JSON.stringify({ 55: true, 57: true, 51: true }),
		});
		await panelOeffnen(mig.page);
		await pruefeKartenzeichen(mig.page, de);
		const migStand = await stand(mig.page);
		assert.equal(migStand.gespeichert.marksteine, true, 'alte 55-Auswahl wird Marksteine');
		assert.equal(migStand.gespeichert.lagerfeuer, true, 'alte 57-Auswahl wird Lagerfeuer');
		assert.deepEqual(Object.keys(migStand.notizenStand || {}), ['51'],
			'alte 55/57-Schlüssel sind entfernt, 51 bleibt');
		assert.equal((await zeile(mig.page, 'marksteine')).checked, true);
		assert.equal((await zeile(mig.page, 'lagerfeuer')).checked, true);
		assert.deepEqual(mig.fehler, []);
		await mig.context.close();

		/* Ein ausdrückliches false des neuen Schlüssels gewinnt. */
		const stumm = await karteOeffnen(browser, de, { width: 1440, height: 1000 }, 'dark', {
			'mql.notizen': JSON.stringify({ 55: true, 57: true }),
			'mql.ebenen': JSON.stringify({ marksteine: false, lagerfeuer: false }),
		});
		await panelOeffnen(stumm.page);
		await pruefeKartenzeichen(stumm.page, de);
		const stummStand = await stand(stumm.page);
		assert.equal(stummStand.gespeichert.marksteine, false, 'explizites false bleibt false');
		assert.equal(stummStand.gespeichert.lagerfeuer, false, 'explizites false bleibt false');
		assert.deepEqual(Object.keys(stummStand.notizenStand || {}), [],
			'alte Schlüssel sind entfernt');
		assert.deepEqual(stumm.fehler, []);
		await stumm.context.close();

		/* DE, hell: dieselben Schalter zeichnen auch auf der hellen Karte. */
		const hell = await karteOeffnen(browser, de, { width: 1440, height: 1000 }, 'light');
		await panelOeffnen(hell.page);
		await pruefeKartenzeichen(hell.page, de);
		for (const ebene of ['marksteine', 'lagerfeuer']) {
			await hell.page.locator('.ebenen-zeile[data-ebene="' + ebene + '"] input').check();
		}
		await hell.page.waitForTimeout(900);
		const hellStand = await stand(hell.page);
		assert.ok(hellStand.farbig > 100, 'Ebenen zeichnen im hellen Design');
		assert.equal(hellStand.altZeichen, 0);
		assert.deepEqual(hell.fehler, []);
		await hell.context.close();

		/* EN und FR mobil: Beschriftung, Zahl, beide Ebenen, kein Überlauf. */
		for (const sprache of SPRACHEN.slice(1)) {
			const mobil = await karteOeffnen(browser, sprache, { width: 390, height: 844 }, 'dark');
			const seite = mobil.page;
			await panelOeffnen(seite);
			await pruefeKartenzeichen(seite, sprache);
			assert.equal((await zeile(seite, 'marksteine')).name, sprache.marksteine);
			assert.equal((await zeile(seite, 'lagerfeuer')).name, sprache.lagerfeuer);
			assert.equal((await zeile(seite, 'marksteine')).zahl, '5');
			assert.equal((await zeile(seite, 'lagerfeuer')).zahl, '6');
			for (const ebene of ['marksteine', 'lagerfeuer']) {
				await seite.locator('.ebenen-zeile[data-ebene="' + ebene + '"] input').check();
			}
			await seite.waitForTimeout(900);
			const mobilStand = await stand(seite);
			assert.ok(mobilStand.farbig > 100, sprache.lang + ': Ebenen zeichnen mobil');
			assert.equal(mobilStand.gespeichert.marksteine, true);
			assert.equal(mobilStand.gespeichert.lagerfeuer, true);
			assert.equal(mobilStand.altZeichen, 0);
			assert.equal(await seite.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
				true, sprache.lang + ': kein horizontaler Überlauf');
			const breite = await seite.$eval('#notizen-feld', (n) => n.getBoundingClientRect());
			assert.ok(breite.width <= 390, sprache.lang + ': Panel bleibt im Bild');
			await seite.screenshot({ path: process.env.HOME + '/.cache/llb-marksteine-' +
				sprache.lang + '-mobil.png', fullPage: false });
			assert.deepEqual(mobil.fehler, [], sprache.lang);
			await mobil.context.close();
		}

		/* DE mobil: die langen Beschriftungen bleiben lesbar. */
		const deMobil = await karteOeffnen(browser, de, { width: 390, height: 844 }, 'dark');
		await panelOeffnen(deMobil.page);
		await pruefeKartenzeichen(deMobil.page, de);
		const namen = await deMobil.page.$$eval('.ebenen-zeile .ebenen-name',
			(knoten) => knoten.map((k) => k.textContent.trim()));
		assert.ok(namen.includes(de.marksteine) && namen.includes(de.lagerfeuer));
		assert.equal(await deMobil.page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
			true, 'DE mobil ohne Überlauf');
		assert.deepEqual(deMobil.fehler, []);
		await deMobil.context.close();

		/* Übergang: ein alter notizen-de.js-Datensatz mit 55/57 darf weder
		   Zeile noch Pin liefern; die Auswahl wird trotzdem übernommen. */
		const altDatei = path.join(__dirname, '..', 'web', 'notizen-de.js');
		const altLayer = path.join(__dirname, '..', 'web', 'kartenebenen', '268447030-marksteine.js');
		const altText = fs.readFileSync(altDatei, 'utf8');
		const altDaten = JSON.parse(altText.slice(altText.indexOf('{'), altText.lastIndexOf('}') + 1));
		const layerText = fs.readFileSync(altLayer, 'utf8');
		const layerPunkte = JSON.parse(layerText.slice(layerText.indexOf('['), layerText.lastIndexOf(']') + 1));
		const [altLat, altLon] = layerPunkte[0];
		altDaten.k.push([55, 'Markstein'], [57, 'Lager']);
		altDaten.p.push([268447030, altLat, altLon, 55, 'Markstein', ''],
			[268447030, altLat, altLon, 57, 'Lagerfeuerstätte', '']);
		const altBody = 'window.MQL_NOTIZEN = ' + JSON.stringify(altDaten) + ';';
		const altContext = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
		await altContext.addInitScript(() => {
			try {
				localStorage.removeItem('mql.ebenen');
				localStorage.setItem('mql.notizen', JSON.stringify({ 55: true, 57: true, 51: true }));
			} catch (e) { /* egal */ }
		});
		const altPage = await altContext.newPage();
		await altPage.route('**/notizen-de.js*', (route) => route.fulfill({
			status: 200, contentType: 'application/javascript', body: altBody,
		}));
		await altPage.goto(base + '/de/karte/' + KARTE, { waitUntil: 'networkidle' });
		await altPage.waitForTimeout(1000);
		await panelOeffnen(altPage);
		await pruefeKartenzeichen(altPage, de);
		const altStand = await stand(altPage);
		assert.equal(altStand.gespeichert.marksteine, true, 'alter Datensatz migriert Marksteine');
		assert.equal(altStand.gespeichert.lagerfeuer, true, 'alter Datensatz migriert Lagerfeuer');
		assert.equal(altStand.altZeichen, 0, 'alter Datensatz zeichnet 55/57 nicht');
		assert.deepEqual(Object.keys(altStand.notizenStand || {}), ['51']);
		await altContext.close();

		console.log('Marksteine: 5 / Lagerfeuer: 6 auf Dunland; 21 Kartenzeichen, ' +
			'Migration, Relaunch und Sammelaktionen, DE/EN/FR, Desktop und mobil geprüft.');
	} finally {
		await browser.close();
	}
})().catch((fehler) => { console.error(fehler); process.exit(1); });
