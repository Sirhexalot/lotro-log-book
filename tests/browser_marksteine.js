'use strict';
/* Marksteine und Jäger-Lagerfeuerstätten als eigene Kartenfilter.
 *
 * Dunland trägt beide Arten und die passenden Kartenzeichen: fünf Marksteine,
 * sechs Lagerfeuerstätten, sieben „Markstein“- und sechs „Lagerfeuerstätte“-
 * Zeichen. Der Test schaltet die Zeichen und danach die beiden Ebenen einzeln
 * und gemeinsam ein: jede Ebene zeichnet, die Auswahl bleibt gespeichert, und
 * ein Zeichen weicht genau dort, wo die Ebene denselben Platz zeichnet.
 *
 *   NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_marksteine.js \
 *       http://127.0.0.1:8817
 */
const assert = require('node:assert/strict');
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
			gespeichert: JSON.parse(window.localStorage.getItem('mql.ebenen') || 'null'),
		};
	});
}

/* Die sichtbare Füllfläche der beiden Formen in CSS-Pixeln. Die Karte ist
 * 18-px-Aufgabenpunkten nachempfunden; eine Raute unter 14 px wäre wieder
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
	};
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

async function karteOeffnen(browser, sprache, ansicht, design) {
	const context = await browser.newContext({ viewport: ansicht });
	await context.addInitScript((thema) => {
		try {
			localStorage.removeItem('mql.ebenen');
			localStorage.removeItem('mql.notizen');
			localStorage.setItem('mql.theme', thema);
		} catch (e) { /* egal */ }
	}, design);
	const page = await context.newPage();
	const fehler = [];
	page.on('pageerror', (e) => fehler.push(e.message));
	await page.goto(base + '/' + sprache.lang + '/' + sprache.route + '/' + KARTE,
		{ waitUntil: 'networkidle' });
	await page.waitForTimeout(1000);
	return { context, page, fehler };
}

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		/* DE, Desktop, dunkel: Zeichen, beide Ebenen einzeln und zusammen. */
		const de = SPRACHEN[0];
		const lauf = await karteOeffnen(browser, de, { width: 1440, height: 1000 }, 'dark');
		const { page } = lauf;
		await panelOeffnen(page);

		const marksteine = await zeile(page, 'marksteine');
		const lagerfeuer = await zeile(page, 'lagerfeuer');
		assert.equal(marksteine.name, de.marksteine);
		assert.equal(lagerfeuer.name, de.lagerfeuer);
		assert.equal(marksteine.zahl, '5', 'fünf Marksteine auf Dunland');
		assert.equal(lagerfeuer.zahl, '6', 'sechs Lagerfeuerstätten auf Dunland');

		/* Die Kartenzeichen beider Arten einschalten: 7 + 6 Zeichen. */
		await page.click('.ebenen-gruppe summary');
		await page.check('input[data-code="55"]');
		await page.check('input[data-code="57"]');
		await page.waitForTimeout(600);
		const zeichen = await stand(page);
		assert.equal(zeichen.notizen, 13, 'sieben Markstein- und sechs Lagerfeuerzeichen');

		/* Marksteine allein: fünf Zeichen weichen, die Ebene zeichnet. */
		await page.locator('.ebenen-zeile[data-ebene="marksteine"] input').check();
		await page.waitForTimeout(900);
		const nurMarksteine = await stand(page);
		assert.equal(nurMarksteine.notizen, 8, 'fünf Marksteinzeichen weichen der Ebene');
		assert.ok(nurMarksteine.farbig > 10, 'Marksteine werden gezeichnet');
		assert.equal(nurMarksteine.gespeichert.marksteine, true, 'Marksteine gespeichert');
		await page.screenshot({ path: process.env.HOME + '/.cache/llb-marksteine-de-dunkel.png',
			fullPage: false });

		/* Lagerfeuer allein dazu: die sechs Lagerfeuerzeichen weichen. */
		await page.locator('.ebenen-zeile[data-ebene="lagerfeuer"] input').check();
		await page.waitForTimeout(900);
		const beide = await stand(page);
		assert.equal(beide.notizen, 2, 'nur die zwei Zeichen ohne eigene Ebene bleiben');
		assert.ok(beide.farbig > nurMarksteine.farbig, 'beide Ebenen zeichnen');
		assert.equal(beide.gespeichert.lagerfeuer, true, 'Lagerfeuer gespeichert');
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

		/* Ausschalten stellt die Zeichen wieder her. */
		await page.click('#notizen-knopf');
		await page.waitForTimeout(300);
		await page.locator('.ebenen-zeile[data-ebene="marksteine"] input').uncheck();
		await page.locator('.ebenen-zeile[data-ebene="lagerfeuer"] input').uncheck();
		await page.waitForTimeout(900);
		const aus = await stand(page);
		assert.equal(aus.notizen, 13, 'beide Zeichen kehren zurück');
		assert.equal(aus.gespeichert.marksteine, false);
		assert.equal(aus.gespeichert.lagerfeuer, false);
		assert.equal(aus.farbig, 0, 'keine Ebenenpunkte mehr');
		assert.deepEqual(lauf.fehler, []);
		await lauf.context.close();

		/* DE, hell: dieselben Schalter zeichnen auch auf der hellen Karte. */
		const hell = await karteOeffnen(browser, de, { width: 1440, height: 1000 }, 'light');
		await panelOeffnen(hell.page);
		for (const ebene of ['marksteine', 'lagerfeuer']) {
			await hell.page.locator('.ebenen-zeile[data-ebene="' + ebene + '"] input').check();
		}
		await hell.page.waitForTimeout(900);
		const hellStand = await stand(hell.page);
		assert.ok(hellStand.farbig > 10, 'Ebenen zeichnen im hellen Design');
		assert.deepEqual(hell.fehler, []);
		await hell.context.close();

		/* EN und FR mobil: Beschriftung, Zahl, beide Ebenen, kein Überlauf. */
		for (const sprache of SPRACHEN.slice(1)) {
			const mobil = await karteOeffnen(browser, sprache, { width: 390, height: 844 }, 'dark');
			const seite = mobil.page;
			await panelOeffnen(seite);
			assert.equal((await zeile(seite, 'marksteine')).name, sprache.marksteine);
			assert.equal((await zeile(seite, 'lagerfeuer')).name, sprache.lagerfeuer);
			assert.equal((await zeile(seite, 'marksteine')).zahl, '5');
			assert.equal((await zeile(seite, 'lagerfeuer')).zahl, '6');
			for (const ebene of ['marksteine', 'lagerfeuer']) {
				await seite.locator('.ebenen-zeile[data-ebene="' + ebene + '"] input').check();
			}
			await seite.waitForTimeout(900);
			const mobilStand = await stand(seite);
			assert.ok(mobilStand.farbig > 10, sprache.lang + ': Ebenen zeichnen mobil');
			assert.equal(mobilStand.gespeichert.marksteine, true);
			assert.equal(mobilStand.gespeichert.lagerfeuer, true);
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
		const namen = await deMobil.page.$$eval('.ebenen-zeile .ebenen-name',
			(knoten) => knoten.map((k) => k.textContent.trim()));
		assert.ok(namen.includes(de.marksteine) && namen.includes(de.lagerfeuer));
		assert.equal(await deMobil.page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
			true, 'DE mobil ohne Überlauf');
		assert.deepEqual(deMobil.fehler, []);
		await deMobil.context.close();

		console.log('Marksteine: 5 / Lagerfeuer: 6 auf Dunland, einzeln und gemeinsam, ' +
			'DE/EN/FR, Desktop und mobil geprüft.');
	} finally {
		await browser.close();
	}
})().catch((fehler) => { console.error(fehler); process.exit(1); });
