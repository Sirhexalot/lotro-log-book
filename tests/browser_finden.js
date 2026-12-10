'use strict';
/*
 * The shared quest-and-deed finder, in a real browser.
 *
 * One surface, two typed addresses: the switch swaps the path and carries the
 * shared facets (name search, progress, region/landscape) into the other
 * address. Facets only one side knows are dropped, a direct link with foreign
 * parameters never filters and gets a clean address, and an empty result keeps
 * its active filters visible with a per-filter and an all-filters way back.
 *
 * Usage: node tests/browser_finden.js [http://127.0.0.1:8817]
 */
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const basis = (process.argv[2] || 'http://127.0.0.1:8817').replace(/\/$/, '');
const SPRACHEN = [
	{ lang: 'de', q: '/de/finden/', d: '/de/finden/taten/', h1: 'Aufgaben & Taten finden',
	  start: 'Startseite', tat: 'Taten', leer: /Keine passenden/, erledigt: 'Erledigt',
	  zurueck: 'Zurücksetzen', troll: 'Trollhöhen', taten: 75,
	  // Ohne Spielstand verbirgt die Filterleiste „Fortschritt“; mit Spielstand
	  // deckt browser_filter_alle.js die Gruppe zusätzlich ab.
	  gruppen: ['Region und Landschaft', 'Thema', 'Klasse', 'Herkunft', 'Merkmale', 'Stufe'],
	  tatgruppen: ['Region und Landschaft', 'Tatenart', 'Belohnung'] },
	{ lang: 'en', q: '/en/find/', d: '/en/find/deeds/', h1: 'Find quests & deeds',
	  start: 'Home', tat: 'Deeds', leer: /No matching/, erledigt: 'Completed',
	  zurueck: 'Reset', troll: 'Trollshaws', taten: 75,
	  gruppen: ['Region and landscape', 'Topic', 'Class', 'Origin', 'Properties', 'Level'],
	  tatgruppen: ['Region and landscape', 'Deed kind', 'Reward'] },
	{ lang: 'fr', q: '/fr/trouver/', d: '/fr/trouver/prouesses/', h1: 'Trouver quêtes et prouesses',
	  start: 'Accueil', tat: 'Prouesses', leer: /Aucune/, erledigt: 'Terminée',
	  zurueck: 'Réinitialiser', troll: 'Hauts des Trolls', taten: 75,
	  gruppen: ['Région et zone', 'Thème', 'Classe', 'Origine', 'Caractéristiques', 'Niveau'],
	  tatgruppen: ['Région et zone', 'Type de prouesse', 'Récompense'] },
];

