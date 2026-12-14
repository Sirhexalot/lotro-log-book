/* Browser check for the Cardolan top-down prototype.
 *
 *   python3 experimente/weltkarte/3d/serve.py --ziel ~/.cache/llb-weltkarte-3d/cardolan --port 8822
 *   NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/check_cardolan.js
 */
const { chromium } = require('playwright');
const path = require('path');

const BASE = process.env.LLB_CARDOLAN_URL || 'http://127.0.0.1:8822/';
const OUT = path.join(process.env.HOME, '.cache', 'llb-weltkarte-3d', 'cardolan');
const failures = [];

function check(label, condition, detail = '') {
  if (condition) console.log('ok   ' + label + (detail ? ' — ' + detail : ''));
  else {
    failures.push(label);
    console.log('FAIL ' + label + (detail ? ' — ' + detail : ''));
  }
}

(async () => {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = [];
  page.on('console', (msg) => { if (msg.type() === 'error') errors.push(msg.text()); });
  page.on('pageerror', (err) => errors.push('pageerror: ' + err.message));
  await page.goto(BASE, { waitUntil: 'networkidle' });
  await page.waitForFunction(() => document.getElementById('lade') && document.getElementById('lade').hidden, null, { timeout: 20000 });

  const meta = await (await fetch(BASE + 'meta.json')).json();
  check('title', (await page.textContent('#titel')).includes('Cardolan'));
  check('no 3d tab', await page.$eval('[data-modus="3d"]', (el) => el.hidden));
  check('coverage', meta.texture.present === 104 && meta.heights.present === 1530,
    meta.texture.present + '/108 tiles, ' + meta.heights.present + '/1530 heights');
  check('image size', await page.$eval('#bild2d', (el) => el.naturalWidth + 'x' + el.naturalHeight) === '2250x1700');
  check('markers', await page.locator('#marker2d .marker').count() === 390);
  check('markers off by default', await page.$eval('#landmarken', (el) => !el.checked) && await page.$eval('#geber', (el) => !el.checked));
  check('layer hidden by default', await page.$eval('#marker2d', (el) => el.classList.contains('versteckt-landmarken') && el.classList.contains('versteckt-geber')));

  await page.screenshot({ path: path.join(OUT, 'check-cardolan-2d.png') });
  await page.check('#landmarken');
  check('layer toggle', await page.$eval('#marker2d', (el) => !el.classList.contains('versteckt-landmarken')));
  await page.uncheck('#landmarken');

  const stage = await page.locator('#buehne2d').boundingBox();
  await page.mouse.move(stage.x + stage.width / 2, stage.y + stage.height / 2);
  await page.mouse.wheel(0, -450);
  await page.waitForTimeout(300);
  await page.screenshot({ path: path.join(OUT, 'check-cardolan-zoom.png') });

  check('no console errors', errors.length === 0, errors.join(' | '));

  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const mobileErrors = [];
  mobile.on('console', (msg) => { if (msg.type() === 'error') mobileErrors.push(msg.text()); });
  mobile.on('pageerror', (err) => mobileErrors.push('pageerror: ' + err.message));
  await mobile.goto(BASE, { waitUntil: 'networkidle' });
  await mobile.waitForFunction(() => document.getElementById('lade') && document.getElementById('lade').hidden, null, { timeout: 20000 });
  check('mobile overflow', await mobile.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth) === 0);
  await mobile.screenshot({ path: path.join(OUT, 'check-cardolan-mobile.png') });
  check('mobile no console errors', mobileErrors.length === 0, mobileErrors.join(' | '));

  await browser.close();
  if (failures.length) {
    console.error('\n' + failures.length + ' check(s) failed.');
    process.exitCode = 1;
  } else {
    console.log('\nall checks passed.');
  }
})();
