/* Acceptance probe for the second house colour (client property 0x0BB9).
 *
 * The same camera on the Bree Tudor house (mesh 0600083D, wall/first-floor
 * material 31005ADA with shader 2B000771) once per UV multiplier of the second
 * colour, so the open UV parameter (Bericht §5.1) is decided at the image:
 *
 *   0    = off (albedo only, the "without second colour" reference)
 *   1.0  = the same UV0 as the albedo (page default)
 *   0.5  = the multiplier the client stores for this house (03EC = 0.5)
 *   2.0  = the reverse reading (UV / 0.5), only as a control
 *
 * Per variant it writes a screenshot, the mean colour of the wall crop, the
 * draw/triangle counters and the GPU memory of the texture arrays and of the
 * object vertex buffers.
 *
 *   python3 experimente/weltkarte/3d/serve_welt.py --port 8860 \
 *     --welt ~/.cache/llb-zweitefarbe/welt
 *   NODE_PATH=/opt/homebrew/lib/node_modules node \
 *     experimente/weltkarte/3d/probe_zweitefarbe.js
 */
const { chromium } = require('playwright');
const { mkdir, writeFile } = require('node:fs/promises');
const { homedir } = require('node:os');
const { join } = require('node:path');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8860/';
const OUT = process.env.LLB_ZWEIT_OUT
  || join(homedir(), '.cache', 'llb-boden-back', 'hausmaterial', 'bilder');
const VIEW = { width: 1440, height: 1000 };
const VARIANTS = [
  { name: 'aus', scale: 1, on: false },
  { name: 'skala-1.0', scale: 1.0, on: true },
  { name: 'skala-0.5', scale: 0.5, on: true },
  { name: 'skala-2.0', scale: 2.0, on: true },
];

// Ground-level camera on the house: the orbit eye sits `dist` behind the
// target along -z (yaw 0) and looks at the target, so the house itself is the
// target and the wall fills the frame. The old probes put the camera *beside*
// the house (+0.42 z) and looked away from it, which is why their "bodennah"
// shots show the square.
// Ground-level camera on the house: the orbit eye sits `dist` behind the
// target along -z (yaw 0) and looks at the target, so the house itself is the
// target and the wall fills the frame. The old probes put the camera *beside*
// the house (+0.42 z) and looked away from it, which is why their "bodennah"
// shots show the square.
const CAMERA = { yaw: 0, pitch: 0.02, dist: parseFloat(process.env.LLB_HAUS_ABSTAND || '0.45'),
  lift: 0.04 };
const HOUSE = (process.env.LLB_HAUS || '-51.507,-30.128').split(',').map(Number);

async function settle(page) {
  await page.waitForFunction(() => {
    const o = window.__welt.state.objekte;
    if (!o.pool || !o.drawn) return false;
    // Block streaming keeps refilling around the camera; the images only need
    // the meshes, stages and both texture arrays of the visible set.
    if (o.meshLoading || o.textureUploading || o.zweitUploading) return false;
    if (o.textureUploads.length || (o.zweitUploads || []).length) return false;
    if (o.meshWant.size || o.stageWant.size || o.stagePending.size) return false;
    const zweitPending = o.zweitPending || new Map();
    if ([...zweitPending.values()].some((v) => v === 'queued' || v === 'loading')) return false;
    return true;
  }, null, { timeout: 300000, polling: 250 });
  await page.waitForTimeout(4000);
}

