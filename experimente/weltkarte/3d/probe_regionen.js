/* Every region: cold start, a picture, and draws/fps/p95/GPU at 1.5/3/8.
 *
 * One fresh page load per game region (the region is chosen by ?region=<n>, the
 * app's own region switch), so "cold to a usable image" is measured from the
 * navigation start and not from a warm page. Then four cameras are measured at
 * the three distances the earlier reports used:
 *
 *   Bree        region 1, the unchanged reference camera (-51.22 / -30.64)
 *   Bruchtal    region 1, block 119_176, which the old package did not contain
 *   Duesterwald region 2, the second game region
 *   Grenze      regions 4+5 in one frame (they share the client's material table
 *               0x19000007, so the seam can be drawn without remapping)
 *
 *   python3 experimente/weltkarte/3d/serve_welt.py
 *   NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/probe_regionen.js
 */
const { chromium } = require('playwright');
const { mkdir, writeFile } = require('node:fs/promises');
const { homedir } = require('node:os');
const { join } = require('node:path');
const os = require('node:os');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8840/';
const OUT = process.env.LLB_WELT_BILDER || join(homedir(), '.cache', 'llb-boden-back', 'regionen');
const REGIONEN = [1, 2, 3, 4, 5, 6, 14];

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

async function settle(page, minimum = 20) {
  await page.waitForFunction((min) => {
    const l = window.__welt.liveStats();
    if (!l || !l.ready || !l.region || l.pending !== 0 || l.blocks < min) return false;
    if (l.layerPending) return false;
    const now = window.__settle || (window.__settle = { count: -1, since: 0 });
    if (now.count !== l.blocks) {
      now.count = l.blocks;
      now.since = performance.now();
      return false;
    }
    return performance.now() - now.since > 1500;
  }, minimum, { timeout: 240000, polling: 250 });
  await page.waitForTimeout(400);
}

function stats(page) {
  return page.evaluate(() => {
    const l = window.__welt.liveStats();
    return {
      region: l.region, regionen: l.regionen, blocks: l.blocks, draws: l.draws,
      near: l.nearBlocks, mid: l.midBlocks, far: l.farBlocks,
      layers: l.layers, gpuMiB: +(l.gpuBytes / 1048576).toFixed(1),
      textures: l.textures, masks: l.masks, requests: l.requests,
      bytes: l.bytes, bundleBytes: l.bundleBytes, bundleCount: l.bundleCount,
      indexBlocks: l.indexBlocks, firstFrameMs: l.firstFrameMs, extra: l.extra,
      error: l.error,
    };
  });
}

async function flight(page, x, z, distance, yaw = 0.35, pitch = 0.42) {
  const place = async (dx) => page.evaluate(({ x, z, distance, dx, yaw, pitch }) => {
    const { cam } = window.__welt;
    cam.x = x + dx; cam.z = z + dx;
    cam.y = window.__welt.groundAt(cam.x, cam.z);
    cam.yaw = yaw; cam.pitch = pitch; cam.dist = distance; cam.lift = 0;
  }, { x, z, distance, dx, yaw, pitch });
  await place(0.6);
  await page.waitForTimeout(250);
  await place(0);
  await page.waitForTimeout(250);
  await page.evaluate(() => { window.__welt.liveReplan?.(); });
  await settle(page);
  await page.waitForTimeout(700);
  const before = cpuTimes();
  const result = await page.evaluate(() => new Promise((resolve) => {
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
          blocks: l.blocks, draws: l.draws, near: l.nearBlocks,
          mid: l.midBlocks, far: l.farBlocks, layers: l.layers,
          gpuMiB: +(l.gpuBytes / 1048576).toFixed(1),
          requests: l.requests, bytes: l.bytes,
        });
      }
    }
    requestAnimationFrame(frame);
  }));
  const load = hostBusy(before, cpuTimes());
  return { ...result, hostBusy: load };
}

