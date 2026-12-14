/* Small deterministic test of the actual flight step from welt.js, without a
 * renderer. A flat and a rising height field isolate strafing and clearance;
 * this is not browser/pointer-lock or real streamed-terrain acceptance. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, 'welt/welt.js'), 'utf8');
const declaration = source.slice(source.indexOf('\tconst flug = {'),
  source.indexOf('\tconst el = {}'));
function fn(name) {
  const start = source.indexOf(`\tfunction ${name}(`);
  assert(start >= 0);
  const end = source.indexOf('\n\t}', start) + '\n\t}'.length;
  return source.slice(start, end);
}
const context = vm.createContext({});
vm.runInContext(`
  const state = {};
  const cam = {};
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  let ground = () => 0;
  const terrainY = (x, z) => ground(x, z);
  ${declaration}
  ${['normalize', 'cross', 'flugBasis', 'flugBoden', 'flugSchritt',
    'flugAnker', 'flugProtokoll'].map(fn).join('\n')}
  globalThis.run = (keys, dt, seconds, yaw = 0, slope = false, grounded = false, initialSpeed = 0) => {
    ground = slope ? (x, z) => Math.max(0, z) * 0.8 : () => 0;
    Object.assign(flug, {
      an: true, pos: [0, grounded ? 1.5 : (slope ? 2 : 10), 0], yaw, pitch: 0,
      roll: 0, tempo: initialSpeed || (slope ? 2 : 0), hoch: 0, seit: 0,
      zeiger: {x: 0, y: 0}, gierRate: 0, kontakt: grounded,
      abstand: grounded ? 1.5 : (slope ? 2 : 10)
    });
    const log = [];
    for (let i = 0; i < Math.round(seconds / dt); i += 1) {
      flugSchritt(dt, keys);
      log.push(flugProtokoll());
      if (flug.abstand < FLUG.abstand - 1e-9) throw Error('Ground penetration');
    }
    return {last: log.at(-1), log};
  };
`, context);

const a = context.run(['a'], 1 / 60, 1).last;
const d = context.run(['d'], 1 / 60, 1).last;
const ad = context.run(['a', 'd'], 1 / 60, 1).last;
assert(a.x < -1 && d.x > 1);
assert.equal(a.z, 0);
assert.equal(d.z, 0);
assert.equal(ad.x, 0);
assert.equal(a.x, -d.x);
const rotated = context.run(['d'], 1 / 60, 1, Math.PI / 2).last;
assert.equal(rotated.x, 0);
assert(rotated.z > 1);
const d30 = context.run(['d'], 1 / 30, 1).last;
const d120 = context.run(['d'], 1 / 120, 1).last;
assert(Math.abs(d30.x - d120.x) < 0.03);
const fromRest = context.run(['w'], 1 / 60, 3, 0, false, true);
assert(fromRest.last.tempo > 0);
assert(fromRest.last.y > 1.5);
assert.equal(fromRest.last.kontakt, false);
const braking = context.run(['s'], 1 / 60, 3, 0, false, true, 10);
assert.equal(braking.last.tempo, 0);
const slope = context.run(['w'], 1 / 60, 2, 0, true, true, 0);
assert(slope.last.tempo > 0);
assert(slope.log.some(row => row.y > 2.5), 'W should lift off on an uphill slope');
assert.equal(slope.last.kontakt, false);
const w30 = context.run(['w'], 1 / 30, 3, 0, false, true).last;
const w60 = fromRest.last;
const w120 = context.run(['w'], 1 / 120, 3, 0, false, true).last;
for (const key of ['x', 'y', 'z', 'tempo']) {
  assert(Math.abs(w30[key] - w60[key]) < 0.2, `${key} differs at 30/60 Hz: ${w30[key]} vs ${w60[key]}`);
  assert(Math.abs(w120[key] - w60[key]) < 0.2, `${key} differs at 60/120 Hz: ${w120[key]} vs ${w60[key]}`);
}
const atRest = context.run(['w', 'd'], 1 / 60, 2, 0, true, true, 0);
assert(atRest.last.tempo > 0);
assert(atRest.last.seit > 0, 'A/D remains available after lift-off');
console.log(JSON.stringify({
  evidence: 'Actual flight step, synthetic terrain, no browser',
  a, d, both: ad, rotatedD: rotated,
  deltaTime: {d30: d30.x, d60: d.x, d120: d120.x},
  launch: {fromRest: w60, braking: braking.last, fps30: w30, fps120: w120},
  slope: {
    minimumClearance: Math.min(...slope.log.map(row => row.abstand)),
    final: slope.last,
    withD: atRest.last
  }
}, null, 2));
