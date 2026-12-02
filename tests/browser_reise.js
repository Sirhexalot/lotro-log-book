/* A dead-end station can still be reached directly with the matching class port.
 *
 * Usage: node tests/browser_reise.js http://127.0.0.1:8817
 */
const { chromium } = require('playwright');
const assert = require('node:assert/strict');

const base = (process.argv[2] || 'http://127.0.0.1:8817').replace(/\/$/, '');
const ANNÂK = '1879409830';

(async () => {
	const browser = await chromium.launch({ channel: 'chrome' });
	try {
		const context = await browser.newContext({ viewport: { width: 1400, height: 950 } });
		await context.route('**/*', route =>
			route.request().url().startsWith(base + '/') ? route.continue() : route.abort());
		const page = await context.newPage();
		const errors = [];
		page.on('pageerror', error => errors.push(error.message));

		const response = await page.goto(`${base}/de/reise/?nach=Ann%C3%A2k-khurfu`);
		assert.equal(response.status(), 200);
		// This stable network of its own does not connect to the main net.
		await page.locator('#reise-von').fill('Echad-in-Edhil');
		await page.locator('#reise-von-liste button').first().click();
		await page.getByRole('button', { name: 'Weg zeigen', exact: true }).click();
		assert.match(await page.locator('#reise-ergebnis').innerText(), /keinen Weg über Stallmeister/);

		await page.locator('#reise-skills > summary').click();
		await page.locator('#reise-klasse').selectOption('guide');
		await page.getByRole('button', { name: 'Weg zeigen', exact: true }).click();
		assert.match(await page.locator('#reise-ergebnis').innerText(),
			/Direkt mit deiner Reisefertigkeit: Führer nach Annâk-khurfu/);

		// Coordinates of South Bree must start at the town stable, not at the
		// neighbourhood counter that is registered at the same spot.
		await page.goto(`${base}/de/reise/?von=31.9S%2050.4W&nach=Magh%20Ashtu`);
		const coordinate = await page.locator('#reise-ergebnis').innerText();
		assert.match(coordinate, /Südbree\s*→\s*Magh Ashtu/);
		assert.doesNotMatch(coordinate, /Ansässiger Stallmeister/);

		// The settlement network counter sells nothing on its own: the way to a
		// destination it does not sell goes over counters that do (Osgiliath).
		await page.goto(`${base}/de/reise/?von=S%C3%BCdbree&nach=64.6S%2C2.0W`);
		const estolad = await page.locator('#reise-ergebnis').innerText();
		assert.doesNotMatch(estolad, /Ansässiger Stallmeister/,
			'Netzknoten als Umstieg: ' + estolad.replace(/\n/g, ' | '));
		assert.match(estolad, /Südbree\s*→\s*Osgiliath/);
		assert.match(estolad, /Osgiliath\s*→\s*Estolad Lân/);

		// Degree signs are the notation players copy from other tools.
		await page.goto(`${base}/de/reise/?von=S%C3%BCdbree&nach=47.7%C2%B0S%2C%208.2%C2%B0E`);
		assert.match(await page.locator('#reise-ergebnis').innerText(),
			/Ziel-Stallmeister: Ruinen von Díngarth/);

		// A named place resolves to its position; the nearest stable follows.
		await page.goto(`${base}/de/reise/`);
		await page.locator('#reise-von').fill('Südbree');
		await page.locator('#reise-von-liste button').first().click();
		await page.locator('#reise-nach').fill('Tänzelnden');
		const platz = page.locator('#reise-nach-liste button').first();
		await platz.waitFor();
		assert.match(await platz.innerText(), /Landmarke/);
		await platz.click();
		await page.getByRole('button', { name: 'Weg zeigen', exact: true }).click();
		assert.match(await page.locator('#reise-ergebnis').innerText(),
			/Ziel-Stallmeister: Westbree/);

		// A place with two counters names the one that sells the leg.
		await page.goto(`${base}/de/reise/?nach=Kh%C3%BBtra`);
		await page.locator('#reise-von').fill('Jax Phanâl');
		await page.locator('#reise-von-liste button').first().click();
		await page.getByRole('button', { name: 'Weg zeigen', exact: true }).click();
		assert.match(await page.locator('#reise-ergebnis').innerText(),
			/verkauft von Stallmeisterin/);

		assert.deepEqual(errors, [], 'browser errors: ' + errors.join('; '));
		console.log('travel dead-end class-port test passed');
	} finally {
		await browser.close();
	}
})().catch(error => {
	console.error(error);
	process.exitCode = 1;
});
