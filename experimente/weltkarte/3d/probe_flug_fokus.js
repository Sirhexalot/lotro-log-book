/* Keyboard focus and the flight keys: after a choice in a Region/Gebiet/
 * Untergebiet dropdown, W A S D and Space must reach the flight controller
 * again. The counter test types into a real text field; there the map must
 * stay still.
 *
 * A preview of the app and its data has to run (own copy, not the servers the
 * user tests on):
 *   python3 experimente/weltkarte/3d/serve_welt.py --port 8846 --welt <copy>
 *   NODE_PATH=/opt/homebrew/lib/node_modules \
 *     LLB_FOKUS_URL=http://127.0.0.1:8846/ node experimente/weltkarte/3d/probe_flug_fokus.js vorher
 *
 * Writes JSON and images under ~/.cache/llb-boden-back/flug/.
 */
const { chromium } = require('playwright');
const { mkdir, writeFile } = require('node:fs/promises');
const { homedir } = require('node:os');
const { join } = require('node:path');

const MODUS = process.argv[2] === 'nachher' ? 'nachher' : 'vorher';
const BASE = process.env.LLB_FOKUS_URL || 'http://127.0.0.1:8846/';
const OUT = process.env.LLB_FOKUS_AUSGABE || join(homedir(), '.cache', 'llb-boden-back', 'flug');
const BILDER = join(OUT, 'bilder', 'fokus-' + MODUS);

const runde = (v) => +v.toFixed(4);

async function settle(page) {
  await page.waitForFunction(() => {
    const w = window.__welt;
    if (!w?.state?.region) return false;
    const l = w.liveStats();
    return Boolean(l && l.ready && l.blocks > 5 && w.state.draws > 0);
  }, null, { timeout: 240000, polling: 250 });
  await page.waitForTimeout(600);
}

// A known flight state: level, 12 units above the ground, throttle set. With
// tempo 0 the plane stands still without keys, so a moved position proves that
// a key reached the controller. The speed keeps its value while no key asks
// for a change, hence `tempo` per test.
async function flugSetzen(page, tempo) {
  return page.evaluate((start) => {
    const w = window.__welt;
    const f = w.flug;
    const g = w.groundAt(f.pos[0], f.pos[2], true);
    f.pos[1] = Math.max(g > 0 ? g : f.pos[1], f.pos[1]) + 12;
    f.yaw = 0;
    f.pitch = 0;
    f.roll = 0;
    f.tempo = start;
    f.hoch = 0;
    f.seit = 0;
    f.zeiger = { x: 0, y: 0 };
    f.gierRate = 0;
    f.kontakt = false;
    f.reserve = Infinity;
    f.abstand = Infinity;
    return f.pos.map((v) => +v.toFixed(4));
  }, tempo);
}

const stand = (page) => page.evaluate(() => {
  const w = window.__welt;
  const f = w.flug;
  return {
    pos: f.pos.map((v) => +v.toFixed(4)),
    tempo: +f.tempo.toFixed(3),
    an: f.an,
  };
});

const ziel = (page) => page.evaluate(() => {
  const el = document.activeElement;
  return el ? el.tagName + (el.id ? '#' + el.id : '') : 'keins';
});

// Hold one real key and read what the controller did with it. A null key
// presses nothing: the control run for the measurement itself.
async function taste(page, key, ms) {
  const vor = await stand(page);
  if (key) await page.keyboard.down(key);
  await page.waitForTimeout(ms);
  const gedrueckt = key
    ? await page.evaluate(() => [...window.__welt.state.keys]) : [];
  const protokoll = key
    ? await page.evaluate(() => (window.__fokusLog || []).slice(-1)) : [];
  if (key) await page.keyboard.up(key);
  await page.waitForTimeout(100);
  const nach = await stand(page);
  return {
    taste: key,
    dauer: ms,
    vor: vor.pos,
    nach: nach.pos,
    d: [runde(nach.pos[0] - vor.pos[0]), runde(nach.pos[1] - vor.pos[1]),
      runde(nach.pos[2] - vor.pos[2])],
    strecke: runde(Math.hypot(nach.pos[0] - vor.pos[0], nach.pos[1] - vor.pos[1],
      nach.pos[2] - vor.pos[2])),
    tempoVor: vor.tempo,
    tempoNach: nach.tempo,
    keysWaehrend: gedrueckt,
    zielDesTastendrucks: protokoll.length ? protokoll[0] : null,
  };
}

