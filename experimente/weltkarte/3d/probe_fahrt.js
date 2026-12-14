/* Drive over the pond: camera distance 1.5 -> 8, verifying the water surface
 * stays drawn (no popping) and keeps its height (no floating above ground).
 */
const { chromium } = require('playwright');
const { writeFile } = require('node:fs/promises');
const { join } = require('node:path');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8870/';
const OUT = process.env.LLB_WELT_OUT || join(process.env.HOME, '.cache', 'llb-wasser');
const POND = [-50.4363, -28.1375];
const DISTANCES = [1.5, 2, 3, 4, 5, 6, 7, 8];

async function settle(page) {
  await page.waitForFunction(() => {
    const o = window.__welt.state.objekte;
    if (!o.pool || !o.drawn) return false;
    if (o.meshLoading || o.textureUploading) return false;
    return true;
  }, null, { timeout: 300000, polling: 250 });
  await page.waitForTimeout(1500);
}

(async () => {
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = [];
  page.on('pageerror', (e) => errors.push('PAGEERROR ' + e.message));
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push('ERROR ' + m.text());
  });
  await page.goto(BASE);
  await page.waitForFunction(() => window.__welt?.state.objekte?.pool, null, { timeout: 120000 });
  await page.waitForFunction(() => window.__welt.state.objekte.drawn > 50, null, { timeout: 120000 });
  await page.addStyleTag({ content: `
    body > header, body > .werkzeuge, body > footer { display: none !important; }
    #marker, #minimap, #marker-karte { display: none !important; }
  ` });

  const rows = [];
  for (const dist of DISTANCES) {
    await page.evaluate(({ x, z, dist }) => {
      const w = window.__welt;
      w.cam.x = x; w.cam.z = z;
      w.cam.y = w.groundAt(w.cam.x, w.cam.z);
      w.cam.pitch = 0.9; w.cam.dist = dist; w.cam.lift = 0.5;
    }, { x: POND[0], z: POND[1], dist });
    await page.waitForTimeout(1500);
    await settle(page).catch(() => {});
    const row = await page.evaluate(() => {
      const o = window.__welt.state.objekte;
      const index = o.pool.meshes.findIndex((m) => m.id === '06001394');
      let wetDrawn = 0; let wetY = null; let wetMin = Infinity; let wetMax = -Infinity;
      for (const block of o.blocks.values()) {
        for (const r of block.rows || []) {
          if (r.mesh !== index) continue;
          if (!(o.layerMask & (1 << r.kind))) continue;
          wetDrawn += 1;
          wetY = r.y;
          wetMin = Math.min(wetMin, r.y);
          wetMax = Math.max(wetMax, r.y);
        }
      }
      // terrain height at the pond anchor for the "no floating" check
      const groundY = window.__welt.groundAt(-50.4363, -28.1375);
      return { wetDrawn, wetY, wetMin, wetMax, groundY,
        drawn: o.drawn, draws: o.draws, triangles: Math.round(o.triangles) };
    });
    rows.push({ dist, ...row });
    console.log('dist', dist, JSON.stringify(row));
  }
  await writeFile(join(OUT, 'fahrt.json'), JSON.stringify({ rows, errors }, null, 1));
  if (errors.length) console.log('FEHLER ' + JSON.stringify(errors.slice(0, 8)));
  await browser.close();
})().catch((e) => { console.error('ABBRUCH', e.message); process.exit(1); });
