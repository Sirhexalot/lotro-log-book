/* Quick probe: live ground state, layer table, top-down screenshots.
 * Requires serve_welt.py on 8840.
 *   NODE_PATH=/opt/homebrew/lib/node_modules node probe_uv.js
 */
const { chromium } = require('playwright');
const { mkdir } = require('node:fs/promises');
const { homedir } = require('node:os');
const { join } = require('node:path');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8840/';
const OUT = process.env.LLB_PROBE_OUT || join(homedir(), '.cache', 'llb-boden-live', 'stufe2');

(async () => {
  await mkdir(OUT, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  await page.goto(BASE, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state?.terrainReady, null, { timeout: 120000 });
  await page.evaluate(() => window.__welt.setLive(true));
  await page.waitForFunction(() => window.__welt?.state?.live?.blocks?.size >= 8, null, { timeout: 120000 });
  await page.waitForTimeout(1500);
  const stats = await page.evaluate(() => window.__welt.liveStats());
  console.log('liveStats', JSON.stringify(stats, null, 1));

  // Dump the layer table of the block under a grass coordinate.
  const dump = await page.evaluate(() => {
    const { state } = window.__welt;
    const live = state.live;
    const mats = live.manifest.materialien;
    const rows = [];
    for (const entry of live.blocks.values()) {
      rows.push({ key: entry.key, x: entry.x, z: entry.z, layers: entry.layers.map(l => ({
        m: l.m, name: mats[String(l.m)]?.name, u: l.u, v: l.v, rot: +(l.rot).toFixed(3), axis: l.axis, c: l.c,
      })) });
    }
    return rows;
  });
  console.log('blocks', JSON.stringify(dump.slice(0, 12), null, 1));

  // Top-down over a grass block: x=118, y=112 -> display centre.
  const BLOCK = 0.8, ORIGIN = [-146.8, -124.4];
  const shots = [
    { name: 'grass-112-118', bx: 118, by: 112, dist: 2, pitch: 1.5 },
    { name: 'grass-113-118', bx: 118, by: 113, dist: 2, pitch: 1.5 },
    { name: 'bree-town', bx: 119, by: 117, dist: 3, pitch: 1.45 },
  ];
  for (const s of shots) {
    const x = ORIGIN[0] + (s.bx + 0.5) * BLOCK;
    const z = ORIGIN[1] + (s.by + 0.5) * BLOCK;
    await page.evaluate(({ x, z, dist, pitch }) => {
      const { cam } = window.__welt;
      cam.x = x; cam.z = z; cam.y = window.__welt.groundAt(x, z);
      cam.dist = dist; cam.pitch = pitch; cam.yaw = 0; cam.lift = 0;
    }, { x, z, dist: s.dist, pitch: s.pitch });
    await page.waitForTimeout(800);
    await page.screenshot({ path: join(OUT, s.name + '.png') });
    console.log('shot', s.name, x.toFixed(3), z.toFixed(3));
  }
  console.log('errors', JSON.stringify(errors.slice(0, 10), null, 1));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
