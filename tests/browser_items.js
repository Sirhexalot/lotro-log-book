/* NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_items.js */
'use strict';

const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const base = (process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');
const languages = [
	['de', 'gegenstand', 'gegenstandssuche', 'aufgabenfinder', 'belohnungen', 'Alle Gegenstände', 'bogen'],
	['en', 'item', 'item-search', 'quest-finder', 'rewards', 'All items', 'bow'],
	['fr', 'objet', 'recherche-objets', 'recherche-quetes', 'recompenses', 'Tous les objets', 'arc'],
];

async function canonical(page, path) {
	const href = await page.locator('link[rel="canonical"]').getAttribute('href');
	assert.equal(new URL(href).pathname + new URL(href).search, path);
}

async function ready(page) {
	await page.waitForFunction(() => window.MQL_ITEM_FILTER && document.querySelector('.filter-ui')
		&& !document.querySelector('[data-filter-results]').hasAttribute('aria-busy'));
}

(async () => {
	const browser = await chromium.launch();
	try {
		for (const [lang, legacy, advanced, finder, rewards, browseLabel, query] of languages) {
			const search = `/${lang}/${advanced}/`;
			for (const javaScriptEnabled of [false, true]) {
				const context = await browser.newContext({javaScriptEnabled, viewport: {width: 1280, height: 900}});
				await context.route(/googletagmanager|google-analytics|goatcounter|gc\.zgo\.at/, (route) => route.abort());
				const page = await context.newPage();
				const errors = [];
				page.on('pageerror', (error) => errors.push(error.message));
				const raw = await context.request.get(base + search);
				const fallback = (await raw.text()).match(/<noscript><section class="item-browse"[\s\S]+?<\/noscript>/)?.[0];
				assert.ok(fallback, `${lang}: item fallback missing from the response`);
				assert.equal([...fallback.matchAll(/class="item-catalogue-name gs-name"/g)].length, 200);
				assert.ok(fallback.includes(`href="${search}?page=2"`));
				assert.equal((await page.goto(base + search)).status(), 200);
				if (javaScriptEnabled) await ready(page);
				assert.equal(await page.locator('main input[type="search"]:visible').count(), javaScriptEnabled ? 1 : 0);
				await canonical(page, search);
				if (javaScriptEnabled) {
					assert.equal(await page.locator('.item-browse, .item-browse-pages').count(), 0);
					assert.equal(await page.getByText(browseLabel, {exact: true}).count(), 0);
					assert.ok(await page.locator('main .filter-ui tbody tr').count() > 0);
				} else {
					assert.equal(await page.locator('noscript .item-browse tbody tr').count(), 200);
					await page.locator('.item-browse-pages a[rel="next"]').click();
					await canonical(page, search + '?page=2');
					assert.equal(await page.locator('.item-browse-pages [aria-current="page"]').innerText(), '2');
				}

				const old = `/${lang}/${legacy}/?page=385`;
				assert.equal((await page.goto(base + old)).status(), 200);
				assert.equal(page.url(), base + search + '?page=385');
				if (javaScriptEnabled) await ready(page);
				await canonical(page, search + '?page=385');
				assert.equal(await page.locator('main input[type="search"]:visible').count(), javaScriptEnabled ? 1 : 0);
				assert.equal(await page.locator('meta[name="robots"]').count(), 0);

				if (javaScriptEnabled) {
					assert.equal(await page.locator('.item-browse').count(), 0);
					assert.equal(await page.getByText(browseLabel, {exact: true}).count(), 0);
					await page.goto(base + search);
					await ready(page);
					await page.locator('main input[type="search"]').fill(query);
					await page.locator('main input[type="search"]').press('Enter');
					await page.waitForFunction((q) => new URLSearchParams(location.search).get('q') === q
						&& !document.querySelector('.item-browse') && document.querySelector('[data-filter-results] tbody tr'), query);
					assert.equal(new URL(page.url()).searchParams.has('page'), false);
					assert.equal(await page.locator('main input[type="search"]').count(), 1);
				} else {
					assert.equal(await page.locator('.item-browse tbody tr').count(), 200);
					assert.equal(await page.locator('.item-browse th').count(), 4);
					assert.equal(await page.locator('.item-browse-pages [aria-current="page"]').innerText(), '385');
					const detail = page.locator('.item-browse tbody a').first();
					assert.match(await detail.getAttribute('href'), new RegExp(`^/${lang}/${legacy}/[0-9A-F]{8}/$`));
					await detail.click();
					assert.equal(await page.locator('main h1').count(), 1);
				}

				await page.setViewportSize({width: 390, height: 844});
				await page.goto(base + search);
				if (javaScriptEnabled) await ready(page);
				assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
				if (javaScriptEnabled) {
					await page.locator('main .filter-open').click();
					const dialog = page.locator('main dialog');
					const damage = dialog.locator('details[data-key="schaden"]');
					if (!await damage.evaluate((group) => group.open)) await damage.locator('summary').click();
					await damage.locator(`input[data-filter-key='schaden:"FIRE"']`).check();
					await ready(page);
					await dialog.locator('footer button').click();
					await page.waitForFunction(() => !document.querySelector('main dialog').open);
					assert.equal(new URL(page.url()).searchParams.get('schaden'), 'FIRE');
					assert.equal(new URL(page.url()).searchParams.has('page'), false);
					assert.equal(await page.locator('.item-browse').count(), 0);
				} else {
					assert.equal(await page.locator('.item-browse tbody tr').count(), 200);
				}
				for (const segment of [finder, rewards]) {
					assert.equal((await page.goto(`${base}/${lang}/${segment}/`)).status(), 200);
					const guide = page.locator('.catalogue-guide');
					assert.equal(await guide.locator('h2').count(), 2);
					assert.match(await page.locator('main .gs-unter').innerText(), /\d{1,2}[., ]\d{3}/);
					assert.ok(await guide.locator('a').first().isVisible());
				}
				assert.deepEqual(errors, [], lang);
				await context.close();
			}
			console.log(`${lang}: one unchanged JS search, noscript-only paging incl. 385, detail links, mobile and guides`);
		}
	} finally {
		await browser.close();
	}
})().catch((error) => {
	console.error(error);
	process.exitCode = 1;
});
