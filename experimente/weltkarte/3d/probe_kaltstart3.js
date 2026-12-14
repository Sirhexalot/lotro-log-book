/* Cold start, paired: a fresh page per stand, region 1, default camera.
 * Records the time to the first live frame, the time until the live block set
 * of that camera is complete, and what it loaded.
 *
 *   LLB_A=http://127.0.0.1:8840/ LLB_B=http://127.0.0.1:8848/ \
 *   NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/probe_kaltstart3.js
 */
const { chromium } = require('playwright');

const A = process.env.LLB_A || 'http://127.0.0.1:8840/';
const B = process.env.LLB_B || 'http://127.0.0.1:8848/';
const WAIT = Number(process.env.LLB_WAIT_MS || 600000);

const timeout = (ms) => new Promise((r) => setTimeout(r, ms));

async function cold(browser, url, label) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  const started = Date.now();
  await page.goto(url);
  await page.waitForFunction(() => window.__welt?.state?.meta, null, { timeout: 120000 });
  const metaMs = Date.now() - started;
  let first = null;
  let done = null;
  while (Date.now() - started < WAIT) {
    const info = await page.evaluate(() => {
      const w = window.__welt; const s = w?.state; const l = w?.liveStats?.();
      return { firstFrameMs: l?.firstFrameMs || 0, blocks: l?.blocks ?? 0,
        cursor: s?.live?.cursor ?? 0, wanted: l?.wanted ?? 0,
        pending: l?.pending ?? 0, layerPending: l?.layerPending ?? 0,
        draws: l?.draws ?? 0, bytes: l?.bytes, requests: l?.requests,
        gpuBytes: l?.gpuBytes, textures: l?.textures, terrainReady: s?.terrainReady,
        missingNear: s?.missingNear };
    });
    if (!first && info.firstFrameMs) first = info;
    if (info.draws > 0 && info.pending === 0 && info.layerPending === 0
      && info.cursor >= info.wanted && info.blocks > 20) {
      done = info;
      break;
    }
    await timeout(500);
  }
  await context.close();
  const row = {
    label, metaMs, firstFrameMs: first ? Math.round(first.firstFrameMs) : null,
    settleMs: done ? Date.now() - started : null,
    blocks: done?.blocks, draws: done?.draws,
    bytes: done?.bytes, requests: done?.requests,
    gpuMiB: done ? +(done.gpuBytes / 2 ** 20).toFixed(1) : null,
    textures: done?.textures, errors: errors.slice(0, 3),
  };
  console.log(JSON.stringify(row));
  return row;
}

(async () => {
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  try {
    // Alternate the order so neither stand always runs first.
    const order = process.env.LLB_ORDER === 'ba' ? [[B, 'B'], [A, 'A']] : [[A, 'A'], [B, 'B']];
    for (const [url, label] of order) await cold(browser, url, label);
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
