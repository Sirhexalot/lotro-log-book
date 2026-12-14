/* Draw-call, frame-time and GPU probe for the live ground tiers.
 *
 * Uses the same camera and the same 2.5 s rotation as check_welt.js, so its
 * numbers line up with the package reports (before the tiers: 143 blocks /
 * 679 draws / 46.9 fps / p95 35.3 ms at distance 1.5 and 384 / 2649 / 9.0 /
 * 133.3 ms / 199 MiB at 8). Point LLB_WELT_URL at the old package's server to
 * take the "before" numbers on the same machine in the same hour.
 *
 *   python3 experimente/weltkarte/3d/serve_welt.py
 *   NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/probe_lod.js
 */
const { chromium } = require('playwright');
const { mkdir, writeFile } = require('node:fs/promises');
const { homedir } = require('node:os');
const { join } = require('node:path');
const os = require('node:os');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8840/';
const LABEL = process.env.LLB_WELT_LABEL || 'nachher';
const OUT = process.env.LLB_WELT_BILDER || join(homedir(), '.cache', 'llb-boden-back', 'stufe11');

function cpuTimes() {
  let idle = 0;
  let total = 0;
  for (const { times } of os.cpus()) {
    for (const value of Object.values(times)) total += value;
    idle += times.idle;
  }
  return { idle, total };
}

function hostBusy(before, after) {
  const total = after.total - before.total;
  return total ? +(100 * (1 - (after.idle - before.idle) / total)).toFixed(1) : 0;
}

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
  await page.waitForTimeout(500);
}

(async () => {
  await mkdir(OUT, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const errors = [];
  page.on('pageerror', error => errors.push(String(error)));
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
  const started = Date.now();
  await page.goto(BASE, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state?.meta, null, { timeout: 60000 });
  // Cold start: how long until the live ground is actually on screen (30 blocks
  // drawn), measured from the navigation start.
  const usable = await page.waitForFunction(() => {
    const l = window.__welt.liveStats();
    return l && l.blocks >= 30 && l.draws > 0 ? performance.now() : false;
  }, null, { timeout: 120000 }).then((handle) => handle.jsonValue()).catch(() => null);
  await settle(page);
  const usableMs = usable === null ? null : Math.round(usable);
  const usableWall = Date.now() - started;

  // The streamer replans by position, so a purely zoomed camera keeps the
  // block set of the previous distance. Nudge the camera away and back (and ask
  // for a replan where the page offers it), so every distance streams its own
  // radius; check_welt's reported distance-8 flight once moved 166 blocks for
  // this reason.
  const place = async (distance) => {
    const at = (dx) => page.evaluate(({ distance, dx }) => {
      const { cam } = window.__welt;
      cam.x = -51.22 + dx; cam.z = -30.64 + dx;
      cam.y = window.__welt.groundAt(cam.x, cam.z);
      cam.yaw = 0.35; cam.pitch = 0.42; cam.dist = distance; cam.lift = 0;
    }, { distance, dx });
    await at(0.6);
    await page.waitForTimeout(250);
    await at(0);
    await page.waitForTimeout(250);
    await page.evaluate(() => { window.__welt.liveReplan?.(); });
  };

  const flight = async (distance) => {
    await place(distance);
    await settle(page);
    await page.waitForTimeout(800);
    const before = cpuTimes();
    const result = await page.evaluate(() => new Promise(resolve => {
      const { cam } = window.__welt;
      const deltas = [];
      let start;
      let previous;
      function frame(now) {
        start ??= now;
        if (previous !== undefined) deltas.push(now - previous);
        previous = now;
        cam.yaw = 0.35 + (now - start) * 0.0006;
        if (now - start < 2500) requestAnimationFrame(frame);
        else {
          deltas.sort((a, b) => a - b);
          const l = window.__welt.liveStats();
          resolve({
            frames: deltas.length,
            fps: +(deltas.length * 1000 / (now - start)).toFixed(1),
            p95Ms: +deltas[Math.ceil(deltas.length * 0.95) - 1].toFixed(2),
            medianMs: +deltas[Math.floor(deltas.length / 2)].toFixed(2),
            blocks: l.blocks, draws: l.draws, farDraws: l.farDraws || 0,
            near: l.nearBlocks || 0, mid: l.midBlocks || 0, far: l.farBlocks || 0,
            layers: l.layers, gpuMiB: +(l.gpuBytes / 1048576).toFixed(1),
            textures: l.textures, masks: l.masks, requests: l.requests,
            bytes: l.bytes, firstFrameMs: l.firstFrameMs,
            bundleCount: l.bundleCount || 0, bundleBytes: l.bundleBytes || 0,
            bundleMedian: l.bundleCount ? Math.round(l.bundleBytes / l.bundleCount) : 0,
            gpu: {
              geometrie: +(l.gpuGeometrie / 1048576).toFixed(1),
              masken: +(l.gpuMasken / 1048576).toFixed(1),
              texturen: +(l.gpuTexturen / 1048576).toFixed(1),
              fern: +(l.gpuFern / 1048576).toFixed(1),
              basis: +(l.gpuBasis / 1048576).toFixed(1),
            },
          });
        }
      }
      requestAnimationFrame(frame);
    }));
    const load = hostBusy(before, cpuTimes());
    await page.screenshot({ path: join(OUT, `lod-${LABEL}-${distance}.png`) });
    return { ...result, hostBusy: load };
  };

  const rows = {};
  for (const distance of [1.5, 3, 8]) {
    rows[distance] = await flight(distance);
    console.log('LOD', LABEL, distance, JSON.stringify(rows[distance]));
  }

  // The middle/far boundary: an image on each side of it.
  for (const [name, distance, pitch] of [
    ['blende-fern', 5.5, 0.35],
    ['blende-nah', 4.9, 0.35],
    ['blende-flach', 5.2, 0.16],
  ]) {
    await place(distance);
    await page.evaluate((pitch) => { window.__welt.cam.pitch = pitch; }, pitch);
    await settle(page);
    await page.screenshot({ path: join(OUT, `lod-${LABEL}-${name}.png`) });
  }

  await writeFile(join(OUT, `probe-lod-${LABEL}.json`),
    JSON.stringify({ rows, usableMs, usableWall, errors }, null, 1));
  console.log('COLD', LABEL, 'usable', usableMs, 'ms (wand', usableWall, 'ms)');
  console.log('LOD', LABEL, 'fertig, Fehler', errors.length);
  await browser.close();
  if (errors.length) {
    console.log(errors.slice(0, 8).join('\n'));
    process.exitCode = 1;
  }
})();
