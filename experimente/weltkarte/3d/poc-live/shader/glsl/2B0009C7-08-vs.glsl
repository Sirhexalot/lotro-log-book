#version 110
uniform vec4 vs_uniforms_vec4[30];
uniform ivec4 vs_uniforms_ivec4[1];
const vec4 vs_c14 = vec4(0.0, 1.0, 0.0, 0.0);
vec4 vs_r0;
vec4 vs_r1;
vec4 vs_r2;
vec4 vs_r3;
#define vs_c0 vs_uniforms_vec4[0]
#define vs_i0 vs_uniforms_ivec4[0]
#define vs_c1 vs_uniforms_vec4[1]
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
#define ARRAYBASE_16 14
#define ARRAYBASE_24 22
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
#define vs_oT5 gl_TexCoord[5]

void main()
{
	vs_r0.x = dot(vs_v1.xyz, vs_c7.xyz);
	vs_r0.y = dot(vs_v1.xyz, vs_c8.xyz);
	vs_r0.z = dot(vs_v1.xyz, vs_c9.xyz);
	vs_r1.xyz = normalize(vs_r0.xyz);
	vs_oT5.xyz = vs_r1.xyz;
	vs_r0.x = dot(vs_v0, vs_c4);
	vs_r0.y = dot(vs_v0, vs_c5);
	vs_r0.z = dot(vs_v0, vs_c6);
	vs_r0.w = vs_c14.y;
	vs_oT0.x = dot(vs_r0, vs_c13);
	vs_oT4.xyz = vs_r0.xyz;
	vs_oPos.x = dot(vs_v0, vs_c0);
	vs_oPos.y = dot(vs_v0, vs_c1);
	vs_oPos.z = dot(vs_v0, vs_c2);
	vs_oPos.w = dot(vs_v0, vs_c3);
	vs_oT3.xyz = -vs_v3.xyz;
	vs_r0.w = 1.0 / vs_c12.x;
	vs_r2.xyz = -vs_r0.xyz + vs_c10.xyz;
	vs_r1.w = dot(vs_r2.xyz, vs_r2.xyz);
	vs_r1.w = inversesqrt(vs_r1.w);
	vs_r1.w = 1.0 / vs_r1.w;
	vs_r2.xyz = vs_c14.xxx;
	{
		int aLend = vs_i0.x + vs_i0.y;
		for (int aL = vs_i0.y; aL < aLend; aL += vs_i0.z) {
			vs_r3.xyz = -vs_r0.xyz + vs_uniforms_vec4[ARRAYBASE_24 + aL].xyz;
			vs_r2.w = dot(vs_r3.xyz, vs_r3.xyz);
			vs_r3.w = inversesqrt(vs_r2.w);
			vs_r3.xyz = vs_r3.www * vs_r3.xyz;
			vs_r3.x = dot(vs_r1.xyz, vs_r3.xyz);
			vs_r3.y = vs_r2.w * vs_uniforms_vec4[ARRAYBASE_24 + aL].w;
			vs_r3.y = vs_r3.y + vs_c14.y;
			vs_r3.y = 1.0 / vs_r3.y;
			vs_r2.w = float(vs_r2.w < vs_uniforms_vec4[ARRAYBASE_16 + aL].w);
			vs_r2.w = vs_r3.y * vs_r2.w;
			vs_r3.x = max(vs_r3.x, vs_c14.x);
			vs_r3.x = min(vs_r3.x, vs_c14.y);
			vs_r2.w = vs_r2.w * vs_r3.x;
			vs_r3.xyz = vs_r2.www * vs_uniforms_vec4[ARRAYBASE_16 + aL].xyz;
			vs_r2.xyz = vs_r2.xyz + vs_r3.xyz;
		}
	}
	vs_oD0.xyz = vs_r2.xyz;
	vs_r0.x = vs_r1.w + -vs_c11.x;
	vs_r0.x = vs_r0.w * vs_r0.x;
	vs_r0.x = max(vs_r0.x, vs_c14.x);
	vs_oT1.w = min(vs_r0.x, vs_c14.y);
	vs_oT0.yzw = vs_v0.xyz;
	vs_oT1.xyz = vs_v1.xyz;
	vs_oT2.xyz = vs_v2.xyz;
}
