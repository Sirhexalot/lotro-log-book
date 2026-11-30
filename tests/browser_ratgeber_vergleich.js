'use strict';
/* Ratgeber-Vergleich: Bezugsstufe, Vergleichsart, Skalierung, Umschmieden und
 * der Vergleich über die Werte statt nur über die Gegenstandsstufe.
 *
 *   node tests/browser_ratgeber_vergleich.js http://127.0.0.1:8817
 *
 * The import folder is synthesised from the generated stat table
 * (`web/gegenstand-werte.js`): a level-123 hunter wearing a catalogue leg piece
 * whose item level is missing in the export (402 comes from the client
 * reference), a legendary weapon, and three armour pieces –
 *   HEAD  = catalogue values ×0.7  → the comparison runs, nothing may be lost;
 *   BREAST= catalogue values plus one stat no candidate has → trade list;
 *   HANDS = catalogue values ×100  → import and catalogue disagree, so the
 *           advisor must refuse the comparison instead of inventing numbers.
 * No personal export is read.
 */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');

/* Die erzeugte Wertetabelle: was der Katalog dem Stück zuschreibt. */
const werteDatei = path.join(__dirname, '..', 'web', 'gegenstand-werte.js');
assert.ok(fs.existsSync(werteDatei), 'web/gegenstand-werte.js fehlt (tools/build_ratwerte.py)');
const werteSandbox = {};
new Function('window', fs.readFileSync(werteDatei, 'utf8'))(werteSandbox);
const WERTE = werteSandbox.MQL_GEGENSTAND_WERTE;

/** Werte eines Katalogstücks als XML-Statblock, mit Faktor und Zusatz. */
function statBlock(id, faktor, zusatz, nur) {
	const eintrag = WERTE.items[id];
	assert.ok(eintrag, 'Werte fehlen für ' + id);
	const stats = (eintrag[1] || [])
		.map(([nummer, wert]) => ({name: WERTE.keys[nummer], value: Math.round(wert * faktor)}))
		.filter((s) => !nur || nur.indexOf(s.name) >= 0);
	if (zusatz) { stats.push(zusatz); }
	return stats.map((s) => `<stat name="${s.name}" value="${s.value}"/>`).join('');
}

const SUMMARY = `<?xml version="1.0" encoding="UTF-8"?>
<character name="Vergleich" server="Testserver" account="Testkonto" class="Hunter" race="hobbit" level="123" importDate="1795366744469"/>`;

const QUESTS = `<?xml version="1.0" encoding="UTF-8"?>
<questsStatus>
	<questStatus key="1879048193" name="Auftrag der Probe" state="COMPLETED" completionCount="1"/>
</questsStatus>`;

/* Der Import rechnet in Hundertsteln; 70 entspricht dem Katalogwert ×0,7.
   Nur Werte, die jedes Kandidatenstück ebenfalls trägt: so kann die bessere
   Liste entstehen, ohne dass ein fehlender Wert als Verlust zählt. */
const kopfWerte = statBlock('700471D7', 70, null, ['AGILITY', 'VITALITY', 'ARMOUR']);

const GEAR = `<?xml version="1.0" encoding="UTF-8"?>
<character name="Vergleich" level="123" date="1795366744469" version="1">
	<equipment>
		<equipmentSlot name="LEGS">
			<item key="1879397603" name="Überhose des Helden" durability="51" instanceId="01">
				<stats mode="AUTO"><resultStats>
					<stat name="AGILITY" value="46500"/>
					<stat name="VITALITY" value="25000"/>
					<stat name="ARMOUR" value="10000"/>
				</resultStats></stats>
			</item>
		</equipmentSlot>
		<equipmentSlot name="MAIN_MELEE">
			<item key="1879424218" name="Jäger-Schwert der Legenden" level="415" durability="76" instanceId="02" dps="253.6"/>
		</equipmentSlot>
		<equipmentSlot name="OTHER_MELEE">
			<item key="1879397674" name="Dolch des Helden" durability="68" instanceId="03"/>
		</equipmentSlot>
		<equipmentSlot name="HEAD">
			<item key="1879339479" name="Fellgefütterter Helm" durability="60" instanceId="04">
				<stats mode="AUTO"><resultStats>${kopfWerte}</resultStats></stats>
			</item>
		</equipmentSlot>
		<equipmentSlot name="BREAST">
			<item key="1879339465" name="Kette des Klammbewohners" durability="60" instanceId="05">
				<stats mode="AUTO"><resultStats>${statBlock('700471C9', 100, {name: 'LIGHT_OF_EARENDIL', value: 500000})}</resultStats></stats>
			</item>
		</equipmentSlot>
		<equipmentSlot name="HANDS">
			<item key="1879339484" name="Handschuhe der Altkönige" durability="60" instanceId="06">
				<stats mode="AUTO"><resultStats>${statBlock('700471DC', 10000)}</resultStats></stats>
			</item>
		</equipmentSlot>
	</equipment>
</character>`;

