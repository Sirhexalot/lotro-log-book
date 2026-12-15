'use strict';
/* Karten-Zähler: Kachel, Baum, Kartenkopf (Reiter), Detailzahl, Filterzahl und
 * Kartenliste nennen dieselbe Menge. Nicht gezählte Zeilen bleiben sichtbar,
 * stehen aber mit Vermerk außerhalb der Zahl. Große und Mehrkarten-Gebiete
 * werden bis zur letzten Zeile gescrollt, damit kein Eintrag verschluckt wird.
 *
 *   node tests/browser_karten_zahlen.js [http://127.0.0.1:8817]
 */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');
const root = path.resolve(__dirname, '..');
const SP = {
	de: { map: 'karte' },
	en: { map: 'map' },
	fr: { map: 'carte' }
};
const SAMPLE_KEYS = [
	'zone:Rhovanion', 'zone:Rohan - Eastemnet', 'zone:Rohan - Westemnet',
	'zone:Croftlands', 'zone:Anórien', 'zone:Mordor',
	'zone:Bree-land', 'zone:The Shire', 'zone:Wildermore', 'zone:Fangorn'
];

function treeFor(lang) {
	const text = fs.readFileSync(path.join(root, 'web', `areatree-${lang}.js`), 'utf8');
	const marker = 'window.MQL_AREATREE = ';
	return JSON.parse(text.slice(text.indexOf(marker) + marker.length).trim().replace(/;$/, ''));
}

async function overview(page, lang, sp) {
	await page.goto(`${base}/${lang}/${sp.map}/`, { waitUntil: 'domcontentloaded' });
	await page.waitForFunction(() => document.querySelectorAll('.landschaft-kachel').length > 20
		&& !document.querySelector('main').classList.contains('karte-laedt'), null, { timeout: 60000 });
	await page.waitForTimeout(200);
	return page.evaluate(() => Array.from(document.querySelectorAll('.landschaft-kachel')).map((b, i) => {
		const smalls = Array.from(b.querySelectorAll('.inhalt small'));
		const letzte = smalls.length ? smalls[smalls.length - 1].textContent : '';
		const m = letzte.match(/(\d+)/);
		return {
			i,
			name: b.querySelector('strong')?.textContent?.trim() || '',
			count: m ? Number(m[1]) : NaN,
			slug: b.dataset.landschaft || '',
			multi: b.classList.contains('mehrkarten')
		};
	}));
}

async function zurueck(page, lang, sp) {
	await page.goto(`${base}/${lang}/${sp.map}/`, { waitUntil: 'domcontentloaded' });
	await page.waitForFunction(() => document.querySelectorAll('.landschaft-kachel').length > 20
		&& !document.querySelector('main').classList.contains('karte-laedt'), null, { timeout: 60000 });
	await page.waitForTimeout(80);
}

async function oeffnen(page, index) {
	await page.locator('.landschaft-kachel').nth(index).click();
	await page.waitForFunction(() => !document.querySelector('#liste .listen-hinweis'), null, { timeout: 60000 });
	await page.waitForTimeout(120);
}

async function stand(page) {
	return page.evaluate(() => {
		const rows = Array.from(document.querySelectorAll('#liste > li')).filter((li) => li.querySelector('.qname'));
		const feld = document.querySelector('[data-filterzahl="alle"]');
		const tabs = Array.from(document.querySelectorAll('#landschaft-orte .landschaft-orte-auswahl button'));
		const tabZahlen = tabs.map((b) => {
			const m = (b.querySelector('small')?.textContent || '').match(/(\d+)\s*$/);
			return m ? Number(m[1]) : NaN;
		});
		const treeZahl = document.querySelector('#baum .zweig.aktiv .zahl')?.textContent || '';
		const tm = treeZahl.match(/(\d+)\s*$/);
		const detail = document.querySelector('#detail .uebersicht dd')?.textContent || '';
		return {
			title: document.getElementById('liste-titel')?.textContent?.trim() || '',
			alle: Number(feld?.textContent || NaN),
			rows: rows.length,
			noncounted: rows.filter((r) => r.classList.contains('nicht-gezaehlt')).length,
			tabZahlen,
			treeZahl: tm ? Number(tm[1]) : NaN,
			detail: Number(detail)
		};
	});
}

