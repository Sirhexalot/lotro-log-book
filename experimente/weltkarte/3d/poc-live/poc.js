/* Live-renderer proof of concept: client ground as layered splat passes.
 *
 * The package comes from export_paket.py. Heights are the 0x8001 grids,
 * layers are the 17-byte records, each layer draws its own triangle range
 * over the shared 33x33 grid with its A8 mask as alpha. Albedo and normal mips
 * come from the client as KTX; WebP is the fallback for compressed textures.
 */
(() => {
'use strict';

const N = 33, SIZE = 1089, STEP = 0.8 / 32, DIVISOR = 32, OFFSET = -9, VERTICAL = 0.0025;
const BASE_X = 119, BASE_Y = 117; // Bree town, reference for the local frame
const LIGHT = (() => { const v = [-0.5, 0.72, 0.48]; const l = Math.hypot(...v); return v.map(x => x / l); })();

/* Client world frame for the ported shader.
 * The PoC frame is 0.8 units per block (the client's block is 160 game units),
 * so 1 PoC unit = 200 game units horizontally. Vertically the PoC height law is
 * (raw/32 - 9) * 0.0025 and the client height is raw * 2000/65535, which gives
 * 390.62 game units per PoC unit plus 8.789 offset. The model matrix maps the
 * PoC vertex position into these game units; the shader then tiles in them.
 * Derived from the constants in poc.js and the bake (build_boden.py). */
const WELT = (() => {
  const sx = 160 / 0.8;
  const sy = (32 * 2000) / (65535 * VERTICAL);
  const y0 = (9 * 32 * 2000) / 65535;
  return { sx, sy, sz: -sx, ox: BASE_X * 160, oz: BASE_Y * 160, y0 };
})();
const POSITIONSBASIS = [BASE_X * 160, BASE_Y * 160];
const basis = new URLSearchParams(location.search).has('basis');
const objektModus = new URLSearchParams(location.search).get('objekte');
const objektSzene = ['alt', 'client', 'native-alt', 'vergleich'].includes(objektModus);
const weitereBaeume = new URLSearchParams(location.search).has('baeume');
const nachtT = new URLSearchParams(location.search).get('nacht');
const ohneLichter = new URLSearchParams(location.search).has('ohne-lichter');
const nahAnsicht = new URLSearchParams(location.search).has('nah');
const tagAnsicht = new URLSearchParams(location.search).has('tag');
// Diagnostic: scale the lantern attenuation (record value 0.1/0.3) to show
// what a fitted runtime attenuation would do; see NIGHT.md.
const attenFaktor = Number(new URLSearchParams(location.search).get('atten') || '1');
const postAn = new URLSearchParams(location.search).has('post');
const farmAnsicht = new URLSearchParams(location.search).has('farm');
/* Water scene: ?wasser=fluss|see loads paket/<scene>/; the manifest then carries
 * the reviewed water coverage and the extracted 2B0007FD program. */
const WASSER = ['fluss', 'see'].includes(new URLSearchParams(location.search).get('wasser'))
  ? new URLSearchParams(location.search).get('wasser') : null;
const PAKET = WASSER ? `paket/${WASSER}/` : 'paket/';

const state = {
  manifest: null, gl: null, mode: 'live', block: 'alle', dist: 1.5,
  cam: { yaw: 0.35, pitch: 0.42, x: 0.4, z: -0.4, y: 1 }, light: true, shadow: true, maskFlip: false,
  blocks: new Map(), textures: new Map(), masks: new Map(), prog: null, depthProg: null,
  shadowTex: null, shadowFbo: null, shadowVP: null, shadowDone: false,
  frame: 0, frames: [], fps: 0, wasserFehler: [], lastT: 0, draws: 0, tris: 0, gpu: 0, gpuLive: 0, laden: { bytes: 0, requests: 0 },
  start: performance.now(), firstFrame: null, ready: false,
  view: { vp: null, eye: null, target: null }, panel: 0,
  // Ported client terrain shader (record 2B0009C7) and its scene values.
  client: {
    ...BREE_SCENE,
    nebelAus: false, postAktiv: false,
    kante: 0.80, deckung: 1.0, overall: false,
    normalen: !basis, rotation: !basis, terrainShadow: !basis,
    prog: null, uni: {}, uboVs: null, uboPs: null,
    vsBytes: null, vsF: null, vsI: null, psBytes: null, psF: null,
    flach: null, weiss: null,
  },
};

const el = id => document.getElementById(id);
const canvas = el('gl');
const buehne = el('buehne');
const laden = el('lade');
const fortschritt = el('ladefortschritt');
const bilanz = el('bilanz');

/* ---------------------------------------------------------------- mathe */
function perspective(fovy, aspect, near, far) {
  const f = 1 / Math.tan(fovy / 2), nf = 1 / (near - far);
  return new Float32Array([f / aspect, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) * nf, -1, 0, 0, 2 * far * near * nf, 0]);
}
function lookAt(eye, center, up) {
  let z0 = eye[0] - center[0], z1 = eye[1] - center[1], z2 = eye[2] - center[2];
  let l = Math.hypot(z0, z1, z2) || 1; z0 /= l; z1 /= l; z2 /= l;
  let x0 = up[1] * z2 - up[2] * z1, x1 = up[2] * z0 - up[0] * z2, x2 = up[0] * z1 - up[1] * z0;
  l = Math.hypot(x0, x1, x2) || 1; x0 /= l; x1 /= l; x2 /= l;
  const y0 = z1 * x2 - z2 * x1, y1 = z2 * x0 - z0 * x2, y2 = z0 * x1 - z1 * x0;
  return new Float32Array([
    x0, y0, z0, 0, x1, y1, z1, 0, x2, y2, z2, 0,
    -(x0 * eye[0] + x1 * eye[1] + x2 * eye[2]),
    -(y0 * eye[0] + y1 * eye[1] + y2 * eye[2]),
    -(z0 * eye[0] + z1 * eye[1] + z2 * eye[2]), 1,
  ]);
}
function multiply(a, b) {
  const out = new Float32Array(16);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) {
    out[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
  }
  return out;
}
function ortho(l, r, b, t, n, f) {
  return new Float32Array([2 / (r - l), 0, 0, 0, 0, 2 / (t - b), 0, 0, 0, 0, -2 / (f - n), 0,
    -(r + l) / (r - l), -(t + b) / (t - b), -(f + n) / (f - n), 1]);
}

/* ------------------------------------------------------------- paketladen */
async function hole(pfad, typ) {
  const antwort = await fetch(pfad);
  if (!antwort.ok) throw new Error(`${pfad}: ${antwort.status}`);
  const puffer = await antwort.arrayBuffer();
  state.laden.bytes += puffer.byteLength;
  state.laden.requests += 1;
  if (typ === 'json') return JSON.parse(new TextDecoder().decode(puffer));
  return puffer;
}

function ktxLesen(puffer) {
  const dv = new DataView(puffer);
  const id = new Uint8Array(puffer, 0, 12);
  const kennung = [0xAB, 0x4B, 0x54, 0x58, 0x20, 0x31, 0x31, 0xBB, 0x0D, 0x0A, 0x1A, 0x0A];
  if (kennung.some((v, i) => id[i] !== v)) throw new Error('kein KTX');
  const internal = dv.getUint32(28, true);
  const type = dv.getUint32(16, true), format = dv.getUint32(24, true);
  const breite = dv.getUint32(36, true), hoehe = dv.getUint32(40, true);
  const stufen = dv.getUint32(56, true);
  let offset = 64; const ebenen = [];
  for (let i = 0; i < stufen; i++) {
    const groesse = dv.getUint32(offset, true); offset += 4;
    ebenen.push({ groesse, offset });
    offset += groesse;
  }
  return { internal, type, format, breite, hoehe, ebenen };
}

function texturAusKtx(puffer, normal) {
  const gl = state.gl, ktx = ktxLesen(puffer);
  const tex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
  for (let i = 0; i < ktx.ebenen.length; i++) {
    const e = ktx.ebenen[i];
    const w = Math.max(1, ktx.breite >> i), h = Math.max(1, ktx.hoehe >> i);
    const bytes = new Uint8Array(puffer, e.offset, e.groesse);
    if (ktx.type) gl.texImage2D(gl.TEXTURE_2D, i, ktx.internal, w, h, 0, ktx.format, ktx.type, bytes);
    else gl.compressedTexImage2D(gl.TEXTURE_2D, i, ktx.internal, w, h, 0, bytes);
  }
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.REPEAT);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAX_LEVEL, ktx.ebenen.length - 1);
  const aniso = gl.getExtension('EXT_texture_filter_anisotropic');
  if (aniso && !normal) gl.texParameterf(gl.TEXTURE_2D, aniso.TEXTURE_MAX_ANISOTROPY_EXT,
    Math.min(8, gl.getParameter(aniso.MAX_TEXTURE_MAX_ANISOTROPY_EXT)));
  const bytes = ktx.ebenen.reduce((sum, level) => sum + level.groesse, 0);
  // ANGLE/Metal backs RGB8 storage with RGBA8; count that footprint.
  const gpuBytes = ktx.format === gl.RGB ? bytes / 3 * 4 : bytes;
  state.gpu += gpuBytes; state.gpuLive += gpuBytes;
  return { tex, ktx, form: 'ktx' };
}

function texturAusWebp(bitmap) {
  const gl = state.gl;
  const tex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, bitmap);
  gl.generateMipmap(gl.TEXTURE_2D);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.REPEAT);
  state.gpu += bitmap.width * bitmap.height * 4 * 4 / 3;
  state.gpuLive += bitmap.width * bitmap.height * 4 * 4 / 3;
  return { tex, form: 'webp', breite: bitmap.width, hoehe: bitmap.height };
}

