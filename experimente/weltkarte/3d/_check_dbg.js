/* Browser check for the seamless world app. Requires serve_welt.py:
 *
 *   python3 experimente/weltkarte/3d/build_welt.py
 *   python3 experimente/weltkarte/3d/serve_welt.py
 *   NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/check_welt.js
 */
const { chromium } = require('playwright');
const { mkdir } = require('node:fs/promises');
const { homedir } = require('node:os');
const { join } = require('node:path');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8840/';
const PICTURES = process.env.LLB_WELT_BILDER || join(homedir(), '.cache', 'llb-weltkarte-3d');
const failures = [];

function check(label, condition, detail = '') {
  if (condition) {
    console.log('ok   ' + label + (detail ? ' — ' + detail : ''));
  } else {
    failures.push(label + (detail ? ' — ' + detail : ''));
    console.log('FAIL ' + label + (detail ? ' — ' + detail : ''));
  }
}

const near = (a, b, tolerance) => a && b && Math.hypot(a[0] - b[0], a[2] - b[2]) <= tolerance;

async function checkHouses(page) {
  const toggle = page.getByRole('button', { name: 'Häuser', exact: true });
  await page.waitForFunction(() => {
    const w = window.__welt;
    return w.state.houses.length && w.state.houses.every(h => w.state.blocks.has(h.block.join(',')));
  });
  const houses = await page.evaluate(() => {
    const { state, groundAt } = window.__welt;
    return state.houses.map(house => {
      let below = Infinity;
      let above = -Infinity;
      let sampled = 0;
      for (let i = 0; i < house.points.length; i += 3) {
        const x = house.points[i];
        const y = house.points[i + 1];
        const z = house.points[i + 2];
        const bx = Math.floor((x - state.meta.origin[0]) / state.meta.block);
        const by = Math.floor((z - state.meta.origin[1]) / state.meta.block);
        if (!state.heights.has(`${bx},${by}`)) continue;
        const delta = y - groundAt(x, z) / state.meta.scales[state.region];
        below = Math.min(below, delta);
        above = Math.max(above, delta);
        sampled += 1;
      }
      return {
        iid: house.iid, mesh: house.mesh, triangles: house.indices.length / 3,
        below: +below.toFixed(2), above: +above.toFixed(2),
        complete: sampled * 3 === house.points.length,
      };
    });
  });
  const triangles = houses.reduce((sum, h) => sum + h.triangles, 0);
  check('Bree client meshes loaded', houses.length === 10
    && houses.some(h => h.iid === '0117775000000005' && h.mesh === '0600083D' && h.triangles === 8483)
    && houses.some(h => h.iid === '0117776000000286' && h.mesh === '06000737' && h.triangles === 3776),
  `${houses.length} houses, ${triangles} triangles`);
  check('every house intersects the rendered terrain and has geometry above it',
    houses.every(h => h.complete && h.below < 0 && h.above > 0),
    houses.map(h => `${h.iid.slice(-4)} [${h.below}, ${h.above}]`).join(' '));
  check('houses enabled by default', await toggle.getAttribute('aria-pressed') === 'true');

  await mkdir(PICTURES, { recursive: true });
  const placeCamera = async (indices, yaw, dist, pitch, lift) => {
    const frame = await page.evaluate(({ indices, yaw, dist, pitch, lift }) => {
      const { state, cam, groundAt } = window.__welt;
      const centers = indices.map(index => {
        const { block, position } = state.houses[index];
        return [
          state.meta.origin[0] + block[0] * state.meta.block + position[0] / 200,
          state.meta.origin[1] + block[1] * state.meta.block + position[1] / 200,
        ];
      });
      const x = centers.reduce((sum, center) => sum + center[0], 0) / centers.length;
      const z = centers.reduce((sum, center) => sum + center[1], 0) / centers.length;
      Object.assign(cam, { x, z, y: groundAt(x, z), yaw, dist, pitch, lift });
      document.getElementById('marker').style.visibility = 'hidden';
      return state.frames;
    }, { indices, yaw, dist, pitch, lift });
    await page.waitForFunction(({ frame, indices }) => {
      const { state } = window.__welt;
      return state.frames >= frame + 3 && indices.every(index => {
        const [bx, by] = state.houses[index].block;
        // A newly downloaded neighbour rebuilds the terrain block and its
        // texture. Wait for those height grids before capturing the radar.
        return state.blocks.get(`${bx},${by}`)?.missing === false
          && [[1, 0], [0, 1], [1, 1]].every(([dx, dy]) => state.heights.has(`${bx + dx},${by + dy}`));
      });
    }, { frame, indices }, { timeout: 60000 });
  };
  const setHouses = async (on) => {
    if (await toggle.getAttribute('aria-pressed') !== String(on)) await toggle.click();
    await page.waitForFunction(count => window.__welt.state.drawnHouses === count, on ? houses.length : 0);
  };
  const screenshot = (name) => page.screenshot({ path: join(PICTURES, `${name}.png`) });
  const measureFps = () => page.evaluate(() => new Promise(resolve => {
    const start = performance.now();
    const frames = window.__welt.state.frames;
    function sample(now) {
      if (now - start < 2000) requestAnimationFrame(sample);
      else resolve((window.__welt.state.frames - frames) * 1000 / (now - start));
    }
    requestAnimationFrame(sample);
  }));
  await placeCamera([0], 0.25, 0.36, 0.09, 0.005);
  await setHouses(false);
  const fpsOff = await measureFps();
  await screenshot('bree-0600083D-ohne-haeuser');
  const without = await page.locator('#szene').evaluate(canvas => canvas.toDataURL());
  check('off state is saved locally',
    await page.evaluate(() => localStorage.getItem('mql.welt.haeuser')) === 'false');
  await setHouses(true);
  const fpsOn = await measureFps();
  await screenshot('bree-0600083D-mit-haeuser');
  const withHouses = await page.locator('#szene').evaluate(canvas => canvas.toDataURL());
  check('house toggle changes the rendered canvas', withHouses !== without);
  check('WebGL house draw has no errors', await page.evaluate(() => window.__welt.state.lastError) === 0);
  const renderer = await page.evaluate(() => {
    const gl = window.__welt.state.gl;
    const info = gl.getExtension('WEBGL_debug_renderer_info');
    return gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER);
  });
  console.log(`Bree ground-level frame rate (2 s each): ${fpsOff.toFixed(1)} fps off / ${fpsOn.toFixed(1)} fps on (${renderer})`);

  await placeCamera([1], 0.5, 0.39, 0.14, 0.018);
  await screenshot('bree-06000737-mit-haeuser');
  await setHouses(false);
  await screenshot('bree-06000737-ohne-haeuser');
  await placeCamera([0, 1], 0, 1.12, 1.56, 0);
  await screenshot('bree-radar-draufsicht-ohne-haeuser');
  await setHouses(true);
  await screenshot('bree-radar-draufsicht-mit-haeuser');
  await setHouses(false);
  // Reload keeps the disabled layer, then restore the initial viewpoint.
  await page.reload({ waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state.houses.length);
  check('house toggle persists after reload', await toggle.getAttribute('aria-pressed') === 'false'
    && await page.evaluate(() => window.__welt.state.drawnHouses) === 0);
  await toggle.click();
}

