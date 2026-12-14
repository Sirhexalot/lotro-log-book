/* Flight controls: paired frame-rate measurement and a scripted flight into a
 * slope. Runs unchanged against the viewer before and after the change; the
 * flight part only runs when the viewer exposes the flight API.
 *
 *   python3 experimente/weltkarte/3d/serve_welt.py --port 8845 --welt <before>
 *   python3 experimente/weltkarte/3d/serve_welt.py --port 8844 --welt <after>
 *   NODE_PATH=/opt/homebrew/lib/node_modules LLB_FLUG_URL=http://127.0.0.1:8845/ \
 *     node experimente/weltkarte/3d/probe_flugsteuerung.js vorher
 *
 * Writes JSON and images under ~/.cache/llb-boden-back/flug/.
 */
const { chromium } = require('playwright');
const { mkdir, writeFile } = require('node:fs/promises');
const { homedir, loadavg } = require('node:os');
const { join } = require('node:path');

const MODUS = process.argv[2] === 'nachher' ? 'nachher' : 'vorher';
const BASE = process.env.LLB_FLUG_URL || 'http://127.0.0.1:8844/';
const OUT = process.env.LLB_FLUG_AUSGABE || join(homedir(), '.cache', 'llb-boden-back', 'flug');
const BILDER = join(OUT, 'bilder', MODUS);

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
  await page.waitForTimeout(400);
}

// A teleport to a distant hill needs the streamer to catch up before the
// flight can start: built terrain, a real ground height under the point and a
// quiet block count.
async function settleOrt(page, x, z) {
  await page.waitForFunction(({ x, z }) => {
    const w = window.__welt;
    const l = w.liveStats();
    if (!l || !l.ready || l.pending !== 0 || l.layerPending) return false;
    if (w.state.draws < 20) return false;
    if (!(w.groundAt(x, z, true) > 0)) return false;
    const now = window.__ort || (window.__ort = { n: -1, since: 0 });
    if (now.n !== l.blocks) {
      now.n = l.blocks;
      now.since = performance.now();
      return false;
    }
    return performance.now() - now.since > 900;
  }, { x, z }, { timeout: 240000, polling: 250 });
  await page.waitForTimeout(400);
}

// Frame intervals from requestAnimationFrame. The same route in both runs:
// idle, then a slow glide that keeps streaming awake.
async function messen(page, frames, schritt) {
  return page.evaluate(({ frames, schritt }) => new Promise((resolve) => {
    const cam = window.__welt.cam;
    const gaps = [];
    let last = performance.now();
    let i = 0;
    const tick = (now) => {
      gaps.push(now - last);
      last = now;
      if (schritt) {
        cam.x += schritt[0];
        cam.z += schritt[1];
      }
      i += 1;
      if (i < frames) {
        requestAnimationFrame(tick);
        return;
      }
      const list = gaps.slice(6).sort((a, b) => a - b);
      const q = (p) => list[Math.min(list.length - 1, Math.floor(p * list.length))];
      resolve({
        frames: list.length,
        median: +q(0.5).toFixed(2),
        p95: +q(0.95).toFixed(2),
        max: +list[list.length - 1].toFixed(2),
        fps: +(1000 / q(0.5)).toFixed(1),
      });
    };
    requestAnimationFrame(tick);
  }), { frames, schritt });
}

