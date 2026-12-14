/* Coverage image of the live ground for any stand: live fragments white, radar
 * black, block checkerboard. Diagnostic only; the served files stay unchanged —
 * welt.js is patched in memory through a route.
 *
 *   LLB_WELT_URL=http://127.0.0.1:8848/ LLB_RASTER_NAME=k3 \
 *   node experimente/weltkarte/3d/probe_raster3.js
 *
 * Environment: X, Z, YAW, PITCH, DIST, LIFT (camera), LLB_RASTER_WELT (directory
 * whose welt.js is instrumented), LLB_RASTER_OUT, LLB_RASTER_NAME, LLB_WAIT_MS.
 */
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8848/';
const OUT = process.env.LLB_RASTER_OUT || path.join(process.env.HOME, '.cache', 'llb-raster2', 'kachelraster2');
const NAME = process.env.LLB_RASTER_NAME || 'k';
const world = process.env.LLB_RASTER_WELT || path.join(process.env.HOME, '.cache', 'llb-raster2', 'welt');
const WAIT = Number(process.env.LLB_WAIT_MS || 900000);
const CAM = {
  x: parseFloat(process.env.X || '-50.4363'), z: parseFloat(process.env.Z || '-28.1375'),
  yaw: parseFloat(process.env.YAW || '0.4'), pitch: parseFloat(process.env.PITCH || '0.95'),
  dist: parseFloat(process.env.DIST || '2.5'), lift: parseFloat(process.env.LIFT || '0.6'),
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

async function settle(page) {
  const started = Date.now();
  let last = 0;
  while (Date.now() - started < WAIT) {
    const info = await page.evaluate(() => {
      const w = window.__welt;
      const s = w?.state;
      const l = w?.liveStats?.();
      return { ready: Boolean(s?.terrainReady), missingNear: s?.missingNear ?? 1,
        blocks: l?.blocks ?? 0, cursor: s?.live?.cursor ?? 0, wanted: l?.wanted ?? 0,
        pending: l?.pending ?? 0, layerPending: l?.layerPending ?? 0, draws: l?.draws ?? 0 };
    });
    if (Date.now() - last > 15000) {
      last = Date.now();
      console.log('settle', JSON.stringify(info), Math.round((Date.now() - started) / 1000) + 's');
    }
    if (info.draws > 0 && info.pending === 0 && info.layerPending === 0
      && info.cursor >= info.wanted && info.missingNear === 0 && info.blocks > 20) {
      await page.waitForTimeout(1500);
      return info;
    }
    await timeout(500);
  }
  throw new Error('Live-Bestand nicht fertig');
}

async function shot(page, name) {
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
  await page.locator('#szene').screenshot({ path: path.join(OUT, name + '.png') });
  const info = await page.evaluate(() => {
    const w = window.__welt; const s = w.state;
    return { cam: { ...w.cam }, eye: w.eye(), mvp: [...(s.lastMVP || [])],
      width: s.gl.canvas.width, height: s.gl.canvas.height, scale: w.vertical(),
      heightMeta: s.meta.height, live: w.liveStats() };
  });
  fs.writeFileSync(path.join(OUT, name + '.json'), JSON.stringify(info, null, 1));
  console.log(name, JSON.stringify({ draws: info.live?.draws, layers: info.live?.layers,
    basisDraws: info.live?.basisDraws, basisCells: info.live?.basisCells,
    near: info.live?.nearBlocks, mid: info.live?.midBlocks, far: info.live?.farBlocks }));
}

(async () => {
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  let code = 0;
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 });
    page.on('pageerror', (e) => console.error('pageerror', e.message));
    await page.route('**/welt.js*', (r) => r.fulfill({ body: source, contentType: 'application/javascript' }));
    await page.goto(BASE);
    await page.addStyleTag({ content: `
      body > header, body > .werkzeuge, body > footer { display: none !important; }
      #marker, #minimap, #marker-karte { display: none !important; }
      #buehne { background: #000; }` });
    await page.waitForFunction(() => window.__welt?.state?.meta, null, { timeout: 120000 });
    await page.evaluate((cam) => {
      const w = window.__welt;
      w.state.objekte.layerMask = 0;
      w.state.bewuchs.on = false;
      Object.assign(w.cam, cam);
      w.cam.y = w.groundAt(cam.x, cam.z);
      w.liveReplan();
    }, CAM);
    const settled = await settle(page);
    console.log('settled', JSON.stringify(settled));
    const geom = await page.evaluate(() => {
      const s = window.__welt.state; const blocks = {};
      for (const e of s.live.blocks.values()) {
        blocks[`${e.block.x},${e.block.y}`] = {
          heights: [...e.heights], x: e.minX, z: e.minZ, near: e.near,
          drawn: Boolean(e.drawLayers), total: e.layerTotal,
          layers: e.layers.map((l) => ({ m: l.m, c: l.c, mask: Boolean(l.mask) })),
          basis: e.basisData ? [...e.basisData.cells] : null,
          basisCells: e.basis?.cells || 0,
        };
      }
      return { blocks };
    });
    fs.writeFileSync(path.join(OUT, NAME + '-geometry.json'), JSON.stringify(geom));

    await page.evaluate(() => { window.__welt.state.probe = 2; });
    await shot(page, NAME + '-deckung');
    await page.evaluate(() => { window.__welt.state.probe = 5; });
    await shot(page, NAME + '-bloecke');
    await page.evaluate(() => { window.__welt.state.probe = 0; });
    await shot(page, NAME + '-normal');
  } catch (error) {
    console.error('ABBRUCH', error.message); code = 1;
  } finally {
    await browser.close();
  }
  process.exit(code);
})();
