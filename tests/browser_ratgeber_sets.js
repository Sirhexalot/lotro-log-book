'use strict';
/* Ratgeber-Set-Prüfung: getragene Sets, Sets in den Vorschlägen und ein
 * besseres Set – dazu die ehrliche Auskunft, wenn nichts davon gilt.
 *
 *   node tests/browser_ratgeber_sets.js http://127.0.0.1:8817
 *
 * Zwei synthetische Importe: einer trägt sechs Teile eines echten Sets, einer
 * trägt Stücke außerhalb jedes Sets. Die Set-Datei darf erst mit dem Öffnen des
 * Blocks geladen werden, nicht mit der Seite.
 */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');

const SETS_DATEI = path.join(__dirname, '..', 'web', 'rat-sets.js');
assert.ok(fs.existsSync(SETS_DATEI), 'web/rat-sets.js fehlt (tools/build_rat_sets.py)');
const sandbox = {};
new Function('window', fs.readFileSync(SETS_DATEI, 'utf8'))(sandbox);
const SETS = sandbox.MQL_RAT_SETS;

/* Ein Jäger-Set mit sechs Rüstungsteilen und einem belegten Bonus: die
 * getragenen Stücke gehören nachweislich zu einem Set. */
const SET_NAME = 'Rüstzeug des trittsicheren Jägersmannes';
const setId = Object.keys(SETS.sets).find((id) => SETS.sets[id].n.de === SET_NAME);
assert.ok(setId, 'Set nicht gefunden: ' + SET_NAME);
const TEILE = [
	['HEAD', '700459DE'], ['SHOULDER', '70045A8C'], ['BREAST', '70045A4B'],
	['HANDS', '70045ABB'], ['LEGS', '70045A7B'], ['FEET', '70045A53']
];
TEILE.forEach(([, id]) => assert.ok(SETS.sets[setId].i.indexOf(id) >= 0,
	'Stück gehört nicht zum Set: ' + id));
assert.ok(SETS.sets[setId].b.length > 0, 'Set ohne belegten Bonus: ' + SET_NAME);

/* Ohne Set: zwei echte Katalogstücke, die zu keinem Set gehören. */
function ohneSet() {
	const belegt = new Set();
	Object.keys(SETS.sets).forEach((id) => SETS.sets[id].i.forEach((teil) => belegt.add(teil)));
	return ['700471D7', '700471C9'].filter((id) => !belegt.has(id));
}

const SUMMARY = `<?xml version="1.0" encoding="UTF-8"?>
<character name="Setprobe" server="Testserver" account="Testkonto" class="Hunter" race="hobbit" level="120" importDate="1795366744469"/>`;

const QUESTS = `<?xml version="1.0" encoding="UTF-8"?>
<questsStatus>
	<questStatus key="1879048193" name="Auftrag der Probe" state="COMPLETED" completionCount="1"/>
</questsStatus>`;

/** Getragenes Stück als XML; die Stufe 1 macht jedes höhere Katalogstück besser. */
function platz(name, hexId) {
	return `<equipmentSlot name="${name}">
		<item key="${parseInt(hexId, 16)}" name="Probe ${hexId}" level="1" durability="60" instanceId="${hexId}"/>
	</equipmentSlot>`;
}

const GEAR_SET = `<?xml version="1.0" encoding="UTF-8"?>
<character name="Setprobe" level="120" date="1795366744469" version="1">
	<equipment>
		${TEILE.map(([platzName, id]) => platz(platzName, id)).join('\n\t\t')}
	</equipment>
</character>`;

const GEAR_OHNE = `<?xml version="1.0" encoding="UTF-8"?>
<character name="Setprobe" level="120" date="1795366744469" version="1">
	<equipment>
		${platz('HEAD', ohneSet()[0])}
		${platz('BREAST', ohneSet()[1] || ohneSet()[0])}
	</equipment>
</character>`;

