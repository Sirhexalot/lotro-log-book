#version 110
uniform vec4 vs_uniforms_vec4[215];
uniform ivec4 vs_uniforms_ivec4[2];
const vec4 vs_c32 = vec4(3.0, 1.0, 0.75, -0.25);
const vec4 vs_c33 = vec4(0.0, -2.0, 3.0, 0.0);
vec4 vs_r0;
ivec4 vs_a0;
vec4 vs_r1;
vec4 vs_r2;
vec4 vs_r3;
vec4 vs_r4;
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
#define ARRAYBASE_40 32
#define vs_c220 vs_uniforms_vec4[212]
#define vs_c221 vs_uniforms_vec4[213]
#define vs_c222 vs_uniforms_vec4[214]
attribute vec4 vs_v0;
#define vs_oPos gl_Position
#define vs_oD0 gl_FrontColor
#define vs_oT0 gl_TexCoord[0]
attribute vec4 vs_v1;
#define vs_oT1 gl_TexCoord[1]
attribute vec4 vs_v2;
#define vs_oT2 gl_TexCoord[2]
attribute vec4 vs_v3;
#define vs_oT3 gl_TexCoord[3]
#define vs_oT4 gl_TexCoord[4]

void main()
{
	vs_r0.x = vs_v1.x * vs_c32.x;
	vs_a0.x = int(floor(abs(vs_r0.x) + 0.5) * sign(vs_r0.x));
	vs_r0.xyz = vs_v1.yzw * vs_c32.xxx;
	vs_a0.yzw = ivec3(floor(abs(vs_r0.xyz) + vec3(0.5)) * sign(vs_r0.xyz));
	vs_r0 = vs_v2.yyyy * vs_uniforms_vec4[(ARRAYBASE_40 + 2) + vs_a0.y];
	vs_r0 = (vs_uniforms_vec4[(ARRAYBASE_40 + 2) + vs_a0.x] * vs_v2.xxxx) + vs_r0;
	vs_r0 = (vs_uniforms_vec4[(ARRAYBASE_40 + 2) + vs_a0.z] * vs_v2.zzzz) + vs_r0;
	vs_r0 = (vs_uniforms_vec4[(ARRAYBASE_40 + 2) + vs_a0.w] * vs_v2.wwww) + vs_r0;
	vs_r1.y = dot(vs_v0, vs_r0);
	vs_r0.y = dot(vs_v3.xyz, vs_r0.xyz);
	vs_r2 = vs_v2.yyyy * vs_uniforms_vec4[ARRAYBASE_40 + vs_a0.y];
	vs_r2 = (vs_uniforms_vec4[ARRAYBASE_40 + vs_a0.x] * vs_v2.xxxx) + vs_r2;
	vs_r2 = (vs_uniforms_vec4[ARRAYBASE_40 + vs_a0.z] * vs_v2.zzzz) + vs_r2;
	vs_r2 = (vs_uniforms_vec4[ARRAYBASE_40 + vs_a0.w] * vs_v2.wwww) + vs_r2;
	vs_r1.x = dot(vs_v0, vs_r2);
	vs_r0.x = dot(vs_v3.xyz, vs_r2.xyz);
	vs_r2 = vs_v2.yyyy * vs_uniforms_vec4[(ARRAYBASE_40 + 1) + vs_a0.y];
	vs_r2 = (vs_uniforms_vec4[(ARRAYBASE_40 + 1) + vs_a0.x] * vs_v2.xxxx) + vs_r2;
	vs_r2 = (vs_uniforms_vec4[(ARRAYBASE_40 + 1) + vs_a0.z] * vs_v2.zzzz) + vs_r2;
	vs_r2 = (vs_uniforms_vec4[(ARRAYBASE_40 + 1) + vs_a0.w] * vs_v2.wwww) + vs_r2;
	vs_r0.z = dot(vs_v3.xyz, vs_r2.xyz);
	vs_r3.z = dot(vs_r0.xyz, vs_c9.xyz);
	vs_r1.z = dot(vs_v0, vs_r2);
	vs_r2.xyz = -vs_r1.xyz + vs_c15.xyz;
	vs_r4.xyz = normalize(vs_r2.xyz);
	vs_r2.z = dot(vs_r4.xyz, vs_c9.xyz);
	vs_r2.x = dot(vs_r4.xyz, vs_c7.xyz);
	vs_r2.y = dot(vs_r4.xyz, vs_c8.xyz);
	vs_oT2.xyz = vs_r2.xyz;
	vs_r3.x = dot(vs_r0.xyz, vs_c7.xyz);
	vs_r3.y = dot(vs_r0.xyz, vs_c8.xyz);
	vs_r0.xyz = normalize(vs_r3.xyz);
	vs_oT4.xyz = vs_r0.xyz;
	vs_r1.w = vs_c32.y;
	vs_oPos.w = dot(vs_r1, vs_c3);
	vs_oPos.x = dot(vs_r1, vs_c0);
	vs_oPos.y = dot(vs_r1, vs_c1);
	vs_oPos.z = dot(vs_r1, vs_c2);
	vs_r3.x = dot(vs_r1, vs_c4);
	vs_r3.y = dot(vs_r1, vs_c5);
	vs_r3.z = dot(vs_r1, vs_c6);
	vs_r3.w = vs_c32.y;
	vs_oT0.x = dot(vs_r3, vs_c13);
	vs_oT3.xyz = vs_r3.xyz;
	vs_r1.yzw = vs_c32.yzw;
	vs_r1.xz = vs_r1.zw * vs_c220.ww;
	vs_r0.w = 1.0 / vs_r1.z;
	vs_r4.xyz = -vs_r3.xyz + vs_c14.xyz;
	vs_r1.z = dot(vs_r4.xyz, vs_r4.xyz);
	vs_r1.w = vs_r1.z + -vs_c220.w;
	vs_r0.w = vs_r0.w * vs_r1.w;
	vs_r1.x = float(vs_r1.x < vs_r1.z);
	vs_r0.w = max(vs_r0.w, vs_c33.x);
	vs_r0.w = min(vs_r0.w, vs_c32.y);
	vs_r1.w = vs_r0.w * vs_r0.w;
	vs_r0.w = (vs_r0.w * vs_c33.y) + vs_c33.z;
	vs_r0.w = vs_r1.w * vs_r0.w;
	vs_r1.y = (vs_c14.w * vs_r1.z) + vs_r1.y;
	vs_r1.y = 1.0 / vs_r1.y;
	vs_r0.w = (vs_r1.y * vs_r0.w) + -vs_r1.y;
	vs_r0.w = (vs_r1.x * vs_r0.w) + vs_r1.y;
	vs_r1.x = float(vs_r1.z < vs_c220.w);
	vs_oT0.y = vs_r0.w * vs_r1.x;
	vs_r0.w = 1.0 / vs_c12.x;
	vs_r1.xyz = -vs_r3.xyz + vs_c10.xyz;
	vs_r1.x = dot(vs_r1.xyz, vs_r1.xyz);
	vs_r1.x = inversesqrt(vs_r1.x);
	vs_r1.x = 1.0 / vs_r1.x;
	vs_r1.yzw = vs_c33.xxx;
	{
		int aLend = vs_i0.x + vs_i0.y;
		for (int aL = vs_i0.y; aL < aLend; aL += vs_i0.z) {
			vs_r4.xyz = -vs_r3.xyz + vs_uniforms_vec4[ARRAYBASE_24 + aL].xyz;
			vs_r2.w = dot(vs_r4.xyz, vs_r4.xyz);
			vs_r3.w = inversesqrt(vs_r2.w);
			vs_r4.xyz = vs_r3.www * vs_r4.xyz;
			vs_r3.w = dot(vs_r0.xyz, vs_r4.xyz);
			vs_r4.x = vs_r2.w * vs_uniforms_vec4[ARRAYBASE_24 + aL].w;
			vs_r4.x = vs_r4.x + vs_c32.y;
			vs_r4.x = 1.0 / vs_r4.x;
			vs_r2.w = float(vs_r2.w < vs_uniforms_vec4[ARRAYBASE_16 + aL].w);
			vs_r2.w = vs_r4.x * vs_r2.w;
			vs_r3.w = max(vs_r3.w, vs_c33.x);
			vs_r3.w = min(vs_r3.w, vs_c32.y);
			vs_r2.w = vs_r2.w * vs_r3.w;
			vs_r4.xyz = vs_r2.www * vs_uniforms_vec4[ARRAYBASE_16 + aL].xyz;
			vs_r1.yzw = vs_r1.yzw + vs_r4.xyz;
		}
	}
	vs_r0.x = dot(vs_r0.xyz, -vs_c222.xyz);
	vs_r0.x = max(vs_r0.x, vs_c33.x);
	vs_r0.x = min(vs_r0.x, vs_c32.y);
	vs_r3.xyz = vs_r1.yzw;
	for (int rep1 = 0; rep1 < vs_i1.x; rep1++) {
		vs_r3.xyz = (vs_r0.xxx * vs_c221.xyz) + vs_r3.xyz;
	}
	vs_oD0.xyz = vs_r3.xyz;
	vs_r0.x = vs_r1.x + -vs_c11.x;
	vs_r0.x = vs_r0.w * vs_r0.x;
	vs_r0.x = max(vs_r0.x, vs_c33.x);
	vs_oT0.z = min(vs_r0.x, vs_c32.y);
	vs_oT1.xyz = vs_r2.xyz;
}
