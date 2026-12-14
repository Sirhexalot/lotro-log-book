/* Pond acceptance probe: screenshots + draw/GPU counters.
 *
 * Before/after the water-colour fix, same camera on the Bree pond
 * (mesh 06001394 in block 120_120). Writes one screenshot and a JSON of the
 * object-layer counters (drawn instances, draws, triangles, GPU memory).
 *
 *   node experimente/weltkarte/3d/probe_teich_kamera.js
 */
const { chromium } = require('playwright');
const { mkdir, writeFile } = require('node:fs/promises');
const { join } = require('node:path');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8870/';
const OUT = process.env.LLB_TEICH_OUT || join(process.env.HOME, '.cache', 'llb-wasser', 'bilder');
const VIEW = { width: 1440, height: 1000 };
const POND = (process.env.LLB_TEICH || '-50.4363,-28.1375').split(',').map(Number);
// "oben/schraeg": high pitch, small distance so the 0.65-unit pond fills the frame.
const CAMERA = {
  yaw: parseFloat(process.env.LLB_TEICH_YAW || '0.4'),
  pitch: parseFloat(process.env.LLB_TEICH_PITCH || '0.95'),
  dist: parseFloat(process.env.LLB_TEICH_DIST || '2.5'),
  lift: parseFloat(process.env.LLB_TEICH_LIFT || '0.6'),
};
const NAME = process.env.LLB_TEICH_NAME || 'teich';

async function settle(page) {
  await page.waitForFunction(() => {
    const o = window.__welt.state.objekte;
    if (!o.pool || !o.drawn) return false;
    if (o.meshLoading || o.textureUploading) return false;
    if (o.textureUploads.length || o.meshWant.size || o.stageWant.size || o.stagePending.size) return false;
    return true;
  }, null, { timeout: 300000, polling: 250 });
  await page.waitForTimeout(4000);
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
  await settle(page);
  await page.addStyleTag({ content: `
    body > header, body > .werkzeuge, body > footer { display: none !important; }
    #marker, #minimap, #marker-karte { display: none !important; }
  ` });
  await page.waitForTimeout(2000);

  // Find the pond placement (mesh 06001394).
  const pond = await page.evaluate((ref) => {
    const o = window.__welt.state.objekte;
    const index = o.pool.meshes.findIndex((m) => m.id === '06001394');
    let best = null; let count = 0;
    for (const block of o.blocks.values()) {
      for (const row of block.rows || []) {
        if (row.mesh !== index) continue;
        count += 1;
        const dx = row.x - ref[0]; const dz = row.z - ref[1];
        if (!best || dx * dx + dz * dz < best.d) best = { x: row.x, z: row.z, y: row.y, d: dx * dx + dz * dz };
      }
    }
    return best && { ...best, meshIndex: index, count };
  }, POND);
  if (!pond) throw new Error('Teich 06001394 liegt nicht in den geladenen Bloecken');
  console.log('POND ' + JSON.stringify(pond));

  await page.evaluate(({ x, z, ...cam }) => {
    const w = window.__welt;
    w.cam.x = x; w.cam.z = z;
    w.cam.y = w.groundAt(w.cam.x, w.cam.z);
    w.cam.yaw = cam.yaw; w.cam.pitch = cam.pitch;
    w.cam.dist = cam.dist; w.cam.lift = cam.lift;
  }, { ...pond, ...CAMERA });
  await page.waitForTimeout(2500);
  await settle(page).catch(() => console.log('Settle-Zeitlimit (Bild trotzdem)'));
  await page.waitForTimeout(6000);

  const stats = await page.evaluate(() => {
    const o = window.__welt.state.objekte;
    const gl = window.__welt.state.gl;
    let gpu = -1;
    if (gl) {
      const ext = gl.getExtension('WEBGL_debug_renderer_info');
      // total GPU memory is not directly exposed; report the object-side bytes.
    }
    return {
      drawn: o.drawn, draws: o.draws, triangles: Math.round(o.triangles),
      drawnByKind: Array.from(o.drawnByKind),
      meshBytes: o.meshBytes, textureBytes: o.textureBytes,
      textureReady: o.textureReady,
      arrays: o.textureArrays.map((a) => ({ size: a.size, layers: a.layers })),
    };
  });

  const path = join(OUT, NAME + '.png');
  await page.screenshot({ path });
  await writeFile(join(OUT, NAME + '.json'), JSON.stringify({ pond, stats, errors }, null, 1));
  console.log('STATS ' + JSON.stringify(stats));
  if (errors.length) console.log('FEHLER ' + JSON.stringify(errors.slice(0, 10)));
  await browser.close();
})().catch((e) => { console.error('ABBRUCH', e.message); process.exit(1); });
