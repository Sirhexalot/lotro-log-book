/* Port of the client's terrain shader to WebGL2 / GLSL ES 3.00.
 *
 * Source (verbatim, see ../glsl/):
 *   client_general.dat, record 2B0009C7
 *     block 00  VS  (0x118b63)  terrain vertex shader, per-vertex light + fog
 *     block 01  PS  (0x1197fe)  terrain pixel shader, two-material slope blend
 *
 * The selected record is the one the task names. Block 01 is the colour PS
 * that mixes two ground materials; the record holds no separate single-material
 * colour PS (the only single-sampler PS, block 33, is the normal generator).
 * Setting Sampler_ColorAndGloss2 = Sampler_ColorAndGloss and
 * c_SnowBlendingOpacity = 0 reduces this PS to the single-material case without
 * changing a line of the math.
 *
 * Every edit against the client text is marked with "PORT:" or "POC:".
 *   PORT  attribute -> in, gl_TexCoord/gl_FrontColor -> explicit varyings,
 *         texture2D -> texture, gl_FragColor -> out, constant uniforms -> a
 *         std140 uniform block, #version 110 -> 300 es.
 *   POC   the layer mask/UV, texture-space rotation and an optional
 *         terrain shadow input on the vertex light. See DETAILS.md.
 *
 * The arithmetic bodies keep the client's |n|^5 triplanar weights, slope
 * smoothstep, 2x pre-fog factor and per-vertex light loop.
 */
