/* Ground-raster diagnosis: one scene, one canvas screenshot per feature
 * switch, plus the geometry the measurement needs (MVP, blocks, heights).
 *
 *   LLB_WELT_URL=http://127.0.0.1:8872/ node experimente/weltkarte/3d/probe_raster2.js
 *
 * Env: NAME (prefix), OUT, X, Z, YAW, PITCH, DIST, LIFT, OBJECTS=0
 *      URLS: pass ?fern=raster for the far-tier variant.
 * The delivered welt.js is served unchanged; the page gets an instrumented copy
 * that only exposes internals (eye, vertical, loadLiveLayers, setGroundMode)
 * and adds a rank-fade override for the counter-proof.
 */
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8872/';
const OUT = process.env.LLB_RASTER_OUT || path.join(process.env.HOME, '.cache', 'llb-boden-back', 'kachelraster');
const NAME = process.env.LLB_RASTER_NAME || 'p';
const POND = [parseFloat(process.env.X || '-50.4363'), parseFloat(process.env.Z || '-28.1375')];
const CAM = {
  yaw: parseFloat(process.env.YAW || '0.4'),
  pitch: parseFloat(process.env.PITCH || '0.95'),
  dist: parseFloat(process.env.DIST || '2.5'),
  lift: parseFloat(process.env.LIFT || '0.6'),
};
const OBJECTS = process.env.OBJECTS !== '0';

const world = process.env.LLB_RASTER_WELT || path.join(process.env.HOME, '.cache', 'llb-raster', 'welt');
let source = fs.readFileSync(path.join(world, 'welt.js'), 'utf8');
function replace(a, b) {
  if (!source.includes(a)) throw new Error('Instrumentierung fehlt: ' + a);
  source = source.replace(a, b);
}
replace('state, cam,', 'state, cam, eye, setGroundMode, parseLivePak, inflateLive, vertical, transform, loadLiveLayers,');
replace('const fade = rank < MITTEL_SCHICHTEN', 'const fade = state.probeAllLayers ? [100, 101] : rank < MITTEL_SCHICHTEN');

const timeout = (ms) => new Promise((r) => setTimeout(r, ms));

async function settle(page, live) {
  await page.waitForFunction((live) => {
    const w = window.__welt;
    const s = w?.state;
    if (!s?.terrainReady || s.missingNear) return false;
    if (live) {
      const l = w.liveStats();
      return l && l.ready && l.draws > 0 && !l.pending && !l.layerPending
        && s.live.cursor >= s.live.wanted.length;
    }
    return s.groundMode !== 'bake' || s.groundDraws > 0;
  }, live, { timeout: 180000, polling: 200 });
  await page.waitForTimeout(1200);
}

async function place(page, camera) {
  await page.evaluate((camera) => {
    const w = window.__welt;
    Object.assign(w.cam, camera);
    w.cam.y = w.groundAt(camera.x, camera.z);
    w.liveReplan();
  }, camera);
}