// Keyboard choice in a dropdown, as a visitor makes it: the control keeps the
// focus afterwards. `selectOption` only sets the value, so the focus is set by
// hand first, exactly as a click or Tab would.
async function waehle(page, id) {
  const vorher = await page.evaluate((sel) => {
    const s = document.querySelector(sel);
    return { value: s.value, optionen: s.options.length, gesperrt: s.disabled };
  }, '#' + id);
  await page.focus('#' + id);
  const focusVor = await ziel(page);
  const werte = await page.evaluate((sel) => [...document.querySelector(sel)
    .options].map((o) => o.value), '#' + id);
  const neu = werte.find((v) => v !== vorher.value) || werte[0];
  await page.selectOption('#' + id, neu);
  await page.waitForTimeout(400);
  return {
    feld: id,
    wahl: { ...vorher, nachher: neu },
    fokusVor: focusVor,
    fokusNach: await ziel(page),
    auswahlNach: await page.evaluate((sel) => document.querySelector(sel).value, '#' + id),
  };
}

// A dropdown that can really be changed, with more than one option.
async function freiesFeld(page) {
  return page.evaluate(() => {
    for (const id of ['sel-gebiet', 'sel-untergebiet', 'sel-region']) {
      const s = document.getElementById(id);
      if (s && !s.disabled && s.options.length > 1) return id;
    }
    return null;
  });
}

