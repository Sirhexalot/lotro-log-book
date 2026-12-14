/* Diagnosis of the far tier's block tiles (12.12.2026, distance 8).
 *
 * Takes the same camera as probe_lod.js and writes one image per debug mode:
 *   0 normal, 1 material colour, 2 coverage grey, 3 uv, 4 flat grey,
 * plus the normal image with the coverage alpha switched off. A tile that
 * survives "flat grey" can only come from alpha or lighting; a tile that
 * disappears there and returns under "material colour" comes from the material
 * grid, and so on.
 *
 * Also measures, per far block, the mean colour of its own screen area, and
 * reports how strongly neighbouring block means differ (the tiling amplitude)
 * for each mode.
 *
 *   python3 experimente/weltkarte/3d/serve_welt.py
 *   NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/probe_far.js
 */
const { chromium } = require('playwright');
const { mkdir, writeFile } = require('node:fs/promises');
const { homedir } = require('node:os');
const { join } = require('node:path');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8840/';
const LABEL = process.env.LLB_WELT_LABEL || 'fern';
const OUT = process.env.LLB_WELT_BILDER || join(homedir(), '.cache', 'llb-boden-back', 'stufe12');

async function settle(page) {
  await page.waitForFunction(() => {
    const l = window.__welt.liveStats();
    if (!l || !l.ready || l.pending !== 0 || l.blocks < 25) return false;
    if ('farReady' in l && !l.farReady && l.farDraws > 0) return false;
    if (l.layerPending) return false;
    const now = window.__settle || (window.__settle = { count: -1, since: 0 });
    if (now.count !== l.blocks) {
      now.count = l.blocks;
      now.since = performance.now();
      return false;
    }
    return performance.now() - now.since > 1500;
  }, null, { timeout: 240000, polling: 250 });
  await page.waitForTimeout(600);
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

  const place = async (distance, dx = 0) => {
    const at = (offset) => page.evaluate(({ distance, offset }) => {
      const { cam } = window.__welt;
      cam.x = -51.22 + offset; cam.z = -30.64 + offset;
      cam.y = window.__welt.groundAt(cam.x, cam.z);
      cam.yaw = 0.35; cam.pitch = 0.42; cam.dist = distance; cam.lift = 0;
    }, { distance, offset: dx + 0.6 * offset });
    await at(0);
    await page.waitForTimeout(250);
    await at(1);
    await page.waitForTimeout(250);
    await at(0);
    await page.waitForTimeout(250);
    await page.evaluate(() => window.__welt.liveReplan?.());
  };

  // Per far block: mean colour inside its projected quad, and how much it
  // differs from its right and lower neighbour's mean.
  async function blockMeans(farKeys) {
    return page.evaluate((keys) => {
      const canvas = document.getElementById('szene');
      const gl = window.__welt.state.gl;
      const w = gl.drawingBufferWidth;
      const h = gl.drawingBufferHeight;
      const copy = document.createElement('canvas');
      copy.width = w; copy.height = h;
      const ctx = copy.getContext('2d', { willReadFrequently: true });
      ctx.drawImage(canvas, 0, 0, w, h);
      const px = ctx.getImageData(0, 0, w, h).data;
      const mvp = window.__welt.state.lastMVP;
      const blocks = window.__welt.state.live.blocks;
      const project = (x, y, z) => {
        const v = [x, y, z, 1];
        const c = [0, 1, 2, 3].map(r => mvp[r] * v[0] + mvp[4 + r] * v[1] + mvp[8 + r] * v[2] + mvp[12 + r] * v[3]);
        return [(c[0] / c[3] * 0.5 + 0.5) * w, (1 - (c[1] / c[3] * 0.5 + 0.5)) * h];
      };
      const rows = [];
      for (const key of keys) {
        const entry = blocks.get(key);
        if (!entry) continue;
        const midX = (entry.minX + entry.maxX) / 2;
        const midZ = (entry.minZ + entry.maxZ) / 2;
        const centre = project(midX, (entry.minY + entry.maxY) / 2, midZ);
        const radius = 6;
        let sum = [0, 0, 0];
        let n = 0;
        for (let y = Math.round(centre[1]) - radius; y <= Math.round(centre[1]) + radius; y += 1) {
          for (let x = Math.round(centre[0]) - radius; x <= Math.round(centre[0]) + radius; x += 1) {
            if (x < 0 || y < 0 || x >= w || y >= h) continue;
            const i = 4 * (y * w + x);
            sum[0] += px[i]; sum[1] += px[i + 1]; sum[2] += px[i + 2];
            n += 1;
          }
        }
        if (n) rows.push({ key, x: centre[0], y: centre[1], mean: sum.map(v => v / n) });
      }
      return rows;
    }, farKeys);
  }

  const result = { shots: {}, tiles: {} };
  await place(8);
  await settle(page);
  // Every block with a material grid, not only the far ones: the patchwork at
  // the tier boundary only shows when near, middle and far blocks are compared.
  const farKeys = await page.evaluate(() => {
    const rows = [];
    for (const [key, entry] of window.__welt.state.live.blocks) {
      rows.push(key);
    }
    return rows;
  });
  const visible = farKeys.length;

  // Step across block borders against a control line inside the same blocks.
  // A tile shows as a colour step at the border that the interior does not have.
  async function borderSteps() {
    return page.evaluate(() => {
      const canvas = document.getElementById('szene');
      const gl = window.__welt.state.gl;
      const w = gl.drawingBufferWidth;
      const h = gl.drawingBufferHeight;
      const copy = document.createElement('canvas');
      copy.width = w; copy.height = h;
      const ctx = copy.getContext('2d', { willReadFrequently: true });
      ctx.drawImage(canvas, 0, 0, w, h);
      const px = ctx.getImageData(0, 0, w, h).data;
      const mvp = window.__welt.state.lastMVP;
      const project = (x, y, z) => {
        const v = [x, y, z, 1];
        const c = [0, 1, 2, 3].map(r => mvp[r] * v[0] + mvp[4 + r] * v[1] + mvp[8 + r] * v[2] + mvp[12 + r] * v[3]);
        return [(c[0] / c[3] * 0.5 + 0.5) * w, (1 - (c[1] / c[3] * 0.5 + 0.5)) * h];
      };
      const sample = (x, y) => {
        const xi = Math.round(x);
        const yi = Math.round(y);
        if (xi < 1 || yi < 1 || xi >= w - 1 || yi >= h - 1) return null;
        // Average a 3x3 block so single pixels and marker dots do not decide.
        let sum = [0, 0, 0];
        for (let dy = -1; dy <= 1; dy += 1) {
          for (let dx = -1; dx <= 1; dx += 1) {
            const i = 4 * ((yi + dy) * w + xi + dx);
            sum[0] += px[i]; sum[1] += px[i + 1]; sum[2] += px[i + 2];
          }
        }
        return sum.map(v => v / 9);
      };
      const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
      const border = [];
      const inside = [];
      const delta = 0.06;
      for (const entry of window.__welt.state.live.blocks.values()) {
        if (entry.dist === undefined || entry.dist < 2.8 || entry.dist > 9) continue;
        const midZ = (entry.minZ + entry.maxZ) / 2;
        for (const t of [-0.3, -0.1, 0.1, 0.3]) {
          const z = midZ + t * (entry.maxZ - entry.minZ);
          const y = window.__welt.groundAt(entry.maxX, z) + 0.01;
          const left = sample(...project(entry.maxX - delta, y, z));
          const right = sample(...project(entry.maxX + delta, y, z));
          if (left && right) border.push(dist(left, right));
          const cx = (entry.minX + entry.maxX) / 2;
          const cy = window.__welt.groundAt(cx, z) + 0.01;
          const l2 = sample(...project(cx - delta, cy, z));
          const r2 = sample(...project(cx + delta, cy, z));
          if (l2 && r2) inside.push(dist(l2, r2));
        }
      }
      const median = (values) => {
        if (!values.length) return null;
        const sorted = values.slice().sort((a, b) => a - b);
        return +sorted[Math.floor(sorted.length / 2)].toFixed(2);
      };
      return { border: median(border), inside: median(inside),
        borderN: border.length, insideN: inside.length,
        borderMean: +(border.reduce((a, b) => a + b, 0) / Math.max(1, border.length)).toFixed(2) };
    });
  }

  // Block-sized brightness differences: mean colour of each block's interior
  // (objects off), then the median difference between neighbours. This is the
  // "tiled" impression, which a step measurement over 0.12 units cannot see.
  async function tileAmplitude() {
    return page.evaluate(() => {
      const saved = window.__welt.state.objekte.layerMask;
      window.__welt.state.objekte.layerMask = 0;
      return new Promise((resolve) => {
        requestAnimationFrame(() => requestAnimationFrame(() => {
          const canvas = document.getElementById('szene');
          const gl = window.__welt.state.gl;
          const w = gl.drawingBufferWidth;
          const h = gl.drawingBufferHeight;
          const copy = document.createElement('canvas');
          copy.width = w; copy.height = h;
          const ctx = copy.getContext('2d', { willReadFrequently: true });
          ctx.drawImage(canvas, 0, 0, w, h);
          const px = ctx.getImageData(0, 0, w, h).data;
          const mvp = window.__welt.state.lastMVP;
          const project = (x, y, z) => {
            const v = [x, y, z, 1];
            const c = [0, 1, 2, 3].map(r => mvp[r] * v[0] + mvp[4 + r] * v[1] + mvp[8 + r] * v[2] + mvp[12 + r] * v[3]);
            return [(c[0] / c[3] * 0.5 + 0.5) * w, (1 - (c[1] / c[3] * 0.5 + 0.5)) * h];
          };
          const rows = new Map();
          for (const [key, entry] of window.__welt.state.live.blocks) {
            if (entry.dist === undefined || entry.dist < 3 || entry.dist > 9) continue;
            const sum = [0, 0, 0];
            let n = 0;
            for (let a = 0.2; a <= 0.8; a += 0.15) {
              for (let b = 0.2; b <= 0.8; b += 0.15) {
                const x = entry.minX + (entry.maxX - entry.minX) * a;
                const z = entry.minZ + (entry.maxZ - entry.minZ) * b;
                const y = window.__welt.groundAt(x, z) + 0.01;
                const [sx, sy] = project(x, y, z);
                const xi = Math.round(sx);
                const yi = Math.round(sy);
                if (xi < 1 || yi < 1 || xi >= w - 1 || yi >= h - 1) continue;
                const i = 4 * (yi * w + xi);
                sum[0] += px[i]; sum[1] += px[i + 1]; sum[2] += px[i + 2];
                n += 1;
              }
            }
            if (n >= 20) rows.set(key, sum.map(v => v / n));
          }
          const deltas = [];
          for (const [key, mean] of rows) {
            const [by, bx] = key.split('_').map(Number);
            const right = rows.get(`${by}_${bx + 1}`);
            if (!right) continue;
            deltas.push(Math.hypot(mean[0] - right[0], mean[1] - right[1], mean[2] - right[2]));
          }
          deltas.sort((a, b) => a - b);
          window.__welt.state.objekte.layerMask = saved;
          resolve({
            blocks: rows.size,
            median: deltas.length ? +deltas[Math.floor(deltas.length / 2)].toFixed(2) : null,
            p90: deltas.length ? +deltas[Math.floor(deltas.length * 0.9)].toFixed(2) : null,
          });
        }));
      });
    });
  }

  const modes = [
    ['normal', 0, 1],
    ['radar', 0, 1, true, 'radar'],
    ['materialfarbe', 1, 1],
    ['deckung', 2, 1],
    ['flach', 4, 1],
    ['ohne-deckung', 0, 0],
  ];
  for (const [name, debug, coverage, under = true, farMode = 'raster'] of modes) {
    await page.evaluate(({ debug, coverage, under, farMode }) => {
      window.__welt.setLiveFarDebug?.(debug);
      window.__welt.setLiveFarCoverage?.(coverage);
      window.__welt.setLiveFarUnder?.(under);
      window.__welt.setLiveFarMode?.(farMode);
    }, { debug, coverage, under, farMode });
    await page.waitForTimeout(500);
    await page.screenshot({ path: join(OUT, `${LABEL}-8-${name}.png`) });
    const steps = await borderSteps();
    const tiles = await tileAmplitude();
    result.tiles[name] = { ...steps, ...tiles };
    console.log('FERN', name, JSON.stringify(result.tiles[name]));
  }
  await page.evaluate(() => {
    window.__welt.setLiveFarDebug?.(0);
    window.__welt.setLiveFarCoverage?.(1);
    window.__welt.setLiveFarUnder?.(true);
    window.__welt.setLiveFarMode?.('radar');
  });

  // One crop directly across a block border in the far area.
  const border = await page.evaluate(() => {
    const mvp = window.__welt.state.lastMVP;
    const gl = window.__welt.state.gl;
    const w = gl.drawingBufferWidth;
    const h = gl.drawingBufferHeight;
    const blocks = window.__welt.state.live.blocks;
    const entry = blocks.get('115_118') || blocks.get('116_119') || [...blocks.values()].find(e => e.drawFar);
    if (!entry) return null;
    const project = (x, y, z) => {
      const v = [x, y, z, 1];
      const c = [0, 1, 2, 3].map(r => mvp[r] * v[0] + mvp[4 + r] * v[1] + mvp[8 + r] * v[2] + mvp[12 + r] * v[3]);
      return [Math.round((c[0] / c[3] * 0.5 + 0.5) * w), Math.round((1 - (c[1] / c[3] * 0.5 + 0.5)) * h)];
    };
    const a = project(entry.maxX, (entry.minY + entry.maxY) / 2, entry.minZ);
    const b = project(entry.maxX, (entry.minY + entry.maxY) / 2, entry.maxZ);
    return { key: entry.key, a, b };
  });
  result.border = border;
  if (border) {
    const x = Math.round((border.a[0] + border.b[0]) / 2);
    const y = Math.round((border.a[1] + border.b[1]) / 2);
    const box = { x: Math.max(0, x - 160), y: Math.max(0, y - 110), width: 320, height: 220 };
    await page.screenshot({ path: join(OUT, `${LABEL}-8-kante.png`), clip: box });
    result.border.x = x;
    result.border.y = y;
  }

  await writeFile(join(OUT, `probe-far-${LABEL}.json`), JSON.stringify({ visible, result, errors }, null, 1));
  console.log('FERN fertig, ferne Blöcke', visible, 'Fehler', errors.length, JSON.stringify(result.tiles));
  await browser.close();
  if (errors.length) {
    console.log(errors.slice(0, 6).join('\n'));
    process.exitCode = 1;
  }
})();
