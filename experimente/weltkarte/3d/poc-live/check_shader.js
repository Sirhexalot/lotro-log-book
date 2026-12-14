#!/usr/bin/env node
/* Comparison images and measurements for the ported client terrain shader.
 *
 *   NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/poc-live/check_shader.js
 *
 * Requires the PoC server on 127.0.0.1:8850. Writes into
 * ~/.cache/llb-weltkarte-poc-live/szene/ (never into the repository):
 *   vergleich-1-5.png, vergleich-3.png, vergleich-8.png, pflaster-vergleich.png
 *   alt-*.png, client-*.png
 *   messung.json (load time, GPU bytes, fps per shader, GPU timer if present)
 */
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const os = require('os');

const BASIS = process.env.LLB_POC_URL || 'http://127.0.0.1:8850/';
const AUS = path.join(os.homedir(), '.cache', 'llb-weltkarte-poc-live', 'szene');

async function schuss(page, name) {
  const datei = path.join(AUS, name + '.png');
  await page.screenshot({ path: datei });
  return datei;
}

(async () => {
  fs.mkdirSync(AUS, { recursive: true });
  // Frame limiter off, so fps shows the cost instead of the vsync cap.
  const browser = await chromium.launch({
    args: ['--use-gl=angle', '--use-angle=metal',
      '--disable-gpu-vsync', '--disable-frame-rate-limit'],
  });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const fehler = [];
  page.on('pageerror', e => fehler.push(e.message));
  page.on('console', m => { if (m.type() === 'error') fehler.push(m.text()); });

  const start = Date.now();
  await page.goto(BASIS, { waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() => window.__poc && window.__poc.bereit(), null, { timeout: 180000 });
  const ersteBereit = Date.now() - start;
  const zustand = await page.evaluate(() => window.__poc.zustand());
  const werte = await page.evaluate(() => window.__poc.werte());
  await page.waitForTimeout(600);

  const gpuZeit = await page.evaluate(() => {
    const gl = document.createElement('canvas').getContext('webgl2');
    return !!(gl && gl.getExtension('EXT_disjoint_timer_query_webgl2'));
  });

  const messung = {
    datum: new Date().toISOString(),
    browser: await page.evaluate(() => navigator.userAgent),
    renderer: await page.evaluate(() => {
      const gl = document.createElement('canvas').getContext('webgl2');
      const d = gl && gl.getExtension('WEBGL_debug_renderer_info');
      return d ? gl.getParameter(d.UNMASKED_RENDERER_WEBGL) : 'unbekannt';
    }),
    shader: werte.shader,
    szenenwerte: werte,
    gpuTimer: gpuZeit,
    ersteBereitMs: ersteBereit,
    erstesBildMs: zustand.firstFrameMs,
    ladeBytes: zustand.ladeBytes,
    anfragen: zustand.requests,
    gpuBytes: zustand.gpuBytes,
    s3tc: zustand.s3tc,
    fps: {},
    bilder: {},
    fehler,
  };

  // ---- Bree scene | old live | bake, same camera --------------------------
  await page.evaluate(() => { window.__poc.ansicht('vergleich'); window.__poc.kamera({ pitch: 1.42, yaw: 0.35 }); });
  for (const d of [1.5, 3, 8]) {
    await page.evaluate(x => window.__poc.abstand(x), d);
    await page.waitForTimeout(700);
    messung.bilder[d] = await schuss(page, `vergleich-${String(d).replace('.', '-')}`);
  }

  // Distance 8 oblique: camera is lower, so near and distant slopes are
  // visible through the fog. Keep the exact pose for the off comparison.
  await page.evaluate(() => window.__poc.kamera({ pitch: 0.42, yaw: 0.35 }));
  await page.waitForTimeout(500);
  messung.bilder.nebel8 = await schuss(page, 'nebel-8-flach');
  await page.evaluate(() => window.__poc.parameter({ nebelAus: true }));
  await page.waitForTimeout(500);
  messung.bilder.nebelAus8 = await schuss(page, 'nebel-8-flach-aus');
  await page.evaluate(() => window.__poc.parameter({ nebelAus: false }));

  // ---- close paving, comparison and each side alone ------------------------
  await page.evaluate(() => {
    window.__poc.abstand('pflaster');
    window.__poc.kamera({ pitch: 0.72, yaw: 0.35, dist: 0.17 });
  });
  await page.waitForTimeout(700);
  messung.bilder.pflaster = await schuss(page, 'pflaster-vergleich');
  await page.evaluate(() => window.__poc.ansicht('alt'));
  await page.waitForTimeout(500);
  messung.bilder.pflasterAlt = await schuss(page, 'pflaster-alt');
  await page.evaluate(() => window.__poc.ansicht('live'));
  await page.waitForTimeout(500);
  messung.bilder.pflasterClient = await schuss(page, 'pflaster-client');
  await page.evaluate(() => window.__poc.parameter({ postAktiv: true }));
  await page.waitForTimeout(500);
  messung.bilder.pflasterPost = await schuss(page, 'pflaster-post-test');
  await page.evaluate(() => {
    window.__poc.ansicht('vergleich');
    window.__poc.abstand(1.5);
    window.__poc.kamera({ pitch: 1.42, yaw: 0.35 });
  });
  await page.waitForTimeout(500);
  messung.bilder.vergleichPost = await schuss(page, 'vergleich-post-test');
  await page.evaluate(() => window.__poc.parameter({ postAktiv: false }));

  // ---- single views at the three cameras, both shaders --------------------
  await page.evaluate(() => window.__poc.kamera({ pitch: 1.42, yaw: 0.35 }));
  for (const d of ['1.5', '3', '8']) {
    await page.evaluate(x => window.__poc.abstand(x), Number(d));
    await page.evaluate(() => window.__poc.ansicht('alt'));
    await page.waitForTimeout(500);
    messung.bilder[`alt-${d}`] = await schuss(page, `alt-${d.replace('.', '-')}`);
    await page.evaluate(() => window.__poc.ansicht('live'));
    await page.waitForTimeout(500);
    messung.bilder[`client-${d}`] = await schuss(page, `client-${d.replace('.', '-')}`);
  }

  // ---- smoothstep diagnosis: second material on every layer (oblique) ------
  await page.evaluate(() => {
    window.__poc.ansicht('live');
    window.__poc.block('119_117');
    window.__poc.abstand(1.5);
    window.__poc.kamera({ pitch: 0.62, yaw: 0.35 });
  });
  await page.waitForTimeout(600);
  messung.bilder.smoothstepAus = await schuss(page, 'smoothstep-aus');
  await page.evaluate(() => window.__poc.parameter({ overall: true, kante: 0.9, deckung: 1.0 }));
  await page.waitForTimeout(500);
  messung.bilder.smoothstepDiagnose = await schuss(page, 'smoothstep-diagnose');
  await page.evaluate(() => window.__poc.parameter({ overall: false, kante: 0.8 }));
  await page.evaluate(() => window.__poc.block('alle'));

  // ---- fps per shader, single view ------------------------------------------
  for (const d of [1.5, 8]) {
    await page.evaluate(x => window.__poc.abstand(x), d);
    for (const [name, mode] of [['alt', 'alt'], ['client', 'live']]) {
      await page.evaluate(m => window.__poc.ansicht(m), mode);
      await page.waitForTimeout(400);
      messung.fps[`${name}@${d}`] = await page.evaluate(() => window.__poc.fps(3000));
    }
    // Alt without the shadow map, so the shader cost alone is comparable.
    await page.evaluate(() => { window.__poc.ansicht('alt'); window.__poc.debug({ shadow: false }); });
    await page.waitForTimeout(400);
    messung.fps[`altOhneSchatten@${d}`] = await page.evaluate(() => window.__poc.fps(3000));
    await page.evaluate(() => window.__poc.debug({ shadow: true }));
  }

  // ---- GPU time per frame (EXT_disjoint_timer_query_webgl2) ----------------
  // Three passes, keep the minimum: a busy machine inflates a pass, never shrinks it.
  await page.evaluate(() => window.__poc.abstand(1.5));
  messung.gpu = {};
  for (const [name, mode, shadow] of [['alt', 'alt', true], ['altOhneSchatten', 'alt', false], ['client', 'live', false]]) {
    await page.evaluate(s => window.__poc.debug({ shadow: s }), shadow);
    let beste = null;
    for (let r = 0; r < 3; r++) {
      const z = await page.evaluate(m => window.__poc.gpuZeit(m, 40), mode);
      if (z && (!beste || z.msProFrame < beste.msProFrame)) beste = z;
    }
    messung.gpu[name] = beste;
  }
  await page.evaluate(() => window.__poc.debug({ shadow: true }));

  fs.writeFileSync(path.join(AUS, 'messung.json'), JSON.stringify(messung, null, 1));
  console.log(JSON.stringify({
    shader: messung.shader, s3tc: messung.s3tc, gpuTimer: messung.gpuTimer,
    erstesBildMs: messung.erstesBildMs, ladeBytes: messung.ladeBytes,
    anfragen: messung.anfragen, gpuBytes: messung.gpuBytes,
    fps: messung.fps, fehler,
  }, null, 1));
  await browser.close();
  assert.deepEqual(fehler, []);
})().catch(fehler => { console.error(fehler); process.exit(1); });
