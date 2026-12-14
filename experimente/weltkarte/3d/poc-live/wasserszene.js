/* Binding of the client's water program, record 2B0007FD, VS block 00 / PS block 01.
 *
 * The vertex and fragment instruction bodies come from the extracted GLSL
 * (`shader/glsl/2B0007FD-*`); only the port changes are made here: attribute and
 * varying syntax, texture2D -> texture, the sampler names from the record's own
 * table, and a per-block wet-coverage discard (the client's water mesh already
 * ends where water ends).
 *
 * Constant slots are the record's own constant table (offset / 16), see
 * ~/.cache/llb-weltkarte-poc-live/wasser/inventar/index.json.
 */
const POC_WATER = (() => {
  const SLOTS = ['Sampler_NormalTexture', 'Sampler_FlowTexture', 'Sampler_NoiseTexture',
    'Sampler_FrameBufferTexture', 'Sampler_ReflectionTexture'];
  function port(source, vertex) {
    const varies = ['v0', 'v1', 'v2', 'v3', 'v4'];
    const head = `#version 300 es
precision highp float;
precision highp int;
${varies.map(v => `${vertex ? 'out' : 'in'} vec4 w${v};`).join('\n')}
${vertex ? '' : 'out vec4 waterColor;\nuniform sampler2D uWetMask;\nuniform vec3 uWaterTint;'}`;
    let text = source.replace('#version 110', head)
      .replaceAll('gl_FragColor', 'waterColor').replaceAll('texture2D', 'texture');
    for (const v of varies) text = text.replaceAll(`gl_TexCoord[${v.slice(1)}]`, `w${v}`);
    text = text.replace(/\bps_s([0-4])\b/g, (_, i) => SLOTS[Number(i)]);
    if (vertex) {
      // The client supplies the water mesh. Here one quad per block stands in
      // for it: uBlock.xy = block origin, uBlock.w = water height, both in the
      // PoC display frame (0.8 units per block). The reviewed wet mask cuts it
      // to the water body; aCorner/aUv come from a six-vertex buffer.
      return text.replace('attribute vec4 vs_v0;', 'in vec3 aCorner; vec4 vs_v0;')
        .replace('attribute vec4 vs_v1;', 'in vec2 aUv; vec4 vs_v1; uniform vec4 uBlock;')
        .replace('void main()\n{', `void main()
{
  vs_v0 = vec4(vec3(uBlock.x, 0.0, uBlock.y)
    + vec3(aCorner.x, 0.0, aCorner.z) * 0.8
    + vec3(0.0, uBlock.w, 0.0), 1.0);
  vs_v1 = vec4(aUv, 0.0, 0.0);`);
    }
    // POC additions, marked as such: the client's water mesh is already cut to
    // the water body, so the reviewed coverage mask stands in for the mesh.
    return text.replace('void main()\n{', `void main()
{
  if (uSkips < 0.5 && texture(uWetMask, vec2(wv4.z, 1.0 - wv4.w)).r < 0.5) discard;`)
      .replace('uniform sampler2D uWetMask;', 'uniform sampler2D uWetMask;\nuniform float uSkips;')
      // Blue palette: the client program would composite the refracted riverbed
      // unchanged. The PoC mixes the "WaterColor" register into the bed sample so
      // the surface reads as water; the client's own blend is not decoded.
      .replace('ps_r2 = texture(Sampler_FrameBufferTexture, ps_r1.yz);',
        'ps_r2 = vec4(mix(texture(Sampler_FrameBufferTexture, ps_r1.yz).rgb, uWaterTint, 0.90), 1.0);');
  }

  function surface(gl, width, height, format, pixels, repeat = false, nearest = false) {
    const tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    gl.texImage2D(gl.TEXTURE_2D, 0, format === gl.RED ? gl.R8 : gl.RGBA8,
      width, height, 0, format, gl.UNSIGNED_BYTE, pixels);
    const filter = nearest ? gl.NEAREST : gl.LINEAR;
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, filter);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, filter);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, repeat ? gl.REPEAT : gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, repeat ? gl.REPEAT : gl.CLAMP_TO_EDGE);
    return tex;
  }

  function raster(edge, f) {
    const data = new Uint8Array(edge * edge * 4);
    for (let j = 0; j < edge; j++) for (let i = 0; i < edge; i++) {
      data.set(f(i / edge, j / edge), (j * edge + i) * 4);
    }
    return data;
  }

  // Loads the scene and prepares every GPU input. `scene` is the manifest's
  // "wasser" block, `frames` maps block keys to their bx/by.
  async function load(gl, get, compile, scene, frames, base, world) {
    const shader = await get(scene.shader, 'json');
    if (shader.samplers.join() !== SLOTS.join()) throw new Error('unexpected water samplers');
    const link = (vs, fs) => compile(port(vs, true), fs);
    const prog = compile(port(shader.vs, true), port(shader.ps, false));
    // Diagnostic alternative: same vertex program, flat colour, used by
    // __poc.wasserDebug({ flat: true }) to separate geometry from the PS.
    const flach = compile(port(shader.vs, true), `#version 300 es
precision highp float; in vec4 wv0; in vec4 wv1; in vec4 wv2; in vec4 wv3; in vec4 wv4;
out vec4 waterColor;
void main() { waterColor = vec4(0.05, 0.35, 0.85, 1.0); }`);
    const names = ['uBlock', 'uWaterTint', 'uWetMask', 'uSkips'];
    for (let i = 0; i < 18; i++) names.push(`vs_uniforms_vec4[${i}]`);
    for (let i = 0; i < 14; i++) names.push(`ps_uniforms_vec4[${i}]`);
    const uni = Object.fromEntries(names.map(n => [n, gl.getUniformLocation(prog, n)]));
    const uniFlach = { vs: gl.getUniformLocation(flach, 'vs_uniforms_vec4[0]'),
      uBlock: gl.getUniformLocation(flach, 'uBlock') };

    const wet = [];
    for (const [key, value] of Object.entries(scene.blocks)) {
      const runs = await get(value.mask, 'json');
      const pixels = new Uint8Array(scene.resolution ** 2);
      let total = 0;
      for (const [start, count] of runs) { pixels.fill(255, start, start + count); total += count; }
      if (total !== value.wetPixels) throw new Error(`${key}: coverage mismatch`);
      const { bx, by } = frames[key];
      wet.push({ bx, by, tex: surface(gl, scene.resolution, scene.resolution, gl.RED,
        pixels, false, true), wetPixels: total });
      gl.bindTexture(gl.TEXTURE_2D, null);
    }

    // PoC inputs. Periodic slope fields stand in for the client's water normal
    // maps, the flow map for its flow texture, and the noise for its noise map.
    // Their content is not from the client; only the sampling math is.
    const tau = Math.PI * 2;
    // Two crossing swells plus a fine chop, as slopes in R/G with a high B.
    const normal = raster(256, (u, v) => [
      128 + 74 * Math.sin(tau * (4 * u + 2 * v)) + 26 * Math.sin(tau * (3 * v - u))
        + 10 * Math.sin(tau * (11 * u - 7 * v)),
      246,
      128 + 62 * Math.sin(tau * (3 * v - u)) + 26 * Math.sin(tau * (7 * u - 5 * v))
        + 10 * Math.cos(tau * (13 * v + 5 * u)),
      255]);
    const flow = raster(64, (u, v) => [188 + 26 * Math.sin(tau * v), 183 + 24 * Math.cos(tau * u), 0, 255]);
    const noise = raster(64, (u, v) => [128 + 62 * Math.sin(tau * u) * Math.cos(tau * v) +
      34 * Math.cos(tau * (3 * u - 2 * v)), 0, 0, 255]);
    // Screen-space reflection proxy: the client samples Sampler_ReflectionTexture,
    // whose producer is not in the DAT. A clouded sky gradient is the honest stand-in.
    const reflection = raster(256, (u, v) => {
      const cloud = Math.max(0, Math.sin(tau * (2 * u + 0.3 * v)) *
        Math.sin(tau * (5 * v - 0.2 * u))) * (0.6 + 0.4 * v);
      return [16 + 44 * cloud + 34 * v, 52 + 66 * cloud + 62 * v, 104 + 74 * cloud + 66 * v, 255];
    });
    // Six vertices of one block quad (x east, z north in the display frame)
    // plus their aUV: the client supplies a water mesh, this stands in for it.
    const corners = new Float32Array([
      0, 0, 0, 0, 0,    1, 0, 0, 1, 0,    0, 0, -1, 0, 1,
      0, 0, -1, 0, 1,   1, 0, 0, 1, 0,    1, 0, -1, 1, 1]);
    const vao = gl.createVertexArray();
    gl.bindVertexArray(vao);
    const vbo = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
    gl.bufferData(gl.ARRAY_BUFFER, corners, gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 20, 0);
    gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 2, gl.FLOAT, false, 20, 12);
    gl.bindVertexArray(null);
    const repeat = (pixels, edge) => surface(gl, edge, edge, gl.RGBA, pixels, true);
    const empty = surface(gl, 1, 1, gl.RGBA, new Uint8Array([0, 0, 0, 255]));
    const water = {
      prog, uni, flach, uniFlach, wet, vao, level: scene.height,
      y: (scene.height - world.y0) / world.sy,
      inputs: [repeat(normal, 256), repeat(flow, 64), repeat(noise, 64), empty,
        repeat(reflection, 256)],
      vs: new Float32Array(18 * 4), ps: new Float32Array(14 * 4),
      fbo: null, tex: null, depth: null, width: 0, height: 0, copyBytes: 4,
      gpuBytes: normal.length + flow.length + noise.length + reflection.length + 4
        + wet.reduce((sum, w) => sum + scene.resolution ** 2, 0),
    };
    return water;
  }

  // Places the water plane of one block. `mvp` is the perspective * lookAt of
  // the scene; the client's ModelToClip and ModelToWorld rows are filled from it.
  function place(gl, water, block, mvp, base, world, eye, fog) {
    const bx = (block.bx - base[0]) * 0.8, bz = -((block.by - base[1]) * 0.8);
    const vs = water.vs;
    // Same row-major upload the ground port uses for the client's dot(v0, cN).
    for (let r = 0; r < 4; r++) {
      vs[r * 4] = mvp[r]; vs[r * 4 + 1] = mvp[4 + r];
      vs[r * 4 + 2] = mvp[8 + r]; vs[r * 4 + 3] = mvp[12 + r];
    }
    // ModelToWorld rows in game units, exactly as the ground port feeds them.
    vs.set([world.sx, 0, 0, 0, 0, world.sy, 0, world.y0, 0, 0, world.sz, 0], 16);
    vs.set([(block.bx - base[0]) * 160, (block.by - base[1]) * 160, 0, 0], 28); // c7
    vs.set([gl.__waterTime || 0, 0, 0, 0], 32);      // c8 time
    vs.set([eye[0], eye[1], eye[2], 0], 36);         // c9 eye origin
    vs[40] = fog.near; vs[44] = fog.range;           // c10 / c11
    vs.set([0.31, 0.19, 0.23, 0.13, -0.11, 0.097], 48); // c12..c17 wave speeds
    gl.uniform4fv(water.uni['vs_uniforms_vec4[0]'], vs);
    gl.uniform4f(water.uni.uBlock, bx, bz, 0, water.y + (water.debug?.lift || 0));
    return { bx, bz };
  }

  // Draws all water blocks. Requires the ground frame to be in water.tex.
  function draw(gl, water, mvp, base, world, eye, fog, sky, time, scene) {
    gl.__waterTime = time;
    gl.useProgram(water.prog);
    const ps = water.ps;
    ps.set([fog.color[0], fog.color[1], fog.color[2], 0], 0);   // c0 distance fog
    const l = sky.sunDirection, d = Math.hypot(...l);
    ps.set([-l[0] / d, -l[1] / d, -l[2] / d, 0], 4);                   // c1 light dir
    ps.set([sky.sunStaerke, sky.sunStaerke, sky.sunStaerke, 0], 8);     // c2 fake diffuse
    ps.set([...sky.sunFarbe, 1], 12);                                  // c3 fake specular
    ps[16] = 11.0;                                                      // c4 normal scale
    ps.set([0.35, 0.48, 0.62, 1], 20);                                 // c5 specular colour
    ps[24] = 60;                                                       // c6 specular power
    ps[28] = 0.016;                                                    // c7 refraction bump
    ps[32] = 2.4;                                                      // c8 fresnel exponent
    ps[36] = 0.55;                                                     // c9 fresnel bias
    ps[40] = 1.02;                                                     // c10 overbright
    ps.set([0.055, 0.24, 0.47], 44);                                  // c11 water colour
    ps[48] = 0.28;                                                     // c12 water fog amount
    ps.set([0.04, 0.15, 0.30], 52);                                   // c13 water fog colour
    gl.uniform4fv(water.uni['ps_uniforms_vec4[0]'], ps);
    gl.uniform3fv(water.uni.uWaterTint, [0.035, 0.19, 0.40]);
    water.inputs[3] = scene;
    water.inputs.forEach((tex, i) => {
      gl.activeTexture(gl.TEXTURE0 + i);
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.uniform1i(water.uni[SLOTS[i]], i);
    });
    gl.activeTexture(gl.TEXTURE6);
    gl.uniform1i(water.uni.uWetMask, 6);
    if (water.debug?.flat) gl.useProgram(water.flach);
        // Diagnostics only: skip the reviewed coverage mask and/or the depth test.
    gl.uniform1f(water.uni.uSkips, water.debug?.skipMask ? 1 : 0);
    gl.disable(gl.BLEND);
    if (water.debug?.noDepth) gl.disable(gl.DEPTH_TEST);
    else gl.enable(gl.DEPTH_TEST);
    gl.depthMask(true);
    gl.bindVertexArray(water.vao);
    let draws = 0;
    for (const block of water.wet) {
      if (water.debug?.flat) {
        gl.uniform4f(water.uniFlach.uBlock, (block.bx - base[0]) * 0.8,
          -((block.by - base[1]) * 0.8), 0, water.y);
        const vs = water.vs;
        for (let r = 0; r < 4; r++) {
          vs[r * 4] = mvp[r]; vs[r * 4 + 1] = mvp[4 + r];
          vs[r * 4 + 2] = mvp[8 + r]; vs[r * 4 + 3] = mvp[12 + r];
        }
        gl.uniform4fv(water.uniFlach.vs, vs);
        gl.drawArrays(gl.TRIANGLES, 0, 6);
        draws += 1;
        continue;
      }
      place(gl, water, block, mvp, base, world, eye, fog);
      gl.activeTexture(gl.TEXTURE6);
      gl.bindTexture(gl.TEXTURE_2D, block.tex);
      gl.drawArrays(gl.TRIANGLES, 0, 6);
      draws += 1;
    }
    gl.bindVertexArray(null);
    return { draws, triangles: draws * 2 };
  }

  return { load, draw, SLOTS };
})();
