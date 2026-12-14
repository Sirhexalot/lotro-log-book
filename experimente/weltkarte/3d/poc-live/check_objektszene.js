#!/usr/bin/env node
/* Browser captures and cold / warm measurements for the local object experiment. */
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');

const server = process.env.LLB_POC_URL || 'http://127.0.0.1:8850/';
const out = path.join(os.homedir(), '.cache', 'llb-weltkarte-poc-live', 'objektszene');
const wall = { x: 0.687, y: 1.058, z: -0.369, pitch: 0.19, yaw: Math.PI, dist: 0.21 };

async function main() {
  await fs.mkdir(out, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=metal'] });
  const errors = [];
  const results = {};
  const options = { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 };
  async function open(mode, trees = false) {
    const page = await browser.newPage(options);
    page.on('pageerror', e => errors.push(e.message));
    page.on('console', m => { if (['error', 'warning'].includes(m.type())) errors.push(m.text()); });
    const url = new URL(server);
    url.searchParams.set('objekte', mode);
    if (trees) url.searchParams.set('baeume', '1');
    await page.goto(url.href, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.__poc?.zustand().firstFrameMs > 0, null,
      { timeout: 20000 });
    await page.addStyleTag({ content: '#bilanz,#hinweis {visibility:hidden}' });
    return page;
  }
  async function shot(page, name) {
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() =>
      requestAnimationFrame(() => requestAnimationFrame(resolve)))));
    await page.locator('#buehne').screenshot({ path: path.join(out, `${name}.png`) });
  }
  try {
    for (const [mode, trees] of [['alt', false], ['native-alt', false], ['client', false], ['client', true]]) {
      const key = trees ? 'client-mit-birken' : mode;
      const page = await open(mode, trees);
      results[key] = await page.evaluate(() => {
        const gl = document.querySelector('#gl').getContext('webgl2');
        const renderer = gl.getExtension('WEBGL_debug_renderer_info');
        return { ...__poc.zustand(), objects: __poc.objekte(),
          renderer: renderer && gl.getParameter(renderer.UNMASKED_RENDERER_WEBGL),
          resources: __poc.ressourcen(), WebGLError: gl.getError() };
      });
      assert.equal(results[key].WebGLError, 0);
      assert.equal(results[key].objects.objects.length, trees ? 9 : 7);
      results[key].distance = {};
      if (mode !== 'native-alt') {
        for (const dist of [1.5, 3, 8]) {
          await page.evaluate(d => __poc.abstand(d), dist);
          const gpu = [];
          for (let run = 0; run < 3; run++) {
            const time = await page.evaluate(() => __poc.gpuZeit('live', 40));
            gpu.push(time?.msProFrame ?? null);
          }
          const fps = await page.evaluate(() => __poc.fps(1000));
          results[key].distance[dist] = { gpu, fps };
        }
      }
      await page.evaluate(({ camera, native }) => {
        __poc.kamera(camera);
        // The size control keeps the same legacy lighting and no object casters.
        if (!native) __poc.objektSchatten(false);
      }, { camera: wall, native: mode === 'client' });
      await shot(page, `wand-${key}`);
      if (mode === 'client' && trees) {
        await page.evaluate(() => {
          __poc.parameter({ nebelAus: true });
          __poc.kamera({ x: 0.50, y: 1.04, z: -0.43, pitch: 1.36, yaw: 0.35, dist: 1.04 });
        });
        await shot(page, 'birken-mit');
        await page.evaluate(() => __poc.objektBaeume(false));
        await shot(page, 'birken-ohne');
      }
      if (mode === 'client' && !trees) {
        await page.evaluate(() => __poc.kamera({ x: 0.65, y: 1.04, z: -0.39,
          pitch: 1.05, yaw: 0.35, dist: 0.49 }));
        await shot(page, 'schatten-mit-objekten');
        await page.evaluate(() => __poc.objektSchatten(false));
        await shot(page, 'schatten-nur-gelaende');
      }
      await page.close();
    }

    const comparison = await open('vergleich');
    for (const dist of [1.5, 3, 8]) {
      await comparison.evaluate(d => __poc.abstand(d), dist);
      await shot(comparison, `vergleich-${String(dist).replace('.', '-')}`);
    }
    await comparison.evaluate(() => __poc.parameter({ nebelAus: true }));
    await shot(comparison, 'vergleich-8-ohne-nebel');
    await comparison.evaluate(camera => __poc.kamera(camera), wall);
    await shot(comparison, 'vergleich-wand');
    await comparison.close();
    const cold = [['alt', false], ['client', false], ['client', true]];
    for (let run = 0; run < 3; run++) {
      for (let i = 0; i < cold.length; i++) {
        const [mode, trees] = cold[(i + run) % cold.length];
        const key = trees ? 'client-mit-birken' : mode;
        const page = await open(mode, trees);
        const firstFrameMs = await page.evaluate(() => __poc.zustand().firstFrameMs);
        (results[key].coldFirstFrameMs ??= []).push(firstFrameMs);
        await page.close();
      }
    }
    assert.deepEqual(errors, []);
  } finally {
    await fs.writeFile(path.join(out, 'messung.json'), JSON.stringify({ ...results, errors }, null, 2));
    await browser.close();
  }
}

main().catch(e => { console.error(e); process.exitCode = 1; });
