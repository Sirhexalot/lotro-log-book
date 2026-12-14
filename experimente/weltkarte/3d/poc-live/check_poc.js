#!/usr/bin/env node
/* Browser measurement and comparison images for the live-ground PoC.
 *
 *   NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/poc-live/check_poc.js
 *
 * Requires the server on 127.0.0.1:8850. Writes images and messung.json under
 * ~/.cache/llb-weltkarte-poc-live/ (never into the repository).
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const os = require('os');

const BASIS = process.env.LLB_POC_URL || 'http://127.0.0.1:8850/';
const AUS = path.join(os.homedir(), '.cache', 'llb-weltkarte-poc-live');
const BILDER = path.join(AUS, 'bilder');

async function schuss(page, name) {
  const datei = path.join(BILDER, name + '.png');
  await page.screenshot({ path: datei });
  return datei;
}

(async () => {
  fs.mkdirSync(BILDER, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=metal'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const fehler = [];
  page.on('pageerror', e => fehler.push(e.message));
  page.on('console', m => { if (m.type() === 'error') fehler.push(m.text()); });

  const navigation = Date.now();
  await page.goto(BASIS, { waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() => window.__poc && window.__poc.bereit(), null, { timeout: 180000 });
  const ersteBereit = Date.now() - navigation;
  const zustand = await page.evaluate(() => window.__poc.zustand());
  await page.waitForTimeout(800);
  const ressourcen = await page.evaluate(() => window.__poc.ressourcen());

  const gruppen = {};
  for (const e of ressourcen) {
    const endung = path.extname(e.name).replace('.', '') || 'json';
    const g = gruppen[endung] || (gruppen[endung] = { dateien: 0, bytes: 0, transfer: 0 });
    g.dateien += 1; g.bytes += e.decoded || e.encoded || 0; g.transfer += e.transfer || 0;
  }
  const messung = {
    datum: new Date().toISOString(),
    browser: await page.evaluate(() => navigator.userAgent),
    renderer: await page.evaluate(() => {
      const gl = document.createElement('canvas').getContext('webgl2');
      const d = gl && gl.getExtension('WEBGL_debug_renderer_info');
      return d ? gl.getParameter(d.UNMASKED_RENDERER_WEBGL) : 'unbekannt';
    }),
    s3tc: zustand.s3tc,
    ersteBereitMs: ersteBereit,
    erstesBildMs: zustand.firstFrameMs,
    ladeBytes: zustand.ladeBytes,
    anfragen: zustand.requests,
    gpuBytes: zustand.gpuBytes,
    gpuLiveBytes: zustand.gpuLiveBytes,
    gruppen,
    ressourcen,
    abstaende: {},
    vergleich: null,
    pflaster: null,
    fehler,
  };

  // Comparison camera: aerial view, same camera in all three panels.
  await page.evaluate(() => { window.__poc.ansicht('vergleich'); window.__poc.kamera({ pitch: 1.42, yaw: 0.35 }); });
  for (const d of [1.5, 3, 8]) {
    await page.evaluate(x => window.__poc.abstand(x), d);
    await page.waitForTimeout(700);
    const fps = await page.evaluate(() => window.__poc.fps(3000));
    const z = await page.evaluate(() => window.__poc.zustand());
    await page.evaluate(x => window.__poc.abstand(x), d);
    await page.waitForTimeout(300);
    messung.abstaende[d] = { fps, zustand: z, bild: await schuss(page, `vergleich-${String(d).replace('.', '-')}`) };
  }

  // Same camera, sunlight off: only the texture resolution differs then.
  await page.evaluate(() => { window.__poc.ansicht('vergleich'); window.__poc.abstand(1.5); window.__poc.debug({ light: false, shadow: false }); });
  await page.waitForTimeout(700);
  messung.vergleichNeutral = await schuss(page, 'vergleich-neutral-1-5');
  await page.evaluate(() => window.__poc.debug({ light: true, shadow: true }));

  // Live single view at the same three distances, default oblique camera.
  await page.evaluate(() => { window.__poc.ansicht('live'); window.__poc.kamera({ pitch: 0.9, yaw: 0.35 }); });
  for (const d of [1.5, 3, 8]) {
    await page.evaluate(x => window.__poc.abstand(x), d);
    await page.waitForTimeout(500);
    messung.abstaende[d].live = await schuss(page, `live-${String(d).replace('.', '-')}`);
    messung.abstaende[d].liveZustand = await page.evaluate(() => window.__poc.zustand());
  }

  // Close-up paving: the place where the bake can only smooth.
  await page.evaluate(() => { window.__poc.ansicht('live'); window.__poc.pflaster(); });
  await page.waitForTimeout(700);
  await page.evaluate(() => window.__poc.kamera({ pitch: 0.72, yaw: 0.35 }));
  await page.waitForTimeout(400);
  messung.pflaster = { live: await schuss(page, 'pflaster-live') };
  await page.evaluate(() => { window.__poc.ansicht('vergleich'); });
  await page.waitForTimeout(500);
  messung.pflaster.vergleich = await schuss(page, 'pflaster-vergleich');
  await page.evaluate(() => { window.__poc.ansicht('live'); window.__poc.debug({ light: false, shadow: false }); });
  await page.waitForTimeout(400);
  messung.pflaster.neutral = await schuss(page, 'pflaster-ohne-sonne');

  // Measurement with the sun off (pure texture work) and on, live view.
  await page.evaluate(() => { window.__poc.ansicht('live'); window.__poc.abstand(1.5); window.__poc.kamera({ pitch: 1.42, yaw: 0.35 }); });
  await page.evaluate(() => window.__poc.debug({ light: false, shadow: false }));
  await page.waitForTimeout(300);
  messung.ohneSonne = await page.evaluate(() => window.__poc.fps(3000));
  await page.evaluate(() => window.__poc.debug({ light: true, shadow: true }));
  await page.waitForTimeout(300);
  messung.mitSonne = await page.evaluate(() => window.__poc.fps(3000));

  // Point of the closest view for the record.
  messung.kamera = await page.evaluate(() => window.__poc.ziel());
  fs.writeFileSync(path.join(AUS, 'messung.json'), JSON.stringify(messung, null, 1));
  console.log(JSON.stringify({
    s3tc: messung.s3tc, erstesBildMs: messung.erstesBildMs,
    ladeBytes: messung.ladeBytes, anfragen: messung.anfragen,
    gpuBytes: messung.gpuBytes, gpuLiveBytes: messung.gpuLiveBytes,
    gruppen: messung.gruppen,
    abstaende: Object.fromEntries(Object.entries(messung.abstaende).map(([d, v]) => [d, v.fps])),
    ohneSonne: messung.ohneSonne, mitSonne: messung.mitSonne, fehler,
  }, null, 1));
  await browser.close();
})().catch(fehler => { console.error(fehler); process.exit(1); });
