/* Second-colour UV variants in the browser only (page.route), never on disk:
 * does the mask need a flipped V, a different multiplier or an offset?
 *
 *   NODE_PATH=/opt/homebrew/lib/node_modules node probe_zweit_varianten.js
 */
const { chromium } = require('playwright');
const { readFile } = require('node:fs/promises');
const { join } = require('node:path');
const { homedir } = require('node:os');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8860/';
const SCRIPT = join(__dirname, 'welt', 'welt.js');
const OUT = join(homedir(), '.cache', 'llb-boden-heimlich');
const HOUSE = (process.env.LLB_HAUS || '-51.50655,-30.12819').split(',').map(Number);

const ANCHOR = 'vec2 uv2 = vUV / max(vRepeat2, vec2(1.0)) * uZweitfarbeSkala;';
const VARIANTS = {
  'a-uv': 'vec2 uv2 = vUV / max(vRepeat2, vec2(1.0)) * uZweitfarbeSkala;',
  'b-vflip': 'vec2 uv2 = vec2(vUV.x / max(vRepeat2.x, 1.0), 1.0 - mod(vUV.y / max(vRepeat2.y, 1.0), 1.0)) * uZweitfarbeSkala;',
  'c-vflip2': 'vec2 uv2 = vec2(vUV.x / max(vRepeat2.x, 1.0), 1.0 - mod(vUV.y / max(vRepeat2.y, 1.0), 1.0)) * (1.0 / uZweitfarbeSkala);',
  'd-vshift': 'vec2 uv2 = vUV / max(vRepeat2, vec2(1.0)) * uZweitfarbeSkala + vec2(0.0, 0.22);',
};

(async () => {
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  for (const [name, replacement] of Object.entries(VARIANTS)) {
    const page = await browser.newPage({ viewport: { width: 1200, height: 800 } });
    const source = await readFile(SCRIPT, 'utf8');
    if (!source.includes(ANCHOR)) throw new Error('Anker fehlt');
    await page.route('**/welt.js', (route) => route.fulfill({
      contentType: 'text/javascript', body: source.replace(ANCHOR, replacement),
    }));
    await page.goto(BASE);
    await page.waitForFunction(() => window.__welt?.state.objekte?.pool, null, { timeout: 120000 });
    await page.waitForFunction(() => window.__welt.state.objekte.drawn > 100, null, { timeout: 120000 });
    await page.waitForTimeout(22000);
    await page.addStyleTag({ content: `
      body > header, body > .werkzeuge, body > footer { display: none !important; }
      #marker, #minimap, #marker-karte { display: none !important; }
    ` });
    await page.waitForTimeout(1500);
    await page.evaluate((house) => {
      const { cam, groundAt } = window.__welt;
      cam.x = house[0]; cam.z = house[1]; cam.y = groundAt(cam.x, cam.z);
      cam.yaw = 0; cam.pitch = 0.02; cam.dist = 0.45; cam.lift = 0.04;
    }, HOUSE);
    await page.waitForTimeout(6000);
    await page.screenshot({ path: join(OUT, `${name}.png`) });
    console.log(name);
    await page.close();
  }
  await browser.close();
})().catch((error) => { console.error('ABBRUCH', error.message); process.exit(1); });
