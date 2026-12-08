#!/usr/bin/env node
'use strict';

/*
 * Which class selectors does the site actually use?
 *
 *   python3 tools/lokalserver.py &
 *   NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_css_abdeckung.js --schreiben
 *   NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_css_abdeckung.js --pruefen
 *
 * The tour visits the application pages and drives the states a plain page
 * view does not show: a selected landscape and quest on the map, the epic
 * view, open filters, the item tree, the category tree in crafting, a planned
 * route, a chosen class, instance tabs, the set and vendor detail pages, the
 * gallery. After every step it collects the classes present in the DOM and
 * compares the union with the class selectors of web/*.css.
 *
 * `--schreiben` records the classes that stayed unseen in
 * tests/css-abdeckung-baseline.json. `--pruefen` fails when a class is unseen
 * that the baseline does not know: new CSS nobody renders, or an interaction
 * the tour lost. Classes that become seen drop out of the baseline — the set
 * may only shrink.
 *
 * What this is not: a proof that a rule is dead. A selector stays unseen when
 * the tour does not reach its state, and selectors that match elements
 * (`body`, `table a`) are invisible to a class list by design. Deleting rules
 * therefore still needs a look at the file, not only this report.
 */

const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const BASE = (process.env.LLB_BASE_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');
const WEB = path.join(__dirname, '..', 'web');
const BASELINE = path.join(__dirname, 'css-abdeckung-baseline.json');

/* Stylesheets no page visit can reach: the chat probe needs its private
 * credentials, the Tailwind input file is compiled into the generated sheet. */
const AUSGENOMMEN = new Set(['chat.css', 'tailwind-pilot.css', 'bausteine-tailwind.css']);

const schreibe = process.argv.includes('--schreiben');
const pruefe = process.argv.includes('--pruefen');

/* One entry per page; `schritte` may be empty. A failing step is reported and
 * the tour goes on — a renamed selector must not hide the rest of the run. */
const TOUR = [
	{ name: 'start-de', pfad: '/de/' },
	{ name: 'start-de-hell', pfad: '/de/', hell: true },
	{ name: 'start-en', pfad: '/en/' },
	{ name: 'start-fr', pfad: '/fr/' },
	{ name: 'suche', pfad: '/de/suche/?q=Ring' },
	{ name: 'karte', pfad: '/de/karte/', schritte: async (page) => {
		await page.waitForSelector('#baum button.blatt', { state: 'attached', timeout: 20000 });
		// The tree is collapsed; the leaf exists but is not clickable yet.
		await page.evaluate(() => document.querySelector('#baum button.blatt').click());
		await page.waitForTimeout(1200);
		const zeile = page.locator('#liste a').first();
		if (await zeile.count()) { await zeile.click({ timeout: 3000 }); await page.waitForTimeout(800); }
		const ziele = page.locator('.ziele-kopf').first();
		if (await ziele.count()) { await ziele.click({ timeout: 3000 }); await page.waitForTimeout(300); }
		await page.locator('#filter-knopf').click({ timeout: 3000 });
		await page.waitForTimeout(300);
		const kasten = page.locator('#filter input[type="checkbox"]:visible').first();
		if (await kasten.count()) { await kasten.check({ timeout: 3000 }); await page.waitForTimeout(600); }
		await page.locator('#kartenfilter-schliessen').click({ timeout: 3000 }).catch(() => {});
		await page.locator('#notizen-knopf').click({ timeout: 3000 });
		await page.waitForTimeout(300);
		const schalter = page.locator('#notizen input[type="checkbox"]:visible').first();
		if (await schalter.count()) { await schalter.check({ timeout: 3000 }); await page.waitForTimeout(900); }
	} },
	{ name: 'karte-taten', pfad: '/de/karte/taten/', schritte: async (page) => {
		await page.waitForTimeout(1500);
		const zeile = page.locator('#aufgaben-liste .mql-row-hit, #aufgaben-liste a').first();
		if (await zeile.count()) { await zeile.click({ timeout: 3000 }); await page.waitForTimeout(800); }
	} },
	{ name: 'karte-epik', pfad: '/de/karte/?gebiet=Epische%20Geschichte', schritte: async (page) => {
		await page.waitForTimeout(2000);
		const band = page.locator('.epik-band, .epik-buch > summary, [data-epik-band]').first();
		if (await band.count()) { await band.click({ timeout: 3000 }); await page.waitForTimeout(500); }
	} },
	{ name: 'aufgabenfinder', pfad: '/de/aufgabenfinder/', schritte: async (page) => {
		await page.waitForTimeout(800);
		const kasten = page.locator('.filter-panel input[type="checkbox"]:visible').first();
		if (await kasten.count()) { await kasten.check({ timeout: 5000 }); await page.waitForTimeout(600); }
		await page.locator('.filter-open').first().click({ timeout: 3000 }).catch(() => {});
		await page.waitForTimeout(300);
	} },
	{ name: 'gegenstandssuche', pfad: '/de/gegenstandssuche/', schritte: async (page) => {
		await page.waitForTimeout(1500);
		// The item tree loads its values when the group opens.
		const ast = page.locator('.filter-group-tree .filter-lazy details > summary, .filter-group-tree details > summary').first();
		if (await ast.count()) { await ast.click({ timeout: 3000 }).catch(() => {}); await page.waitForTimeout(800); }
		const kasten = page.locator('.filter-panel input[type="checkbox"]:visible').first();
		if (await kasten.count()) { await kasten.check({ timeout: 5000 }).catch(() => {}); await page.waitForTimeout(600); }
	} },
	{ name: 'handwerk-start', pfad: '/de/handwerk/' },
	{ name: 'handwerk', pfad: '/de/handwerk/rezepte/', schritte: async (page) => {
		await page.waitForTimeout(1200);
		const zweig = page.locator('.filter-panel details:not([open]) > summary').last();
		if (await zweig.count()) { await zweig.click({ timeout: 3000 }).catch(() => {}); await page.waitForTimeout(300); }
		const kasten = page.locator('.filter-panel input[type="checkbox"]:visible').first();
		if (await kasten.count()) { await kasten.check({ timeout: 5000 }).catch(() => {}); await page.waitForTimeout(600); }
	} },
	{ name: 'reise', pfad: '/de/reise/', schritte: async (page) => {
		await page.locator('#reise-von').fill('Südbree');
		await page.locator('#reise-von-liste button').first().click({ timeout: 5000 });
		await page.locator('#reise-nach').fill('Tänzelnden');
		await page.locator('#reise-nach-liste button').first().waitFor({ timeout: 10000 });
		await page.locator('#reise-nach-liste button').first().click({ timeout: 5000 });
		await page.getByRole('button', { name: 'Weg zeigen', exact: true }).click({ timeout: 5000 });
		await page.waitForTimeout(1200);
		const skills = page.locator('#reise-skills > summary');
		if (await skills.count()) { await skills.click({ timeout: 3000 }); await page.waitForTimeout(300); }
	} },
	{ name: 'belohnungen', pfad: '/de/belohnungen/', schritte: async (page) => {
		await page.waitForTimeout(800);
		const kasten = page.locator('.filter-panel input[type="checkbox"]:visible').first();
		if (await kasten.count()) { await kasten.check({ timeout: 5000 }); await page.waitForTimeout(600); }
	} },
	{ name: 'klassen', pfad: '/de/klassen/', schritte: async (page) => {
		await page.waitForTimeout(800);
		await page.locator('#klassen-auswahl, .klassen-auswahl select').first().selectOption({ index: 1 }).catch(() => {});
		await page.waitForTimeout(800);
		const reiter = page.locator('[role="tab"]').nth(1);
		if (await reiter.count()) { await reiter.click({ timeout: 3000 }); await page.waitForTimeout(600); }
	} },
	{ name: 'instanz-liste', pfad: '/de/instanz/' },
	{ name: 'instanz-detail', dynamisch: '/de/instanz/', schritte: async (page) => {
		const reiter = page.locator('[role="tab"]').nth(1);
		if (await reiter.count()) { await reiter.click({ timeout: 3000 }); await page.waitForTimeout(500); }
	} },
	{ name: 'set-liste', pfad: '/de/set/' },
	{ name: 'set-detail', dynamisch: '/de/set/' },
	{ name: 'haendler-liste', pfad: '/de/haendler/' },
	{ name: 'haendler-detail', dynamisch: '/de/haendler/' },
	{ name: 'vorkommen-liste', pfad: '/de/vorkommen/' },
	{ name: 'vorkommen-detail', dynamisch: '/de/vorkommen/' },
	{ name: 'auftraggeber', pfad: '/de/auftraggeber/' },
	{ name: 'auftraggeber-detail', dynamisch: '/de/auftraggeber/' },
	{ name: 'landmarke-detail', dynamisch: '/de/landmarke/' },
	{ name: 'fraktion-detail', dynamisch: '/de/fraktion/' },
	{ name: 'gebiet-liste', pfad: '/de/gebiet/' },
	{ name: 'gebiet-detail', dynamisch: '/de/gebiet/' },
	{ name: 'rezept-detail', dynamisch: '/de/rezept/' },
	{ name: 'landmarken', pfad: '/de/landmarke/' },
	{ name: 'fraktionen', pfad: '/de/fraktion/' },
	{ name: 'bosse', pfad: '/de/boss/' },
	{ name: 'tausch', pfad: '/de/tausch/' },
	{ name: 'titel', pfad: '/de/titel/' },
	{ name: 'abenteuer', pfad: '/de/abenteuer/', schritte: async (page) => {
		await page.waitForTimeout(1500);
		const region = page.locator('.abenteuer-region, [data-region], .abenteuer-punkt').first();
		if (await region.count()) { await region.click({ timeout: 3000 }); await page.waitForTimeout(1200); }
	} },
	{ name: 'spielstand', pfad: '/de/spielstand/', charakter: true },
	{ name: 'ratgeber', pfad: '/de/ratgeber/', charakter: true },
	{ name: 'ratgeber-hell', pfad: '/de/ratgeber/', charakter: true, hell: true },
	{ name: 'feedback', pfad: '/de/feedback/' },
	{ name: 'im-chat', pfad: '/de/im-chat/' },
	{ name: 'aufgabe', pfad: '/de/aufgabe/70000003/' },
	{ name: 'tat', pfad: '/de/tat/' },
	{ name: 'gegenstand', pfad: '/de/gegenstand/70074B81/' },
	{ name: 'gebiet', pfad: '/de/gebiet/' },
	{ name: 'bausteine', pfad: '/de/bausteine/' },
	{ name: 'bausteine-hell', pfad: '/de/bausteine/', hell: true },
	{ name: 'bausteine-tailwind', pfad: '/de/bausteine/tailwind/' },
	{ name: 'vier-oh-vier', pfad: '/de/gibt-es-nicht/' },
];

function quelltext() {
	// Every class name that templates, page scripts or static pages mention.
	// Generated data files stay out: they carry game names, not markup.
	const woerter = new Set();
	const sammle = (text) => {
		for (const treffer of text.matchAll(/[a-zA-Z_][\w-]*/g)) { woerter.add(treffer[0]); }
	};
	const dunst = /^(daten|suche|notizen|belohnungen|rezepte|reise|vorkommen|kartenebenen|karten-kurz|karten-start|thema|gebiete|epik|ersetzt|filter-q|filter-i|filter-d|listen)-/;
	const lauf = (ordner, muster) => {
		for (const eintrag of fs.readdirSync(ordner, { withFileTypes: true })) {
			const voll = path.join(ordner, eintrag.name);
			if (eintrag.isDirectory()) { lauf(voll, muster); continue; }
			if (!muster.test(eintrag.name) || dunst.test(eintrag.name)) { continue; }
			sammle(fs.readFileSync(voll, 'utf8'));
		}
	};
	lauf(path.join(__dirname, '..', 'php', 'templates'), /\.twig$/);
	lauf(WEB, /\.(js|html)$/);
	return woerter;
}

function klassenAusCss() {
	const dateien = new Map();
	for (const name of fs.readdirSync(WEB).filter((n) => n.endsWith('.css')).sort()) {
		if (AUSGENOMMEN.has(name)) { continue; }
		const text = fs.readFileSync(path.join(WEB, name), 'utf8')
			.replace(/\/\*[\s\S]*?\*\//g, '');
		const klassen = new Set();
		for (const treffer of text.matchAll(/\.([a-zA-Z_][\w-]*)/g)) { klassen.add(treffer[1]); }
		dateien.set(name, klassen);
	}
	return dateien;
}

async function detailsZiel(page, pfad) {
	await page.goto(BASE + pfad, { waitUntil: 'networkidle', timeout: 30000 });
	// A detail address has one more segment: /de/set/<id>/ — the list itself,
	// its page numbers and the breadcrumb back to it do not count.
	const muster = new RegExp('^' + pfad + '[^/?#]+/?$');
	const ziele = await page.evaluate(() => [...document.querySelectorAll('a[href]')]
		.map((a) => a.getAttribute('href')));
	for (const href of ziele) {
		const pfadTeil = href.startsWith('http') ? new URL(href).pathname : href;
		if (muster.test(pfadTeil)) { return pfadTeil; }
	}
	return null;
}

async function main() {
	const browser = await chromium.launch({ headless: true });
	const gesehen = new Set();
	const besucht = [];
	const fehler = [];
	try {
		for (const eintrag of TOUR) {
			const context = await browser.newContext({
				viewport: eintrag.vp || { width: 1280, height: 900 },
			});
			const page = await context.newPage();
			if (eintrag.hell) {
				await page.addInitScript(() => localStorage.setItem('mql.theme', 'light'));
			}
			if (eintrag.charakter) {
				await page.addInitScript((c) => localStorage.setItem('mql.charaktere', JSON.stringify(c)), {
					aktiv: 'audit',
					liste: { audit: {
						key: 'audit', name: 'Audit', server: 'Test', level: '100',
						quests: [], deeds: [], rezepte: [], handwerk: {}, ruf: [],
						importMeta: { quests: true, deeds: true, crafting: true, recipes: true, reputation: true },
					} },
				});
			}
			page.on('pageerror', (e) => fehler.push(`${eintrag.name}: ${String(e).slice(0, 80)}`));
			let pfad = eintrag.pfad;
			try {
				if (eintrag.dynamisch) {
					pfad = await detailsZiel(page, eintrag.dynamisch);
					if (!pfad) { throw new Error('kein Detailziel gefunden'); }
					await page.goto(BASE + pfad, { waitUntil: 'networkidle', timeout: 30000 });
				} else {
					await page.goto(BASE + pfad, { waitUntil: 'networkidle', timeout: 30000 });
				}
				await page.waitForTimeout(600);
				if (eintrag.schritte) { await eintrag.schritte(page); }
				const gefunden = await page.evaluate(() => {
					const out = new Set();
					for (const el of document.querySelectorAll('*')) {
						if (el.classList) { el.classList.forEach((c) => out.add(c)); }
					}
					return [...out];
				});
				gefunden.forEach((c) => gesehen.add(c));
				besucht.push(`${eintrag.name} (${pfad})`);
				console.log(`· ${eintrag.name}: ${gefunden.length} Klassen (${pfad})`);
			} catch (problem) {
				fehler.push(`${eintrag.name}: ${String(problem.message || problem).slice(0, 120)}`);
				console.log(`✗ ${eintrag.name}: ${String(problem.message || problem).slice(0, 120)}`);
			} finally {
				await context.close();
			}
		}
	} finally {
		await browser.close();
	}

	const referenz = quelltext();
	// A class may be built from a prefix: 'bl-art-' + art. A prefix that occurs
	// in the sources means the name is constructed, not dead.
	const gebaut = (name) => {
		const teile = name.split('-');
		for (let i = teile.length - 1; i > 0; i -= 1) {
			if (referenz.has(teile.slice(0, i).join('-') + '-')) { return true; }
		}
		return false;
	};
	const dateien = klassenAusCss();
	const ungenutzt = {};
	const nirgends = [];
	let gesamt = 0;
	let offen = 0;
	for (const [name, klassen] of dateien) {
		const nie = [...klassen].filter((k) => !gesehen.has(k)).sort();
		ungenutzt[name] = nie;
		gesamt += klassen.size;
		offen += nie.length;
		if (nie.length) {
			const ohneQuelle = nie.filter((k) => !referenz.has(k) && !gebaut(k));
			nirgends.push(...ohneQuelle.map((k) => `${name}: .${k}`));
			console.log(`${name}: ${nie.length}/${klassen.size} nie gesehen, davon ${ohneQuelle.length} nirgends referenziert`
				+ `${ohneQuelle.length ? ': ' + ohneQuelle.slice(0, 6).join(', ') + (ohneQuelle.length > 6 ? ' …' : '') : ''}`);
		}
	}
	console.log(`\n${besucht.length} Seiten, ${gesehen.size} Klassen im DOM, ${gesamt} Klassenselektoren im CSS, ${offen} nie gesehen (${Math.round(offen / gesamt * 100)} %)`);
	console.log(`Davon ${nirgends.length} in keiner Vorlage und keinem Skript erwähnt — die belastbaren Kandidaten.`);
	if (fehler.length) {
		console.log(`\nSchritte mit Problemen:\n  ${fehler.join('\n  ')}`);
	}

	if (schreibe) {
		fs.writeFileSync(BASELINE, `${JSON.stringify(ungenutzt, null, '\t')}\n`);
		console.log(`Baseline geschrieben: ${path.relative(path.join(__dirname, '..'), BASELINE)}`);
		return 0;
	}
	if (pruefe) {
		if (fehler.length) {
			// An unreached step turns its classes into false findings.
			console.error('Tour unvollständig; Abdeckung nicht vergleichbar:');
			for (const zeile of fehler) { console.error('  ' + zeile); }
			return 1;
		}
		if (nirgends.length) {
			console.log(`\nNirgends referenziert (${nirgends.length}):`);
			for (const zeile of nirgends.slice(0, 60)) { console.log('  ' + zeile); }
		}
		if (!fs.existsSync(BASELINE)) { console.error('Baseline fehlt; --schreiben ausführen'); return 1; }
		const alt = JSON.parse(fs.readFileSync(BASELINE, 'utf8'));
		const neu = [];
		for (const [name, klassen] of Object.entries(ungenutzt)) {
			const bekannt = new Set(alt[name] || []);
			for (const k of klassen) { if (!bekannt.has(k)) { neu.push(`${name}: .${k}`); } }
		}
		const veraltet = [];
		for (const [name, klassen] of Object.entries(alt)) {
			const vorhanden = dateien.get(name);
			if (!vorhanden) { veraltet.push(`${name} (Datei fehlt)`); continue; }
			for (const k of klassen) { if (!vorhanden.has(k)) { veraltet.push(`${name}: .${k}`); } }
		}
		if (veraltet.length) {
			console.log(`\nBaseline nennt Selektoren, die es nicht mehr gibt (${veraltet.length}):\n  ${veraltet.slice(0, 15).join('\n  ')}`);
		}
		if (neu.length) {
			console.log(`\nNeu nie gesehen (${neu.length}):\n  ${neu.slice(0, 25).join('\n  ')}`);
			return 1;
		}
		console.log('\nAbdeckung: keine neuen nie gesehenen Selektoren.');
		return veraltet.length ? 1 : 0;
	}
	return 0;
}

main().then((code) => process.exit(code)).catch((problem) => {
	console.error(problem);
	process.exit(1);
});