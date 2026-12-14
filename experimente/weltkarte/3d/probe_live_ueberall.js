/* Acceptance for "live ground everywhere": both stands, same cameras, fresh
 * page per region and per site, alternating order, cold start, placeholder,
 * first live frame, draws/triangles/fps, the stored preference ("Merker"),
 * the region switch and the flight mode.
 *
 * Stands: 8841 = unchanged stand (vorher), 8842 = modified stand (nachher).
 *
 *   NODE_PATH=/opt/homebrew/lib/node_modules \
 *     node experimente/weltkarte/3d/probe_live_ueberall.js
 *
 * Writes JSON and PNG under ~/.cache/llb-boden-back/live-ueberall/.
 */
const { chromium } = require('playwright');
const fs = require('node:fs');
const { mkdir, writeFile } = require('node:fs/promises');
const { homedir } = require('node:os');
const { join } = require('node:path');

const OUT = join(homedir(), '.cache', 'llb-boden-back', 'live-ueberall');
const STANDS = { vorher: 8841, nachher: 8842 };
const REGIONEN = [1, 2, 3, 4, 5, 6, 14];
const FILE = join(OUT, 'probe-live-ueberall.json');

// The anchor cameras of the earlier acceptance runs (Bewuchs, Ferne Auen,
// Bree/Teich, Wald). "dist" fixed = the site's own distance instead of 1.5/3.
const SITES = [
  { name: 'bree-stadt', region: 1, x: -51.22, z: -30.64, yaw: 0.35, pitch: 0.42, distances: [1.5, 3] },
  { name: 'bree-teich', region: 1, x: -50.436, z: -28.138, yaw: 0.35, pitch: 0.62, distances: [1.5, 3] },
  { name: 'wald', region: 2, x: -51.4, z: -13.9, yaw: 0.35, pitch: 0.42, distances: [1.5, 3] },
  { name: 'fa-dorf', region: 1, x: -82.95, z: -26.58, yaw: 1.9, pitch: 0.35, distances: [1.5, 3, 8] },
  { name: 'fa-bruecke', region: 1, x: -78.767, z: -26.571, yaw: 4.3, pitch: 0.28, distances: [1.5, 3, 8] },
  { name: 'fa-lager', region: 1, x: -74.4, z: -21.62, yaw: 1.9, pitch: 0.35, distances: [1.5, 3, 8] },
  { name: 'bewuchs-wiese', region: 1, x: -49.6, z: -24.8, yaw: 2.2, pitch: 0.22, dist: 0.12 },
  { name: 'bewuchs-wald', region: 1, x: -45.6, z: -26.4, yaw: 1.1, pitch: 0.22, dist: 0.12 },
  { name: 'bewuchs-teich', region: 1, x: -50.6, z: -28.3, yaw: 0.2, pitch: 0.22, dist: 0.12 },
  { name: 'bewuchs-stadt', region: 1, x: -51.2, z: -31.2, yaw: 0.4, pitch: 0.3, dist: 0.2 },
];

const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function honestLoad() {
  try {
    return JSON.parse(fs.readFileSync(FILE, 'utf8'));
  } catch (_) {
    return {};
  }
}

let report = honestLoad();
if (process.env.LLB_FRISCH) report = {};

// Calm means: ground and object queues empty, vegetation ready, and the counts
// stable for four seconds. Without the object queue a screenshot keeps trees
// that were still streaming in (region 4 of the first attempt), and the two
// stands differ by loading state instead of by ground.
function loadState(page) {
  return page.evaluate(() => {
    const w = window.__welt;
    const o = w.state.objekte;
    const l = w.liveStats();
    const b = w.bewuchsStats ? w.bewuchsStats() : null;
    const pending = [
      l?.pending || 0,
      l?.layerPending || 0,
      o?.blockLoading || 0,
      o?.blockWant?.size || 0,
      o?.meshLoading || 0,
      o?.meshWant?.size || 0,
      o?.textureUploading || 0,
      o?.textureUploads?.length || 0,
      o?.stageLoading || 0,
      o?.stagePending?.size || 0,
      o?.stageWant?.size || 0,
    ];
    return {
      terrainReady: Boolean(w.state.terrainReady), missingNear: w.state.missingNear || 0,
      liveReady: Boolean(l?.ready), draws: l?.draws || 0, blocks: l?.blocks || 0,
      tris: l?.layers || 0, instances: o?.drawn || 0, meshes: o?.meshes?.size || 0,
      bewuchsReady: b ? Boolean(b.ready || b.error) : true,
      pending,
    };
  });
}

async function settle(page, { minMs = 10000, stableMs = 4000, capMs = 240000 } = {}) {
  const start = Date.now();
  let key = '';
  let since = 0;
  let last = null;
  while (Date.now() - start < capMs) {
    last = await loadState(page);
    const next = JSON.stringify([last.blocks, last.draws, last.tris, last.instances, last.meshes]);
    if (next !== key) { key = next; since = Date.now(); }
    const idle = last.terrainReady && !last.missingNear && last.liveReady && last.draws > 0
      && (last.instances > 0 || last.meshes > 0) && last.bewuchsReady
      && last.pending.every((value) => value === 0);
    if (idle && Date.now() - since >= stableMs && Date.now() - start >= minMs) {
      return { complete: true, loadMs: Date.now() - start, state: last };
    }
    await page.waitForTimeout(700);
  }
  return { complete: false, loadMs: Date.now() - start, state: last };
}

function snapshot(page) {
  return page.evaluate(() => {
    const w = window.__welt;
    const s = w.state;
    const l = w.liveStats();
    const b = w.bewuchsStats ? w.bewuchsStats() : null;
    const o = s.objekte;
    return {
      groundMode: s.groundMode, liveOn: s.liveOn, groundOn: s.groundOn,
      bakeButton: Boolean(document.getElementById('boden')),
      radarButton: Boolean(document.getElementById('radar')),
      liveButton: Boolean(document.getElementById('liveboden')),
      livePressed: document.getElementById('liveboden')?.getAttribute('aria-pressed') ?? null,
      stored: (() => { try { return localStorage.getItem('mql.welt.bodenmodus'); } catch (_) { return null; } })(),
      region: l?.region, blocks: l?.blocks, draws: l?.draws, triangles: l?.layers,
      basisDraws: l?.basisDraws, farDraws: l?.farDraws, farTriangles: l?.farTriangles,
      near: l?.nearBlocks, mid: l?.midBlocks, far: l?.farBlocks,
      gpuMiB: +(l?.gpuBytes / 1048576 || 0).toFixed(1),
      terrainAreas: s.draws || 0,
      objects: { drawn: o?.drawn || 0, draws: o?.draws || 0, triangles: o?.triangles || 0 },
      bewuchs: b ? { on: b.on, ready: b.ready, draws: b.draws, triangles: b.triangles,
        instances: b.instances, blocks: b.blocks, error: b.error } : null,
      cam: { x: w.cam.x, z: w.cam.z, dist: w.cam.dist },
    };
  });
}

async function measure(page, ms = 4000) {
  return page.evaluate((duration) => new Promise((resolve) => {
    const deltas = [];
    let start;
    let previous;
    function frame(now) {
      start ??= now;
      if (previous !== undefined) deltas.push(now - previous);
      previous = now;
      if (now - start < duration) requestAnimationFrame(frame);
      else {
        deltas.sort((a, b) => a - b);
        const p = (q) => deltas[Math.min(deltas.length - 1, Math.floor(deltas.length * q))];
        const l = window.__welt.liveStats();
        resolve({
          frames: deltas.length,
          fps: +(deltas.length * 1000 / (now - start)).toFixed(1),
          medianMs: +p(0.5).toFixed(2),
          p95Ms: +p(0.95).toFixed(2),
          maxMs: +(deltas[deltas.length - 1]).toFixed(2),
          draws: l?.draws, triangles: l?.layers,
        });
      }
    }
    requestAnimationFrame(frame);
  }), ms);
}

