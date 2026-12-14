/* UV period measurement: reads the live ground back from the canvas and
 * finds the dominant horizontal repeat via autocorrelation.
 *   NODE_PATH=/opt/homebrew/lib/node_modules node probe_uv2.js
 */
const { chromium } = require('playwright');
const { mkdir } = require('node:fs/promises');
const { homedir } = require('node:os');
const { join } = require('node:path');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8840/';
const OUT = process.env.LLB_PROBE_OUT || join(homedir(), '.cache', 'llb-boden-live', 'stufe2');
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
  await page.evaluate(() => window.__welt.setLive(true));
  await page.waitForFunction(() => window.__welt?.state?.live?.blocks?.size >= 8, null, { timeout: 120000 });
  await page.evaluate(() => {
    window.__welt.state.objekte.layerMask = 0;
    window.__welt.state.shadow.on = false;
  });
  await page.waitForTimeout(1200);

  async function place(bx, by, dist, pitch, yaw = 0) {
    const x = ORIGIN[0] + (bx + 0.5) * BLOCK;
    const z = ORIGIN[1] + (by + 0.5) * BLOCK;
    await page.evaluate(({ x, z, dist, pitch, yaw }) => {
      const { cam } = window.__welt;
      cam.x = x; cam.z = z; cam.y = window.__welt.groundAt(x, z);
      cam.dist = dist; cam.pitch = pitch; cam.yaw = yaw; cam.lift = 0;
    }, { x, z, dist, pitch, yaw });
    await page.waitForTimeout(900);
    return { x, z };
  }

  async function measure(label) {
    const r = await page.evaluate(() => {
      const c = document.getElementById('szene');
      const gl = window.__welt.state.gl;
      const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
      const cv = document.createElement('canvas');
      cv.width = w; cv.height = h;
      const ctx = cv.getContext('2d');
      ctx.drawImage(c, 0, 0, w, h);
      const rows = 24;
      const y0 = Math.floor(h * 0.42), x0 = Math.floor(w * 0.2), x1 = Math.floor(w * 0.8);
      const img = ctx.getImageData(x0, y0, x1 - x0, rows).data;
      const W = x1 - x0;
      const lum = new Float64Array(W);
      for (let i = 0; i < W; i += 1) {
        let s = 0;
        for (let j = 0; j < rows; j += 1) {
          const p = 4 * (j * W + i);
          s += 0.299 * img[p] + 0.587 * img[p + 1] + 0.114 * img[p + 2];
        }
        lum[i] = s / rows;
      }
      let mean = 0; for (const v of lum) mean += v; mean /= W;
      const ac = new Float64Array(220);
      for (let lag = 2; lag < ac.length; lag += 1) {
        let sum = 0, n = 0;
        for (let i = 0; i + lag < W; i += 1) { sum += (lum[i] - mean) * (lum[i + lag] - mean); n += 1; }
        ac[lag] = sum / n;
      }
      // first strong local maximum after the initial decay
      let best = 0, bestLag = 0;
      for (let lag = 6; lag < ac.length - 2; lag += 1) {
        if (ac[lag] > ac[lag - 1] && ac[lag] >= ac[lag + 1] && ac[lag] > best) { best = ac[lag]; bestLag = lag; }
      }
      const variance = ac[0] || 1;
      return { w, h, W, bestLag, strength: +(best / variance).toFixed(3), ac: Array.from(ac).map(v => +(v / variance).toFixed(3)) };
    });
    const cam = await page.evaluate(() => ({ dist: window.__welt.cam.dist, pitch: window.__welt.cam.pitch }));
    const worldPerPixel = 2 * cam.dist * Math.tan(22.5 * Math.PI / 180) / r.h;
    const periodUnits = r.bestLag * worldPerPixel;
    console.log(label, JSON.stringify({ bestLagPx: r.bestLag, strength: r.strength,
      worldPerPixel: +worldPerPixel.toFixed(5), periodUnits: +periodUnits.toFixed(2), canvas: [r.w, r.h] }));
    console.log('  ac', r.ac.slice(2, 60).join(' '));
    return { ...r, worldPerPixel, periodUnits };
  }

  console.log('--- grass block 121_100 (x=100,y=121), materials u=0.3 -> expected period 3.33 units');
  await place(100, 121, 12, 1.5);
  await page.screenshot({ path: join(OUT, 'measure-grass-live.png') });
  await measure('grass-live');
  await page.evaluate(() => window.__welt.setLive(false));
  await page.waitForTimeout(600);
  await page.screenshot({ path: join(OUT, 'measure-grass-off.png') });

  console.log('--- paving Bree 117_119 (x=119,y=117), u=0.15 -> expected period 6.67 units');
  await page.evaluate(() => window.__welt.setLive(true));
  await page.waitForFunction(() => window.__welt?.state?.live?.blocks?.size >= 6, null, { timeout: 120000 });
  await page.waitForTimeout(1000);
  await place(119, 117, 8, 1.5);
  await page.screenshot({ path: join(OUT, 'measure-bree-live.png') });
  await measure('bree-live');
  console.log('errors', JSON.stringify(errors.slice(0, 10)));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
