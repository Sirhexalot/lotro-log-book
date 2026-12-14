/* Drive 1.5 -> 8 at the pond: one screenshot per distance after the live
 * ground is settled; the pixel analysis follows in Python.
 *
 *   LLB_WELT_URL=... LLB_RASTER_NAME=fahrt-vor node experimente/weltkarte/3d/probe_fahrt2.js
 */
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8840/';
const OUT = process.env.LLB_RASTER_OUT || path.join(process.env.HOME, '.cache', 'llb-boden-back', 'kachelraster');
const NAME = process.env.LLB_RASTER_NAME || 'fahrt';
const CAM = {
  x: parseFloat(process.env.X || '-50.4363'), z: parseFloat(process.env.Z || '-28.1375'),
  yaw: parseFloat(process.env.YAW || '0.4'), pitch: parseFloat(process.env.PITCH || '0.95'),
  lift: parseFloat(process.env.LIFT || '0.6'),
};
const DISTS = (process.env.DISTS || '1.5,2,2.5,3,3.5,4,5,6,7,8').split(',').map(Number);

(async () => {
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 });
    page.on('pageerror', (e) => console.log('ERR', String(e)));
    await page.goto(BASE);
    await page.addStyleTag({ content: `
      body > header, body > .werkeuge, body > .werkzeuge, body > footer { display: none !important; }
      #marker, #minimap, #marker-karte { display: none !important; }` });
    await page.waitForFunction(() => window.__welt?.state?.terrainReady, null, { timeout: 120000 });
    await page.waitForFunction(() => window.__welt?.state?.live?.blocks?.size >= 10, null, { timeout: 120000 });
    const rows = [];
    for (const dist of DISTS) {
      await page.evaluate(({ cam, dist }) => {
        const w = window.__welt;
        w.cam.x = cam.x; w.cam.z = cam.z;
        w.cam.y = w.groundAt(cam.x, cam.z);
        w.cam.yaw = cam.yaw; w.cam.pitch = cam.pitch; w.cam.lift = cam.lift;
        w.cam.dist = dist;
        w.liveReplan();
      }, { cam: CAM, dist });
      await page.waitForFunction(() => {
        const l = window.__welt.liveStats();
        return l && l.pending === 0 && l.wanted === 0 && !l.layerPending && l.draws > 0;
      }, null, { timeout: 120000 }).catch(() => {});
      await page.waitForTimeout(2500);
      const info = await page.evaluate(() => {
        const w = window.__welt; const s = w.state; const l = w.liveStats();
        return { cam: { ...w.cam }, mvp: [...s.lastMVP], width: s.gl.canvas.width,
          height: s.gl.canvas.height, heightMeta: s.meta.height,
          live: { draws: l?.draws, tris: l?.layers, near: l?.nearBlocks, mid: l?.midBlocks,
            far: l?.farBlocks, basisDraws: l?.basisDraws } };
      });
      const file = `${NAME}-${String(dist).replace('.', '_')}`;
      await page.locator('#szene').screenshot({ path: path.join(OUT, file + '.png') });
      fs.writeFileSync(path.join(OUT, file + '.json'), JSON.stringify(info, null, 1));
      rows.push({ dist, ...info.live });
      console.log('dist', dist, JSON.stringify(info.live));
    }
    fs.writeFileSync(path.join(OUT, NAME + '.json'), JSON.stringify(rows, null, 1));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });