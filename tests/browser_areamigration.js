'use strict';
/* Schema-2 area migration in the browser: region → zone → area facets in the
 * quest/deed finder, colon-bearing zone names, old area keys as persisted
 * query/hash state, the map tree and the unchanged thematic branches.
 *
 *   node tests/browser_areamigration.js [http://127.0.0.1:8817]
 */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');
const root = path.resolve(__dirname, '..');
const SP = {
	de: { find: 'finden', deeds: 'finden/taten', map: 'karte', deedsMap: 'karte/taten', rewards: 'belohnungen' },
	en: { find: 'find', deeds: 'find/deeds', map: 'map', deedsMap: 'map/deeds', rewards: 'rewards' },
	fr: { find: 'trouver', deeds: 'trouver/prouesses', map: 'carte', deedsMap: 'carte/prouesses', rewards: 'recompenses' },
};

function treeFor(lang) {
	const text = fs.readFileSync(path.join(root, 'web', `areatree-${lang}.js`), 'utf8');
	const marker = 'window.MQL_AREATREE = ';
	return JSON.parse(text.slice(text.indexOf(marker) + marker.length).trim().replace(/;$/, ''));
}
function pathFor(tree, key) {
	const nodes = tree.nodes;
	const chain = [];
	let current = key;
	while (current && nodes[current]) { chain.unshift(nodes[current]); current = nodes[current].parent; }
	return { region: chain[0].label, area: chain[1] && chain[1].label, teil: chain[2] && chain[2].label };
}
function pipe(pathValue) {
	return [pathValue.region, pathValue.area, pathValue.teil].filter(Boolean).join('|');
}
function pathJson(pathValue) {
	return encodeURIComponent(JSON.stringify(pathValue));
}
async function rows(page) {
	return page.locator('#finden tbody tr').count();
}
async function chips(page) {
	return (await page.locator('#finden .filter-chips button').allInnerTexts()).map(text => text.replace(/\s*×$/, ''));
}
async function waitFinder(page) {
	await page.waitForSelector('#finden table.llb-tabelle', { timeout: 30000 });
	await page.waitForFunction(() => window.MQL_FILTER_UI
		&& !document.querySelector('[data-filter-results]').hasAttribute('aria-busy'), null, { timeout: 30000 });
}

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	const shots = path.join(process.env.HOME || '/tmp', '.cache', 'llb-area-screenshots');
	fs.mkdirSync(shots, { recursive: true });
	const errors = [];
	try {
		for (const lang of ['de', 'en', 'fr']) {
			const tree = treeFor(lang);
			const keyBalewood = 'area:Fangorn:Balewood';
			const aliasPath = pathFor(tree, keyBalewood);
			const aliasOld = 'area:Wildermore:Balewood';
			const colonKey = 'zone:Tales of Yore: Azanulbizar';
			const colonPath = pathFor(tree, colonKey);
			const colonLabel = tree.nodes[colonKey].label;
			const edorasKey = 'area:Eastfold:Edoras';
			const edorasPath = pathFor(tree, edorasKey);
			const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
			const page = await context.newPage();
			const konsole = [];
			page.on('pageerror', e => konsole.push(String(e)));
			page.on('console', m => { if (m.type() === 'error' && !/googletagmanager|goatcounter|Failed to load resource/.test(m.text())) konsole.push(m.text()); });

			// Quest finder: full region → zone → area paths, colon zone, aliases.
			await page.goto(`${base}/${lang}/${SP[lang].find}/`, { waitUntil: 'domcontentloaded' });
			await waitFinder(page);
			assert.ok(await rows(page) >= 20, lang + ': Aufgabenliste fehlt');
			const geoBlock = await page.evaluate(() => {
				const details = [...document.querySelectorAll('#finden details')]
					.find(d => /Region|Région/.test(d.querySelector('summary')?.textContent || ''));
				if (details) { details.open = true; }
				return details ? details.textContent : '';
			});
			assert.ok(geoBlock.includes(colonLabel), lang + ': Doppelpunkt-Zone fehlt im Baum');
			assert.ok(!/Eyes and Guard Tavern|Mount Test Area|Skirmish-ville|Unerforschtes Gebiet|Unexplored Territory/.test(geoBlock),
				lang + ': versteckter Testknoten im Baum');
			// Old persisted area key in the geography query resolves and filters.
			await page.goto(`${base}/${lang}/${SP[lang].find}/?gebiet[]=${pathJson({ region: aliasOld })}`, { waitUntil: 'domcontentloaded' });
			await waitFinder(page);
			await page.waitForTimeout(700);
			assert.ok(await rows(page) > 0, lang + ': alter Gebietsschlüssel filtert alles weg');
			const aliasChips = await chips(page);
			assert.ok(aliasChips.some(chip => chip.includes(aliasPath.region) && chip.includes(aliasPath.area) && chip.includes(aliasPath.teil)),
				lang + ': Alias-Chip fehlt: ' + aliasChips.join(' | '));
			// The persisted filter state holds the canonical path, not the old key,
			// and a parameterless list restores it from local storage.
			const remembered = await page.evaluate((memoryKey) => {
				try { return JSON.parse(localStorage.getItem(memoryKey) || '{}').q || ''; } catch (e) { return ''; }
			}, 'mql.filter.karten-aufgabenfinder.' + lang);
			const rememberedText = decodeURIComponent(remembered);
			assert.ok(rememberedText.includes(aliasPath.area) && rememberedText.includes(aliasPath.teil),
				lang + ': Filtergedächtnis ohne kanonischen Pfad: ' + rememberedText);
			assert.ok(!rememberedText.includes(aliasOld), lang + ': alter Schlüssel bleibt im Filtergedächtnis');
			await page.goto(`${base}/${lang}/${SP[lang].find}/`, { waitUntil: 'domcontentloaded' });
			await waitFinder(page);
			await page.waitForTimeout(700);
			assert.ok((await chips(page)).some(chip => chip.includes(aliasPath.region) && chip.includes(aliasPath.area) && chip.includes(aliasPath.teil)),
				lang + ': Filtergedächtnis stellt den Alias-Filter nicht wieder her');
			// Colon zone as query path keeps its complete name in the chip.
			await page.goto(`${base}/${lang}/${SP[lang].find}/?gebiet[]=${pathJson(colonPath)}`, { waitUntil: 'domcontentloaded' });
			await waitFinder(page);
			await page.waitForTimeout(700);
			assert.ok(await rows(page) > 0, lang + ': Doppelpunkt-Zone filtert alles weg');
			assert.ok((await chips(page)).some(chip => chip.includes(colonLabel)), lang + ': Doppelpunkt-Zone im Chip gekürzt');
			// Area-level filter: Eastfold → Edoras matches quests.
			await page.goto(`${base}/${lang}/${SP[lang].find}/?gebiet[]=${pathJson(edorasPath)}`, { waitUntil: 'domcontentloaded' });
			await waitFinder(page);
			await page.waitForTimeout(700);
			assert.ok(await rows(page) > 0, lang + ': Area-Facette filtert alles weg');
			assert.ok((await chips(page)).some(chip => chip.includes(edorasPath.area) && chip.includes(edorasPath.teil)),
				lang + ': Area-Chip fehlt');

			// Deed finder: same hierarchy, area level and alias persistence.
			await page.goto(`${base}/${lang}/${SP[lang].deeds}/?q=7003E669&gebiet[]=${pathJson(edorasPath)}`, { waitUntil: 'domcontentloaded' });
			await waitFinder(page);
			await page.waitForTimeout(900);
			assert.equal(await rows(page), 1, lang + ': Taten-Area-Filter liefert nicht die mehrzonige Tat');
			const deedGeo = await page.evaluate(() => {
				const details = [...document.querySelectorAll('#finden details')]
					.find(d => /Gebiet|Area|Zone/.test(d.querySelector('summary')?.textContent || ''));
				if (details) { details.open = true; }
				return details ? details.textContent : '';
			});
			assert.ok(deedGeo.includes(edorasPath.teil), lang + ': Area-Ebene fehlt im Taten-Finder');
			await page.goto(`${base}/${lang}/${SP[lang].deeds}/?q=7003E669&gebiet[]=${pathJson({ region: aliasOld })}`, { waitUntil: 'domcontentloaded' });
			await waitFinder(page);
			await page.waitForTimeout(800);
			assert.ok(await rows(page) >= 1, lang + ': Taten-Finder verliert alten Gebietsschlüssel');

			// Map app: old key in ?gebiet= normalizes to the canonical tree node.
			await page.goto(`${base}/${lang}/${SP[lang].map}/?gebiet=${encodeURIComponent(aliasOld)}`, { waitUntil: 'load' });
			await page.waitForFunction((label) => document.getElementById('liste-titel')?.textContent === label,
				aliasPath.teil, { timeout: 30000 });
			assert.ok(await page.locator('#liste > li .qname').count() > 0, lang + ': Karte zeigt keine Einträge nach Alias');
			assert.ok(decodeURIComponent(page.url()).includes(pipe(aliasPath)), lang + ': Kartenadresse nicht normalisiert: ' + page.url());
			// The map detail pane also derives its place fact from the explicit path.
			await page.locator('#liste > li .qname').first().click();
			await page.waitForFunction(() => (document.querySelector('#detail .llb-fakten')?.textContent || '').length > 0,
				null, { timeout: 15000 });
			const detailFacts = await page.locator('#detail .llb-fakten').innerText();
			assert.ok(detailFacts.includes(aliasPath.region) && detailFacts.includes(aliasPath.area) &&
				detailFacts.includes(aliasPath.teil), lang + ': Karten-Detail ohne vollen Gebietspfad: ' + detailFacts);
			await page.goto(`${base}/${lang}/${SP[lang].map}/`, { waitUntil: 'load' });
			await page.waitForSelector('.landschaft-spruenge a', { timeout: 30000 });
			const mapTree = await page.locator('#baum').textContent();
			assert.ok(mapTree.includes(colonLabel), lang + ': Doppelpunkt-Zone fehlt im Kartenbaum');
			assert.ok(!/Eyes and Guard Tavern|Mount Test Area|Skirmish-ville|Unerforschtes Gebiet|Unexplored Territory/.test(mapTree),
				lang + ': versteckter Knoten im Kartenbaum');
			assert.equal(await page.locator('.aufgaben-thema').count(), 9, lang + ': thematische Zweige verändert');
			// Reward browser: schema-2 geography in the source filter, with its
			// colon-bearing zone and without hidden test nodes.
			const rewardPath = [['region:Rohan', aliasPath.region], ['zone:Fangorn', aliasPath.area],
				['area:Fangorn:Balewood', aliasPath.teil]].map(pair => pair[0]).join('>');
			await page.goto(`${base}/${lang}/${SP[lang].rewards}/?gebiet=${encodeURIComponent(rewardPath)}`, { waitUntil: 'networkidle' });
			await page.waitForFunction(() => window.MQL_BELOHNUNGEN_FILTER &&
				!document.querySelector('[data-filter-results]').hasAttribute('aria-busy'), null, { timeout: 30000 });
			await page.waitForTimeout(400);
			const rewardRows = await page.locator('#bl-ergebnis tbody tr').count();
			assert.ok(rewardRows > 0, lang + ': Belohnungsfilter mit Area-Pfad liefert keine Treffer');
			const rewardChips = await page.locator('.filter-chips').innerText();
			assert.ok(rewardChips.includes(aliasPath.region) && rewardChips.includes(aliasPath.area) &&
				rewardChips.includes(aliasPath.teil), lang + ': Belohnungs-Chip fehlt: ' + rewardChips);
			assert.deepEqual(konsole, [], lang + ': JS-Fehler: ' + konsole.join(' | '));
			await context.close();
		}

		// Thematic epic special view still loads its ten volumes on the map.
		{
			const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
			const page = await context.newPage();
			const label = JSON.parse(fs.readFileSync(path.join(root, 'web/areatree-de.js'), 'utf8')
				.split('window.MQL_AREATREE = ')[1].trim().replace(/;$/, '')).nodes['region:Tales of Yore'].label;
			await page.goto(`${base}/de/karte/?gebiet=${encodeURIComponent(label)}`, { waitUntil: 'load' });
			await page.waitForTimeout(1200);
			assert.ok(await page.locator('#liste > li').count() > 0, 'Alte Geschichten auf der Karte fehlen');
			await context.close();
		}

		// Layout and screenshots: DE/EN/FR, light/dark, desktop/mobile.
		for (const lang of ['de', 'en', 'fr']) {
			for (const design of ['light', 'dark']) {
				for (const width of [1280, 390]) {
					const context = await browser.newContext({ viewport: { width, height: width > 700 ? 900 : 844 } });
					const page = await context.newPage();
					await page.addInitScript((theme) => {
						try { localStorage.setItem('mql.theme', theme); } catch (e) {}
					}, design);
					await page.goto(`${base}/${lang}/${SP[lang].find}/?gebiet[]=${pathJson(pathFor(treeFor(lang), 'area:Eastfold:Edoras'))}`, { waitUntil: 'domcontentloaded' });
					await waitFinder(page);
					await page.waitForTimeout(600);
					const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
					assert.equal(overflow, false, `${lang}/${design}/${width}: horizontaler Überlauf`);
					if (width === 1280 && lang === 'de' || width === 390 && (lang === 'de' || lang === 'fr') || width === 1280 && lang === 'en' && design === 'light') {
						await page.screenshot({ path: path.join(shots, `${lang}-${design}-${width}.png`), fullPage: false });
					}
					await context.close();
				}
			}
		}
		console.log('Area-Migration: Finder, Kartenbaum, Alias-Persistenz, thematische Zweige und Layout DE/EN/FR ok');
	} finally {
		await browser.close();
		if (errors.length) { console.error(errors.join('\n')); }
	}
})().catch(error => { console.error(error); process.exitCode = 1; });