// Highest-relief blocks in the loaded height data, each with a downhill
// launch point six units out. Several candidates let the probe pick a slope
// without a tree canopy in the way.
async function huegel(page) {
  return page.evaluate(() => {
    const info = window.__welt;
    const meta = info.state.meta;
    const v = (meta.scales || {})[String(info.state.region)] || meta.height.vertical;
    const ORIGIN = [-146.8, -124.4];
    const BLOCK = 0.8;
    const SAMPLE = BLOCK / 32;
    const alle = [];
    let low = 1e9;
    let high = -1e9;
    for (const [key, arr] of info.state.heights) {
      const [bx, by] = key.split(',').map(Number);
      let mn = 1e9;
      let mx = -1e9;
      let mi = 0;
      let mj = 0;
      for (let j = 0; j < 33; j += 1) {
        for (let i = 0; i < 33; i += 1) {
          const h = arr[j * 33 + i];
          if (h < mn) mn = h;
          if (h > mx) { mx = h; mi = i; mj = j; }
        }
      }
      if (mn < low) low = mn;
      if (mx > high) high = mx;
      alle.push({
        bx, by, relief: +((mx - mn) * v).toFixed(4),
        x: +(ORIGIN[0] + bx * BLOCK + mi * SAMPLE).toFixed(3),
        z: +(ORIGIN[1] + by * BLOCK + mj * SAMPLE).toFixed(3),
      });
    }
    alle.sort((a, b) => b.relief - a.relief);
    const liste = [];
    for (const best of alle.slice(0, 12)) {
      let start = null;
      for (let k = 0; k < 16; k += 1) {
        const a = (k / 16) * Math.PI * 2;
        const x = +(best.x + Math.cos(a) * 6).toFixed(3);
        const z = +(best.z + Math.sin(a) * 6).toFixed(3);
        const g = info.groundAt(x, z, true);
        if (!start || g < start.g) start = { x, z, g };
      }
      liste.push({
        bx: best.bx, by: best.by, relief: best.relief,
        summit: { x: best.x, z: best.z, ground: +info.groundAt(best.x, best.z, true).toFixed(3) },
        start: { x: start.x, z: start.z, ground: +start.g.toFixed(3) },
      });
    }
    return liste.length
      ? { terrain: { min: +(low * v).toFixed(3), max: +(high * v).toFixed(3) },
          blocks: info.state.heights.size, liste }
      : null;
  });
}

async function ansicht(page, bericht) {
  const cam = () => page.evaluate(() => {
    const c = window.__welt.cam;
    return { x: c.x, z: c.z, yaw: c.yaw, pitch: c.pitch, dist: c.dist };
  });
  const before = await cam();
  // Drag rotates the view; a marker must not swallow the stage gesture.
  await page.mouse.move(720, 450);
  await page.mouse.down();
  for (let i = 1; i <= 10; i += 1) await page.mouse.move(720 + i * 12, 450 + i * 2);
  await page.mouse.up();
  await page.waitForTimeout(120);
  const after = await cam();
  bericht.ziehen = {
    dYaw: +(after.yaw - before.yaw).toFixed(4),
    dPitch: +(after.pitch - before.pitch).toFixed(4),
  };
  await page.screenshot({ path: join(BILDER, 'ziehen.png') });

  await page.mouse.move(720, 450);
  await page.mouse.wheel(0, -400);
  await page.waitForTimeout(150);
  const zoomed = await cam();
  bericht.zoom = { distBefore: +after.dist.toFixed(3), distAfter: +zoomed.dist.toFixed(3) };

  await page.click('#zurueck');
  await page.waitForTimeout(400);
  const fitted = await cam();
  bericht.einpassen = { dist: +fitted.dist.toFixed(3), moved: +Math.hypot(fitted.x - zoomed.x, fitted.z - zoomed.z).toFixed(3) };

  // A marker click opens the card; the stage handler must ignore that click.
  // The marker layer keeps dots for far places off-screen, so pick a visible one.
  const punkt = await page.evaluate(() => {
    for (const el of document.querySelectorAll('#marker .marker')) {
      const r = el.getBoundingClientRect();
      if (r.width && r.left > 30 && r.top > 30 && r.right < innerWidth - 30
        && r.bottom < innerHeight - 30) {
        return { x: r.left + r.width / 2, y: r.top + r.height / 2 };
      }
    }
    return null;
  });
  let sichtbar = 0;
  if (punkt) {
    await page.mouse.click(punkt.x, punkt.y);
    await page.waitForTimeout(150);
    sichtbar = await page.evaluate(() => (document.getElementById('marker-karte').hidden ? 0 : 1));
  }
  bericht.marker = { gefunden: Boolean(punkt), karteOffen: sichtbar };
  if (sichtbar) await page.click('#mk-zu');
}

