#!/usr/bin/env node
/* Run with the rebuilt PoC package on 127.0.0.1:8850 (see shader/DETAILS.md). */
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');

const server = process.env.LLB_POC_URL || 'http://127.0.0.1:8850/';
const out = path.join(os.homedir(), '.cache', 'llb-weltkarte-poc-live', 'feinheit');

async function main() {
  await fs.mkdir(out, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=metal',
    '--disable-gpu-vsync', '--disable-frame-rate-limit'] });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    page.on('console', m => { if (['error', 'warning'].includes(m.type())) errors.push(m.text()); });
    const measurements = {};
    for (const original of [true, false]) {
      const url = new URL(server);
      if (original) url.searchParams.set('basis', '1');
      const started = Date.now();
      await page.goto(url.href, { waitUntil: 'domcontentloaded' });
      await page.waitForFunction(() => window.__poc?.bereit(), null, { timeout: 20000 });
      const readyMs = Date.now() - started;
      const name = original ? 'basis' : 'details';
      measurements[name] = await page.evaluate(() => {
        const { fps, ...state } = __poc.zustand();
        const gl = document.querySelector('#gl').getContext('webgl2');
        const ext = gl.getExtension('WEBGL_debug_renderer_info');
        return {
          ...state,
          feinheit: __poc.werte().feinheit,
          renderer: ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : null,
        };
      });
      measurements[name].readyMs = readyMs;
      measurements[name].byDistance = {};
      for (const dist of [1.5, 3, 8, 'pflaster']) {
        await page.evaluate(d => {
          __poc.abstand(d);
          __poc.kamera(d === 'pflaster' ? { pitch: 0.72, yaw: 0.35, dist: 0.17 }
            : { pitch: 1.42, yaw: 0.35 });
        }, dist);
        await page.waitForTimeout(300);
        const samples = [];
        for (let run = 0; run < 3; run++) {
          const result = await page.evaluate(() => __poc.gpuZeit('live', 90));
          samples.push(result?.msProFrame ?? null);
        }
        measurements[name].byDistance[dist] = {
          gpuMs: samples, fps: await page.evaluate(() => __poc.fps(1800)),
        };
        if (!original && dist !== 'pflaster') {
          await page.evaluate(() => __poc.ansicht('vergleich'));
          await page.waitForTimeout(180);
          await page.screenshot({ path: path.join(out, `vergleich-${String(dist).replace('.', '-')}.png`) });
          await page.evaluate(() => __poc.ansicht('live'));
        }
      }
    }

    async function shot(name) {
      await page.waitForTimeout(220);
      await page.screenshot({ path: path.join(out, `${name}.png`) });
    }
    await page.evaluate(() => {
      __poc.abstand('pflaster');
      __poc.kamera({ pitch: 0.72, yaw: 0.35, dist: 0.17 });
    });
    await shot('pflaster');
    await page.evaluate(() => __poc.parameter({ rotation: false }));
    await shot('pflaster-ohne-rotation');
    // At the selected sky values the hemisphere term is zero. On the slope,
    // show the normal input in isolation with a diagnostic uniform.
    await page.evaluate(() => {
      __poc.block('119_120');
      __poc.abstand(1.5);
      __poc.kamera({ pitch: 0.85, yaw: 0.35, dist: 0.62 });
      __poc.parameter({ rotation: true, hemisphaerisch: 0.65, terrainShadow: false,
        sunStaerke: 0, ambient: 0.06, overall: true });
    });
    await shot('hang-normalen-diagnose');
    await page.evaluate(() => __poc.parameter({ normalen: false }));
    await shot('hang-flach-diagnose');
    await page.evaluate(() => {
      __poc.block('alle');
      __poc.abstand(1.5);
      __poc.kamera({ pitch: 1.04, yaw: 0.35, dist: 0.78 });
      __poc.parameter({ normalen: true, hemisphaerisch: 0, terrainShadow: true,
        sunStaerke: 0.55, ambient: 0.2, overall: false,
        sunDirection: [0.7 * Math.cos(5.5), 0.18, 0.7 * Math.sin(5.5)] });
    });
    await shot('schatten-und-rotation');
    await page.evaluate(() => __poc.parameter({ terrainShadow: false }));
    await shot('schatten-und-rotation-ohne-schatten');
    await page.evaluate(() => __poc.parameter({ terrainShadow: true, rotation: false }));
    await shot('schatten-und-rotation-ohne-rotation');
    await fs.writeFile(path.join(out, 'messung.json'), JSON.stringify({ ...measurements, errors }, null, 2));
    assert.deepEqual(errors, []);
    console.log(JSON.stringify(measurements, null, 2));
  } finally {
    await browser.close();
  }
}

main().catch(e => { console.error(e); process.exitCode = 1; });
