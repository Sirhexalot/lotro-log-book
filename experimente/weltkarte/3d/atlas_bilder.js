/* Screenshots and frame numbers for the delivered ground state (version 9).
 *
 *   NODE_PATH=/opt/homebrew/lib/node_modules node experimente/weltkarte/3d/atlas_bilder.js
 *
 * Requires serve_welt.py on 127.0.0.1:8840. Writes to
 * ~/.cache/llb-boden-back/stufe9/.
 */
const { chromium } = require('playwright');
const { mkdir, writeFile } = require('node:fs/promises');
const { homedir } = require('node:os');
const { join } = require('node:path');

const BASE = process.env.LLB_WELT_URL || 'http://127.0.0.1:8840/';
const OUT = join(homedir(), '.cache', 'llb-boden-back', 'stufe9');

async function main() {
  await mkdir(OUT, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const report = { shots: [], measurements: {}, errors: [] };
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    page.on('pageerror', e => report.errors.push(String(e)));
    page.on('console', m => { if (m.type() === 'error') report.errors.push(m.text()); });
    page.on('response', r => { if (r.status() >= 400) report.errors.push(r.status() + ' ' + r.url()); });
    await page.goto(BASE, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.__welt?.state?.live?.blocks?.size >= 12,
      null, { timeout: 120000 });
    await page.waitForTimeout(2000);

    const place = async (x, z, yaw, pitch, dist, lift = 0) => {
      await page.evaluate(({ x, z, yaw, pitch, dist, lift }) => {
        const { cam, groundAt } = window.__welt;
        Object.assign(cam, { x, z, y: groundAt(x, z), yaw, pitch, dist, lift });
        // dist changes the live radius; force the streamer to re-plan.
        if (window.__welt.state.live) window.__welt.state.live.planDirty = true;
      }, { x, z, yaw, pitch, dist, lift });
      await page.waitForFunction(() => {
        const l = window.__welt.liveStats();
        return l && l.pending === 0 && l.wanted === 0;
      }, null, { timeout: 60000 }).catch(() => {});
      await page.waitForTimeout(1600);
    };
    const shot = async (name) => {
      await page.waitForTimeout(350);
      await page.screenshot({ path: join(OUT, name + '.png') });
      report.shots.push(name + '.png');
      console.log('shot', name);
    };
    const stats = () => page.evaluate(() => {
      const s = window.__welt.state;
      const l = window.__welt.liveStats();
      return { mode: s.groundMode, liveOn: s.liveOn, format: s.live?.manifest?.format,
        blocks: l?.blocks, draws: l?.draws, bytes: l?.bytes, gpuMiB: +(l?.gpuBytes / 1048576).toFixed(1),
        firstFrameMs: l?.firstFrameMs, error: l?.error };
    });
    const flight = async (dist) => {
      await place(-51.22, -30.64, 0.35, 0.42, dist, 0);
      const before = await stats();
      const result = await page.evaluate(() => new Promise(resolve => {
        const { cam } = window.__welt;
        const deltas = [];
        let start, previous;
        function frame(now) {
          start ??= now;
          if (previous !== undefined) deltas.push(now - previous);
          previous = now;
          cam.yaw = 0.35 + (now - start) * 0.0006;
          if (now - start < 2500) requestAnimationFrame(frame);
          else {
            deltas.sort((a, b) => a - b);
            const l = window.__welt.liveStats();
            resolve({ frames: deltas.length, fps: +(deltas.length * 1000 / (now - start)).toFixed(1),
              p95Ms: +deltas[Math.ceil(deltas.length * 0.95) - 1].toFixed(2),
              gpuMiB: +(l.gpuBytes / 1048576).toFixed(1), blocks: l.blocks, draws: l.draws });
          }
        }
        requestAnimationFrame(frame);
      }));
      await shot('bree-' + String(dist).replace('.', '-'));
      report.measurements[dist] = { ...before, ...result };
    };

    for (const dist of [1.5, 3, 8]) await flight(dist);

    // Paving close-up on the evidenced paving triangle (block 118_119, layer 10,
    // triangle 3718, centroid -51.342 / -29.983).
    await place(-51.342, -29.983, 0.35, 0.72, 0.17, 0);
    await shot('pflaster-nah');
    // Road and grass from the same block.
    await place(-51.292, -29.383, 0.35, 0.5, 1.2, 0);
    await shot('weg');
    await place(-51.592, -29.983, 0.35, 0.5, 1.2, 0);
    await shot('gras');
    await place(-52.8, -28.8, 0.35, 0.5, 1.5, 0);
    await shot('farm');

    // Area edge: live fades into the radar node mesh at the live radius.
    await place(-51.22, -30.64, 0.35, 0.5, 14, 0);
    await shot('gebietsrand-live');
    await page.click('#radar');
    await page.waitForTimeout(1200);
    await shot('gebietsrand-radar');
    await page.click('#liveboden');
    await page.waitForFunction(() => window.__welt?.state?.live?.blocks?.size >= 12,
      null, { timeout: 90000 });
    await page.waitForTimeout(1200);
    // Bake for the comparison of the same camera.
    await page.click('#boden');
    await page.waitForTimeout(1500);
    await shot('gebietsrand-bake');
    await page.click('#liveboden');
    await page.waitForTimeout(1000);
    report.final = await stats();
    console.log(JSON.stringify(report, null, 2));
  } finally {
    await browser.close();
  }
  await writeFile(join(OUT, 'messung.json'), JSON.stringify(report, null, 2));
}

main().catch(e => { console.error(e); process.exitCode = 1; });
