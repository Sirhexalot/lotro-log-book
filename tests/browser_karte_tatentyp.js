'use strict';
/* Kartenansicht der Taten: Taten-Typ-Filter mit Zahlen, Mehrfachauswahl (ODER),
 * Fortschritt/Belohnung/Marker/Liste, LocalStorage, Reset und lesbares Layout
 * in DE/EN/FR, hell/dunkel und auf dem Handy.
 *
 *   node tests/browser_karte_tatentyp.js http://127.0.0.1:8817
 */
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');
const KARTE = '#map-268437615';
const ROUTES = { de: 'karte/taten', en: 'map/deeds', fr: 'carte/prouesses' };
const LEGEND = { de: 'Taten-Typ', en: 'Deed type', fr: 'Type de prouesse' };
const TYPES = {
	de: ['Bezwinger', 'Entdecker', 'Kunde', 'Ruf', 'Ereignis'],
	en: ['Slayer', 'Explorer', 'Lore', 'Reputation', 'Event'],
	fr: ['Vainqueur', 'Explorateur', 'Savoir', 'Réputation', 'Événement'],
};

async function zeilen(page) {
	return page.locator('#liste > li .qname').count();
}

async function marker(page) {
	return page.locator('#marker .punkt').count();
}

async function optionen(page) {
	return page.$$eval('#kartenfilter-typen label', (labels) => labels.map((label) => ({
		key: label.querySelector('input')?.value || '',
		name: label.querySelector('span')?.textContent?.trim() || '',
		zahl: Number(label.querySelector('[data-typzahl]')?.textContent || 'NaN'),
	})));
}

async function fortschritt(page) {
	return page.evaluate(() => Object.fromEntries(
		Array.from(document.querySelectorAll('[data-filterzahl]'))
			.map((feld) => [feld.dataset.filterzahl, feld.hidden ? null : Number(feld.textContent)])));
}