async function ladeSzene() {
  state.manifest = await hole(`${PAKET}manifest.json`, 'json');
  const man = state.manifest;
  const s3tc = !!state.gl.getExtension('WEBGL_compressed_texture_s3tc');
  state.s3tc = s3tc;

  const blockKeys = Object.keys(man.bloecke);
  const textureIds = new Map(), maskIds = new Set();
  for (const key of blockKeys) {
    const b = man.bloecke[key];
    for (const m of b.materialien) {
      const mat = man.materialien[String(m)];
      if (!mat) continue;
      textureIds.set(mat.diffuse, false);
      if (mat.normal && !basis) textureIds.set(mat.normal, true);
    }
    for (const s of b.schichten) if (s.count > 0 && s.mask) maskIds.add(s.mask);
  }
  const textureList = [...textureIds], maskList = [...maskIds];
  let erledigt = 0, gesamt = 3 + blockKeys.length * 2 + textureList.length + maskList.length;
  const tick = (n = 1) => { erledigt += n; fortschritt.textContent = `${erledigt} / ${gesamt}`; };

  for (const key of blockKeys) {
    const b = man.bloecke[key];
    const [hoehe, indizes] = await Promise.all([hole(PAKET + b.hoehe), hole(PAKET + b.indizes)]);
    tick(2);
    state.blocks.set(key, { meta: b, hoehe: new Uint16Array(hoehe), indizes: new Uint16Array(indizes) });
  }

  await Promise.all(textureList.map(async ([id, normal]) => {
    const info = man.texturen[id];
    try {
      if (s3tc || info.format === 'RGB8') {
        const puffer = await hole(PAKET + info.ktx);
        state.textures.set(id, texturAusKtx(puffer, normal));
      } else {
        const antwort = await fetch(PAKET + info.webp);
        const blob = await antwort.blob();
        state.laden.bytes += blob.size; state.laden.requests += 1;
        state.textures.set(id, texturAusWebp(await createImageBitmap(blob,
          normal ? { colorSpaceConversion: 'none' } : {})));
      }
    } catch (fehler) {
      console.warn('Textur', id, fehler);
      state.textures.set(id, null);
    }
    tick();
  }));

  await Promise.all(maskList.map(async id => {
    const info = man.masken[id];
    if (!info) { tick(); return; }
    const puffer = await hole(PAKET + info.datei);
    const gl = state.gl, tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, info.breite, info.hoehe, 0, gl.RED, gl.UNSIGNED_BYTE, new Uint8Array(puffer));
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    state.masks.set(id, tex);
    state.gpu += info.bytes; state.gpuLive += info.bytes;
    tick();
  }));

  for (const [key, block] of state.blocks) baueBlock(key, block);
  // ?ohnewasser skips only the water program and its textures (A/B of cost).
  if (WASSER && man.wasser && !new URLSearchParams(location.search).has('ohnewasser')) {
    fortschritt.textContent = 'Client-Wasser …';
    const bytes = state.laden.bytes, gpu = state.gpuLive;
    state.wasser = await POC_WATER.load(state.gl, hole, programm,
      { ...man.wasser, shader: PAKET + man.wasser.shader,
        blocks: Object.fromEntries(Object.entries(man.wasser.blocks).map(([key, v]) => [key,
          { ...v, mask: PAKET + v.mask }])) },
      Object.fromEntries(Object.entries(man.bloecke).map(([key, b]) => [key, b])),
      [BASE_X, BASE_Y], WELT);
    state.wasserAn = true;
    state.wasserLaden = { bytes: state.laden.bytes - bytes, gpu: state.gpuLive - gpu };
  }
  if (WASSER || new URLSearchParams(location.search).has('glanz')) {
    state.glanzPass = POC_GLANZ.build(state.gl, (vs, fs) => programm(vs, fs));
    state.glanzAn = new URLSearchParams(location.search).has('glanz');
  }
  fortschritt.textContent = 'Vergleichsbilder …';
  await ladeVergleich();
  if (objektSzene) {
    fortschritt.textContent = 'Bree-Objekte …';
    const bytesVorher = state.laden.bytes, gpuVorher = state.gpu;
    state.objekte = await BREE_OBJECTS.load(state.gl, {
      get: hole, ktx: texturAusKtx, webp: texturAusWebp, compile: programm, world: WELT,
    }, objektModus, weitereBaeume);
    state.objektLaden = { bytes: state.laden.bytes - bytesVorher, textureGpuBytes: state.gpu - gpuVorher };
    if (objektModus === 'vergleich') window.__poc.ansicht('vergleich');
  }
  state.ready = true;
  state.frames = [];
  laden.classList.add('fertig');
}

/* -------------------------------------------------------------- geometrie */
function baueBlock(key, block) {
  const b = block.meta, roh = block.hoehe;
  const n = SIZE;
  const position = new Float32Array(n * 3), normal = new Float32Array(n * 3);
  const grid = new Float32Array(n * 2), clientZ = new Float32Array(n);
  const hoehe = new Float32Array(n);
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
    const k = j * N + i;
    const wert = roh[i * N + j];
    const y = (wert / DIVISOR + OFFSET) * VERTICAL;
    hoehe[k] = y;
    position[k * 3] = (b.bx - BASE_X) * 0.8 + i * STEP;
    position[k * 3 + 1] = y;
    position[k * 3 + 2] = -((b.by - BASE_Y) * 0.8 + j * STEP);
    grid[k * 2] = i / 32; grid[k * 2 + 1] = j / 32;
    clientZ[k] = wert * 2000 / 65535;
  }
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
    const k = j * N + i;
    const i0 = Math.max(0, i - 1), i1 = Math.min(32, i + 1);
    const j0 = Math.max(0, j - 1), j1 = Math.min(32, j + 1);
    const dydx = (hoehe[j * N + i1] - hoehe[j * N + i0]) / ((i1 - i0) * STEP);
    const dydn = (hoehe[j1 * N + i] - hoehe[j0 * N + i]) / ((j1 - j0) * STEP);
    const l = Math.hypot(-dydx, 1, dydn);
    normal[k * 3] = -dydx / l; normal[k * 3 + 1] = 1 / l; normal[k * 3 + 2] = dydn / l;
  }
  // full-grid index for depth prepass, bake plane and the shadow pass.
  // The client's 0x8001 floor table splits the quad along a-d:
  // (0,1,34) and (0,33,34) (b = a+1, d = a+N+1). The prepass must use the same
  // diagonal as the layer triangles, otherwise twisted cells lose their layer
  // fragments under the LEQUAL depth test and show the clear colour.
  const gitter = new Uint16Array(32 * 32 * 6);
  let o = 0;
  for (let j = 0; j < 32; j++) for (let i = 0; i < 32; i++) {
    const a = j * N + i, bb = a + 1, c = a + N, d = c + 1;
    gitter[o++] = a; gitter[o++] = bb; gitter[o++] = d;
    gitter[o++] = a; gitter[o++] = d; gitter[o++] = c;
  }
  const gl = state.gl;
  const vao = gl.createVertexArray(); gl.bindVertexArray(vao);
  const vbo = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
  gl.bufferData(gl.ARRAY_BUFFER, position, gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
  const nb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, nb);
  gl.bufferData(gl.ARRAY_BUFFER, normal, gl.STATIC_DRAW);
  gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 0, 0);
  const gb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, gb);
  gl.bufferData(gl.ARRAY_BUFFER, grid, gl.STATIC_DRAW);
  gl.enableVertexAttribArray(2); gl.vertexAttribPointer(2, 2, gl.FLOAT, false, 0, 0);
  const zb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, zb);
  gl.bufferData(gl.ARRAY_BUFFER, clientZ, gl.STATIC_DRAW);
  gl.enableVertexAttribArray(3); gl.vertexAttribPointer(3, 1, gl.FLOAT, false, 0, 0);
  const ibo = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ibo);
  gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, block.indizes, gl.STATIC_DRAW);
  const gitterIbo = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gitterIbo);
  gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, gitter, gl.STATIC_DRAW);
  gl.bindVertexArray(null);
  Object.assign(block, { vao, ibo, gitterIbo, gitterAnzahl: gitter.length, hoehe });
  state.gpu += position.byteLength + normal.byteLength + grid.byteLength + clientZ.byteLength
    + block.indizes.byteLength + gitter.byteLength;
  state.gpuLive += position.byteLength + normal.byteLength + grid.byteLength + clientZ.byteLength
    + block.indizes.byteLength + gitter.byteLength;
}

/* ----------------------------------------------------------- vergleichsbilder */
async function ladeVergleich() {
  const gl = state.gl;
  state.vergleich = new Map();
  const laeufe = [];
  for (const [key, block] of state.blocks) {
    const man = state.manifest;
    for (const art of ['bake', 'radar']) {
      const info = man[art][key];
      if (!info) continue;
      const tex = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([24, 26, 22, 255]));
      const cache = { tex, fertig: false };
      state.vergleich.set(`${art}:${key}`, cache);
      laeufe.push(fetch(PAKET + info.datei).then(r => r.blob()).then(blob => {
        state.laden.bytes += blob.size; state.laden.requests += 1;
        return createImageBitmap(blob);
      }).then(bitmap => {
        gl.bindTexture(gl.TEXTURE_2D, tex);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, bitmap);
        gl.generateMipmap(gl.TEXTURE_2D);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        cache.fertig = true; cache.breite = bitmap.width;
        state.gpu += bitmap.width * bitmap.height * 4 * 4 / 3;
      }).catch(fehler => console.warn(art, key, fehler)));
    }
  }
  await Promise.all(laeufe);
}

/* ---------------------------------------------------------------- shader */
function shader(typ, quelle) {
  const gl = state.gl, s = gl.createShader(typ);
  gl.shaderSource(s, quelle); gl.compileShader(s);
  if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s) + '\n' + quelle);
  return s;
}
function programm(vs, fs) {
  const gl = state.gl, p = gl.createProgram();
  gl.attachShader(p, shader(gl.VERTEX_SHADER, vs));
  gl.attachShader(p, shader(gl.FRAGMENT_SHADER, fs));
  gl.bindAttribLocation(p, 0, 'aPos'); gl.bindAttribLocation(p, 1, 'aNormal');
  gl.bindAttribLocation(p, 2, 'aGrid'); gl.bindAttribLocation(p, 3, 'aClientZ');
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
  return p;
}

const VS_TERRAIN = `#version 300 es
in vec3 aPos; in vec3 aNormal; in vec2 aGrid; in float aClientZ;
uniform mat4 uVP;
out vec3 vPos; out vec3 vNormal; out vec2 vGrid; out float vZ;
void main() {
  vPos = aPos; vNormal = aNormal; vGrid = aGrid; vZ = aClientZ;
  gl_Position = uVP * vec4(aPos, 1.0);
}`;

