'use strict';
/* The catalogue chat with an account: code login, chat, history, account.
 *
 *   LLB_CHAT_TEST_MAIL=… NODE_PATH=… node tests/browser_chat_konto.js https://llb.sirhexalot.de
 *
 * The test environment must run CHAT_OTP_TESTMODUS=1: the code page then shows
 * the six digits instead of sending a mail. Without that flag the login case
 * is skipped. With LLB_CHAT_API_KEY=1 one real answer is asked at the end and
 * the history is checked. */
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');
const mail = process.env.LLB_CHAT_TEST_MAIL || 'chattest@example.com';
const SEITE = { de: 'chat', en: 'chat', fr: 'chat' };

async function schatten(page) {
	return page.evaluate(() => {
		const chat = document.querySelector('deep-chat');
		const sr = chat && chat.shadowRoot;
		if (!sr) { return null; }
		return {
			ai: [...sr.querySelectorAll('.message-bubble.ai-message')].map((n) => n.textContent.trim()),
			user: [...sr.querySelectorAll('.message-bubble.user-message')].map((n) => n.textContent.trim()),
			links: [...sr.querySelectorAll('.message-bubble a')].map((a) => a.getAttribute('href')),
			platzhalter: sr.querySelector('#text-input')?.getAttribute('deep-chat-placeholder-text') || '',
		};
	});
}

