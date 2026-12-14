/* Bewuchs acceptance: before/after per camera, the 1.5 -> 8 flight and the
 * paired counters (fps, p95, draws, triangles) in one browser session.
 *
 *   NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/probe_bewuchs_abnahme.js
 *
 * Writes PNG + JSON into ~/.cache/llb-boden-back/bewuchs-bau/bilder.
 */
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');

const BASE = process.env.LLB_BEWUCHS_URL || 'http://127.0.0.1:8870/';
const OUT = path.join(process.env.HOME, '.cache', 'llb-boden-back', 'bewuchs-bau', 'bilder');
const CAMS = {
  wiese: { x: -49.6, z: -24.8, yaw: 2.2, pitch: 0.22, dist: 0.12, lift: 0, height: 0 },
  wald: { x: -45.6, z: -26.4, yaw: 1.1, pitch: 0.22, dist: 0.12, lift: 0, height: 0 },
  teich: { x: -50.6, z: -28.3, yaw: 0.2, pitch: 0.22, dist: 0.12, lift: 0, height: 0 },
  stadt: { x: -51.2, z: -31.2, yaw: 0.4, pitch: 0.3, dist: 0.2, lift: 0, height: 0 },
};

async function settle(page) {
  await page.waitForFunction(() => {
    const w = window.__welt; const s = w?.state;
    if (!s?.terrainReady || s.missingNear) return false;
    const l = w.liveStats();
    const b = w.bewuchsStats();
    return l && l.ready && l.draws > 0 && !l.pending && !l.layerPending
      && b && (b.ready || b.error) && s.live.cursor >= s.live.wanted.length;
  }, null, { timeout: 240000, polling: 200 });
  await page.waitForTimeout(1600);
}

async function measure(page) {
  return page.evaluate(() => new Promise((resolve) => {
    const frames = []; let last = performance.now();
    const step = () => {
      const now = performance.now(); frames.push(now - last); last = now;
      if (frames.length < 120) requestAnimationFrame(step);
      else {
        const sorted = frames.slice().sort((a, b) => a - b);
        const mean = frames.reduce((a, b) => a + b, 0) / frames.length;
        resolve({ fps: 1000 / mean, ms: mean, p95: sorted[Math.floor(sorted.length * 0.95)],
          max: sorted[sorted.length - 1] });
      }
    };
    requestAnimationFrame(step);
  }));
}

async function shot(page, name) {
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
  await page.locator('#szene').screenshot({ path: path.join(OUT, name + '.png') });
  const info = await page.evaluate(() => {
    const w = window.__welt; const s = w.state; const o = s.objekte;
    return {
      cam: { ...w.cam }, live: w.liveStats(), bewuchs: w.bewuchsStats(),
      objectDraws: o.draws, objectTriangles: Math.round(o.triangles),
      terrainDraws: s.draws,
    };
  });
  const fps = await measure(page);
  fs.writeFileSync(path.join(OUT, name + '.json'), JSON.stringify({ ...info, fps }, null, 1));
  console.log(name, JSON.stringify({
    tri: info.bewuchs.triangles, inst: info.bewuchs.instances, bdraws: info.bewuchs.draws,
    blocks: info.bewuchs.blocks, fps: Math.round(fps.fps), p95: +fps.p95.toFixed(1),
    liveDraws: info.live?.draws, objDraws: info.objectDraws,
  }));
  return { ...info, fps };
}

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  let code = 0;
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 });
    page.on('pageerror', (e) => console.error('pageerror', e.message));
    page.on('console', (m) => { if (m.type() === 'error') console.error('console', m.text()); });
    await page.goto(BASE);
    await page.addStyleTag({ content: `
      body > header, body > .werkzeuge, body > footer { display: none !important; }
      #marker, #minimap, #marker-karte { display: none !important; }
      #buehne { background: #000; }` });
    await page.waitForFunction(() => window.__welt?.state?.terrainReady, null, { timeout: 180000 });
    const pairs = {};
    for (const [name, cam] of Object.entries(CAMS)) {
      await page.evaluate((cam) => {
        const w = window.__welt;
        Object.assign(w.cam, cam);
        w.cam.y = w.groundAt(cam.x, cam.z) + cam.height;
        w.liveReplan();
      }, cam);
      await settle(page);
      await page.evaluate(() => window.__welt.setBewuchs(false));
      await settle(page);
      const before = await shot(page, name + '-vorher');
      await page.evaluate(() => window.__welt.setBewuchs(true));
      await settle(page);
      const after = await shot(page, name + '-nachher');
      pairs[name] = {
        vorher: { fps: Math.round(before.fps.fps), p95: +before.fps.p95.toFixed(1),
          tri: before.bewuchs.triangles, draws: before.bewuchs.draws },
        nachher: { fps: Math.round(after.fps.fps), p95: +after.fps.p95.toFixed(1),
          tri: after.bewuchs.triangles, draws: after.bewuchs.draws },
      };
    }
    // Flight 1.5 -> 8 above the meadow: same view direction, growing height.
    const flight = {};
    for (const height of [1.5, 3, 5, 8]) {
      await page.evaluate((height) => {
        const w = window.__welt;
        Object.assign(w.cam, { x: -49.6, z: -24.8, yaw: 2.2, pitch: 0.55, dist: 0.5, lift: 0 });
        w.cam.y = w.groundAt(-49.6, -24.8) + height;
        w.liveReplan();
      }, height);
      await page.waitForTimeout(4200);
      await settle(page);
      flight[height] = await shot(page, 'flug-' + String(height).replace('.', '_'));
    }
    fs.writeFileSync(path.join(OUT, 'abnahme.json'), JSON.stringify({ pairs, flight }, null, 1));
    console.log('PAARE', JSON.stringify(pairs));
    console.log('FLUG', JSON.stringify(Object.fromEntries(Object.entries(flight).map(
      ([h, v]) => [h, { tri: v.bewuchs.triangles, fps: Math.round(v.fps.fps) }]))));
  } catch (error) {
    console.error('ABBRUCH', error.message); code = 1;
  } finally { await browser.close(); }
  process.exit(code);
})();
