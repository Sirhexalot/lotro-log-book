#!/usr/bin/env node
'use strict';

/*
 * Mount list: the hidden-mounts switch must work from every entry, including
 * a click on the server form before the client filter has mounted.
 *
 *   NODE_PATH=/opt/homebrew/lib/node_modules node tests/browser_reittiere_ausgeblendet.js [http://127.0.0.1:8817]
 *
 * The third check delays filter-server.js on purpose: the visitor sees the
 * server-rendered form first. A checkbox clicked in that window must survive
 * the takeover instead of snapping back to 293 results.
 */

const { chromium } = require('playwright');
const assert = require('node:assert/strict');

const base = process.argv[2] || 'http://127.0.0.1:8817';
const paths = { de: '/de/reittier/', en: '/en/mount/', fr: '/fr/monture/' };
const words = { de: 'Reittiere', en: 'mounts', fr: 'montures' };

async function state(page, lang) {
  return page.evaluate((word) => {
    const toolbar = document.querySelector('.filter-result-toolbar');
    const visible = toolbar ? toolbar.innerText.replace(/\s+/g, ' ').trim() : '';
    const match = new RegExp('(\\d+)\\s+' + word).exec(visible);
    return {
      total: match ? Number(match[1]) : null,
      checked: document.querySelector('input[data-filter-key^="anzeige"]')?.checked,
      chips: document.querySelector('.filter-chips')?.innerText || '',
      url: location.href,
      rows: document.querySelectorAll('.gs-zeile').length,
    };
  }, words[lang]);
}

async function toggle(page, lang) {
  await page.goto(base + paths[lang], { waitUntil: 'networkidle' });
  const before = await state(page, lang);
  assert.equal(before.total, 293, lang + ': start total');
  assert.equal(before.checked, false, lang + ': start checkbox');

  await page.locator('input[data-filter-key^="anzeige"]').check();
  await page.waitForTimeout(1200);
  const on = await state(page, lang);
  assert.equal(on.total, 335, lang + ': total with hidden mounts');
  assert.equal(on.checked, true, lang + ': checkbox after on');
  assert.ok(on.chips.includes('Ausgeblendete') || on.chips.includes('hidden') || on.chips.includes('masqu'), lang + ': chip');
  assert.ok(on.url.includes('anzeige%5B%5D=hidden'), lang + ': url keeps the switch');

  await page.locator('input[data-filter-key^="anzeige"]').uncheck();
  await page.waitForTimeout(1200);
  const off = await state(page, lang);
  assert.equal(off.total, 293, lang + ': total after off');
  assert.equal(off.checked, false, lang + ': checkbox after off');
}

(async () => {
  const browser = await chromium.launch();

  // DE desktop: normal entry and direct page 9.
  const desktop = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  const page = await desktop.newPage();
  await toggle(page, 'de');
  await page.goto(base + '/de/reittier/?page=9', { waitUntil: 'networkidle' });
  const page9 = await state(page, 'de');
  assert.equal(page9.total, 293, 'page 9 starts at 293');
  await page.locator('input[data-filter-key^="anzeige"]').check();
  await page.waitForTimeout(1200);
  const page9on = await state(page, 'de');
  assert.equal(page9on.total, 335, 'page 9 switches to 335');
  assert.equal(page9on.checked, true, 'page 9 checkbox on');
  assert.ok(!page9on.url.includes('page=9'), 'a changed question returns to page 1');
  await desktop.close();

  // EN and FR desktop.
  for (const lang of ['en', 'fr']) {
    const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
    await toggle(await context.newPage(), lang);
    await context.close();
  }

  // Mobile DE: the switch lives behind the filter dialog.
  const mobile = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const phone = await mobile.newPage();
  await phone.goto(base + '/de/reittier/', { waitUntil: 'networkidle' });
  await phone.locator('.filter-open').tap();
  await phone.locator('.filter-panel label.filter-option').filter({ hasText: 'Ausgeblendete einbeziehen' }).tap();
  await phone.waitForTimeout(1200);
  const mobileOn = await state(phone, 'de');
  assert.equal(mobileOn.total, 335, 'mobile: 335');
  assert.equal(mobileOn.checked, true, 'mobile: checked');
  await phone.locator('.filter-dialog footer button').tap();
  await phone.waitForTimeout(600);
  assert.equal((await state(phone, 'de')).total, 335, 'mobile: 335 after closing the dialog');
  await mobile.close();

  // Hydration race: click the server form before filter-server.js runs.
  const slow = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const waiting = await slow.newPage();
  await waiting.route('**/filter-server.js*', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 4000));
    await route.continue();
  });
  await waiting.goto(base + '/de/reittier/', { waitUntil: 'commit' });
  await waiting.waitForTimeout(1200);
  const early = await waiting.evaluate(() => ({
    visible: document.querySelector('input[name="anzeige[]"]')?.offsetParent !== null,
    mounted: Boolean(document.querySelector('.filter-panel')),
  }));
  assert.equal(early.visible, true, 'server form visible before the client filter');
  assert.equal(early.mounted, false, 'client filter not mounted yet');
  await waiting.locator('input[name="anzeige[]"]').check({ force: true });
  await waiting.waitForTimeout(6500);
  const after = await state(waiting, 'de');
  assert.equal(after.total, 335, 'early click survives hydration');
  assert.equal(after.checked, true, 'early click stays checked');
  await slow.close();

  // A filtered page navigation must keep the other list's address intact.
  const check = await browser.newContext();
  const other = await check.newPage();
  await other.goto(base + '/de/titel/?page=2', { waitUntil: 'networkidle' });
  assert.ok(other.url().includes('page=2'), 'unrelated list keeps its page');
  await check.close();

  await browser.close();
  console.log('Reittiere/Ausgeblendete: DE/EN/FR, Desktop/Mobil, page=9 und Klick vor dem Filtermount ok.');
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
