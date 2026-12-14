/* Gloss (specular) pass for the live ground.
 *
 * Source: record 2B0009C7, pixel block 29 (offset 0x13635A), the variant the
 * technique table calls Render_TerrainFakeSpecularEnvMapTexture. Its constant
 * table names c_MaterialSpecularPower, c_Light0_SpecularColorTimesMatColor and
 * c_Light0_DiffuseColorTimesMatColorAndSquaredRange; it samples the gloss from
 * the colour-and-gloss texture's alpha and reads a cube map through the
 * sampler the record names Sampler_LightProjector. Its matching VS is block 28
 * (the only six-varying vertex program of the record): T4 = world position,
 * T5 = world normal.
 *
 * Taken over verbatim from the block's tail:
 *   half vector   normalize(normalize(c_Eye - worldPos) + N)
 *   specular      pow(saturate(dot(N, H)), c_MaterialSpecularPower) * gloss * vColor.y
 *   specular term c_Light0_SpecularColorTimesMatColor * specular
 *   environment   cube * c_Light0_DiffuseColorTimesMatColor * saturate(dot(N, V)) * vColor.y * albedo
 *   output        (specular + 2 * environment) * (1 - fog)
 * Not taken over: PS 29's second, triplanar sampling of normals and its
 * texture projection weights (the base terrain pass already resolves those);
 * the pass order and which material receives the pass are not decoded.
 */