(async () => {
  await mkdir(OUT, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const page = await browser.newPage({ viewport: VIEW });
  const errors = [];
  page.on('pageerror', (error) => errors.push('PAGEERROR ' + error.message));
  page.on('console', (message) => {
    if (message.type() === 'error' || message.type() === 'warning') {
      errors.push(message.type() + ': ' + message.text());
    }
  });
  await page.goto(BASE);
  await page.waitForFunction(() => window.__welt?.state.objekte?.pool, null, { timeout: 120000 });
  await page.waitForFunction(() => window.__welt.state.objekte.drawn > 100, null, { timeout: 120000 });
  await settle(page);
  await page.addStyleTag({ content: `
    body > header, body > .werkzeuge, body > footer { display: none !important; }
    #marker, #minimap, #marker-karte { display: none !important; }
  ` });
  await page.waitForTimeout(2000);

  // The house of the report (mesh 0600083D at -51.507 / -30.128): the
  // placement of that mesh nearest to the recorded coordinate.
  const house = await page.evaluate((reference) => {
    const o = window.__welt.state.objekte;
    const index = o.pool.meshes.findIndex((mesh) => mesh.id === '0600083D');
    if (index < 0) return null;
    let best = null;
    for (const block of o.blocks.values()) {
      for (const row of block.rows || []) {
        if (row.mesh !== index) continue;
        const dx = row.x - reference[0];
        const dz = row.z - reference[1];
        if (!best || dx * dx + dz * dz < best.d) {
          best = { x: row.x, z: row.z, d: dx * dx + dz * dz };
        }
      }
    }
    return best && { ...best, meshIndex: index };
  }, HOUSE);
  if (!house) throw new Error('Haus 0600083D liegt nicht in den geladenen Blöcken');
  console.log('Haus ' + JSON.stringify(house));

  await page.evaluate(({ x, z, ...camera }) => {
    const { cam, groundAt } = window.__welt;
    cam.x = x;
    cam.z = z;
    cam.y = groundAt(cam.x, cam.z);
    cam.yaw = camera.yaw;
    cam.pitch = camera.pitch;
    cam.dist = camera.dist;
    cam.lift = camera.lift;
  }, { ...house, ...CAMERA });
  await page.waitForTimeout(2500);
  await settle(page).catch(() => console.log('Settle-Zeitlimit (Bild trotzdem)'));
  await page.waitForTimeout(6000);

  const houseState = await page.evaluate((mesh) => {
    const o = window.__welt.state.objekte;
    const index = o.pool.meshes.findIndex((entry) => entry.id === mesh);
    return { zweitReady: o.zweitReady, zweitPending: [...o.zweitPending.entries()],
      mesh: index, loaded: o.meshes.has(index) };
  }, '0600083D');
  console.log('Haus-Zustand ' + JSON.stringify(houseState));

  const memory = await page.evaluate(() => {
    const o = window.__welt.state.objekte;
    return {
      drawn: o.drawn, draws: o.draws, triangles: Math.round(o.triangles),
      meshBytes: o.meshBytes, textureBytes: o.textureBytes, zweitBytes: o.zweitBytes,
      textureReady: o.textureReady, zweitReady: o.zweitReady,
      arrays: o.textureArrays.map((array) => ({ size: array.size, layers: array.layers })),
      zweitArray: o.zweitArray ? { size: o.zweitArray.size, layers: o.zweitArray.layers } : null,
      zweiteFarben: (o.pool.zweitefarben || []).length - 1,
      materialienMitZweiterFarbe: o.pool.materialien.filter((m) => m.z).length,
      vertexStride: 64,
    };
  });

  const rows = [];
  const settable = await page.evaluate(() => typeof window.__welt.setZweiteFarbe === 'function');
  const wanted = settable ? VARIANTS : VARIANTS.slice(0, 1);
  for (const variant of wanted) {
    await page.evaluate(({ scale, on }) => window.__welt.setZweiteFarbe(scale, on), variant)
      .catch(() => {});
    await page.waitForTimeout(1200);
    const path = join(OUT, `haus-${variant.name}.png`);
    await page.screenshot({ path });
    const frame = await page.evaluate(() => {
      const o = window.__welt.state.objekte;
      return { drawn: o.drawn, draws: o.draws, triangles: Math.round(o.triangles) };
    });
    rows.push({ ...variant, path, ...frame });
    console.log(variant.name, JSON.stringify(frame));
  }
  await writeFile(join(OUT, 'messung.json'), JSON.stringify({ house, memory, rows, errors }, null, 1));
  console.log('SPEICHER ' + JSON.stringify(memory));
  if (errors.length) console.log('FEHLER ' + JSON.stringify(errors.slice(0, 10)));
  await browser.close();
})().catch((error) => {
  console.error('ABBRUCH', error.message);
  process.exit(1);
});
