'use strict';
/* Item page: the shown item against the piece the imported character wears.
 *
 *   node tests/browser_gegenstand_vergleich.js http://127.0.0.1:8817
 *
 * The import folder is synthesised here; no personal export is read. Covered:
 * no import, worn piece with values (units and deltas), no worn piece in the
 * slot, two worn rings (select), a scalable item evaluated at the character's
 * level, a worn piece without imported values, DE/EN/FR and the phone width.
 */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');

const SUMMARY = `<?xml version="1.0" encoding="UTF-8"?>
<character name="Vergleich" server="Testserver" account="Testkonto" class="Hunter" race="hobbit" level="123" importDate="1795366744469"/>`;

const QUESTS = `<?xml version="1.0" encoding="UTF-8"?>
<questsStatus>
	<questStatus key="1879048193" name="Auftrag der Probe" state="COMPLETED" completionCount="1"/>
</questsStatus>`;

/* Chest 90 armour / 50 vitality / 14 agility, hands with values, two rings;
   everything in hundredths, as the Companion writes it. */
const GEAR = `<?xml version="1.0" encoding="UTF-8"?>
<character name="Vergleich" level="123" date="1795366744469" version="1">
	<equipment>
		<equipmentSlot name="BREAST">
			<item key="1879399465" name="Alter Kettenpanzer" level="6" durability="60" instanceId="05">
				<stats mode="AUTO"><resultStats>
					<stat name="ARMOUR" value="9000"/>
					<stat name="VITALITY" value="5000"/>
					<stat name="AGILITY" value="1400"/>
				</resultStats></stats>
			</item>
		</equipmentSlot>
		<equipmentSlot name="HANDS">
			<item key="1879399470" name="Alte Handschuhe" level="60" durability="50" instanceId="07">
				<stats mode="AUTO"><resultStats>
					<stat name="ARMOUR" value="8000"/>
					<stat name="VITALITY" value="2000"/>
					<stat name="FINESSE" value="1000"/>
				</resultStats></stats>
			</item>
		</equipmentSlot>
		<equipmentSlot name="RIGHT_FINGER">
			<item key="1879399000" name="Schwacher Ring" level="20">
				<stats mode="AUTO"><resultStats><stat name="VITALITY" value="1000"/></resultStats></stats>
			</item>
		</equipmentSlot>
		<equipmentSlot name="LEFT_FINGER">
			<item key="1879399001" name="Starker Ring" level="60">
				<stats mode="AUTO"><resultStats><stat name="VITALITY" value="3000"/></resultStats></stats>
			</item>
		</equipmentSlot>
	</equipment>
</character>`;

/* The same character, but the worn hands carry no stat block. */
const GEAR_OHNE_WERTE = `<?xml version="1.0" encoding="UTF-8"?>
<character name="OhneWerte" level="123" date="1795366744469" version="1">
	<equipment>
		<equipmentSlot name="HANDS">
			<item key="1879399470" name="Alte Handschuhe" level="60" durability="50" instanceId="07"/>
		</equipmentSlot>
	</equipment>
</character>`;

function importOrdner(gear, name) {
	const ordner = fs.mkdtempSync(path.join(os.tmpdir(), 'llb-itemvergleich-'));
	const toon = path.join(ordner, 'characters', 'toon-' + name);
	fs.mkdirSync(toon, { recursive: true });
	fs.writeFileSync(path.join(toon, 'summary.xml'), SUMMARY.replace('name="Vergleich"', 'name="' + name + '"'));
	fs.writeFileSync(path.join(toon, 'questsStatus.xml'), QUESTS);
	fs.writeFileSync(path.join(toon, 'current.xml'), gear);
	return ordner;
}

async function importiere(page, ordner) {
	await page.goto(base + '/de/spielstand/', { waitUntil: 'load' });
	await page.setInputFiles('#ordner', ordner);
	await page.waitForTimeout(3500);
}

