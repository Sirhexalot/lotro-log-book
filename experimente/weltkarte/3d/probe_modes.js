/* Ground source check: live is the only view.
 *
 * The "Bake-Boden" and "Radar" buttons are gone from the bar, a stored
 * preference ("Merker") is ignored, and nothing switches the ground away from
 * live. The diagnostic reset of the stream (setLive(false)) keeps the live view
 * without leaving it.
 *
 *   python3 experimente/weltkarte/3d/serve_welt.py --port 8842 --welt <copy>
 *   NODE_PATH=/opt/homebrew/lib/node_modules \
 *     LLB_MODES_URL=http://127.0.0.1:8842/ node experimente/weltkarte/3d/probe_modes.js
 */
const { chromium } = require('playwright');
const { mkdir } = require('node:fs/promises');
const { homedir } = require('node:os');
const { join } = require('node:path');

const OUT = join(homedir(), '.cache', 'llb-boden-back', 'live-ueberall', 'bilder', 'modes');
const BASE = process.env.LLB_MODES_URL || 'http://127.0.0.1:8842/';

const status = (page) => page.evaluate(() => {
  const w = window.__welt;
  const s = w.state;
  const l = w.liveStats();
  return {
    groundMode: s.groundMode,
    liveOn: s.liveOn,
    groundOn: s.groundOn,
    bakeButton: Boolean(document.getElementById('boden')),
    radarButton: Boolean(document.getElementById('radar')),
    liveButton: Boolean(document.getElementById('liveboden')),
    livePressed: document.getElementById('liveboden')?.getAttribute('aria-pressed') ?? null,
    liveDisabled: document.getElementById('liveboden')?.disabled ?? null,
    blocks: l?.blocks || 0,
    draws: l?.draws || 0,
    groundDraws: s.groundDraws || 0,
  };
});

(async () => {
  await mkdir(OUT, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const errors = [];
  page.on('pageerror', (error) => errors.push(String(error)));
  page.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()); });
  const rows = {};
  await page.goto(BASE + '?region=1', { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.liveStats?.()?.draws > 0, null, { timeout: 180000 });
  rows.start = await status(page);
  await page.screenshot({ path: join(OUT, 'leiste.png') });
  console.log('START', JSON.stringify(rows.start));

  // A stored preference must not decide the ground.
  await page.evaluate(() => localStorage.setItem('mql.welt.bodenmodus', 'radar'));
  await page.reload({ waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.liveStats?.()?.draws > 0, null, { timeout: 180000 });
  rows.merker = await status(page);
  rows.merker.stored = await page.evaluate(() => localStorage.getItem('mql.welt.bodenmodus'));
  console.log('MERKER', JSON.stringify(rows.merker));

  // Diagnostic stream reset: the live view stays, the blocks are dropped and
  // come back, no bake ground is drawn in between.
  await page.evaluate(() => window.__welt.setLive(false));
  await page.waitForTimeout(1200);
  rows.reset = await status(page);
  console.log('RESET', JSON.stringify(rows.reset));
  await page.evaluate(() => window.__welt.setLive(true));
  await page.waitForFunction(() => window.__welt?.liveStats?.()?.draws > 0, null, { timeout: 180000 });
  rows.wieder = await status(page);
  console.log('WIEDER', JSON.stringify(rows.wieder));

  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
  await mobile.goto(BASE + '?region=1', { waitUntil: 'load' });
  await mobile.waitForTimeout(4000);
  rows.mobil = await mobile.evaluate(() => {
    const bar = document.querySelector('.werkzeuge');
    return { buttons: [...bar.querySelectorAll(':scope > button')].map((b) => b.textContent.trim()),
      overflow: bar.scrollWidth > bar.clientWidth };
  });
  await mobile.screenshot({ path: join(OUT, 'mobil-390.png') });
  console.log('MOBIL', JSON.stringify(rows.mobil));

  const problems = [];
  for (const [name, row] of Object.entries(rows)) {
    if (!row || typeof row !== 'object' || !('groundMode' in row)) continue;
    if (row.groundMode !== 'live') problems.push(name + ': groundMode ' + row.groundMode);
    if (row.bakeButton) problems.push(name + ': Bake-Boden-Knopf vorhanden');
    if (row.radarButton) problems.push(name + ': Radar-Knopf vorhanden');
    if (row.groundOn) problems.push(name + ': Bake-Boden gezeichnet');
  }
  if (errors.length) problems.push(...errors.slice(0, 5));
  if (problems.length) {
    console.log('FEHLER', JSON.stringify(problems));
    process.exitCode = 1;
  } else {
    console.log('OK: live ist die einzige Bodenansicht');
  }
  await browser.close();
})().catch((error) => { console.error(error); process.exit(1); });