const FS_TERRAIN = `#version 300 es
precision highp float;
in vec3 vPos; in vec3 vNormal; in vec2 vGrid; in float vZ;
uniform sampler2D uTex; uniform sampler2D uMask; uniform sampler2D uShadow;
uniform float uU, uV, uRot, uAmbient, uAlphaMin;
uniform int uAxis, uHasMask, uUnlit, uShadowOn, uMaskFlip, uFlach;
uniform vec3 uLight;
uniform mat4 uLightVP;
out vec4 o;
float schatten() {
  vec4 lp = uLightVP * vec4(vPos, 1.0);
  vec3 sc = lp.xyz / lp.w * 0.5 + 0.5;
  if (sc.x < 0.0 || sc.x > 1.0 || sc.y < 0.0 || sc.y > 1.0 || sc.z > 1.0) return 1.0;
  vec2 texel = vec2(1.0 / 1024.0);
  float sum = 0.0;
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
    float d = texture(uShadow, sc.xy + vec2(x, y) * texel).r;
    sum += (sc.z - 0.0018 > d) ? 0.0 : 1.0;
  }
  return sum / 9.0;
}
void main() {
  float c = cos(uRot), s = sin(uRot);
  float east = vPos.x, north = -vPos.z, zc = vZ;
  vec2 uv;
  if (uAxis == 3) uv = vec2(uU * (c * east - s * north), uV * (s * east + c * north));
  else if (uAxis == 2) uv = vec2(uU * (c * east - s * zc), uV * (s * east + c * zc));
  else if (uAxis == 1) uv = vec2(uU * (c * north - s * zc), uV * (s * north + c * zc));
  else uv = vec2(uU * (c * zc - s * east), uV * (s * zc + c * east));
  vec3 albedo = uFlach == 1 ? vec3(0.8) : texture(uTex, uv).rgb;
  float a = uHasMask == 1 ? texture(uMask, vec2(vGrid.x, uMaskFlip == 1 ? 1.0 - vGrid.y : vGrid.y)).r : 1.0;
  a = max(a, uAlphaMin);
  if (a < 0.002) discard;
  float ndl = max(dot(normalize(vNormal), uLight), 0.0);
  float licht = uUnlit == 1 ? 1.0 : uAmbient + (1.0 - uAmbient) * ndl;
  if (uUnlit == 0 && uShadowOn == 1) licht *= 0.35 + 0.65 * schatten();
  o = vec4(albedo * licht, a);
}`;

const FS_BILD = `#version 300 es
precision highp float;
in vec3 vPos; in vec3 vNormal; in vec2 vGrid; in float vZ;
uniform sampler2D uBild;
out vec4 o;
void main() {
  o = vec4(texture(uBild, vec2(vGrid.x, 1.0 - vGrid.y)).rgb, 1.0);
}`;

const VS_DEPTH = `#version 300 es
in vec3 aPos; uniform mat4 uVP;
void main() { gl_Position = uVP * vec4(aPos, 1.0); }`;
const FS_DEPTH = `#version 300 es
precision mediump float;
void main() {}`;

const VS_POST = `#version 300 es
out vec2 uv;
void main() {
  uv = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
  gl_Position = vec4(uv * 2.0 - 1.0, 0.0, 1.0);
}`;

// 2B000A19, PS at +0xA4B; log2/exp2 written as pow, including black.
const FS_POST = `#version 300 es
precision highp float;
uniform sampler2D Sampler_DiffuseTexture;
uniform float c_FrameBufferGammaContrastOffsetAmount;
uniform float c_FrameBufferGammaBrightnessOffsetAmount;
uniform float c_FrameBufferGammaGammaOffsetAmount;
in vec2 uv;
out vec4 color;
void main() {
  vec3 rgb = texture(Sampler_DiffuseTexture, uv).rgb;
  rgb = pow(rgb, vec3(1.0 / c_FrameBufferGammaGammaOffsetAmount));
  rgb = rgb * c_FrameBufferGammaContrastOffsetAmount + c_FrameBufferGammaBrightnessOffsetAmount;
  color = vec4(clamp(rgb, 0.0, 1.0), 1.0);
}`;

function zeichneClientMitPost(mvp) {
  const gl = state.gl, c = state.client;
  if (!c.postProg) {
    c.postProg = programm(VS_POST, FS_POST);
    c.postTex = kleineTextur(gl, [0, 0, 0, 255]);
    c.postFbo = gl.createFramebuffer();
    c.postDepth = gl.createRenderbuffer();
    state.gpu += 4; state.gpuLive += 4;
    c.postUni = Object.fromEntries([
      'Sampler_DiffuseTexture', 'c_FrameBufferGammaContrastOffsetAmount',
      'c_FrameBufferGammaBrightnessOffsetAmount', 'c_FrameBufferGammaGammaOffsetAmount',
    ].map(name => [name, gl.getUniformLocation(c.postProg, name)]));
  }
  // Only the live panel goes through an offscreen buffer. Apply the colour
  // correction once after the A8 blends, leaving Alt and Bake unchanged.
  const [x, y, w, h] = gl.getParameter(gl.VIEWPORT);
  const scissor = gl.isEnabled(gl.SCISSOR_TEST);
  gl.bindFramebuffer(gl.FRAMEBUFFER, c.postFbo);
  gl.activeTexture(gl.TEXTURE0);
  gl.bindTexture(gl.TEXTURE_2D, c.postTex);
  if (c.postW !== w || c.postH !== h) {
    const bytes = 8 * w * h - (c.postW ? 8 * c.postW * c.postH : 4);
    state.gpu += bytes; state.gpuLive += bytes;
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, c.postTex, 0);
    gl.bindRenderbuffer(gl.RENDERBUFFER, c.postDepth);
    gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, w, h);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, c.postDepth);
    if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) {
      throw new Error('Bree post-process framebuffer is incomplete');
    }
    c.postW = w; c.postH = h;
  }
  gl.viewport(0, 0, w, h);
  gl.disable(gl.SCISSOR_TEST);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  zeichneClient(mvp);
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  gl.viewport(x, y, w, h);
  if (scissor) gl.enable(gl.SCISSOR_TEST);
  gl.activeTexture(gl.TEXTURE0);
  gl.bindTexture(gl.TEXTURE_2D, c.postTex);
  gl.disable(gl.DEPTH_TEST);
  gl.useProgram(c.postProg);
  gl.uniform1i(c.postUni.Sampler_DiffuseTexture, 0);
  gl.uniform1f(c.postUni.c_FrameBufferGammaContrastOffsetAmount, c.post.contrast);
  gl.uniform1f(c.postUni.c_FrameBufferGammaBrightnessOffsetAmount, c.post.brightnessOffset);
  gl.uniform1f(c.postUni.c_FrameBufferGammaGammaOffsetAmount, c.post.gamma);
  gl.drawArrays(gl.TRIANGLES, 0, 3);
  gl.enable(gl.DEPTH_TEST);
  state.draws += 1;
}

/* ------------------------------------------------------------------ setup */
function richteEin() {
  // The water pass blits its single-sample offscreen frame into the canvas.
  // WebGL2 forbids blitting into a multisampled default framebuffer, so the
  // water scenes run without MSAA; every other scene keeps it.
  const gl = canvas.getContext('webgl2', { antialias: !WASSER, alpha: false, powerPreference: 'high-performance' });
  if (!gl) throw new Error('WebGL2 fehlt');
  state.gl = gl;
  state.prog = programm(VS_TERRAIN, FS_TERRAIN);
  state.bildProg = programm(VS_TERRAIN, FS_BILD);
  state.depthProg = programm(VS_DEPTH, FS_DEPTH);
  richteClientShaderEin(gl);
  state.uni = {};
  for (const name of ['uVP', 'uTex', 'uMask', 'uShadow', 'uU', 'uV', 'uRot', 'uAmbient', 'uAxis', 'uHasMask', 'uUnlit', 'uShadowOn', 'uMaskFlip', 'uAlphaMin', 'uFlach', 'uLight', 'uLightVP'])
    state.uni[name] = gl.getUniformLocation(state.prog, name);
  state.uniBild = gl.getUniformLocation(state.bildProg, 'uBild');
  state.uniDepth = gl.getUniformLocation(state.depthProg, 'uVP');
  gl.enable(gl.DEPTH_TEST);
  gl.depthFunc(gl.LEQUAL);
  gl.disable(gl.CULL_FACE);
  // shadow map: the terrain is the only caster in this PoC
  const st = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, st);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.DEPTH_COMPONENT24, 1024, 1024, 0, gl.DEPTH_COMPONENT, gl.UNSIGNED_INT, null);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  const fbo = gl.createFramebuffer();
  gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
  gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, st, 0);
  gl.drawBuffers([gl.NONE]); gl.readBuffer(gl.NONE);
  if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) console.warn('Schatten-FBO unvollständig');
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  state.shadowTex = st; state.shadowFbo = fbo;
  state.shadowSampler = gl.createSampler();
  gl.samplerParameteri(state.shadowSampler, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.samplerParameteri(state.shadowSampler, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.samplerParameteri(state.shadowSampler, gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE);
  gl.samplerParameteri(state.shadowSampler, gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL);
  gl.samplerParameteri(state.shadowSampler, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.samplerParameteri(state.shadowSampler, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  state.gpu += 1024 * 1024 * 4;
}

function baueSchatten() {
  const gl = state.gl;
  const ziel = state.objekte ? [0.58, 1.04, -0.40] : [0.0, 1.0, -1.2];
  const licht = state.client.sunDirection;
  const abstand = 5 / Math.hypot(...licht);
  const auge = ziel.map((v, i) => v + licht[i] * abstand);
  const radius = state.objekte ? 0.65 : 2.8;
  state.shadowVP = multiply(ortho(-radius, radius, -radius, radius, 0.1, 12),
    lookAt(auge, ziel, [0, 1, 0]));
  gl.bindFramebuffer(gl.FRAMEBUFFER, state.shadowFbo);
  gl.viewport(0, 0, 1024, 1024);
  gl.depthMask(true);
  gl.clear(gl.DEPTH_BUFFER_BIT);
  gl.colorMask(false, false, false, false);
  gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.depthMask(true);
  // Slope bias during the one-off caster pass avoids texel stair-step
  // self-occlusion on nearly edge-on ground without extra fragment work.
  gl.enable(gl.POLYGON_OFFSET_FILL);
  gl.polygonOffset(1.5, 2);
  gl.useProgram(state.depthProg);
  gl.uniformMatrix4fv(state.uniDepth, false, state.shadowVP);
  for (const block of state.blocks.values()) {
    gl.bindVertexArray(block.vao);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, block.gitterIbo);
    gl.drawElements(gl.TRIANGLES, block.gitterAnzahl, gl.UNSIGNED_SHORT, 0);
  }
  if (state.objekte && state.objektWerfer !== false) {
    zeichneObjekte(state.objekte.modes.at(-1), state.shadowVP, auge, true);
  }
  gl.disable(gl.POLYGON_OFFSET_FILL);
  gl.colorMask(true, true, true, true);
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  state.shadowDone = true;
}

/* --------------------------------------------- client terrain shader (port)
 * Record 2B0009C7, VS block 00 and PS block 01. The GLSL lives in
 * shader/terrain-client-2B0009C7.js; this file only feeds the constants that
 * the constant tables name (VS c0..c15 + the two point-light arrays, PS c0..c6)
 * and binds the samplers under the client's names.
 */
function richteClientShaderEin(gl) {
  const c = state.client;
  const vs = shader(gl.VERTEX_SHADER, MQL_TERRAIN_CLIENT.vs);
  const link = (source) => {
    const prog = gl.createProgram();
    const fs = shader(gl.FRAGMENT_SHADER, source);
    gl.attachShader(prog, vs);
    gl.attachShader(prog, fs);
    gl.bindAttribLocation(prog, 0, 'aPos');
    gl.bindAttribLocation(prog, 1, 'aNormal');
    gl.bindAttribLocation(prog, 2, 'aGrid');
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
    gl.deleteShader(fs);
    gl.uniformBlockBinding(prog, gl.getUniformBlockIndex(prog, 'VSConstants'), 0);
    gl.uniformBlockBinding(prog, gl.getUniformBlockIndex(prog, 'PSConstants'), 1);
    const uni = {};
    for (const name of ['Sampler_ColorAndGloss', 'Sampler_ColorAndGloss2', 'Sampler_TSNormal',
      'Sampler_TSNormal2', 'Sampler_OpacityAlpha', 'uMaskFlip', 'uMaterialRotation',
      'uOverlayRotation', 'uTerrainDepth', 'uTerrainShadow', 'uShadowVP']) {
      uni[name] = gl.getUniformLocation(prog, name);
    }
    return { prog, uni };
  };
  c.mitOverlay = link(basis ? MQL_TERRAIN_CLIENT.fsOriginal : MQL_TERRAIN_CLIENT.fs);
  Object.assign(c, c.mitOverlay);
  // Compile with the same zero-opacity input the flat layers already use.
  // The driver can then omit reads that cannot contribute to their colour.
  c.ohneOverlay = basis ? c.mitOverlay : link(MQL_TERRAIN_CLIENT.fsWithoutOverlay);
  // With a zero hemisphere input a single layer's normal cannot affect the
  // result: the original direct term already uses the vertex normal.
  c.ohneHemisphaere = basis ? c.mitOverlay : link(MQL_TERRAIN_CLIENT.fsFlatDaylight);
  gl.deleteShader(vs);

  c.vsBytes = new ArrayBuffer(32 * 16 + 2 * 16);
  c.vsF = new Float32Array(c.vsBytes);
  c.vsI = new Int32Array(c.vsBytes);
  c.psBytes = new ArrayBuffer(7 * 16);
  c.psF = new Float32Array(c.psBytes);
  c.vsOffset = Object.fromEntries(MQL_TERRAIN_CLIENT.vsSlots.map((name, i) => [name, i * 4]));
  c.psOffset = Object.fromEntries(MQL_TERRAIN_CLIENT.psSlots.map((name, i) => [name, i * 4]));
  c.uboVs = gl.createBuffer();
  gl.bindBuffer(gl.UNIFORM_BUFFER, c.uboVs);
  gl.bufferData(gl.UNIFORM_BUFFER, c.vsBytes.byteLength, gl.DYNAMIC_DRAW);
  gl.bindBufferBase(gl.UNIFORM_BUFFER, 0, c.uboVs);
  c.uboPs = gl.createBuffer();
  gl.bindBuffer(gl.UNIFORM_BUFFER, c.uboPs);
  gl.bufferData(gl.UNIFORM_BUFFER, c.psBytes.byteLength, gl.DYNAMIC_DRAW);
  gl.bindBufferBase(gl.UNIFORM_BUFFER, 1, c.uboPs);

  c.flach = kleineTextur(gl, [128, 128, 255, 255]);
  c.weiss = kleineTextur(gl, [255, 255, 255, 255]);
  state.gpu += 8; state.gpuLive += 8;
}

function kleineTextur(gl, rgba) {
  const t = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, t);
  gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(rgba));
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.REPEAT);
  return t;
}

