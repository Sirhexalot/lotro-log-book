#version 110
uniform vec4 vs_uniforms_vec4[20];
const vec4 vs_c16 = vec4(1.0, 0.75, -0.25, 0.0);
const vec4 vs_c17 = vec4(-2.0, 3.0, 0.0, 0.0);
vec4 vs_r0;
vec4 vs_r1;
vec4 vs_r2;
#define vs_c0 vs_uniforms_vec4[0]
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
#define vs_c14 vs_uniforms_vec4[14]
#define vs_c15 vs_uniforms_vec4[15]
#define vs_c40 vs_uniforms_vec4[16]
#define vs_c41 vs_uniforms_vec4[17]
#define vs_c42 vs_uniforms_vec4[18]
#define vs_c43 vs_uniforms_vec4[19]
attribute vec4 vs_v0;
#define vs_oPos gl_Position
#define vs_oT0 gl_TexCoord[0]
attribute vec4 vs_v1;
#define vs_oT1 gl_TexCoord[1]
#define vs_oT2 gl_TexCoord[2]
#define vs_oT3 gl_TexCoord[3]
#define vs_oT4 gl_TexCoord[4]
#define vs_oT5 gl_TexCoord[5]

void main()
{
	vs_r0.x = dot(vs_v1.xyz, vs_c7.xyz);
	vs_r0.y = dot(vs_v1.xyz, vs_c8.xyz);
	vs_r0.z = dot(vs_v1.xyz, vs_c9.xyz);
	vs_r0.w = dot(vs_r0.xyz, vs_r0.xyz);
	vs_r0.w = inversesqrt(vs_r0.w);
	vs_oT5.xyz = vs_r0.www * vs_r0.xyz;
	vs_oPos.x = dot(vs_v0, vs_c0);
	vs_oPos.y = dot(vs_v0, vs_c1);
	vs_oPos.z = dot(vs_v0, vs_c2);
	vs_oPos.w = dot(vs_v0, vs_c3);
	vs_r0.xyz = vs_c16.xyz;
	vs_r0.yz = vs_r0.yz * vs_c43.ww;
	vs_r0.z = 1.0 / vs_r0.z;
	vs_r1.x = dot(vs_v0, vs_c4);
	vs_r1.y = dot(vs_v0, vs_c5);
	vs_r1.z = dot(vs_v0, vs_c6);
	vs_r2.xyz = -vs_r1.xyz + vs_c41.xyz;
	vs_r0.w = dot(vs_r2.xyz, vs_r2.xyz);
	vs_r2.x = vs_r0.w + -vs_c43.w;
	vs_r0.z = vs_r0.z * vs_r2.x;
	vs_r0.z = max(vs_r0.z, vs_c16.w);
	vs_r0.z = min(vs_r0.z, vs_c16.x);
	vs_r2.x = (vs_r0.z * vs_c17.x) + vs_c17.y;
	vs_r0.z = vs_r0.z * vs_r0.z;
	vs_r0.z = vs_r0.z * vs_r2.x;
	vs_r0.x = (vs_c41.w * vs_r0.w) + vs_r0.x;
	vs_r0.x = 1.0 / vs_r0.x;
	vs_r0.z = (vs_r0.x * vs_r0.z) + -vs_r0.x;
	vs_r0.y = float(vs_r0.y < vs_r0.w);
	vs_r0.w = float(vs_r0.w < vs_c43.w);
	vs_r0.x = (vs_r0.y * vs_r0.z) + vs_r0.x;
	vs_oT0.y = vs_r0.x * vs_r0.w;
	vs_r0.xyz = -vs_v0.xyz + vs_c42.xyz;
	vs_r2.xyz = normalize(vs_r0.xyz);
	vs_r0.x = dot(vs_r2.xyz, vs_c7.xyz);
	vs_r0.y = dot(vs_r2.xyz, vs_c8.xyz);
	vs_r0.z = dot(vs_r2.xyz, vs_c9.xyz);
	vs_r2.x = dot(vs_r0.xyz, vs_c10.xyz);
	vs_r2.y = dot(vs_r0.xyz, vs_c11.xyz);
	vs_r2.z = dot(vs_r0.xyz, vs_c12.xyz);
	vs_oT3.xyz = -vs_r2.xyz;
	vs_r2.xyz = -vs_r1.xyz + vs_c13.xyz;
	vs_r0.w = dot(vs_r2.xyz, vs_r2.xyz);
	vs_r0.w = inversesqrt(vs_r0.w);
	vs_r0.w = 1.0 / vs_r0.w;
	vs_r0.w = vs_r0.w + -vs_c14.x;
	vs_r2.x = 1.0 / vs_c15.x;
	vs_r0.w = vs_r0.w * vs_r2.x;
	vs_r0.w = max(vs_r0.w, vs_c16.w);
	vs_oT0.z = min(vs_r0.w, vs_c16.x);
	vs_r1.w = vs_c16.x;
	vs_oT0.x = dot(vs_r1, vs_c40);
	vs_oT4.xyz = vs_r1.xyz;
	vs_oT1.xyz = vs_r0.xyz;
	vs_oT2.xyz = vs_r0.xyz;
}
