/* Browser check for the Bree prototype. Requires the local server and Playwright:
 *
 *   python3 experimente/weltkarte/3d/serve.py
 *   NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/check.js
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const BASE = process.env.LLB_BREE_URL || 'http://127.0.0.1:8821/';
const OUT = path.join(process.env.HOME, '.cache', 'llb-weltkarte-3d');
const failures = [];

function check(label, condition, detail = '') {
  if (condition) {
    console.log('ok   ' + label + (detail ? ' — ' + detail : ''));
  } else {
    failures.push(label + (detail ? ' — ' + detail : ''));
    console.log('FAIL ' + label + (detail ? ' — ' + detail : ''));
  }
}

(async () => {
  const browser = await chromium.launch({ headless: true, args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = [];
  page.on('console', (msg) => { if (msg.type() === 'error') errors.push(msg.text()); });
  page.on('pageerror', (err) => errors.push('pageerror: ' + err.message));
  await page.goto(BASE, { waitUntil: 'networkidle' });
  await page.waitForFunction(() => document.getElementById('lade') && document.getElementById('lade').hidden, null, { timeout: 15000 });

  const meta = await (await fetch(BASE + 'meta.json')).json();
  const markers = await (await fetch(BASE + 'markers.json')).json();
  check('coverage', meta.texture.present === meta.texture.total && meta.heights.present === meta.heights.total,
    meta.texture.present + '/' + meta.texture.total + ' tiles, ' + meta.heights.present + '/' + meta.heights.total + ' heights');
  check('markers', markers.landmarks.length === meta.markers.landmarks && markers.givers.length === meta.markers.givers,
    meta.markers.landmarks + ' landmarks, ' + meta.markers.givers + ' givers');

  check('2d marker count', await page.locator('#marker2d .marker').count() === meta.markers.landmarks + meta.markers.givers);
  check('3d marker count', await page.locator('#marker3d .marker').count() === meta.markers.landmarks + meta.markers.givers);

  const bree = markers.landmarks.find((m) => m.name === 'Bree');
  const transform = await page.$eval('#welt2d', (el) => el.style.transform);
  const match = transform.match(/translate\(([-\d.]+)px,\s*([-\d.]+)px\)\s*scale\(([-\d.]+)\)/);
  const [tx, ty, scale] = [Number(match[1]), Number(match[2]), Number(match[3])];
  const mx = (bree.lon - meta.frame.west) / (meta.frame.east - meta.frame.west);
  const mz = (meta.frame.north - bree.lat) / (meta.frame.north - meta.frame.south);
  const expected = [tx + mx * meta.texture.width * scale, ty + mz * meta.texture.height * scale];
  const actual = await page.locator('#marker2d .marker.feature').filter({ hasText: 'Bree' }).first()
    .evaluate((el) => [parseFloat(el.style.left), parseFloat(el.style.top)]);
  const deviation = Math.hypot(actual[0] - expected[0], actual[1] - expected[1]);
  check('Bree marker congruence', deviation < 0.51, deviation.toFixed(2) + ' px');

  check('feature labels hidden at fit', await page.locator('#marker2d .marker.feature .label').first()
    .evaluate((el) => getComputedStyle(el).display) === 'none');

  await page.screenshot({ path: path.join(OUT, 'check-2d.png') });
  await page.locator('#marker2d .marker .dot:visible').first().click();
  await page.waitForTimeout(200);
  check('marker card in 2D', !(await page.$eval('#marker-karte', (el) => el.hidden)));
  check('marker card names the entry', (await page.textContent('#mk-name')).trim().length > 0);
  await page.keyboard.press('Escape');
  check('marker card closes with Escape', await page.$eval('#marker-karte', (el) => el.hidden));
  const stage = await page.locator('#buehne2d').boundingBox();
  await page.mouse.move(stage.x + stage.width / 2, stage.y + stage.height / 2);
  await page.mouse.wheel(0, -500);
  await page.waitForTimeout(200);
  check('feature labels after zoom', await page.locator('#marker2d .marker.feature .label').first()
    .evaluate((el) => getComputedStyle(el).display) === 'block');
  await page.screenshot({ path: path.join(OUT, 'check-2d-zoom.png') });
  await page.click('#einpassen2d');

  await page.click('[data-modus="3d"]');
  await page.waitForTimeout(1200);
  check('webgl enabled', !(await page.$eval('[data-modus="3d"]', (el) => el.disabled)));
  check('canvas size', await page.$eval('#szene', (el) => el.width > 0 && el.height > 0));
  const visible = await page.locator('#marker3d .marker')
    .evaluateAll((nodes) => nodes.filter((n) => getComputedStyle(n).display !== 'none').length);
  check('3d markers visible', visible > meta.markers.landmarks * 0.9, visible + ' visible');

  // WASD pans the camera; the wheel zooms in much closer than before.
  const stage3d = await page.locator('#szene').boundingBox();
  const markerPoint = () => page.locator('#marker3d .marker')
    .evaluateAll((nodes) => {
      const shown = nodes.filter((n) => n.style.display !== 'none' && n.style.left);
      return shown.length ? [parseFloat(shown[0].style.left), parseFloat(shown[0].style.top)] : null;
    });
  const beforeMove = await markerPoint();
  await page.keyboard.down('w');
  await page.waitForTimeout(600);
  await page.keyboard.up('w');
  await page.waitForTimeout(200);
  const afterMove = await markerPoint();
  const moved = beforeMove && afterMove ? Math.hypot(afterMove[0] - beforeMove[0], afterMove[1] - beforeMove[1]) : 0;
  check('W A S D moves the camera', moved > 2, moved.toFixed(1) + ' px');

  const near = await page.$eval('#szene', (el) => parseFloat(el.dataset.dist));
  await page.mouse.move(stage3d.x + stage3d.width / 2, stage3d.y + stage3d.height / 2);
  await page.mouse.wheel(0, -900);
  await page.waitForTimeout(500);
  const closer = await page.$eval('#szene', (el) => parseFloat(el.dataset.dist));
  check('wheel zooms in further', closer < near * 0.6, near.toFixed(1) + ' → ' + closer.toFixed(1) + ' units');
  await page.click('#einpassen3d');
  await page.waitForTimeout(400);

  check('sample object switch', await page.$eval('#objekt', (el) => !el.disabled && !el.checked));
  check('status names sample object', (await page.textContent('#status')).includes('Beispielobjekt'));
  await page.check('#objekt');
  await page.waitForTimeout(300);
  const canvasShot = () => page.$eval('#szene', (el) => el.toDataURL());
  const withObject = await canvasShot();
  await page.uncheck('#objekt');
  await page.waitForTimeout(400);
  const withoutObject = await canvasShot();
  await page.check('#objekt');
  await page.waitForTimeout(200);
  check('sample object drawn', withObject !== withoutObject, 'canvas changes when the object is hidden');
  await page.uncheck('#objekt');
  await page.screenshot({ path: path.join(OUT, 'check-3d.png') });

  // Grazing view with strong relief: markers behind a hill must disappear.
  await page.$eval('#ueberhoehung', (el) => { el.value = '3'; el.dispatchEvent(new Event('input', { bubbles: true })); });
  await page.mouse.move(stage3d.x + stage3d.width / 2, stage3d.y + stage3d.height / 2);
  await page.mouse.down();
  await page.mouse.move(stage3d.x + stage3d.width / 2, stage3d.y + stage3d.height / 2 - 240, { steps: 20 });
  await page.mouse.up();
  await page.waitForTimeout(600);
  const occludedVisible = await page.locator('#marker3d .marker')
    .evaluateAll((nodes) => nodes.filter((n) => n.style.display !== 'none').length);
  await page.uncheck('#verdeckung');
  await page.waitForTimeout(400);
  const allVisible = await page.locator('#marker3d .marker')
    .evaluateAll((nodes) => nodes.filter((n) => n.style.display !== 'none').length);
  await page.screenshot({ path: path.join(OUT, 'check-3d-occlusion-off.png') });
  await page.check('#verdeckung');
  await page.waitForTimeout(300);
  await page.screenshot({ path: path.join(OUT, 'check-3d-occlusion.png') });
  check('markers hidden behind terrain', occludedVisible < allVisible && occludedVisible > 0,
    occludedVisible + ' of ' + allVisible + ' visible with occlusion');
  await page.$eval('#ueberhoehung', (el) => { el.value = '2'; el.dispatchEvent(new Event('input', { bubbles: true })); });
  await page.click('#draufsicht');
  await page.waitForTimeout(500);
  const topVisible = await page.locator('#marker3d .marker')
    .evaluateAll((nodes) => nodes.filter((n) => n.style.display !== 'none').length);
  check('top view shows every marker', topVisible === allVisible, topVisible + ' visible');
  await page.click('#norden');
  await page.waitForTimeout(400);

  await page.click('#draufsicht');
  await page.waitForTimeout(500);
  await page.screenshot({ path: path.join(OUT, 'check-3d-top.png') });
  await page.check('#namen3d');
  check('3d labels toggle', await page.locator('#marker3d .marker .label').first()
    .evaluate((el) => getComputedStyle(el).display) === 'block');
  await page.uncheck('#namen3d');

  await page.locator('#marker3d .marker .dot:visible').first().click();
  await page.waitForTimeout(200);
  check('marker card in 3D', !(await page.$eval('#marker-karte', (el) => el.hidden)));
  const href = await page.$eval('#mk-link', (el) => el.href);
  const target = await page.$eval('#mk-link', (el) => el.target);
  check('marker link opens the Log Book', /^https:\/\/llb\.sirhexalot\.de\/de\/(landmarke|auftraggeber)\/[0-9A-F]+\/$/.test(href) && target === '_blank', href);
  await page.keyboard.press('Escape');

  check('no console errors', errors.length === 0, errors.join(' | '));

  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const mobileErrors = [];
  mobile.on('console', (msg) => { if (msg.type() === 'error') mobileErrors.push(msg.text()); });
  mobile.on('pageerror', (err) => mobileErrors.push('pageerror: ' + err.message));
  await mobile.goto(BASE, { waitUntil: 'networkidle' });
  await mobile.waitForFunction(() => document.getElementById('lade') && document.getElementById('lade').hidden, null, { timeout: 15000 });
  check('mobile overflow', await mobile.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth) === 0);
  await mobile.screenshot({ path: path.join(OUT, 'check-mobile-2d.png') });
  await mobile.click('[data-modus="3d"]');
  await mobile.waitForTimeout(1000);
  check('mobile 3d', !(await mobile.$eval('[data-modus="3d"]', (el) => el.disabled)));
  await mobile.screenshot({ path: path.join(OUT, 'check-mobile-3d.png') });
  check('mobile no console errors', mobileErrors.length === 0, mobileErrors.join(' | '));

  await browser.close();
  fs.mkdirSync(OUT, { recursive: true });
  if (failures.length) {
    console.error('\n' + failures.length + ' check(s) failed.');
    process.exitCode = 1;
  } else {
    console.log('\nall checks passed.');
  }
})();
