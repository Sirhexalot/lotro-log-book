'use strict';
/* Taten-Ansicht der Karte: Karten ohne Taten bleiben als Kachel, Unterlink und
 * Kartenkopf-Reiter weg; leere Gruppen und Sprungmarken entstehen nicht.
 * Die Aufgabenansicht und der Arealbaum behalten alle Karten wie bisher.
 *
 *   node tests/browser_karten_taten.js [http://127.0.0.1:8817]
 */
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');
const SP = {
	de: {
		map: 'karte', deedsMap: 'karte/taten', reiter: 4,
		dunlandBleibt: ['Dunland-Überblick', 'Dunland', 'Isengart', 'Nan Curunír', 'Pforte von Rohan'],
		dunlandWeg: ['Am Rande des Fangorn', 'Die Tiefen von Isengart', 'Eisenloch', 'Galtrev', 'Tâl Methedras']
	},
	en: {
		map: 'map', deedsMap: 'map/deeds', reiter: 4,
		dunlandBleibt: ['Dunland Overview', 'Dunland', 'Isengard', 'Nan Curunír', 'Gap of Rohan'],
		dunlandWeg: ["Fangorn's Edge", 'Isengard Depths', 'Pit of Iron', 'Galtrev', 'Tâl Methedras']
	},
	fr: {
		map: 'carte', deedsMap: 'carte/prouesses', reiter: 1,
		dunlandBleibt: ['Aperçu du Pays de Dun', 'Pays de Dun', 'Isengard', 'Nan Curunír', 'Trouée du Rohan'],
		dunlandWeg: ['La lisière de Fangorn', "Profondeurs d'Isengard", 'La Fosse de fer', 'Galtrev', 'Tâl Methedras']
	}
};
const LEERE_KARTEN_IDS = ['268448410', '268447022', '268447589', '268446984', '268447169'];

async function uebersicht(page, url) {
	await page.goto(url, { waitUntil: 'domcontentloaded' });
	await page.waitForFunction(() => document.querySelectorAll('.landschaft-kachel').length > 20
		&& !document.querySelector('main').classList.contains('karte-laedt'), null, { timeout: 60000 });
	await page.waitForTimeout(200);
}

async function karten(page) {
	return page.evaluate(() => Array.from(document.querySelectorAll('.landschaft-kachel')).map((k) => {
		const smalls = Array.from(k.querySelectorAll('.inhalt small'));
		const letzte = smalls.length ? smalls[smalls.length - 1].textContent : '';
		const m = letzte.match(/(\d+)/);
		return {
			id: k.dataset.karte || k.dataset.bildKarte || '',
			name: k.querySelector('strong')?.textContent?.trim() || '',
			count: m ? Number(m[1]) : NaN
		};
	}));
}

async function gruppenPruefen(page, wo) {
	const stand = await page.evaluate(() => {
		const gruppen = Array.from(document.querySelectorAll('.landschaft-gruppe'));
		const leer = gruppen.filter((g) => !g.querySelector('.landschaft-kachel')).map((g) => g.querySelector('h3')?.textContent || '');
		const kopfLeer = Array.from(document.querySelectorAll('.landschaft-kachelgruppe')).filter((h) => {
			const box = h.parentElement;
			return !box || !box.querySelector('.landschaft-kachel');
		}).map((h) => h.textContent || '');
		const spruenge = Array.from(document.querySelectorAll('.landschaft-spruenge a')).filter((a) => {
			const href = a.getAttribute('href') || '';
			if (!href.startsWith('#region-') && !href.startsWith('#gruppe-')) { return false; }
			const ziel = document.getElementById(href.slice(1));
			if (!ziel) { return true; }
			return href.startsWith('#gruppe-')
				? !ziel.parentElement || !ziel.parentElement.querySelector('.landschaft-kachel')
				: !ziel.querySelector('.landschaft-kachel');
		}).map((a) => a.textContent || '');
		return { leer, kopfLeer, spruenge };
	});
	assert.deepEqual(stand.leer, [], `${wo}: leere Gruppen bleiben stehen`);
	assert.deepEqual(stand.kopfLeer, [], `${wo}: leere Gruppenüberschriften bleiben stehen`);
	assert.deepEqual(stand.spruenge, [], `${wo}: Sprungmarken zeigen auf leere Gruppen`);
}

