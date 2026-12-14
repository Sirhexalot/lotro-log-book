#!/usr/bin/env node
/* Water and gloss captures for the live ground PoC.
 *
 *   python3 export_paket.py --szene fluss
 *   python3 export_paket.py --szene see
 *   python3 serve_poc.py            # 127.0.0.1:8850
 *   NODE_PATH=/opt/homebrew/lib/node_modules node check_wasser.js
 *
 * Writes to ~/.cache/llb-weltkarte-poc-live/wasser/: water on/off at 1.5, 3
 * and 8, the client/bake comparison, the Evendim lake, the paving close-up
 * with and without the gloss pass, and messung.json with the numbers.
 */
const { chromium } = require('playwright');
const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');

const server = process.env.LLB_POC_URL || 'http://127.0.0.1:8850/';
const out = path.join(os.homedir(), '.cache', 'llb-weltkarte-poc-live', 'wasser');

async function main() {
  await fs.mkdir(out, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=metal'] });
  const errors = [];
  const messung = {};
  const options = { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 };

  async function open(params) {
    const page = await browser.newPage(options);
    page.on('pageerror', e => errors.push(e.message));
    page.on('console', m => { if (m.type() === 'error') errors.push(m.text().slice(0, 300)); });
    const url = new URL(server);
    for (const [key, value] of Object.entries(params)) url.searchParams.set(key, value);
    await page.goto(url.href, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.__poc?.zustand().firstFrameMs > 0, null, { timeout: 30000 });
    await page.addStyleTag({ content: '#bilanz,#hinweis,#lade,#werte{visibility:hidden}' });
    return page;
  }
  async function shot(page, name) {
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() =>
      requestAnimationFrame(() => requestAnimationFrame(resolve)))));
    await page.locator('#buehne').screenshot({ path: path.join(out, `${name}.png`) });
  }
  async function cold(params) {
    const page = await open(params);
    const first = await page.evaluate(() => __poc.zustand().firstFrameMs);
    const bytes = await page.evaluate(() => __poc.ressourcen().reduce((sum, r) => sum + r.transfer, 0));
    const laden = await page.evaluate(() => __poc.laden());
    await page.close();
    return { firstFrameMs: first, transferBytes: bytes, ...laden };
  }

  try {
    const fluss = await open({ wasser: 'fluss' });
    messung.fluss = { zustand: await fluss.evaluate(() => __poc.zustand()),
      wasser: await fluss.evaluate(() => __poc.wasserStand()) };
    for (const [name, camera, dens] of [
      ['fluss-1_5', { yaw: 0.35, pitch: 1.05 }, 1.5],
      ['fluss-3', { yaw: 0.35, pitch: 1.42 }, 3],
      ['fluss-8', { yaw: 0.35, pitch: 1.42 }, 8],
      ['fluss-schraeg', { yaw: 2.7, pitch: 0.30 }, 1.5]]) {
      await fluss.evaluate(({ camera, dens }) => { __poc.abstand(dens); __poc.kamera(camera); },
        { camera, dens });
      await fluss.evaluate(() => __poc.wasser(true));
      await shot(fluss, name);
      await fluss.evaluate(() => __poc.wasser(false));
      await shot(fluss, `${name}-ohne-wasser`);
    }
    // The bake of the same camera, full frame, for the side-by-side comparison.
    await fluss.evaluate(() => { __poc.abstand(3); __poc.kamera({ yaw: 0.35, pitch: 1.42 }); __poc.ansicht('bake'); });
    await shot(fluss, 'fluss-3-bake');
    await fluss.evaluate(() => __poc.ansicht('live'));
    await fluss.evaluate(() => __poc.ansicht('vergleich'));
    await fluss.evaluate(() => { __poc.wasser(true); __poc.abstand(3); __poc.kamera({ yaw: 0.35, pitch: 1.42 }); });
    await shot(fluss, 'vergleich-3');
    await fluss.evaluate(() => __poc.ansicht('live'));

    // Per-frame cost with water on and off, GPU time and frame time.
    for (const an of [true, false]) {
      await fluss.evaluate(a => { __poc.wasser(a); __poc.abstand(3); }, an);
      const gpu = [];
      for (let run = 0; run < 3; run++) gpu.push(await fluss.evaluate(() => __poc.gpuZeit('live', 40)));
      messung[an ? 'wasserAn' : 'wasserAus'] = {
        gpu: gpu.map(g => g && g.msProFrame), fps: await fluss.evaluate(() => __poc.fps(1500)),
        zustand: await fluss.evaluate(() => __poc.zustand()),
      };
    }
    await fluss.close();

    // Paving close-up with the client's specular variant as an additive pass.
    const glanz = await open({ glanz: '1' });
    await glanz.evaluate(() => { __poc.block('117_119'); __poc.pflaster(); });
    await shot(glanz, 'pflaster-ohne-glanz');
    await glanz.evaluate(() => __poc.glanz(true));
    await shot(glanz, 'pflaster-mit-glanz');
    await glanz.evaluate(() => { __poc.glanz(false); __poc.ansicht('bake'); });
    await shot(glanz, 'pflaster-bake');
    await glanz.evaluate(() => __poc.ansicht('live'));
    messung.glanz = { zustand: await glanz.evaluate(() => __poc.zustand()) };
    for (const an of [false, true]) {
      await glanz.evaluate(a => __poc.glanz(a), an);
      const gpu = [];
      for (let run = 0; run < 3; run++) gpu.push(await glanz.evaluate(() => __poc.gpuZeit('live', 30)));
      messung[an ? 'glanzAn' : 'glanzAus'] = {
        gpu: gpu.map(g => g && g.msProFrame), fps: await glanz.evaluate(() => __poc.fps(1200)),
        zustand: await glanz.evaluate(() => __poc.zustand()),
      };
    }
    await glanz.close();

    // Evendim lake: the reviewed outline exists, no bake, so the comparison
    // panel falls back to the radar tile.
    const see = await open({ wasser: 'see' });
    messung.see = { wasser: await see.evaluate(() => __poc.wasserStand()) };
    await see.evaluate(() => { __poc.abstand(3); __poc.kamera({ yaw: 0.35, pitch: 1.42 }); });
    await shot(see, 'evendim-3');
    await see.evaluate(() => __poc.wasser(false));
    await shot(see, 'evendim-3-ohne-wasser');
    await see.close();

    messung.kalt = {
      fluss: await cold({ wasser: 'fluss' }),
      flussOhne: await cold({ wasser: 'fluss', ohnewasser: '1' }),
      bree: await cold({}),
    };
    if (errors.length) throw new Error('page errors: ' + errors.join(' | '));
  } finally {
    await fs.writeFile(path.join(out, 'messung.json'), JSON.stringify({ ...messung, errors }, null, 1));
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