/* c0..c3 rows of the model→clip matrix (client layout: one vec4 per row),
 * c4..c6 model→world, c7..c9 model→world rotation, c10 eye, c11 fog near,
 * c12 fog range, c13 clipping plane 0, c14 dir light colour, c15 dir light
 * direction, ARRAYBASE_16/24 point lights, i0/i1 light loop bounds. */
function fuelleVsClient(mvp, auge) {
  const c = state.client, f = c.vsF, iv = c.vsI, gl = state.gl;
  for (let r = 0; r < 4; r++) {
    f[r * 4] = mvp[r]; f[r * 4 + 1] = mvp[4 + r];
    f[r * 4 + 2] = mvp[8 + r]; f[r * 4 + 3] = mvp[12 + r];
  }
  f[16] = WELT.sx; f[17] = 0; f[18] = 0; f[19] = 0;
  f[20] = 0; f[21] = WELT.sy; f[22] = 0; f[23] = WELT.y0;
  f[24] = 0; f[25] = 0; f[26] = WELT.sz; f[27] = 0;
  for (let r = 0; r < 3; r++) {
    f[28 + r * 4] = r === 0 ? 1 : 0;
    f[28 + r * 4 + 1] = r === 1 ? 1 : 0;
    f[28 + r * 4 + 2] = r === 2 ? 1 : 0;
    f[28 + r * 4 + 3] = 0;
  }
  f[40] = WELT.sx * auge[0];
  f[41] = WELT.sy * auge[1] + WELT.y0;
  f[42] = WELT.sz * auge[2];
  f[43] = 1;
  const fog = szenennebel(c);
  f.set([fog.near, 0, 0, 0], c.vsOffset.c_DistanceFogNear);
  f.set([fog.range, 0, 0, 0], c.vsOffset.c_DistanceFogRange);
  f[52] = 0; f[53] = 0; f[54] = 0; f[55] = 1;
  const s = c.sunFarbe, k = state.light ? c.sunStaerke : 0;
  f.set([s[0] * k, s[1] * k, s[2] * k, 0], c.vsOffset.c_DirLightX_DiffuseColorTimesMatColor);
  const norm = Math.hypot(...c.sunDirection);
  f.set([...c.sunDirection.map(x => -x / norm), 0], c.vsOffset.c_DirLightX_WorldSpaceDirection);
  // Lantern point lights: client_cell_1.dat light entities, block by=118,
  // bx=117. The arrays are eight slots each; the VS loop reads i0.x entries
  // starting at i0.y with step i0.z (shader/terrain-client-2B0009C7.js).
  const lichter = nachtT && !ohneLichter ? MQL_NACHT.lichter : [];
  for (let i = 0; i < 8; i++) {
    const l = lichter[i];
    if (l) {
      const w = l.intensity * (state.light ? 1 : 0);
      f[64 + i * 4] = l.rgb[0] / 255 * w; f[65 + i * 4] = l.rgb[1] / 255 * w;
      f[66 + i * 4] = l.rgb[2] / 255 * w; f[67 + i * 4] = l.range * l.range;
      f[96 + i * 4] = l.welt[0]; f[97 + i * 4] = l.welt[1]; f[98 + i * 4] = l.welt[2];
      f[99 + i * 4] = l.falloff * attenFaktor;
    } else {
      for (let q = 0; q < 4; q++) { f[64 + i * 4 + q] = 0; f[96 + i * 4 + q] = 0; }
    }
  }
  iv[128] = Math.min(8, lichter.length); iv[129] = 0; iv[130] = 1; iv[131] = 0;
  iv[132] = 1; iv[133] = 0; iv[134] = 0; iv[135] = 0;   // 1 dir light
  gl.bindBuffer(gl.UNIFORM_BUFFER, c.uboVs);
  gl.bufferSubData(gl.UNIFORM_BUFFER, 0, c.vsBytes);
}

function szenennebel(c) {
  if (c.nebelAus) return { near: 1e9, range: 1, color: c.nebelFarbe };
  return { near: c.nebelNah, range: c.nebelRange, color: c.nebelFarbe };
}

/* Night scene: the 0x1A000000 key selected by ?nacht=<fraction> and the
 * lantern lights of the west-gate block. Values are record bytes, see
 * NIGHT.md; this only feeds them to the ported client shader. */
function wendeNachtAn() {
  if (!nachtT) return;
  Object.assign(state.client, MQL_NACHT.profil(nachtT));
  // The PoC shadow map still carries the daylight stub sun; moonlight
  // shadows are not evidenced, so the night scene runs without it.
  state.client.terrainShadow = false;
  state.shadow = false;
  if (postAn) state.client.postAktiv = true;
  const schalter = el('schatten');
  if (schalter) schalter.checked = false;
  if (state.reglerSetzen) state.reglerSetzen();
  nachtKamera();
}

/* Ground height (PoC y) at a block-local client position, bilinear on the
 * 33x33 grid; 5 client units per grid step. */
function bodenHoehe(block, lx, ly) {
  const gi = Math.max(0, Math.min(32, lx / 5)), gj = Math.max(0, Math.min(32, ly / 5));
  const i0 = Math.min(32, Math.floor(gi)), j0 = Math.min(32, Math.floor(gj));
  const i1 = Math.min(32, i0 + 1), j1 = Math.min(32, j0 + 1);
  const fi = gi - i0, fj = gj - j0;
  const h = (j, i) => block.hoehe[j * N + i];
  return (h(j0, i0) * (1 - fi) + h(j0, i1) * fi) * (1 - fj) +
    (h(j1, i0) * (1 - fi) + h(j1, i1) * fi) * fj;
}

/* A camera at a known game position: block-local client coordinates of the
 * look-at point, eye height above it in client units, yaw/pitch. The eye sits
 * dist away, so dist = height / (WELT.sy * sin(pitch)). */
function setzeSzeneKamera(blockKey, lx, ly, augeHoehe, yaw, pitch) {
  const block = state.blocks.get(blockKey);
  if (!block) return false;
  const x = (block.meta.bx - BASE_X) * 0.8 + lx / 200;
  const z = -((block.meta.by - BASE_Y) * 0.8 + ly / 200);
  const y = bodenHoehe(block, lx, ly) + augeHoehe / WELT.sy;
  Object.assign(state.cam, {
    x, z, y, yaw,
    pitch, dist: (augeHoehe / WELT.sy) / Math.sin(pitch),
  });
  return true;
}

/* Player positions of the game frames. Night: 29.6S 53.0W -> block x 117.25,
 * y 118.5, i.e. 18.5 client units west of the gate entity (block-local
 * 58.53, 86.61) looking east. Day: 29.6S 51.5W -> block x 119.1, y 118.5,
 * block-local (16, 80) of block by=118, bx=119. The gate and houses are not in
 * this package (see NIGHT.md), so both frames measure ground surfaces. */
function nachtKamera() {
  if (nahAnsicht) setzeSzeneKamera('118_117', 66.0, 84.0, 100.0, -Math.PI / 2, 1.3);
  else setzeSzeneKamera('118_117', 58.52576446533203, 86.60948181152344, 1.7,
    -Math.PI / 2, 0.05);
  state.block = 'nacht';
  document.querySelectorAll('#bloecke button').forEach(k => k.classList.remove('an'));
}

/* Day frame 15.46.13: Bree 29.6S 51.5W, block by=118/bx=119, local (16, 80). */
function tagKamera() {
  // 29.1S 52.6W lies on the original PoC farmland block by=119, bx=117.
  if (farmAnsicht) { setzeSzeneKamera('119_117', 120.0, 30.0, 100.0, -Math.PI / 2, 1.3); }
  else if (nahAnsicht) setzeSzeneKamera('118_119', 24.0, 70.0, 100.0, -Math.PI / 2, 1.3);
  else setzeSzeneKamera('118_119', 16.0, 80.0, 1.7, -Math.PI / 2, 0.05);
  state.block = 'tag';
  document.querySelectorAll('#bloecke button').forEach(k => k.classList.remove('an'));
}

/* c0 triplanar scale (world units per repeat), c1 snow/overlay edge factor,
 * c2 snow/overlay opacity, c3 distance fog colour, c4 block origin,
 * c5 ambient, c6 hemispheric ambient. */
function fuellePsClient(tile, kante, deckung, ursprung) {
  const c = state.client, f = c.psF, gl = state.gl;
  f[0] = tile; f[1] = 0; f[2] = 0; f[3] = 0;
  f[4] = kante; f[5] = 0; f[6] = 0; f[7] = 0;
  f[8] = deckung; f[9] = 0; f[10] = 0; f[11] = 0;
  f.set([...szenennebel(c).color, 0], c.psOffset.c_DistanceFogColor);
  f[16] = ursprung[0]; f[17] = ursprung[1]; f[18] = 0; f[19] = 0;
  f.set([...c.ambientFarbe.map(x => x * c.ambient), 0], c.psOffset.c_MaterialDiffuseTimesAmbientLight);
  f.set([c.hemisphaerisch, c.hemisphaerisch, c.hemisphaerisch, 0],
    c.psOffset.c_MaterialDiffuseTimesHemisphericAmbientLight);
  gl.bindBuffer(gl.UNIFORM_BUFFER, c.uboPs);
  gl.bufferSubData(gl.UNIFORM_BUFFER, 0, c.psBytes);
}

function materialRotation(material) {
  const radians = (state.client.rotation ? material.rotation : 0) * Math.PI / 180;
  const cos = Math.cos(radians), sin = Math.sin(radians);
  return [cos, sin, -sin, cos];
}

function grundMaterial(block) {
  const man = state.manifest;
  let best = null;
  for (const s of block.meta.schichten) {
    if (!s.count) continue;
    const m = man.materialien[String(s.m)];
    if (!m || !state.textures.get(m.diffuse)) continue;
    if (/Grass/i.test(m.name)) return m;
    if (!best || s.count > best.count) best = { m, count: s.count };
  }
  return best ? best.m : null;
}

/* ----------------------------------------------------------------- camera */
function zielFuerBlock(key) {
  if (WASSER) {
    // The scene package names its blocks <by>_<bx>; their centre is the middle
    // of the water patch, half a block past the first block's origin.
    const blocks = [...state.blocks.values()];
    const bx = blocks.reduce((sum, b) => sum + b.meta.bx, 0) / blocks.length;
    const by = blocks.reduce((sum, b) => sum + b.meta.by, 0) / blocks.length;
    return {
      x: (bx - BASE_X) * 0.8 + 0.4,
      z: -((by - BASE_Y) * 0.8) - 0.4,
      y: state.wasser ? state.wasser.y : blocks[0].hoehe[16 * N + 16],
    };
  }
  if (key === 'alle') {
    const town = state.blocks.get('117_119') || state.blocks.values().next().value;
    if (!town) return { x: 0.4, z: -0.4, y: 1 };
    const i = 16, j = 16;
    return { x: (town.meta.bx - BASE_X) * 0.8 + i * STEP, z: -((town.meta.by - BASE_Y) * 0.8 + j * STEP), y: town.hoehe[j * N + i] };
  }
  const block = state.blocks.get(key);
  if (!block) return { x: 0.4, z: -0.4, y: 1 };
  const i = 16, j = 16;
  return { x: (block.meta.bx - BASE_X) * 0.8 + i * STEP, z: -((block.meta.by - BASE_Y) * 0.8 + j * STEP), y: block.hoehe[j * N + i] };
}

function pflasterZiel() {
  const block = state.blocks.get('117_119');
  // A8 coverage for materials 10/674 peaks around this Bree grid point;
  // the centroid of their triangle ranges lands in a grassy patch.
  const i = 22, j = 13;
  return {
    x: (block.meta.bx - BASE_X) * 0.8 + i * STEP,
    z: -((block.meta.by - BASE_Y) * 0.8 + j * STEP),
    y: block.hoehe[j * N + i],
  };
}

function setzeZiel() {
  if (nachtT && state.block === 'nacht') { nachtKamera(); return; }
  if (tagAnsicht && state.block === 'tag') { tagKamera(); return; }
  const ziel = state.dist === 'pflaster' ? pflasterZiel() : zielFuerBlock(state.block);
  state.cam.x = ziel.x; state.cam.z = ziel.z; state.cam.y = ziel.y;
  if (state.objekte && (state.block === 'alle' || state.block === '117_119') && state.dist !== 'pflaster') {
    Object.assign(state.cam, { x: 0.65, y: 1.06, z: -0.38, pitch: 1.24,
      dist: state.dist / Math.sin(1.24) });
    return;
  }
  if (state.dist === 'pflaster') { state.cam.pitch = 0.72; state.cam.dist = 0.42; }
  else {
    // The three buttons name the camera height above the town, not an orbit
    // distance: 1.5 / 3 / 8 game units over Bree, top-down.
    state.cam.pitch = 1.42;
    state.cam.dist = state.dist / Math.sin(state.cam.pitch);
  }
}

function augeInWelt(punkt) {
  return [punkt[0] * WELT.sx, punkt[1] * WELT.sy + WELT.y0, punkt[2] * WELT.sz];
}

function augen() {
  const c = state.cam, cp = Math.cos(c.pitch);
  return [c.x + c.dist * Math.sin(c.yaw) * cp, c.y + c.dist * Math.sin(c.pitch), c.z + c.dist * Math.cos(c.yaw) * cp];
}

/* ----------------------------------------------------------------- zeichnen */
function zeichneObjekte(mode, vp, eye, shadow = false) {
  const result = BREE_OBJECTS.draw(state.gl, state.objekte, {
    mode, vp, eye, fog: szenennebel(state.client), world: WELT,
    sky: state.client, light: state.light, shadow, extraTrees: state.objektBaeume,
  });
  if (!shadow) {
    state.draws += result.draws;
    state.tris += result.triangles;
  }
}

/* Offscreen frame for the water pass: the client's water PS 01 samples the
 * already rendered scene (Sampler_FrameBufferTexture), so the ground is drawn
 * into a texture first and blitted back; WebGL cannot sample the bound target. */
function wasserFramebuffer(gl, width, height) {
  const w = state.wasserFbo;
  if (w && w.breite === width && w.hoehe === height) return w;
  if (w) {
    gl.deleteFramebuffer(w.fbo); gl.deleteTexture(w.tex); gl.deleteTexture(w.kopie);
    gl.deleteRenderbuffer(w.depth);
  }
  const tex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, width, height, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  const fbo = gl.createFramebuffer();
  gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
  gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
  const depth = gl.createRenderbuffer();
  gl.bindRenderbuffer(gl.RENDERBUFFER, depth);
  gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, width, height);
  gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, depth);
  if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) {
    throw new Error('water framebuffer incomplete');
  }
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  const kopie = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, kopie);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, width, height, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  const bytes = width * height * 16;
  state.gpu += bytes; state.gpuLive += bytes;
  state.wasserFbo = { fbo, tex, kopie, depth, breite: width, hoehe: height };
  return state.wasserFbo;
}

function zeichneWasserSzene(mvp, ziel, auge) {
  const gl = state.gl, c = state.client;
  const [x, y, w, h] = gl.getParameter(gl.VIEWPORT);
  const zielFbo = wasserFramebuffer(gl, canvas.width, canvas.height);
  gl.bindFramebuffer(gl.FRAMEBUFFER, zielFbo.fbo);
  // Same viewport rect as the panel on screen: the projection aspect and the
  // blitted region must agree, also in the three-panel comparison.
  gl.viewport(x, y, w, h);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  zeichneClient(mvp);
  const stub = (name) => { const e = gl.getError(); if (e) state.wasserFehler.push([name, e]); };
  stub('ground');
  // Copy the finished ground frame into a second texture: the water program
  // samples it as Sampler_FrameBufferTexture while drawing into the same fbo.
  gl.bindFramebuffer(gl.READ_FRAMEBUFFER, zielFbo.fbo);
  gl.activeTexture(gl.TEXTURE7);
  gl.bindTexture(gl.TEXTURE_2D, zielFbo.kopie);
  gl.copyTexSubImage2D(gl.TEXTURE_2D, 0, x, y, x, y, w, h);
  stub('copy');
  gl.bindFramebuffer(gl.FRAMEBUFFER, zielFbo.fbo);
  gl.viewport(x, y, w, h);
  if (state.wasserAn && state.wasser) {
    // Same frame as the ground port: game units without the block base offset.
    const eye = [auge[0] * WELT.sx, auge[1] * WELT.sy + WELT.y0, auge[2] * WELT.sz];
    const r = POC_WATER.draw(gl, state.wasser, mvp, [BASE_X, BASE_Y], WELT, eye,
      szenennebel(c), c, performance.now() / 1000, zielFbo.kopie);
    state.draws += r.draws; state.tris += r.triangles;
    stub('water');
  }
  gl.bindFramebuffer(gl.READ_FRAMEBUFFER, zielFbo.fbo);
  gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, null);
  gl.blitFramebuffer(x, y, x + w, y + h, x, y, x + w, y + h,
    gl.COLOR_BUFFER_BIT, gl.NEAREST);
  stub('blit');
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  gl.viewport(x, y, w, h);
}

