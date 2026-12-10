'use strict';
/* Entity detail pages name their sources.
 *
 * A landmark, title, virtue and faction page lists its sources as a
 * server-rendered list inside the page; the shared filter component belongs to
 * the pages whose list the catalogue adapter mounts (the item's usage list
 * keeps it). Marks appear only when that data type was imported.
 *
 * Usage: node tests/browser_entity_sources.js [http://127.0.0.1:8817]
 */
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const basis = (process.argv[2] || 'http://127.0.0.1:8817').replace(/\/$/, '');

async function bereit(page, area) {
	await page.waitForFunction((teil) => window.MQL_RELATED_FILTER
		&& (!teil || window.MQL_RELATED_FILTER.config.area.startsWith(teil))
		&& document.querySelector('.filter-result-toolbar [role=status]')?.textContent.match(/\d/), area);
}

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
		const errors = [];
		page.on('pageerror', (e) => errors.push(e.message));
		await page.addInitScript(() => localStorage.setItem('mql.charaktere', JSON.stringify({
			aktiv: 'audit',
			liste: { audit: { key: 'audit', name: 'Audit', server: 'Test',
				quests: ['70047A58'], deeds: [], rezepte: [], handwerk: {}, ruf: [['70057CC8', 4, 1234]],
				importMeta: { quests: true, deeds: false, crafting: false, recipes: false, reputation: true } } }
		})));

		// Landmark: the quests that lead there as the page's own source list.
		await page.goto(basis + '/de/landmarke/70047384/', { waitUntil: 'networkidle' });
		await page.waitForSelector('[data-quellen-liste] .mql-row');
		assert.equal(await page.locator('[data-quellen-liste] .mql-row').count(), 11, 'Landmarke ohne ihre elf Quellen');
		assert.ok(await page.locator('[data-quellen-liste] a[href^="/de/aufgabe/"]').count() >= 8,
			'Landmarke ohne Aufgabenlinks');
		assert.equal(await page.locator('.filter-ui').count(), 0, 'Landmarke mit eingebettetem Filter');

		// Title: the awarding sources as rows, direct and without a filter.
		await page.goto(basis + '/de/titel/70006369/', { waitUntil: 'networkidle' });
		await page.waitForSelector('.mql-row');
		assert.ok(await page.locator('.mql-row').count() > 0, 'Titel ohne Quellen');
		assert.equal(await page.locator('.filter-ui').count(), 0, 'Titel mit eingebettetem Filter');

		// Virtue: its deed sources as the page's own list; deeds were not
		// imported, so no deed may carry a completion mark.
		await page.goto(basis + '/de/tugend/268440448/', { waitUntil: 'networkidle' });
		assert.ok(await page.locator('.quellen-liste').count() > 0, 'Tugend ohne Quellenliste');
		assert.ok(await page.locator('.quellen-liste li').count() > 0, 'Tugend ohne Quellen');
		assert.equal(await page.locator('.related-symbol.fertig').count(), 0, 'Tatmarke ohne Tatdaten');

		// Faction: quests and deeds in two source lists, the own standing shown.
		await page.goto(basis + '/de/fraktion/70057CC8/', { waitUntil: 'networkidle' });
		assert.equal(await page.locator('.quellen-liste').count(), 2, 'Fraktion ohne beide Quellenlisten');
		assert.ok(await page.locator('.quellen-liste li').count() > 0, 'Fraktion ohne Quellen');
		assert.match(await page.locator('body').innerText(), /Audit/);

		// Item: type line, whole usage list in the recipe adapter, no ownership.
		await page.goto(basis + '/de/gegenstand/70001B7E/', { waitUntil: 'networkidle' });
		await bereit(page, 'related-recipe');
		assert.equal(await page.locator('.katalog-titelzeile .mql-row-icon').count(), 1, 'Gegenstandsart ohne Icon');
		// 91 usages plus 4 crafting recipes; the two directions stay apart.
		assert.match(await page.locator('#related-panel .filter-result-toolbar').first().innerText(), /91/);
		assert.equal(await page.locator('#related-panel .mql-row').count(), 50);
		assert.equal(await page.locator('.related-symbol').count(), 0, 'Besitzstatus auf der Gegenstandsseite');

		// Recipe: critical result links to its own item page.
		await page.goto(basis + '/de/rezept/70005795/', { waitUntil: 'networkidle' });
		assert.equal(await page.locator('a[href="/de/gegenstand/70005797/"]').count(), 1, 'Kritischer Erfolg ohne Itemlink');
		assert.equal(await page.locator('.filter-ui').count(), 0, 'Rezept ohne eingebettete Liste');

		// Set: pieces, bonuses and origin as their own sections; the page needs
		// no in-page jump links for them.
		await page.goto(basis + '/de/set/7000FAE9/', { waitUntil: 'networkidle' });
		assert.equal(await page.locator('#setteile').count(), 1);
		assert.equal(await page.locator('#setboni').count(), 1);
		assert.equal(await page.locator('#setherkunft').count(), 1);

		assert.deepEqual(errors, []);
		console.log('Quellenlisten an Landmarke, Titel, Tugend und Fraktion, Gegenstandsart, kritischer Erfolg und Set-Abschnitte ok');
		await page.close();
	} finally {
		await browser.close();
	}
})().catch((e) => { console.error(e); process.exitCode = 1; });
