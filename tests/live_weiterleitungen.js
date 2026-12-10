#!/usr/bin/env node
'use strict';

/*
 * Live gate: the former quest-finder addresses lead to the shared finder.
 *
 * Three addresses moved on 10.12.2026. Each must answer 301 in one hop, keep a
 * query string, and land on a page that answers 200. Anything else - a chain,
 * a 302, a lost filter - is a failure.
 *
 * Usage:
 *   node tests/live_weiterleitungen.js
 *   LLB_BASE_URL=http://127.0.0.1:8817 node tests/live_weiterleitungen.js
 */

const base = (process.env.LLB_BASE_URL || 'https://llb.sirhexalot.de').replace(/\/$/, '');

const UMZUEGE = [
  ['/de/aufgabenfinder/', '/de/finden/'],
  ['/en/quest-finder/', '/en/find/'],
  ['/fr/recherche-quetes/', '/fr/trouver/'],
  // The form without the trailing slash must reach the new page in one hop.
  ['/de/aufgabenfinder', '/de/finden/'],
  ['/en/quest-finder', '/en/find/'],
  ['/fr/recherche-quetes', '/fr/trouver/'],
];

async function status(url) {
  const antwort = await fetch(url, { redirect: 'manual' });
  return { status: antwort.status, ort: antwort.headers.get('location') };
}

async function main() {
  const fehler = [];
  let geprueft = 0;
  for (const [alt, neu] of UMZUEGE) {
    const hin = await status(base + alt);
    geprueft += 1;
    if (hin.status !== 301) fehler.push(`${alt}: ${hin.status} statt 301`);
    const ziel = hin.ort && new URL(hin.ort, base);
    if (!ziel) { fehler.push(`${alt}: kein Location-Kopf`); continue; }
    if (ziel.pathname !== neu) fehler.push(`${alt}: leitet nach ${ziel.pathname} statt ${neu}`);
    const amZiel = await status(ziel.href);
    geprueft += 1;
    if (amZiel.status !== 200) fehler.push(`${neu}: ${amZiel.status} statt 200`);

    // Ein Filter im alten Link muss am neuen Ziel ankommen.
    const mitFilter = await status(base + alt + '?q=ring');
    geprueft += 1;
    const filterZiel = mitFilter.ort && new URL(mitFilter.ort, base);
    if (mitFilter.status !== 301) fehler.push(`${alt}?q=ring: ${mitFilter.status} statt 301`);
    if (!filterZiel || filterZiel.pathname !== neu || filterZiel.search !== '?q=ring') {
      fehler.push(`${alt}?q=ring: Query verloren (${mitFilter.ort})`);
    }
  }
  if (fehler.length) {
    console.error(fehler.join('\n'));
    process.exitCode = 1;
    return;
  }
  console.log(`Weiterleitungen: ${geprueft} Prüfungen, 0 Abweichungen`);
}

main().catch(fehler => {
  console.error(fehler);
  process.exitCode = 1;
});