async function shot(page, name) {
  await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(
    () => requestAnimationFrame(resolve))));
  await page.locator('#szene').screenshot({ path: path.join(OUT, name + '.png') });
  const info = await page.evaluate(() => {
    const w = window.__welt;
    const s = w.state;
    const o = s.objekte;
    return {
      cam: { ...w.cam }, eye: w.eye(), mvp: [...s.lastMVP],
      width: s.gl.canvas.width, height: s.gl.canvas.height,
      scale: w.vertical(), heightMeta: s.meta.height,
      groundMode: s.groundMode, groundDraws: s.groundDraws,
      live: w.liveStats(),
      objectDraws: o.draws, objectTriangles: Math.round(o.triangles), objectDrawn: o.drawn,
      shadowOn: s.shadow.on, basis: s.liveNoBasis, farMode: s.liveFarMode,
    };
  });
  fs.writeFileSync(path.join(OUT, name + '.json'), JSON.stringify(info, null, 1));
  console.log(name, JSON.stringify({ mode: info.groundMode, draws: info.live?.draws,
    layers: info.live?.layers, basisDraws: info.live?.basisDraws,
    farDraws: info.live?.farDraws, objDraws: info.objectDraws,
    objTri: info.objectTriangles, near: info.live?.nearBlocks, mid: info.live?.midBlocks,
    far: info.live?.farBlocks }));
  return info;
}

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  let code = 0;
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 });
    page.on('pageerror', (e) => console.error('pageerror', e.message));
    page.on('console', (m) => {
      if (m.type() === 'error' && !m.text().startsWith('Failed to load resource')) {
        console.error('console', m.text().slice(0, 800));
      }
    });
    await page.route('**/welt.js*', (r) => r.fulfill({ body: source, contentType: 'application/javascript' }));
    await page.goto(BASE);
    await page.addStyleTag({ content: `
      body > header, body > .werkzeuge, body > footer { display: none !important; }
      #marker, #minimap, #marker-karte { display: none !important; }
      #buehne { background: #000; }` });
    await page.waitForFunction(() => window.__welt?.state?.terrainReady, null, { timeout: 120000 });
    if (!OBJECTS) await page.evaluate(() => { window.__welt.state.objekte.layerMask = 0; });
    await place(page, { x: POND[0], z: POND[1], ...CAM });
    await settle(page, true);

    const geom = await page.evaluate(() => {
      const w = window.__welt;
      const s = w.state;
      const blocks = {};
      for (const e of s.live.blocks.values()) {
        blocks[`${e.block.x},${e.block.y}`] = {
          heights: [...e.heights], x: e.minX, z: e.minZ, near: e.near,
          drawn: Boolean(e.drawLayers), layers: e.layers.map((l) => ({ m: l.m, c: l.c, mask: Boolean(l.mask) })),
          total: e.layerTotal, bundle: e.block.u, basis: e.basisData ? [...e.basisData.cells] : null,
          basisDrawn: Boolean(e.basis), basisCells: e.basis?.cells || 0,
        };
      }
      return { blocks };
    });
    fs.writeFileSync(path.join(OUT, NAME + '-geometry.json'), JSON.stringify(geom));

    await shot(page, NAME + '-ist');

    // radar only, then back to live
    await page.evaluate(() => window.__welt.setGroundMode('radar', false));
    await settle(page, false);
    await shot(page, NAME + '-radar');
    await page.evaluate(() => window.__welt.setGroundMode('live', false));
    await settle(page, true);

    if (process.env.TOGGLES !== 'an') {
      // reversible switches
      await page.evaluate(() => window.__welt.setLiveLayers(false));
      await shot(page, NAME + '-layersoff');
      await page.evaluate(() => window.__welt.setLiveLayers(true));

      await page.evaluate(() => window.__welt.setLiveBasis(false));
      await shot(page, NAME + '-basisoff');
      await page.evaluate(() => window.__welt.setLiveBasis(true));

      await page.evaluate(() => { window.__welt.shadow.on = false; });
      await shot(page, NAME + '-shadowoff');
      await page.evaluate(() => { window.__welt.shadow.on = true; });

      const saved = await page.evaluate(() => {
        const w = window.__welt; const gl = w.state.gl;
        const live = w.state.live;
        const keep = [];
        for (const t of [...live.textures.values()].map((r) => r?.tex).filter(Boolean)) {
          gl.bindTexture(gl.TEXTURE_2D, t);
          keep.push({ tex: t, max: gl.getTexParameter(gl.TEXTURE_2D, gl.TEXTURE_MAX_LEVEL) });
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAX_LEVEL, 0);
        }
        return keep.length;
      });
      await shot(page, NAME + '-mip0');
      await page.evaluate((n) => {
        const w = window.__welt; const gl = w.state.gl;
        // Rebuild the parameters from the textures themselves: the default the
        // uploader sets is LINEAR_MIPMAP_LINEAR with the chain's own max level.
        for (const r of w.state.live.textures.values()) {
          if (!r?.tex) continue;
          gl.bindTexture(gl.TEXTURE_2D, r.tex);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
        }
      }, saved);

      // masks of the layer draws replaced by the white 1x1 (no new texture)
      await page.evaluate(() => {
        const w = window.__welt;
        const saved = [];
        for (const entry of w.state.live.blocks.values()) {
          for (const layer of entry.layers || []) {
            if (layer.mask) { saved.push([layer, layer.mask]); layer.mask = null; }
          }
        }
        window.__masksSaved = saved;
      });
      await shot(page, NAME + '-maskswhite');
      await page.evaluate(() => {
        for (const [layer, mask] of window.__masksSaved || []) layer.mask = mask;
        window.__masksSaved = null;
      });

      // counter-proof: full stack of every near block, no rank fade
      await page.evaluate(async () => {
        const w = window.__welt;
        w.state.probeAllLayers = true;
        for (const entry of w.state.live.blocks.values()) {
          if (!entry.layersAlle && entry.ibo && entry.dist < 4) await w.loadLiveLayers(w.state.live, entry, true);
        }
      });
      await page.waitForTimeout(2500);
      await settle(page, true);
      await shot(page, NAME + '-alle');
      await page.evaluate(() => { window.__welt.state.probeAllLayers = false; });
    }

    // objects off, same view: clean ground for the pixel profiles
    await page.evaluate(() => { window.__welt.state.objekte.layerMask = 0; });
    await page.evaluate(() => window.__welt.setGroundMode('live', false));
    await settle(page, true);
    await shot(page, NAME + '-ohne-objekte');
  } catch (error) {
    console.error('ABBRUCH', error.message);
    code = 1;
  } finally {
    await browser.close();
  }
  process.exit(code);
})();
