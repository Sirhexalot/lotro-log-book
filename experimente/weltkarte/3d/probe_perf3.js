/* Paired frame-rate check for the ground raster work: baseline against
 * candidate, same cameras, alternating runs, median and p95 with the spread
 * over repeats. Scenes: pond (2.5/4/8), Bree town (8), forest block (3).
 *
 *   LLB_A=http://127.0.0.1:8840/ LLB_B=http://127.0.0.1:8848/ \
 *   node experimente/weltkarte/3d/probe_perf3.js
 *
 * LLB_SCENES=teich,bree,wald  LLB_REPS=3  LLB_SECONDS=3
 */
const { chromium } = require('playwright');

const A = process.env.LLB_A || 'http://127.0.0.1:8840/';
const B = process.env.LLB_B || 'http://127.0.0.1:8848/';
const REPS = parseInt(process.env.LLB_REPS || '3', 10);
const SECONDS = parseFloat(process.env.LLB_SECONDS || '3');
const SCENES = {
  teich: { target: [-50.4363, -28.1375], yaw: 0.4, pitch: 0.95, lift: 0.6, dists: [2.5, 4, 8] },
  bree: { target: [-51.22, -30.64], yaw: 0.35, pitch: 0.58, lift: 0.4, dists: [8] },
  wald: { target: [-50.42, -28.85], yaw: 0.6, pitch: 1.0, lift: 0.7, dists: [3] },
};
const WANT = (process.env.LLB_SCENES || 'teich,bree,wald').split(',');

async function open(browser, url) {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 });
  page.on('pageerror', (e) => console.log('ERR', String(e)));
  await page.goto(url);
  await page.addStyleTag({ content: `
    body > header, body > .werkzeuge, body > footer { display: none !important; }
    #marker, #minimap, #marker-karte { display: none !important; }` });
  await page.waitForFunction(() => window.__welt?.state?.meta, null, { timeout: 120000 });
  await page.waitForFunction(() => (window.__welt?.state?.live?.blocks?.size || 0) >= 10, null,
    { timeout: 180000 });
  return page;
}

async function place(page, scene, dist) {
  await page.evaluate(({ scene, dist }) => {
    const w = window.__welt;
    w.cam.x = scene.target[0]; w.cam.z = scene.target[1];
    w.cam.y = w.groundAt(w.cam.x, w.cam.z);
    w.cam.yaw = scene.yaw; w.cam.pitch = scene.pitch; w.cam.lift = scene.lift;
    w.cam.dist = dist;
    w.liveReplan();
  }, { scene, dist });
  await page.waitForFunction(() => {
    const l = window.__welt.liveStats();
    return l && l.pending === 0 && !l.layerPending && l.draws > 0
      && window.__welt.state.live.cursor >= window.__welt.state.live.wanted.length;
  }, null, { timeout: 600000 }).catch(() => console.log('platzierung unvollstaendig'));
  await page.waitForTimeout(2500);
}

async function measure(page) {
  return page.evaluate((seconds) => new Promise((resolve) => {
    const deltas = []; let start; let previous;
    function frame(now) {
      start ??= now;
      // the first 800 ms are warm-up (shader switches, block uploads)
      if (previous !== undefined && now - start > 800 && !Number.isNaN(previous)) deltas.push(now - previous);
      previous = now;
      if (now - start < seconds * 1000) requestAnimationFrame(frame);
      else {
        deltas.sort((a, b) => a - b);
        const l = window.__welt.liveStats();
        const p = (q) => deltas[Math.min(deltas.length - 1, Math.floor(deltas.length * q))];
        resolve({ fps: +(deltas.length * 1000 / (now - start)).toFixed(1),
          p50: +p(0.5).toFixed(1), p95: +p(0.95).toFixed(1),
          draws: l?.draws, tris: l?.layers, basisDraws: l?.basisDraws });
      }
    }
    requestAnimationFrame(frame);
  }), SECONDS);
}

const median = (v) => { const s = [...v].sort((a, b) => a - b); return s[Math.floor(s.length / 2)]; };
const spread = (v) => (Math.max(...v) - Math.min(...v)).toFixed(1);

(async () => {
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  try {
    const pa = await open(browser, A);
    const pb = await open(browser, B);
    for (const name of WANT) {
      const scene = SCENES[name];
      for (const dist of scene.dists) {
        await place(pa, scene, dist);
        await place(pb, scene, dist);
        const ra = []; const rb = [];
        for (let i = 0; i < REPS; i += 1) {
          if (i % 2 === 0) { ra.push(await measure(pa)); rb.push(await measure(pb)); }
          else { rb.push(await measure(pb)); ra.push(await measure(pa)); }
        }
        const fmt = (r) => ({ fps: median(r.map((x) => x.fps)),
          p95: median(r.map((x) => x.p95)),
          fpsSpread: spread(r.map((x) => x.fps)), p95Spread: spread(r.map((x) => x.p95)),
          draws: r[0].draws, tris: r[0].tris, basisDraws: r[0].basisDraws });
        console.log(name, dist, 'A', JSON.stringify(fmt(ra)), 'B', JSON.stringify(fmt(rb)));
        console.log('   einzel A', JSON.stringify(ra.map((x) => [x.fps, x.p95])));
        console.log('   einzel B', JSON.stringify(rb.map((x) => [x.fps, x.p95])));
      }
    }
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