// Scripted flight with a fixed step, independent of the render loop.
async function schritte(page, plan) {
  return page.evaluate((plan) => {
    const w = window.__welt;
    const log = [];
    if (plan.start) {
      w.flug.pos[0] = plan.start[0];
      w.flug.pos[1] = plan.start[1];
      w.flug.pos[2] = plan.start[2];
      w.flug.yaw = plan.start[3];
      w.flug.pitch = plan.start[4] || 0;
      w.flug.tempo = plan.start[5] || 3;
      w.flug.roll = 0;
      w.flug.hoch = 0;
      w.flug.kontakt = false;
      w.flug.reserve = Infinity;
      w.flug.abstand = Infinity;
    }
    for (let i = 0; i < plan.steps.length; i += 1) {
      const step = plan.steps[i];
      if (step.zeiger) w.flug.zeiger = { x: step.zeiger[0], y: step.zeiger[1] };
      if (step.tempo !== undefined) w.flug.tempo = step.tempo;
      w.flugSchritt(step.dt, step.keys || []);
      if (step.log) {
        log.push(w.flugProtokoll());
      }
    }
    return log;
  }, plan);
}

(async () => {
  await mkdir(BILDER, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const errors = [];
  page.on('pageerror', (error) => errors.push(String(error)));
  page.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()); });
  await page.goto(BASE, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state?.meta, null, { timeout: 60000 });
  await settle(page);

  const report = { modus: MODUS, url: BASE, errors: [] };
  report.lastStart = loadavg().map((v) => +v.toFixed(2));
  report.last = await page.evaluate(() => {
    const c = navigator.hardwareConcurrency;
    return { kerne: c, dpr: window.devicePixelRatio };
  });
  const cam = await page.evaluate(() => {
    const c = window.__welt.cam;
    return { x: c.x, z: c.z, yaw: c.yaw, pitch: c.pitch, dist: c.dist };
  });
  const setCam = (state) => page.evaluate((s) => {
    const c = window.__welt.cam;
    Object.assign(c, s);
  }, state);

  await page.screenshot({ path: join(BILDER, 'ansicht.png') });
  report.huegel = await huegel(page);
  report.flugApi = await page.evaluate(() => typeof window.__welt.flugStarten === 'function');

  await ansicht(page, report);
  await setCam(cam);
  report.bildrate = {};
  report.bildrate.idle = await messen(page, 180, null);
  await setCam(cam);
  report.bildrate.glide = await messen(page, 240, [0.012, 0.006]);
  await setCam(cam);

  if (MODUS === 'nachher' && report.flugApi) {
    report.steuerung = {};
    // Enter through the button, as a visitor would.
    await page.click('#fliegen');
    await page.waitForTimeout(250);
    report.steuerung.einstieg = await page.evaluate(() => ({
      an: window.__welt.flug.an,
      verriegelt: document.pointerLockElement === document.getElementById('buehne'),
      gedrueckt: document.getElementById('fliegen').getAttribute('aria-pressed'),
    }));
    await page.screenshot({ path: join(BILDER, 'flug-start.png') });
    // Pointer-lock mouse movement must deflect the virtual stick.
    const zeigerVor = await page.evaluate(() => ({ ...window.__welt.flug.zeiger }));
    await page.mouse.move(760, 470);
    await page.mouse.move(820, 510);
    const zeigerNach = await page.evaluate(() => ({ ...window.__welt.flug.zeiger }));
    report.steuerung.maus = { vor: zeigerVor, nach: zeigerNach };
    await page.waitForTimeout(500);
    report.steuerung.mausNach50 = await page.evaluate(() => ({ ...window.__welt.flug.zeiger }));

    // From here the probe drives the step itself.
    await page.evaluate(() => window.__welt.flugPruefung(true));
    const start = await page.evaluate(() => {
      const f = window.__welt.flug;
      const h = window.__welt.huegelStelle ? window.__welt.huegelStelle() : null;
      return { pos: [...f.pos], yaw: f.yaw, pitch: f.pitch, h };
    });
    // Freeze a known state: 3 units above the entry ground, level flight.
    const ground = await page.evaluate((p) => window.__welt.groundAt(p[0], p[2], true), start.pos);
    await schritte(page, {
      start: [start.pos[0], ground + 3, start.pos[2], 0, 0, 3],
      steps: [],
    });
    const ramp = [];
    for (let k = 0; k < 6; k += 1) {
      const log = await schritte(page, { steps: Array.from({ length: 10 }, () => ({ dt: 1 / 60, keys: ['w'], log: true })) });
      ramp.push(...log);
    }
    report.steuerung.tempoW = ramp.filter((_, i) => i % 10 === 9).map((r) => r.tempo);
    await schritte(page, { start: [start.pos[0], ground + 3, start.pos[2], 0, 0, 6], steps: [] });
    const bremse = [];
    for (let k = 0; k < 6; k += 1) {
      const log = await schritte(page, { steps: Array.from({ length: 10 }, () => ({ dt: 1 / 60, keys: ['s'], log: true })) });
      bremse.push(...log);
    }
    report.steuerung.tempoS = bremse.filter((_, i) => i % 10 === 9).map((r) => r.tempo);
    const dauervoll = await schritte(page, { steps: Array.from({ length: 300 }, () => ({ dt: 1 / 60, keys: ['w'], log: false })) });
    report.steuerung.tempoMax = (await page.evaluate(() => window.__welt.flugProtokoll())).tempo;
    const dauerleer = await schritte(page, { steps: Array.from({ length: 300 }, () => ({ dt: 1 / 60, keys: ['s'], log: false })) });
    report.steuerung.tempoMin = (await page.evaluate(() => window.__welt.flugProtokoll())).tempo;

    // Delta time: same input, different step sizes, same simulated time.
    const lauf = async (dt) => {
      await schritte(page, { start: [start.pos[0], ground + 3, start.pos[2], 0, 0, 2], steps: [] });
      const n = Math.round(2 / dt);
      const log = await schritte(page, { steps: Array.from({ length: n }, () => ({ dt, keys: ['w', 'q'], log: true })) });
      return log[log.length - 1];
    };
    const dt30 = await lauf(1 / 30);
    const dt60 = await lauf(1 / 60);
    const dt120 = await lauf(1 / 120);
    report.steuerung.deltazeit = { dt30, dt60, dt120 };

    // Altitude keys and the hover.
    await schritte(page, { start: [start.pos[0], ground + 2, start.pos[2], 0, 0, 3], steps: [] });
    await schritte(page, { steps: [{ dt: 1 / 60, keys: [], log: false }] });
    report.steuerung.hoeheVor = await page.evaluate(() => window.__welt.flugProtokoll());
    const rauf = await schritte(page, { steps: Array.from({ length: 30 }, () => ({ dt: 1 / 60, keys: ['q'], log: true })) });
    report.steuerung.hoeheQ = rauf[rauf.length - 1];
    const runter = await schritte(page, { steps: Array.from({ length: 30 }, () => ({ dt: 1 / 60, keys: ['e'], log: true })) });
    report.steuerung.hoeheE = runter[runter.length - 1];
    await schritte(page, { steps: Array.from({ length: 40 }, () => ({ dt: 1 / 60, keys: [], log: false })) });
    const hoverStart = await page.evaluate(() => window.__welt.flugProtokoll());
    const hover = await schritte(page, { steps: Array.from({ length: 120 }, () => ({ dt: 1 / 60, keys: [' '], log: true })) });
    report.steuerung.schweben = { vor: hoverStart, nach: hover[hover.length - 1] };

    // Banking: stick at 0.9 for 45 steps, then release.
    await schritte(page, { start: [start.pos[0], ground + 4, start.pos[2], 0, 0, 5], steps: [], });
    await schritte(page, { steps: [{ dt: 1 / 60, zeiger: [0.9, 0], log: false }] });
    const kurve = await schritte(page, { steps: Array.from({ length: 45 }, () => ({ dt: 1 / 60, zeiger: [0.9, 0], log: true })) });
    report.steuerung.kurve = {
      rollEnde: kurve[kurve.length - 1].roll,
      gierRate: kurve[kurve.length - 1].gierRate,
      proben: kurve.filter((_, i) => i % 15 === 14).map((r) => r.roll),
    };
    await page.waitForTimeout(120);
    await page.screenshot({ path: join(BILDER, 'schraeglage.png') });
    const gerade = await schritte(page, { steps: Array.from({ length: 90 }, () => ({ dt: 1 / 60, zeiger: [0, 0], log: true })) });
    report.steuerung.rollZurueck = gerade[gerade.length - 1].roll;
    report.steuerung.gierZurueck = gerade[gerade.length - 1].gierRate;

    // Scripted flight into the steepest loaded slope.
    const hk = await huegel(page);
    if (hk && hk.liste.length) {
      // Prefer a slope whose surroundings carry few objects, so the low pass
      // shows terrain instead of a tree canopy (object collision is out of scope).
      let h = null;
      for (const k of hk.liste.slice(0, 4)) {
        await setCam({ x: k.summit.x, z: k.summit.z, yaw: 0, pitch: 0.9, dist: 4 });
        await settleOrt(page, k.summit.x, k.summit.z);
        const objekte = await page.evaluate((c) => {
          let n = 0;
          for (const b of window.__welt.state.objekte.blocks.values()) {
            if (!b.rows || !b.rows.length) continue;
            if (Math.hypot(b.x - c.x, b.z - c.z) > 6) continue;
            n += b.rows.length;
          }
          return n;
        }, k);
        if (!h || objekte < h.objekte) h = { ...k, objekte };
        if (objekte <= 2000) break;
      }
      report.kollisionWahl = { relief: h.relief, objekte: h.objekte, summit: h.summit };
      // Terrain, not canopy: hide trees and props for the approach pictures.
      for (const id of ['baeume', 'requisiten']) await page.click('#' + id).catch(() => {});
      await setCam({ x: h.start.x, z: h.start.z, yaw: 0, pitch: 0.9, dist: 3 });
      await settleOrt(page, h.start.x, h.start.z);
      const g = await page.evaluate((p) => window.__welt.groundAt(p[0], p[2], true), [h.start.x, h.start.z]);
      const dx = h.summit.x - h.start.x;
      const dz = h.summit.z - h.start.z;
      const yaw = Math.atan2(-dx, dz);
      const startFlug = [h.start.x, g + 1.0, h.start.z, yaw, -0.04, 4];
      await schritte(page, { start: startFlug, steps: [] });
      // One quiet step lets the ground guard take hold before the picture.
      await schritte(page, { steps: [{ dt: 1 / 60, keys: [], log: false }] });
      await page.waitForTimeout(250);
      await page.screenshot({ path: join(BILDER, 'hang-anflug.png') });
      const anflug = [];
      let vorBild = false;
      let i = 0;
      while (i < 900) {
        const log = await schritte(page, { steps: [{ dt: 1 / 60, keys: ['w'], log: true }] });
        anflug.push(log[0]);
        i += 1;
        if (!vorBild && log[0].reserve < 0.25) {
          vorBild = true;
          await page.waitForTimeout(150);
          await page.screenshot({ path: join(BILDER, 'hang-vorher.png') });
        }
        if (log[0].tempo === 0 && anflug.length > 2 && anflug[anflug.length - 2].tempo === 0) break;
      }
      await schritte(page, { steps: Array.from({ length: 40 }, () => ({ dt: 1 / 60, keys: [], log: true })) });
      const stand = await page.evaluate(() => window.__welt.flugProtokoll());
      await page.waitForTimeout(150);
      await page.screenshot({ path: join(BILDER, 'hang-nachher.png') });
      const abstaende = anflug.map((r) => r.abstand);
      for (const id of ['baeume', 'requisiten']) await page.click('#' + id).catch(() => {});
      report.kollision = {
        start: { x: h.start.x, z: h.start.z, y: +startFlug[1].toFixed(3) },
        beruehrung: anflug.find((r) => r.tempo === 0) || null,
        stand,
        minAbstand: +Math.min(...abstaende).toFixed(3),
        schritte: anflug.length,
        protokoll: anflug.filter((_, k) => k % 20 === 0),
      };
    }

    // Leave the flight mode: pointer lock ends, the orbit view comes back.
    await page.evaluate(() => window.__welt.flugPruefung(false));
    await page.keyboard.press('Escape');
    await page.waitForTimeout(300);
    report.steuerung.ende = await page.evaluate(() => ({
      an: window.__welt.flug.an,
      verriegelt: Boolean(document.pointerLockElement),
      gedrueckt: document.getElementById('fliegen').getAttribute('aria-pressed'),
      dist: +window.__welt.cam.dist.toFixed(2),
    }));

    const st = report.steuerung;
    const spanne = (a, b) => Math.abs(a - b) / Math.max(Math.abs(a), Math.abs(b), 1e-9);
    const dt = st.deltazeit;
    report.pruefung = {
      tempoTraegheit: st.tempoW[0] < st.tempoW[5] && st.tempoW[0] > 3,
      tempoGrenzen: st.tempoMax === 14 && st.tempoMin === 0.8,
      schraeglage: st.kurve.gierRate < -0.5 && st.kurve.rollEnde < -0.2,
      geradeaus: Math.abs(st.rollZurueck) < 0.02,
      mausRueckstellung: st.mausNach50.x < st.maus.nach.x * 0.6,
      schweben: Math.abs(st.schweben.nach.y - st.schweben.vor.y) < 1e-6
        && st.schweben.nach.tempo < st.schweben.vor.tempo,
      hoehe: st.hoeheQ.y > st.hoeheVor.y && st.hoeheE.y < st.hoeheQ.y,
      deltazeit: Math.max(spanne(dt.dt30.z, dt.dt60.z), spanne(dt.dt60.z, dt.dt120.z),
        spanne(dt.dt30.y, dt.dt60.y), spanne(dt.dt60.y, dt.dt120.y)) < 0.01,
      flugEnde: st.ende.an === false && st.ende.gedrueckt === 'false',
    };
    if (report.kollision) {
      report.pruefung.abstand = report.kollision.minAbstand >= 1.5 - 0.02;
      report.pruefung.bodenStopp = report.kollision.stand.tempo === 0
        && report.kollision.stand.kontakt === true;
    }
  }

  // Regression checks with the flight mode off, after leaving it.
  if (MODUS === 'nachher') {
    await setCam(cam);
    await page.waitForTimeout(150);
    await ansicht(page, report);
    await setCam(cam);
  }
  report.bildrate.idle2 = await messen(page, 120, null);
  report.lastEnde = loadavg().map((v) => +v.toFixed(2));
  report.errors = errors;
  await writeFile(join(OUT, MODUS + '.json'), JSON.stringify(report, null, 1));
  console.log(JSON.stringify({
    modus: MODUS,
    bildrate: report.bildrate,
    ansicht: report.ziehen && report.zoom,
    steuerung: report.steuerung && {
      einstieg: report.steuerung.einstieg,
      maus: report.steuerung.maus,
      tempoW: report.steuerung.tempoW,
      tempoS: report.steuerung.tempoS,
      tempoMax: report.steuerung.tempoMax,
      tempoMin: report.steuerung.tempoMin,
      deltazeit: report.steuerung.deltazeit,
      kurve: report.steuerung.kurve,
      rollZurueck: report.steuerung.rollZurueck,
      schweben: report.steuerung.schweben,
      ende: report.steuerung.ende,
    },
    pruefung: report.pruefung,
    kollisionWahl: report.kollisionWahl,
    kollision: report.kollision && {
      minAbstand: report.kollision.minAbstand,
      beruehrung: report.kollision.beruehrung,
      stand: report.kollision.stand,
    },
    huegel: report.huegel && { relief: report.huegel.liste[0].relief, terrain: report.huegel.terrain },
    errors: report.errors.slice(0, 4),
  }, null, 1));
  await browser.close();
  if (errors.length) process.exitCode = 1;
})();
