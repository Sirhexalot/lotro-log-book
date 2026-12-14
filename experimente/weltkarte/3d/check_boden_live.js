/* Live comparison of the delivered ground in the world atlas (default 8840).
 *
 * Radar is the default; the buttons keep the layer opt-in.  Every view is
 * captured twice: once without the layer (radar) and once with it (the served
 * bake).  Requires serve_welt.py on the served world folder.
 *
 *   python3 experimente/weltkarte/3d/serve_welt.py
 *   NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/check_boden_live.js
 */
const { chromium } = require('playwright');
const { mkdir } = require('node:fs/promises');
const { homedir } = require('node:os');
const { join } = require('node:path');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8840/';
const OUT = process.env.LLB_BODEN_BILDER
  || join(homedir(), '.cache', 'llb-boden-back', 'v3', 'atlas-live');

// Bree town and the field west of it where the Greenway crosses grass.
const VIEWS = [
  { name: 'bree-1.5', x: -51.22, z: -30.64, yaw: 0.35, pitch: 0.42, dist: 1.5, lift: 0 },
  { name: 'bree-3.0', x: -51.22, z: -30.64, yaw: 0.35, pitch: 0.42, dist: 3.0, lift: 0 },
  { name: 'bree-9.0', x: -51.22, z: -30.64, yaw: 0.35, pitch: 0.42, dist: 9.0, lift: 0 },
  { name: 'weg-gras-1.5', x: -53.66, z: -30.10, yaw: 0.6, pitch: 0.5, dist: 1.5, lift: 0.1 },
  { name: 'weg-gras-3.0', x: -53.66, z: -30.10, yaw: 0.6, pitch: 0.5, dist: 3.0, lift: 0.1 },
];

(async () => {
  await mkdir(OUT, { recursive: true });
  const args = (process.env.LLB_WELT_METAL ?? '1') === '1'
    ? ['--use-angle=metal', '--enable-gpu'] : ['--enable-unsafe-swiftshader'];
  const browser = await chromium.launch({ headless: true, args });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  await page.goto(BASE, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state.draws > 30, null, { timeout: 60000 });
  await page.waitForFunction(() => window.__welt.state.markers?.length > 0,
    null, { timeout: 30000 }).catch(() => {});
  await page.waitForTimeout(1500);
  const markers = await page.evaluate(() => window.__welt.state.markers.length);

  const ground = page.getByRole('button', { name: 'Materialboden testen', exact: true });
  const pressed = await ground.getAttribute('aria-pressed');
  if (pressed === 'true') await ground.click();

  async function shoot(view, label) {
    const frame = await page.evaluate(view => {
      const { state, cam, groundAt } = window.__welt;
      Object.assign(cam, { x: view.x, z: view.z, y: groundAt(view.x, view.z), ...view });
      return state.frames;
    }, view);
    await page.waitForFunction(frame => window.__welt.state.frames >= frame + 8, frame);
    await page.waitForFunction(() => {
      const { state } = window.__welt;
      return !state.tileInflight.size && !state.tileUploads.length;
    }, null, { timeout: 90000 }).catch(() => {});
    await page.waitForTimeout(500);
    const facts = await page.evaluate(() => {
      const state = window.__welt.state;
      return { ground: state.ground ? state.ground.loaded : null, draws: state.groundDraws };
    });
    await page.locator('#szene').screenshot({ path: join(OUT, `${view.name}-${label}.png`) });
    console.log(JSON.stringify({ view: view.name, label, markers, ...facts }));
  }

  for (const view of VIEWS) await shoot(view, 'radar');

  await ground.click();
  await page.waitForFunction(() => {
    const layer = window.__welt.state.ground;
    return layer?.ready !== null && layer?.ready + 300 < performance.now();
  }, null, { timeout: 60000 });
  for (const view of VIEWS) await shoot(view, 'v3');

  const stillOn = await ground.getAttribute('aria-pressed');
  await ground.click();
  const released = await page.evaluate(() => window.__welt.state.ground === null);
  console.log(JSON.stringify({ switchOn: stillOn, released,
    defaultOff: pressed === 'false' }));
  await browser.close();
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});