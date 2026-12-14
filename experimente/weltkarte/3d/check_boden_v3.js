/* Atlas comparison pair for the baked ground: three game units, ground layer on.
 *
 * Files only, no code change: the served folder has to hold the v2 or the v3
 * ground blocks in welt/boden/r1 when this runs.
 *
 *   python3 experimente/weltkarte/3d/serve_welt.py
 *   NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/check_boden_v3.js v2
 */
const { chromium } = require('playwright');
const { join } = require('node:path');
const { homedir } = require('node:os');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8840/';
const LABEL = process.argv[2] || 'v2';
const OUT = process.env.LLB_BODEN_BILDER
  || join(homedir(), '.cache', 'llb-boden-back', 'v3', 'belege');

(async () => {
  const args = (process.env.LLB_WELT_METAL ?? '1') === '1'
    ? ['--use-angle=metal', '--enable-gpu'] : ['--enable-unsafe-swiftshader'];
  const browser = await chromium.launch({ headless: true, args });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  await page.goto(BASE, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state.draws > 30, null, { timeout: 60000 });
  await page.waitForFunction(() => {
    const { state } = window.__welt;
    return state.leafKeys.every(key => state.drawnMap.has(key));
  }, null, { timeout: 90000 }).catch(() => {});

  // Marker rows stream in per region; a fixed wait keeps both runs of the
  // comparison pair on the same marker state.
  await page.waitForFunction(() => window.__welt.state.markers?.length > 0,
    null, { timeout: 30000 }).catch(() => {});
  await page.waitForTimeout(1500);
  const markerCount = await page.evaluate(() => window.__welt.state.markers.length);
  const ground = page.getByRole('button', { name: 'Materialboden testen', exact: true });
  const pressed = await ground.getAttribute('aria-pressed');
  if (pressed !== 'true') await ground.click();
  await page.waitForFunction(() => {
    const layer = window.__welt.state.ground;
    return layer?.ready !== null && layer?.ready + 300 < performance.now();
  }, null, { timeout: 60000 });

  for (const [name, view] of [['3e', { yaw: 0.35, pitch: 0.95, dist: 3, lift: 0 }],
    ['3e-schraeg', { yaw: 0.6, pitch: 0.5, dist: 3, lift: 0.2 }]]) {
    const frame = await page.evaluate(view => {
      const { state, cam, groundAt } = window.__welt;
      // Open grass south of Bree: the annotated ground window of block 117_119.
      const x = -53.66;
      const z = -30.10;
      Object.assign(cam, { x, z, y: groundAt(x, z), ...view });
      return state.frames;
    }, view);
    await page.waitForFunction(frame => window.__welt.state.frames >= frame + 8, frame);
    await page.waitForFunction(() => {
      const { state } = window.__welt;
      return !state.tileInflight.size && !state.tileUploads.length;
    }, null, { timeout: 90000 }).catch(() => {});
    await page.waitForTimeout(400);
    const path = join(OUT, `atlas-${name}-${LABEL}.png`);
    await page.locator('#szene').screenshot({ path });
    const facts = await page.evaluate(() => {
      const layer = window.__welt.state.ground;
      const meta = window.__welt.state.meta.ground?.[1];
      return { loaded: layer?.loaded, blocks: meta?.blocks.length, size: layer?.size,
        draws: window.__welt.state.groundDraws };
    });
    console.log(JSON.stringify({ label: LABEL, view: name, path, markers: markerCount, ...facts }));
  }
  await browser.close();
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});