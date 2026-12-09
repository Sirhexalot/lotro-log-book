#!/usr/bin/env node
'use strict';

/*
 * Spacing between the blocks of an entity detail page.
 *
 *   python3 tools/lokalserver.py &
 *   NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_abstaende.js
 *
 * The rule (09.12.2026): a block gives the gap below itself and the next one
 * adds none. Sixteen pixels separate two blocks, eight keep a head part (title,
 * chips, meta line, filter link) with the title, and a tab bar touches its own
 * panel. The check measures the rendered distance between the last visible
 * content of a block and the next block — not the declared margin — so a
 * container that carries its children's gap is judged by what a reader sees.
 */

const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require('playwright');

const base = (process.argv[2] || process.env.LLB_URL || 'http://127.0.0.1:8817').replace(/\/$/, '');
const matrix = require('./entitaeten_matrix.json');

const cases = [
	...matrix.entities.filter(entry => entry.detail).map(entry => [entry.kind, entry.detail]),
	['item-values', '/de/gegenstand/7004A638/'],
	['item-tabs', '/de/gegenstand/70003979/'],
	['item-single-place', '/de/gegenstand/70000D75/'],
	['vendor-tabs', '/de/haendler/7000AE07/'],
	['quest-en', '/en/quest/70000003/'],
	['item-fr', '/fr/objet/70001B7E/'],
];

/* Inside the article: every visible block and the gap between two boxes. A
 * heading is not a block of its own; it belongs to the surface. */
function messung() {
	const artikel = document.querySelector('article.entity-detail-layout');
	if (!artikel) { return null; }
	const sichtbar = (el) => {
		const stil = getComputedStyle(el);
		const box = el.getBoundingClientRect();
		return stil.display !== 'none' && stil.visibility !== 'hidden' && box.height > 0;
	};
	const bloecke = Array.from(artikel.children)
		.filter(el => el.tagName !== 'SCRIPT' && sichtbar(el));
	return bloecke.slice(1).map((block, index) => {
		const vorher = bloecke[index];
		const links = Math.min(vorher.getBoundingClientRect().right, block.getBoundingClientRect().right)
			<= Math.max(vorher.getBoundingClientRect().left, block.getBoundingClientRect().left);
		const klasse = (el) => el.classList[0] || el.tagName.toLowerCase();
		return {
			von: klasse(vorher),
			nach: klasse(block),
			seitlich: links,
			abstand: Math.round(block.getBoundingClientRect().top - vorher.getBoundingClientRect().bottom),
			vonReiter: vorher.classList.contains('llb-reiter'),
		};
	});
}

(async () => {
	const browser = await chromium.launch();
	const fehler = [];
	try {
		for (const breite of [1280, 390]) {
			const context = await browser.newContext({ viewport: { width: breite, height: 900 } });
			const page = await context.newPage();
			try {
				for (const [kind, route] of cases) {
					const antwort = await page.goto(base + route, { waitUntil: 'domcontentloaded', timeout: 30000 });
					assert.equal(antwort.status(), 200, route);
					await page.locator('article.entity-detail-layout').waitFor({ timeout: 10000 });
					const paare = await page.evaluate(messung);
					assert.ok(paare, `${kind}: article.entity-detail-layout fehlt`);
					for (const paar of paare) {
						if (paar.seitlich) { continue; }
						const erwartet = paar.vonReiter ? paar.abstand <= 0 && paar.abstand >= -1
							: paar.abstand === 16 || paar.abstand === 8;
						if (!erwartet) {
							fehler.push(`${breite}px ${kind}: ${paar.von} → ${paar.nach} = ${paar.abstand}px`);
						}
					}
				}
			} finally {
				await context.close();
			}
		}
	} finally {
		await browser.close();
	}
	assert.deepEqual(fehler, [], 'Abstände außerhalb der Regel (8 px Kopf, 16 px Block, 0 px Reiter):\n'
		+ fehler.join('\n'));
	console.log(`Abstände: ${cases.length} Detailseiten bei 1280 und 390 px, einheitlich (8/16/0)`);
})().catch(error => {
	console.error(error);
	process.exitCode = 1;
});
