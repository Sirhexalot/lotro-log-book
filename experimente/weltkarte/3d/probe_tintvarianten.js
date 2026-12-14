/* Tint dosage probe: the same Bree houses under three vertex-tint shaders.
 *
 * Patched in the browser only (page.route); the served and the repository
 * welt.js stay untouched. Each variant gets four views:
 *   bodennah  dist 0.45, pitch 0.12
 *   mittel    dist 1.8, pitch 0.30
 *   abstand8  dist 8.0, pitch 0.45
 *   draufsicht dist 4.4, pitch 1.56   (the view the radar can be compared in)
 *
 * Variants:
 *   voll      as shipped: albedo = texture * tint
 *   lerp50    albedo = texture * mix(tint, 1, 0.5)
 *   ambient   tint multiplies only the ambient light term (0.55), direct
 *             light stays untinted: lit = texture * (0.55*tint + 0.6*d)
 *
 *   NODE_PATH=/opt/homebrew/lib/node_modules node probe_tintvarianten.js
 *
 * Writes to ~/.cache/llb-objektfarbe/2026-12-11:
 *   <variante>-<ansicht>.png, proj-<variante>-<ansicht>.json.
 */
const { chromium } = require('playwright');
const { readFile, writeFile, mkdir } = require('node:fs/promises');
const { join } = require('node:path');
const { homedir } = require('node:os');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8840/';
const OUT = join(homedir(), '.cache', 'llb-objektfarbe', '2026-12-11');
const SCRIPT = join(__dirname, 'welt', 'welt.js');

const TINT = 'vec3 albedo = texel.rgb * vTint;';
const LIT = 'vec3 lit = albedo * (0.55 + 0.6 * d) + vec3(0.015, 0.015, 0.02);';

const REPLACEMENTS = {
  voll: [],
  lerp50: [[TINT, 'vec3 albedo = texel.rgb * mix(vTint, vec3(1.0), 0.5);']],
  ambient: [
    [TINT, 'vec3 albedo = texel.rgb;'],
    [LIT, 'vec3 lit = albedo * (0.55 * vTint + 0.6 * d) + vec3(0.015, 0.015, 0.02);'],
  ],
};

const VIEWS = {
  bodennah: { x: -51.40, z: -30.23, yaw: 0.30, pitch: 0.12, dist: 0.45, lift: 0.06 },
  mittel: { x: -51.40, z: -30.23, yaw: 0.30, pitch: 0.30, dist: 1.8, lift: 0.04 },
  abstand8: { x: -51.40, z: -30.23, yaw: 0.30, pitch: 0.45, dist: 8.0, lift: 0.0 },
  draufsicht: { x: -51.35, z: -30.25, yaw: 0.0, pitch: 1.56, dist: 4.4, lift: 0.0 },
};

const HOUSES = [
  { name: '06000737', label: 'A', x: -51.334, y: 2.024, z: -30.217 },
  { name: '06000F6A', label: 'B', x: -51.403, y: 2.040, z: -30.242 },
  { name: '0600083D', label: 'C', x: -51.507, y: 2.044, z: -30.128 },
];

// The object shader halves the placement Y (OBJ_ORIGIN_Y), so a perspective
// view must project the rendered origin, not the client value. The top-down
// view keeps the client Y of the earlier probe so the ΔE stays comparable.
function projectHouses({ rendered, houses }) {
  const m = window.__welt.state.lastMVP;
  const rect = document.getElementById('szene').getBoundingClientRect();
  const project = ({ x, y, z }) => {
    const cy0 = rendered ? 0.5 * y + 0.06 : y + 0.07;
    const cx = m[0] * x + m[4] * cy0 + m[8] * z + m[12];
    const cy = m[1] * x + m[5] * cy0 + m[9] * z + m[13];
    const cw = m[3] * x + m[7] * cy0 + m[11] * z + m[15];
    return {
      sx: rect.left + (cx / cw * 0.5 + 0.5) * rect.width,
      sy: rect.top + (1 - (cy / cw * 0.5 + 0.5)) * rect.height,
      depth: cw,
    };
  };
  return {
    canvas: { left: rect.left, top: rect.top, width: rect.width, height: rect.height },
    houses: houses.map((house) => ({ ...house, ...project({ x: house.x, y: house.y, z: house.z }) })),
  };
}

(async () => {
  await mkdir(OUT, { recursive: true });
  const original = await readFile(SCRIPT, 'utf8');
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });

  for (const [variant, edits] of Object.entries(REPLACEMENTS)) {
    let patched = original;
    for (const [from, to] of edits) {
      if (!patched.includes(from)) throw new Error(`shader anchor missing: ${from.slice(0, 50)}`);
      patched = patched.replace(from, to);
    }
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
    page.on('pageerror', (error) => console.log('PAGEERROR', variant, error.message));
    await page.route('**/welt.js', (route) => route.fulfill({
      contentType: 'text/javascript',
      body: variant === 'voll' ? original : patched,
    }));
    await page.goto(BASE);
    await page.waitForFunction(() => window.__welt?.state.objekte?.pool, null, { timeout: 120000 });
    await page.waitForFunction(() => window.__welt.state.objekte.drawn > 100, null, { timeout: 120000 });
    await page.waitForFunction(() => window.__welt.objekte.texturePending?.size === 0,
      null, { timeout: 180000 }).catch(() => {});
    await page.waitForTimeout(4000);
    await page.addStyleTag({ content: '#marker, .marker-label { visibility: hidden }' });

    for (const [view, cam] of Object.entries(VIEWS)) {
      await page.evaluate(({ x, z, yaw, pitch, dist, lift }) => {
        const { cam, groundAt } = window.__welt;
        cam.x = x; cam.z = z; cam.y = groundAt(x, z);
        cam.yaw = yaw; cam.pitch = pitch; cam.dist = dist; cam.lift = lift;
      }, cam);
      await page.waitForTimeout(1800);
      await page.screenshot({ path: join(OUT, `${variant}-${view}.png`) });
      await writeFile(join(OUT, `proj-${variant}-${view}.json`),
        JSON.stringify(await page.evaluate(projectHouses, { rendered: view !== 'draufsicht', houses: HOUSES }), null, 1));
    }
    const stats = await page.evaluate(() => ({
      drawn: window.__welt.state.objekte.drawn,
      textures: window.__welt.state.objekte.textureReady,
      missing: [...window.__welt.objekte.texturePending.values()].filter((v) => v !== 'done').length,
    }));
    console.log(variant, JSON.stringify(stats));
    await page.close();
  }

  await browser.close();
})();