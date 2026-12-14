/* Live ground cost: static camera, frame deltas, draw counts. */
const { chromium } = require('playwright');
const { homedir } = require('node:os');
const { join } = require('node:path');
(async () => {
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => console.log('ERR', String(e)));
  await page.goto('http://127.0.0.1:8840/', { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state?.terrainReady, null, { timeout: 120000 });
  await page.waitForFunction(() => window.__welt?.state?.live?.blocks?.size >= 10, null, { timeout: 120000 });
  await page.waitForTimeout(2500);
  async function place(x, z, yaw, pitch, dist) {
    await page.evaluate(({ x, z, yaw, pitch, dist }) => { const { cam, groundAt } = window.__welt; Object.assign(cam, { x, z, y: groundAt(x, z), yaw, pitch, dist, lift: 0 }); }, { x, z, yaw, pitch, dist });
    await page.waitForFunction(() => { const l = window.__welt.liveStats(); return l && l.pending === 0 && l.wanted === 0; }, null, { timeout: 60000 }).catch(() => {});
    await page.waitForTimeout(2500);
  }
  async function measure(label) {
    const r = await page.evaluate(() => new Promise(resolve => {
      const deltas = []; let start, previous;
      function frame(now) {
        start ??= now;
        if (previous !== undefined) deltas.push(now - previous);
        previous = now;
        if (now - start < 3000) requestAnimationFrame(frame);
        else {
          deltas.sort((a, b) => a - b);
          const l = window.__welt.liveStats();
          resolve({ fps: +(deltas.length * 1000 / (now - start)).toFixed(1),
            p50: +deltas[Math.floor(deltas.length / 2)].toFixed(1),
            p95: +deltas[Math.ceil(deltas.length * 0.95) - 1].toFixed(1),
            blocks: l ? l.blocks : 0, draws: l ? l.draws : 0, tris: l ? l.layers : 0,
            gpuMiB: l ? +(l.gpuBytes / 1048576).toFixed(1) : 0 });
        }
      }
      requestAnimationFrame(frame);
    }));
    console.log(label, JSON.stringify(r));
  }
  for (const d of [1.5, 3, 8]) { await place(-51.22, -30.64, 0.35, 0.42, d); await measure('live-' + d); }
  await page.evaluate(() => window.__welt.setLive(false));
  await place(-51.22, -30.64, 0.35, 0.42, 8); await measure('radar-8');
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
