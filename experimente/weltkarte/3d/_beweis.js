/* Proof captures: mesh 0x0600083D (building) and a tree, textured vs not. */
const { chromium } = require('playwright');
const { join } = require('node:path');
const { homedir } = require('node:os');
const { mkdir } = require('node:fs/promises');

const BASE = 'http://127.0.0.1:8840/';
const OUT = join(homedir(), '.cache', 'llb-weltkarte-3d', 'beweis-uv');

(async () => {
  await mkdir(OUT, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  page.on('pageerror', (e) => console.log('PAGEERROR', e.message));
  await page.goto(BASE);
  await page.waitForFunction(() => window.__welt?.state.objekte?.pool, null, { timeout: 120000 });
  await page.waitForFunction(() => window.__welt.state.objekte.drawn > 100, null, { timeout: 120000 });
  await page.waitForTimeout(6000);
  await page.addStyleTag({ content: '#marker { visibility: hidden }' });

  const setObjects = async (on) => {
    for (const id of ['gebaeude', 'baeume']) {
      const button = page.locator('#' + id);
      if (await button.getAttribute('aria-pressed') !== String(on)) await button.click();
    }
    await page.waitForFunction((on) => {
      const o = window.__welt.objekte;
      return on ? o.drawn > 0 : o.drawn === 0;
    }, on, { timeout: 30000 });
  };
  const place = async (x, z, yaw, pitch, dist, lift) => {
    await page.evaluate(({ x, z, yaw, pitch, dist, lift }) => {
      const { cam, groundAt } = window.__welt;
      cam.x = x; cam.z = z; cam.y = groundAt(x, z);
      cam.yaw = yaw; cam.pitch = pitch; cam.dist = dist; cam.lift = lift;
    }, { x, z, yaw, pitch, dist, lift });
    await page.waitForTimeout(1800);
  };
  const shot = (name) => page.screenshot({ path: join(OUT, name + '.png') });

  // The nearest placement of mesh 0x0600083D in Bree.
  const house = await page.evaluate(() => {
    const o = window.__welt.objekte;
    const index = o.pool.meshes.findIndex((mesh) => mesh.id === '0600083D');
    let best = null;
    for (const block of o.blocks.values()) {
      for (const row of block.rows || []) {
        if (row.mesh !== index) continue;
        const dx = row.x + 51.16;
        const dz = row.z + 30.62;
        if (!best || dx * dx + dz * dz < best.d) best = { x: row.x, z: row.z, d: dx * dx + dz * dz };
      }
    }
    return best;
  });
  console.log('HOUSE ' + JSON.stringify(house));
  const hx = house?.x ?? -51.16;
  const hz = house?.z ?? -30.62;

  // Ground-level: eye just above the terrain looking at the wall.
  await place(hx + 0.02, hz + 0.42, 0.12, 0.22, 0.55, 0.06);
  await shot('haus-bodennah-mit');
  await setObjects(false);
  await shot('haus-bodennah-ohne');
  await setObjects(true);

  // Top-down over the same house.
  await place(hx, hz, 0, 1.56, 1.05, 0);
  await shot('haus-draufsicht-mit');
  await setObjects(false);
  await shot('haus-draufsicht-ohne');
  await setObjects(true);

  // A tree next to it (mesh 0x06000BE9 at -51.17 / -30.90).
  await place(-50.80, -30.74, 0.4, 0.10, 0.30, 0.12);
  await shot('baum-bodennah-mit');
  await setObjects(false);
  await shot('baum-bodennah-ohne');
  await setObjects(true);
  await place(-50.80, -30.74, 0, 1.56, 0.45, 0);
  await shot('baum-draufsicht-mit');
  await setObjects(false);
  await shot('baum-draufsicht-ohne');
  await setObjects(true);

  const stats = await page.evaluate(() => {
    const o = window.__welt.objekte;
    return {
      arrays: o.textureArrays.map((a) => ({ size: a.size, layers: a.layers })),
      bytes: o.textureBytes, draws: o.draws, instances: o.drawn,
      terrainDraws: window.__welt.state.draws,
    };
  });
  console.log('STATS ' + JSON.stringify(stats));
  await browser.close();
})();
