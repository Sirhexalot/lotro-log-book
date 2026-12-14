/* Compare the middle-tier candidates in one page: fix 1 only, fix 1 + base
 * underlay (b), fix 1 + area rows (a), both. Same camera, objects off.
 *
 *   LLB_WELT_URL=http://127.0.0.1:8872/ LLB_RASTER_NAME=ab node experimente/weltkarte/3d/probe_ab.js
 */
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8872/';
const OUT = process.env.LLB_RASTER_OUT || path.join(process.env.HOME, '.cache', 'llb-boden-back', 'kachelraster');
const world = process.env.LLB_RASTER_WELT || path.join(process.env.HOME, '.cache', 'llb-raster', 'welt');
let source = fs.readFileSync(path.join(world, 'welt.js'), 'utf8');
if (!source.includes('state, cam, eye')) {
  if (!source.includes('state, cam,')) throw new Error('Instrumentierung fehlt');
  source = source.replace('state, cam,', 'state, cam, eye, setGroundMode, vertical, loadLiveLayers,');
}
const NAME = process.env.LLB_RASTER_NAME || 'ab';
const CAM = {
  x: parseFloat(process.env.X || '-50.4363'), z: parseFloat(process.env.Z || '-28.1375'),
  yaw: parseFloat(process.env.YAW || '0.4'), pitch: parseFloat(process.env.PITCH || '0.95'),
  dist: parseFloat(process.env.DIST || '2.5'), lift: parseFloat(process.env.LIFT || '0.6'),
};

async function settle(page) {
  await page.waitForFunction(() => {
    const w = window.__welt; const s = w?.state;
    if (!s?.terrainReady || s.missingNear) return false;
    const l = w.liveStats();
    return l && l.ready && l.draws > 0 && !l.pending && !l.layerPending
      && s.live.cursor >= s.live.wanted.length;
  }, null, { timeout: 180000, polling: 200 });
  await page.waitForTimeout(1500);
}

async function shot(page, name) {
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
  await page.locator('#szene').screenshot({ path: path.join(OUT, name + '.png') });
  const info = await page.evaluate(() => {
    const w = window.__welt; const s = w.state; const o = s.objekte;
    return { cam: { ...w.cam }, eye: w.eye(), mvp: [...s.lastMVP], width: s.gl.canvas.width,
      height: s.gl.canvas.height, scale: w.vertical(), heightMeta: s.meta.height,
      live: w.liveStats(), objectDraws: o.draws,
      objectTriangles: Math.round(o.triangles) };
  });
  fs.writeFileSync(path.join(OUT, name + '.json'), JSON.stringify(info, null, 1));
  console.log(name, JSON.stringify({ draws: info.live?.draws, tris: info.live?.layers,
    farDraws: info.live?.farDraws, farTris: info.live?.farTriangles,
    objDraws: info.objectDraws, objTri: info.objectTriangles }));
}

(async () => {
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  let code = 0;
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 });
    page.on('pageerror', (e) => console.error('pageerror', e.message));
    await page.route('**/welt.js*', (r) => r.fulfill({ body: source, contentType: 'application/javascript' }));
    await page.goto(BASE);
    await page.addStyleTag({ content: `
      body > header, body > .werkzeuge, body > footer { display: none !important; }
      #marker, #minimap, #marker-karte { display: none !important; }
      #buehne { background: #000; }` });
    await page.waitForFunction(() => window.__welt?.state?.terrainReady, null, { timeout: 120000 });
    await page.evaluate((cam) => {
      const w = window.__welt;
      w.state.objekte.layerMask = 0;
      Object.assign(w.cam, cam);
      w.cam.y = w.groundAt(cam.x, cam.z);
      w.liveReplan();
    }, CAM);
    await settle(page);

    // A: fix 1 only
    await page.evaluate(() => { window.__welt.setLiveFarUnder(false); window.__welt.setLiveMidWahl('tiefe'); });
    await settle(page);
    await shot(page, NAME + '-a1');

    // B: fix 1 + base underlay of the middle blocks
    await page.evaluate(() => { window.__welt.setLiveFarUnder(true); });
    await settle(page);
    await shot(page, NAME + '-b');

    // A2: area rows, no base
    await page.evaluate(async () => {
      const w = window.__welt;
      w.setLiveFarUnder(false);
      w.setLiveMidWahl('flaeche');
      for (const entry of w.state.live.blocks.values()) {
        if (entry.near || entry.layersAlle || !entry.ibo) continue;
        await w.loadLiveLayers(w.state.live, entry, false);
      }
    });
    await page.waitForTimeout(2500);
    await settle(page);
    await shot(page, NAME + '-a2');

    // both
    await page.evaluate(() => { window.__welt.setLiveFarUnder(true); });
    await settle(page);
    await shot(page, NAME + '-ab');
  } catch (error) {
    console.error('ABBRUCH', error.message); code = 1;
  } finally { await browser.close(); }
  process.exit(code);
})();