(function () {
  'use strict';

  const VS = `#version 300 es
precision highp float;
precision highp int;

layout(std140) uniform VSConstants {
  vec4 vs_uniforms_vec4[32];
  ivec4 vs_uniforms_ivec4[2];
};

const vec4 vs_c32 = vec4(0.0, 1.0, 0.0, 0.0);
vec4 vs_r0;
vec4 vs_r1;
vec4 vs_r2;
vec4 vs_r3;
#define vs_c0 vs_uniforms_vec4[0]
#define vs_i0 vs_uniforms_ivec4[0]
#define vs_c1 vs_uniforms_vec4[1]
#define vs_i1 vs_uniforms_ivec4[1]
#define vs_c2 vs_uniforms_vec4[2]
#define vs_c3 vs_uniforms_vec4[3]
#define vs_c4 vs_uniforms_vec4[4]
#define vs_c5 vs_uniforms_vec4[5]
#define vs_c6 vs_uniforms_vec4[6]
#define vs_c7 vs_uniforms_vec4[7]
#define vs_c8 vs_uniforms_vec4[8]
#define vs_c9 vs_uniforms_vec4[9]
#define vs_c10 vs_uniforms_vec4[10]
#define vs_c11 vs_uniforms_vec4[11]
#define vs_c12 vs_uniforms_vec4[12]
#define vs_c13 vs_uniforms_vec4[13]
#define vs_c14 vs_uniforms_vec4[14]
#define vs_c15 vs_uniforms_vec4[15]
#define ARRAYBASE_16 16
#define ARRAYBASE_24 24

in vec3 aPos;
in vec3 aNormal;
in vec2 aGrid;
uniform float uMaskFlip;
uniform mat4 uShadowVP;

out vec4 vColor;
out vec4 vTex0;
out vec4 vTex1;
out vec2 vMaskUv;
out vec3 vShadow;

#define vs_oPos gl_Position // PORT: gl_Position exists in ES 3.00, no replacement needed
#define vs_oD0 vColor
#define vs_oT0 vTex0
#define vs_oT1 vTex1

void main()
{
	vec4 vs_v0 = vec4(aPos, 1.0);
	vec4 vs_v1 = vec4(aNormal, 0.0);
	vs_r0.x = dot(vs_v1.xyz, vs_c7.xyz);
	vs_r0.y = dot(vs_v1.xyz, vs_c8.xyz);
	vs_r0.z = dot(vs_v1.xyz, vs_c9.xyz);
	vs_r1.xyz = normalize(vs_r0.xyz);
	vs_oT1.xyz = vs_r1.xyz;
	vs_r0.x = dot(vs_v0, vs_c4);
	vs_r0.y = dot(vs_v0, vs_c5);
	vs_r0.z = dot(vs_v0, vs_c6);
	vs_r0.w = vs_c32.y;
	vs_oT0.x = dot(vs_r0, vs_c13);
	vs_oT0.yzw = vs_r0.xyz;
	vs_oPos.x = dot(vs_v0, vs_c0);
	vs_oPos.y = dot(vs_v0, vs_c1);
	vs_oPos.z = dot(vs_v0, vs_c2);
	vs_oPos.w = dot(vs_v0, vs_c3);
	vs_r0.w = 1.0 / vs_c12.x;
	vs_r2.xyz = -vs_r0.xyz + vs_c10.xyz;
	vs_r1.w = dot(vs_r2.xyz, vs_r2.xyz);
	vs_r1.w = inversesqrt(vs_r1.w);
	vs_r1.w = 1.0 / vs_r1.w;
	vs_r2.xyz = vs_c32.xxx;
	{
		int aLend = vs_i0.x + vs_i0.y;
		for (int aL = vs_i0.y; aL < aLend; aL += vs_i0.z) {
			vs_r3.xyz = -vs_r0.xyz + vs_uniforms_vec4[ARRAYBASE_24 + aL].xyz;
			vs_r2.w = dot(vs_r3.xyz, vs_r3.xyz);
			vs_r3.w = inversesqrt(vs_r2.w);
			vs_r3.xyz = vs_r3.www * vs_r3.xyz;
			vs_r3.x = dot(vs_r1.xyz, vs_r3.xyz);
			vs_r3.y = vs_r2.w * vs_uniforms_vec4[ARRAYBASE_24 + aL].w;
			vs_r3.y = vs_r3.y + vs_c32.y;
			vs_r3.y = 1.0 / vs_r3.y;
			vs_r2.w = float(vs_r2.w < vs_uniforms_vec4[ARRAYBASE_16 + aL].w);
			vs_r2.w = vs_r3.y * vs_r2.w;
			vs_r3.x = max(vs_r3.x, vs_c32.x);
			vs_r3.x = min(vs_r3.x, vs_c32.y);
			vs_r2.w = vs_r2.w * vs_r3.x;
			vs_r3.xyz = vs_r2.www * vs_uniforms_vec4[ARRAYBASE_16 + aL].xyz;
			vs_r2.xyz = vs_r2.xyz + vs_r3.xyz;
		}
	}
	vs_r0.x = dot(vs_r1.xyz, -vs_c15.xyz);
	vs_r0.x = max(vs_r0.x, vs_c32.x);
	vs_r0.x = min(vs_r0.x, vs_c32.y);
	vs_r1.xyz = vs_r2.xyz;
	for (int rep1 = 0; rep1 < vs_i1.x; rep1++) {
		vs_r1.xyz = (vs_r0.xxx * vs_c14.xyz) + vs_r1.xyz;
	}
	vs_oD0.xyz = vs_r1.xyz;
	vs_oD0.w = 1.0; // PORT: the original never writes .w and the PS does not read it
	vs_r0.x = vs_r1.w + -vs_c11.x;
	vs_r0.x = vs_r0.w * vs_r0.x;
	vs_r0.x = max(vs_r0.x, vs_c32.x);
	vs_oT1.w = min(vs_r0.x, vs_c32.y);

	// POC: the layer mask coordinate; the client passes it in its own blend
	// state, not through this shader.
	vMaskUv = vec2(aGrid.x, mix(aGrid.y, 1.0 - aGrid.y, uMaskFlip));
	// POC: the fallback uses an orthographic light projection (w = 1).
	vShadow = (uShadowVP * vec4(aPos, 1.0)).xyz * 0.5 + 0.5;
}
`;

  const FS = `#version 300 es
precision highp float;

layout(std140) uniform PSConstants {
  vec4 ps_uniforms_vec4[7];
};

const vec4 ps_c7 = vec4(1.0, 10.0, 0.0, 0.0);
const vec4 ps_c8 = vec4(-0.5, 2.0, -2.0, 3.0);
vec4 ps_r0;
vec4 ps_r1;
vec4 ps_r2;
vec4 ps_r3;
vec4 ps_r4;
vec4 ps_r5;
vec4 ps_r6;
vec4 ps_r7;
vec4 ps_r8;
#define ps_c0 ps_uniforms_vec4[0]
#define ps_c1 ps_uniforms_vec4[1]
#define ps_c2 ps_uniforms_vec4[2]
#define ps_c3 ps_uniforms_vec4[3]
#define ps_c4 ps_uniforms_vec4[4]
#define ps_c5 ps_uniforms_vec4[5]
#define ps_c6 ps_uniforms_vec4[6]

// PORT: the client's sampler names stand in for ps_s0..ps_s3.
uniform sampler2D Sampler_ColorAndGloss;
uniform sampler2D Sampler_ColorAndGloss2;
uniform sampler2D Sampler_TSNormal;
uniform sampler2D Sampler_TSNormal2;
// POC: the A8 layer mask, bound under the client's overlay-template name
// (Render_Mat_Terrain_Overlay_*_OpacityAlphaTex). The readable 2B0009C7 PS
// does not sample it; the engine feeds the pass alpha outside the shader.
uniform sampler2D Sampler_OpacityAlpha;
uniform highp sampler2DShadow uTerrainDepth;
uniform bool uTerrainShadow;
uniform mat2 uMaterialRotation;
uniform mat2 uOverlayRotation;

#define ps_s0 Sampler_ColorAndGloss
#define ps_s1 Sampler_ColorAndGloss2
#define ps_s2 Sampler_TSNormal
#define ps_s3 Sampler_TSNormal2

in vec4 vTex0;
in vec4 vTex1;
in vec4 vColor;
in vec2 vMaskUv;
in vec3 vShadow;
out vec4 o;

// POC: unmatched SRT input in block 01. Use the same signed rotation as
// the bake, and express sampled tangent components back in projection axes.
vec4 pocNormal(sampler2D source, mat2 rotation, vec2 uv) {
  vec4 sampleValue = texture(source, rotation * uv);
  sampleValue.xy = transpose(rotation) * (sampleValue.xy - 0.5) + 0.5;
  return sampleValue;
}

// POC: approximate the DXBC depth comparison using the existing local
// ortho map. Only directional light is present in vColor in this PoC.
vec4 pocVertexLight() {
  if (!uTerrainShadow || any(lessThan(vShadow, vec3(0.0))) ||
      any(greaterThan(vShadow, vec3(1.0)))) return vColor;
  float visibility = texture(uTerrainDepth, vec3(vShadow.xy, vShadow.z - 0.0007));
  return vec4(vColor.rgb * visibility, vColor.a);
}

#define ps_v0 vTex0
#define ps_oC0 o
#define ps_v1 vTex1
#define ps_v2 pocVertexLight()

void main()
{
	ps_r0 = ps_v0.xxxx;
	if (any(lessThan(ps_r0.xyz, vec3(0.0)))) discard;
	ps_r0.x = clamp(ps_v1.y, 0.0, 1.0);
	ps_r0.y = 1.0 / ps_c1.x;
	ps_r0.x = clamp(ps_r0.y * ps_r0.x, 0.0, 1.0);
	ps_r0.z = (ps_r0.x * ps_c8.z) + ps_c8.w;
	ps_r0.x = ps_r0.x * ps_r0.x;
	ps_r0.x = ps_r0.x * ps_r0.z;
	ps_r1.z = ps_v1.z;
	ps_r2.x = ps_v1.x;
	ps_r3.xyz = -ps_c4.xyx + ps_v0.ywy;
	ps_r3.w = ps_v0.z;
	ps_r0.z = 1.0 / ps_c0.x;
	ps_r4.xy = ps_r0.zz * -ps_r3.yw;
	ps_r5 = texture(ps_s2, ps_r4.xy);
	ps_r4.zw = ps_r5.xy + ps_c8.xx;
	ps_r5.xy = ps_r4.zw + ps_r4.zw;
	ps_r5.z = -ps_r5.x;
	ps_r2.yz = ps_r5.yz + ps_v1.yz;
	ps_r3.xy = ps_r0.zz * -ps_r3.xy;
	ps_r0.zw = ps_r0.zz * -ps_r3.zw;
	ps_r5 = texture(ps_s2, ps_r3.xy);
	ps_r3.zw = ps_r5.xy + ps_c8.xx;
	ps_r5.xy = ps_r3.zw + ps_r3.zw;
	ps_r5.z = -ps_r5.x;
	ps_r5.xz = ps_r5.zy + ps_v1.xz;
	ps_r5.y = ps_v1.y;
	ps_r6.xyz = abs(ps_v1.xyz) * abs(ps_v1.xyz);
	ps_r6.xyz = ps_r6.xyz * ps_r6.xyz;
	ps_r6.xyw = ps_r6.xyz * abs(ps_v1.xyz);
	ps_r1.w = ps_r6.y + ps_r6.x;
	ps_r1.w = (abs(ps_v1.z) * ps_r6.z) + ps_r1.w;
	ps_r1.w = 1.0 / ps_r1.w;
	ps_r6.xyz = ps_r1.www * ps_r6.xyw;
	ps_r5.xyz = ps_r5.xyz * ps_r6.yyy;
	ps_r2.xyz = (ps_r2.xyz * ps_r6.xxx) + ps_r5.xyz;
	ps_r7 = texture(ps_s2, ps_r0.zw);
	ps_r3.zw = ps_r7.xy + ps_c8.xx;
	ps_r7.xy = ps_r3.zw + ps_r3.zw;
	ps_r7.z = -ps_r7.x;
	ps_r1.xy = ps_r7.zy + ps_v1.xy;
	ps_r1.xyz = (ps_r1.xyz * ps_r6.zzz) + ps_r2.xyz;
	ps_r1.x = dot(ps_r1.xyz, ps_r1.xyz);
	ps_r1.x = inversesqrt(ps_r1.x);
	ps_r1.x = clamp(ps_r1.x * ps_r1.y, 0.0, 1.0);
	ps_r2.x = mix(ps_r1.x, ps_c7.x, ps_r0.x);
	ps_r0.x = ps_c1.x;
	ps_r0.x = ps_r0.x * ps_c7.y;
	ps_r1.x = clamp(pow(abs(ps_r2.x), ps_r0.x), 0.0, 1.0);
	ps_r0.x = ps_r1.x * ps_c2.x;
	ps_r0.x = clamp(ps_r0.y * ps_r0.x, 0.0, 1.0);
	ps_r0.y = (ps_r0.x * ps_c8.z) + ps_c8.w;
	ps_r0.x = ps_r0.x * ps_r0.x;
	ps_r0.x = ps_r0.x * ps_r0.y;
	ps_r0.x = ps_r0.x * ps_c2.x;
	ps_r2 = texture(ps_s0, ps_r0.zw);
	ps_r7 = texture(ps_s0, ps_r4.xy);
	ps_r8 = texture(ps_s0, ps_r3.xy);
	ps_r3 = texture(ps_s1, ps_r3.xy);
	ps_r1.xzw = ps_r6.yyy * ps_r3.xyz;
	ps_r3.xyz = ps_r6.yyy * ps_r8.xyz;
	ps_r3.xyz = (ps_r7.xyz * ps_r6.xxx) + ps_r3.xyz;
	ps_r2.xyz = (ps_r2.xyz * ps_r6.zzz) + ps_r3.xyz;
	ps_r3 = texture(ps_s1, ps_r4.xy);
	ps_r4 = texture(ps_s3, ps_r4.xy);
	ps_r0.y = ps_r4.y + ps_c8.x;
	ps_r0.y = (ps_r0.y * ps_c8.y) + ps_v1.y;
	ps_r0.y = (ps_r0.y * ps_r6.x) + ps_r5.y;
	ps_r1.xzw = (ps_r3.xyz * ps_r6.xxx) + ps_r1.xzw;
	ps_r3 = texture(ps_s1, ps_r0.zw);
	ps_r4 = texture(ps_s3, ps_r0.zw);
	ps_r0.z = ps_r4.y + ps_c8.x;
	ps_r0.z = (ps_r0.z * ps_c8.y) + ps_v1.y;
	ps_r0.y = (ps_r0.z * ps_r6.z) + ps_r0.y;
	ps_r1.xzw = (ps_r3.xyz * ps_r6.zzz) + ps_r1.xzw;
	ps_r3.xyz = mix(ps_r2.xyz, ps_r1.xzw, ps_r0.xxx);
	ps_r2.x = mix(ps_r1.y, ps_r0.y, ps_r0.x);
	ps_r0.xyz = ps_c5.xyz;
	ps_r0.xyz = clamp((ps_r2.xxx * ps_c6.xyz) + ps_r0.xyz, vec3(0.0), vec3(1.0));
	ps_r0.xyz = ps_r0.xyz + ps_v2.xyz;
	ps_r0.xyz = ps_r3.xyz * ps_r0.xyz;
	ps_r1.xyz = ps_r0.xyz + ps_r0.xyz;
	ps_r2.y = ps_c8.y;
	ps_r0.xyz = (ps_r0.xyz * -ps_r2.yyy) + ps_c3.xyz;
	ps_oC0.xyz = (ps_v1.www * ps_r0.xyz) + ps_r1.xyz;
	ps_oC0.w = ps_c5.w;
	// POC: the engine's blend state supplies the layer coverage; here it is the
	// A8 mask, so the pass alpha replaces the constant ps_c5.w.
	ps_oC0.w = texture(Sampler_OpacityAlpha, vMaskUv).r;
}
`;

  // Keep the extracted instructions verbatim. Only adapt the material
  // sampler inputs as the engine would at a material binding boundary.
  const samplerRotations = ['uMaterialRotation', 'uOverlayRotation'];
  const FS_BOUND = FS.replace(/texture\((ps_s([0-3])), (ps_r\d+\.\w+)\)/g,
    (_, sampler, slot, uv) => {
      const rotation = samplerRotations[slot % 2];
      return slot < 2 ? `texture(${sampler}, ${rotation} * ${uv})`
        : `pocNormal(${sampler}, ${rotation}, ${uv})`;
    });
  const FS_NO_OVERLAY = FS_BOUND.replace('#define ps_c2 ps_uniforms_vec4[2]', '#define ps_c2 vec4(0.0)');
  const FS_FLAT_DAYLIGHT = FS_NO_OVERLAY.replace('#define ps_c6 ps_uniforms_vec4[6]', '#define ps_c6 vec4(0.0)');

  // Constant slot names, straight from the constant tables that precede the
  // GLSL blocks in 2B0009C7 (see glsl/2B0009C7-konstanten.txt).
  const VS_SLOTS = [
    'c_ModelToClipMatrix', 'c_ModelToClipMatrix', 'c_ModelToClipMatrix', 'c_ModelToClipMatrix',
    'c_ModelToWorldMatrix', 'c_ModelToWorldMatrix', 'c_ModelToWorldMatrix',
    'c_ModelToWorldRotationMatrix', 'c_ModelToWorldRotationMatrix', 'c_ModelToWorldRotationMatrix',
    'c_WorldSpaceEyeOrigin', 'c_DistanceFogNear', 'c_DistanceFogRange', 'c_WorldSpaceClippingPlane0',
    'c_DirLightX_DiffuseColorTimesMatColor', 'c_DirLightX_WorldSpaceDirection',
    'c_PointLightX_DiffuseColorTimesMatColorAndSquaredRange (0..7)',
    'c_PointLightX_WorldSpacePositionAndAttenDistSquared (0..7)',
  ];
  const PS_SLOTS = [
    'c_TriplanarTextureScale', 'c_SnowBlendingEdgeFactor', 'c_SnowBlendingOpacity',
    'c_DistanceFogColor', 'c_ContiguousWorldBlockOffset',
    'c_MaterialDiffuseTimesAmbientLight', 'c_MaterialDiffuseTimesHemisphericAmbientLight',
  ];

  window.MQL_TERRAIN_CLIENT = {
    vs: VS,
    fs: FS_BOUND,
    fsWithoutOverlay: FS_NO_OVERLAY,
    fsFlatDaylight: FS_FLAT_DAYLIGHT,
    fsOriginal: FS.replace('#define ps_v2 pocVertexLight()', '#define ps_v2 vColor'),
    record: '2B0009C7',
    vsBlock: '00 @ 0x118b63',
    psBlock: '01 @ 0x1197fe',
    vsSlots: VS_SLOTS,
    psSlots: PS_SLOTS,
  };
})();
