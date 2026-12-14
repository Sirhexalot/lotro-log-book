/* Quick state dump of the world app, for a stand on any port.
 *
 *   LLB_WELT_URL=http://127.0.0.1:8848/ node experimente/weltkarte/3d/probe_state2.js
 */
const { chromium } = require('playwright');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8848/';

(async () => {
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 });
  const errors = [];
  page.on('pageerror', (e) => errors.push('pageerror: ' + e.message));
  page.on('console', (m) => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
  await page.goto(BASE);
  await page.waitForFunction(() => window.__welt?.state?.meta, null, { timeout: 60000 });
  await page.waitForTimeout(9000);
  const info = await page.evaluate(() => {
    const w = window.__welt, s = w.state, l = w.liveStats();
    return {
      region: s.region, mode: s.groundMode, liveOn: s.liveOn, terrainReady: s.terrainReady,
      missingNear: s.missingNear, live: l,
      cam: { x: w.cam.x, z: w.cam.z, dist: w.cam.dist },
      buttons: ['boden', 'liveboden', 'radar'].map((id) => {
        const b = document.getElementById(id);
        return id + ':' + (b ? (b.disabled ? 'disabled' : b.getAttribute('aria-pressed')) : 'absent');
      }),
    };
  });
  console.log(JSON.stringify(info, null, 1));
  console.log('ERRORS', JSON.stringify(errors.slice(0, 10)));
  await page.screenshot({ path: process.env.LLB_SHOT || '/tmp/welt-state.png' });
  await browser.close();
})().catch((e) => { console.error('ABBRUCH', e); process.exit(1); });
