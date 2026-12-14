/* Camera with the tier tint on: near blocks red, middle blocks green; the far
 * tier (raster mode only) is tinted separately. One screenshot.
 *
 *   LLB_WELT_URL=http://127.0.0.1:8840/ node experimente/weltkarte/3d/probe_tier.js
 */
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8840/';
const OUT = process.env.LLB_RASTER_OUT || path.join(process.env.HOME, '.cache', 'llb-boden-back', 'kachelraster');
const NAME = process.env.LLB_RASTER_NAME || 'tier';
const CAM = {
  x: parseFloat(process.env.X || '-50.4363'), z: parseFloat(process.env.Z || '-28.1375'),
  yaw: parseFloat(process.env.YAW || '0.4'), pitch: parseFloat(process.env.PITCH || '0.95'),
  dist: parseFloat(process.env.DIST || '2.5'), lift: parseFloat(process.env.LIFT || '0.6'),
};

(async () => {
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 });
    await page.goto(BASE);
    await page.addStyleTag({ content: `
      body > header, body > .werkzeuge, body > footer { display: none !important; }
      #marker, #minimap, #marker-karte { display: none !important; }
      #buehne { background: #000; }` });
    await page.waitForFunction(() => window.__welt?.state?.terrainReady, null, { timeout: 120000 });
    await page.evaluate((cam) => {
      const w = window.__welt;
      Object.assign(w.cam, cam);
      w.cam.y = w.groundAt(cam.x, cam.z);
      w.liveReplan();
    }, CAM);
    await page.waitForTimeout(6000);
    await page.waitForFunction(() => {
      const l = window.__welt.liveStats();
      return l && l.ready && l.draws > 0 && !l.pending && !l.layerPending;
    }, null, { timeout: 120000, polling: 200 });
    await page.evaluate(() => { window.__welt.setTierDebug(true); });
    await page.waitForTimeout(800);
    await page.locator('#szene').screenshot({ path: path.join(OUT, NAME + '.png') });
    const info = await page.evaluate(() => {
      const w = window.__welt; const s = w.state;
      return { mvp: [...s.lastMVP], width: s.gl.canvas.width, height: s.gl.canvas.height,
        scale: 1, heightMeta: s.meta.height, cam: { ...w.cam },
        live: w.liveStats() };
    });
    fs.writeFileSync(path.join(OUT, NAME + '.json'), JSON.stringify(info, null, 1));
    console.log(NAME, JSON.stringify({ draws: info.live?.draws,
      near: info.live?.nearBlocks, mid: info.live?.midBlocks }));
  } finally { await browser.close(); }
})();
