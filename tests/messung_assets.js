/* Asset budget measurement for the catalogue pages.
 *
 * Loads one page per page type in a desktop and a phone viewport and records
 * what the browser really receives: requests, transferred bytes, decoded
 * styles/scripts, used CSS and page overflow. Without `--budget` it only
 * reports; with `--budget` it fails when a page exceeds the stored limits.
 *
 * NODE_PATH=/opt/homebrew/lib/node_modules node tests/messung_assets.js
 *   [--basis http://127.0.0.1:8817] [--sprache de] [--budget]
 *
 * The local preview is the target (`tools/lokalserver.py`, 127.0.0.1:8817).
 * Results land in ~/.cache/llb-asset-messung/ (LLB_MESSUNG_ARTIFACTS), never
 * in the repository. No character progress, no hosting, no data build.
 */
'use strict';
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { chromium } = require('playwright');

const args = process.argv.slice(2);
function wert(name, standard) {
	const i = args.indexOf('--' + name);
	return i >= 0 && args[i + 1] && !args[i + 1].startsWith('--') ? args[i + 1] : standard;
}
const BASIS = wert('basis', 'http://127.0.0.1:8817').replace(/\/$/, '');
const SPRACHE = wert('sprache', 'de');
const BUDGET = args.includes('--budget');
const ARTEFAKTE = process.env.LLB_MESSUNG_ARTIFACTS || path.join(os.homedir(), '.cache', 'llb-asset-messung');

/* One entry per page type. `typ` is the name used in the report and in the
 * budget file, so a limit stays with its page, not with an address. */
const SEITEN = [
	{ typ: 'start', pfad: `/${SPRACHE}/` },
	{ typ: 'liste', pfad: `/${SPRACHE}/haendler/` },
	{ typ: 'itemsuche', pfad: `/${SPRACHE}/gegenstand/` },
	{ typ: 'finder', pfad: `/${SPRACHE}/aufgabenfinder/` },
	{ typ: 'karte', pfad: `/${SPRACHE}/karte/` },
	{ typ: 'setliste', pfad: `/${SPRACHE}/set/` },
	{ typ: 'titel', pfad: `/${SPRACHE}/titel/` },
];
const ANSICHTEN = [
	{ name: 'desktop', breite: 1280, hoehe: 900 },
	{ name: 'mobil', breite: 390, hoehe: 844 },
];

/* Ceilings per page type, from the baseline of 08.12.2026 plus a little
 * headroom. They are a ratchet: a change that lowers a page tightens its
 * number in the same commit, so this file never accepts a regression it has
 * already measured away. `anfragen` counts the document itself. */
const GRENZEN = {
	start:     { anfragen: 40,  kb: 1050 },
	liste:     { anfragen: 80,  kb: 850 },
	itemsuche: { anfragen: 72,  kb: 11200 },
	finder:    { anfragen: 60,  kb: 5800 },
	karte:     { anfragen: 70,  kb: 4500 },
	setliste:  { anfragen: 85,  kb: 2050 },
	titel:     { anfragen: 80,  kb: 850 },
};

async function messe(browser, ansicht, seite) {
	const ctx = await browser.newContext({ viewport: { width: ansicht.breite, height: ansicht.hoehe } });
	const page = await ctx.newPage();
	await page.coverage.startCSSCoverage();
	const antwort = await page.goto(BASIS + seite.pfad, { waitUntil: 'load', timeout: 60000 });
	await page.waitForTimeout(1200);
	/* The filter panel is most of the interactive CSS; open it once so the
	 * coverage number describes the page a visitor can reach, not the first
	 * paint only. */
	try {
		const knopf = await page.$('.filter-open');
		if (knopf) { await knopf.click(); await page.waitForTimeout(600); }
	} catch (e) { /* a page without a filter needs no interaction */ }
	const css = await page.coverage.stopCSSCoverage();
	/* All byte counts come from one source (resource timing), so decoded and
	 * transferred size describe the same set of responses. The local preview
	 * sends no gzip; `transfer` there equals the decoded size. */
	const daten = await page.evaluate(() => {
		const nav = performance.getEntriesByType('navigation')[0];
		const ress = performance.getEntriesByType('resource');
		const art = (r, ende) => r.initiatorType === 'link' || ende.endsWith('.css') ? 'css'
			: r.initiatorType === 'script' ? 'js'
			: r.initiatorType === 'img' ? 'bild' : 'sonst';
		let bytes = 0, wire = 0, cssBytes = 0, jsBytes = 0, bildBytes = 0;
		ress.forEach((r) => {
			const ende = new URL(r.name).pathname.split('/').pop() || '';
			bytes += r.decodedBodySize || 0;
			wire += r.transferSize || 0;
			const a = art(r, ende);
			if (a === 'css') { cssBytes += r.decodedBodySize || 0; }
			if (a === 'js') { jsBytes += r.decodedBodySize || 0; }
			if (a === 'bild') { bildBytes += r.decodedBodySize || 0; }
		});
		return {
			anfragen: ress.length + 1,
			bytes: bytes + (nav.decodedBodySize || 0),
			wire: wire + (nav.transferSize || 0),
			cssBytes, jsBytes, bildBytes,
			dom: document.querySelectorAll('*').length,
			ueberlauf: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
		};
	});
	const cssText = css.filter((e) => e.text);
	const cssGesamt = cssText.reduce((s, e) => s + e.text.length, 0);
	const cssGenutzt = cssText.reduce((s, e) => s + e.ranges.reduce((x, r) => x + (r.end - r.start), 0), 0);
	const ergebnis = {
		typ: seite.typ,
		ansicht: ansicht.name,
		status: antwort ? antwort.status() : 0,
		anfragen: daten.anfragen,
		bytes_kb: Math.round(daten.bytes / 1024),
		transfer_kb: Math.round(daten.wire / 1024),
		css_kb: Math.round(daten.cssBytes / 1024),
		js_kb: Math.round(daten.jsBytes / 1024),
		biler_kb: Math.round(daten.bildBytes / 1024),
		css_genutzt: cssGesamt ? Math.round(100 * cssGenutzt / cssGesamt) : 0,
		dom: daten.dom,
		ueberlauf_px: daten.ueberlauf,
	};
	await ctx.close();
	return ergebnis;
}

(async () => {
	const browser = await chromium.launch();
	const zeilen = [];
	let verstoesse = 0;
	for (const ansicht of ANSICHTEN) {
		for (const seite of SEITEN) {
			let zeile;
			try {
				zeile = await messe(browser, ansicht, seite);
			} catch (e) {
				zeile = { typ: seite.typ, ansicht: ansicht.name, status: 0, fehler: String(e.message || e).slice(0, 90) };
			}
			zeilen.push(zeile);
			const grenze = GRENZEN[zeile.typ] || {};
			const zuGross = !zeile.fehler && (zeile.anfragen > grenze.anfragen || zeile.bytes_kb > grenze.kb);
			if (zuGross) { verstoesse++; }
			console.log(
				`${zeile.ansicht.padEnd(7)} ${zeile.typ.padEnd(9)} ` +
				(zeile.fehler ? `FEHLER ${zeile.fehler}` :
					`${String(zeile.status).padStart(3)}  ${String(zeile.anfragen).padStart(3)} Anf.  ` +
					`${String(zeile.bytes_kb).padStart(5)} KB  ` +
					`CSS ${String(zeile.css_kb).padStart(3)} KB ${String(zeile.css_genutzt).padStart(2)} % genutzt  ` +
					`JS ${String(zeile.js_kb).padStart(5)} KB  DOM ${String(zeile.dom).padStart(4)}  Überlauf ${zeile.ueberlauf_px} px` +
					(zuGross ? '  ÜBER BUDGET' : ''))
			);
		}
	}
	await browser.close();
	fs.mkdirSync(ARTEFAKTE, { recursive: true });
	const ziel = path.join(ARTEFAKTE, `messung-${new Date().toISOString().slice(0, 10)}.json`);
	fs.writeFileSync(ziel, JSON.stringify({ basis: BASIS, sprache: SPRACHE, zeilen }, null, 2));
	console.log(`\n${zeilen.length} Messungen, ${verstoesse} über Budget → ${ziel}`);
	process.exit(BUDGET && verstoesse ? 1 : 0);
})();
