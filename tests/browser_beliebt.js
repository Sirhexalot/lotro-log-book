'use strict';
/* The start page's "Beliebt" block: four groups, five names, no numbers.
 *
 * It sits between "Neu im Logbuch" and "Mehr Möglichkeiten", every name is a
 * box and the whole box is the link to the entity page. The block must stay
 * inside the content width on a phone and name the real pages, not ids.
 *
 *   NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_beliebt.js http://127.0.0.1:8817
 */
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const basis = (process.argv[2] || 'http://127.0.0.1:8817').replace(/\/$/, '');
const sprachen = [
	{ lang: 'de', gruppen: ['Gegenstände', 'Landschaften', 'Aufgaben', 'Taten'], pfad: '/de/' },
	{ lang: 'en', gruppen: ['Items', 'Landscapes', 'Quests', 'Deeds'], pfad: '/en/' },
	{ lang: 'fr', gruppen: ['Objets', 'Zones', 'Quêtes', 'Prouesses'], pfad: '/fr/' }
];

async function pruefe(page, sprache, breite) {
	await page.setViewportSize({ width: breite, height: 900 });
	await page.goto(basis + sprache.pfad, { waitUntil: 'domcontentloaded' });

	const stand = await page.evaluate(() => {
		const block = document.querySelector('section.beliebt');
		if (!block) return null;
		const geschwister = [...block.parentElement.children];
		const i = geschwister.indexOf(block);
		const gruppen = [...block.querySelectorAll('.beliebt-gruppe')].map((g) => ({
			titel: g.querySelector('h3')?.textContent.trim() || '',
			namen: [...g.querySelectorAll('li a')].map((a) => ({
				text: a.textContent.replace(/^\d+/, '').trim(),
				href: a.getAttribute('href'),
				ganzeBox: a.getBoundingClientRect().height > 24
			}))
		}));
		return {
			vorher: geschwister[i - 1]?.className || '',
			nachher: geschwister[i + 1]?.className || '',
			gruppen,
			ueberlauf: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1
		};
	});

	assert.ok(stand, 'Beliebt-Block fehlt auf ' + sprache.pfad);
	assert.match(stand.vorher, /neuigkeiten/, 'Block steht nicht nach den Neuigkeiten');
	assert.match(stand.nachher, /start-extras/, 'Block steht nicht vor den Extras');
	assert.deepEqual(stand.gruppen.map((g) => g.titel), sprache.gruppen);
	assert.equal(stand.ueberlauf, false, 'horizontaler Überlauf bei ' + breite + 'px');

	sprache.gruppen.forEach((titel, nummer) => {
		const gruppe = stand.gruppen[nummer];
		assert.equal(gruppe.namen.length, 5, titel + ': nicht fünf Namen');
		for (const eintrag of gruppe.namen) {
			assert.ok(eintrag.text.length > 1, titel + ': Name fehlt');
			assert.match(eintrag.href, new RegExp('^/' + sprache.lang + '/[a-z-]+/[A-Za-z0-9]+/$'),
				titel + ': Link zeigt nicht auf eine Detailseite (' + eintrag.href + ')');
			assert.ok(eintrag.ganzeBox, titel + ': Name ist keine Box');
		}
	});
	return stand.gruppen.map((g) => g.namen.map((n) => n.href));
}

(async () => {
	const browser = await chromium.launch();
	const page = await browser.newPage();
	const fehler = [];
	page.on('pageerror', (error) => fehler.push(error.message));
	try {
		for (const sprache of sprachen) {
			for (const breite of [1280, 390]) {
				const links = await pruefe(page, sprache, breite);
				console.log(`${sprache.lang} @${breite}: 4 Gruppen, ${links.flat().length} Links`);
			}
		}
		assert.deepEqual(fehler, [], 'JavaScript-Fehler auf der Startseite');
		console.log('OK: Beliebt-Block in DE/EN/FR, Desktop und Mobil');
	} finally {
		await browser.close();
	}
})().catch((error) => {
	console.error(error);
	process.exit(1);
});
