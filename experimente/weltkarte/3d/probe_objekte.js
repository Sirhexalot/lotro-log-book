/* Object pass probe: per distance and per region, the draw/instance/triangle
 * numbers of the streamed object layer, plus the frame ride for popping.
 *
 * Serves the same package as serve_welt.py. The camera sits on the block from
 * umbau_ziele.py (one house and as many trees as possible) so every region is
 * measured at a comparable spot.
 *
 *   python3 experimente/weltkarte/3d/serve_welt.py
 *   LLB_PROBE_REGION=1 NODE_PATH=/opt/homebrew/lib/node_modules \
 *     node experimente/weltkarte/3d/probe_objekte.js
 */
const { chromium } = require('playwright');
const { mkdir, writeFile, readFile } = require('node:fs/promises');
const { homedir } = require('node:os');
const { join } = require('node:path');

const BASE = process.env.LLB_PROBE_BASE || process.env.LLB_WELT_URL || 'http://127.0.0.1:8840/';
const LABEL = process.env.LLB_PROBE_LABEL || 'vorher';
const REGION = Number(process.env.LLB_PROBE_REGION || 1);
const OUT = process.env.LLB_PROBE_OUT
  || join(homedir(), '.cache', 'llb-objekte', 'umbau', 'bilder');
const ZIELE = join(homedir(), '.cache', 'llb-objekte', 'umbau', 'ziele.json');
const DISTANCES = (process.env.LLB_PROBE_DISTANCES || '1.5,3,8,16')
  .split(',').map(Number);
const RIDE = (process.env.LLB_PROBE_RIDE || '0,0.5,1,1.5,2,3,4,5,6,8,10,12,14,16')
  .split(',').map(Number);
const HOLD = (process.env.LLB_PROBE_HOLD || '0.5,1.5,3,5,8,16')
  .split(',').map(Number);
const RIDE_STEP_MS = Number(process.env.LLB_PROBE_RIDE_MS || 900);

async function settle(page, ms = 3000) {
  await page.waitForFunction((ms) => {
    const l = window.__welt.liveStats();
    const o = window.__welt.state.objekte;
    if (!l || !l.ready || l.pending !== 0) return false;
    if ('farReady' in l && !l.farReady && l.farDraws > 0) return false;
    if (l.layerPending) return false;
    if (o.pool && (o.blockLoading || o.meshLoading || o.textureUploading)) return false;
    if (o.meshWant && o.meshWant.size) return false;
    if (o.textureUploads && o.textureUploads.length) return false;
    if (o.stagePending && o.stagePending.size) return false;
    if (o.stageWant && o.stageWant.size) return false;
    const now = window.__settle || (window.__settle = { key: '', since: 0 });
    const key = l.blocks + ':' + (o.drawn || 0) + ':' + (o.draws || 0)
      + ':' + (o.meshes ? o.meshes.size : 0) + ':' + (o.blocks ? o.blocks.size : 0);
    if (now.key !== key) {
      now.key = key;
      now.since = performance.now();
      return false;
    }
    return performance.now() - now.since > ms;
  }, ms, { timeout: 300000, polling: 250 });
}

async function stats(page) {
  return page.evaluate(() => {
    const o = window.__welt.state.objekte;
    const byStage = {};
    let stageMeshes = 0;
    for (const batch of o.batches.values()) {
      if (!batch.count) continue;
      stageMeshes += 1;
      if (batch.levels) {
        for (let level = 0; level < batch.levels.length; level += 1) {
          const row = batch.levels[level];
          if (row && row.count) byStage[level] = (byStage[level] || 0) + row.count;
        }
      } else if (batch.mesh) {
        const level = batch.mesh.stage ?? 0;
        byStage[level] = (byStage[level] || 0) + batch.count;
      }
    }
    let rows = 0;
    let sum = 0;
    let bad = 0;
    const triByKind = new Array(o.drawnByKind.length).fill(0);
    const byKind = new Array(o.drawnByKind.length).fill(0);
    const byKindStage = {};
    const triByKindStage = {};
    for (const batch of o.batches.values()) {
      if (!batch.count) continue;
      const kind = (batch.mesh && batch.mesh.entry.k[0]) || 0;
      if (batch.levels) {
        for (let level = 0; level < batch.levels.length; level += 1) {
          const slot = batch.levels[level];
          const stage = batch.mesh.stages[level];
          if (!slot || !slot.count || !stage) continue;
          triByKind[kind] += slot.count * stage.count / 3;
          byKind[kind] += slot.count;
          const key = kind + '/' + level;
          byKindStage[key] = (byKindStage[key] || 0) + slot.count;
          triByKindStage[key] = (triByKindStage[key] || 0) + slot.count * stage.count / 3;
        }
      }
    }
    for (const block of o.blocks.values()) rows += (block.rows || []).length;
    for (const batch of o.batches.values()) {
      if (!batch.count) continue;
      sum += batch.count;
      if (batch.mesh && !batch.mesh.stages.length) bad += batch.count;
    }
    return {
      drawn: o.drawn, draws: o.draws, triangles: o.triangles,
      batchSum: sum, batchBad: bad, triByKind, byKind, byKindStage, triByKindStage,
      drawnBlocks: o.drawnBlocks, batches: o.batches.size, stageMeshes,
      byStage, rows,
      lodSwitches: o.lodSwitches, lastFrameSwitches: o.lastFrameSwitches,
      meshes: o.meshes.size, meshBytes: o.meshBytes,
      textureReady: o.textureReady, textureBytes: o.textureBytes,
      textureArrays: o.textureArrays.map((a) => ({ size: a.size, layers: a.layers })),
      poolLoads: o.poolLoads || 0, poolBytes: o.poolBytes || 0,
      meshRequests: o.meshRequests || 0, meshStageRequests: o.meshStageRequests || 0,
      textureRequests: o.textureRequests || 0,
      blocks: o.blocks.size, blockLoading: o.blockLoading || 0,
      pendingStages: o.stagePending ? o.stagePending.size : 0,
      stageWant: o.stageWant ? o.stageWant.size : 0,
      meshWant: o.meshWant ? o.meshWant.size : 0,
      textureUploads: o.textureUploads ? o.textureUploads.length : 0,
      meshLoading: o.meshLoading || 0,
      textureUploading: o.textureUploading || 0,
      gpuMiB: +((o.meshBytes + o.textureBytes) / 1048576).toFixed(1),
      region: window.__welt.state.region,
    };
  });
}

