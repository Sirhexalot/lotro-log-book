/* UV period measurement v3: detrended autocorrelation, live/bake/radar compare.
 *   NODE_PATH=/opt/homebrew/lib/node_modules node probe_uv3.js
 */
const { chromium } = require('playwright');
const { mkdir } = require('node:fs/promises');
const { homedir } = require('node:os');
const { join } = require('node:path');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8840/';
const OUT = join(homedir(), '.cache', 'llb-boden-live', 'stufe2');
const BLOCK = 0.8, ORIGIN = [-146.8, -124.4];

(async () => {
  await mkdir(OUT, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  await page.goto(BASE, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state?.terrainReady, null, { timeout: 120000 });
  await page.evaluate(() => { window.__welt.state.objekte.layerMask = 0; window.__welt.state.shadow.on = false; });

  async function place(bx, by, dist, pitch, yaw = 0) {
    const x = ORIGIN[0] + (bx + 0.5) * BLOCK;
    const z = ORIGIN[1] + (by + 0.5) * BLOCK;
    await page.evaluate(({ x, z, dist, pitch, yaw }) => {
      const { cam } = window.__welt;
      cam.x = x; cam.z = z; cam.y = window.__welt.groundAt(x, z);
      cam.dist = dist; cam.pitch = pitch; cam.yaw = yaw; cam.lift = 0;
    }, { x, z, dist, pitch, yaw });
    await page.waitForTimeout(1200);
    return { x, z };
  }

  async function state() {
    return page.evaluate(() => {
      const s = window.__welt.state;
      const live = window.__welt.liveStats();
      return { liveOn: s.liveOn, groundOn: s.groundOn, groundEnabled: s.groundEnabled,
        draws: s.draws, groundDraws: s.groundDraws, live: live && { blocks: live.blocks, draws: live.draws, layers: live.layers, gpu: live.gpuBytes } };
    });
  }

  async function measure(label) {
    const r = await page.evaluate(() => {
      const c = document.getElementById('szene');
      const gl = window.__welt.state.gl;
      const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
      const cv = document.createElement('canvas'); cv.width = w; cv.height = h;
      const ctx = cv.getContext('2d'); ctx.drawImage(c, 0, 0, w, h);
      const rows = 40;
      const y0 = Math.floor(h * 0.35), x0 = Math.floor(w * 0.25), x1 = Math.floor(w * 0.75);
      const W = x1 - x0;
      const img = ctx.getImageData(x0, y0, W, rows).data;
      const lum = new Float64Array(W);
      for (let i = 0; i < W; i += 1) { let s = 0; for (let j = 0; j < rows; j += 1) { const p = 4 * (j * W + i); s += 0.299 * img[p] + 0.587 * img[p + 1] + 0.114 * img[p + 2]; } lum[i] = s / rows; }
      // detrend: subtract moving average over 150 px
      const trend = new Float64Array(W);
      const win = 150;
      for (let i = 0; i < W; i += 1) { let s = 0, n = 0; for (let k = -win; k <= win; k += 1) { const q = i + k; if (q >= 0 && q < W) { s += lum[q]; n += 1; } } trend[i] = s / n; }
      const sig = new Float64Array(W); let var0 = 0;
      for (let i = 0; i < W; i += 1) { sig[i] = lum[i] - trend[i]; var0 += sig[i] * sig[i]; }
      var0 /= W;
      const maxLag = Math.min(600, Math.floor(W / 2));
      const ac = new Float64Array(maxLag);
      for (let lag = 2; lag < maxLag; lag += 1) { let s = 0, n = 0; for (let i = 0; i + lag < W; i += 1) { s += sig[i] * sig[i + lag]; n += 1; } ac[lag] = (s / n) / var0; }
      // collect local maxima
      const peaks = [];
      for (let lag = 8; lag < maxLag - 1; lag += 1) if (ac[lag] > ac[lag - 1] && ac[lag] >= ac[lag + 1]) peaks.push([lag, +ac[lag].toFixed(3)]);
      peaks.sort((a, b) => b[1] - a[1]);
      return { w, h, W, var0: +var0.toFixed(1), peaks: peaks.slice(0, 8) };
    });
    const cam = await page.evaluate(() => ({ dist: window.__welt.cam.dist }));
    const worldPerPixel = 2 * cam.dist * Math.tan(22.5 * Math.PI / 180) / r.h;
    console.log(label, 'worldPerPixel', +worldPerPixel.toFixed(5), 'var', r.var0);
    for (const [lag, v] of r.peaks) console.log('   peak lag', lag, 'px ->', +(lag * worldPerPixel).toFixed(2), 'units  ac', v);
    return { worldPerPixel };
  }

  console.log('=== live state', JSON.stringify(await state()));
  await page.evaluate(() => window.__welt.setLive(true));
  await page.waitForFunction(() => window.__welt?.state?.live?.blocks?.size >= 10, null, { timeout: 120000 });
  await page.waitForTimeout(1500);

  console.log('--- grass block (118,112) live, dist 8 (expect period 3.33 units for u=0.3)');
  await place(118, 112, 8, 1.5);
  console.log('state', JSON.stringify(await state()));
  await page.screenshot({ path: join(OUT, 'cmp-grass-live.png') });
  await measure('grass-live');

  console.log('--- same camera, live OFF, bake ON');
  await page.evaluate(() => { window.__welt.setLive(false); const b = document.getElementById('boden'); b.click(); });
  await page.waitForTimeout(2500);
  console.log('state', JSON.stringify(await state()));
  await page.screenshot({ path: join(OUT, 'cmp-grass-bake.png') });
  await measure('grass-bake');

  console.log('--- same camera, bake OFF (radar only)');
  await page.evaluate(() => { const b = document.getElementById('boden'); b.click(); });
  await page.waitForTimeout(1500);
  console.log('state', JSON.stringify(await state()));
  await page.screenshot({ path: join(OUT, 'cmp-grass-radar.png') });

  console.log('errors', JSON.stringify(errors.slice(0, 10)));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
