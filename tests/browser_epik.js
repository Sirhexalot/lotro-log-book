'use strict';
/* Epische Geschichte: Bände klappen in der Liste auf, statt die Ansicht zu
 * ersetzen. Die zehn Bände bleiben sichtbar, Bücher und Kapitel wachsen darunter.
 *
 *   node tests/browser_epik.js http://127.0.0.1:8817
 */
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');
const START = '/de/karte/?gebiet=Epische+Geschichte';

async function bereit(page) {
	await page.waitForFunction(() => document.querySelectorAll('#liste li.epik-band').length === 10,
		null, { timeout: 30000 });
}

async function zustand(page) {
	return page.evaluate(() => ({
		baender: document.querySelectorAll('#liste li.epik-band').length,
		buecher: document.querySelectorAll('#liste ul.epik-buecher').length,
		buchKoepfe: document.querySelectorAll('#liste ul.epik-buecher li.abschnitt').length,
		aufgaben: document.querySelectorAll('#liste ul.epik-buecher li:not(.abschnitt):not(.listen-hinweis)').length,
		titel: document.getElementById('liste-titel')?.textContent?.trim() || '',
		url: location.search,
		detail: document.getElementById('detail')?.querySelector('.detail-titel')?.textContent?.trim() || '',
		bild: document.getElementById('bild')?.getAttribute('src') || '',
		ansicht: !document.getElementById('kartenansicht')?.hidden,
		legende: !document.getElementById('legende')?.hidden,
		punkte: document.querySelectorAll('#marker .punkt').length,
		kacheln: document.querySelectorAll('.gelaende-kacheln > *').length,
		lage: document.getElementById('welt')?.dataset.kartenansicht || '',
		zahlen: Object.fromEntries(Array.from(document.querySelectorAll('[data-filterzahl]'))
			.map((feld) => [feld.dataset.filterzahl, feld.hidden ? null : feld.textContent])),
	}));
}

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		for (const design of ['dark', 'light']) {
			const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
			const page = await context.newPage();
			const fehler = [];
			page.on('pageerror', (e) => fehler.push(design + ': ' + e.message));
			await page.addInitScript((wert) => {
				try { localStorage.setItem('mql.theme', wert); } catch (e) { /* egal */ }
				/* One chapter as done, so the progress filter has numbers. */
				try {
					localStorage.setItem('mql.charaktere', JSON.stringify({
						aktiv: 'epik', liste: { epik: {
							key: 'epik', name: 'Epikprobe', server: 'Test', level: '128',
							quests: ['70000171'], deeds: [], rezepte: [], handwerk: {}, ruf: [],
							importMeta: { quests: true },
						} },
					}));
				} catch (e) { /* egal */ }
			}, design);

			for (const breite of [1280, 390]) {
				await page.setViewportSize({ width: breite, height: breite > 700 ? 900 : 844 });
				await page.goto(base + START, { waitUntil: 'load' });
				await bereit(page);

				let stand = await zustand(page);
				assert.equal(stand.baender, 10, design + ': nicht zehn Bände');
				assert.equal(stand.buecher, 0, design + ': ein Band startet offen');
				assert.equal(stand.titel, 'Epische Geschichte', design + ': Listentitel');
				/* Die Epik öffnet auf der großen Karte, mit Umschalter und Punkten. */
				assert.match(stand.bild, /268437557/, design + ': falsche Karte');
				assert.equal(stand.ansicht, true, design + ': Kartenumschalter fehlt');
				assert.equal(stand.legende, true, design + ': Legende fehlt');
				assert.ok(stand.punkte > 0, design + ': keine Kartenpunkte');
				assert.equal(Number(stand.zahlen.alle), 901,
					design + ': Zahl der zählenden Kapitelstationen');
				assert.equal(stand.zahlen.erledigt, '1', design + ': Zahl der erledigten Kapitel');
				assert.equal(await page.evaluate(() =>
					document.getElementById('buehne').classList.contains('epik-grund')),
					true, design + ': Mittelerde-Grund fehlt');

				/* Die Epik folgt der gespeicherten Ansicht: Spielkarte ist die
				   Vorgabe, das Gelände bleibt umschaltbar, die Punkte bleiben. */
				assert.equal(stand.lage, 'karte', design + ': Epik startet nicht auf der Spielkarte');
				if (breite > 700) {
					await page.locator('[data-kartenansicht="gelaende"]').click();
					await page.waitForFunction(() => document.querySelectorAll('.gelaende-kacheln img').length > 0,
						null, { timeout: 20000 });
					await page.waitForTimeout(400);
					stand = await zustand(page);
					assert.equal(stand.lage, 'gelaende', design + ': Gelände schaltet nicht um');
					assert.ok(stand.kacheln > 0, design + ': keine Geländekacheln');
					assert.ok(stand.punkte > 0, design + ': Punkte verschwinden im Gelände');
					/* Nur im Gelände liegt die Mittelerde-Zeichnung hinter den Kacheln. */
					assert.match(await page.evaluate(() =>
						getComputedStyle(document.getElementById('buehne')).backgroundImage),
						/268437554/, design + ': Mittelerde-Grund fehlt im Gelände');
					await page.locator('[data-kartenansicht="karte"]').click();
					await page.waitForTimeout(700);
				}

				/* Band aufklappen: die Bände bleiben, die Bücher kommen darunter. */
				await page.locator('#liste li.epik-band').nth(2).click();
				stand = await zustand(page);
				assert.equal(stand.baender, 10, design + ': Bände verschwinden beim Aufklappen');
				assert.equal(stand.buecher, 1, design + ': Band klappt nicht auf');
				assert.equal(stand.buchKoepfe > 0, true, design + ': keine Bücher im Band');
				assert.equal(stand.url, '?gebiet=Epische+Geschichte', design + ': Adresse springt beim Aufklappen');

				/* Buch aufklappen: Kapitel/Aufgaben erscheinen darunter. */
				const vorher = stand.aufgaben;
				await page.locator('#liste ul.epik-buecher li.abschnitt').first().click();
				stand = await zustand(page);
				assert.ok(stand.aufgaben > vorher, design + ': Buch klappt keine Aufgaben auf');

				/* Aufgabe wählen: Detailspalte zeigt sie, die Liste bleibt. */
				await page.locator('#liste ul.epik-buecher li:not(.abschnitt):not(.listen-hinweis)').first().click();
				stand = await zustand(page);
				assert.ok(stand.detail, design + ': Detailspalte bleibt leer');
				assert.equal(stand.baender, 10, design + ': Bände nach Aufgabenwahl weg');
				/* Auf dem Handy schaltet die Aufgabenwahl auf die Detailspalte um. */
				if (breite < 1000) {
					await page.locator('#mobil-reiter [data-pane="liste"]').click();
				}

				/* Band wieder zuklappen. */
				await page.locator('#liste li.epik-band').nth(2).click();
				stand = await zustand(page);
				assert.equal(stand.buecher, 0, design + ': Band klappt nicht zu');
				assert.equal(stand.baender, 10, design + ': Bände nach Zuklappen weg');
			}

			/* Suche öffnet die passenden Bände und blendet den Rest aus. */
			await page.setViewportSize({ width: 1280, height: 900 });
			await page.goto(base + START, { waitUntil: 'load' });
			await bereit(page);
			await page.fill('#aufgaben-suche', 'Schlüssel');
			await page.waitForTimeout(600);
			const treffer = await zustand(page);
			assert.ok(treffer.baender >= 1 && treffer.baender < 10, design + ': Suche filtert die Bände nicht');
			assert.equal(treffer.buecher, treffer.baender, design + ': Treffer-Band nicht aufgeklappt');

			/* Der Fortschrittsfilter grenzt den Baum genauso ein wie die Suche:
			   Bände und Bücher ohne Treffer verschwinden, der Weg zu den Treffern
			   öffnet sich, und „Alle“ stellt den Baum wieder her. */
			await page.fill('#aufgaben-suche', '');
			await page.waitForTimeout(400);
			await page.click('#filter-knopf');
			await page.check('input[name="kartenfortschritt"][value="erledigt"]');
			await page.waitForTimeout(600);
			const gefiltertStand = await page.evaluate(() => ({
				baender: document.querySelectorAll('#liste li.epik-band').length,
				zeilen: document.querySelectorAll('#liste li[data-id]').length }));
			assert.ok(gefiltertStand.baender < 10, design + ': Filter grenzt die Bände nicht ein');
			assert.ok(gefiltertStand.zeilen > 0, design + ': Filter zeigt keine Treffer');
			await page.check('input[name="kartenfortschritt"][value="alle"]');
			await page.waitForTimeout(500);
			assert.equal(await page.evaluate(() =>
				document.querySelectorAll('#liste li.epik-band').length), 10,
				design + ': Filter zurücksetzen stellt die Bände nicht her');
			await page.click('#filter-knopf');
			await page.waitForTimeout(250);

			/* Der Prolog ist ein Einstiegsblock mit Hinweis; seine Instanz hängt
			   am Kapitel und steht nicht als eigene Aufgabe in der Liste. */
			await page.fill('#aufgaben-suche', '');
			await page.waitForTimeout(500);
			await page.locator('#liste li.epik-band').first().click();
			await page.waitForTimeout(400);
			const prolog = page.locator('#liste ul.epik-buecher > li.abschnitt').filter({ hasText: /Prolog/ }).first();
			await prolog.click();
			await page.waitForTimeout(400);
			const hinweis = await page.evaluate(() =>
				document.querySelector('#liste ul.epik-buecher li.listen-hinweis')?.textContent?.trim() || '');
			assert.match(hinweis, /zählt aber nicht|counts|compte/i, design + ': Prolog-Hinweis fehlt');
			const kapitelZeile = page.locator('#liste ul.epik-buecher > li').filter({ hasText: /Prolog: Hilfe für einen Waldläufer/ }).first();
			assert.ok(await kapitelZeile.count() > 0, design + ': Prolog-Eintrag fehlt');

			/* Ein Prolog hat keinen eigenen Status: die Kette zählt nicht. */
			const prologStand = await page.evaluate(() => {
				const zeilen = Array.from(document.querySelectorAll('#liste ul.epik-buecher > li'))
					.filter((li) => /^Prolog:/.test(li.querySelector('.qname')?.textContent || ''));
				return { zeilen: zeilen.length,
					marken: zeilen.filter((li) => li.querySelector('.listen-status')).length };
			});
			assert.ok(prologStand.zeilen > 0, design + ': keine Prolog-Zeilen');
			assert.equal(prologStand.marken, 0, design + ': Prolog-Zeile trägt einen Status');
			await kapitelZeile.click();
			await page.waitForTimeout(500);
			const prologDetail = await page.evaluate(() => ({
				auswahl: document.querySelectorAll('.detail-fortschritt select').length,
				hinweis: document.querySelector('.detail-fortschritt .llb-hinweis')?.textContent || '',
			}));
			assert.equal(prologDetail.auswahl, 0, design + ': Fortschrittsauswahl beim Prolog');
			assert.match(prologDetail.hinweis, /zählt aber nicht|counts|compte/i,
				design + ': Prolog-Hinweis in der Detailspalte fehlt');

			/* Vor dem Schatten, Prolog Kapitel 2 ist EINE Station mit 13
			   Mitgliedern (12 Varianten), keine 13 Zeilen. */
			await page.locator('#liste li.epik-band').nth(5).click();
			await page.waitForTimeout(300);
			const btsBuch = page.locator('#liste ul.epik-buecher > li.epik-buch').filter({ hasText: /^▸? ?Prolog/ }).first();
			await btsBuch.click();
			await page.waitForTimeout(300);
			const btsKapitel2 = await page.evaluate(() =>
				Array.from(document.querySelectorAll('#liste li[data-station]'))
					.filter((li) => /Kapitel 2: Die Fertigkeiten eines Abenteurers/.test(li.textContent || '')).length);
			assert.equal(btsKapitel2, 1, design + ': Prolog Kapitel 2 steht mehrfach in der Liste');
			await page.locator('#liste li.epik-band').nth(5).click();
			await page.waitForTimeout(300);

			/* Eine gewählte Aufgabe springt auf ihre genaue Karte, nicht auf die
			   große Übersicht. */
			await page.fill('#aufgaben-suche', 'Buch 1, Kapitel 1:');
			await page.waitForTimeout(800);
			await page.locator('#liste ul.epik-buecher li:not(.abschnitt):not(.listen-hinweis)').first().click();
			await page.waitForTimeout(1200);
			const karte = await page.evaluate(() =>
				(document.getElementById('bild').getAttribute('src') || '').match(/(\d+)\.webp/)?.[1] || '');
			assert.notEqual(karte, '268437557', design + ': Epik-Aufgabe springt nicht auf ihre Karte');
			assert.ok(karte, design + ': Epik-Aufgabe ohne Karte');

			/* Weit scrollen darf die Sonderansicht nicht in eine flache Liste
			   umschalten: das generische Nachladen bleibt hier aus. */
			await page.fill('#aufgaben-suche', '');
			await page.waitForTimeout(500);
			const bandKopf = page.locator('#liste li.epik-band').first();
			if ((await bandKopf.getAttribute('class')).includes('zu')) {
				await bandKopf.click();
				await page.waitForTimeout(300);
			}
			const prologKopf = page.locator('#liste ul.epik-buecher > li.abschnitt').filter({ hasText: /Prolog/ }).first();
			if ((await prologKopf.getAttribute('class')).includes('zu')) {
				await prologKopf.click();
				await page.waitForTimeout(300);
			}
			await page.evaluate(() => {
				const liste = document.getElementById('liste');
				liste.scrollTop = liste.scrollHeight;
			});
			await page.waitForTimeout(700);
			const nachScroll = await zustand(page);
			assert.ok(nachScroll.baender >= 10, design + ': Liste wird beim Scrollen flach');
			assert.ok(nachScroll.buecher >= 1, design + ': Buchabschnitte fehlen nach dem Scrollen');

			/* Ein Klick auf einen Kartenpunkt öffnet den Weg im Baum und markiert
			   die Zeile. Ohne das wirkt der Klick, als wäre nichts passiert. */
			await page.goto(base + START, { waitUntil: 'load' });
			await bereit(page);
			const zugeklappt = await page.evaluate(() =>
				document.querySelectorAll('#liste li[data-id]').length);
			assert.equal(zugeklappt, 0, design + ': Liste startet nicht zugeklappt');
			await page.locator('#marker .punkt:not(.stapel)').first().click({ force: true });
			await page.waitForTimeout(900);
			const nachKlick = await page.evaluate(() => ({
				zeilen: document.querySelectorAll('#liste li[data-id]').length,
				aktiv: document.querySelector('#liste li.aktiv .qname')?.textContent || '',
				baender: document.querySelectorAll('#liste li.epik-band').length }));
			assert.ok(nachKlick.zeilen > 0, design + ': Kartenklick öffnet den Baum nicht');
			assert.equal(nachKlick.baender, 10, design + ': Bände fehlen nach dem Kartenklick');
			assert.ok(nachKlick.aktiv.length > 0, design + ': gewählte Zeile nicht markiert');

			/* Der Listentitel öffnet die Epik selbst über ihre Adresse. */
			await page.locator('#liste-titel').click();
			await page.waitForLoadState('load');
			await page.waitForFunction(() =>
				document.querySelectorAll('#liste li.epik-band').length === 10,
				null, { timeout: 30000 });
			assert.match(await page.evaluate(() => location.search),
				/gebiet=Epische\+Geschichte/, design + ': Titel führt nicht zur Epik-Adresse');

			assert.deepEqual(fehler, [], 'JS-Fehler: ' + fehler.join(' | '));
			await context.close();
		}
		console.log('Epische Geschichte: Bände klappen auf, Suche öffnet Treffer, dunkel und hell');
	} finally {
		await browser.close();
	}
})().catch((error) => { console.error(error); process.exitCode = 1; });
