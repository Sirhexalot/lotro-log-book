/* Debug the far base underlay: 1 = material colour, 2 = coverage grey,
 * 3 = uv, 4 = flat grey. One camera, one image per mode.
 *
 *   LLB_WELT_URL=http://127.0.0.1:8872/ LLB_RASTER_NAME=fd node experimente/weltkarte/3d/probe_farunder.js
 */
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8872/';
const OUT = process.env.LLB_RASTER_OUT || path.join(process.env.HOME, '.cache', 'llb-boden-back', 'kachelraster');
const NAME = process.env.LLB_RASTER_NAME || 'fd';
const CAM = {
  x: parseFloat(process.env.X || '-50.4363'), z: parseFloat(process.env.Z || '-28.1375'),
  yaw: parseFloat(process.env.YAW || '0.4'), pitch: parseFloat(process.env.PITCH || '0.95'),
  dist: parseFloat(process.env.DIST || '2.5'), lift: parseFloat(process.env.LIFT || '0.6'),
};

(async () => {
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 });
    page.on('pageerror', (e) => console.log('ERR', String(e)));
    await page.goto(BASE);
    await page.addStyleTag({ content: `
      body > header, body > .werkzeuge, body > footer { display: none !important; }
      #marker, #minimap, #marker-karte { display: none !important; }` });
    await page.waitForFunction(() => window.__welt?.state?.terrainReady, null, { timeout: 120000 });
    await page.evaluate((cam) => {
      const w = window.__welt;
      w.state.objekte.layerMask = 0;
      Object.assign(w.cam, cam);
      w.cam.y = w.groundAt(cam.x, cam.z);
      w.liveReplan();
    }, CAM);
    await page.waitForTimeout(6000);
    await page.waitForFunction(() => {
      const l = window.__welt.liveStats();
      return l && l.ready && l.draws > 0 && !l.pending && !l.layerPending;
    }, null, { timeout: 120000, polling: 200 });
    for (const mode of [4, 1, 2]) {
      await page.evaluate((m) => window.__welt.setLiveFarDebug(m), mode);
      await page.waitForTimeout(600);
      await page.locator('#szene').screenshot({ path: path.join(OUT, `${NAME}-${mode}.png`) });
      console.log('mode', mode, JSON.stringify(await page.evaluate(() => {
        const l = window.__welt.liveStats();
        return { farDraws: l?.farDraws, farTriangles: l?.farTriangles, draws: l?.draws };
      })));
    }
    await page.evaluate(() => window.__welt.setLiveFarDebug(0));
    await page.waitForTimeout(400);
    await page.locator('#szene').screenshot({ path: path.join(OUT, NAME + '-0.png') });
    const info = await page.evaluate(() => {
      const w = window.__welt; const s = w.state;
      return { cam: { ...w.cam }, mvp: [...s.lastMVP], width: s.gl.canvas.width,
        height: s.gl.canvas.height, heightMeta: s.meta.height, live: w.liveStats() };
    });
    fs.writeFileSync(path.join(OUT, NAME + '.json'), JSON.stringify(info, null, 1));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });