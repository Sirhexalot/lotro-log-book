/* Check of welt.js::drawnCoverage against the Python analysis, without a browser.
 *
 * Extracts the function text from welt.js, parses a block bundle the way
 * parseLivePak does and prints the drawn coverage of the middle rows.
 *
 *   node probe_deckung_node.js 116_120 118_123 121_123
 */
const fs = require('node:fs');
const path = require('node:path');
const zlib = require('node:zlib');

const WELT = process.env.LLB_RASTER_WELT || path.join(process.env.HOME, '.cache', 'llb-raster2', 'welt');
const source = fs.readFileSync(path.join(WELT, 'welt.js'), 'utf8');
const start = source.indexOf('function drawnCoverage(');
if (start < 0) throw new Error('drawnCoverage fehlt');
let depth = 0;
let end = start;
for (let i = source.indexOf('{', start); i < source.length; i += 1) {
  if (source[i] === '{') depth += 1;
  else if (source[i] === '}') { depth -= 1; if (depth === 0) { end = i + 1; break; } }
}
const fn = eval('(' + source.slice(start, end) + ')');

function parsePak(buffer) {
  const raw = buffer.buffer.slice(buffer.byteOffset, buffer.byteOffset + buffer.byteLength);
  const dv = new DataView(raw);
  const indexCount = dv.getUint32(8, true);
  const basisBytes = dv.getUint32(12, true);
  const maskCount = dv.getUint16(16, true);
  const chunkCount = dv.getUint16(18, true);
  let at = 20;
  const masks = new Map();
  for (let i = 0; i < maskCount; i += 1) {
    const did = dv.getUint32(at, true).toString(16).toUpperCase().padStart(8, '0');
    masks.set(did, { chunk: dv.getUint8(at + 4), channel: dv.getUint8(at + 5) });
    at += 8;
  }
  const chunks = [];
  for (let i = 0; i < chunkCount; i += 1) {
    chunks.push({ w: dv.getUint16(at, true), h: dv.getUint16(at + 2, true), at: 0 });
    at += 6;
  }
  at += 1089 * 2;
  const indices = indexCount ? new Uint16Array(raw, at, indexCount) : null;
  at += indexCount * 2 + basisBytes;
  for (const chunk of chunks) {
    chunk.at = at;
    at += chunk.w * chunk.h * 4;
  }
  return { indices, masks, chunks, raw };
}

const index = JSON.parse(fs.readFileSync(path.join(WELT, 'liveboden/bloecke/r1/index.json'), 'utf8'));
const materials = index.materialien;
for (const key of process.argv.slice(2)) {
  const row = index.bloecke[key];
  const layers = (row.l || []).filter((l) => l[4] && l[3] > 0 && materials[String(l[0])]);
  layers.sort((a, b) => materials[String(a[0])].depth - materials[String(b[0])].depth);
  const mid = layers.slice().sort((a, b) => b[3] - a[3]).slice(0, 3)
    .sort((a, b) => materials[String(a[0])].depth - materials[String(b[0])].depth);
  const pak = parsePak(zlib.inflateSync(fs.readFileSync(path.join(WELT, 'liveboden', row.u))));
  const cov = fn(pak, mid);
  const covered = cov.reduce((n, v) => n + (v > 0 ? 1 : 0), 0);
  const base = cov.reduce((n, v) => n + (v < 250 ? 1 : 0), 0);
  console.log(key, 'rows', layers.length, 'drawn', mid.length,
    'covered', covered, 'mean', (cov.reduce((a, b) => a + b, 0) / 1024).toFixed(1),
    'base cells', base);
}