(async () => {
  await mkdir(BILDER, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=metal'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const errors = [];
  page.on('pageerror', (error) => errors.push(String(error)));
  page.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()); });
  await page.goto(BASE, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__welt?.state?.meta, null, { timeout: 60000 });
  await settle(page);
  // Every key press is logged with the element it reached, so the report can
  // name where the key went instead of guessing.
  await page.evaluate(() => {
    window.__fokusLog = [];
    window.addEventListener('keydown', (event) => {
      const el = event.target;
      window.__fokusLog.push({
        key: event.key,
        tag: el ? el.tagName : '?',
        id: el && el.id ? el.id : '',
      });
    }, true);
  });

  const report = { modus: MODUS, url: BASE, errors: [] };

  // Enter the flight mode through the button, as a visitor does.
  await page.click('#fliegen');
  await page.waitForTimeout(300);
  report.flug = await page.evaluate(() => ({
    an: window.__welt.flug.an,
    verriegelt: Boolean(document.pointerLockElement),
    knopf: document.getElementById('fliegen').getAttribute('aria-pressed'),
    fokus: document.activeElement ? document.activeElement.tagName + '#' + (document.activeElement.id || '') : 'keins',
  }));

  // Reference: the keys work before any dropdown is touched.
  await flugSetzen(page, 0);
  await page.evaluate(() => document.activeElement && document.activeElement.blur());
  report.vorDerWahl = await taste(page, 'w', 500);

  // The scenario the user reported: choose in a dropdown, then fly. Only the
  // choice moves the focus; the keys after it are pressed without touching the
  // focus again, exactly as a visitor does.
  report.feld = await freiesFeld(page);
  report.wahl = report.feld ? await waehle(page, report.feld) : null;
  report.fokusNachWahl = await ziel(page);
  await page.screenshot({ path: join(BILDER, 'nach-wahl.png') });
  report.nachDerWahl = {};
  for (const [key, ms, tempo] of [['w', 500, 0], ['a', 600, 0], ['s', 500, 10],
    ['d', 600, 0], ['Space', 500, 10]]) {
    await flugSetzen(page, tempo);
    report.nachDerWahl[key] = await taste(page, key, ms);
  }
  report.fokusNachTasten = await ziel(page);

  // The measurement itself: without a key nothing moves at tempo 0.
  await flugSetzen(page, 0);
  report.ohneTaste = await taste(page, null, 500);

  // A second choice in the same dropdown, then the throttle again.
  report.wahl2 = report.feld ? await waehle(page, report.feld) : null;
  await flugSetzen(page, 0);
  report.nachZweiterWahl = await taste(page, 'w', 500);

  // The counter test: a real text field keeps its typing, the map stays still.
  await page.evaluate(() => {
    if (document.getElementById('fokus-probe-feld')) return;
    const feld = document.createElement('input');
    feld.id = 'fokus-probe-feld';
    feld.type = 'text';
    feld.setAttribute('aria-label', 'Probefeld');
    feld.style.cssText = 'position:fixed;left:16px;bottom:64px;z-index:9999;width:220px';
    document.body.append(feld);
  });
  await flugSetzen(page, 0);
  await page.click('#fokus-probe-feld');
  const textVor = await stand(page);
  await page.keyboard.type('wasd');
  await page.waitForTimeout(500);
  const textNach = await stand(page);
  report.textfeld = {
    fokus: await ziel(page),
    wert: await page.evaluate(() => document.getElementById('fokus-probe-feld').value),
    vor: textVor.pos,
    nach: textNach.pos,
    strecke: runde(Math.hypot(textNach.pos[0] - textVor.pos[0],
      textNach.pos[1] - textVor.pos[1], textNach.pos[2] - textVor.pos[2])),
    tempoVor: textVor.tempo,
    tempoNach: textNach.tempo,
    log: await page.evaluate(() => (window.__fokusLog || []).slice(-4)),
  };
  await page.screenshot({ path: join(BILDER, 'textfeld.png') });

  const pr = report.nachDerWahl;
  report.befund = {
    fokusBleibtImFeld: report.fokusNachWahl === 'SELECT#' + report.feld,
    fokusNachDerWahl: report.fokusNachWahl,
  };
  report.pruefung = {
    referenzW: report.vorDerWahl.tempoNach > 0.8 && report.vorDerWahl.d[2] > 0.1,
    wNachWahl: pr.w.tempoNach > 0.8 && pr.w.d[2] > 0.1,
    aNachWahl: pr.a.d[0] < -0.2,
    dNachWahl: pr.d.d[0] > 0.2,
    sNachWahl: pr.s.tempoNach < 9,
    leertasteNachWahl: pr.Space.tempoNach < 8 && Math.abs(pr.Space.d[1]) < 0.05,
    ohneTasteStill: report.ohneTaste.strecke < 0.01
      && Math.abs(report.ohneTaste.tempoNach - report.ohneTaste.tempoVor) < 0.01,
    zweiteWahlFliegt: report.nachZweiterWahl.tempoNach > 0.8
      && report.nachZweiterWahl.d[2] > 0.1,
    textfeldTippt: report.textfeld.wert === 'wasd',
    textfeldFliegtNicht: report.textfeld.strecke < 0.01
      && Math.abs(report.textfeld.tempoNach - report.textfeld.tempoVor) < 0.01,
  };
  report.errors = errors;
  await writeFile(join(OUT, 'fokus-' + MODUS + '.json'),
    JSON.stringify(report, null, 1));
  console.log(JSON.stringify({
    modus: MODUS,
    feld: report.feld,
    wahl: report.wahl,
    wahl2: report.wahl2,
    flug: report.flug,
    fokusNachWahl: report.fokusNachWahl,
    vorDerWahl: { d: report.vorDerWahl.d, tempo: [report.vorDerWahl.tempoVor, report.vorDerWahl.tempoNach] },
    nachDerWahl: Object.fromEntries(Object.entries(pr).map(([k, v]) => [k, {
      d: v.d,
      strecke: v.strecke,
      tempo: [v.tempoVor, v.tempoNach],
      keys: v.keysWaehrend,
      ziel: v.zielDesTastendrucks,
    }])),
    ohneTaste: { d: report.ohneTaste.d, tempo: [report.ohneTaste.tempoVor, report.ohneTaste.tempoNach] },
    nachZweiterWahl: { d: report.nachZweiterWahl.d, tempo: [report.nachZweiterWahl.tempoVor, report.nachZweiterWahl.tempoNach] },
    textfeld: report.textfeld,
    befund: report.befund,
    pruefung: report.pruefung,
    errors: errors.slice(0, 3),
  }, null, 1));
  await browser.close();
  if (!Object.values(report.pruefung).every(Boolean)) process.exitCode = 1;
})();
