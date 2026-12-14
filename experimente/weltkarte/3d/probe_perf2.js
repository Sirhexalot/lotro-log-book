/* Paired frame-rate check: 8840 (baseline) against 8872 (candidate), same
 * cameras, alternating runs, median and p95 with the spread over repeats.
 *
 *   node experimente/weltkarte/3d/probe_perf2.js
 */
const { chromium } = require('playwright');

const A = process.env.LLB_A || 'http://127.0.0.1:8840/';
const B = process.env.LLB_B || 'http://127.0.0.1:8872/';
const CAM = {
  x: parseFloat(process.env.X || '-50.4363'), z: parseFloat(process.env.Z || '-28.1375'),
  yaw: parseFloat(process.env.YAW || '0.4'), pitch: parseFloat(process.env.PITCH || '0.95'),
  lift: parseFloat(process.env.LIFT || '0.6'),
};
const DISTS = (process.env.DISTS || '2.5,4,8').split(',').map(Number);
const REPS = parseInt(process.env.REPS || '3', 10);

async function open(browser, url) {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 });
  page.on('pageerror', (e) => console.log('ERR', String(e)));
  await page.goto(url);
  await page.addStyleTag({ content: `
    body > header, body > .werkzeuge, body > footer { display: none !important; }
    #marker, #minimap, #marker-karte { display: none !important; }` });
  await page.waitForFunction(() => window.__welt?.state?.terrainReady, null, { timeout: 120000 });
  await page.waitForFunction(() => window.__welt?.state?.live?.blocks?.size >= 10, null, { timeout: 120000 });
  return page;
}

async function place(page, dist) {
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
}

async function measure(page) {
  return page.evaluate(() => new Promise((resolve) => {
    const deltas = []; let start; let previous;
    function frame(now) {
      start ??= now;
      if (previous !== undefined) deltas.push(now - previous);
      previous = now;
      if (now - start < 3000) requestAnimationFrame(frame);
      else {
        deltas.sort((a, b) => a - b);
        const l = window.__welt.liveStats();
        const p = (q) => deltas[Math.min(deltas.length - 1, Math.floor(deltas.length * q))];
        resolve({ fps: +(deltas.length * 1000 / (now - start)).toFixed(1),
          p50: +p(0.5).toFixed(1), p95: +p(0.95).toFixed(1),
          draws: l?.draws, tris: l?.layers });
      }
    }
    requestAnimationFrame(frame);
  }));
}

const median = (v) => { const s = [...v].sort((a, b) => a - b); return s[Math.floor(s.length / 2)]; };
const spread = (v) => (Math.max(...v) - Math.min(...v)).toFixed(1);

(async () => {
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  try {
    const pa = await open(browser, A);
    const pb = await open(browser, B);
    for (const dist of DISTS) {
      await place(pa, dist); await place(pb, dist);
      const ra = []; const rb = [];
      for (let i = 0; i < REPS; i += 1) {
        if (i % 2 === 0) { ra.push(await measure(pa)); rb.push(await measure(pb)); }
        else { rb.push(await measure(pb)); ra.push(await measure(pa)); }
      }
      const fmt = (r) => ({ fps: median(r.map((x) => x.fps)),
        p95: median(r.map((x) => x.p95)),
        fpsSpread: spread(r.map((x) => x.fps)), p95Spread: spread(r.map((x) => x.p95)),
        draws: r[0].draws, tris: r[0].tris });
      console.log('dist', dist, 'A', JSON.stringify(fmt(ra)), 'B', JSON.stringify(fmt(rb)));
    }
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });