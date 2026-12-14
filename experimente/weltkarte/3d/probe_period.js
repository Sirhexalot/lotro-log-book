/* Measure the grass UV repeat from the shader's fract(uv.x) debug output.
 *   node probe_period.js <dist> <label> [blockX blockY]
 */
const { chromium } = require('playwright');
const { mkdir } = require('node:fs/promises');
const { homedir } = require('node:os');
const { join } = require('node:path');
const OUT = join(homedir(), '.cache', 'llb-boden-live', 'stufe2');
const DIST = parseFloat(process.argv[2] || '6');
const LABEL = process.argv[3] || 'period';
const BX = parseInt(process.argv[4] || '118', 10);
const BY = parseInt(process.argv[5] || '112', 10);
const BLOCK = 0.8, ORIGIN = [-146.8, -124.4];
(async () => {
  await mkdir(OUT, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => console.log('ERR', String(e)));
  await page.goto('http://127.0.0.1:8840/', { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state?.terrainReady, null, { timeout: 120000 });
  await page.waitForFunction(() => window.__welt?.state?.live?.blocks?.size >= 4, null, { timeout: 120000 });
  await page.waitForTimeout(1500);
  const x = ORIGIN[0] + (BX + 0.5) * BLOCK, z = ORIGIN[1] + (BY + 0.5) * BLOCK;
  const key = BY + '_' + BX;
  await page.evaluate(({ x, z, DIST }) => {
    const { cam, groundAt } = window.__welt;
    Object.assign(cam, { x, z, y: groundAt(x, z), yaw: 0, pitch: 1.5, dist: DIST, lift: 0 });
  }, { x, z, DIST });
  await page.waitForFunction(k => window.__welt.state.live?.blocks?.has(k), key, { timeout: 60000 }).catch(() => console.log('block not loaded', key));
  await page.waitForTimeout(1500);
  await page.screenshot({ path: join(OUT, 'period-' + LABEL + '.png') });
  await page.evaluate(() => window.__welt.setLiveDebug(true));
  await page.waitForTimeout(600);
  await page.screenshot({ path: join(OUT, 'period-' + LABEL + '-debug.png') });
  const r = await page.evaluate(() => {
    const c = document.getElementById('szene'); const gl = window.__welt.state.gl;
    const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
    const cv = document.createElement('canvas'); cv.width = w; cv.height = h;
    const ctx = cv.getContext('2d'); ctx.drawImage(c, 0, 0, w, h);
    const y0 = Math.floor(h * 0.48), x0 = Math.floor(w * 0.4), x1 = Math.floor(w * 0.6), rows = 16;
    const img = ctx.getImageData(x0, y0, x1 - x0, rows).data, W = x1 - x0;
    const red = new Float64Array(W);
    for (let i = 0; i < W; i += 1) { let s = 0; for (let j = 0; j < rows; j += 1) s += img[4 * (j * W + i)]; red[i] = s / rows; }
    let wraps = 0;
    for (let i = 1; i < W; i += 1) if (red[i] < red[i - 1] - 100) wraps += 1;
    const cycles = wraps + (red[W - 1] - red[0]) / 255;
    return { W, h, cycles, pxPerCycle: cycles > 0.1 ? W / cycles : 0,
      redMin: Math.min(...red), redMax: Math.max(...red) };
  });
  await page.evaluate(() => window.__welt.setLiveDebug(false));
  const wpp = 2 * DIST * Math.tan(22.5 * Math.PI / 180) / r.h;
  console.log(LABEL, JSON.stringify({ dist: DIST, cycles: +r.cycles.toFixed(3),
    pxPerCycle: +r.pxPerCycle.toFixed(1), worldPerPixel: +wpp.toFixed(5),
    periodUnits: +(r.pxPerCycle * wpp).toFixed(4),
    redRange: [Math.round(r.redMin), Math.round(r.redMax)],
    clientPeriodUnits: +(1 / (0.3 * 200)).toFixed(4), coarsePeriodUnits: +(1 / 0.3).toFixed(4) }));
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
