/* Browser check for the atlas dropdowns (Region → Gebiet → Untergebiet).
 *
 *   python3 experimente/weltkarte/3d/serve.py --ziel "$HOME/.cache/llb-weltkarte-3d" --port 8830
 *   NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/check_atlas.js
 */
const { chromium } = require('playwright');

const BASE = process.env.LLB_ATLAS_URL || 'http://127.0.0.1:8830/';
const failures = [];

function check(label, condition, detail = '') {
  if (condition) {
    console.log('ok   ' + label + (detail ? ' — ' + detail : ''));
  } else {
    failures.push(label + (detail ? ' — ' + detail : ''));
    console.log('FAIL ' + label + (detail ? ' — ' + detail : ''));
  }
}

async function bereit(page) {
  await page.waitForFunction(() => document.getElementById('lade') && document.getElementById('lade').hidden, null, { timeout: 30000 });
  await page.waitForFunction(() => !document.getElementById('gebiete').hidden, null, { timeout: 15000 });
}

(async () => {
  const browser = await chromium.launch({ headless: true, args: ['--enable-unsafe-swiftshader'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = [];
  page.on('console', (msg) => { if (msg.type() === 'error' && !/404/.test(msg.text())) errors.push(msg.text()); });
  page.on('pageerror', (err) => errors.push('pageerror: ' + err.message));
  const state = () => page.evaluate(() => ({
    pfad: location.pathname,
    region: document.getElementById('sel-region').value,
    gebiet: document.getElementById('sel-gebiet').value,
    unter: document.getElementById('sel-untergebiet').value,
  }));

  await page.goto(BASE + 'bree/', { waitUntil: 'load', timeout: 10000 });
  await bereit(page);
  let aktuell = await state();
  check('Bree selection', aktuell.region === 'Eriador' && aktuell.gebiet === 'Bree-land' && aktuell.unter === 'Bree', JSON.stringify(aktuell));

  await page.selectOption('#sel-region', 'Mordor');
  await page.waitForFunction(() => location.pathname === '/mordor-gorgoroth/', null, { timeout: 20000 });
  await bereit(page);
  aktuell = await state();
  check('region switch lands in Mordor', aktuell.gebiet === 'Gorgoroth' && aktuell.unter === 'Übersicht', JSON.stringify(aktuell));

  await page.selectOption('#sel-untergebiet', 'Udûn');
  await page.waitForFunction(() => location.pathname === '/mordor-udun/', null, { timeout: 20000 });
  await bereit(page);
  aktuell = await state();
  check('sub-area switch lands in Udûn', aktuell.unter === 'Udûn', JSON.stringify(aktuell));

  await page.selectOption('#sel-region', 'Rhovanion');
  await page.waitForFunction(() => location.pathname === '/moria-gesamt/', null, { timeout: 20000 });
  await bereit(page);
  await page.selectOption('#sel-untergebiet', 'Zelem-melek');
  await page.waitForFunction(() => location.pathname === '/moria-zelem/', null, { timeout: 20000 });
  await bereit(page);
  aktuell = await state();
  check('sub-area switch lands in Zelem-melek', aktuell.unter === 'Zelem-melek', JSON.stringify(aktuell));

  check('no console errors', errors.length === 0, errors.join(' | '));

  await browser.close();
  if (failures.length) {
    console.error('\n' + failures.length + ' check(s) failed.');
    process.exitCode = 1;
  } else {
    console.log('\nall checks passed.');
  }
})();
