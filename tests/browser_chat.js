'use strict';
/* „Im Chat nachschlagen“: Kopierknöpfe, Sprachen, Startseitenblock, Footer.
 *
 *   NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_chat.js
 */
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const base = (process.argv[2] || 'http://127.0.0.1:8817').replace(/\/$/, '');
const seiten = [
	['/de/im-chat/', 'Kopiert.', 'Dein KI-Gefährte für Mittelerde'],
	['/en/in-chat/', 'Copied.', 'Your AI companion for Middle-earth'],
	['/fr/dans-le-chat/', 'Copié.', 'Votre compagnon IA pour la Terre du Milieu'],
];

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		for (const design of ['dark', 'light']) {
			for (const [pfad, quittung, ueberschrift] of seiten) {
				const context = await browser.newContext({ viewport: { width: 1280, height: 1000 } });
				await context.grantPermissions(['clipboard-read', 'clipboard-write']);
				const page = await context.newPage();
				const fehler = [];
				page.on('pageerror', (e) => fehler.push(design + ' ' + pfad + ': ' + e.message));
				await page.addInitScript((wert) => {
					try { localStorage.setItem('mql.theme', wert); } catch (e) { /* egal */ }
				}, design);

				await page.goto(base + pfad, { waitUntil: 'load' });
				assert.equal((await page.locator('h2').first().textContent()).trim(), ueberschrift,
					design + ' ' + pfad + ': Überschrift');
				assert.equal(await page.locator('.menue a').count() > 10, true,
					design + ' ' + pfad + ': Menü fehlt');

				await page.locator('button[data-kopiere="#chat-adresse"]').click();
				await page.waitForTimeout(150);
				assert.equal((await page.locator('.chat-adresse .chat-status').textContent()).trim(), quittung,
					design + ' ' + pfad + ': Quittung');
				assert.equal(await page.evaluate(() => navigator.clipboard.readText()),
					'https://llb.sirhexalot.de/mcp', design + ' ' + pfad + ': Adresse kopiert');

				// "Connect" row: Claude gets the prefilled connector dialog, Codex
				// has no install link and only copies its command.
				await page.locator('button[data-kopiere="#chat-klasse"]').click();
				await page.waitForTimeout(120);
				const klassenFrage = await page.evaluate(() => navigator.clipboard.readText());
				assert.match(klassenFrage, /MCP/);
				assert.match(klassenFrage, /Jäger|Hunter|Chasseur/);

				const claude = page.locator('.chat-knoepfe a[href*="claude.ai/customize/connectors"]');
				const href = await claude.getAttribute('href');
				assert.match(href, /modal=add-custom-connector/);
				assert.match(href, /connectorUrl=https%3A%2F%2Fllb\.sirhexalot\.de%2Fmcp/);
				assert.equal(await claude.getAttribute('target'), '_blank');
				await page.locator('.chat-knoepfe button[data-kopiere="#cmd-codex"]').first().click();
				await page.waitForTimeout(150);
				assert.equal(await page.evaluate(() => navigator.clipboard.readText()),
					'codex mcp add lotro-log-book --url https://llb.sirhexalot.de/mcp',
					design + ' ' + pfad + ': Codex-Befehl kopiert');

				await page.locator('button[data-kopiere="#chat-prompt"]').click();
				const prompt = await page.evaluate(() => navigator.clipboard.readText());
				assert.match(prompt, /llb\.sirhexalot\.de\/mcp/, design + ' ' + pfad + ': Prompt');
				assert.match(prompt, /Bogen|bow|arc/, design + ' ' + pfad + ': Beispiel in Prompt');

				await page.locator('details.chat-selbst summary').click();
				assert.match(await page.locator('#cmd-claude').textContent(),
					/claude mcp add --transport http lotro-log-book/);
				assert.match(await page.locator('#cmd-codex').textContent(),
					/codex mcp add lotro-log-book --url/);

				assert.equal(await page.locator('footer a[href$="/' + pfad.split('/')[2] + '/"]').count() > 0, true,
					design + ' ' + pfad + ': Footer-Link');

				// The feedback button must carry its own context into the form.
				await page.locator('.chat-feedback [data-feedback-link]').click();
				await page.waitForURL(/\/feedback\/|\/retour\/$/, { timeout: 5000 });
				await page.waitForSelector('#feedback-bezug:not([hidden])');
				const bezug = (await page.locator('#feedback-bezug').textContent()).trim();
				assert.match(bezug, /LOTRO Log Book/,
					design + ' ' + pfad + ': Feedback-Bezug');
				assert.equal(await page.locator('#feedback-entity-type').inputValue(), 'chat',
					design + ' ' + pfad + ': Feedback-Kontext');

				assert.deepEqual(fehler, [], design + ' ' + pfad + ': JavaScript-Fehler');
				await context.close();
			}

			const context = await browser.newContext({ viewport: { width: 390, height: 844 } });
			const page = await context.newPage();
			await page.addInitScript((wert) => {
				try { localStorage.setItem('mql.theme', wert); } catch (e) { /* egal */ }
			}, design);
			await page.goto(base + '/de/im-chat/', { waitUntil: 'load' });
			assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false,
				design + ': horizontales Scrollen auf dem Telefon');
			await page.goto(base + '/de/', { waitUntil: 'load' });
			assert.equal(await page.locator('.ki-gefaehrte').count(), 1, design + ': Startseitenblock fehlt');
			assert.match(await page.locator('.ki-gefaehrte a').first().getAttribute('href'), /\/de\/im-chat\/$/);
			const kiOben = (await page.locator('.ki-gefaehrte').boundingBox()).y;
			const neuigkeitenOben = (await page.locator('.neuigkeiten').boundingBox()).y;
			assert.ok(kiOben > neuigkeitenOben, design + ': Chat-Hinweis steht nicht bei den Extras nach den Neuigkeiten');
			const nav = page.locator('.chat-nav-link');
			assert.equal(await nav.count(), 1, design + ': Menü-Link zur Anleitung fehlt');
			assert.match(await nav.getAttribute('href'), /\/de\/im-chat\/$/);
			await context.close();
		}
		console.log('Chat-Seite: OK');
	} finally {
		await browser.close();
	}
})().catch((fehler) => {
	console.error(fehler);
	process.exit(1);
});
