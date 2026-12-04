'use strict';
/* The hidden chat trial: Basic challenge, page, mocked answer, phone width.
 *
 *   LLB_CHAT_USER=llb LLB_CHAT_PASS=… node tests/browser_chattest.js http://127.0.0.1:8817
 *
 * With LLB_CHAT_API_KEY=1 the last case asks the real model once and checks
 * that the answer carries catalog links. Without it everything stays offline. */
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');
const benutzer = process.env.LLB_CHAT_USER || '';
const passwort = process.env.LLB_CHAT_PASS || '';

async function schatten(page) {
	return page.evaluate(() => {
		const chat = document.querySelector('deep-chat');
		const sr = chat && chat.shadowRoot;
		if (!sr) { return null; }
		const ai = [...sr.querySelectorAll('.message-bubble.ai-message')];
		const user = [...sr.querySelectorAll('.message-bubble.user-message')];
		return {
			ai: ai.map((n) => n.textContent.trim()),
			user: user.map((n) => n.textContent.trim()),
			links: [...sr.querySelectorAll('.message-bubble a')].map((a) => a.getAttribute('href')),
			platzhalter: sr.querySelector('#text-input')?.getAttribute('deep-chat-placeholder-text') || '',
			leer: !sr.querySelector('#text-input'),
		};
	});
}