async function place(page, site, dist) {
  await page.evaluate(({ site, dist }) => {
    const w = window.__welt;
    w.cam.x = site.x;
    w.cam.z = site.z;
    w.cam.y = w.groundAt(site.x, site.z);
    w.cam.yaw = site.yaw;
    w.cam.pitch = site.pitch;
    w.cam.lift = 0;
    w.cam.dist = dist;
    w.liveReplan();
  }, { site, dist });
  // Close-up cameras (Bewuchs) need less time to fill their small plan.
  const close = site.dist !== undefined;
  const quiet = await settle(page, { minMs: close ? 6000 : 12000, capMs: 240000 });
  await page.waitForTimeout(900);
  return quiet;
}

async function openRegion(browser, stand, region) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (error) => errors.push(String(error)));
  page.on('console', (msg) => { if (msg.type() === 'error') errors.push(msg.text()); });
  const started = Date.now();
  await page.goto(`http://127.0.0.1:${STANDS[stand]}/?region=${region}`, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state?.meta, null, { timeout: 60000 });
  const metaWall = Date.now() - started;
  const firstLive = page.waitForFunction(() => {
    const l = window.__welt?.liveStats?.();
    return l && l.draws > 0 && l.blocks >= 20 ? performance.now() : false;
  }, null, { timeout: 180000, polling: 100 }).then((h) => h.jsonValue()).catch(() => null);
  const terrainOk = await page.waitForFunction(() => Boolean(window.__welt?.state?.terrainReady),
    null, { timeout: 120000 }).then(() => true).catch(() => false);
  const terrainMs = await page.evaluate(() => performance.now());
  await mkdir(join(OUT, 'bilder', stand), { recursive: true });
  await page.screenshot({ path: join(OUT, 'bilder', stand, `region-${region}-0-platzhalter.png`) });
  const firstMs = await firstLive;
  await page.waitForTimeout(300);
  await page.screenshot({ path: join(OUT, 'bilder', stand, `region-${region}-1-erstes-bild.png`) });
  await page.addStyleTag({ content: `
    body > header, body > .werkzeuge, body > footer { display: none !important; }
    #marker, #minimap, #marker-karte { display: none !important; }` });
  const quiet = await settle(page, { minMs: 12000, capMs: 180000 });
  await page.waitForTimeout(1000);
  const state = await snapshot(page);
  const perf = await measure(page);
  await page.locator('#szene').screenshot({ path: join(OUT, 'bilder', stand, `region-${region}-2-live.png`) });
  const result = {
    cold: {
      metaWallMs: metaWall,
      terrainMs: terrainMs === null ? null : Math.round(terrainMs),
      terrainReady: terrainOk,
      firstLiveMs: firstMs === null ? null : Math.round(firstMs),
      firstLiveWallMs: firstMs === null ? null : Date.now() - started,
    },
    state, perf, quiet: quiet.complete, loadMs: quiet.loadMs, loading: quiet.state,
    errors: errors.slice(0, 8),
  };
  await context.close();
  return result;
}

async function openSite(browser, stand, site) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (error) => errors.push(String(error)));
  page.on('console', (msg) => { if (msg.type() === 'error') errors.push(msg.text()); });
  await page.goto(`http://127.0.0.1:${STANDS[stand]}/?region=${site.region}`, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state?.meta, null, { timeout: 60000 });
  await page.waitForFunction(() => window.__welt?.state?.terrainReady, null, { timeout: 120000 });
  await page.addStyleTag({ content: `
    body > header, body > .werkzeuge, body > footer { display: none !important; }
    #marker, #minimap, #marker-karte { display: none !important; }` });
  await page.waitForFunction(() => {
    const w = window.__welt; const l = w?.liveStats?.();
    const b = w?.bewuchsStats ? w.bewuchsStats() : null;
    return l && l.ready && l.draws > 0 && !l.pending && (b === null || b.ready || b.error);
  }, null, { timeout: 180000 });
  await mkdir(join(OUT, 'bilder', stand), { recursive: true });
  const rows = {};
  const distances = site.dist !== undefined ? [site.dist] : site.distances;
  for (const dist of distances) {
    const quiet = await place(page, site, dist);
    const state = await snapshot(page);
    const perf = await measure(page);
    rows[dist] = { state, perf, quiet: quiet.complete, loadMs: quiet.loadMs, loading: quiet.state };
    await page.locator('#szene').screenshot({
      path: join(OUT, 'bilder', stand, `${site.name}-d${String(dist).replace('.', '_')}.png`),
    });
  }
  await context.close();
  return { rows, errors: errors.slice(0, 8) };
}

