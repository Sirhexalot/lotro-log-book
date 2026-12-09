/* Two proven places of one NPC stay two dots; different NPCs at one spot stack.
 *
 * Usage: node tests/browser_npc_pins.js http://127.0.0.1:8817
 *
 * The real example is the vault-keeper 7006F4D8 ("Vermögensverwahrerin") in
 * An Shêru (map 268454941): two regular places of the same game ID on the same
 * landscape map, 0.6 px apart at 1024×768. Before the fix the layer merged them
 * into one stacked dot titled "2 Händler an dieser Stelle" and hid one place.
 * The control is map 268437716, where six different vendors share one spot and
 * must keep sharing one stack.
 */
const { chromium } = require('playwright');
const assert = require('node:assert/strict');

const base = (process.argv[2] || 'http://127.0.0.1:8817').replace(/\/$/, '');

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		// 1) One NPC, two regular places on one map: two dots, no stack, in all
		//    three languages.
		for (const [lang, seg, name] of [['de', 'karte', 'Vermögensverwahrerin'],
			['en', 'map', 'Vault-keeper'], ['fr', 'carte', 'Gardienne des coffres']]) {
			const context = await browser.newContext({ viewport: { width: 1280, height: 1000 } });
			await context.route('**/*', r => r.request().url().startsWith(base + '/') ? r.continue() : r.abort());
			const page = await context.newPage();
			const errors = [];
			page.on('pageerror', e => errors.push(e.message));
			const answer = await page.goto(`${base}/${lang}/${seg}/?vorkarte=268454941&haendler=7006F4D8`);
			assert.equal(answer.status(), 200);
			await page.waitForSelector('.punkt.haendler');
			await page.waitForTimeout(600);

			const punkte = page.locator('.punkt.haendler');
			assert.equal(await punkte.count(), 2, lang + ': zwei belegte Standorte desselben NPCs sind nicht zwei Punkte');
			assert.equal(await page.locator('.punkt.haendler.stapel').count(), 0,
				lang + ': ein Punkt desselben NPCs steckt in einem Stapel');
			const stellen = await punkte.evaluateAll(ns => ns.map(n => [n.style.left, n.style.top, n.title]));
			assert.equal(new Set(stellen.map(s => s[0] + '/' + s[1])).size, 2, lang + ': beide Punkte liegen auf derselben Stelle');
			for (const [, , titel] of stellen) {
				assert.ok(titel.indexOf(name) >= 0, lang + ': Punkt nennt den NPC nicht: ' + titel);
			}
			assert.equal(errors.length, 0, lang + ': Seitenfehler: ' + errors.join(' | '));
			await context.close();
		}

		// 2) Different NPCs at one spot still become one stack with its count.
		const zweit = await browser.newContext({ viewport: { width: 1280, height: 1000 } });
		await zweit.addInitScript(() => {
			try { window.localStorage.setItem('mql.haendler', '1'); } catch (e) { /* ignore */ }
		});
		await zweit.route('**/*', r => r.request().url().startsWith(base + '/') ? r.continue() : r.abort());
		const karte = await zweit.newPage();
		await karte.goto(`${base}/de/karte/?vorkarte=268437716`);
		await karte.waitForSelector('.punkt.haendler');
		await karte.waitForTimeout(800);
		const stapel = karte.locator('.punkt.haendler.stapel');
		assert.ok(await stapel.count() > 0, 'verschiedene Händler an einem Ort bilden keinen Stapel');
		const titel = await stapel.evaluateAll(ns => ns.map(n => n.title));
		assert.ok(titel.some(t => /6 Händler an dieser Stelle/.test(t)),
			'Stapel nennt nicht alle sechs Händler: ' + titel.join(' | '));
		await zweit.close();
		console.log('NPC-Pins: zwei Standorte eines NPCs = zwei Punkte, verschiedene NPCs = ein Stapel');
	} finally {
		await browser.close();
	}
})();