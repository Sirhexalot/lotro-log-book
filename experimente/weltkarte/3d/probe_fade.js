/* Candidate fix B: the lower layer ranks fade only beyond the near boundary
 * ([NEAR_AB, FERN_AB] instead of [1.2, 2.6]); the drawn geometry and every
 * draw/triangle count stay the same. Before/after, coverage image, counters.
 *
 *   LLB_WELT_URL=http://127.0.0.1:8872/ LLB_RASTER_NAME=g node experimente/weltkarte/3d/probe_fade.js
 */
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8872/';
const OUT = process.env.LLB_RASTER_OUT || path.join(process.env.HOME, '.cache', 'llb-boden-back', 'kachelraster');
const NAME = process.env.LLB_RASTER_NAME || 'g';
const world = process.env.LLB_RASTER_WELT || path.join(process.env.HOME, '.cache', 'llb-raster', 'welt');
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
replace('const fade = rank < MITTEL_SCHICHTEN', 'const fade = state.probeFade ? [NEAR_AB, FERN_AB] : rank < MITTEL_SCHICHTEN');
replace("'out vec4 outColor;',\n\t\t\t'uvec4 groundLayer", "'uniform int uProbe; out vec4 outColor;',\n\t\t\t'uvec4 groundLayer");
replace("'  outColor = vec4(mix(col,", "'  if (uProbe == 2) col = vec3(0.0);',\n\t\t\t'  outColor = vec4(mix(col,");
replace('uniform vec4 uMaskKanal;', 'uniform vec4 uMaskKanal; uniform highp int uProbe;');
replace('ps_oC0.w *= ps_c4.w * vPainted;', 'ps_oC0.w *= ps_c4.w * vPainted;\n                if (uProbe == 2) ps_oC0.rgb = vec3(1.0);');
replace('gl.useProgram(state.liveProgram);', `gl.useProgram(state.liveProgram);
        gl.uniform1i(gl.getUniformLocation(state.liveProgram, "uProbe"), state.probe || 0);`);
replace('gl.useProgram(state.program);\n\t\tbindRadarBoundary(state.loc);', `gl.useProgram(state.program);
        gl.uniform1i(gl.getUniformLocation(state.program, "uProbe"), state.probe || 0);
        bindRadarBoundary(state.loc);`);

async function settle(page) {
  await page.waitForFunction(() => {
    const w = window.__welt; const s = w?.state;
    if (!s?.terrainReady || s.missingNear) return false;
    const l = w.liveStats();
    return l && l.ready && l.draws > 0 && !l.pending && !l.layerPending
      && s.live.cursor >= s.live.wanted.length;
  }, null, { timeout: 180000, polling: 200 });
  await page.waitForTimeout(1200);
}

async function shot(page, name) {
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
  await page.locator('#szene').screenshot({ path: path.join(OUT, name + '.png') });
  const info = await page.evaluate(() => {
    const w = window.__welt; const s = w.state; const o = s.objekte;
    const blocks = {};
    for (const e of s.live.blocks.values()) {
      blocks[`${e.block.x},${e.block.y}`] = {
        heights: [...e.heights], x: e.minX, z: e.minZ, near: e.near,
        drawn: Boolean(e.drawLayers), total: e.layerTotal,
        layers: e.layers.map((l) => ({ m: l.m, c: l.c, mask: Boolean(l.mask) })),
        basis: e.basisData ? [...e.basisData.cells] : null, basisCells: e.basis?.cells || 0,
      };
    }
    return { cam: { ...w.cam }, eye: w.eye(), mvp: [...s.lastMVP],
      width: s.gl.canvas.width, height: s.gl.canvas.height, scale: w.vertical(),
      heightMeta: s.meta.height, live: w.liveStats(),
      objectDraws: o.draws, objectTriangles: Math.round(o.triangles), blocks };
  });
  fs.writeFileSync(path.join(OUT, name + '.json'), JSON.stringify(info, null, 1));
  console.log(name, JSON.stringify({ draws: info.live?.draws, layers: info.live?.layers,
    objDraws: info.objectDraws, objTri: info.objectTriangles,
    near: info.live?.nearBlocks, mid: info.live?.midBlocks }));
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
    await page.waitForFunction(() => window.__welt?.state?.terrainReady, null, { timeout: 120000 });
    await page.evaluate((cam) => {
      const w = window.__welt;
      Object.assign(w.cam, cam);
      w.cam.y = w.groundAt(cam.x, cam.z);
      w.liveReplan();
    }, CAM);
    await settle(page);
    await shot(page, NAME + '-vorher');
    await page.evaluate(() => { window.__welt.state.objekte.layerMask = 0; });
    await page.evaluate(() => { window.__welt.state.probe = 2; });
    await shot(page, NAME + '-vorher-deckung');
    await page.evaluate(() => { window.__welt.state.probe = 0; window.__welt.state.probeFade = true; });
    await page.waitForTimeout(600);
    await shot(page, NAME + '-nachher');
    await page.evaluate(() => { window.__welt.state.probe = 2; });
    await shot(page, NAME + '-nachher-deckung');
    await page.evaluate(() => { window.__welt.state.probe = 0; window.__welt.state.objekte.layerMask = 0; });
    await shot(page, NAME + '-nachher-ohne');
  } catch (error) {
    console.error('ABBRUCH', error.message); code = 1;
  } finally {
    await browser.close();
  }
  process.exit(code);
})();