(async () => {
	assert.ok(benutzer && passwort, 'LLB_CHAT_USER und LLB_CHAT_PASS setzen');
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		/* A navigation would open the HTTP auth dialog and stall headless; the
		 * API request context reads status and challenge without a page. */
		const ohne = await browser.newContext({ viewport: { width: 1200, height: 900 } });
		const antwort = await ohne.request.get(`${base}/chattest/`);
		assert.equal(antwort.status(), 401, 'ohne Login 401');
		assert.match(antwort.headers()['www-authenticate'] || '', /Basic realm=/);
		await ohne.close();
		console.log('chattest: 401 ohne Login');

		for (const [breite, hoehe, thema] of [[1200, 900, 'dark'], [390, 844, 'light']]) {
			const context = await browser.newContext({ viewport: { width: breite, height: hoehe },
				httpCredentials: { username: benutzer, password: passwort } });
			const page = await context.newPage();
			const fehler = [];
			let anfrage = null;
			page.on('pageerror', (e) => fehler.push(e.message));
			await page.addInitScript(() => {
				localStorage.setItem('mql.charaktere', JSON.stringify({
					aktiv: 's|n',
					liste: {'s|n': {key: 's|n', name: 'Testchar', server: 's', account: 'a',
						klasse: 'Hunter', race: 'Elf', level: '123', date: '2026-12-04',
						quests: ['70000001', '70000002'], deeds: [], rezepte: [],
						handwerk: {FORESTER: [[9, 0, 1, 0, 1]], PROSPECTOR: [[6, 0, 1, 0, 0]]},
						ruf: [], importMeta: {quests: true, deeds: true, crafting: true}}}}));
			});

			await page.route('**/chattest/api.php', (route) => {
				anfrage = JSON.parse(route.request().postData() || '{}');
				return route.fulfill({
				status: 200, contentType: 'application/json',
				body: JSON.stringify({
					antwort: 'In Bree geben **drei Aufgaben** auf Stufe 20 bis 30 einen Bogen:\n\n'
						+ '- **Das letzte Kapitel des Bösen** – Stufe 24\n'
						+ '  [Bogen der Dúnedain](https://llb.sirhexalot.de/de/gegenstand/7001B373/)\n'
						+ '- **Die Toten läutern** – Stufe 24\n'
						+ '- **Die Falle aufstellen** – Stufe 30',
					werkzeuge: ['search_catalog', 'get_entry'],
					kosten: { ein: 20351, aus: 1813, cache: 7936, cent: 0.2266 },
				}),
				});
			});

			await page.goto(`${base}/chattest/`, { waitUntil: 'networkidle' });
			await page.waitForSelector('deep-chat', { timeout: 20000 });
			await page.waitForTimeout(1000);

			const stand = await page.evaluate(() => {
				const opt = document.getElementById('spielstand-opt');
				return {sichtbar: opt && !opt.hidden,
					text: document.getElementById('spielstand-name')?.textContent || '',
					geprueft: document.getElementById('spielstand')?.checked};
			});
			assert.ok(stand.sichtbar, 'Spielstand-Umschalter fehlt');
			assert.match(stand.text, /Stufe 123/, 'Spielstand im Umschalter: ' + stand.text);
			assert.equal(stand.geprueft, true);

			const start = await schatten(page);
			assert.ok(start, 'Deep-Chat-Schatten fehlt');
			assert.ok(start.ai.length >= 1, 'Begrüßung fehlt');
			assert.match(start.platzhalter, /Bree|quest|quête/i, 'Platzhalter: ' + start.platzhalter);
			assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false,
				'Seite läuft über (' + breite + 'px)');

			await page.fill('deep-chat #text-input', 'Welche Aufgaben in Bree geben einen Bogen?');
			await page.keyboard.press('Enter');
			await page.waitForFunction(() => {
				const sr = document.querySelector('deep-chat')?.shadowRoot;
				return sr && sr.querySelectorAll('.message-bubble.user-message').length >= 1
					&& sr.querySelectorAll('.message-bubble.ai-message').length >= 2;
			}, null, { timeout: 15000 });
			await page.waitForTimeout(400);

			assert.ok(anfrage && anfrage.spielstand, 'Spielstand nicht mitgesendet');
			assert.equal(anfrage.spielstand.stufe, 123);
			assert.equal(anfrage.spielstand.klasse, 'Hunter');
			assert.equal(anfrage.spielstand.berufe.length, 2);
			assert.equal(anfrage.spielstand.berufe[0].stufe, 9);

			const nachher = await schatten(page);
			assert.equal(nachher.user.length, 1, 'Frage nicht angezeigt');
			assert.match(nachher.ai[nachher.ai.length - 1], /drei Aufgaben/, 'Antwort fehlt');
			assert.ok(nachher.links.includes('https://llb.sirhexalot.de/de/gegenstand/7001B373/'),
				'Markdown-Link nicht klickbar: ' + JSON.stringify(nachher.links));
			const meta = await page.locator('#meta').innerText();
			assert.match(meta, /0\.227 Cent/, 'Kostenzeile fehlt: ' + meta);
			assert.match(meta, /Suche/, 'Werkzeugzeile fehlt: ' + meta);
			assert.deepEqual(fehler, [], 'JavaScript-Fehler: ' + fehler.join('; '));

			// Without the switch the character stays at home.
			await page.uncheck('#spielstand');
			await page.fill('deep-chat #text-input', 'Und ohne Spielstand?');
			await page.keyboard.press('Enter');
			await page.waitForTimeout(900);
			assert.ok(anfrage && !anfrage.spielstand, 'Spielstand trotz ausgesendet');

			// The example chips fill the input and send.
			await page.locator('[data-frage]').first().click();
			await page.waitForTimeout(600);
			const beispiele = await schatten(page);
			assert.ok(beispiele.user.length >= 2, 'Beispiel wurde nicht gesendet');

			await context.close();
			console.log('chattest check passed:', breite, thema);
		}

		if (process.env.LLB_CHAT_API_KEY === '1') {
			const context = await browser.newContext({ viewport: { width: 1200, height: 900 },
				httpCredentials: { username: benutzer, password: passwort } });
			const page = await context.newPage();
			await page.goto(`${base}/chattest/?lang=en`, { waitUntil: 'networkidle' });
			await page.waitForSelector('deep-chat', { timeout: 20000 });
			await page.waitForTimeout(800);
			await page.fill('deep-chat #text-input', 'Which quests in Bree give a bow at level 20 to 30?');
			await page.keyboard.press('Enter');
			await page.waitForFunction(() => {
				const sr = document.querySelector('deep-chat')?.shadowRoot;
				const ai = sr ? sr.querySelectorAll('.message-bubble.ai-message') : [];
				return ai.length >= 2;
			}, null, { timeout: 120000 });
			await page.waitForTimeout(500);
			const echt = await schatten(page);
			const text = echt.ai[echt.ai.length - 1];
			assert.ok(text.length > 80, 'Echte Antwort zu kurz: ' + text.slice(0, 80));
			assert.ok(echt.links.some((h) => h && h.startsWith('/en/') || /^https:\/\/llb\.sirhexalot\.de\/en\//.test(h)),
				'Echte Antwort ohne EN-Link: ' + JSON.stringify(echt.links));
			await context.close();
			console.log('chattest real answer passed:', text.slice(0, 60).replace(/\s+/g, ' '));
		}
	} finally {
		await browser.close();
	}
	console.log('chattest browser check passed');
})().catch((e) => { console.error(e); process.exit(1); });