async function layoutPruefen(browser, lang, design, width, height, mitFortschritt) {
	const context = await browser.newContext({ viewport: { width, height } });
	const page = await context.newPage();
	const fehler = [];
	page.on('pageerror', (e) => fehler.push(e.message));
	await page.addInitScript(([theme, langKey, fortschrittAn]) => {
		try {
			localStorage.setItem('mql.theme', theme);
			localStorage.removeItem('mql.kartenfilter.' + langKey);
			if (fortschrittAn) {
				localStorage.setItem('mql.charaktere', JSON.stringify({
					aktiv: 'layout', liste: { layout: {
						key: 'layout', name: 'Layoutprobe', server: 'Test', level: '50',
						quests: [], deeds: ['70021835'], rezepte: [], handwerk: {}, ruf: [],
						importMeta: { deeds: true },
					} },
				}));
			}
		} catch (e) { /* egal */ }
	}, [design, lang, !!mitFortschritt]);
	await page.goto(base + '/' + lang + '/' + ROUTES[lang] + '/' + KARTE, { waitUntil: 'load' });
	await page.waitForFunction(() => document.querySelectorAll('#liste > li .qname').length > 50,
		null, { timeout: 30000 });
	await page.click('#filter-knopf');
	await page.locator('#kartenfilter-typen label').first().waitFor();
	const boxen = page.locator('#kartenfilter-typen input[name="kartentyp"]');
	const anzahl = await boxen.count();
	assert.equal(anzahl, 5, lang + ': Angmar soll fünf Taten-Typen zeigen');
	await boxen.nth(0).check();
	await boxen.nth(1).check();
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
		const feld = document.getElementById('kartenfilter-typen');
		const labels = Array.from(feld.querySelectorAll('label'));
		const broken = [];
		let overflow = dialog.scrollWidth > dialog.clientWidth + 1;
		const rows = [];
		for (const label of labels) {
			const span = label.querySelector('span');
			const box = label.querySelector('input');
			const badge = label.querySelector('[data-typzahl]');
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
			if (br && (br.right > lr.right + 1 || br.left < sr.right - 1)) { overflow = true; }
			if (wr.right > sr.left + 1) { overflow = true; }
			rows.push({ badgeRight: br ? lr.right - br.right : null });
		}
		const checked = labels.filter((label) => label.querySelector('input').checked);
		const unchecked = labels.filter((label) => !label.querySelector('input').checked);
		const rewardFeld = document.getElementById('belohnungsfilter-feld');
		const typeRect = feld.getBoundingClientRect();
		const rewardRect = rewardFeld.getBoundingClientRect();
		const header = dialog.querySelector('.kartenfilter-kopf');
		const footer = dialog.querySelector('.kartenfilter-fuss');
		const hr = header ? header.getBoundingClientRect() : null;
		const fr = footer ? footer.getBoundingClientRect() : null;
		const inner = dialog.querySelector('.kartenfilter-inhalt');
		return {
			fits: dr.left >= -1 && dr.top >= -1 && dr.right <= innerWidth + 1 && dr.bottom <= innerHeight + 1,
			cols: getComputedStyle(feld).gridTemplateColumns.replace(/minmax\([^)]*\)/g, 'x').trim().split(/\s+/).length,
			broken,
			overflow,
			overflowWrap: getComputedStyle(labels[0].querySelector('span')).overflowWrap,
			rows,
			selected: checked.length,
			activeBg: checked.length ? getComputedStyle(checked[0]).backgroundColor : '',
			normalBg: unchecked.length ? getComputedStyle(unchecked[0]).backgroundColor : '',
			headerVisible: !!hr && hr.height > 0 && hr.top >= dr.top - 1 && hr.bottom <= dr.bottom + 1,
			footerVisible: !!fr && fr.height > 0 && fr.bottom <= Math.min(innerHeight, dr.bottom) + 1 && fr.top >= dr.top - 1,
			rewardVisible: rewardRect.width > 0 && rewardRect.height > 0 && rewardRect.top >= typeRect.bottom - 1 &&
				rewardRect.bottom <= dr.bottom + 1 && getComputedStyle(rewardFeld).visibility !== 'hidden',
			legend: feld.querySelector('legend')?.textContent?.trim() || '',
			names: labels.map((label) => label.querySelector('span')?.textContent?.trim() || ''),
			themeHidden: document.getElementById('kartenfilter-themen').hidden,
			scroll: inner ? { top: inner.scrollTop, h: inner.scrollHeight, c: inner.clientHeight } : null,
		};
	});
	const wo = lang + '/' + design + '/' + width + 'x' + height;
	assert.equal(stand.fits, true, wo + ': Popup ragt aus dem Viewport');
	assert.equal(stand.cols, 1, wo + ': Typen nicht einspaltig');
	assert.deepEqual(stand.broken, [], wo + ': Wort mitten im Wort umgebrochen');
	assert.equal(stand.overflow, false, wo + ': horizontales Überlaufen');
	assert.notEqual(stand.overflowWrap, 'anywhere', wo + ': overflow-wrap anywhere');
	assert.equal(stand.selected, 2, wo + ': Auswahl nicht gesetzt');
	assert.notEqual(stand.activeBg, stand.normalBg, wo + ': aktive Auswahl nicht hervorgehoben');
	assert.equal(stand.headerVisible, true, wo + ': Kopf nicht sichtbar');
	assert.equal(stand.footerVisible, true, wo + ': Fuß nicht sichtbar');
	assert.equal(stand.rewardVisible, true, wo + ': Belohnung nicht sichtbar oder überlappt');
	assert.equal(stand.legend, LEGEND[lang], wo + ': Legende falsch');
	assert.deepEqual(stand.names, TYPES[lang], wo + ': Typ-Labels falsch');
	assert.equal(stand.themeHidden, true, wo + ': Thema-Gruppe bei Taten sichtbar');
	assert.ok(stand.rows.every((r) => r.badgeRight != null && r.badgeRight >= 2 && r.badgeRight <= 16),
		wo + ': Zahlen nicht rechtsbündig am Rand');
	if (mitFortschritt) {
		assert.ok(stand.scroll.h > stand.scroll.c && stand.scroll.top > 0, wo + ': Inhalt scrollt nicht');
	}
	assert.deepEqual(fehler, [], wo + ': JS-Fehler: ' + fehler.join(' | '));
	await context.close();
}

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		/* Functional test with imported progress and reward filter on Angmar. */
		const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
		const page = await context.newPage();
		const fehler = [];
		page.on('pageerror', (e) => fehler.push(e.message));
		await page.addInitScript(() => {
			try {
				localStorage.removeItem('mql.kartenfilter.de');
				localStorage.setItem('mql.theme', 'light');
				localStorage.setItem('mql.charaktere', JSON.stringify({
					aktiv: 'typen', liste: { typen: {
						key: 'typen', name: 'Typenprobe', server: 'Test', level: '50',
						quests: [], deeds: ['70021835'], rezepte: [], handwerk: {}, ruf: [],
						importMeta: { deeds: true },
					} },
				}));
			} catch (e) { /* egal */ }
		});
		await page.goto(base + '/de/karte/taten/' + KARTE, { waitUntil: 'load' });
		await page.waitForFunction(() => document.querySelectorAll('#liste > li .qname').length > 50,
			null, { timeout: 30000 });
		const startZeilen = await zeilen(page);
		const startMarker = await marker(page);
		assert.equal(startMarker, 13, 'Ausgangsmarker auf Angmar weichen ab');

		assert.equal(await page.locator('#filter-knopf').isHidden(), false, 'Filterknopf bei Taten versteckt');
		await page.click('#filter-knopf');
		await page.locator('#kartenfilter-typen label').first().waitFor();
		assert.equal(await page.locator('#kartenfilter-themen').isHidden(), true, 'Thema-Gruppe bei Taten sichtbar');
		assert.equal(await page.locator('#belohnungsfilter-feld').isHidden(), false, 'Belohnungsfilter fehlt');
		assert.equal(await page.locator('#kartenfilter-typen legend').innerText(), 'Taten-Typ');

		const typen = await optionen(page);
		assert.deepEqual(typen.map((t) => [t.key, t.name, t.zahl]), [
			['slayer', 'Bezwinger', 167],
			['explorer', 'Entdecker', 11],
			['lore', 'Kunde', 20],
			['reputation', 'Ruf', 16],
			['event', 'Ereignis', 2],
		], 'Taten-Typen oder Zahlen auf Angmar falsch');
		assert.equal(typen.reduce((summe, t) => summe + t.zahl, 0), 216, 'Typzahlen decken Angmar nicht');
		let stand = await fortschritt(page);
		assert.equal(stand.alle, 216, 'Fortschrittszahl alle falsch');
		assert.equal(stand.erledigt, 1, 'Fortschrittszahl erledigt falsch');

		/* Selecting a type filters list, markers and progress numbers. Its own
		   number stays a facet count; the old a category ("Monsterplay") is no type. */
		await page.locator('#kartenfilter-typen input[value="event"]').check();
		assert.equal(await zeilen(page), 2, 'Ereignis filtert die Tatenliste nicht');
		assert.equal(await marker(page), 0, 'Ereignis-Marker bleiben stehen');
		stand = await fortschritt(page);
		assert.equal(stand.alle, 2, 'Fortschrittszahl folgt dem Typfilter nicht');
		assert.equal(stand.erledigt, 1, 'Erledigter Eintrag geht im Typfilter verloren');
		let typenNach = await optionen(page);
		assert.deepEqual(typenNach.map((t) => t.zahl), [167, 11, 20, 16, 2],
			'Typzahlen dürfen sich durch die eigene Auswahl nicht ändern');
		let gespeichert = await page.evaluate(() => JSON.parse(localStorage.getItem('mql.kartenfilter.de') || '{}'));
		assert.deepEqual(gespeichert.typ, ['event'], 'Typ wird nicht gespeichert');
		assert.equal(await page.locator('#filter-anzahl').innerText(), '· 1', 'Filterzahl nach Typauswahl');

		/* Two types are OR-linked. */
		await page.locator('#kartenfilter-typen input[value="explorer"]').check();
		assert.equal(await zeilen(page), 13, 'zwei Typen sind nicht ODER-verknüpft');
		assert.equal(await marker(page), 6, 'Marker folgen der ODER-Auswahl nicht');
		gespeichert = await page.evaluate(() => JSON.parse(localStorage.getItem('mql.kartenfilter.de') || '{}'));
		assert.deepEqual(gespeichert.typ, ['explorer', 'event'], 'Typreihenfolge im Speicher');
		assert.equal(await page.locator('#filter-anzahl').innerText(), '· 1', 'Filterzahl zählt Gruppen, nicht Typen');

		/* Reward filter narrows list, markers, progress and type counts together;
		   the type selection stays active and restricts the reward list. */
		await page.locator('#belohnungsfilter').selectOption('tugend');
		const rowsTugend = await zeilen(page);
		typenNach = await optionen(page);
		const zahlNach = Object.fromEntries(typenNach.map((t) => [t.key, t.zahl]));
		assert.equal(rowsTugend, zahlNach.explorer + zahlNach.event,
			'Typzahlen passen nicht zur sichtbaren Liste unter Belohnungsfilter');
		assert.equal(await marker(page), 6, 'Marker unter Belohnung + Typ falsch');
		stand = await fortschritt(page);
		assert.equal(stand.alle, rowsTugend, 'Fortschrittszahl unter Belohnung + Typ falsch');
		assert.equal(await page.locator('#filter-anzahl').innerText(), '· 2', 'Filterzahl Belohnung + Typ');
		await page.locator('#kartenfilter-typen input[value="event"]').uncheck();
		const rowsNurExplorer = await zeilen(page);
		assert.equal(rowsNurExplorer, zahlNach.explorer, 'ein Typ unter Belohnung filtert nicht');
		assert.ok(rowsNurExplorer > 0, 'Testauswahl unter Tugend leer');

		/* Reset clears types together with reward, progress and storage. */
		await page.click('#filter-zuruecksetzen');
		assert.equal(await zeilen(page), startZeilen, 'Zurücksetzen stellt die Liste nicht wieder her');
		assert.equal(await marker(page), startMarker, 'Zurücksetzen stellt die Marker nicht wieder her');
		stand = await fortschritt(page);
		assert.equal(stand.alle, 216, 'Zurücksetzen stellt die Gesamtzahl nicht wieder her');
		gespeichert = await page.evaluate(() => JSON.parse(localStorage.getItem('mql.kartenfilter.de') || '{}'));
		assert.deepEqual(gespeichert.typ, [], 'Typ bleibt nach Zurücksetzen gespeichert');
		assert.equal(await page.locator('#belohnungsfilter').inputValue(), 'alle', 'Belohnung bleibt gesetzt');
		assert.equal(await page.locator('#filter-anzahl').isHidden(), true, 'Filterzahl bleibt nach Zurücksetzen');
		await page.click('#filter-knopf');
		assert.equal(await page.locator('#kartenfilter-typen input:checked').count(), 0, 'Typ bleibt angehakt');
		await page.click('#filter-knopf');

		assert.deepEqual(fehler, [], 'JS-Fehler: ' + fehler.join(' | '));
		await context.close();

		/* Layout in DE/EN/FR light/dark, a narrow desktop and on a phone. */
		for (const lang of ['de', 'en', 'fr']) {
			for (const design of ['light', 'dark']) {
				await layoutPruefen(browser, lang, design, 1280, 900, false);
			}
		}
		await layoutPruefen(browser, 'de', 'light', 1024, 700, false);
		await layoutPruefen(browser, 'de', 'light', 390, 560, true);
		await layoutPruefen(browser, 'de', 'dark', 390, 844, false);
		console.log('Taten-Typ: Filter, Zahlen, ODER, Fortschritt/Belohnung, Marker, Reset, Speicher und Layout ok');
	} finally {
		await browser.close();
	}
})().catch((error) => { console.error(error); process.exitCode = 1; });
