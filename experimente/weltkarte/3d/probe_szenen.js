/* Acceptance scenes: pond (oblique), Bree town, forest block — same camera
 * each, current world (after the water-colour fix). Also records the
 * draw/triangle counters so the before/after can be compared per scene.
 */
const { chromium } = require('playwright');
const { mkdir, writeFile } = require('node:fs/promises');
const { join } = require('node:path');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8870/';
const OUT = process.env.LLB_WELT_OUT || join(process.env.HOME, '.cache', 'llb-wasser', 'bilder');
const VIEW = { width: 1440, height: 1000 };

const SCENES = [
  { name: 'teich-schraeg', target: [-50.4363, -28.1375], yaw: 0.4, pitch: 0.95, dist: 2.5, lift: 0.6 },
  { name: 'bree-stadt', target: [-51.22, -30.64], yaw: 0.35, pitch: 0.58, dist: 8, lift: 0.4 },
  { name: 'waldblock', target: [-50.42, -28.85], yaw: 0.6, pitch: 1.0, dist: 3, lift: 0.7 },
];

async function settle(page) {
  await page.waitForFunction(() => {
    const o = window.__welt.state.objekte;
    if (!o.pool || !o.drawn) return false;
    if (o.meshLoading || o.textureUploading) return false;
    if (o.textureUploads.length || o.meshWant.size || o.stageWant.size || o.stagePending.size) return false;
    return true;
  }, null, { timeout: 300000, polling: 250 });
  await page.waitForTimeout(3000);
}

(async () => {
  await mkdir(OUT, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const page = await browser.newPage({ viewport: VIEW });
  const errors = [];
  page.on('pageerror', (e) => errors.push('PAGEERROR ' + e.message));
  page.on('console', (m) => {
    if (m.type() === 'error' || m.type() === 'warning') errors.push(m.type() + ': ' + m.text());
  });
  await page.goto(BASE);
  await page.waitForFunction(() => window.__welt?.state.objekte?.pool, null, { timeout: 120000 });
  await page.waitForFunction(() => window.__welt.state.objekte.drawn > 50, null, { timeout: 120000 });
  await page.addStyleTag({ content: `
    body > header, body > .werkzeuge, body > footer { display: none !important; }
    #marker, #minimap, #marker-karte { display: none !important; }
  ` });
  const results = [];
  for (const scene of SCENES) {
    await page.evaluate(({ target, yaw, pitch, dist, lift }) => {
      const w = window.__welt;
      w.cam.x = target[0]; w.cam.z = target[1];
      w.cam.y = w.groundAt(w.cam.x, w.cam.z);
      w.cam.yaw = yaw; w.cam.pitch = pitch; w.cam.dist = dist; w.cam.lift = lift;
    }, scene);
    await page.waitForTimeout(2000);
    await settle(page).catch(() => {});
    await page.waitForTimeout(2500);
    const path = join(OUT, scene.name + '.png');
    await page.screenshot({ path });
    const frame = await page.evaluate(() => {
      const o = window.__welt.state.objekte;
      return { drawn: o.drawn, draws: o.draws, triangles: Math.round(o.triangles),
        byKind: Array.from(o.drawnByKind), meshBytes: o.meshBytes, textureBytes: o.textureBytes };
    });
    results.push({ scene: scene.name, ...frame });
    console.log(scene.name, JSON.stringify(frame));
  }
  await writeFile(join(OUT, 'szenen.json'), JSON.stringify({ results, errors }, null, 1));
  if (errors.length) console.log('FEHLER ' + JSON.stringify(errors.slice(0, 8)));
  await browser.close();
})().catch((e) => { console.error('ABBRUCH', e.message); process.exit(1); });
