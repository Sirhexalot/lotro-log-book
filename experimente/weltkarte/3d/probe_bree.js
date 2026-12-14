/* Bree standard views with live ground, for before/after comparison.
 *   NODE_PATH=/opt/homebrew/lib/node_modules node probe_bree.js <prefix>
 */
const { chromium } = require('playwright');
const { mkdir } = require('node:fs/promises');
const { homedir } = require('node:os');
const { join } = require('node:path');
const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8840/';
const OUT = join(homedir(), '.cache', 'llb-boden-live', 'stufe2');
const PREFIX = process.argv[2] || 'vorher';

(async () => {
  await mkdir(OUT, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const errors = [];
  page.on('pageerror', e => errors.push(String(e)));
  page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  await page.goto(BASE, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state?.terrainReady, null, { timeout: 120000 });
  await page.evaluate(() => { window.__welt.setLive(true); });
  await page.waitForFunction(() => window.__welt?.state?.live?.blocks?.size >= 10, null, { timeout: 120000 });
  await page.waitForFunction(() => window.__welt?.state?.objekte?.firstCompleteMs > 0, null, { timeout: 120000 }).catch(() => {});
  await page.waitForTimeout(2500);

  async function place(x, z, yaw, pitch, dist, lift) {
    await page.evaluate(({ x, z, yaw, pitch, dist, lift }) => {
      const { cam, groundAt } = window.__welt;
      Object.assign(cam, { x, z, y: groundAt(x, z), yaw, pitch, dist, lift });
    }, { x, z, yaw, pitch, dist, lift });
    await page.waitForTimeout(1600);
  }
  async function shot(name) {
    await page.screenshot({ path: join(OUT, `${PREFIX}-${name}.png`) });
    const st = await page.evaluate(() => { const s = window.__welt.state; const l = window.__welt.liveStats(); return { liveOn: s.liveOn, groundOn: s.groundOn, draws: s.draws, groundDraws: s.groundDraws, blocks: l && l.blocks, liveDraws: l && l.draws, failed: l && l.failed, gpu: l && Math.round(l.gpuBytes / 1048576) }; });
    console.log(name, JSON.stringify(st));
  }

  // Bree: ground-level views at 1.5 / 3 / 8 (same camera as check_welt.js).
  for (const d of [1.5, 3, 8]) {
    await place(-51.22, -30.64, 0.35, 0.42, d, 0);
    await shot(`bree-${String(d).replace('.', '_')}`);
  }
  // Paving close-up (road in Bree town).
  await place(-51.35, -30.25, 0, 1.56, 4.4, 0);
  await shot('pflaster');
  // A spot with road and grass.
  await place(-54.1, -31.4, 0.3, 0.4, 2, 0.12);
  await shot('weg-gras');
  console.log('errors', JSON.stringify(errors.slice(0, 8)));
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