async function storedPreference(browser, stand) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (error) => errors.push(String(error)));
  await page.goto(`http://127.0.0.1:${STANDS[stand]}/?region=1`, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state?.meta, null, { timeout: 60000 });
  const out = {};
  for (const value of ['radar', 'bake']) {
    await page.evaluate((v) => localStorage.setItem('mql.welt.bodenmodus', v), value);
    await page.reload({ waitUntil: 'load' });
    await page.waitForFunction(() => window.__welt?.state?.meta, null, { timeout: 60000 });
    await page.waitForTimeout(6000);
    out[value] = await page.evaluate(() => {
      const w = window.__welt; const s = w.state; const l = w.liveStats?.() || null;
      return { groundMode: s.groundMode, liveOn: s.liveOn, groundOn: s.groundOn,
        blocks: l?.blocks || 0, draws: l?.draws || 0,
        liveOnBefore: null, stored: localStorage.getItem('mql.welt.bodenmodus') };
    });
    out[value].errors = errors.slice(0, 4);
  }
  await context.close();
  return out;
}

async function regionSwitch(browser, stand) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (error) => errors.push(String(error)));
  await page.goto(`http://127.0.0.1:${STANDS[stand]}/?region=1`, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state?.meta, null, { timeout: 60000 });
  await page.waitForFunction(() => window.__welt?.liveStats?.()?.draws > 0, null, { timeout: 180000 });
  const out = {};
  for (const region of [3, 14, 6, 1]) {
    await page.evaluate((want) => {
      const w = window.__welt;
      const entry = w.findEntry((unter, gebiet, reg) =>
        ((unter.region || gebiet.region || reg.region) === want));
      if (entry) w.setEntry(entry);
    }, region);
    await page.waitForFunction((want) => {
      const l = window.__welt?.liveStats?.();
      return l && l.region === want && l.draws > 0 && l.pending === 0 && !l.layerPending;
    }, region, { timeout: 180000 }).catch(() => {});
    await page.waitForTimeout(1500);
    out[region] = await page.evaluate(() => {
      const w = window.__welt; const s = w.state; const l = w.liveStats();
      return { groundMode: s.groundMode, liveOn: s.liveOn, region: s.region,
        liveRegion: l?.region || null, blocks: l?.blocks || 0, draws: l?.draws || 0,
        livePressed: document.getElementById('liveboden')?.getAttribute('aria-pressed') ?? null };
    });
    out[region].errors = errors.slice(0, 4);
  }
  await context.close();
  return out;
}

async function flight(browser, stand) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (error) => errors.push(String(error)));
  await page.goto(`http://127.0.0.1:${STANDS[stand]}/?region=1`, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state?.meta, null, { timeout: 60000 });
  await page.addStyleTag({ content: `
    body > header, body > .werkzeuge, body > footer { display: none !important; }
    #marker, #minimap, #marker-karte { display: none !important; }` });
  await page.waitForFunction(() => window.__welt?.liveStats?.()?.draws > 0, null, { timeout: 180000 });
  await page.evaluate(() => {
    const w = window.__welt;
    w.cam.x = -51.22; w.cam.z = -30.64; w.cam.y = w.groundAt(-51.22, -30.64) + 18;
    w.cam.dist = 3; w.cam.pitch = 0.5; w.cam.yaw = 0.4;
    w.flugStarten(); w.flug.tempo = 9;
  });
  await pause(7000);
  const state = await page.evaluate(() => {
    const w = window.__welt; const l = w.liveStats();
    return { groundMode: w.state.groundMode, liveOn: w.state.liveOn, flugAn: w.flug.an,
      blocks: l.blocks, draws: l.draws, pos: w.flug.pos.map((v) => +v.toFixed(1)) };
  });
  await page.locator('#szene').screenshot({ path: join(OUT, 'bilder', stand, 'flug.png') });
  await page.evaluate(() => window.__welt.flugBeenden());
  await context.close();
  return { ...state, errors: errors.slice(0, 4) };
}