(async () => {
  const browser = await chromium.launch({ headless: true, args: ['--enable-unsafe-swiftshader'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = [];
  page.on('console', (msg) => {
    const location = msg.location().url;
    const expectedMissingTerrain = /\/(?:hoehe|kachel)\//.test(location) && /404/.test(msg.text());
    if (msg.type() === 'error' && !expectedMissingTerrain) errors.push(`${msg.text()} ${location}`);
  });
  page.on('pageerror', (err) => errors.push('pageerror: ' + err.message));

  await page.goto(BASE, { waitUntil: 'load', timeout: 15000 });
  await page.waitForFunction(() => window.__welt && window.__welt.state.blocks.size > 120, null, { timeout: 60000 });
  await page.waitForFunction(() => {
    const w = window.__welt;
    return w && w.rayAt(700, 720) && w.state.visibleMarkers > 20;
  }, null, { timeout: 60000 });

  const status = await page.textContent('#status');
  check('blocks streamed', /\d+ Blöcke/.test(status) && !/· 0 Blöcke/.test(status), status);

  const counts = await page.evaluate(() => ({
    regions: document.getElementById('sel-region').options.length,
    gebiete: document.getElementById('sel-gebiet').options.length,
    unter: document.getElementById('sel-untergebiet').options.length,
    region: document.getElementById('sel-region').value,
    titel: document.getElementById('titel').textContent,
    markers: window.__welt.state.markers.length,
  }));
  check('all map regions in the drop-down', counts.regions >= 6, String(counts.regions));
  check('Bree preselected', counts.region === 'Eriador' && counts.titel === 'Bree', counts.titel);
  check('markers loaded for the region', counts.markers > 1000, String(counts.markers));
  check('German area name from the shared map catalogue',
    await page.inputValue('#sel-gebiet') === 'Breeland');
  await page.waitForFunction(() => {
    const image = document.querySelector('#minimap-bild');
    return image.complete && image.naturalWidth > 0;
  });
  check('minimap shows the camera direction', await page.locator('#minimap-pfeil').isVisible());

  // Grabbing keeps the same piece of ground under the cursor.
  await page.waitForFunction(() => window.__welt.rayAt(700, 720));
  const grabBefore = await page.evaluate(() => window.__welt.rayAt(700, 720));
  await page.mouse.move(700, 720);
  await page.mouse.down();
  await page.mouse.move(900, 660, { steps: 25 });
  await page.mouse.up();
  await page.waitForTimeout(200);
  const grabAfter = await page.evaluate(() => window.__welt.rayAt(900, 660));
  check('drag pins the grabbed ground point', near(grabBefore, grabAfter, 0.12),
    JSON.stringify([grabBefore && grabBefore.map((v) => +v.toFixed(2)), grabAfter && grabAfter.map((v) => +v.toFixed(2))]));

  // Zoom toward the cursor keeps the point under the pointer.
  await page.mouse.move(780, 520);
  const zoomBefore = await page.evaluate(() => window.__welt.rayAt(780, 520));
  for (let i = 0; i < 5; i += 1) {
    await page.mouse.wheel(0, -200);
    await page.waitForTimeout(120);
  }
  await page.waitForTimeout(300);
  const zoomAfter = await page.evaluate(() => window.__welt.rayAt(780, 520));
  const distance = await page.evaluate(() => window.__welt.cam.dist);
  check('wheel zooms toward the cursor', near(zoomBefore, zoomAfter, 0.25) && distance < 6,
    distance.toFixed(1) + ' · ' + JSON.stringify(zoomBefore && zoomBefore.map((v) => +v.toFixed(2))));

  // Double click zooms to the close limit.
  await page.mouse.dblclick(820, 600);
  await page.waitForTimeout(600);
  const dbl = await page.evaluate(() => window.__welt.cam.dist);
  check('double click zooms close', dbl <= 1.35, dbl.toFixed(2));

  // Height keys.
  const lift0 = await page.evaluate(() => window.__welt.cam.lift);
  await page.keyboard.down('e');
  await page.waitForTimeout(700);
  await page.keyboard.up('e');
  const lift1 = await page.evaluate(() => window.__welt.cam.lift);
  check('E lifts the camera', lift1 > lift0 + 0.3, lift0.toFixed(1) + ' → ' + lift1.toFixed(1));

  const before = await page.evaluate(() => ({ ...window.__welt.cam }));
  await page.keyboard.down('w');
  await page.waitForTimeout(1500);
  await page.keyboard.up('w');
  await page.waitForTimeout(300);
  const after = await page.evaluate(() => ({ ...window.__welt.cam }));
  const moved = Math.hypot(after.x - before.x, after.z - before.z);
  check('W A S D moves over the ground', moved > 0.8, moved.toFixed(1) + ' units');

  // Right button tilts and turns.
  const yaw0 = await page.evaluate(() => window.__welt.cam.yaw);
  await page.mouse.move(700, 500);
  await page.mouse.down({ button: 'right' });
  await page.mouse.move(820, 560, { steps: 15 });
  await page.mouse.up({ button: 'right' });
  const yaw1 = await page.evaluate(() => window.__welt.cam.yaw);
  check('right drag turns the view', Math.abs(yaw1 - yaw0) > 0.1, yaw0.toFixed(2) + ' → ' + yaw1.toFixed(2));

  const dot = page.locator('#marker .marker .dot:visible').first();
  try {
    await dot.waitFor({ state: 'visible', timeout: 25000 });
    await dot.click();
    await page.waitForTimeout(300);
    const card = await page.$eval('#marker-karte', (el) => !el.hidden);
    const href = await page.$eval('#mk-link', (el) => el.href);
    const target = await page.$eval('#mk-link', (el) => el.target);
    check('marker card opens', card, await page.textContent('#mk-name'));
    check('marker links to the Log Book',
      /^https:\/\/llb\.sirhexalot\.de\/de\/(landmarke|auftraggeber)\/[0-9A-F]+\/$/.test(href) && target === '_blank', href);
    await page.keyboard.press('Escape');
  } catch (error) {
    const debug = await page.evaluate(() => { const s = window.__welt.state; const shown = [...s.markerEls.values()].filter(n => n.style.display !== 'none'); return { visible: s.visibleMarkers, els: s.markerEls.size, shown: shown.length, missed: s.missing }; });
    console.log('MARKER DEBUG', error.message.slice(0, 300), JSON.stringify(debug));
    check('marker card opens', false, 'no visible marker');
  }

  await page.click('#zurueck');
  const field = page.locator('#minimap-feld');
  const box = await field.boundingBox();
  await page.mouse.move(box.x + box.width * 0.4, box.y + box.height * 0.6);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.65, box.y + box.height * 0.55, { steps: 4 });
  const miniPosition = await page.locator('#minimap-pfeil').evaluate(arrow =>
    [parseFloat(arrow.style.left), parseFloat(arrow.style.top)]);
  await page.mouse.up();
  check('minimap drag moves the camera to the selected coordinates',
    Math.abs(miniPosition[0] - 65) < 1 && Math.abs(miniPosition[1] - 55) < 1, JSON.stringify(miniPosition));

  await page.selectOption('#sel-region', 'Rhovanion');
  await page.waitForTimeout(300);
  await page.selectOption('#sel-gebiet', 'Moria');
  await page.waitForTimeout(300);
  await page.selectOption('#sel-untergebiet', { label: 'Zelem-melek' });
  await page.waitForFunction(() => window.__welt.state.region === 2, null, { timeout: 15000 });
  await page.waitForFunction(() => window.__welt.state.blocks.size > 40, null, { timeout: 40000 });
  const moria = await page.evaluate(() => ({
    titel: document.getElementById('titel').textContent,
    region: window.__welt.state.region,
    unter: document.getElementById('sel-untergebiet').value,
    houses: window.__welt.state.houses.length,
    drawnHouses: window.__welt.state.drawnHouses,
  }));
  check('jump to Moria streams region 2', moria.titel === 'Zelem-melek' && moria.region === 2
    && moria.unter === '268442347', JSON.stringify(moria));
  check('Bree houses are not drawn in Moria', moria.houses === 0 && moria.drawnHouses === 0);

  await page.selectOption('#sel-region', 'Rohan');
  const groups = await page.locator('#sel-gebiet optgroup').evaluateAll(nodes => nodes.map(node => node.label));
  check('Rohan groups follow the map overview', groups.join(', ') === 'Ost-Rohan, West-Rohan', groups.join(', '));
  await page.selectOption('#sel-region', 'Alte Geschichten');
  check('story maps have their own section', await page.locator('#sel-gebiet option').count() === 3);

  await page.selectOption('#sel-region', 'Eriador');
  await page.selectOption('#sel-gebiet', 'Breeland');
  await page.selectOption('#sel-untergebiet', { label: 'Bree' });
  await checkHouses(page);
  check('no console errors', errors.length === 0, errors.join(' | '));
  await browser.close();
  if (failures.length) {
    console.error('\n' + failures.length + ' check(s) failed.');
    process.exitCode = 1;
  } else {
    console.log('\nall checks passed.');
  }
})();
