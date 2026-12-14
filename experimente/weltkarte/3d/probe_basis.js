/* Probe for the live ground's base matrix (package version 10).
 *
 * Takes the same camera twice: once with the base underlay, once without, and
 * measures the share of the forest block 119_120 that shows no live ground at
 * all. "No live ground" is exact, not a guess: a fragment with alpha 0 leaves
 * the radar pixel bit-identical, so live-on against live-off differs in every
 * pixel the live surface covers and in no other.
 *
 *   python3 experimente/weltkarte/3d/serve_welt.py
 *   NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/probe_basis.js
 */
const { chromium } = require('playwright');
const { mkdir, writeFile } = require('node:fs/promises');
const { homedir } = require('node:os');
const { join } = require('node:path');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8840/';
const OUT = join(homedir(), '.cache', 'llb-boden-back', 'stufe10');
const BLOCK = { key: '119_120', x: -146.8 + 120.5 * 0.8, z: -124.4 + 119.5 * 0.8 };
const NEIGHBOUR = { key: '119_119', x: -146.8 + 119.5 * 0.8, z: -124.4 + 119.5 * 0.8 };

async function settle(page) {
  // The plan stays in ``wanted`` while blocks stream in; wait until the block
  // count stops growing and nothing is in flight any more.
  await page.waitForFunction(() => {
    const l = window.__welt.liveStats();
    if (!l || !l.ready || l.pending !== 0 || l.blocks < 25) return false;
    const now = window.__settle || (window.__settle = { count: -1, at: 0, since: 0 });
    if (now.count !== l.blocks) {
      now.count = l.blocks;
      now.since = performance.now();
      return false;
    }
    return performance.now() - now.since > 1500;
  }, null, { timeout: 180000, polling: 250 });
  await page.waitForTimeout(600);
}

async function place(page, x, z, { yaw = 0.35, pitch = 0.42, dist = 1.5 } = {}) {
  await page.evaluate(({ x, z, yaw, pitch, dist }) => {
    const { cam } = window.__welt;
    cam.x = x;
    cam.z = z;
    cam.y = window.__welt.groundAt(x, z);
    cam.yaw = yaw;
    cam.pitch = pitch;
    cam.dist = dist;
    cam.lift = 0;
  }, { x, z, yaw, pitch, dist });
  await page.waitForTimeout(900);
}

/* Pixels of the canvas plus the projected quad of one block. */
async function frame(page, block) {
  return page.evaluate(({ block }) => {
    const canvas = document.getElementById('szene');
    const gl = window.__welt.state.gl;
    const w = gl.drawingBufferWidth;
    const h = gl.drawingBufferHeight;
    const copy = document.createElement('canvas');
    copy.width = w;
    copy.height = h;
    const ctx = copy.getContext('2d', { willReadFrequently: true });
    ctx.drawImage(canvas, 0, 0, w, h);
    const px = ctx.getImageData(0, 0, w, h).data;
    const mvp = window.__welt.state.lastMVP;
    // Block corners on the drawn surface, display frame -> clip -> pixels.
    const corners = [];
    for (const [dx, dz] of [[0, 0], [1, 0], [1, 1], [0, 1]]) {
      const wx = -146.8 + (block.bx + dx) * 0.8;
      const wz = -124.4 + (block.by + dz) * 0.8;
      const wy = window.__welt.groundAt(wx, wz);
      const v = [wx, wy, wz, 1];
      const c = [0, 1, 2, 3].map(r => mvp[r] * v[0] + mvp[4 + r] * v[1] + mvp[8 + r] * v[2] + mvp[12 + r] * v[3]);
      corners.push([(c[0] / c[3] * 0.5 + 0.5) * w, (1 - (c[1] / c[3] * 0.5 + 0.5)) * h]);
    }
    return { w, h, corners, pixels: Array.from(px) };
  }, { block });
}

function inside(poly, x, y) {
  let hit = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i, i += 1) {
    const [xi, yi] = poly[i];
    const [xj, yj] = poly[j];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) hit = !hit;
  }
  return hit;
}

