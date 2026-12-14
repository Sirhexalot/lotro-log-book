/* Cold start per region: time to a usable object picture, bytes fetched, and
 * whether the later stages kept the picture without a hole.
 *
 * Opens a fresh browser context per region with `?region=<n>` so every number
 * starts at the navigation, then jumps to the region's spot from ziele.json and
 * measures the time and bytes until the object layer is complete.
 *
 *   python3 experimente/weltkarte/3d/serve_welt.py
 *   NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/probe_kaltstart.js
 */
const { chromium } = require('playwright');
const { mkdir, writeFile, readFile } = require('node:fs/promises');
const { homedir } = require('node:os');
const { join } = require('node:path');

const BASE = process.env.LLB_PROBE_BASE || process.env.LLB_WELT_URL || 'http://127.0.0.1:8840/';
const LABEL = process.env.LLB_PROBE_LABEL || 'umbau';
const OUT = process.env.LLB_PROBE_OUT
  || join(homedir(), '.cache', 'llb-objekte', 'umbau', 'bilder');
const ZIELE = join(homedir(), '.cache', 'llb-objekte', 'umbau', 'ziele.json');
const REGIONEN = (process.env.LLB_PROBE_REGIONEN || '1,2,3,4,5,6,14').split(',').map(Number);

function bytesOf(url) {
  if (url.includes('/objekte/pool.json')) return 'pool';
  if (url.includes('/objekte/r')) return 'blocks';
  if (url.includes('/objekte/meshes/')) return 'meshes';
  if (url.includes('/objekte/texturen/')) return 'textures';
  return null;
}

(async () => {
  await mkdir(OUT, { recursive: true });
  const ziele = JSON.parse(await readFile(ZIELE, 'utf8'));
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const rows = {};
  for (const region of REGIONEN) {
    const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', (error) => errors.push(String(error)));
    page.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()); });
    const bytes = { pool: 0, blocks: 0, meshes: 0, textures: 0, count: {} };
    page.on('response', async (response) => {
      const kind = bytesOf(response.url());
      if (!kind) return;
      bytes.count[kind] = (bytes.count[kind] || 0) + 1;
      const length = Number(response.headers()['content-length']);
      if (Number.isFinite(length) && length > 0) bytes[kind] += length;
    });
    await page.goto(BASE + '?region=' + region, { waitUntil: 'load' });
    await page.waitForFunction(() => window.__welt?.state?.meta, null, { timeout: 60000 });
    // First usable picture: the object layer has drawn instances.
    const first = await page.waitForFunction(() => {
      const o = window.__welt.state.objekte;
      return o.pool && o.drawn > 0 ? performance.now() : false;
    }, null, { timeout: 180000 }).then((handle) => handle.jsonValue()).catch(() => null);
    const firstBytes = { ...bytes, count: { ...bytes.count } };
    const spot = (ziele[String(region)]?.spots || [])[0];
    if (spot) {
      await page.evaluate((spot) => {
        const { cam } = window.__welt;
        cam.x = spot.x; cam.z = spot.z;
        cam.y = window.__welt.groundAt(cam.x, cam.z);
        cam.yaw = 0.35; cam.pitch = 0.42; cam.dist = 3; cam.lift = 0;
      }, spot);
      await page.evaluate(() => window.__welt.liveReplan?.());
    }
    // Complete: no block, mesh, stage or texture in flight, and drawn equal to
    // the collected instances (a hole would show as drawn < collected).
    const completeAt = await page.waitForFunction(() => {
      const o = window.__welt.state.objekte;
      const l = window.__welt.liveStats();
      if (!l || !l.ready || l.pending !== 0) return false;
      if (o.blockLoading || o.meshLoading || o.stageLoading || o.textureUploading) return false;
      if (o.meshWant.size || o.stageWant.size || o.textureUploads.length || o.stagePending.size) return false;
      let sum = 0;
      for (const batch of o.batches.values()) {
        if (!batch.levels) continue;
        for (const slot of batch.levels) if (slot) sum += slot.count;
      }
      if (!o.drawn || o.drawn !== sum) return false;
      const now = window.__ready || (window.__ready = { key: '', since: 0 });
      const key = o.drawn + ':' + o.blocks.size;
      if (now.key !== key) { now.key = key; now.since = performance.now(); return false; }
      return performance.now() - now.since > 2500 ? performance.now() : false;
    }, null, { timeout: 240000 }).then((handle) => handle.jsonValue()).catch(() => null);
    const stats = await page.evaluate(() => {
      const o = window.__welt.state.objekte;
      return { region: window.__welt.state.region, drawn: o.drawn, draws: o.draws,
        triangles: Math.round(o.triangles), meshes: o.meshes.size, blocks: o.blocks.size,
        meshBytes: o.meshBytes, textureBytes: o.textureBytes,
        poolLoads: o.poolLoads, meshRequests: o.meshRequests };
    });
    rows[region] = {
      firstMs: first === null ? null : Math.round(first),
      completeMs: completeAt === null ? null : Math.round(completeAt),
      firstBytes: { pool: firstBytes.pool, mesh: firstBytes.meshes, texture: firstBytes.textures,
        blocks: firstBytes.blocks, count: firstBytes.count },
      bytes: { pool: bytes.pool, meshes: bytes.meshes, textures: bytes.textures,
        blocks: bytes.blocks, count: bytes.count },
      stats, errors,
    };
    await page.screenshot({ path: join(OUT, `kalt-${LABEL}-r${region}.png`) });
    console.log('KALT', LABEL, 'r' + region, JSON.stringify(rows[region]));
    await context.close();
  }
  await writeFile(join(OUT, `probe-kaltstart-${LABEL}.json`), JSON.stringify(rows, null, 1));
  await browser.close();
})();
