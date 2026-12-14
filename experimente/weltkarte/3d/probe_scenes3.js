/* Three acceptance scenes in one browser session: pond, Bree town, forest edge.
 * Per scene: coverage image (live white, radar black), block checkerboard, the
 * colour image without objects, and a full scene with objects and bushes.
 *
 *   LLB_WELT_URL=http://127.0.0.1:8848/ LLB_RASTER_PREFIX=n3 \
 *   LLB_RASTER_WELT=$HOME/.cache/llb-raster2/welt \
 *   NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/probe_scenes3.js
 */
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8848/';
const OUT = process.env.LLB_RASTER_OUT || path.join(process.env.HOME, '.cache', 'llb-raster2', 'kachelraster2');
const PREFIX = process.env.LLB_RASTER_PREFIX || 'n3';
const world = process.env.LLB_RASTER_WELT || path.join(process.env.HOME, '.cache', 'llb-raster2', 'welt');
const WAIT = Number(process.env.LLB_WAIT_MS || 900000);
const SCENES = (process.env.LLB_SCENES || 'teich,bree,wald').split(',');

const VIEWS = {
  teich: { target: [-50.4363, -28.1375], yaw: 0.4, pitch: 0.95, dist: 2.5, lift: 0.6 },
  bree: { target: [-51.22, -30.64], yaw: 0.35, pitch: 0.58, dist: 8, lift: 0.4 },
  wald: { target: [-50.42, -28.85], yaw: 0.6, pitch: 1.0, dist: 3, lift: 0.7 },
};

let source = fs.readFileSync(path.join(world, 'welt.js'), 'utf8');
function replace(a, b) {
  if (!source.includes(a)) throw new Error('Instrumentierung fehlt: ' + a);
  source = source.replace(a, b);
}
replace('state, cam,', 'state, cam, eye, setGroundMode, vertical, loadLiveLayers,');
replace("'out vec4 outColor;',\n\t\t\t'uvec4 groundLayer", "'uniform int uProbe; out vec4 outColor;',\n\t\t\t'uvec4 groundLayer");
replace("'  outColor = vec4(mix(col,", "'  if (uProbe == 2 || uProbe == 5) col = vec3(0.0);',\n\t\t\t'  outColor = vec4(mix(col,");
replace('uniform vec4 uMaskKanal;', 'uniform vec4 uMaskKanal; uniform highp int uProbe; uniform vec2 uProbeOrigin;');
replace('ps_oC0.w *= ps_c4.w * vPainted;', `ps_oC0.w *= ps_c4.w * vPainted;
                if (uProbe == 2) ps_oC0.rgb = vec3(1.0);
                if (uProbe == 5) {
                    vec2 g = (vPosDisplay.xz - uProbeOrigin) / 0.8;
                    ps_oC0.rgb = vec3(mod(floor(g.x), 2.0), mod(floor(g.y), 2.0), 0.55);
                }`);
replace('gl.useProgram(state.liveProgram);', `gl.useProgram(state.liveProgram);
        gl.uniform1i(gl.getUniformLocation(state.liveProgram, "uProbe"), state.probe || 0);
        gl.uniform2f(gl.getUniformLocation(state.liveProgram, "uProbeOrigin"), -146.8, -124.4);`);
replace('gl.useProgram(state.program);\n\t\tbindRadarBoundary(state.loc);', `gl.useProgram(state.program);
        gl.uniform1i(gl.getUniformLocation(state.program, "uProbe"), state.probe || 0);
        bindRadarBoundary(state.loc);`);

const timeout = (ms) => new Promise((r) => setTimeout(r, ms));

async function settleLive(page) {
  const started = Date.now();
  let last = 0;
  let stable = 0;
  let previous = '';
  while (Date.now() - started < WAIT) {
    const info = await page.evaluate(() => {
      const w = window.__welt; const s = w?.state; const l = w?.liveStats?.();
      return { missingNear: s?.missingNear ?? 1, blocks: l?.blocks ?? 0,
        cursor: s?.live?.cursor ?? 0, wanted: l?.wanted ?? 0,
        pending: l?.pending ?? 0, layerPending: l?.layerPending ?? 0, draws: l?.draws ?? 0,
        layers: l?.layers ?? 0, basisCells: l?.basisCells ?? 0,
        // the plan of the new camera must have run, or the counters below are
        // still the previous camera's
        planned: Boolean(s?.live) && Math.abs((s.live.planX ?? 1e9) - w.cam.x) < 1e-6
          && Math.abs((s.live.planZ ?? 1e9) - w.cam.z) < 1e-6 };
    });
    if (Date.now() - last > 20000) {
      last = Date.now();
      console.log('  settle', JSON.stringify(info), Math.round((Date.now() - started) / 1000) + 's');
    }
    const signature = `${info.blocks}|${info.cursor}|${info.wanted}|${info.draws}|${info.layers}|${info.basisCells}`;
    if (info.planned && info.draws > 0 && info.pending === 0 && info.layerPending === 0
      && info.cursor >= info.wanted && info.blocks > 20 && signature === previous) {
      stable += 1;
      if (stable >= 3) {
        await page.waitForTimeout(1200);
        return info;
      }
    } else {
      stable = 0;
    }
    previous = signature;
    await timeout(1200);
  }
  throw new Error('Live-Bestand nicht fertig');
}

