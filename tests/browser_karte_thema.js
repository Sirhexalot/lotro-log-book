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

const ROUTES = { de: 'karte', en: 'map', fr: 'carte' };

/* Readability of the open topic filter: one row per topic, no word broken
 * inside a label, right-aligned count badges, visible header/footer and a
 * popup that stays inside the viewport. */
async function layoutPruefen(browser, lang, design, width, height, mitFortschritt) {
	const context = await browser.newContext({ viewport: { width, height } });
	const page = await context.newPage();
	const fehler = [];
	page.on('pageerror', (e) => fehler.push(e.message));
	await page.addInitScript(([theme, langKey, fortschritt]) => {
		try {
			localStorage.setItem('mql.theme', theme);
			localStorage.removeItem('mql.kartenfilter.' + langKey);
			if (fortschritt) {
				localStorage.setItem('mql.charaktere', JSON.stringify({
					aktiv: 'layout', liste: { layout: {
						key: 'layout', name: 'Layoutprobe', server: 'Test', level: '30',
						quests: ['70000094'], deeds: [], rezepte: [], handwerk: {}, ruf: [],
						importMeta: { quests: true },
					} },
				}));
			}
		} catch (e) { /* egal */ }
	}, [design, lang, !!mitFortschritt]);
	await page.goto(base + '/' + lang + '/' + ROUTES[lang] + '/' + KARTE, { waitUntil: 'load' });
	await page.waitForFunction(() => document.querySelectorAll('#liste > li .qname').length > 50,
		null, { timeout: 30000 });
	await page.click('#filter-knopf');
	await page.locator('#kartenfilter-themen label').first().waitFor();
	const boxen = page.locator('#kartenfilter-themen input[name="kartenthema"]');
	const anzahl = await boxen.count();
	assert.ok(anzahl >= 8, lang + ': zu wenige Themen im Filter');
	await boxen.nth(0).check();
	await boxen.nth(Math.min(3, anzahl - 1)).check();
	await page.waitForTimeout(80);
	if (mitFortschritt) {
		await page.evaluate(() => {
			const innen = document.querySelector('.kartenfilter-inhalt');
			innen.scrollTop = innen.scrollHeight;
		});
	}
	const stand = await page.evaluate(() => {
		const dialog = document.getElementById('filter');
		const dr = dialog.getBoundingClientRect();
		const feld = document.getElementById('kartenfilter-themen');
		const labels = Array.from(feld.querySelectorAll('label'));
		const broken = [];
		let overflow = dialog.scrollWidth > dialog.clientWidth + 1;
		const rows = [];
		for (const label of labels) {
			const span = label.querySelector('span');
			const box = label.querySelector('input');
			const badge = label.querySelector('[data-themazahl]');
			const sr = span.getBoundingClientRect();
			const lr = label.getBoundingClientRect();
			const br = badge ? badge.getBoundingClientRect() : null;
			const wr = box.getBoundingClientRect();
			const walker = document.createTreeWalker(span, NodeFilter.SHOW_TEXT);
			let node;
			while ((node = walker.nextNode())) {
				const re = /\S+/g;
				let m;
				while ((m = re.exec(node.textContent))) {
					const range = document.createRange();
					range.setStart(node, m.index);
					range.setEnd(node, m.index + m[0].length);
					const rects = Array.from(range.getClientRects()).filter((r) => r.width > 0 && r.height > 0);
					if (rects.length > 1) { broken.push(m[0]); }
				}
			}
			if (br && (br.right > lr.right + 1 || br.left < sr.right - 1)) {
				overflow = true;
			}
			if (wr.right > sr.left + 1) { overflow = true; }
			rows.push({ h: lr.height, badgeRight: br ? lr.right - br.right : null });
		}
		const checked = labels.filter((label) => label.querySelector('input').checked);
		const unchecked = labels.filter((label) => !label.querySelector('input').checked);
		const activeBg = checked.length ? getComputedStyle(checked[0]).backgroundColor : '';
		const normalBg = unchecked.length ? getComputedStyle(unchecked[0]).backgroundColor : '';
		const header = dialog.querySelector('.kartenfilter-kopf');
		const footer = dialog.querySelector('.kartenfilter-fuss');
		const hr = header ? header.getBoundingClientRect() : null;
		const fr = footer ? footer.getBoundingClientRect() : null;
		const inner = dialog.querySelector('.kartenfilter-inhalt');
		return {
			fits: dr.left >= -1 && dr.top >= -1 && dr.right <= innerWidth + 1 && dr.bottom <= innerHeight + 1,
			dialog: { x: dr.x, y: dr.y, w: dr.width, h: dr.height, bottom: dr.bottom },
			viewport: { w: innerWidth, h: innerHeight },
			cols: getComputedStyle(feld).gridTemplateColumns.replace(/minmax\([^)]*\)/g, 'x').trim().split(/\s+/).length,
			broken,
			overflow,
			overflowWrap: getComputedStyle(labels[0].querySelector('span')).overflowWrap,
			rows,
			selected: checked.length,
			activeBg, normalBg,
			header: getComputedStyle(header).display,
			footer: getComputedStyle(footer).display,
			headerVisible: !!hr && hr.height > 0 && hr.top >= dr.top - 1 && hr.bottom <= dr.bottom + 1,
			footerVisible: !!fr && fr.height > 0 && fr.bottom <= Math.min(innerHeight, dr.bottom) + 1 && fr.top >= dr.top - 1,
			scroll: inner ? { top: inner.scrollTop, h: inner.scrollHeight, c: inner.clientHeight } : null,
		};
	});
	const wo = lang + '/' + design + '/' + width;
	assert.equal(stand.fits, true, wo + ': Popup ragt aus dem Viewport ' + JSON.stringify(stand.dialog || stand));
	assert.equal(stand.cols, 1, wo + ': Themenspalten nicht einspaltig');
	assert.deepEqual(stand.broken, [], wo + ': Wort mitten im Wort umgebrochen');
	assert.equal(stand.overflow, false, wo + ': horizontales Überlaufen');
	assert.notEqual(stand.overflowWrap, 'anywhere', wo + ': overflow-wrap anywhere');
	assert.equal(stand.selected, 2, wo + ': Auswahl nicht gesetzt');
	assert.notEqual(stand.activeBg, stand.normalBg, wo + ': aktive Auswahl nicht hervorgehoben');
	assert.equal(stand.header, 'flex', wo + ': Kopf nicht sichtbar');
	assert.equal(stand.footer, 'flex', wo + ': Fuß nicht sichtbar');
	assert.equal(stand.headerVisible, true, wo + ': Kopf außerhalb des Popups');
	assert.equal(stand.footerVisible, true, wo + ': Fuß außerhalb des Popups');
	assert.ok(stand.rows.every((r) => r.badgeRight != null && r.badgeRight >= 2 && r.badgeRight <= 16),
		wo + ': Zahlen nicht rechtsbündig am Rand: ' + JSON.stringify(stand.rows.map((r) => r.badgeRight)));
	if (mitFortschritt) {
		assert.ok(stand.scroll.h > stand.scroll.c && stand.scroll.top > 0, wo + ': Inhalt scrollt nicht');
	}
	assert.deepEqual(fehler, [], wo + ': JS-Fehler: ' + fehler.join(' | '));
	await context.close();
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

		/* Layout in all three languages, both designs and on a phone. */
		for (const lang of ['de', 'en', 'fr']) {
			for (const design of ['light', 'dark']) {
				await layoutPruefen(browser, lang, design, 1280, 900, false);
			}
		}
		await layoutPruefen(browser, 'de', 'light', 1024, 700, false);
		await layoutPruefen(browser, 'de', 'light', 390, 844, true);
		await layoutPruefen(browser, 'de', 'dark', 390, 844, false);
		console.log('Karte: flache Liste, Thema-Filter mit Zahlen und lesbarem Layout, Detail-Thema und Epik-Schutz ok');
	} finally {
		await browser.close();
	}
})().catch((error) => { console.error(error); process.exitCode = 1; });