function zeichne(bildArt, vp, ziel, aspect) {
  const gl = state.gl;
  const grund = (nachtT || tagAnsicht) ? state.client.nebelFarbe : [0.043, 0.051, 0.039];
  gl.clearColor(grund[0], grund[1], grund[2], 1);
  gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.depthMask(true);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  const auge = augen();
  const nahe = (nachtT || tagAnsicht) ? 0.002 : (state.objekte ? 0.005 : 0.05);
  const mvp = multiply(perspective(45 * Math.PI / 180, aspect, nahe, 120),
    lookAt(auge, [ziel.x, ziel.y, ziel.z], [0, 1, 0]));
  state.lastMvp = mvp; state.mvpAuge = auge;

  if (state.objekte && (bildArt === 'client' || bildArt === 'objekt-alt')) {
    zeichneClient(mvp);
    const mode = bildArt === 'objekt-alt' && state.objekte.modes.includes('alt') ? 'alt' : state.objekte.modes.at(-1);
    zeichneObjekte(mode, mvp, auge);
    return;
  }

  if (bildArt === 'client') {
    // ?direkt draws the ground without the water path (A/B of the same frame).
    if (WASSER && !new URLSearchParams(location.search).has('direkt')) zeichneWasserSzene(mvp, ziel, auge);
    else if (state.client.postAktiv) zeichneClientMitPost(mvp);
    else zeichneClient(mvp);
    return;
  }

  if (bildArt === 'bake' || bildArt === 'radar') {
    gl.useProgram(state.bildProg);
    const locVP = state.uniBildVP || (state.uniBildVP = gl.getUniformLocation(state.bildProg, 'uVP'));
    gl.uniformMatrix4fv(locVP, false, mvp);
    gl.uniform1i(gl.getUniformLocation(state.bildProg, 'uBild'), 0);
    gl.activeTexture(gl.TEXTURE0);
    gl.disable(gl.BLEND); gl.depthMask(true);
    for (const [key, block] of state.blocks) {
      if (state.block !== 'alle' && state.block !== key) {
        // still draw all three in the comparison; the block button only moves the camera
      }
      const cache = state.vergleich.get(`${bildArt}:${key}`);
      if (!cache) continue;
      gl.bindTexture(gl.TEXTURE_2D, cache.tex);
      gl.bindVertexArray(block.vao);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, block.gitterIbo);
      gl.drawElements(gl.TRIANGLES, block.gitterAnzahl, gl.UNSIGNED_SHORT, 0);
      state.draws += 1; state.tris += block.gitterAnzahl / 3;
    }
    gl.bindVertexArray(null);
    return;
  }

  if (state.nodotest) { /* debug */ }
  // depth prepass of the ground surface
  gl.useProgram(state.depthProg);
  gl.uniformMatrix4fv(state.uniDepth, false, mvp);
  gl.colorMask(false, false, false, false);
  gl.depthMask(true); gl.disable(gl.BLEND);
  // Coplanar layer triangles pass LEQUAL only when the prepass sits a little
  // further away; the offset is in depth units, not world units.
  gl.enable(gl.POLYGON_OFFSET_FILL);
  gl.polygonOffset(0, 0);
  for (const block of state.blocks.values()) {
    gl.bindVertexArray(block.vao);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, block.gitterIbo);
    gl.drawElements(gl.TRIANGLES, block.gitterAnzahl, gl.UNSIGNED_SHORT, 0);
    state.draws += 1;
  }
  gl.polygonOffset(-40, -40);
  gl.colorMask(true, true, true, true);
  gl.depthMask(false);
  gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);

  gl.useProgram(state.prog);
  if (state.nodotest) gl.disable(gl.DEPTH_TEST);
  gl.uniformMatrix4fv(state.uni.uVP, false, mvp);
  gl.uniform3fv(state.uni.uLight, LIGHT);
  gl.uniform1f(state.uni.uAmbient, 0.42);
  gl.uniform1i(state.uni.uUnlit, state.light ? 0 : 1);
  gl.uniform1i(state.uni.uShadowOn, state.shadow && state.shadowDone ? 1 : 0);
  gl.uniform1i(state.uni.uMaskFlip, state.maskFlip ? 1 : 0);
  gl.uniform1f(state.uni.uAlphaMin, state.alphaMin || 0);
  gl.uniform1i(state.uni.uFlach, state.flach ? 1 : 0);
  gl.uniformMatrix4fv(state.uni.uLightVP, false, state.shadowVP || new Float32Array(16));
  gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, state.shadowTex);
  gl.uniform1i(state.uni.uShadow, 2);

  const man = state.manifest;
  for (const [key, block] of state.blocks) {
    const schichten = block.meta.schichten
      .filter(s => s.count > 0 && man.materialien[String(s.m)])
      .sort((a, b) => man.materialien[String(a.m)].depth - man.materialien[String(b.m)].depth);
    gl.bindVertexArray(block.vao);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, block.ibo);
    for (const schicht of schichten) {
      const mat = man.materialien[String(schicht.m)];
      const tex = state.textures.get(mat.diffuse);
      if (!tex) continue;
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex.tex);
      gl.uniform1i(state.uni.uTex, 0);
      const mask = schicht.mask ? state.masks.get(schicht.mask) : null;
      gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, mask || null);
      gl.uniform1i(state.uni.uMask, 1);
      gl.uniform1i(state.uni.uHasMask, (mask && !state.maskAus) ? 1 : 0);
      gl.uniform1f(state.uni.uU, mat.u * (mat.scale_offset ? mat.scale_offset[0] : 1));
      gl.uniform1f(state.uni.uV, mat.v * (mat.scale_offset ? mat.scale_offset[2] : 1));
      gl.uniform1f(state.uni.uRot, mat.rotation * Math.PI / 180);
      gl.uniform1i(state.uni.uAxis, mat.axis);
      gl.drawElements(gl.TRIANGLES, schicht.count, gl.UNSIGNED_SHORT, schicht.start * 2);
      state.draws += 1; state.tris += schicht.count / 3;
    }
  }
  gl.bindVertexArray(null);
  gl.disable(gl.BLEND);
  gl.disable(gl.POLYGON_OFFSET_FILL);
  gl.enable(gl.DEPTH_TEST);
}

function zeichneClient(mvp) {
  const gl = state.gl, c = state.client, man = state.manifest;
  // Depth prepass of the whole ground surface, exactly as in the old path:
  // coplanar layer triangles need the prepass one depth notch further away.
  gl.useProgram(state.depthProg);
  gl.uniformMatrix4fv(state.uniDepth, false, mvp);
  gl.colorMask(false, false, false, false);
  gl.depthMask(true); gl.disable(gl.BLEND);
  gl.enable(gl.POLYGON_OFFSET_FILL);
  gl.polygonOffset(0, 0);
  for (const block of state.blocks.values()) {
    gl.bindVertexArray(block.vao);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, block.gitterIbo);
    gl.drawElements(gl.TRIANGLES, block.gitterAnzahl, gl.UNSIGNED_SHORT, 0);
    state.draws += 1;
  }
  gl.polygonOffset(-40, -40);
  gl.colorMask(true, true, true, true);
  gl.depthMask(false);
  gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);

  fuelleVsClient(mvp, augen());
  const shadowOn = state.light && state.shadow && state.shadowDone && c.terrainShadow;
  const flach = c.hemisphaerisch === 0 ? c.ohneHemisphaere : c.ohneOverlay;
  for (const { prog, uni } of new Set([c.mitOverlay, flach])) {
    gl.useProgram(prog);
    gl.uniform1i(uni.Sampler_ColorAndGloss, 0);
    gl.uniform1i(uni.Sampler_ColorAndGloss2, 1);
    gl.uniform1i(uni.Sampler_TSNormal, 2);
    gl.uniform1i(uni.Sampler_TSNormal2, 3);
    gl.uniform1i(uni.Sampler_OpacityAlpha, 4);
    gl.uniform1i(uni.uTerrainDepth, 5);
    gl.uniform1i(uni.uTerrainShadow, shadowOn ? 1 : 0);
    if (state.shadowVP) gl.uniformMatrix4fv(uni.uShadowVP, false, state.shadowVP);
    gl.uniform1f(uni.uMaskFlip, state.maskFlip ? 1 : 0);
  }
  gl.activeTexture(gl.TEXTURE5); gl.bindTexture(gl.TEXTURE_2D, state.shadowTex);
  gl.bindSampler(5, state.shadowSampler);
  let aktiv = flach;

  for (const block of state.blocks.values()) {
    const grund = grundMaterial(block);
    const grundTex = grund ? state.textures.get(grund.diffuse) : null;
    const ursprung = [(block.meta.bx - BASE_X) * 160, (block.meta.by - BASE_Y) * 160];
    const schichten = block.meta.schichten
      .filter(s => s.count > 0 && man.materialien[String(s.m)])
      .sort((a, b) => man.materialien[String(a.m)].depth - man.materialien[String(b.m)].depth);
    gl.bindVertexArray(block.vao);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, block.ibo);
    for (const schicht of schichten) {
      const mat = man.materialien[String(schicht.m)];
      const tex = state.textures.get(mat.diffuse);
      if (!tex) continue;
      // c_TriplanarTextureScale = game units per texture repeat. The material u
      // is repeats per client unit (the bake uses it as texture repeats per
      // 160-unit block), so one repeat is 1/u client units. The shader receives
      // the vertex position in client units (model matrix WELT), so the value is
      // 1/u directly. The earlier 200/u (= WELT.sx/u) tiled 200x too coarsely.
      const u = mat.u * (mat.scale_offset ? mat.scale_offset[0] : 1);
      const tile = u > 0 ? 1 / u : 1;
      // Second material: the block's grass on the vertical cliff layers, so the
      // slope smoothstep fades rock into grass on flat ground, as the client's
      // two-material terrain pass does. Flat layers keep one material.
      const klippe = mat.axis === 1 || mat.axis === 2;
      const deckung = klippe || c.overall ? c.deckung : 0;
      const program = deckung === 0 ? flach : c.mitOverlay;
      if (aktiv !== program) {
        aktiv = program;
        gl.useProgram(aktiv.prog);
      }
      const { uni } = aktiv;
      fuellePsClient(tile, c.kante, deckung, ursprung);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex.tex);
      gl.uniformMatrix2fv(uni.uMaterialRotation, false, materialRotation(mat));
      const normal = c.normalen && state.textures.get(mat.normal);
      gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, normal ? normal.tex : c.flach);
      if (basis || deckung !== 0) {
        const overlayMat = deckung !== 0 && grundTex ? grund : mat;
        const overlay = state.textures.get(overlayMat.diffuse);
        const overlayNormal = c.normalen && state.textures.get(overlayMat.normal);
        gl.uniformMatrix2fv(uni.uOverlayRotation, false, materialRotation(overlayMat));
        gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, overlay.tex);
        gl.activeTexture(gl.TEXTURE3); gl.bindTexture(gl.TEXTURE_2D, overlayNormal ? overlayNormal.tex : c.flach);
      }
      const mask = schicht.mask ? state.masks.get(schicht.mask) : null;
      gl.activeTexture(gl.TEXTURE4); gl.bindTexture(gl.TEXTURE_2D, mask || c.weiss);
      gl.drawElements(gl.TRIANGLES, schicht.count, gl.UNSIGNED_SHORT, schicht.start * 2);
      state.draws += 1; state.tris += schicht.count / 3;
      if (state.glanzAn && state.glanzPass) {
        const a = augeInWelt(augen());
        const r = POC_GLANZ.draw(gl, state.glanzPass, {
          vp: mvp, world: WELT, origin: [(block.meta.bx - BASE_X) * 160, (block.meta.by - BASE_Y) * 160],
          tile, eye: a, sun: c.sunDirection, sunColor: c.sunFarbe, fog: szenennebel(c),
          textures: { albedo: tex.tex, normal: normal ? normal.tex : null },
          count: schicht.count, offset: schicht.start * 2,
          power: 8 + 22 * Math.min(1, (mat.rotation || 0) / 180 + 0.5),
        });
        state.draws += r;
      }
    }
  }
  gl.bindVertexArray(null);
  gl.disable(gl.BLEND);
  gl.disable(gl.POLYGON_OFFSET_FILL);
  gl.enable(gl.DEPTH_TEST);
}