async function settleObjects(page) {
  await page.waitForFunction(() => {
    const o = window.__welt.state.objekte;
    if (!o?.pool) return false;
    return !o.meshLoading && !o.textureUploading && !o.textureUploads.length
      && !o.meshWant.size && !o.stageWant.size && !o.stagePending.size;
  }, null, { timeout: 240000 }).catch(() => console.log('  Objekte unvollstaendig'));
  await page.waitForTimeout(2000);
}

async function shot(page, name) {
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
  await page.locator('#szene').screenshot({ path: path.join(OUT, name + '.png') });
  const info = await page.evaluate(() => {
    const w = window.__welt; const s = w.state;
    return { cam: { ...w.cam }, eye: w.eye(), mvp: [...(s.lastMVP || [])],
      width: s.gl.canvas.width, height: s.gl.canvas.height, scale: w.vertical(),
      heightMeta: s.meta.height, live: w.liveStats(),
      objekte: { draws: s.objekte.draws, tris: s.objekte.tris, objects: s.objekte.drawn } };
  });
  fs.writeFileSync(path.join(OUT, name + '.json'), JSON.stringify(info, null, 1));
  console.log(' ', name, JSON.stringify({ draws: info.live?.draws, layers: info.live?.layers,
    basisDraws: info.live?.basisDraws, basisCells: info.live?.basisCells,
    near: info.live?.nearBlocks, mid: info.live?.midBlocks, far: info.live?.farBlocks,
    objekte: info.objekte.draws }));
}

async function geometry(page) {
  return page.evaluate(() => {
    const s = window.__welt.state; const blocks = {};
    for (const e of s.live.blocks.values()) {
      blocks[`${e.block.x},${e.block.y}`] = {
        heights: [...e.heights], x: e.minX, z: e.minZ,
        near: e.near === undefined ? null : e.near, drawn: Boolean(e.drawLayers),
        total: e.layerTotal, layers: e.layers.map((l) => ({ m: l.m, c: l.c, mask: Boolean(l.mask) })),
        basisCells: e.basis?.cells || 0,
      };
    }
    return { blocks };
  });
}

(async () => {
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  let code = 0;
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 });
    page.on('pageerror', (e) => console.error('  pageerror', e.message));
    await page.route('**/welt.js*', (r) => r.fulfill({ body: source, contentType: 'application/javascript' }));
    await page.goto(BASE);
    await page.addStyleTag({ content: `
      body > header, body > .werkzeuge, body > footer { display: none !important; }
      #marker, #minimap, #marker-karte { display: none !important; }
      #buehne { background: #000; }` });
    await page.waitForFunction(() => window.__welt?.state?.meta, null, { timeout: 120000 });
    await page.evaluate(() => { window.__welt.state.probe = 0; });

    for (const name of SCENES) {
      const view = VIEWS[name];
      console.log('Szene', name);
      await page.evaluate(({ view }) => {
        const w = window.__welt;
        w.__maske = w.__maske ?? w.state.objekte.layerMask;
        w.state.objekte.layerMask = 0;
        w.state.bewuchs.on = false;
        Object.assign(w.cam, { x: view.target[0], z: view.target[1], yaw: view.yaw,
          pitch: view.pitch, lift: view.lift, dist: view.dist });
        w.cam.y = w.groundAt(w.cam.x, w.cam.z);
        w.liveReplan();
      }, { view });
      await settleLive(page);
      fs.writeFileSync(path.join(OUT, `${PREFIX}-${name}-geometry.json`), JSON.stringify(await geometry(page)));
      await page.evaluate(() => { window.__welt.state.probe = 2; });
      await shot(page, `${PREFIX}-${name}-deckung`);
      await page.evaluate(() => { window.__welt.state.probe = 5; });
      await shot(page, `${PREFIX}-${name}-bloecke`);
      await page.evaluate(() => { window.__welt.state.probe = 0; });
      await shot(page, `${PREFIX}-${name}-normal`);

      // The full scene: objects and bushes back on, for the picture a visitor sees.
      await page.evaluate(() => {
        const w = window.__welt;
        w.state.objekte.layerMask = w.__maske;
        w.state.bewuchs.on = true;
      }).catch(() => {});
      await settleObjects(page);
      await shot(page, `${PREFIX}-${name}-szene`);
    }
  } catch (error) {
    console.error('ABBRUCH', error.message); code = 1;
  } finally {
    await browser.close();
  }
  process.exit(code);
})();