(async () => {
	const ordner = fs.mkdtempSync(path.join(os.tmpdir(), 'llb-vergleich-'));
	const toon = path.join(ordner, 'characters', 'toon-00002');
	fs.mkdirSync(toon, { recursive: true });
	fs.writeFileSync(path.join(toon, 'summary.xml'), SUMMARY);
	fs.writeFileSync(path.join(toon, 'questsStatus.xml'), QUESTS);
	fs.writeFileSync(path.join(toon, 'current.xml'), GEAR);

	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		const context = await browser.newContext({ viewport: { width: 1280, height: 1000 } });
		const page = await context.newPage();
		const fehler = [];
		page.on('pageerror', (e) => fehler.push(String(e)));
		/* Die Wertedatei darf erst kommen, wenn jemand Kandidaten anfragt. */
		const wertAnfragen = [];
		page.on('request', (anfrage) => {
			if (anfrage.url().includes('/gegenstand-werte.js')) { wertAnfragen.push(anfrage.url()); }
		});

		await page.goto(base + '/de/spielstand/', { waitUntil: 'load' });
		await page.setInputFiles('#ordner', ordner);
		await page.waitForTimeout(3500);
		await page.goto(base + '/de/ratgeber/', { waitUntil: 'load' });
		await page.waitForTimeout(1500);

		const bereit = () => page.waitForFunction(
			() => !/laden|Loading|Chargement/.test(
				document.getElementById('rat-kandidaten-hinweis').textContent),
			{ timeout: 90000 });

		const zeilen = (wahl) => page.evaluate((sel) => Array
			.from(document.querySelectorAll(sel + ' li.mql-row'))
			.map((li) => ({
				text: li.textContent.trim(),
				besser: li.querySelectorAll('.mql-delta-besser').length,
				schlechter: li.querySelectorAll('.mql-delta-schlechter').length,
				meta: (li.querySelector('.mql-row-meta') || {}).textContent || ''
			})), wahl);

		const oeffne = async (platz) => {
			await page.locator(`.rat-platz[data-platz="${platz}"]`).click();
			await page.waitForTimeout(300);
			await page.click('#rat-kandidaten-knopf');
			await bereit();
			return page.evaluate(() => ({
				stufe: document.getElementById('rat-detail-werte').textContent.trim().split('\n')[0],
				titel: document.getElementById('rat-kandidaten-titel').textContent,
				hinweis: document.getElementById('rat-kandidaten-hinweis').textContent,
				zeilen: Array.from(document.querySelectorAll('#rat-kandidaten-liste li'))
					.map((li) => li.textContent.trim())
			}));
		};

		assert.equal(wertAnfragen.length, 0, 'Werte werden schon ohne Klick geladen');

		/* The export has no item level for this piece; the client reference does. */
		const beine = await oeffne('LEGS');
		assert.match(beine.stufe, /402/, 'Bezugsstufe fehlt: ' + beine.stufe);
		assert.match(beine.stufe, /Referenz/, 'Herkunft der Stufe wird nicht genannt');
		assert.ok(beine.zeilen.length > 0, 'keine Vorschläge für die Beine');

		/* Die Zeilen sind die Entitätsdarstellung: Kopfzeile einmal, Symbolkachel,
		   Name, Meta, Stufenspalte – und kein Eignungs-Chip, weil er die
		   Mindeststufe misst und hier die Gegenstandsstufe zählt. */
		const form = await page.evaluate(() => ({
			kopf: document.querySelectorAll('#rat-kandidaten-liste .mql-row-heading').length,
			zeilen: document.querySelectorAll('#rat-kandidaten-liste .mql-row').length,
			symbole: Array.from(document.querySelectorAll('#rat-kandidaten-liste .mql-row'))
				.filter((li) => li.querySelector('.mql-row-icon')).length,
			namen: document.querySelectorAll('#rat-kandidaten-liste .mql-row-name').length,
			meta: document.querySelectorAll('#rat-kandidaten-liste .mql-row-meta').length,
			chips: document.querySelectorAll('#rat-kandidaten-liste .eignung-chip').length,
			anzahl: document.getElementById('rat-kandidaten-anzahl').textContent.trim(),
			werte: Array.from(document.querySelectorAll('#rat-kandidaten-liste .mql-row-value b'))
				.map((b) => Number(b.textContent.replace(/[^\d]/g, '')))
		}));
		assert.equal(form.kopf, 1, 'Kopfzeile nicht genau einmal');
		assert.ok(form.zeilen > 0 && form.zeilen <= 8, 'unerwartete Zeilenzahl: ' + form.zeilen);
		assert.equal(form.namen, form.zeilen, 'Namensspalte fehlt');
		assert.equal(form.meta, form.zeilen, 'Meta-Zeile fehlt');
		assert.equal(form.symbole, form.zeilen, 'Symbolkachel fehlt');
		assert.equal(form.chips, 0, 'Eignungs-Chip widerspricht der Stufe');
		assert.match(form.anzahl, /^\d+ von \d+ /, 'Zähler fehlt: ' + form.anzahl);

		const stufen = form.werte;
		stufen.forEach((stufe) => assert.ok(stufe > 402,
			'Vorschlag ohne höhere Stufe: ' + stufe));
		// Der Client-Katalog führt für das Stück 474; wirksam sind bei Stufe 123
		// höchstens 411. Eine 474 wäre die alte, falsche Behauptung.
		stufen.forEach((stufe) => assert.ok(stufe < 474,
			'Katalog-Obergrenze statt wirksamer Stufe: ' + stufe));
		const namen = beine.zeilen.map((zeile) => zeile.split('·')[0].trim());
		assert.equal(new Set(namen).size, namen.length, 'doppelte Vorschläge: ' + namen.join(', '));
		const jagerTausch = await zeilen('#rat-tausch-liste');
		assert.ok(jagerTausch.some((zeile) => /Dolindîr-Überhose der Wache/.test(zeile.text)),
			'Jäger-Fall fehlt im klar getrennten Tausch: Dolindîr-Überhose der Wache; gefunden: ' +
			jagerTausch.map((zeile) => zeile.text).join(' | '));
		assert.ok(!(await zeilen('#rat-kandidaten-liste'))
			.some((zeile) => /Dolindîr-Überhose der Wache/.test(zeile.text)),
		'Jäger verliert Beweglichkeit und wird trotzdem als Upgrade gezeigt');

		/* Legendary: reforge, not a list of unrelated items. */
		const haupt = await oeffne('MAIN_MELEE');
		assert.match(haupt.titel, /Umschmieden/, 'kein Umschmieden-Hinweis');
		assert.match(haupt.hinweis, /126/, 'nächste Umschmiedestufe fehlt: ' + haupt.hinweis);
		assert.match(haupt.hinweis, /449/, 'nächste Gegenstandsstufe fehlt');
		assert.equal(haupt.zeilen.length, 0, 'legendäre Waffe bekommt eine Ersatzliste');

		/* Höhere Katalogware wird nicht verschwiegen: sie steht als eigener
		 * Block darunter, mit dem Grund (Mindeststufe über dem Charakter). */
		assert.equal(await page.locator('#rat-kandidaten-gesperrt').evaluate((n) => n.hidden), false,
			'gesperrte Stücke fehlen bei der legendären Waffe');
		const gesperrt = await page.locator('#rat-gesperrt-liste li.mql-row').evaluateAll((ns) => ns.map((n) => ({
			text: n.textContent.trim(),
			stufe: Number((n.textContent.match(/Gegenstandsstufe:\s*([\d.]+)/) || [])[1]?.replace(/\./g, '') || 0),
			min: Number((n.textContent.match(/Mindeststufe\s*([\d.]+)/) || [])[1]?.replace(/\./g, '') || 0)
		})));
		assert.ok(gesperrt.length > 0, 'gesperrte Liste ist leer');
		gesperrt.forEach((zeile) => {
			assert.ok(zeile.min > 123, 'gesperrtes Stück ohne Mindeststufe über dem Charakter: ' + zeile.text);
			assert.ok(zeile.stufe > 415, 'gesperrtes Stück nicht besser als der Bogen: ' + zeile.text);
		});

		/* A dagger in the client is EITHER_HAND: the off hand must offer items. */
		const neben = await oeffne('OTHER_MELEE');
		assert.ok(neben.zeilen.length > 0, 'Nebenhand bleibt leer');

		/* Werte statt nur Stufe. Der getragene Helm liegt mit dem Katalog in
		   derselben Größenordnung: der Vergleich läuft, und die bessere Liste
		   darf keinen Verlust enthalten. */
		assert.ok(wertAnfragen.length > 0, 'Werte wurden nie geladen');
		const kopf = await oeffne('HEAD');
		assert.equal(await page.locator('#rat-direktvergleich').isVisible(), true,
			'direkter Vergleich fehlt neben der Vorschlagsliste');
		assert.ok(await page.locator('#rat-vergleich-auswahl option').count() > 0,
			'Alternative kann nicht ausgewählt werden');
		assert.ok(await page.locator('#rat-vergleich-werte .rat-vergleich-zeile').count() > 1,
			'Werte stehen nicht zeilenweise im Direktvergleich');
		const ersteAlternative = await page.locator('#rat-vergleich-rechts').textContent();
		await page.selectOption('#rat-vergleich-auswahl', { index: 1 });
		assert.notEqual(await page.locator('#rat-vergleich-rechts').textContent(), ersteAlternative,
			'Dropdown-Auswahl aktualisiert den Vergleich nicht');
		assert.match(kopf.hinweis, /Verglichen/, 'Hinweis nennt den Wertevergleich nicht');
		assert.ok(!/nur ein erster Vergleich/.test(kopf.hinweis),
			'alter Vorbehalt steht noch im Hinweis: ' + kopf.hinweis);
		assert.ok(!/nicht mit dem Katalog/.test(kopf.hinweis),
			'Vergleich wird verweigert, obwohl die Quellen übereinstimmen: ' + kopf.hinweis);
		const kopfBesser = (await zeilen('#rat-kandidaten-liste'))
			.filter((zeile) => !/kein Wertvergleich/.test(zeile.meta));
		kopfBesser.forEach((zeile) => {
			assert.equal(zeile.schlechter, 0, 'Verlust in der besseren Liste: ' + zeile.text);
			assert.ok(zeile.besser > 0, 'Zeile ohne Wertgewinn: ' + zeile.text);
		});

		/* Eigene Client-Statkurven werden auf der wirksamen Stufe ausgewertet;
		   skalierte Stücke müssen daher ebenfalls echte Wert-Deltas zeigen. */
		const kurvig = (await zeilen('#rat-kandidaten-liste'))
			.filter((zeile) => /skaliert auf Stufe/.test(zeile.meta));
		assert.ok(kurvig.length > 0, 'kein Stück mit eigener Stufenkurve in der Liste');
		kurvig.forEach((zeile) => {
			assert.doesNotMatch(zeile.meta, /kein Wertvergleich/, 'Kurvenwerte fehlen: ' + zeile.meta);
			assert.ok(zeile.besser + zeile.schlechter > 0,
				'keine Werte-Deltas trotz Client-Kurve: ' + zeile.text);
		});

		/* Ein Wert, den kein Kandidat trägt: jede Zeile gehört in den Tausch. */
		await oeffne('BREAST');
		const brustTausch = await zeilen('#rat-tausch-liste');
		assert.ok(brustTausch.length > 0, 'Tausch-Liste bleibt leer');
		brustTausch.forEach((zeile) => assert.ok(zeile.besser > 0 && zeile.schlechter > 0,
			'Tausch-Zeile ohne Gewinn und Verlust: ' + zeile.text));
		const brustBesser = (await zeilen('#rat-kandidaten-liste'))
			.filter((zeile) => !/kein Wertvergleich/.test(zeile.meta));
		brustBesser.forEach((zeile) => assert.equal(zeile.schlechter, 0,
			'Verlust in der besseren Liste: ' + zeile.text));

		/* Import und Katalog in verschiedenen Einheiten (Faktor 100): der
		   Ratgeber darf nicht vergleichen und keine Zahlen erfinden. */
		const hand = await oeffne('HANDS');
		assert.match(hand.hinweis, /nicht mit dem Katalog/, 'Hinweis fehlt: ' + hand.hinweis);
		assert.equal((await zeilen('#rat-kandidaten-liste'))
			.filter((zeile) => zeile.besser + zeile.schlechter > 0).length, 0,
			'Werte werden trotz verschiedener Einheiten verglichen');
		assert.equal(await page.locator('#rat-kandidaten-tausch').evaluate((n) => n.hidden), true,
			'Tausch-Block bei verweigertem Vergleich sichtbar');

		/* Mobile stays inside the screen. */
		await page.setViewportSize({ width: 390, height: 844 });
		assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1),
			false, 'Vergleich läuft mobil seitlich über');

		assert.deepEqual(fehler, [], 'JavaScript-Fehler: ' + fehler.join(' | '));
		console.log('Ratgeber-Vergleich: Bezugsstufe, Vergleichsart, Skalierung und Umschmieden ok');
	} finally {
		await browser.close();
		fs.rmSync(ordner, { recursive: true, force: true });
	}
})().catch((error) => { console.error(error); process.exitCode = 1; });