function zeichneAlles() {
  const gl = state.gl;
  const dpr = Math.min(2, window.devicePixelRatio || 1);
  const w = buehne.clientWidth, h = buehne.clientHeight;
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
  }
  state.draws = 0; state.tris = 0;
  gl.viewport(0, 0, canvas.width, canvas.height);
  if (state.mode === 'vergleich') {
    gl.disable(gl.SCISSOR_TEST);
    gl.clearColor(0.02, 0.024, 0.016, 1);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    const objektVergleich = state.objekte?.modes.length === 2;
    const arten = objektVergleich ? ['objekt-alt', 'client'] : ['client', 'alt', 'bake'];
    const panel = Math.min(Math.floor(canvas.width / arten.length), canvas.height);
    const start = Math.floor((canvas.width - panel * arten.length) / 2), y = Math.floor((canvas.height - panel) / 2);
    arten.forEach((art, i) => {
      gl.viewport(start + i * panel, y, panel, panel);
      gl.enable(gl.SCISSOR_TEST);
      gl.scissor(start + i * panel, y, panel, panel);
      zeichne(art, null, { x: state.cam.x, y: state.cam.y, z: state.cam.z }, 1);
      gl.disable(gl.SCISSOR_TEST);
    });
    setzeMarken(arten, panel, start, canvas.height - y - panel);
  } else {
    const art = state.mode === 'live' ? 'client' : state.mode;
    zeichne(art, null, { x: state.cam.x, y: state.cam.y, z: state.cam.z }, canvas.width / canvas.height);
    setzeMarken([], 0, 0, 0);
  }
}

function setzeMarken(arten, panel, start, top) {
  const box = el('marken');
  if (!arten.length) { box.innerHTML = ''; return; }
  const namen = arten.length === 2 ? ['Objekte alt · 256/128', 'Objekte Client · native Texturen']
    : ['Live · Bree-Szene', 'Alt · einfache Mischung', 'Bake · 1024 px'];
  box.innerHTML = '';
  arten.forEach((art, i) => {
    const s = document.createElement('span');
    s.innerHTML = `<b>${namen[i]}</b>`;
    s.style.position = 'absolute';
    s.style.left = (start / (window.devicePixelRatio || 1) + i * panel / (window.devicePixelRatio || 1) + 10) + 'px';
    s.style.top = (top / (window.devicePixelRatio || 1) + 10) + 'px';
    box.appendChild(s);
  });
}

/* ------------------------------------------------------------------ bilanz */
function bildrate() {
  const dauer = state.frames.reduce((sum, fps) => sum + 1 / fps, 0);
  return dauer ? state.frames.length / dauer : 0;
}

function bilanzZeichnen() {
  const man = state.manifest;
  if (!man) return;
  const geometrie = Object.values(man.bericht.bloecke).reduce((s, r) => s + r.geometrieBytes, 0);
  const texturen = Object.values(man.texturen).reduce((s, t) => s + (t?.ktxBytes ?? 0), 0);
  const masken = Object.values(man.masken).reduce((s, m) => s + m.bytes, 0);
  const gesamt = geometrie + texturen + masken;
  const gpu = state.gpu / 1024 / 1024;
  const lade = state.laden.bytes / 1024 / 1024;
  bilanz.innerHTML = `
    <div class="kopfzeile">Messung im Browser</div>
    <span>Bildrate</span><b>${bildrate().toFixed(1)} fps</b>
    <span>Zeichenaufrufe</span><b>${state.draws}</b>
    <span>Dreiecke</span><b>${(state.tris / 1000).toFixed(1)} k</b>
    <span>GPU-Speicher (berechnet)</span><b>${gpu.toFixed(1)} MiB</b>
    <span>Paket geladen</span><b>${lade.toFixed(1)} MiB</b>
    <span>Anfragen</span><b>${state.laden.requests}</b>
    <span>Erstes Bild</span><b>${state.firstFrame ? (state.firstFrame / 1000).toFixed(2) + ' s' : '…'}</b>
    <span>Geländepaket (KTX)</span><b>${(gesamt / 1024 / 1024).toFixed(1)} MiB</b>
    <span>Texturformat</span><b>${state.s3tc ? 'KTX · DXT/RGB8' : 'KTX · RGB8 / WebP'}</b>`;
}