async function zeilen(page) {
	return page.locator('#finden button.gs-zeile, #finden a.gs-zeile, #finden .finder-treffer').count();
}
async function gruppen(page) {
	return (await page.locator('#finden .filter-group-heading').allInnerTexts()).join(' | ');
}
async function chips(page) {
	return (await page.locator('#finden .filter-chips button').allInnerTexts()).map(text => text.replace(/\s*×$/, ''));
}
/** A character with exactly one finished quest and one finished deed. */
async function spielstand(context) {
	await context.addInitScript(() => localStorage.setItem('mql.charaktere', JSON.stringify({
		aktiv: 'T|T|T',
		liste: {'T|T|T': {key: 'T|T|T', name: 'Test', server: 'T',
			quests: ['70047A58'], deeds: ['70018A4F'], rezepte: [], handwerk: {}, ruf: [],
			importMeta: {quests: true, deeds: true}}},
	})));
}

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	const fehler = [];
	try {
		for (const breite of [1440, 390]) {
			const page = await browser.newPage({ viewport: { width: breite, height: 900 } });
			const konsole = [];
			page.on('pageerror', (error) => konsole.push(String(error)));
			page.on('console', (message) => { if (message.type() === 'error') konsole.push(message.text()); });
			for (const w of SPRACHEN) {
				// Aufgaben-Seite: Titel, Krumbe, Liste, Facetten.
				await page.goto(basis + w.q, { waitUntil: 'networkidle' });
				assert.match(await page.innerText('main h1'), new RegExp(w.h1), w.lang);
				const krumbe = (await page.locator('.huelle-pfad .katalog-pfad').innerText()).replace(/\s+/g, ' ');
				assert.equal(krumbe, w.start + ' › ' + w.h1, 'Krumbe ohne Familienwiederholung: ' + w.lang);
				assert.ok(await zeilen(page) >= 20, 'Aufgabenliste: ' + w.lang);
				for (const name of w.gruppen) {
					assert.ok((await gruppen(page)).includes(name), `Facette ${name} fehlt: ${w.lang}`);
				}
				// Umschalter mit gesetzter Suche: Pfad wechselt, q bleibt.
				await page.goto(basis + w.q + '?q=ring', { waitUntil: 'networkidle' });
				assert.deepEqual(await page.locator('.finden-umschalter a').evaluateAll(
					(as) => as.map((a) => a.getAttribute('href'))),
				[w.q + '?q=ring', w.d + '?q=ring'], 'Links tragen die Suche: ' + w.lang);
				await page.locator('.finden-umschalter a', { hasText: w.tat }).first().click();
				await page.waitForLoadState('networkidle');
				assert.ok(page.url().includes(w.d + '?q=ring'), 'Umschalter hält q: ' + page.url());
				assert.ok(await zeilen(page) >= 1, 'Tatenliste nach Suche: ' + w.lang);
				for (const name of w.tatgruppen) {
					assert.ok((await gruppen(page)).includes(name), `Facette ${name} fehlt: ${w.lang}`);
				}
				const tatOptionen = await page.locator('#finden input[type=checkbox]').evaluateAll(
					(nodes) => nodes.map((n) => n.value).filter(Boolean));
				assert.ok(tatOptionen.length >= 2, 'belegte Taten-Facetten: ' + w.lang);
				// Leertreffer über die Kopfzeile der Liste.
				const suche = page.locator('#finden .filter-ui input[type=search]').first();
				await suche.fill('zzzqqq');
				await page.waitForTimeout(900);
				assert.match(await page.innerText('#finden'), w.leer, 'Leertreffer: ' + w.lang);
				await suche.fill('ring');
				await page.waitForTimeout(900);
				// Zurück führt über die gefilterte Taten-Seite auf die Aufgaben-Seite.
				for (let schritt = 0; schritt < 3 && !page.url().includes(w.q + '?q=ring'); schritt += 1) {
					await page.goBack();
					await page.waitForTimeout(500);
				}
				assert.ok(page.url().includes(w.q + '?q=ring'), 'Zurück: ' + page.url());
				await page.goForward();
				await page.waitForTimeout(500);
				assert.ok(page.url().includes(w.d), 'Vorwärts: ' + page.url());
				// Direktlink auf die Taten-Variante: gleiche Oberfläche, gleicher Titel.
				await page.goto(basis + w.d, { waitUntil: 'networkidle' });
				assert.match(await page.innerText('main h1'), new RegExp(w.h1), 'Titel auf der Taten-Seite: ' + w.lang);
				// Kein horizontaler Überlauf.
				const ueberlauf = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
				assert.ok(ueberlauf <= 1, `Überlauf ${ueberlauf}px: ${w.lang}@${breite}`);
			}
			assert.deepEqual(konsole, [], 'keine Konsolenfehler: ' + breite);
			await page.close();
		}

		// Gemeinsame Facetten wandern, typfremde fallen weg - auch im Dialog
		// der schmalen Ansicht.
		for (const breite of [1440, 390]) {
		for (const w of SPRACHEN) {
			const context = await browser.newContext({ viewport: { width: breite, height: 900 } });
			await spielstand(context);
			const page = await context.newPage();
			const konsole = [];
			page.on('pageerror', (error) => konsole.push(String(error)));
			// Fortschritt: ein erledigter Eintrag auf beiden Seiten.
			await page.goto(basis + w.q + '?status=done', { waitUntil: 'networkidle' });
			await page.waitForTimeout(1000);
			assert.equal(await zeilen(page), 1, 'Fortschritt filtert Aufgaben: ' + w.lang);
			assert.ok((await chips(page)).includes(w.erledigt), 'Fortschritt-Chip: ' + w.lang);
			await page.locator('.finden-umschalter a', { hasText: w.tat }).first().click();
			await page.waitForLoadState('networkidle');
			await page.waitForTimeout(1000);
			assert.ok(page.url().includes(w.d + '?status=done'), 'Fortschritt wandert: ' + w.lang);
			assert.equal(await zeilen(page), 1, 'Fortschritt filtert Taten: ' + w.lang);
			assert.ok((await chips(page)).includes(w.erledigt), 'Fortschritt-Chip auf Taten: ' + w.lang);
			// Ziel verfehlt: 0 Treffer, beide Filter sichtbar, einzeln und alle zurück.
			const suche = page.locator('#finden .filter-ui input[type=search]').first();
			await suche.fill('zzzqqq');
			await page.waitForTimeout(900);
			assert.match(await page.innerText('#finden'), w.leer, 'ehrliche 0 Treffer: ' + w.lang);
			assert.deepEqual(await chips(page), [w.erledigt, 'zzzqqq'], 'aktive Filter sichtbar: ' + w.lang);
			await page.locator('#finden .filter-chips button').last().click();
			await page.waitForTimeout(800);
			assert.equal(await zeilen(page), 1, 'einzelne Rücknahme: ' + w.lang);
			const oeffnen = page.locator('#finden .filter-open:visible');
			if (await oeffnen.count()) { await oeffnen.click(); await page.waitForTimeout(400); }
			await page.locator('#finden .filter-panel button').last().click();
			await page.waitForTimeout(800);
			assert.equal(await zeilen(page), 50, 'alle zurücknehmen: ' + w.lang);
			assert.ok(!page.url().includes('status=done'), 'Rücknahme räumt die Adresse: ' + w.lang);
			assert.equal((await page.locator('#finden .filter-panel button').last().innerText()).trim(), w.zurueck,
				'Rücknahme heißt, was sie tut: ' + w.lang);
			// Typfremde Parameter: nicht anwenden, nicht in der Adresse lassen.
			await page.goto(basis + w.d + '?topic=class&level=10-20', { waitUntil: 'networkidle' });
			await page.waitForTimeout(1000);
			assert.equal(page.url(), basis + w.d, 'typfremde Parameter werden entfernt: ' + w.lang);
			assert.equal(await zeilen(page), 50, 'typfremde Parameter filtern nicht: ' + w.lang);
			assert.deepEqual(await chips(page), [], 'kein toter Filter: ' + w.lang);
			assert.deepEqual(konsole, [], 'keine Konsolenfehler in der Taten-Ansicht: ' + w.lang);
			// Typspezifische Facette (Thema) wird still verworfen, nicht als
			// toter Filter in die Taten-Ansicht getragen.
			await page.goto(basis + w.q + '?topic=class', { waitUntil: 'networkidle' });
			await page.waitForTimeout(900);
			assert.ok((await chips(page)).length === 1, 'Thema ist auf der Aufgaben-Seite aktiv: ' + w.lang);
			await page.locator('.finden-umschalter a', { hasText: w.tat }).first().click();
			await page.waitForLoadState('networkidle');
			await page.waitForTimeout(900);
			assert.ok(!page.url().includes('topic'), 'Thema wandert nicht mit: ' + w.lang);
			assert.deepEqual(await chips(page), [], 'kein toter Themen-Filter: ' + w.lang);
			await context.close();
		}
		}

		// Landschaft wandert mit, Zurück/Vorwärts bleiben bei ihr (DE).
		{
			const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
			const page = await context.newPage();
			const w = SPRACHEN[0];
			await page.goto(basis + w.q, { waitUntil: 'networkidle' });
			await page.waitForTimeout(900);
			await page.evaluate(() => document.querySelectorAll('#finden details').forEach((d) => { d.open = true; }));
			await page.waitForTimeout(300);
			await page.evaluate((name) => {
				const label = [...document.querySelectorAll('#finden .filter-group-tree label')]
					.find((l) => l.innerText.includes(name));
				label.querySelector('input').click();
			}, w.troll);
			await page.waitForTimeout(900);
			const mitLandschaft = await page.locator('.finden-umschalter a').nth(1).getAttribute('href');
			assert.ok(mitLandschaft.includes('gebiet%5B%5D='), 'Landschaft steht im Umschalter-Link');
			assert.deepEqual(await chips(page), ['Eriador › ' + w.troll], 'Landschaft als Filter sichtbar');
			await page.locator('.finden-umschalter a').nth(1).click();
			await page.waitForLoadState('networkidle');
			await page.waitForTimeout(1000);
			assert.ok(page.url().includes('gebiet%5B%5D='), 'Landschaft wandert in die Taten-Adresse');
			assert.deepEqual(await chips(page), ['Eriador › ' + w.troll], 'Landschaft bleibt Filter');
			assert.equal(await page.locator('#finden [role=status]').first().innerText(), `${w.taten} Taten`,
				'Landschaft filtert die Taten');
			await page.goBack();
			await page.waitForTimeout(900);
			assert.ok(page.url().includes(w.q + '?gebiet'), 'Zurück behält die Landschaft');
			await page.goForward();
			await page.waitForTimeout(900);
			assert.ok(page.url().includes(w.d + '?gebiet'), 'Vorwärts behält die Landschaft');
			await context.close();
		}
		console.log('Finder: DE/EN/FR, Desktop/Mobil, Umschalter mit gemeinsamen Facetten, '
			+ 'typfremde Parameter, 0 Treffer, Rücknahme, Zurück/Vorwärts ok');
	} finally {
		await browser.close();
	}
})().catch((error) => { console.error(error); process.exitCode = 1; });
