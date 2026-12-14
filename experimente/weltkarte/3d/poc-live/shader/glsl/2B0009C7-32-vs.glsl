#version 110
uniform vec4 vs_uniforms_vec4[10];
vec4 vs_r0;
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
attribute vec4 vs_v0;
#define vs_oPos gl_Position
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
	vs_r0.w = dot(vs_r0.xyz, vs_r0.xyz);
	vs_r0.w = inversesqrt(vs_r0.w);
	vs_oT5.xyz = vs_r0.www * vs_r0.xyz;
	vs_oT4.x = dot(vs_v0, vs_c4);
	vs_oT4.y = dot(vs_v0, vs_c5);
	vs_oT4.z = dot(vs_v0, vs_c6);
	vs_oPos.x = dot(vs_v0, vs_c0);
	vs_oPos.y = dot(vs_v0, vs_c1);
	vs_oPos.z = dot(vs_v0, vs_c2);
	vs_oPos.w = dot(vs_v0, vs_c3);
	vs_oT3.xyz = -vs_v3.xyz;
	vs_oT0.xyz = vs_v0.xyz;
	vs_oT1.xyz = vs_v1.xyz;
	vs_oT2.xyz = vs_v2.xyz;
}