function compare(live, radar, poly) {
  const { w, h, pixels: a } = live;
  const b = radar.pixels;
  const xs = poly.map(p => p[0]);
  const ys = poly.map(p => p[1]);
  const x0 = Math.max(0, Math.floor(Math.min(...xs)));
  const x1 = Math.min(w - 1, Math.ceil(Math.max(...xs)));
  const y0 = Math.max(0, Math.floor(Math.min(...ys)));
  const y1 = Math.min(h - 1, Math.ceil(Math.max(...ys)));
  let total = 0;
  let opaque = 0;
  let same = 0;
  for (let y = y0; y <= y1; y += 1) {
    for (let x = x0; x <= x1; x += 1) {
      if (!inside(poly, x + 0.5, y + 0.5)) continue;
      const i = 4 * (y * w + x);
      total += 1;
      if (b[i + 3] < 200) continue;
      opaque += 1;
      let changed = 0;
      for (let k = 0; k < 3; k += 1) changed = Math.max(changed, Math.abs(a[i + k] - b[i + k]));
      if (changed === 0) same += 1;
    }
  }
  return { pixels: total, opaque, unchanged: same, gapShare: opaque ? +(same / opaque).toFixed(4) : null };
}

async function shot(page, name) {
  await page.screenshot({ path: join(OUT, name) });
}

(async () => {
  await mkdir(OUT, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=metal', '--enable-gpu-rasterization'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const errors = [];
  page.on('pageerror', error => errors.push(String(error)));
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
  await page.goto(BASE, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state?.meta, null, { timeout: 60000 });
  await page.waitForFunction(() => !window.__welt.state.live?.error, null, { timeout: 60000 });
  await settle(page);

  const result = { block: BLOCK.key, neighbour: NEIGHBOUR.key, shots: {}, gap: {}, stats: {} };
  // Near view of the forest block, and the same camera on the neighbour block.
  for (const [label, target] of [['wald', BLOCK], ['nachbar', NEIGHBOUR]]) {
    const bx = label === 'wald' ? 120 : 119;
    for (const dist of [1.5, 3]) {
      await place(page, target.x, target.z, { dist });
      await settle(page);
      // radar only, v9's image (no base underlay), underlay with the coverage
      // alpha, underlay opaque.
      await page.evaluate(() => window.__welt.setLive(false));
      await page.waitForTimeout(600);
      const radar = await frame(page, { bx, by: 119 });
      await page.evaluate(() => window.__welt.setLive(true));
      await settle(page);
      await page.evaluate(() => window.__welt.setLiveBasis(false));
      await page.waitForTimeout(400);
      const withoutBasis = await frame(page, { bx, by: 119 });
      await shot(page, `basis-${label}-${dist}-ohne.png`);
      await page.evaluate(() => { window.__welt.setLiveBasisOpaque(false); window.__welt.setLiveBasis(true); });
      await page.waitForTimeout(400);
      const withBasis = await frame(page, { bx, by: 119 });
      await shot(page, `basis-${label}-${dist}-mit.png`);
      await page.evaluate(() => window.__welt.setLiveBasisOpaque(true));
      await page.waitForTimeout(400);
      const opaque = await frame(page, { bx, by: 119 });
      await shot(page, `basis-${label}-${dist}-opak.png`);
      const poly = withoutBasis.corners;
      result.gap[`${label}-${dist}`] = {
        before: compare(withoutBasis, radar, poly),
        after: compare(withBasis, radar, poly),
        opaque: compare(opaque, radar, poly),
      };
      const stats = await page.evaluate(() => window.__welt.liveStats());
      result.stats[`${label}-${dist}`] = {
        blocks: stats.blocks, draws: stats.draws, basisDraws: stats.basisDraws,
        basisCells: stats.basisCells, gpuMiB: +(stats.gpuBytes / 1048576).toFixed(1),
        gapShare: +stats.gapShare.toFixed(3),
      };
      console.log('BASIS', label, dist, JSON.stringify(result.gap[`${label}-${dist}`]),
        JSON.stringify(result.stats[`${label}-${dist}`]));
      for (const row of [radar, withoutBasis, withBasis, opaque]) delete row.pixels;
      await page.evaluate(() => { window.__welt.setLiveBasisOpaque(false); });
    }
  }
  // An overview at distance 8 for the package's own numbers.
  await place(page, -51.22, -30.64, { dist: 8 });
  await settle(page);
  await shot(page, 'basis-uebersicht-8.png');
  const stats = await page.evaluate(() => window.__welt.liveStats());
  result.stats.overview = {
    blocks: stats.blocks, draws: stats.draws, basisDraws: stats.basisDraws,
    gpuMiB: +(stats.gpuBytes / 1048576).toFixed(1),
  };
  result.errors = errors;
  await writeFile(join(OUT, 'probe-basis.json'), JSON.stringify(result, null, 1));
  console.log('BASIS PROBE', JSON.stringify(result.stats), 'errors', errors.length);
  await browser.close();
  if (errors.length) {
    console.log(errors.slice(0, 8).join('\n'));
    process.exitCode = 1;
  }
})();