(async () => {
	const browser = await chromium.launch();
	try {
		for (const lang of ['de', 'en', 'fr']) {
			const sp = SP[lang];
			const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
			await context.route(/googletagmanager|google-analytics|goatcounter|gc\.zgo\.at/, (r) => r.abort());
			const page = await context.newPage();
			const js = [];
			page.on('pageerror', (e) => js.push(e.message));

			// Aufgabenansicht bleibt vollständig: Galtrev (41 Aufgaben) und die
			// bewusst leere Karte bleiben sichtbar.
			await uebersicht(page, `${base}/${lang}/${sp.map}/`);
			const aufgaben = await karten(page);
			assert.ok(aufgaben.some((k) => k.id === '268446984' && k.count === 41),
				`${lang}: Aufgabenansicht verliert Galtrev (oder seinen Zähler)`);
			assert.ok(aufgaben.filter((k) => k.count === 0).length >= 1,
				`${lang}: Aufgabenansicht blendet leere Karten unerwartet aus`);

			// Tatenansicht: keine 0-Taten-Karte, keine leeren Gruppen.
			await uebersicht(page, `${base}/${lang}/${sp.deedsMap}/`);
			const taten = await karten(page);
			const leer = taten.filter((k) => k.count === 0);
			assert.deepEqual(leer, [], `${lang}: 0-Taten-Karten sind sichtbar: ${leer.map((k) => k.name).join(', ')}`);
			const dunlandZahlen = [88, 88, 2, 10, 2];
			sp.dunlandBleibt.forEach((name, i) => {
				const karte = taten.find((k) => k.name === name);
				assert.ok(karte, `${lang}: Dunland-Karte „${name}“ fehlt`);
				assert.equal(karte.count, dunlandZahlen[i], `${lang}: Zähler von „${name}“ weicht ab`);
			});
			for (const name of sp.dunlandWeg) {
				assert.ok(!taten.some((k) => k.name === name), `${lang}: leere Dunland-Karte „${name}“ ist sichtbar`);
			}
			await gruppenPruefen(page, `${lang} Übersicht`);

			// Unterlinks der Karten: keine tote Karte, kein 0/0-Rest.
			const unterlinks = await page.evaluate(() => Array.from(document.querySelectorAll('.landschaft-untergebiete a'))
				.map((a) => ({ text: a.textContent || '', href: a.getAttribute('href') || '' })));
			for (const link of unterlinks) {
				const letzte = link.href.split('/').pop();
				if (/^\d+$/.test(letzte)) {
					assert.ok(!LEERE_KARTEN_IDS.includes(letzte),
						`${lang}: Unterlink „${link.text}“ führt auf leere Karte ${letzte}`);
				}
			}

			// Mehrkarten-Gebiet Fangorn: auch seine Gebietsreiter und Unterlinks
			// lassen leere Unterkarten weg (keine 0/0-Reste).
			const fangorn = page.locator('.landschaft-mit-orten').filter({
				has: page.locator('strong', { hasText: /^Fangorn$/ })
			}).locator('.landschaft-kachel');
			await fangorn.click();
			await page.waitForFunction(() => document.querySelectorAll('#landschaft-orte .landschaft-orte-auswahl button').length > 0
				&& !document.querySelector('#liste .listen-hinweis'), null, { timeout: 60000 });
			await page.waitForTimeout(150);
			const fangornReiter = await page.evaluate(() => Array.from(document.querySelectorAll('#landschaft-orte .landschaft-orte-auswahl button')).map((b) => {
				const m = (b.querySelector('small')?.textContent || '').match(/(\d+)\s*$/);
				return { name: (b.querySelector('span')?.textContent || b.textContent || '').trim(), count: m ? Number(m[1]) : NaN };
			}));
			assert.ok(fangornReiter.length >= 2, `${lang}: Fangorn zeigt zu wenige Reiter`);
			for (const r of fangornReiter) {
				assert.ok(r.count > 0, `${lang}: Fangorn-Reiter „${r.name}“ nennt ${r.count}`);
			}
			await uebersicht(page, `${base}/${lang}/${sp.deedsMap}/`);

			// Dunland öffnen: Kartenkopf nur noch mit belegten Karten.
			await page.locator('.landschaft-kachel[data-karte="268447030"]').click();
			await page.waitForFunction(() => document.querySelectorAll('#landschaft-orte .landschaft-orte-auswahl button').length > 0
				&& !document.querySelector('#liste .listen-hinweis'), null, { timeout: 60000 });
			await page.waitForTimeout(150);
			const reiter = await page.evaluate(() => Array.from(document.querySelectorAll('#landschaft-orte .landschaft-orte-auswahl button')).map((b) => {
				const m = (b.querySelector('small')?.textContent || '').match(/(\d+)\s*$/);
				return { name: (b.querySelector('span')?.textContent || b.textContent || '').trim(), count: m ? Number(m[1]) : NaN };
			}));
			assert.equal(reiter.length, sp.reiter, `${lang}: Dunland zeigt ${reiter.length} Kartenkopf-Reiter: ${reiter.map((r) => r.name).join(', ')}`);
			for (const r of reiter) {
				assert.ok(r.count > 0, `${lang}: Kartenkopf-Reiter „${r.name}“ nennt ${r.count}`);
			}
			assert.equal(reiter[0].count, 88, `${lang}: Dunland-Zähler im Kartenkopf weicht ab`);
			if (sp.reiter > 1) {
				assert.ok(reiter.some((r) => r.name.includes('Isengart') || r.name.includes('Isengard')),
					`${lang}: Isengart fehlt im Kartenkopf`);
				assert.ok(reiter.some((r) => r.name.includes('Nan Curunír')), `${lang}: Nan Curunír fehlt im Kartenkopf`);
			}
			await gruppenPruefen(page, `${lang} Dunland`);

			assert.deepEqual(js, [], `${lang}: JS-Fehler: ${js.join(' | ')}`);
			await context.close();
			console.log(`${lang}: ${taten.length} Karten mit Taten, ${unterlinks.length} Unterlinks, Dunland ${reiter.length} Reiter`);
		}
		console.log('Taten-Ansicht: leere Karten und Gruppen entfernt, Aufgabenansicht und Dunland-Zähler stimmen in DE/EN/FR');
	} finally {
		await browser.close();
	}
})().catch((error) => { console.error(error); process.exitCode = 1; });