const POC_GLANZ = (() => {
  const VS = `#version 300 es
precision highp float;
in vec3 aPos; in vec3 aNormal; in vec2 aGrid;
uniform mat4 uVP;
uniform vec4 uWorld;      // sx, sy, sz, unused
uniform vec4 uOrigin;     // block origin in game units (x, y, 0, 0)
uniform vec2 uTile;       // game units per texture repeat
out vec3 vWorld; out vec3 vNormal; out vec2 vUv;
void main() {
  vec3 local = aPos;
  vec3 world = vec3(local.x * uWorld.x, local.y * uWorld.y, local.z * uWorld.z);
  vWorld = world;
  vNormal = aNormal;
  vUv = (world.xz - uOrigin.xy) / uTile;
  gl_Position = uVP * vec4(local, 1.0);
}`;

  const FS = `#version 300 es
precision highp float;
in vec3 vWorld; in vec3 vNormal; in vec2 vUv;
out vec4 outColor;
uniform sampler2D uAlbedo;    // Sampler_ColorAndGloss
uniform sampler2D uNormal;    // Sampler_TSNormal
uniform samplerCube uEnv;     // Sampler_LightProjector
uniform vec3 uEye; uniform vec3 uSun; uniform vec3 uSunColor;
uniform vec4 uSpecularColor;  // c_Light0_SpecularColorTimesMatColor
uniform vec4 uDiffuseColor;   // c_Light0_DiffuseColorTimesMatColor...
uniform vec4 uFog;            // near, range, 0, 0
uniform vec3 uFogColor;
uniform float uPower;         // c_MaterialSpecularPower
uniform float uHasNormal;

vec3 normalMap() {
  if (uHasNormal < 0.5) return vec3(0.0, 0.0, 1.0);
  vec4 t = texture(uNormal, vUv);
  return vec3(t.xy * 2.0 - 1.0, sqrt(max(0.0, 1.0 - dot(t.xy * 2.0 - 1.0, t.xy * 2.0 - 1.0))));
}

void main() {
  vec4 albedo = texture(uAlbedo, vUv);
  vec3 V = normalize(uEye - vWorld);
  vec4 n = texture(uNormal, vUv);
  vec3 N = normalize(vec3(0.0, 1.0, 0.0) + vec3(n.x * 2.0 - 1.0, 0.0, n.y * 2.0 - 1.0) * 0.55);
  if (uHasNormal < 0.5) N = vec3(0.0, 1.0, 0.0);
  vec3 H = normalize(V + N);
  float gloss = albedo.a;
  float specular = pow(clamp(dot(N, H), 0.0, 1.0), uPower) * gloss;
  vec3 specularTerm = uSpecularColor.rgb * specular;
  vec3 R = reflect(-V, N);
  vec3 environment = texture(uEnv, R).rgb * uDiffuseColor.rgb
    * clamp(dot(N, V), 0.0, 1.0) * albedo.rgb;
  vec3 color = specularTerm + environment + environment;
  float fog = clamp((distance(uEye, vWorld) - uFog.x) / uFog.y, 0.0, 1.0);
  outColor = vec4(color * (1.0 - fog), 1.0);
}`;

  function skyCube(gl, directions, colors, edge = 64) {
    const tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_CUBE_MAP, tex);
    const sun = directions;
    for (let face = 0; face < 6; face++) {
      const data = new Uint8Array(edge * edge * 4);
      for (let j = 0; j < edge; j++) for (let i = 0; i < edge; i++) {
        const u = (i + 0.5) / edge * 2 - 1, v = (j + 0.5) / edge * 2 - 1;
        let x, y, z;
        if (face === 0) { x = 1; y = -v; z = -u; }
        else if (face === 1) { x = -1; y = -v; z = u; }
        else if (face === 2) { x = u; y = 1; z = v; }
        else if (face === 3) { x = u; y = -1; z = -v; }
        else if (face === 4) { x = u; y = -v; z = 1; }
        else { x = -u; y = -v; z = -1; }
        const l = Math.hypot(x, y, z), k = (j * edge + i) * 4;
        const ny = y / l;
        const sunDot = Math.max(0, (x / l) * sun[0] + ny * sun[1] + (z / l) * sun[2]);
        const ground = ny < 0 ? 0.35 : 1;
        for (let c = 0; c < 3; c++) {
          const sky = c === 0 ? 0.42 : c === 1 ? 0.56 : 0.72;
          data[k + c] = Math.min(255, 255 * 0.12 * (sky * ground * (0.55 + 0.45 * (ny + 0.4)) +
            colors[c] * Math.pow(sunDot, 12)));
        }
        data[k + 3] = 255;
      }
      gl.texImage2D(gl.TEXTURE_CUBE_MAP_POSITIVE_X + face, 0, gl.RGBA8, edge, edge, 0,
        gl.RGBA, gl.UNSIGNED_BYTE, data);
    }
    gl.texParameteri(gl.TEXTURE_CUBE_MAP, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_CUBE_MAP, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_CUBE_MAP, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_CUBE_MAP, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return tex;
  }

  function build(gl, shader) {
    const prog = shader(VS, FS);
    const names = ['uVP', 'uWorld', 'uOrigin', 'uTile', 'uAlbedo', 'uNormal', 'uEnv', 'uEye',
      'uSun', 'uSunColor', 'uSpecularColor', 'uDiffuseColor', 'uFog', 'uFogColor', 'uPower',
      'uHasNormal'];
    return { prog, uni: Object.fromEntries(names.map(n => [n, gl.getUniformLocation(prog, n)])),
      cube: null, sun: null };
  }

  /* Draws the additive pass for one layer range. */
  function draw(gl, glanz, options) {
    const { vp, world, origin, tile, eye, sun, sunColor, fog, textures, normal,
      count, offset, power } = options;
    if (!glanz.cube || glanz.sun?.some((v, i) => Math.abs(v - sun[i]) > 1e-3)) {
      glanz.cube = skyCube(gl, sun, sunColor);
      glanz.sun = [...sun];
    }
    gl.useProgram(glanz.prog);
    const u = glanz.uni;
    gl.uniformMatrix4fv(u.uVP, false, vp);
    gl.uniform4f(u.uWorld, world.sx, world.sy, world.sz, 0);
    gl.uniform4f(u.uOrigin, origin[0], origin[1], 0, 0);
    gl.uniform2f(u.uTile, tile, tile);
    gl.uniform3f(u.uEye, ...eye);
    gl.uniform3f(u.uSun, ...sun);
    gl.uniform3f(u.uSunColor, ...sunColor);
    gl.uniform4f(u.uSpecularColor, 0.55 * sunColor[0], 0.55 * sunColor[1], 0.55 * sunColor[2], 1);
    gl.uniform4f(u.uDiffuseColor, 0.35, 0.38, 0.42, 1);
    gl.uniform4f(u.uFog, fog.near, fog.range, 0, 0);
    gl.uniform3f(u.uFogColor, ...fog.color);
    gl.uniform1f(u.uPower, power);
    gl.uniform1f(u.uHasNormal, normal ? 1 : 0);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, textures.albedo);
    gl.uniform1i(u.uAlbedo, 0);
    gl.activeTexture(gl.TEXTURE1);
    gl.bindTexture(gl.TEXTURE_2D, textures.normal || textures.albedo);
    gl.uniform1i(u.uNormal, 1);
    gl.activeTexture(gl.TEXTURE2);
    gl.bindTexture(gl.TEXTURE_CUBE_MAP, glanz.cube);
    gl.uniform1i(u.uEnv, 2);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    gl.depthMask(false);
    gl.drawElements(gl.TRIANGLES, count, gl.UNSIGNED_SHORT, offset);
    gl.depthMask(true);
    gl.disable(gl.BLEND);
    return 1;
  }

  return { build, draw };
})();