function seite(page, pfad) {
	return page.goto(base + pfad, { waitUntil: 'load' });
}

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		/* --- No import: nothing appears ------------------------------------ */
		const leer = await browser.newContext({ viewport: { width: 1180, height: 1000 } });
		await leer.route(/googletagmanager|google-analytics|goatcounter|gc\.zgo\.at/, (r) => r.abort());
		const leerSeite = await leer.newPage();
		await seite(leerSeite, '/de/gegenstand/7004A638/');
		assert.equal(await leerSeite.locator('#item-vergleich').isVisible(), false,
			'without an import the comparison must stay hidden');
		await leer.close();
		console.log('ohne Import: kein Vergleich ok');

		/* --- Worn piece with values --------------------------------------- */
		const context = await browser.newContext({ viewport: { width: 1180, height: 1100 } });
		await context.route(/googletagmanager|google-analytics|goatcounter|gc\.zgo\.at/, (r) => r.abort());
		const page = await context.newPage();
		const fehler = [];
		page.on('pageerror', (e) => fehler.push(String(e)));
		await importiere(page, importOrdner(GEAR, 'Vergleich'));

		await seite(page, '/de/gegenstand/7004A638/');
		await page.waitForFunction(() => {
			const feld = document.getElementById('item-vergleich');
			return feld && !feld.hidden && feld.querySelector('.item-vergleich-fazit');
		});
		const vergleich = page.locator('#item-vergleich');
		const text = await vergleich.innerText();
		assert.match(text, /Vergleich mit deinem getragenen Stück/);
		assert.match(text, /Du trägst: Alter Kettenpanzer · Stufe 6/);
		assert.match(text, /In allen Werten schlechter/);
		const zeilen = await page.locator('#item-vergleich .item-vergleich-zeile').allInnerTexts();
		const ruestung = zeilen.find((z) => z.startsWith('Rüstung'));
		assert.ok(ruestung, 'Rüstung fehlt: ' + zeilen.join(' | '));
		assert.match(ruestung.replace(/\s+/g, ' '), /Rüstung 90 26 −64/);
		const vitalitaet = zeilen.find((z) => z.startsWith('Vitalität'));
		assert.match(vitalitaet.replace(/\s+/g, ' '), /Vitalität 50 1 −49/);
		const beweglichkeit = zeilen.find((z) => z.startsWith('Beweglichkeit'));
		assert.match(beweglichkeit.replace(/\s+/g, ' '), /Beweglichkeit 14 0 −14/);
		assert.match(text, /Werte aus deinem Spielstand und dem Gegenstandskatalog/);
		console.log('de: getragenes Stück, Werte und Unterschiede ok');

		await seite(page, '/en/item/7004A638/');
		await page.waitForFunction(() => {
			const feld = document.getElementById('item-vergleich');
			return feld && !feld.hidden && feld.querySelector('.item-vergleich-fazit');
		});
		const englisch = await page.locator('#item-vergleich').innerText();
		assert.match(englisch, /Compared with what you wear/);
		assert.match(englisch, /Worse in every stat/);
		assert.match(englisch, /Values from your save and the item catalogue/);
		await seite(page, '/fr/objet/7004A638/');
		await page.waitForFunction(() => {
			const feld = document.getElementById('item-vergleich');
			return feld && !feld.hidden && feld.querySelector('.item-vergleich-fazit');
		});
		const franzoesisch = await page.locator('#item-vergleich').innerText();
		assert.match(franzoesisch, /Comparaison avec la pièce que vous portez/);
		assert.match(franzoesisch, /Moins bon sur toutes les valeurs/);
		console.log('en/fr: Vergleich ok');

		/* --- Empty slot ---------------------------------------------------- */
		await seite(page, '/de/gegenstand/70000BB0/');
		await page.waitForFunction(() => {
			const feld = document.getElementById('item-vergleich');
			return feld && !feld.hidden;
		});
		assert.match(await page.locator('#item-vergleich').innerText(),
			/Vergleich mit deinem getragenen Stück[\s\S]*Auf diesem Platz trägst du nichts\./);
		console.log('de: leerer Platz ok');

		/* --- Two rings: the weaker one first, switchable ------------------- */
		await seite(page, '/de/gegenstand/70000BC3/');
		await page.waitForFunction(() => {
			const feld = document.getElementById('item-vergleich');
			return feld && !feld.hidden && feld.querySelector('.item-vergleich-getragen');
		});
		const auswahl = page.locator('#item-vergleich select');
		assert.equal(await auswahl.count(), 1);
		const optionen = await auswahl.locator('option').allInnerTexts();
		assert.deepEqual(optionen.map((o) => o.split(' · ')[0]), ['Schwacher Ring', 'Starker Ring']);
		assert.match(await page.locator('#item-vergleich .item-vergleich-getragen').innerText(),
			/Schwacher Ring/);
		await auswahl.selectOption('1');
		await page.waitForFunction(() => {
			const gewaehlt = document.querySelector('#item-vergleich .item-vergleich-getragen');
			return gewaehlt && gewaehlt.textContent.includes('Starker Ring');
		});
		console.log('de: zwei Ringe, Auswahl ok');

		/* --- Scalable item: values at the character's item level ----------- */
		await seite(page, '/de/gegenstand/700290A4/');
		await page.waitForFunction(() => {
			const feld = document.getElementById('item-vergleich');
			return feld && !feld.hidden && feld.querySelector('.item-vergleich-fazit');
		});
		const skaliert = await page.locator('#item-vergleich').innerText();
		assert.match(skaliert, /Werte auf Gegenstandsstufe 395\./,
			'das skalierte Stück muss auf der wirksamen Gegenstandsstufe stehen');
		const skaliertZeilen = await page.locator('#item-vergleich .item-vergleich-zeile').allInnerTexts();
		const skaliertRuestung = skaliertZeilen.find((z) => z.startsWith('Rüstung'));
		assert.match(skaliertRuestung.replace(/\s+/g, ' '), /Rüstung 80 2\.164 \+2\.084/);
		console.log('de: skalierbares Stück auf wirksamer Stufe ok');

		/* --- Phone width ---------------------------------------------------- */
		await page.setViewportSize({ width: 360, height: 900 });
		await seite(page, '/de/gegenstand/7004A638/');
		await page.waitForFunction(() => {
			const feld = document.getElementById('item-vergleich');
			return feld && !feld.hidden && feld.querySelector('.item-vergleich-fazit');
		});
		assert.equal(await page.evaluate(() =>
			document.documentElement.scrollWidth > document.documentElement.clientWidth), false,
			'phone width must not scroll sideways');
		console.log('mobil: kein Überlauf ok');

		assert.deepEqual(fehler, [], 'JavaScript-Fehler: ' + fehler.join(' | '));
		await context.close();

		/* --- Worn piece without values -------------------------------------- */
		const still = await browser.newContext({ viewport: { width: 1180, height: 1000 } });
		await still.route(/googletagmanager|google-analytics|goatcounter|gc\.zgo\.at/, (r) => r.abort());
		const stillSeite = await still.newPage();
		await importiere(stillSeite, importOrdner(GEAR_OHNE_WERTE, 'OhneWerte'));
		await seite(stillSeite, '/de/gegenstand/700290A4/');
		await stillSeite.waitForFunction(() => {
			const feld = document.getElementById('item-vergleich');
			return feld && !feld.hidden && feld.querySelector('.item-vergleich-hinweis');
		});
		assert.match(await stillSeite.locator('#item-vergleich').innerText(),
			/Der Spielstand nennt für dein getragenes Stück keine Werte; verglichen ist nur die Gegenstandsstufe\./);
		console.log('de: getragenes Stück ohne Werte ok');
		await still.close();
	} finally {
		await browser.close();
	}
})().catch((error) => { console.error(error); process.exitCode = 1; });