/* -------------------------------------------------------------- interaktion */
function bindeSteuerung() {
  const wasserSchalter = document.getElementById('wasser');
  if (wasserSchalter) wasserSchalter.addEventListener('change', () => {
    state.wasserAn = wasserSchalter.checked;
  });
  const glanzSchalter = document.getElementById('glanz');
  if (glanzSchalter) glanzSchalter.addEventListener('change', () => {
    state.glanzAn = glanzSchalter.checked;
  });
  for (const knopf of document.querySelectorAll('#bloecke button')) {
    knopf.addEventListener('click', () => {
      for (const k of document.querySelectorAll('#bloecke button')) k.classList.remove('an');
      knopf.classList.add('an');
      state.block = knopf.dataset.block;
      setzeZiel();
    });
  }
  for (const knopf of document.querySelectorAll('#abstaende button')) {
    knopf.addEventListener('click', () => {
      for (const k of document.querySelectorAll('#abstaende button')) k.classList.remove('an');
      knopf.classList.add('an');
      state.dist = knopf.dataset.dist === 'pflaster' ? 'pflaster' : parseFloat(knopf.dataset.dist);
      setzeZiel();
    });
  }
  for (const knopf of document.querySelectorAll('#ansichten button')) {
    knopf.addEventListener('click', () => {
      for (const k of document.querySelectorAll('#ansichten button')) k.classList.remove('an');
      knopf.classList.add('an');
      state.mode = knopf.dataset.mode;
      buehne.classList.toggle('vergleich', state.mode === 'vergleich');
      el('marken').style.display = state.mode === 'vergleich' ? 'block' : 'none';
      if (state.mode === 'vergleich') el('marken').style.display = '';
    });
  }
  el('licht').addEventListener('change', e => { state.light = e.target.checked; });
  el('schatten').addEventListener('change', e => {
    state.shadow = e.target.checked;
    if (state.shadow && !state.shadowDone) baueSchatten();
  });
  el('hilfe').addEventListener('change', e => el('hinweis').classList.toggle('aus', !e.target.checked));

  const werteKnopf = el('werte-knopf');
  if (werteKnopf) werteKnopf.addEventListener('click', () => {
    const an = !el('werte').classList.toggle('aus');
    werteKnopf.classList.toggle('an', an);
  });
  const regler = (id, feld, fmt) => {
    const s = el(id);
    if (!s) return;
    const out = s.parentElement.querySelector('i');
    const setzen = () => { state.client[feld] = parseFloat(s.value); if (out) out.textContent = fmt(s.value); };
    s.addEventListener('input', setzen);
    s.value = state.client[feld];
    setzen();
  };
  const zwei = v => Number(v).toFixed(2).replace('.', ',');
  const ganz = v => String(Math.round(Number(v)));
  regler('w-sonne', 'sunStaerke', zwei);
  regler('w-ambient', 'ambient', zwei);
  regler('w-hemi', 'hemisphaerisch', zwei);
  regler('w-nah', 'nebelNah', ganz);
  regler('w-range', 'nebelRange', ganz);
  regler('w-kante', 'kante', zwei);
  const schalter = [['w-overall', 'overall'], ['w-nebelaus', 'nebelAus'], ['w-post', 'postAktiv']];
  for (const [id, feld] of schalter) el(id).addEventListener('change', e => { state.client[feld] = e.target.checked; });
  state.reglerSetzen = () => {
    const paare = [['w-sonne', 'sunStaerke'], ['w-ambient', 'ambient'], ['w-hemi', 'hemisphaerisch'],
      ['w-nah', 'nebelNah'], ['w-range', 'nebelRange'], ['w-kante', 'kante']];
    for (const [id, feld] of paare) {
      const s = el(id);
      if (s) { s.value = state.client[feld]; s.dispatchEvent(new Event('input')); }
    }
    for (const [id, feld] of schalter) el(id).checked = state.client[feld];
  };

  let ziehen = null;
  canvas.addEventListener('pointerdown', e => { ziehen = { x: e.clientX, y: e.clientY }; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener('pointerup', () => { ziehen = null; });
  canvas.addEventListener('pointermove', e => {
    if (!ziehen) return;
    state.cam.yaw -= (e.clientX - ziehen.x) * 0.006;
    state.cam.pitch = Math.max(0.06, Math.min(1.5, state.cam.pitch + (e.clientY - ziehen.y) * 0.005));
    ziehen = { x: e.clientX, y: e.clientY };
  });
  canvas.addEventListener('wheel', e => {
    e.preventDefault();
    const d = typeof state.dist === 'number' ? state.cam.dist : state.cam.dist;
    state.cam.dist = Math.max(0.25, Math.min(14, d * Math.exp(e.deltaY * 0.0012)));
  }, { passive: false });
  window.addEventListener('keydown', e => {
    const s = e.shiftKey ? 0.4 : 0.12;
    if (e.key === 'ArrowLeft') state.cam.yaw += s;
    if (e.key === 'ArrowRight') state.cam.yaw -= s;
    if (e.key === 'ArrowUp') state.cam.pitch = Math.min(1.5, state.cam.pitch + s * 0.4);
    if (e.key === 'ArrowDown') state.cam.pitch = Math.max(0.06, state.cam.pitch - s * 0.4);
    if (e.key === '+' || e.key === '=') state.cam.dist = Math.max(0.25, state.cam.dist * 0.85);
    if (e.key === '-') state.cam.dist = Math.min(14, state.cam.dist * 1.18);
  });
  window.addEventListener('resize', () => {});
}

/* --------------------------------------------------------------------- loop */
function schleife(t) {
  requestAnimationFrame(schleife);
  if (state.lastT) {
    const dt = t - state.lastT;
    if (dt > 0 && dt < 500) {
      state.frames.push(1000 / dt);
      if (state.frames.length > 90) state.frames.shift();
    }
  }
  state.lastT = t;
  state.frame += 1;
  if (!state.ready) return;
  if (state.shadow && !state.shadowDone && (state.objekte || state.frame % 3 === 0)) baueSchatten();
  const messung = state.gpuMessung;
  const gl = state.gl;
  const query = messung && gl.createQuery();
  if (query) gl.beginQuery(messung.ext.TIME_ELAPSED_EXT, query);
  zeichneAlles();
  if (query) {
    gl.endQuery(messung.ext.TIME_ELAPSED_EXT);
    messung.queries.push(query);
    if (messung.queries.length === messung.n) state.gpuMessung = null;
  }
  if (!state.firstFrame) state.firstFrame = t;
  if (state.frame % 12 === 0) bilanzZeichnen();
}

/* --------------------------------------------------------------------- api */
window.__poc = {
  bereit: () => state.ready,
  zustand: () => ({
    fps: bildrate(),
    draws: state.draws, triangles: Math.round(state.tris),
    gpuBytes: state.gpu, gpuLiveBytes: state.gpuLive, ladeBytes: state.laden.bytes, requests: state.laden.requests,
    firstFrameMs: state.firstFrame, s3tc: state.s3tc, mode: state.mode, dist: state.dist,
    block: state.block, dpr: Math.min(2, window.devicePixelRatio || 1),
    canvas: [canvas.width, canvas.height],
  }),
  ansicht: (mode) => { state.mode = mode; document.querySelectorAll('#ansichten button').forEach(k => k.classList.toggle('an', k.dataset.mode === mode)); buehne.classList.toggle('vergleich', mode === 'vergleich'); },
  shader: (mode) => window.__poc.ansicht(mode === 'client' ? 'live' : mode),
  parameter: (o) => {
    if (o.sunDirection) state.shadowDone = false;
    Object.assign(state.client, o);
    if (state.reglerSetzen) state.reglerSetzen();
  },
  werte: () => ({
    nacht: nachtT ? { t: state.client.t, offset: state.client.offset,
      lichter: MQL_NACHT.lichter.map(l => ({ name: l.name, welt: l.welt.slice(),
        range: l.range, falloff: l.falloff, intensity: l.intensity })) } : null,
    sky: state.client.sky, weather: state.client.weather, dayFraction: state.client.t || state.client.dayFraction,
    sunDirection: state.client.sunDirection.slice(),
    sunStaerke: state.client.sunStaerke, sunFarbe: state.client.sunFarbe.slice(),
    ambient: state.client.ambient, ambientFarbe: state.client.ambientFarbe.slice(),
    hemisphaerisch: state.client.hemisphaerisch,
    nebelNah: state.client.nebelNah, nebelRange: state.client.nebelRange,
    nebelAktiv: { ...szenennebel(state.client) }, nebelAus: state.client.nebelAus,
    post: { ...state.client.post, aktiv: state.client.postAktiv },
    feinheit: { normalen: state.client.normalen, rotation: state.client.rotation,
      terrainShadow: state.client.terrainShadow },
    nebelFarbe: state.client.nebelFarbe.slice(), kante: state.client.kante,
    deckung: state.client.deckung, welt: { ...WELT },
    shader: { record: MQL_TERRAIN_CLIENT.record, vs: MQL_TERRAIN_CLIENT.vsBlock, ps: MQL_TERRAIN_CLIENT.psBlock },
  }),
  wasser: (an) => { state.wasserAn = !!an; },
  fehler: () => state.wasserFehler.splice(0),
  wasserQuelle: () => {
    const w = state.wasser;
    if (!w) return null;
    return { uBlock: w.uni.uBlock !== null, uSkips: w.uni.uSkips !== null,
      sampler: w.uni.Sampler_NormalTexture !== null,
      flachBlock: w.uniFlach?.uBlock !== null, flachVs: w.uniFlach?.vs !== null,
      wet: w.wet.map(b => ({ bx: b.bx, by: b.by })), debug: w.debug };
  },
  wasserDebug: (o) => { if (state.wasser) state.wasser.debug = { ...state.wasser.debug, ...o }; },
  glanz: (an) => { state.glanzAn = !!an; },
  wasserStand: () => state.wasser ? {
    an: state.wasserAn, glanz: !!state.glanzAn, level: state.wasser.level,
    y: state.wasser.y, bloecke: state.wasser.wet.length,
    wetPixels: state.wasser.wet.reduce((sum, b) => sum + b.wetPixels, 0),
    gpuBytes: state.wasser.gpuBytes, laden: state.wasserLaden,
  } : null,
  abstand: (d) => {
    state.dist = d === 'pflaster' ? 'pflaster' : Number(d);
    document.querySelectorAll('#abstaende button').forEach(k => k.classList.toggle('an', k.dataset.dist === String(d)));
    setzeZiel();
  },
  block: (key) => {
    state.block = key;
    document.querySelectorAll('#bloecke button').forEach(k => k.classList.toggle('an', k.dataset.block === key));
    setzeZiel();
  },
  ziel: () => ({ ...state.cam }),
  kamera: (o) => { Object.assign(state.cam, o); },
  pflaster: () => { state.dist = 'pflaster'; setzeZiel(); },
  messung: async (ms = 2500) => {
    const start = performance.now();
    await new Promise(r => setTimeout(r, ms));
    const dauer = performance.now() - start;
    return { fps: bildrate(), dauer };
  },
  gpuZeit: (modus, n = 40) => new Promise(resolve => {
    const gl = state.gl, ext = gl.getExtension('EXT_disjoint_timer_query_webgl2');
    if (!ext || state.gpuMessung) { resolve(null); return; }
    window.__poc.ansicht(modus);
    gl.getParameter(ext.GPU_DISJOINT_EXT);
    const queries = [];
    state.gpuMessung = { ext, queries, n };
    const deadline = performance.now() + 12000;
    const poll = () => {
      const disjoint = gl.getParameter(ext.GPU_DISJOINT_EXT);
      const ready = queries.length === n &&
        gl.getQueryParameter(queries[n - 1], gl.QUERY_RESULT_AVAILABLE);
      if (!ready && !disjoint && performance.now() < deadline) {
        setTimeout(poll, 16);
        return;
      }
      state.gpuMessung = null;
      const ns = ready && !disjoint
        ? queries.reduce((sum, query) => sum + gl.getQueryParameter(query, gl.QUERY_RESULT), 0)
        : null;
      queries.forEach(query => gl.deleteQuery(query));
      resolve(ns === null ? null : { frames: n, ns, msProFrame: ns / 1e6 / n });
    };
    setTimeout(poll, 16);
  }),
  fps: (ms = 3000) => new Promise(resolve => {
    let n = 0, last = performance.now(); const t0 = last; const deltas = [];
    function schritt(t) {
      n += 1; if (n > 1) deltas.push(t - last); last = t;
      if (t - t0 < ms) requestAnimationFrame(schritt);
      else {
        const sortiert = deltas.slice().sort((a, b) => a - b);
        resolve({ frames: n, ms: t - t0, fps: n * 1000 / (t - t0),
          p95: sortiert.length ? sortiert[Math.floor(sortiert.length * 0.95)] : 0,
          mittel: deltas.length ? deltas.reduce((a, b) => a + b, 0) / deltas.length : 0 });
      }
    }
    requestAnimationFrame(schritt);
  }),
  laden: () => ({ ...state.laden, firstFrameMs: state.firstFrame }),
  objekte: () => state.objekte && ({ ...state.objektLaden, treeAudit: state.objekte.treeAudit,
    objects: state.objekte.objects.map(({ iid, name, group, pos, bounds, q }) => ({ iid, name, group, pos, bounds, q })) }),
  objektSchatten: (enabled) => { state.objektWerfer = enabled; state.shadowDone = false; },
  objektBaeume: (enabled) => { state.objektBaeume = enabled; state.shadowDone = false; },
  debug: (o) => { Object.assign(state, o); },
  pruefeClient: () => {
    const gl = state.gl, c = state.client;
    const namen = ['VSConstants', 'PSConstants'];
    return {
      prog: !!c.prog,
      bloecke: namen.map(n => gl.getUniformBlockIndex(c.prog, n)),
      uniforms: Object.fromEntries(Object.entries(c.uni).map(([k, v]) => [k, v !== null])),
      psWerte: Array.from(c.psF.slice(0, 8)),
      vsWerte: Array.from(c.vsF.slice(0, 8)),
      mw: Array.from(c.vsF.slice(16, 28)),
      ivec: Array.from(c.vsI.slice(128, 136)),
    };
  },
  ressourcen: () => performance.getEntriesByType('resource')
    .filter(e => e.name.includes('/paket/'))
    .map(e => ({ name: e.name.split('/paket/')[1], transfer: e.transferSize, encoded: e.encodedBodySize, decoded: e.decodedBodySize, ms: Math.round(e.duration) })),
};

/* -------------------------------------------------------------------- start */
try {
  richteEin();
  bindeSteuerung();
  requestAnimationFrame(schleife);
  ladeSzene().then(() => { if (nachtT) wendeNachtAn(); else if (tagAnsicht) tagKamera(); else setzeZiel(); state.start = performance.now(); }).catch(fehler => {
    console.error(fehler);
    laden.textContent = 'Laden fehlgeschlagen: ' + fehler.message;
  });
} catch (fehler) {
  console.error(fehler);
  laden.textContent = 'Start fehlgeschlagen: ' + fehler.message;
}
})();
