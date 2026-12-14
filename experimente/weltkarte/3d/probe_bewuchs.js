/* Bewuchs acceptance probe: one camera, before/after, paired counters.
 *
 *   LLB_BEWUCHS_URL=http://127.0.0.1:8870/ LLB_NAME=wiese node experimente/weltkarte/3d/probe_bewuchs.js
 *
 * Writes PNG + JSON into ~/.cache/llb-boden-back/bewuchs-bau/bilder and prints
 * the paired frame time, p95, draws and triangles for bewuchs on/off.
 */
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');

const BASE = process.env.LLB_BEWUCHS_URL || 'http://127.0.0.1:8870/';
const OUT = process.env.LLB_BEWUCHS_OUT || path.join(process.env.HOME, '.cache', 'llb-boden-back', 'bewuchs-bau', 'bilder');
const NAME = process.env.LLB_NAME || 'wiese';
const CAM = {
  x: parseFloat(process.env.X || '-50.44'),
  z: parseFloat(process.env.Z || '-28.14'),
  yaw: parseFloat(process.env.YAW || '0.4'),
  pitch: parseFloat(process.env.PITCH || '0.72'),
  dist: parseFloat(process.env.DIST || '2.2'),
  lift: parseFloat(process.env.LIFT || '1.0'),
};
const QUERY = process.env.LLB_QUERY || '';
const ALPHA = process.env.ALPHA || '';

async function settle(page) {
  await page.waitForFunction(() => {
    const w = window.__welt; const s = w?.state;
    if (!s?.terrainReady || s.missingNear) return false;
    const l = w.liveStats();
    const b = w.bewuchsStats();
    return l && l.ready && l.draws > 0 && !l.pending && !l.layerPending
      && b && (b.ready || b.error) && s.live.cursor >= s.live.wanted.length;
  }, null, { timeout: 240000, polling: 200 });
  await page.waitForTimeout(1800);
}

async function measure(page) {
  return page.evaluate(() => new Promise((resolve) => {
    const frames = [];
    let last = performance.now();
    const step = () => {
      const now = performance.now();
      frames.push(now - last);
      last = now;
      if (frames.length < 120) requestAnimationFrame(step);
      else {
        const sorted = frames.slice().sort((a, b) => a - b);
        const mean = frames.reduce((a, b) => a + b, 0) / frames.length;
        resolve({
          fps: 1000 / mean,
          ms: mean,
          p95: sorted[Math.floor(sorted.length * 0.95)],
          max: sorted[sorted.length - 1],
        });
      }
    };
    requestAnimationFrame(step);
  }));
}

async function shot(page, name) {
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
  await page.locator('#szene').screenshot({ path: path.join(OUT, name + '.png') });
  const info = await page.evaluate(() => {
    const w = window.__welt; const s = w.state; const o = s.objekte; const b = w.bewuchsStats();
    return {
      cam: { ...w.cam }, width: s.gl.canvas.width, height: s.gl.canvas.height,
      live: w.liveStats(), objectDraws: o.draws,
      objectTriangles: Math.round(o.triangles), bewuchs: b,
      terrainDraws: s.draws,
    };
  });
  const fps = await measure(page);
  fs.writeFileSync(path.join(OUT, name + '.json'), JSON.stringify({ ...info, fps }, null, 1));
  console.log(name, JSON.stringify({
    bew: info.bewuchs, fps: Math.round(fps.fps), ms: +fps.ms.toFixed(1),
    p95: +fps.p95.toFixed(1), liveDraws: info.live?.draws,
    liveTris: info.live?.layers, objDraws: info.objectDraws,
    objTris: info.objectTriangles,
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
    await page.goto(BASE + QUERY);
    await page.addStyleTag({ content: `
      body > header, body > .werkzeuge, body > footer { display: none !important; }
      #marker, #minimap, #marker-karte { display: none !important; }
      #buehne { background: #000; }` });
    await page.waitForFunction(() => window.__welt?.state?.terrainReady, null, { timeout: 180000 });
    await page.evaluate((cam) => {
      const w = window.__welt;
      Object.assign(w.cam, cam);
      w.cam.y = w.groundAt(cam.x, cam.z);
      w.liveReplan();
    }, CAM);
    await settle(page);
    await page.evaluate(() => window.__welt.setBewuchs(false));
    await settle(page);
    const before = await shot(page, NAME + '-vorher');
    await page.evaluate(() => window.__welt.setBewuchs(true));
    await settle(page);
    const after = await shot(page, NAME + '-nachher');
    console.log('PAAR', JSON.stringify({
      vorher: { fps: Math.round(before.fps.fps), p95: +before.fps.p95.toFixed(1),
        tri: before.bewuchs?.triangles, draws: before.bewuchs?.draws },
      nachher: { fps: Math.round(after.fps.fps), p95: +after.fps.p95.toFixed(1),
        tri: after.bewuchs?.triangles, draws: after.bewuchs?.draws },
    }));
  } catch (error) {
    console.error('ABBRUCH', error.message); code = 1;
  } finally { await browser.close(); }
  process.exit(code);
})();
