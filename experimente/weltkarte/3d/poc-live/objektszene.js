/* The object fragments come from the DAT; only the GLSL interface changes.
 * The scene adapter supplies their daytime inputs and one shared depth pass. */
const BREE_OBJECTS = (() => {
  const header = '#version 300 es\nprecision highp float;\n';
  const vertex = header + `
layout(location=0) in vec3 aPos;
layout(location=1) in vec2 aUV;
layout(location=2) in vec4 aTint;
layout(location=3) in vec3 aNormal;
uniform mat4 uVP;
uniform vec3 uOrigin, uScale;
uniform vec4 uRotation;
uniform float uVertical;
out vec3 vNormal, vTint;
out vec2 vUV;
vec3 rotate(vec3 pos) {
  vec3 axis = uRotation.xyz;
  return pos + 2.0 * cross(axis, cross(axis, pos) + uRotation.w * pos);
}
vec3 displayAxis(vec3 v) { return vec3(v.x, v.y, -v.z); }
vec3 vertexAxis(vec3 v) { return displayAxis(rotate(v.xzy)); }
void main() {
  vec3 pos = uOrigin + displayAxis(rotate(aPos * uScale)) * vec3(1., uVertical, 1.);
  gl_Position = uVP * vec4(pos, 1.);
  vUV = aUV;
  vNormal = normalize(vertexAxis(aNormal));
  vTint = aTint.rgb;
}`;
  const legacy = header + `
in vec3 vNormal, vTint;
in vec2 vUV;
uniform sampler2D ps_s0;
uniform vec3 uLightDir;
uniform bool uCutout;
out vec4 pixel;
void main() {
  vec4 a = texture(ps_s0, vUV);
  if (uCutout && a.a < 0.5) discard;
  float d = dot(normalize(vNormal), uLightDir);
  if (uCutout) d = abs(d);
  vec3 linear = mix(a.rgb / 12.92, pow((a.rgb + 0.055) / 1.055, vec3(2.4)),
                    step(vec3(0.04045), a.rgb));
  vec3 lit = linear * vTint * (0.55 + 0.6 * max(d, 0.)) + vec3(0.015, 0.015, 0.02);
  vec3 srgb = mix(12.92 * lit, 1.055 * pow(lit, vec3(1.0 / 2.4)) - 0.055,
                  step(vec3(0.0031308), lit));
  pixel = vec4(srgb, 1.);
}`;
  const depth = header + `
in vec2 vUV;
uniform sampler2D ps_s0;
uniform bool uCutout;
uniform float uThreshold;
void main() {
  if (uCutout && texture(ps_s0, vUV).a <= uThreshold) discard;
}`;

  function port(source) {
    const body = source.replace(/^#version 110\n/, '')
      .replaceAll('gl_SecondaryColor', 'secondary').replaceAll('gl_Color', 'primary')
      .replace(/gl_TexCoord\[(\d)\]/g, 'tc$1')
      .replaceAll('gl_FragColor', 'pixel').replaceAll('texture2D(', 'texture(');
    return header + 'in vec4 primary, secondary, tc0, tc1, tc2;\nout vec4 pixel;\n' + body;
  }

  function portVertex(id, source) {
    const attributes = ['position', 'normal', 'uv', 'tangent', 'binormal'];
    const locations = { position: 0, normal: 3, uv: 1, tangent: 4, binormal: 5, tint: 2 };
    if (['2B000771', '2B000700'].includes(id)) attributes.splice(2, 0, 'tint');
    const body = source.replace(/^#version 110\n/, '')
      .replace(/attribute vec4 vs_v(\d);/g, (_, i) =>
        `layout(location=${locations[attributes[i]]}) in vec4 vs_v${i};`)
      .replaceAll('gl_FrontSecondaryColor', 'secondary').replaceAll('gl_FrontColor', 'primary')
      .replace(/gl_TexCoord\[(\d)\]/g, 'tc$1');
    return header + 'out vec4 primary, secondary, tc0, tc1, tc2;\n' + body;
  }

  function makeProgram(gl, compile, fragment, vertexCode = vertex) {
    const program = compile(vertexCode, fragment);
    const names = ['uVP', 'uOrigin', 'uScale', 'uLightDir', 'uRotation', 'uVertical', 'uCutout', 'uThreshold',
      'ps_uniforms_vec4[0]', 'vs_uniforms_vec4[0]', 'vs_uniforms_ivec4[0]'];
    const uni = Object.fromEntries(names.map(name => [name, gl.getUniformLocation(program, name)]));
    gl.useProgram(program);
    for (let i = 0; i < 3; i++) gl.uniform1i(gl.getUniformLocation(program, `ps_s${i}`), i);
    return { program, uni };
  }

  function geometry(gl, data, object) {
    const h = new DataView(data);
    if (new TextDecoder().decode(new Uint8Array(data, 0, 8)) !== 'LLB3DOBJ' ||
        h.getUint32(8, true) !== 2) throw new Error(`Unknown object geometry format: ${object.mesh}`);
    const vertices = h.getUint32(16, true), indices = h.getUint32(20, true);
    const indexStart = 28 + vertices * 24;
    const attributes = (indexStart + indices * 2 + 3) & ~3;
    const buffer = gl.createBuffer();
    const indexBuffer = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, indexBuffer);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint8Array(data, indexStart, indices * 2), gl.STATIC_DRAW);
    return object.slots.map(slot => {
      const { vertexStart: v } = slot;
      const vao = gl.createVertexArray();
      gl.bindVertexArray(vao);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, indexBuffer);
      for (const [location, count, type, stride, offset] of [
        [0, 3, gl.FLOAT, 12, 28 + 12 * v],
        [1, 2, gl.FLOAT, 8, 28 + 12 * vertices + 8 * v],
        [2, 4, gl.UNSIGNED_BYTE, 4, 28 + 20 * vertices + 4 * v],
        [3, 3, gl.FLOAT, 36, attributes + 36 * v],
        [4, 3, gl.FLOAT, 36, attributes + 36 * v + 12],
        [5, 3, gl.FLOAT, 36, attributes + 36 * v + 24],
      ]) {
        gl.enableVertexAttribArray(location);
        gl.vertexAttribPointer(location, count, type, type === gl.UNSIGNED_BYTE, stride, offset);
      }
      return { vao, count: slot.indexCount, offset: slot.indexStart * 2 };
    });
  }

  async function load(gl, api, variant, extraTrees) {
    const base = 'paket/objekte/';
    const data = await api.get(base + 'szene.json', 'json');
    data.objects = data.objects.filter(object => extraTrees || !object.addedTree);
    performance.setResourceTimingBufferSize(600);
    const modes = variant === 'vergleich' ? ['alt', 'client'] : [variant];
    if (modes.some(m => m !== 'alt') && !gl.getExtension('WEBGL_compressed_texture_s3tc')) {
      throw new Error('Die nativen Objekttexturen brauchen hier WebGL-S3TC.');
    }
    const fetches = new Map(), textures = new Map();
    const get = file => {
      if (!fetches.has(file)) fetches.set(file, api.get(base + file));
      return fetches.get(file);
    };
    const texture = (file, legacyTexture = false) => {
      if (!textures.has(file)) textures.set(file, (async () => {
        const bytes = await get(file);
        if (!legacyTexture) return api.ktx(bytes, true).tex;
        const image = await createImageBitmap(new Blob([bytes], { type: 'image/webp' }),
          { colorSpaceConversion: 'none', premultiplyAlpha: 'none' });
        const tex = api.webp(image).tex;
        image.close();
        return tex;
      })());
      return textures.get(file);
    };
    const used = new Set(data.objects.flatMap(object => object.slots.map(slot => slot.instanceMaterial)));
    const materials = {};
    for (const [id, info] of Object.entries(data.materials)) {
      if (!used.has(id)) continue;
      const ids = Object.values(info.bindings);
      materials[id] = {
        ...info,
        alt: modes.includes('alt') ? [texture(info.legacy, true)] : [],
        client: (modes.includes('client') ? ids : modes.includes('native-alt') ? ids.slice(0, 1) : [])
          .map(i => texture(i + '.ktx')),
      };
    }
    const geometryCache = new Map();
    for (const object of data.objects) {
      if (!geometryCache.has(object.file)) {
        geometryCache.set(object.file, get(object.file).then(bytes => geometry(gl, bytes, object)));
      }
      object.geometry = geometryCache.get(object.file);
      object.pos[1] = (object.pos[1] - api.world.y0) / api.world.sy;
      // The mesh package has positions divided by 200 on all three axes.
      object.vertical = 200 / api.world.sy;
    }
    for (const material of Object.values(materials)) {
      material.alt = await Promise.all(material.alt);
      material.client = await Promise.all(material.client);
    }
    for (const object of data.objects) object.geometry = await object.geometry;
    gl.bindVertexArray(null);
    const programs = { alt: makeProgram(gl, api.compile, legacy), depth: makeProgram(gl, api.compile, depth) };
    if (modes.includes('client')) {
      for (const [id, source] of Object.entries(data.sources)) {
        if (!Object.values(materials).some(material => material.shader === id)) continue;
        programs[id] = makeProgram(gl, api.compile, port(source.ps), portVertex(id, source.vs));
      }
    }
    return { ...data, materials, programs, modes };
  }

  function psConstants(id, fog, ambient, hemi, threshold) {
    const a = [...ambient, 1], h = [hemi, hemi, hemi, 0], f = [...fog, 0];
    const identity = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
    if (id === '2B000771') return [...identity, ...f, ...a, ...h];
    if (id === '2B0009B7') return [...identity, ...f, ...a, threshold, 0, 0, 0, ...h];
    if (id === '2B00073A') return [...f, ...a, threshold, 0, 0, 0];
    return [...f, ...a, ...h];
  }

  function rotateAxis(index, [x, y, z, w]) {
    const q = [x, y, z], axis = [0, 0, 0];
    axis[index] = 1;
    const cross = (a, b) => [a[1] * b[2] - a[2] * b[1],
      a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
    const first = cross(q, axis), second = cross(q, first.map((v, i) => v + w * axis[i]));
    return [axis[0] + 2 * second[0], axis[1] + 2 * second[1], -(axis[2] + 2 * second[2])];
  }

  function modelInputs(object, vp, world) {
    const rotation = [0, 1, 2].map(i => rotateAxis(i, object.q));
    const model = rotation.map((axis, i) => [axis[0] * object.scale[i],
      axis[1] * object.scale[i] * object.vertical, axis[2] * object.scale[i], 0]);
    model.push([...object.pos, 1]);
    const clip = [0, 1, 2, 3].flatMap(row => model.map(col =>
      col.reduce((sum, scalar, j) => sum + scalar * vp[j * 4 + row], 0)));
    const worldScale = [world.sx, world.sy, world.sx];
    const modelWorld = worldScale.flatMap((scale, i) => model.map(col => col[i] * scale));
    // Positions in the shared mesh are east/up/north; its three original
    // normal-basis vectors remain east/north/up, as the client stored them.
    const normalRows = [0, 1, 2].map(i => [rotation[0][i], rotation[2][i], rotation[1][i], 0]);
    return { clip, modelWorld, worldScale, normalRows };
  }

  function vsConstants(shader, inputs, uniform) {
    const { clip, modelWorld, worldScale, normalRows } = inputs;
    const hemi = uniform.hemi;
    const textureMatrix = [1, 0, 0, 0, 0, 1, 0, 0];
    const values = {
      c_ModelToClipMatrix: clip,
      c_ModelToWorldMatrix: modelWorld,
      c_ModelToWorldRotationMatrix: normalRows.flat(),
      c_TextureMatrix0: textureMatrix,
      c_TextureMatrix1: textureMatrix,
      c_WorldSpaceEyeOrigin: [...uniform.eye.map((v, i) => v * worldScale[i]), 1],
      c_DistanceFogNear: [uniform.fog.near, 0, 0, 0],
      c_DistanceFogRange: [uniform.fog.range, 0, 0, 0],
      c_WorldSpaceClippingPlane0: [0, 0, 0, 1],
      c_MaterialDiffuseColor: [1, 1, 1, 1],
      c_MaterialDiffuseTimesAmbientLight: [...uniform.ambient, 1],
      c_MaterialDiffuseTimesHemisphericAmbientLight: [hemi, hemi, hemi, 0],
      c_DirLightX_DiffuseColorTimesMatColor: [...uniform.sun, 0],
      c_DirLightX_WorldSpaceDirection: [...uniform.direction.map(v => -v), 0],
      c_ModelSpaceUpVector: normalRows[1],
    };
    const result = new Float32Array(shader.vertexRegisters * 4);
    for (const [name, offset] of shader.vertexConstants) {
      if (values[name]) result.set(values[name], offset / 4);
    }
    return result;
  }

  function draw(gl, scene, settings) {
    const { mode, vp, eye, fog, world, sky, light, shadow } = settings;
    const programMode = shadow ? 'depth' : mode === 'client' ? 'client' : 'alt';
    const sun = sky.sunFarbe.map(v => v * (light ? sky.sunStaerke : 0));
    const ambient = sky.ambientFarbe.map(v => v * sky.ambient);
    const norm = Math.hypot(...sky.sunDirection);
    const direction = sky.sunDirection.map(v => v / norm);
    let draws = 0, triangles = 0;
    gl.disable(gl.CULL_FACE);
    gl.enable(gl.DEPTH_TEST);
    gl.depthMask(true);
    for (const object of scene.objects) {
      if (object.addedTree && settings.extraTrees === false) continue;
      const inputs = programMode === 'client' && modelInputs(object, vp, world);
      for (const [i, slot] of object.slots.entries()) {
        const material = scene.materials[slot.instanceMaterial];
        const { program, uni: u } = scene.programs[programMode === 'client' ? material.shader : programMode];
        gl.useProgram(program);
        const threshold = mode === 'client' ? material.threshold : 0.5;
        if (inputs) {
          gl.uniform4fv(u['ps_uniforms_vec4[0]'],
            psConstants(material.shader, fog.color, ambient, sky.hemisphaerisch, threshold));
          gl.uniform4fv(u['vs_uniforms_vec4[0]'], vsConstants(scene.sources[material.shader], inputs,
            { eye, fog, sun, ambient, direction, hemi: sky.hemisphaerisch }));
          gl.uniform4iv(u['vs_uniforms_ivec4[0]'], [0, 0, 1, 0, 1, 0, 0, 0]);
        } else {
          gl.uniform1i(u.uCutout, material.cutout);
          gl.uniform1f(u.uThreshold, threshold);
          gl.uniformMatrix4fv(u.uVP, false, vp);
          gl.uniform3fv(u.uOrigin, object.pos);
          gl.uniform3fv(u.uScale, object.scale);
          gl.uniform1f(u.uVertical, object.vertical);
          gl.uniform4fv(u.uRotation, object.q);
          gl.uniform3fv(u.uLightDir, direction);
        }
        const images = mode === 'alt' ? material.alt : material.client;
        const count = shadow || programMode !== 'client' ? 1 : images.length;
        for (let j = 0; j < count; j++) {
          gl.activeTexture(gl.TEXTURE0 + j);
          gl.bindTexture(gl.TEXTURE_2D, images[j]);
        }
        const geo = object.geometry[i];
        gl.bindVertexArray(geo.vao);
        gl.drawElements(gl.TRIANGLES, geo.count, gl.UNSIGNED_SHORT, geo.offset);
        draws++;
        triangles += geo.count / 3;
      }
    }
    gl.bindVertexArray(null);
    return { draws, triangles };
  }

  return { load, draw };
})();
