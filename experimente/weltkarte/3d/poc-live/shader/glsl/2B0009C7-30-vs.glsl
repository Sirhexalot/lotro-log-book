#version 110
uniform vec4 vs_uniforms_vec4[8];
const vec4 vs_c8 = vec4(1.0, 0.0, 0.0, 0.0);
vec4 vs_r0;
#define vs_c0 vs_uniforms_vec4[0]
#define vs_c1 vs_uniforms_vec4[1]
#define vs_c2 vs_uniforms_vec4[2]
#define vs_c3 vs_uniforms_vec4[3]
#define vs_c4 vs_uniforms_vec4[4]
#define vs_c5 vs_uniforms_vec4[5]
#define vs_c6 vs_uniforms_vec4[6]
#define vs_c7 vs_uniforms_vec4[7]
attribute vec4 vs_v0;
#define vs_oPos gl_Position
#define vs_oT0 gl_TexCoord[0]

void main()
{
	vs_oPos.x = dot(vs_v0, vs_c0);
	vs_oPos.y = dot(vs_v0, vs_c1);
	vs_oPos.z = dot(vs_v0, vs_c2);
	vs_oPos.w = dot(vs_v0, vs_c3);
	vs_r0.x = dot(vs_v0, vs_c4);
	vs_r0.y = dot(vs_v0, vs_c5);
	vs_r0.z = dot(vs_v0, vs_c6);
	vs_r0.w = vs_c8.x;
	vs_oT0.x = dot(vs_r0, vs_c7);
}