async function steadyStats(page) {
  let last = null;
  for (let i = 0; i < 60; i += 1) {
    last = await stats(page);
    const busy = last.blockLoading || last.meshLoading || last.textureUploading
      || last.meshWant || last.stageWant || last.pendingStages || last.textureUploads;
    if (!busy && last.drawn > 0 && last.drawn === last.batchSum) return last;
    await page.waitForTimeout(400);
  }
  return last;
}

async function contact(page, spot, radius = 1.2) {
  return page.evaluate(({ spot, radius }) => {
    const o = window.__welt.state.objekte;
    const rows = [];
    for (const block of o.blocks.values()) {
      if (Math.abs(block.x - spot.x) > radius + 0.6 || Math.abs(block.z - spot.z) > radius + 0.6) continue;
      for (const row of block.rows || []) {
        if (row.kind !== 0 && row.kind !== 1) continue;
        if (Math.hypot(row.x - spot.x, row.z - spot.z) > radius) continue;
        const entry = o.pool.meshes[row.mesh];
        const foot = row.y + entry.b[1] * row.attrs[8];
        const ground = window.__welt.surfaceAt(row.x, row.z);
        if (!Number.isFinite(ground)) continue;
        rows.push({ kind: row.kind, mesh: entry.id, foot: +foot.toFixed(4), ground: +ground.toFixed(4), delta: +(foot - ground).toFixed(4) });
      }
    }
    const deltas = rows.map((row) => Math.abs(row.delta)).sort((a, b) => a - b);
    const pick = (share) => deltas.length ? deltas[Math.min(deltas.length - 1, Math.floor(deltas.length * share))] : null;
    return {
      rows: rows.length,
      houses: rows.filter((row) => row.kind === 0).length,
      trees: rows.filter((row) => row.kind === 1).length,
      under005: rows.filter((row) => Math.abs(row.delta) < 0.05).length,
      median: pick(0.5), p95: pick(0.95), max: deltas.length ? deltas[deltas.length - 1] : null,
      worst: rows.slice().sort((a, b) => Math.abs(b.delta) - Math.abs(a.delta)).slice(0, 3),
    };
  }, { spot, radius });
}

async function place(page, target, distance) {
  await page.evaluate(({ target, distance }) => {
    const { cam } = window.__welt;
    cam.x = target.x; cam.z = target.z;
    cam.y = window.__welt.groundAt(cam.x, cam.z);
    cam.yaw = 0.35; cam.pitch = 0.42; cam.dist = distance; cam.lift = 0;
  }, { target, distance });
  await page.waitForTimeout(120);
  await page.evaluate(() => { window.__welt.liveReplan?.(); });
}

