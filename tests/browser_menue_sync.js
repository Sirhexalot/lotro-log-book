'use strict';
/* Server and browser carry the same menu: same families, same entries, same
 * targets, in all three languages. The header is rendered by Shell::menuData()
 * and rebuilt by menue.js; a mismatch means the fallback and the script drift.
 * Usage: node tests/browser_menue_sync.js [http://127.0.0.1:8817]
 */
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const basis = (process.argv[2] || 'http://127.0.0.1:8817').replace(/\/$/, '');
/* Entity pages carry the server-rendered menu in the markup (layout.twig); the
 * application pages leave the nav empty and menue.js builds it. So the server
 * side is read from an entity page, the browser side from the start page. */
const SPRACHEN = [
	{ start: '/de/', seite: '/de/tat/7003E49A/', familie: 5, app: '/de/finden/' },
	{ start: '/en/', seite: '/en/deed/7003E49A/', familie: 5, app: '/en/find/' },
	{ start: '/fr/', seite: '/fr/prouesse/7003E49A/', familie: 5, app: '/fr/trouver/' },
];

const lesen = () => {
	const gruppen = [];
	document.querySelectorAll('#menue .familie-feld').forEach((feld) => {
		const knopf = feld.querySelector('.familie-knopf');
		const eintraege = [];
		feld.querySelectorAll('.familie-flieger a').forEach((a) => {
			eintraege.push([(a.querySelector('strong') || a).textContent.trim(), a.getAttribute('href')]);
		});
		gruppen.push([knopf ? knopf.textContent.trim() : '', eintraege]);
	});
	return gruppen;
};

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		for (const { start, seite, familie, app } of SPRACHEN) {
			const ohne = await browser.newContext({ javaScriptEnabled: false });
			const serverSeite = await ohne.newPage();
			await serverSeite.goto(basis + seite, { waitUntil: 'load' });
			const server = await serverSeite.evaluate(lesen);
			await ohne.close();

			const mit = await browser.newContext();
			const browserSeite = await mit.newPage();
			const fehler = [];
			browserSeite.on('pageerror', (error) => fehler.push(error.message));
			await browserSeite.goto(basis + start, { waitUntil: 'networkidle' });
			const client = await browserSeite.evaluate(lesen);
			await mit.close();

			assert.equal(server.length, familie, 'Familien im Servermenü: ' + seite);
			assert.equal(client.length, familie, 'Familien im Browsermenü: ' + start);
			assert.deepEqual(client, server, 'Server und Browser nennen dieselben Ziele: ' + start);
			const eintraege = server.reduce((summe, [, liste]) => summe + liste.length, 0);
			assert.equal(eintraege, 25, 'Einträge je Familie ergeben zusammen 25: ' + start);
			// Der Finder ersetzt den alten Aufgabenfinder an seiner Stelle.
			const aufgaben = server[0][1];
			const finderIndex = aufgaben.findIndex(([, ziel]) => ziel === app);
			assert.equal(finderIndex, 2, 'Finder steht nach den beiden Karten-Einträgen: ' + start);
			assert.match(aufgaben[finderIndex + 1][1], /kampfgruppen|warbands|troupes-de-guerre/,
				'Finder ersetzt den alten Eintrag vor Kampfgruppen: ' + start);
			assert.deepEqual(fehler, [], 'keine Konsolenfehler: ' + start);
			console.log(start + ': ' + familie + ' Familien, ' + eintraege + ' Einträge, Server = Browser');
		}
	} finally {
		await browser.close();
	}
})().catch((error) => { console.error(error); process.exitCode = 1; });