function importOrdner(dateiname) {
	const ordner = fs.mkdtempSync(path.join(os.tmpdir(), 'llb-sets-'));
	const toon = path.join(ordner, 'characters', 'toon-00003');
	fs.mkdirSync(toon, { recursive: true });
	fs.writeFileSync(path.join(toon, 'summary.xml'), SUMMARY);
	fs.writeFileSync(path.join(toon, 'questsStatus.xml'), QUESTS);
	fs.writeFileSync(path.join(toon, 'current.xml'), dateiname);
	return ordner;
}

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		const context = await browser.newContext({ viewport: { width: 1280, height: 1000 } });
		const page = await context.newPage();
		const fehler = [];
		page.on('pageerror', (e) => fehler.push(String(e)));
		const setAnfragen = [];
		page.on('request', (anfrage) => {
			if (anfrage.url().includes('/rat-sets.js')) { setAnfragen.push(anfrage.url()); }
		});

		const ordner = importOrdner(GEAR_SET);
		await page.goto(base + '/de/spielstand/', { waitUntil: 'load' });
		await page.setInputFiles('#ordner', ordner);
		await page.waitForTimeout(3500);
		await page.goto(base + '/de/ratgeber/', { waitUntil: 'load' });
		await page.waitForTimeout(1500);

		/* Vor dem Öffnen darf die Set-Datei nicht geladen sein. */
		assert.equal(setAnfragen.length, 0, 'Set-Datei wird schon mit der Seite geladen');
		assert.equal(await page.locator('#rat-sets').evaluate((n) => n.hidden), false,
			'Set-Block fehlt trotz importierter Ausrüstung');

		await page.click('#rat-sets > summary');
		await page.waitForFunction(() => document.querySelectorAll('#rat-sets-liste li.rat-set').length > 0,
			{ timeout: 20000 });
		assert.ok(setAnfragen.length > 0, 'Set-Datei wurde beim Öffnen nicht geladen');

		const getragen = await page.evaluate(() => Array
			.from(document.querySelectorAll('#rat-sets-liste li.rat-set'))
			.map((li) => ({
				name: li.querySelector('.rat-set-name, .rat-set-kopf a').textContent.trim(),
				href: li.querySelector('a').getAttribute('href'),
				text: li.textContent.replace(/\s+/g, ' ').trim()
			})));
		assert.ok(getragen.length >= 1, 'kein getragenes Set genannt');
		const setZeile = getragen.find((zeile) => zeile.name === SET_NAME);
		assert.ok(setZeile, 'getragenes Set fehlt: ' + JSON.stringify(getragen));
		assert.match(setZeile.text, /6 von 6 Teilen/, 'Teilezahl fehlt: ' + setZeile.text);
		assert.match(setZeile.href, /^\/de\/set\/[0-9A-F]{8}\/$/, 'Set-Link zeigt nicht auf die Set-Seite');
		assert.match(setZeile.text, /ab 2 Teilen/, 'geltender Bonus fehlt: ' + setZeile.text);
		assert.match(setZeile.text, /\+208 Beweglichkeit/,
			'Bonuswert fehlt: ' + setZeile.text);
		const setLi = page.locator('#rat-sets-liste li.rat-set').filter({ hasText: SET_NAME }).first();
		await setLi.locator('details > summary').click();
		await setLi.locator('.set-card[data-teil]').first().waitFor({ timeout: 20000 });
		assert.ok(await setLi.locator('.set-card-values').count() > 0,
			'Setkarten mit Werten wurden nicht nachgeladen');
		assert.ok(await setLi.locator('.set-card-sources').count() > 0,
			'Quellen fehlen auf den nachgeladenen Setkarten');
		await page.goto(base + '/de/ratgeber/?set=' + setId, { waitUntil: 'load' });
		await page.waitForFunction(() => document.querySelector('#rat-sets')?.open
			&& document.querySelector('#rat-sets-liste details[open]'),
		{ timeout: 20000 });

		await page.click('#rat-sets-pruefen');
		await page.waitForFunction(() => !document.getElementById('rat-sets-ergebnis').hidden
			&& document.getElementById('rat-sets-ergebnis-hinweis').textContent.trim() === '',
			{ timeout: 120000 });

		const vorschlaege = await page.evaluate(() => ({
			sichtbar: !document.getElementById('rat-sets-vorschlaege').hidden,
			zeilen: Array.from(document.querySelectorAll('#rat-sets-vorschlaege-liste li.rat-set'))
				.map((li) => li.textContent.replace(/\s+/g, ' ').trim()),
			leer: document.getElementById('rat-sets-vorschlaege-liste').textContent.trim()
		}));
		assert.ok(vorschlaege.sichtbar, 'Block der Vorschlags-Sets fehlt');
		assert.ok(vorschlaege.zeilen.length > 0 || /kein Set/.test(vorschlaege.leer),
			'Vorschlags-Sets ohne Inhalt: ' + vorschlaege.leer);
		vorschlaege.zeilen.forEach((zeile) => assert.match(zeile, /aus \d+ Vorschlägen/,
			'Vorschlags-Zeile ohne Anzahl: ' + zeile));

		const besser = await page.evaluate(() => ({
			sichtbar: !document.getElementById('rat-sets-besser').hidden,
			zeilen: Array.from(document.querySelectorAll('#rat-sets-besser-liste li.rat-set'))
				.map((li) => li.textContent.replace(/\s+/g, ' ').trim()),
			leer: document.getElementById('rat-sets-besser-liste').textContent.trim()
		}));
		assert.ok(besser.sichtbar, 'Block der besseren Sets fehlt');
		assert.ok(besser.zeilen.length > 0, 'kein besseres Set bei Stufe 1: ' + besser.leer);
		besser.zeilen.forEach((zeile) => assert.match(zeile, /besseren Teilen/,
			'besseres Set ohne Teilezahl: ' + zeile));

		/* Mobil bleibt der Block im Bild. */
		await page.setViewportSize({ width: 390, height: 844 });
		assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1),
			false, 'Set-Block läuft mobil seitlich über');
		await page.setViewportSize({ width: 1280, height: 1000 });

		/* Zweiter Charakter ohne Set: der Block sagt es, statt ein Set zu erfinden. */
		await page.evaluate(() => localStorage.removeItem('mql.charaktere'));
		const ordner2 = importOrdner(GEAR_OHNE);
		await page.goto(base + '/de/spielstand/', { waitUntil: 'load' });
		await page.setInputFiles('#ordner', ordner2);
		await page.waitForTimeout(3500);
		await page.goto(base + '/de/ratgeber/', { waitUntil: 'load' });
		await page.waitForTimeout(1200);
		await page.click('#rat-sets > summary');
		await page.waitForFunction(() => /keine Teile eines Sets|no piece of a set|aucune pièce d’un ensemble/i
			.test(document.getElementById('rat-sets-hinweis').textContent),
			{ timeout: 20000 });
		const hinweis = await page.locator('#rat-sets-hinweis').textContent();
		assert.match(hinweis, /keine Teile eines Sets/, 'Hinweis ohne Set fehlt: ' + hinweis);
		assert.equal(await page.locator('#rat-sets-liste li.rat-set').count(), 0,
			'Set erfunden, obwohl keines getragen wird');

		assert.deepEqual(fehler, [], 'JavaScript-Fehler: ' + fehler.join(' | '));
		console.log('Ratgeber-Sets: getragene Sets, Vorschlags-Sets und besseres Set ok');
		fs.rmSync(ordner, { recursive: true, force: true });
		fs.rmSync(ordner2, { recursive: true, force: true });
	} finally {
		await browser.close();
	}
})().catch((error) => { console.error(error); process.exitCode = 1; });