async function openRegion(browser, region, extra = '') {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const errors = [];
  page.on('pageerror', (error) => errors.push(String(error)));
  page.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()); });
  const started = Date.now();
  await page.goto(`${BASE}?region=${region}${extra}`, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state?.meta, null, { timeout: 60000 });
  const usable = await page.waitForFunction(() => {
    const l = window.__welt.liveStats();
    return l && l.region && l.blocks >= 20 && l.draws > 0 ? performance.now() : false;
  }, null, { timeout: 180000 }).then((handle) => handle.jsonValue()).catch(() => null);
  await settle(page);
  const cold = await stats(page);
  return { page, errors, usableMs: usable === null ? null : Math.round(usable),
    usableWall: Date.now() - started, cold };
}

(async () => {
  await mkdir(OUT, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const report = { regionen: {}, kameras: {}, errors: [] };

  for (const region of REGIONEN) {
    if (process.env.LLB_NUR_KAMERAS) break;
    const { page, errors, usableMs, usableWall, cold } = await openRegion(browser, region);
    await page.screenshot({ path: join(OUT, `region-${region}-kalt.png`) });
    report.regionen[region] = { usableMs, usableWall, ...cold };
    report.errors.push(...errors.map((error) => `r${region}: ${error}`));
    console.log('REGION', region, JSON.stringify({ usableMs, usableWall, ...cold }));
    await page.close();
  }

  const kameras = [
    { name: 'bree', region: 1, x: -51.22, z: -30.64, entry: null, yaw: 0.35, pitch: 0.42 },
    { name: 'bruchtal', region: 1, x: -5.36, z: -28.9, entry: 'Bruchtal', yaw: 0.9, pitch: 0.34 },
    { name: 'duesterwald', region: 2, x: -51.4, z: -13.9, entry: 'Düsterwald', yaw: 0.35, pitch: 0.42 },
    { name: 'grenze-4-5', region: 4, x: -60.8, z: -63.0, entry: null, yaw: 1.57, pitch: 0.3, extra: 5 },
  ];
  for (const camera of kameras) {
    const extra = camera.extra ? `&regionen=${camera.region},${camera.extra}` : '';
    const { page, errors, cold } = await openRegion(browser, camera.region, extra);
    if (camera.entry) {
      await page.evaluate((name) => {
        const entry = window.__welt.findEntry((u) => u.name === name);
        if (entry) window.__welt.setEntry(entry);
      }, camera.entry);
      await page.waitForTimeout(800);
    }
    if (camera.extra) {
      await page.evaluate((list) => window.__welt.setLiveExtraRegionen(list),
        [camera.region, camera.extra]);
      await page.waitForTimeout(600);
    }
    // The page started live at the region's first area; clear that stream so
    // the camera's numbers do not carry the first area's textures and blocks.
    await page.evaluate(() => window.__welt.setLive(false));
    await page.waitForTimeout(400);
    await page.evaluate(() => window.__welt.setLive(true));
    await page.waitForTimeout(400);
    const rows = {};
    for (const distance of [1.5, 3, 8]) {
      rows[distance] = await flight(page, camera.x, camera.z, distance, camera.yaw, camera.pitch);
      await page.screenshot({ path: join(OUT, `${camera.name}-${distance}.png`) });
      console.log('KAMERA', camera.name, distance, JSON.stringify(rows[distance]));
    }
    // One large still at distance 3 for the report.
    await flight(page, camera.x, camera.z, 3, camera.yaw, camera.pitch);
    await page.screenshot({ path: join(OUT, `${camera.name}.png`) });
    report.kameras[camera.name] = { ...camera, cold, rows };
    report.errors.push(...errors.map((error) => `${camera.name}: ${error}`));
    await page.close();
  }

  await writeFile(join(OUT, 'probe-regionen.json'), JSON.stringify(report, null, 1));
  console.log('FERTIG, Fehler', report.errors.length);
  if (report.errors.length) console.log(report.errors.slice(0, 8).join('\n'));
  await browser.close();
  if (report.errors.length) process.exitCode = 1;
})();
