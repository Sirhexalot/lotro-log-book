/* Measure fract(uv.x) period for a single material (layer filter). */
const { chromium } = require('playwright');
const { mkdir } = require('node:fs/promises');
const { homedir } = require('node:os');
const { join } = require('node:path');
const BASE = 'http://127.0.0.1:8840/';
const OUT = join(homedir(), '.cache', 'llb-boden-live', 'stufe2');
const BLOCK = 0.8, ORIGIN = [-146.8, -124.4];
(async () => {
  await mkdir(OUT, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => console.log('PAGEERR', String(e)));
  await page.goto(BASE, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state?.terrainReady, null, { timeout: 120000 });
  await page.evaluate(() => { window.__welt.state.objekte.layerMask = 0; window.__welt.state.shadow.on = false; window.__welt.setLive(true); });
  await page.waitForFunction(() => window.__welt?.state?.live?.blocks?.size >= 20, null, { timeout: 120000 });
  await page.waitForTimeout(1500);
  await page.evaluate(() => window.__welt.setLiveDebug(true));

  async function run(bx, by, dist, pitch, m, label) {
    const x = ORIGIN[0] + (bx + 0.5) * BLOCK, z = ORIGIN[1] + (by + 0.5) * BLOCK;
    await page.evaluate(({ x, z, dist, pitch, m }) => { const { cam } = window.__welt; cam.x = x; cam.z = z; cam.y = window.__welt.groundAt(x, z); cam.dist = dist; cam.pitch = pitch; cam.yaw = 0; cam.lift = 0; window.__welt.setLiveFilter(m); }, { x, z, dist, pitch, m });
    await page.waitForTimeout(900);
    await page.screenshot({ path: join(OUT, 'filteruv-' + label + '.png') });
    const r = await page.evaluate(() => {
      const c = document.getElementById('szene'); const gl = window.__welt.state.gl;
      const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
      const cv = document.createElement('canvas'); cv.width = w; cv.height = h;
      const ctx = cv.getContext('2d'); ctx.drawImage(c, 0, 0, w, h);
      const y0 = Math.floor(h * 0.4), x0 = Math.floor(w * 0.3), x1 = Math.floor(w * 0.7), rows = 8;
      const img = ctx.getImageData(x0, y0, x1 - x0, rows).data, W = x1 - x0;
      const red = new Float64Array(W);
      for (let i = 0; i < W; i++) { let s = 0; for (let j = 0; j < rows; j++) s += img[4 * (j * W + i)]; red[i] = s / rows; }
      const un = new Float64Array(W); let acc = red[0], wraps = 0;
      for (let i = 1; i < W; i++) { if (red[i] < red[i - 1] - 100) wraps++; un[i] = red[i] + wraps * 256; }
      const total = (un[W - 1] - un[0]) / 256;
      return { W, cycles: +total.toFixed(3), pxPerCycle: +(W / total).toFixed(2) };
    });
    const cam = await page.evaluate(() => window.__welt.cam.dist);
    const h = await page.evaluate(() => window.__welt.state.gl.drawingBufferHeight);
    const wpp = 2 * cam * Math.tan(22.5 * Math.PI / 180) / h;
    console.log(label, JSON.stringify({ ...r, worldPerPixel: +wpp.toFixed(5), periodUnits: +(r.pxPerCycle * wpp).toFixed(3) }));
  }
  console.log('filter m=0 Bottom_Layer_Grass_Farmland u=0.3 -> expect 3.333');
  await run(118, 112, 10, 1.5, 0, 'grass-m0');
  console.log('filter m=2 Ground_Grass_Green_Farmland u=0.3 -> expect 3.333');
  await run(118, 112, 10, 1.5, 2, 'grass-m2');
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
