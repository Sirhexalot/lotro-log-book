#!/usr/bin/env node
/* Night renders at the Bree west gate for the client terrain shader.
 *
 *   NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/poc-live/check_nacht.js
 *
 * Requires serve_poc.py with the gate package:
 *   python3 experimente/weltkarte/3d/poc-live/serve_poc.py \
 *     --paket "$HOME/.cache/llb-weltkarte-poc-live/nacht/paket"
 * Writes ~/.cache/llb-weltkarte-poc-live/nacht/nacht-<key>.png and messung.json.
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const os = require('os');

const BASIS = process.env.LLB_POC_URL || 'http://127.0.0.1:8850/';
const AUS = path.join(os.homedir(), '.cache', 'llb-weltkarte-poc-live', 'nacht');
const KEYS = ['0.79', '0.8', '0.835', '0.86'];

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
  const messung = { datum: new Date().toISOString(), keys: {}, fehler };

  for (const key of KEYS) {
    await page.goto(`${BASIS}?nacht=${key}`, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.__poc && window.__poc.bereit(), null, { timeout: 180000 });
    await page.waitForTimeout(900);
    // Only the render stage, the same crop for every key.
    await page.evaluate(() => {
      for (const sel of ['.kopf', '.fuss', '#werte', '#hinweis', '.bilanz', '#lade', '#marken']) {
        const el = document.querySelector(sel);
        if (el) el.style.display = 'none';
      }
    });
    const zustand = await page.evaluate(() => window.__poc.zustand());
    const werte = await page.evaluate(() => window.__poc.werte());
    const cam = await page.evaluate(() => window.__poc.ziel());
    const datei = path.join(AUS, `nacht-${key.replace('.', '_')}.png`);
    await page.screenshot({ path: datei });
    messung.keys[key] = { datei, zustand, werte, cam };
  }

  // Night profile with the lantern lights switched off, to isolate their share.
  await page.goto(`${BASIS}?nacht=0.835&ohne-lichter`, { waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() => window.__poc && window.__poc.bereit(), null, { timeout: 180000 });
  await page.evaluate(() => {
    for (const sel of ['.kopf', '.fuss', '#werte', '#hinweis', '.bilanz', '#lade', '#marken']) {
      const el = document.querySelector(sel);
      if (el) el.style.display = 'none';
    }
  });
  await page.waitForTimeout(900);
  await page.screenshot({ path: path.join(AUS, 'nacht-0_835-ohne-laternen.png') });

  messung.renderer = await page.evaluate(() => {
    const gl = document.createElement('canvas').getContext('webgl2');
    const d = gl && gl.getExtension('WEBGL_debug_renderer_info');
    return d ? gl.getParameter(d.UNMASKED_RENDERER_WEBGL) : 'unbekannt';
  });
  fs.writeFileSync(path.join(AUS, 'messung.json'), JSON.stringify(messung, null, 1));
  await browser.close();
  console.log(JSON.stringify({ keys: Object.fromEntries(Object.entries(messung.keys)
    .map(([k, v]) => [k, { cam: v.cam, nacht: v.werte.nacht, fehler: v.zustand && v.zustand.draws }])),
  fehler }, null, 1));
})();