(async () => {
  await mkdir(OUT, { recursive: true });
  const ziele = JSON.parse(await readFile(ZIELE, 'utf8'));
  const region = ziele[String(REGION)];
  const spots = region?.spots || (region ? [region] : []);
  if (!spots.length) throw new Error('kein Ziel für Region ' + REGION);
  // The pre-work numbers were taken over Bree at this camera; the milestone
  // compares against them, so region 1 keeps that spot as its ride target.
  const BREE = { block: 'bree', x: -51.22, z: -30.64 };
  if (REGION === 1) spots.unshift(BREE);
  const target = REGION === 1 ? BREE : spots[0];
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const errors = [];
  page.on('pageerror', (error) => errors.push(String(error)));
  page.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()); });
  const started = Date.now();
  await page.goto(BASE, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state?.meta, null, { timeout: 60000 });
  const entrySet = await page.evaluate((region) => {
    const entry = window.__welt.findEntry((unter, gebiet) =>
      (unter.region || gebiet.region) === region);
    if (!entry) return false;
    window.__welt.setEntry(entry);
    return entry.unter.name;
  }, REGION);
  if (!entrySet) throw new Error('keine Region ' + REGION + ' im Katalog');
  // Cold start: time until the object layer has drawn its first complete frame.
  const usable = await page.waitForFunction(() => {
    const o = window.__welt.state.objekte;
    return o.pool && o.drawn > 0 && !o.blockLoading ? performance.now() : false;
  }, null, { timeout: 180000 }).then((handle) => handle.jsonValue()).catch(() => null);
  const result = { region: REGION, entry: entrySet, target, spots, spotShots: {}, distances: {} };

  const KURZ = Boolean(process.env.LLB_PROBE_KURZ);
  for (const spot of KURZ ? [] : spots) {
    result.spotShots[spot.block] = {};
    for (const distance of [1.5, 8]) {
      await place(page, spot, distance);
      await settle(page);
      await page.waitForTimeout(600);
      const s = await steadyStats(page);
      await page.screenshot({
        path: join(OUT, `obj-${LABEL}-r${REGION}-${spot.block}-${distance}.png`),
      });
      result.spotShots[spot.block][distance] = s;
      console.log('SPOT', LABEL, 'r' + REGION, spot.block, distance, JSON.stringify({
        house: spot.house, tree: spot.tree, drawn: s.drawn, draws: s.draws,
        triangles: s.triangles, byStage: s.byStage,
      }));
      if (distance === 1.5) result.spotShots[spot.block].contact = await contact(page, spot);
    }
  }

  for (const distance of DISTANCES) {
    await place(page, target, distance);
    await settle(page);
    await page.waitForTimeout(600);
    const s = await steadyStats(page);
    await page.screenshot({ path: join(OUT, `obj-${LABEL}-r${REGION}-${distance}.png`) });
    result.distances[distance] = s;
    console.log('OBJ', LABEL, 'r' + REGION, distance, JSON.stringify({
      drawn: s.drawn, draws: s.draws, triangles: s.triangles,
      byStage: s.byStage, meshes: s.meshes, gpuMiB: s.gpuMiB,
    }));
  }

  // Ride from near to far in small steps: the instance and triangle counts
  // name a pop as a jump that the distance step cannot explain.
  if (KURZ) {
    await writeFile(join(OUT, `probe-objekte-${LABEL}-r${REGION}.json`),
      JSON.stringify(result, null, 1));
    await browser.close();
    return;
  }
  await place(page, target, RIDE[0]);
  await settle(page);
  result.ride = [];
  for (const distance of RIDE) {
    await place(page, target, distance);
    await page.waitForTimeout(RIDE_STEP_MS);
    const s = await stats(page);
    result.ride.push({ distance, drawn: s.drawn, draws: s.draws, triangles: s.triangles, byStage: s.byStage });
    if (HOLD.includes(distance)) {
      await settle(page);
      await steadyStats(page);
      await page.screenshot({ path: join(OUT, `obj-${LABEL}-r${REGION}-fahrt-${distance}.png`) });
    }
  }
  const distances = await page.evaluate(() => {
    const o = window.__welt.state.objekte;
    const first = {};
    for (const block of o.blocks.values()) {
      for (const row of block.rows || []) {
        if (first[row.mesh] === undefined) first[row.mesh] = row.distance;
      }
    }
    return Object.keys(first).length;
  });
  result.usableMs = usable === null ? null : Math.round(usable);
  result.usableWall = Date.now() - started;
  result.stageMeshes = distances;
  result.errors = errors;
  // Back down again: the reverse ride must end where the forward ride started
  // (the pre-work's stuck stage showed up exactly here).
  result.zurueck = [];
  for (const distance of [16, 8, 3, 1.5, 0.5]) {
    await place(page, target, distance);
    await page.waitForTimeout(RIDE_STEP_MS);
    const s = await stats(page);
    result.zurueck.push({ distance, drawn: s.drawn, draws: s.draws, triangles: s.triangles, byStage: s.byStage });
  }
  await settle(page);
  result.zurueck.push({ distance: 0.5, settled: await stats(page) });
  await writeFile(join(OUT, `probe-objekte-${LABEL}-r${REGION}.json`),
    JSON.stringify(result, null, 1));
  console.log('COLD', LABEL, 'r' + REGION, 'usable', result.usableMs, 'ms');
  console.log('OBJ', LABEL, 'r' + REGION, 'fertig, Fehler', errors.length);
  await browser.close();
  if (errors.length) {
    console.log(errors.slice(0, 8).join('\n'));
    process.exitCode = 1;
  }
})();
