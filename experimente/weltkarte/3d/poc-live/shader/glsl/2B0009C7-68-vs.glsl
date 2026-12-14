#version 110
uniform vec4 vs_uniforms_vec4[188];
const vec4 vs_c8 = vec4(3.0, 1.0, 0.0, 0.0);
vec4 vs_r0;
ivec4 vs_a0;
vec4 vs_r1;
#define vs_c0 vs_uniforms_vec4[0]
#define vs_c1 vs_uniforms_vec4[1]
#define vs_c2 vs_uniforms_vec4[2]
#define vs_c3 vs_uniforms_vec4[3]
#define vs_c4 vs_uniforms_vec4[4]
#define vs_c5 vs_uniforms_vec4[5]
#define vs_c6 vs_uniforms_vec4[6]
#define vs_c7 vs_uniforms_vec4[7]
#define ARRAYBASE_40 8
attribute vec4 vs_v0;
#define vs_oPos gl_Position
#define vs_oT0 gl_TexCoord[0]
attribute vec4 vs_v1;
attribute vec4 vs_v2;

void main()
{
	vs_r0.x = vs_v1.x * vs_c8.x;
	vs_a0.x = int(floor(abs(vs_r0.x) + 0.5) * sign(vs_r0.x));
	vs_r0.xyz = vs_v1.yzw * vs_c8.xxx;
	vs_a0.yzw = ivec3(floor(abs(vs_r0.xyz) + vec3(0.5)) * sign(vs_r0.xyz));
	vs_r0 = vs_v2.yyyy * vs_uniforms_vec4[ARRAYBASE_40 + vs_a0.y];
	vs_r0 = (vs_uniforms_vec4[ARRAYBASE_40 + vs_a0.x] * vs_v2.xxxx) + vs_r0;
	vs_r0 = (vs_uniforms_vec4[ARRAYBASE_40 + vs_a0.z] * vs_v2.zzzz) + vs_r0;
	vs_r0 = (vs_uniforms_vec4[ARRAYBASE_40 + vs_a0.w] * vs_v2.wwww) + vs_r0;
	vs_r0.x = dot(vs_v0, vs_r0);
	vs_r1 = vs_v2.yyyy * vs_uniforms_vec4[(ARRAYBASE_40 + 1) + vs_a0.y];
	vs_r1 = (vs_uniforms_vec4[(ARRAYBASE_40 + 1) + vs_a0.x] * vs_v2.xxxx) + vs_r1;
	vs_r1 = (vs_uniforms_vec4[(ARRAYBASE_40 + 1) + vs_a0.z] * vs_v2.zzzz) + vs_r1;
	vs_r1 = (vs_uniforms_vec4[(ARRAYBASE_40 + 1) + vs_a0.w] * vs_v2.wwww) + vs_r1;
	vs_r0.z = dot(vs_v0, vs_r1);
	vs_r1 = vs_v2.yyyy * vs_uniforms_vec4[(ARRAYBASE_40 + 2) + vs_a0.y];
	vs_r1 = (vs_uniforms_vec4[(ARRAYBASE_40 + 2) + vs_a0.x] * vs_v2.xxxx) + vs_r1;
	vs_r1 = (vs_uniforms_vec4[(ARRAYBASE_40 + 2) + vs_a0.z] * vs_v2.zzzz) + vs_r1;
	vs_r1 = (vs_uniforms_vec4[(ARRAYBASE_40 + 2) + vs_a0.w] * vs_v2.wwww) + vs_r1;
	vs_r0.y = dot(vs_v0, vs_r1);
	vs_r0.w = vs_c8.y;
	vs_oPos.x = dot(vs_r0, vs_c0);
	vs_oPos.y = dot(vs_r0, vs_c1);
	vs_oPos.z = dot(vs_r0, vs_c2);
	vs_oPos.w = dot(vs_r0, vs_c3);
	vs_r1.x = dot(vs_r0, vs_c4);
	vs_r1.y = dot(vs_r0, vs_c5);
	vs_r1.z = dot(vs_r0, vs_c6);
	vs_r1.w = vs_c8.y;
	vs_oT0.x = dot(vs_r1, vs_c7);
}
