#!/usr/bin/env node
/* Day and night renders of the Bree ground for the screenshot comparison.
 *
 *   NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/poc-live/check_szene.js
 *
 * Requires serve_poc.py with the four-block package:
 *   python3 serve_poc.py --port 8852 \
 *     --paket "$HOME/.cache/llb-weltkarte-poc-live/szene/paket"
 * Writes ~/.cache/llb-weltkarte-poc-live/szene/bild-<name>.png + messung.json.
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const os = require('os');

const BASIS = process.env.LLB_POC_URL || 'http://127.0.0.1:8852/';
const AUS = path.join(os.homedir(), '.cache', 'llb-weltkarte-poc-live', 'szene');

const laeufe = [
  { name: 'tag-nah', url: '?tag&nah' },
  { name: 'tag-auge', url: '?tag' },
  { name: 'nacht-nah', url: '?nacht=0.835&nah' },
  { name: 'nacht-auge', url: '?nacht=0.835' },
  { name: 'nacht-080-nah', url: '?nacht=0.8&nah' },
  { name: 'nacht-086-nah', url: '?nacht=0.86&nah' },
  { name: 'nacht-nah-ohne-laternen', url: '?nacht=0.835&nah&ohne-lichter' },
];

(async () => {
  fs.mkdirSync(AUS, { recursive: true });
  const browser = await chromium.launch({
    args: ['--use-gl=angle', '--use-angle=metal', '--disable-gpu-vsync',
      '--disable-frame-rate-limit'],
  });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const fehler = [];
  page.on('pageerror', e => fehler.push(e.message));
  page.on('console', m => { if (m.type() === 'error') fehler.push(m.text()); });
  const messung = { datum: new Date().toISOString(), laeufe: {}, fehler };

  for (const lauf of laeufe) {
    await page.goto(BASIS + lauf.url, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.__poc && window.__poc.bereit(), null, { timeout: 180000 });
    await page.waitForTimeout(1000);
    await page.evaluate(() => {
      for (const sel of ['.kopf', '.fuss', '#werte', '#hinweis', '.bilanz', '#lade', '#marken']) {
        const el = document.querySelector(sel);
        if (el) el.style.display = 'none';
      }
    });
    await page.waitForTimeout(300);
    const datei = path.join(AUS, `bild-${lauf.name}.png`);
    await page.screenshot({ path: datei });
    messung.laeufe[lauf.name] = {
      datei,
      cam: await page.evaluate(() => window.__poc.ziel()),
      werte: await page.evaluate(() => window.__poc.werte()),
      zustand: await page.evaluate(() => window.__poc.zustand()),
    };
  }

  messung.renderer = await page.evaluate(() => {
    const gl = document.createElement('canvas').getContext('webgl2');
    const d = gl && gl.getExtension('WEBGL_debug_renderer_info');
    return d ? gl.getParameter(d.UNMASKED_RENDERER_WEBGL) : 'unbekannt';
  });
  fs.writeFileSync(path.join(AUS, 'messung.json'), JSON.stringify(messung, null, 1));
  await browser.close();
  console.log(JSON.stringify({ renderer: messung.renderer, fehler,
    laeufe: Object.fromEntries(Object.entries(messung.laeufe)
      .map(([k, v]) => [k, { cam: v.cam, draws: v.zustand.draws }])) }, null, 1));
})();