async function alleZeilenLaden(page) {
	let vorher = -1;
	for (let runde = 0; runde < 40; runde += 1) {
		const jetzt = await page.locator('#liste > li .qname').count();
		if (jetzt === vorher) { break; }
		vorher = jetzt;
		await page.evaluate(() => {
			const liste = document.getElementById('liste');
			liste.scrollTop = liste.scrollHeight;
		});
		await page.waitForTimeout(90);
	}
	return page.locator('#liste > li .qname').count();
}

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		for (const lang of ['de', 'en', 'fr']) {
			const sp = SP[lang];
			const tree = treeFor(lang);
			const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
			await context.route(/googletagmanager|google-analytics|goatcounter|gc\.zgo\.at/, (r) => r.abort());
			const page = await context.newPage();
			const js = [];
			page.on('pageerror', (e) => js.push(e.message));
			let cards = await overview(page, lang, sp);
			const anzahl = cards.length;
			for (let index = 0; index < anzahl; index += 1) {
				await oeffnen(page, index);
				const s = await stand(page);
				const karte = cards[index];
				const wo = `${lang} ${karte.name}`;
				assert.equal(s.title, karte.name, wo + ': Karte öffnet einen anderen Knoten');
				if (!Number.isNaN(karte.count)) {
					assert.equal(s.alle, karte.count, `${wo} (Index ${index}): Filterzahl ${s.alle} weicht von der Kachel ${karte.count} ab; Titel ${s.title}, Zeilen ${s.rows}, Tabs ${s.tabZahlen.join(',')}`);
					assert.equal(s.detail, karte.count, wo + ': Detailzahl weicht von der Kachel ab');
					if (!Number.isNaN(s.treeZahl)) {
						assert.equal(s.treeZahl, karte.count, wo + ': Baumzahl weicht von der Kachel ab');
					}
					assert.equal(s.tabZahlen[0], karte.count, wo + ': Kartenkopf weicht von der Kachel ab');
				}
				assert.ok(s.rows <= 200, wo + ': mehr als eine Seite gerendert');
				if (s.rows < 200) {
					assert.equal(s.rows - s.noncounted, s.alle,
						wo + ': gezählte Listenzeilen weichen von der Zahl ab');
					assert.equal(s.rows, s.alle + s.noncounted,
						wo + ': Liste enthält nicht gezählte Zeilen nicht');
				}
				if (s.alle > 0) { assert.ok(s.rows > 0, wo + ': Liste bleibt leer'); }

				// Reiter der Kartenkopfzeile: jeder Reiter nennt die Zahl, die
				// seine Liste danach zeigt (kleine Karten mit höchstens sechs Reitern).
				if (s.tabZahlen.length > 1 && s.tabZahlen.length <= 6 && s.alle <= 200) {
					const tabs = await page.locator('#landschaft-orte .landschaft-orte-auswahl button').count();
					for (let t = 1; t < tabs; t += 1) {
						const erwartet = s.tabZahlen[t];
						await page.locator('#landschaft-orte .landschaft-orte-auswahl button').nth(t).click();
						await page.waitForFunction(() => !document.querySelector('#liste .listen-hinweis'), null, { timeout: 30000 });
						await page.waitForTimeout(100);
						const ts = await stand(page);
						assert.equal(ts.alle, erwartet,
							`${wo}: Reiter ${t + 1} zeigt ${ts.alle}, Kopf nennt ${erwartet}`);
						if (ts.rows < 200) {
							assert.equal(ts.rows - ts.noncounted, ts.alle,
								`${wo}: Reiter ${t + 1} Listenzahl weicht ab`);
						}
						if (ts.alle === 0) { assert.equal(ts.rows, 0, `${wo}: Reiter ${t + 1} leer, Liste nicht`); }
					}
				}
				await zurueck(page, lang, sp);
			}

			// Große Listen: bis zur letzten Zeile scrollen und zählen.
			for (const key of SAMPLE_KEYS) {
				const node = tree.nodes[key];
				if (!node) { continue; }
				const name = node.label;
				const index = cards.findIndex((c) => c.name === name);
				if (index < 0) { continue; }
				await oeffnen(page, index);
				const vorher = await stand(page);
				const gezeigt = await alleZeilenLaden(page);
				const s = await stand(page);
				assert.equal(gezeigt, s.alle + s.noncounted,
					`${lang} ${name}: gescrollte Zeilen ${gezeigt} != ${s.alle} + ${s.noncounted}`);
				assert.equal(gezeigt - s.noncounted, s.alle,
					`${lang} ${name}: gezählte Zeilen weichen ab`);
				if (vorher.rows < 200) { assert.equal(s.rows, gezeigt); }
				await zurueck(page, lang, sp);
			}
			assert.deepEqual(js, [], `${lang}: JS-Fehler: ${js.join(' | ')}`);
			await context.close();
			console.log(`${lang}: ${anzahl} Karten, Zähler und Listen stimmen`);
		}
		console.log('Kartenzahlen: Kachel, Baum, Kartenkopf, Filter und Liste stimmen in DE/EN/FR');
	} finally {
		await browser.close();
	}
})().catch((error) => { console.error(error); process.exitCode = 1; });
