/* Camera contact sheet on the Bree Tudor house: which yaw/dist/pitch shows the
 * wall? One screenshot per variant, plus a montage is left to the caller. */
const { chromium } = require('playwright');
const { join } = require('node:path');
const { homedir } = require('node:os');
const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8860/';
const OUT = join(homedir(), '.cache', 'llb-zweitefarbe', 'kamera');
const HOUSE = (process.env.LLB_HAUS || '-51.50655,-30.12819').split(',').map(Number);
const VARIANTS = [
  { name: 'c-y0-d0.45', yaw: 0, dist: 0.45, pitch: 0.02 },
  { name: 'c-y1.57-d0.45', yaw: 1.57, dist: 0.45, pitch: 0.02 },
  { name: 'c-y3.14-d0.45', yaw: 3.14, dist: 0.45, pitch: 0.02 },
  { name: 'c-y-1.57-d0.45', yaw: -1.57, dist: 0.45, pitch: 0.02 },
];

(async () => {
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const page = await browser.newPage({ viewport: { width: 1000, height: 700 } });
  await page.goto(BASE);
  await page.waitForFunction(() => window.__welt?.state.objekte?.pool, null, { timeout: 120000 });
  await page.waitForFunction(() => window.__welt.state.objekte.drawn > 100, null, { timeout: 120000 });
  await page.waitForTimeout(25000);
  await page.addStyleTag({ content: `
    body > header, body > .werkzeuge, body > footer { display: none !important; }
    #marker, #minimap, #marker-karte { display: none !important; }
  ` });
  await page.waitForTimeout(2000);
  await page.evaluate((house) => {
    const { cam, groundAt } = window.__welt;
    cam.x = house[0]; cam.z = house[1];
    cam.y = groundAt(cam.x, cam.z);
  }, HOUSE);
  for (const variant of VARIANTS) {
    await page.evaluate((v) => {
      const { cam } = window.__welt;
      cam.yaw = v.yaw; cam.pitch = v.pitch; cam.dist = v.dist; cam.lift = 0.04;
    }, variant);
    await page.waitForTimeout(3500);
    await page.screenshot({ path: join(OUT, variant.name + '.png') });
    console.log(variant.name);
  }
  await browser.close();
})().catch((error) => { console.error('ABBRUCH', error.message); process.exit(1); });