async function anmelden(page, lang) {
	await page.goto(`${base}/${lang}/${SEITE[lang]}/`, { waitUntil: 'domcontentloaded' });
	await page.waitForSelector('input[name="email"]', { timeout: 20000 });
	await page.fill('input[name="email"]', mail);
	await page.click('button[type="submit"]');
	await page.waitForLoadState('domcontentloaded');
	const testcode = await page.locator('.kchat-test').innerText().catch(() => '');
	const code = (testcode.match(/[0-9]{6}/) || [])[0];
	if (!code) { return false; }
	await page.fill('input[name="code"]', code);
	await page.click('button[type="submit"]');
	await page.waitForLoadState('domcontentloaded');
	await page.waitForSelector('deep-chat', { timeout: 20000 });
	return true;
}

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		const start = await browser.newContext({ viewport: { width: 1200, height: 950 } });
		const seite = await start.newPage();
		await seite.goto(`${base}/de/chat/`, { waitUntil: 'domcontentloaded' });
		assert.ok(await seite.locator('input[name="email"]').count(), 'Anmeldeformular fehlt');
		assert.equal(await seite.locator('deep-chat').count(), 0, 'Chat ohne Anmeldung sichtbar');
		await start.close();
		console.log('chat-konto: Anmeldung erzwungen');

		for (const [lang, breite, hoehe, thema] of [['de', 1200, 950, 'dark'], ['en', 390, 844, 'light']]) {
			const context = await browser.newContext({ viewport: { width: breite, height: hoehe } });
			const page = await context.newPage();
			const fehler = [];
			page.on('pageerror', (e) => fehler.push(e.message));
			await page.addInitScript(() => {
				localStorage.setItem('mql.charaktere', JSON.stringify({
					aktiv: 's|n', liste: {'s|n': {key: 's|n', name: 'Testchar', server: 's',
						account: 'a', klasse: 'Hunter', race: 'Elf', level: '123',
						date: '2026-12-04', quests: ['70000001'], deeds: [],
						rezepte: [], handwerk: {FORESTER: [[9, 0, 1, 0, 1]]},
						ruf: [], importMeta: {quests: true}}}}));
			});

			const angemeldet = await anmelden(page, lang);
			if (!angemeldet) {
				console.log('chat-konto: Testmodus aus, Login übersprungen');
				await context.close();
				continue;
			}

			let anfrage = null;
			await page.route('**/chat/api/', (route) => {
				anfrage = JSON.parse(route.request().postData() || '{}');
				return route.fulfill({ status: 200, contentType: 'application/json',
					body: JSON.stringify({
						antwort: 'In Bree geben **drei Aufgaben** einen Bogen:\n\n'
							+ '- [Das letzte Kapitel des Bösen](https://llb.sirhexalot.de/de/aufgabe/700076B8/)',
						werkzeuge: ['search_catalog'], rest: 28,
						kosten: {ein: 9089, aus: 795, cache: 0, cent: 0.127},
					}) });
			});

			await page.waitForSelector('deep-chat', { timeout: 20000 });
			await page.waitForTimeout(900);
			const kopf = await page.evaluate(() => ({
				titel: document.querySelector('h1')?.textContent || '',
				rest: document.querySelector('.kchat-quote')?.textContent || '',
				stand: document.getElementById('spielstand-opt')?.hidden === false,
			}));
			assert.ok(kopf.titel, 'Chatkopf fehlt');
			assert.match(kopf.rest, /28|30/, 'Kontingentzeile fehlt: ' + kopf.rest);
			assert.ok(kopf.stand, 'Spielstand-Umschalter fehlt');

			await page.fill('deep-chat #text-input', 'Welche Aufgaben in Bree geben einen Bogen?');
			await page.keyboard.press('Enter');
			await page.waitForFunction(() => {
				const sr = document.querySelector('deep-chat')?.shadowRoot;
				return sr && sr.querySelectorAll('.message-bubble.ai-message').length >= 2;
			}, null, { timeout: 20000 });
			await page.waitForTimeout(400);
			const nachher = await schatten(page);
			assert.equal(nachher.user.length, 1, 'Frage fehlt');
			assert.match(nachher.ai[nachher.ai.length - 1], /drei Aufgaben/, 'Antwort fehlt');
			assert.ok(nachher.links.includes('https://llb.sirhexalot.de/de/aufgabe/700076B8/'), 'Link fehlt');
			assert.ok(anfrage && anfrage.spielstand && anfrage.spielstand.stufe === 123,
				'Spielstand nicht mitgesendet');
			assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false,
				'Seite läuft über (' + breite + 'px)');
			assert.deepEqual(fehler, [], 'JavaScript-Fehler: ' + fehler.join('; '));

			await page.goto(`${base}/${lang}/chat/konto/`, { waitUntil: 'domcontentloaded' });
			const konto = await page.locator('body').innerText();
			assert.ok(konto.includes(mail), 'Konto nennt die E-Mail nicht');
			assert.match(konto, /30/, 'Konto nennt das Kontingent nicht');
			await page.goto(`${base}/${lang}/chat/verlauf/`, { waitUntil: 'domcontentloaded' });
			assert.ok(await page.locator('h1').innerText(), 'Verlauf ohne Titel');

			await context.close();
			console.log('chat-konto check passed:', lang, breite, thema);
		}

		for (const lang of Object.keys(SEITE)) {
			const context = await browser.newContext({ viewport: { width: 1200, height: 900 } });
			const antwort = await context.request.get(`${base}/${lang}/chat/`);
			assert.equal(antwort.status(), 200, 'Seite ' + lang);
			await context.close();
		}

		if (process.env.LLB_CHAT_API_KEY === '1') {
			const context = await browser.newContext({ viewport: { width: 1200, height: 950 } });
			const page = await context.newPage();
			if (await anmelden(page, 'de')) {
				await page.fill('deep-chat #text-input', 'Wo finde ich Eichenzweige?');
				await page.keyboard.press('Enter');
				await page.waitForFunction(() => {
					const sr = document.querySelector('deep-chat')?.shadowRoot;
					return sr && sr.querySelectorAll('.message-bubble.ai-message').length >= 2;
				}, null, { timeout: 120000 });
				await page.waitForTimeout(500);
				const echt = await schatten(page);
				assert.ok(echt.ai[echt.ai.length - 1].length > 80, 'Echte Antwort zu kurz');
				await page.goto(`${base}/de/chat/verlauf/`, { waitUntil: 'domcontentloaded' });
				const verlauf = await page.locator('body').innerText();
				assert.ok(verlauf.includes('Eichenzweige'), 'Verlauf ohne echte Frage');
				const loeschen = page.locator('form.kchat-aktion button.kchat-chip').first();
				if (await loeschen.count()) {
					await loeschen.click();
					await page.waitForLoadState('domcontentloaded');
				}
				await context.close();
				console.log('chat-konto: echte Antwort und Verlauf geprüft');
			}
		}
	} finally {
		await browser.close();
	}
	console.log('chat-konto browser check passed');
})().catch((e) => { console.error(e); process.exit(1); });
