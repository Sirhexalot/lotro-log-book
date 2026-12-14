/* Isolate the checkerboard: same camera, shadow on vs off. */
const { chromium } = require('playwright');
const { mkdir } = require('node:fs/promises');
const { homedir } = require('node:os');
const { join } = require('node:path');
const OUT = join(homedir(), '.cache', 'llb-boden-live', 'stufe2');
(async () => {
  await mkdir(OUT, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => console.log('ERR', String(e)));
  await page.goto('http://127.0.0.1:8840/', { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state?.terrainReady, null, { timeout: 120000 });
  await page.evaluate(() => window.__welt.setLive(true));
  await page.waitForFunction(() => window.__welt?.state?.live?.blocks?.size >= 10, null, { timeout: 120000 });
  await page.waitForTimeout(2000);
  async function place(x, z, yaw, pitch, dist, lift) {
    await page.evaluate(({ x, z, yaw, pitch, dist, lift }) => { const { cam, groundAt } = window.__welt; Object.assign(cam, { x, z, y: groundAt(x, z), yaw, pitch, dist, lift }); }, { x, z, yaw, pitch, dist, lift });
    await page.waitForTimeout(1200);
  }
  await place(-51.35, -30.25, 0, 1.56, 4.4, 0);
  await page.screenshot({ path: join(OUT, 'iso-shadow-on.png') });
  await page.evaluate(() => { window.__welt.state.shadow.on = false; window.__welt.state.shadow.rev += 1; window.__welt.state.shadow.dirty = true; });
  await page.waitForTimeout(1500);
  await page.screenshot({ path: join(OUT, 'iso-shadow-off.png') });
  // Also: disable the objects entirely (shadow needs objects)
  await page.evaluate(() => { window.__welt.state.objekte.layerMask = 0; });
  await page.waitForTimeout(1200);
  await page.screenshot({ path: join(OUT, 'iso-obj-off.png') });
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