// The first page load of a server process reads the region's whole block list
// from disk; that start-up would sit inside the first cold-start number. One
// warm-up load per stand keeps the cold numbers comparable.
async function warmUp(browser, stand) {
  const context = await browser.newContext({ viewport: { width: 800, height: 600 }, deviceScaleFactor: 1 });
  const page = await context.newPage();
  await page.goto(`http://127.0.0.1:${STANDS[stand]}/?region=1`, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state?.meta, null, { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(9000);
  await context.close();
}

(async () => {
  await mkdir(join(OUT, 'bilder'), { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  try {
    for (const stand of Object.keys(STANDS)) {
      if (!report.warmup?.[stand]) {
        await warmUp(browser, stand);
        report.warmup ||= {};
        report.warmup[stand] = Date.now();
        await writeFile(FILE, JSON.stringify(report, null, 1));
      }
    }
    report.regionen ||= {};
    for (const [index, region] of REGIONEN.entries()) {
      report.regionen[region] ||= {};
      const order = index % 2 ? ['nachher', 'vorher'] : ['vorher', 'nachher'];
      for (const stand of order) {
        if (report.regionen[region][stand]?.perf) {
          console.log('REGION', region, stand, 'schon gemessen');
          continue;
        }
        const r = await openRegion(browser, stand, region);
        report.regionen[region][stand] = r;
        await writeFile(FILE, JSON.stringify(report, null, 1));
        console.log('REGION', region, stand, JSON.stringify(r.cold),
          JSON.stringify({ mode: r.state.groundMode, blocks: r.state.blocks, draws: r.perf.draws,
            tris: r.perf.triangles, fps: r.perf.fps, p95: r.perf.p95Ms,
            bake: r.state.bakeButton, radar: r.state.radarButton }));
      }
    }
    report.sites ||= {};
    for (const [index, site] of SITES.entries()) {
      report.sites[site.name] ||= {};
      const order = index % 2 ? ['nachher', 'vorher'] : ['vorher', 'nachher'];
      for (const stand of order) {
        if (report.sites[site.name][stand]?.rows) {
          console.log('SITE', site.name, stand, 'schon gemessen');
          continue;
        }
        const r = await openSite(browser, stand, site);
        report.sites[site.name][stand] = r;
        await writeFile(FILE, JSON.stringify(report, null, 1));
        for (const [dist, row] of Object.entries(r.rows)) {
          console.log('SITE', site.name, dist, stand, JSON.stringify({
            draws: row.perf.draws, tris: row.perf.triangles, fps: row.perf.fps,
            p95: row.perf.p95Ms, mode: row.state.groundMode, blocks: row.state.blocks,
            bewuchsTris: row.state.bewuchs?.triangles, objTris: row.state.objects?.triangles,
            objects: row.state.objects?.drawn }));
        }
      }
    }
    report.merker ||= {};
    for (const stand of Object.keys(STANDS)) {
      if (report.merker[stand]) continue;
      report.merker[stand] = await storedPreference(browser, stand);
      console.log('MERKER', stand, JSON.stringify(report.merker[stand]));
      await writeFile(FILE, JSON.stringify(report, null, 1));
    }
    report.wechsel ||= {};
    for (const stand of Object.keys(STANDS)) {
      if (report.wechsel[stand]) continue;
      report.wechsel[stand] = await regionSwitch(browser, stand);
      console.log('WECHSEL', stand, JSON.stringify(report.wechsel[stand]));
      await writeFile(FILE, JSON.stringify(report, null, 1));
    }
    report.flug ||= {};
    for (const stand of Object.keys(STANDS)) {
      if (report.flug[stand]) continue;
      report.flug[stand] = await flight(browser, stand);
      console.log('FLUG', stand, JSON.stringify(report.flug[stand]));
      await writeFile(FILE, JSON.stringify(report, null, 1));
    }
    await writeFile(FILE, JSON.stringify(report, null, 1));
    console.log('FERTIG');
  } finally {
    await browser.close();
  }
})().catch(async (error) => {
  console.error(error);
  try { await writeFile(FILE, JSON.stringify(report, null, 1)); } catch (_) {}
  process.exit(1);
});
