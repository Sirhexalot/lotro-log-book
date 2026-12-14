/* Object colour probe: the same Bree view once per shader variant.
 *
 * Variants are applied to welt.js in the browser only (page.route), the served
 * and the repository file stay untouched:
 *   tint     as shipped: texture sRGB -> linear, multiply raw tint, encode once
 *   notint   same without the vertex tint
 *   gamma    multiply texture and tint in gamma space, like a D3D9 shader
 *   tintlin  decode the vertex tint from sRGB before multiplying
 *   noamb    directional term only, to show how much ambient the flat look carries
 *
 *   NODE_PATH=/opt/homebrew/lib/node_modules node probe_objektfarbe.js [variant]
 *
 * Writes 1440x1000 screenshots to ~/.cache/llb-objektfarbe/<variant>-<view>.png.
 */
const { chromium } = require('playwright');
const { readFile, writeFile } = require('node:fs/promises');
const { join } = require('node:path');
const { homedir } = require('node:os');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8840/';
const OUT = join(homedir(), '.cache', 'llb-objektfarbe');
const SCRIPT = join(__dirname, 'welt', 'welt.js');

const REPLACEMENTS = {
  tint: [],
  notint: [['vec3 albedo = texel.rgb * vTint;', 'vec3 albedo = texel.rgb;']],
  gamma: [[
    'vec3 albedo = texel.rgb * vTint;',
    'vec3 ts = mix(12.92 * texel.rgb, 1.055 * pow(max(texel.rgb, vec3(0.0)), vec3(1.0 / 2.4)) - 0.055, step(vec3(0.0031308), texel.rgb));'
      + ' vec3 gs = ts * vTint;'
      + ' vec3 albedo = pow(max(gs, vec3(0.0)), vec3(2.2));',
  ]],
  tintlin: [[
    'vec3 albedo = texel.rgb * vTint;',
    'vec3 tl = mix(vTint / 12.92, pow((vTint + 0.055) / 1.055, vec3(2.4)), step(vec3(0.04045), vTint));'
      + ' vec3 albedo = texel.rgb * tl;',
  ]],
  noamb: [['vec3 lit = albedo * (0.55 + 0.6 * d) + vec3(0.015, 0.015, 0.02);',
    'vec3 lit = albedo * (0.6 * d) + vec3(0.015, 0.015, 0.02);']],
  // The client's 4-byte COLOR is D3DCOLOR (0xAARRGGBB -> B,G,R,A in memory);
  // the vertex input signature is a float4 COLOR, expanded from those bytes.
  bgr: [['vTint = aTint.rgb;', 'vTint = aTint.bgr;']],
};

(async () => {
  const variant = process.argv[2] || 'tint';
  const edits = REPLACEMENTS[variant];
  if (!edits) throw new Error(`unknown variant ${variant}`);
  const original = await readFile(SCRIPT, 'utf8');
  let patched = original;
  for (const [from, to] of edits) {
    if (!patched.includes(from)) throw new Error(`shader anchor missing: ${from.slice(0, 60)}`);
    patched = patched.replace(from, to);
  }
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  page.on('pageerror', (error) => console.log('PAGEERROR', error.message));
  await page.route('**/welt.js', (route) => route.fulfill({
    contentType: 'text/javascript',
    body: variant === 'tint' ? original : patched,
  }));
  await page.goto(BASE);
  await page.waitForFunction(() => window.__welt?.state.objekte?.pool, null, { timeout: 120000 });
  await page.waitForFunction(() => window.__welt.state.objekte.drawn > 100, null, { timeout: 120000 });
  await page.waitForFunction(() => window.__welt.objekte.texturePending?.size === 0,
    null, { timeout: 120000 }).catch(() => {});
  await page.waitForTimeout(6000);
  await page.addStyleTag({ content: '#marker, .marker-label { visibility: hidden }' });

  const place = async (x, z, yaw, pitch, dist, lift) => {
    await page.evaluate(({ x, z, yaw, pitch, dist, lift }) => {
      const { cam, groundAt } = window.__welt;
      cam.x = x; cam.z = z; cam.y = groundAt(x, z);
      cam.yaw = yaw; cam.pitch = pitch; cam.dist = dist; cam.lift = lift;
    }, { x, z, yaw, pitch, dist, lift });
    await page.waitForTimeout(2200);
  };

  await place(-51.35, -30.25, 0, 1.56, 4.4, 0);
  await page.screenshot({ path: join(OUT, `${variant}-draufsicht.png`) });
  // Three Bree houses under the same camera, as screen and world coordinates.
  const houses = await page.evaluate(() => {
    const world = [
      { name: '06000737', x: -51.334, y: 2.024, z: -30.217 },
      { name: '06000F6A', x: -51.403, y: 2.040, z: -30.242 },
      { name: '0600083D', x: -51.507, y: 2.044, z: -30.128 },
    ];
    const m = window.__welt.state.lastMVP;
    const rect = document.getElementById('szene').getBoundingClientRect();
    const project = ({ x, y, z }) => {
      const cx = m[0] * x + m[4] * y + m[8] * z + m[12];
      const cy = m[1] * x + m[5] * y + m[9] * z + m[13];
      const cw = m[3] * x + m[7] * y + m[11] * z + m[15];
      return {
        sx: rect.left + (cx / cw * 0.5 + 0.5) * rect.width,
        sy: rect.top + (1 - (cy / cw * 0.5 + 0.5)) * rect.height,
        depth: cw,
      };
    };
    return {
      canvas: { left: rect.left, top: rect.top, width: rect.width, height: rect.height },
      houses: world.map((house) => ({ ...house, ...project({ x: house.x, y: house.y + 0.07, z: house.z }) })),
    };
  });
  await writeFile(join(OUT, 'houses.json'), JSON.stringify(houses, null, 1));
  await place(-51.35, -30.25, 0.3, 0.10, 1.2, 0.10);
  await page.screenshot({ path: join(OUT, `${variant}-bodennah.png`) });
  const stats = await page.evaluate(() => ({
    drawn: window.__welt.state.objekte.drawn,
    textures: window.__welt.state.objekte.textureReady,
  }));
  console.log(variant, JSON.stringify(stats));
  await browser.close();
})();
