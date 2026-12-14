/* Before/after memory of one world build at the acceptance camera: the same
 * house, the same view, the counters the report needs. Works on the old pool
 * (format 10, no second colour) and the new one. */
const { chromium } = require('playwright');
const { join } = require('node:path');
const { homedir } = require('node:os');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8860/';
const OUT = process.env.LLB_ZWEIT_OUT || join(homedir(), '.cache', 'llb-boden-back', 'hausmaterial');
const HOUSE = (process.env.LLB_HAUS || '-51.50655,-30.12819').split(',').map(Number);

(async () => {
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  await page.goto(BASE);
  await page.waitForFunction(() => window.__welt?.state.objekte?.pool, null, { timeout: 120000 });
  await page.waitForFunction(() => window.__welt.state.objekte.drawn > 100, null, { timeout: 120000 });
  await page.waitForTimeout(25000);
  await page.addStyleTag({ content: `
    body > header, body > .werkzeuge, body > footer { display: none !important; }
    #marker, #minimap, #marker-karte { display: none !important; }
  ` });
  await page.evaluate((house) => {
    const { cam, groundAt } = window.__welt;
    cam.x = house[0]; cam.z = house[1]; cam.y = groundAt(cam.x, cam.z);
    cam.yaw = 0; cam.pitch = 0.02; cam.dist = 0.45; cam.lift = 0.04;
  }, HOUSE);
  await page.waitForTimeout(20000);
  // LLB_ZWEIT: the state the image is taken in (0 = second colour off,
  // 1.0 / 0.5 = that multiplier). Unset = the page default.
  if (process.env.LLB_ZWEIT !== undefined) {
    await page.evaluate((value) => {
      if (window.__welt.setZweiteFarbe) {
        window.__welt.setZweiteFarbe(Number(value) || 1, Number(value) > 0);
      }
    }, process.env.LLB_ZWEIT);
    await page.waitForTimeout(1500);
  }
  await page.screenshot({ path: join(OUT, 'bild-standard.png') });
  const info = await page.evaluate(() => {
    const o = window.__welt.state.objekte;
    return {
      poolFormat: o.pool.format,
      drawn: o.drawn, draws: o.draws, triangles: Math.round(o.triangles),
      meshes: o.meshes.size, blocks: o.blocks.size,
      meshBytes: o.meshBytes, textureBytes: o.textureBytes,
      zweitBytes: o.zweitBytes || 0,
      arrays: o.textureArrays.map((array) => ({ size: array.size, layers: array.layers })),
      zweitArray: o.zweitArray ? { size: o.zweitArray.size, layers: o.zweitArray.layers } : null,
      zweiteStride: (o.loc && o.loc.layer2 >= 0) ? 64 : 52,
    };
  });
  (await import('node:fs/promises')).writeFile(join(OUT, 'speicher.json'), JSON.stringify(info, null, 1));
  console.log(JSON.stringify(info));
  await browser.close();
})().catch((error) => { console.error('ABBRUCH', error.message); process.exit(1); });
