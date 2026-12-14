/* Quick WASD and zoom check for every area target. Requires the local servers:
 *
 *   8821 Bree, 8826 Moria, 8827 Gorgoroth, 8828 Udûn, 8829 Moria Übersicht
 *
 *   NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/check_areas.js
 *
 * A target that is not running is skipped with a note, so the script also works
 * for only one area.
 */
const { chromium } = require('playwright');

const AREAS = (process.env.LLB_AREAS || [
  'Bree|http://127.0.0.1:8821/',
  'Moria|http://127.0.0.1:8826/',
  'Moria Übersicht|http://127.0.0.1:8829/',
  'Mordor Gorgoroth|http://127.0.0.1:8827/',
  'Mordor Udûn|http://127.0.0.1:8828/',
].join(',')).split(',').map((entry) => entry.split('|'));

const failures = [];

(async () => {
  const browser = await chromium.launch({ headless: true, args: ['--enable-unsafe-swiftshader'] });
  for (const [name, url] of AREAS) {
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
    const errors = [];
    page.on('console', (msg) => { if (msg.type() === 'error' && !/404/.test(msg.text())) errors.push(msg.text()); });
    page.on('pageerror', (err) => errors.push('pageerror: ' + err.message));
    try {
      await page.goto(url, { waitUntil: 'load', timeout: 8000 });
      await page.waitForFunction(() => document.getElementById('lade') && document.getElementById('lade').hidden, null, { timeout: 30000 });
    } catch (error) {
      console.log('skip ' + name + ' — ' + error.message.split('\n')[0]);
      await page.close();
      continue;
    }
    const has3d = await page.$$eval('[data-modus]', (els) => els.some((el) => el.dataset.modus === '3d' && !el.hidden));
    if (!has3d) {
      console.log('ok   ' + name + ' — relief only, no 3D tab');
      await page.close();
      continue;
    }
    await page.click('[data-modus="3d"]');
    await page.waitForTimeout(1200);
    const point = () => page.locator('#marker3d .marker').evaluateAll((nodes) => {
      const shown = nodes.filter((node) => node.style.display !== 'none' && node.style.left);
      return shown.length ? [parseFloat(shown[0].style.left), parseFloat(shown[0].style.top)] : null;
    });
    const before = await point();
    await page.keyboard.down('w');
    await page.waitForTimeout(500);
    await page.keyboard.up('w');
    await page.waitForTimeout(200);
    const after = await point();
    const moved = before && after ? Math.hypot(after[0] - before[0], after[1] - before[1]) : 0;
    const d0 = await page.$eval('#szene', (el) => parseFloat(el.dataset.dist));
    await page.mouse.move(720, 500);
    await page.mouse.wheel(0, -900);
    await page.waitForTimeout(400);
    const d1 = await page.$eval('#szene', (el) => parseFloat(el.dataset.dist));
    const visible = await page.locator('#marker3d .marker')
      .evaluateAll((nodes) => nodes.filter((node) => node.style.display !== 'none').length);
    const detail = 'moved ' + moved.toFixed(0) + ' px, zoom ' + d0.toFixed(1) + '→' + d1.toFixed(1)
      + ', markers ' + visible;
    if (moved > 2 && d1 < d0 * 0.6 && visible > 0 && errors.length === 0) {
      console.log('ok   ' + name + ' — ' + detail);
    } else {
      failures.push(name + ' — ' + detail + (errors.length ? ' · ' + errors.join(' | ') : ''));
      console.log('FAIL ' + name + ' — ' + detail);
    }
    await page.close();
  }
  await browser.close();
  if (failures.length) {
    console.error('\n' + failures.length + ' area(s) failed.');
    process.exitCode = 1;
  } else {
    console.log('\nall area checks passed.');
  }
})();
