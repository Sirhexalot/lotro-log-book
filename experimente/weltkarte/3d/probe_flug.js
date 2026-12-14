/* Fly-in from distance 8 to 1.5: six halts with one image each plus the draw,
 * GPU and hole numbers, and a fine path at distance 4 that looks for a jump.
 *
 * "Fly in" here means the camera target moves toward Bree while the orbit
 * distance shrinks, so blocks really cross the tier boundaries (a pure zoom
 * leaves the tiers untouched, because they are measured from the target).
 *
 *   python3 experimente/weltkarte/3d/serve_welt.py
 *   NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/probe_flug.js
 */
const { chromium } = require('playwright');
const { mkdir, writeFile } = require('node:fs/promises');
const { homedir } = require('node:os');
const { join } = require('node:path');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8840/';
const OUT = process.env.LLB_WELT_BILDER || join(homedir(), '.cache', 'llb-boden-back', 'stufe13');
const START = [-53.4, -33.6];
const END = [-49.6, -27.0];
const HALTS = [8.0, 6.5, 5.2, 4.0, 3.0, 1.5];

async function settle(page) {
  await page.waitForFunction(() => {
    const l = window.__welt.liveStats();
    if (!l || !l.ready || l.pending !== 0 || l.blocks < 20) return false;
    if ('farReady' in l && !l.farReady && l.farDraws > 0) return false;
    if (l.layerPending) return false;
    const now = window.__settle || (window.__settle = { count: -1, since: 0 });
    if (now.count !== l.blocks) {
      now.count = l.blocks;
      now.since = performance.now();
      return false;
    }
    return performance.now() - now.since > 1200;
  }, null, { timeout: 240000, polling: 250 });
  await page.waitForTimeout(500);
}

// Ground pixels without any ground behind them (alpha 0) would be a hole; the
// sky above the horizon is not counted.
async function canvasStats(page) {
  return page.evaluate(() => {
    const gl = window.__welt.state.gl;
    const canvas = document.getElementById('szene');
    const w = gl.drawingBufferWidth;
    const h = gl.drawingBufferHeight;
    const copy = document.createElement('canvas');
    copy.width = w; copy.height = h;
    const ctx = copy.getContext('2d', { willReadFrequently: true });
    ctx.drawImage(canvas, 0, 0, w, h);
    const px = ctx.getImageData(0, 0, w, h).data;
    let open = 0;
    let dark = 0;
    let total = 0;
    let lum = 0;
    for (let y = Math.floor(h * 0.45); y < h * 0.95; y += 3) {
      for (let x = 60; x < w - 60; x += 3) {
        const i = 4 * (y * w + x);
        total += 1;
        if (px[i + 3] < 200) open += 1;
        if (px[i] < 12 && px[i + 1] < 12 && px[i + 2] < 12) dark += 1;
        lum += 0.299 * px[i] + 0.587 * px[i + 1] + 0.114 * px[i + 2];
      }
    }
    return {
      openShare: +(open / total).toFixed(4),
      darkShare: +(dark / total).toFixed(4),
      meanLum: +(lum / total).toFixed(1),
    };
  });
}

// Ground region only, for the fine path: mean absolute difference to the
// previous frame. A tier switch shows as a spike compared with its neighbours.
async function framePixels(page) {
  return page.evaluate(() => {
    const gl = window.__welt.state.gl;
    const canvas = document.getElementById('szene');
    const w = gl.drawingBufferWidth;
    const h = gl.drawingBufferHeight;
    const copy = document.createElement('canvas');
    copy.width = w; copy.height = h;
    const ctx = copy.getContext('2d', { willReadFrequently: true });
    ctx.drawImage(canvas, 0, 0, w, h);
    const px = ctx.getImageData(0, Math.floor(h * 0.5), w, Math.floor(h * 0.45)).data;
    let sample = [];
    for (let i = 0; i < px.length; i += 4 * 97) sample.push(px[i], px[i + 1], px[i + 2]);
    return sample;
  });
}

(async () => {
  await mkdir(OUT, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const errors = [];
  page.on('pageerror', error => errors.push(String(error)));
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
  await page.goto(BASE, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state?.meta, null, { timeout: 60000 });

  const place = async (x, z, distance) => {
    await page.evaluate(({ x, z, distance }) => {
      const { cam } = window.__welt;
      cam.x = x; cam.z = z; cam.y = window.__welt.groundAt(x, z);
      cam.yaw = 0.35; cam.pitch = 0.42; cam.dist = distance; cam.lift = 0;
      window.__welt.liveReplan?.();
    }, { x, z, distance });
  };

  const report = { halts: [], path: [], errors: [] };
  for (const distance of HALTS) {
    const t = (8.0 - distance) / (8.0 - 1.5);
    const x = START[0] + (END[0] - START[0]) * t;
    const z = START[1] + (END[1] - START[1]) * t;
    await place(x, z, distance);
    await settle(page);
    const stats = await canvasStats(page);
    const live = await page.evaluate(() => {
      const l = window.__welt.liveStats();
      return {
        blocks: l.blocks, draws: l.draws, farDraws: l.farDraws,
        near: l.nearBlocks, mid: l.midBlocks, far: l.farBlocks,
        layers: l.layers, gpuMiB: +(l.gpuBytes / 1048576).toFixed(1),
        masks: l.maskCount, textures: l.textures, requests: l.requests,
      };
    });
    await page.screenshot({ path: join(OUT, `flug-${distance.toFixed(1)}.png`) });
    report.halts.push({ distance, x: +x.toFixed(2), z: +z.toFixed(2), ...live, ...stats });
    console.log('FLUG', distance.toFixed(1), JSON.stringify({ ...live, ...stats }));
  }

  // Fine path at distance 4.0: 16 steps of 0.2 units across the tier boundary.
  await place(START[0], START[1], 4.0);
  await settle(page);
  let previous = await framePixels(page);
  const diffs = [];
  for (let step = 1; step <= 16; step += 1) {
    const x = START[0] + 0.2 * step;
    await place(x, START[1] + 0.2 * step, 4.0);
    await settle(page);
    const now = await framePixels(page);
    let sum = 0;
    for (let i = 0; i < now.length; i += 1) sum += Math.abs(now[i] - previous[i]);
    const diff = +(sum / now.length).toFixed(2);
    const live = await page.evaluate(() => {
      const l = window.__welt.liveStats();
      return { draws: l.draws, near: l.nearBlocks, mid: l.midBlocks, far: l.farBlocks };
    });
    diffs.push(diff);
    report.path.push({ step, x: +x.toFixed(2), diff, ...live });
    previous = now;
  }
  const sorted = diffs.slice().sort((a, b) => a - b);
  const median = sorted[Math.floor(sorted.length / 2)];
  const max = sorted[sorted.length - 1];
  report.pathSummary = {
    median, max, maxVsMedian: +(max / median).toFixed(2),
    steps: diffs.map((d, i) => ({ step: i + 1, diff: d })),
  };
  console.log('PFAD', JSON.stringify({ median, max, maxVsMedian: report.pathSummary.maxVsMedian,
    diffs }));
  report.errors = errors;
  await writeFile(join(OUT, 'probe-flug.json'), JSON.stringify(report, null, 1));
  await browser.close();
  if (errors.length) {
    console.log(errors.slice(0, 6).join('\n'));
    process.exitCode = 1;
  }
})();
