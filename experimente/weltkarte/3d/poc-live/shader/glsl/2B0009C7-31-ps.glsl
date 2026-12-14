#version 110
uniform vec4 ps_uniforms_vec4[1];
const vec4 ps_c1 = vec4(0.0, 0.0, 0.0, 0.0);
vec4 ps_r0;
#define ps_c0 ps_uniforms_vec4[0]
#define ps_t0 gl_TexCoord[0]
#define ps_oC0 gl_FragColor

void main()
{
	ps_r0 = ps_t0.xxxx;
	if (any(lessThan(ps_r0.xyz, vec3(0.0)))) discard;
	ps_r0.xyz = ps_c1.xxx;
	ps_r0.w = ps_c0.w;
	ps_oC0 = ps_r0;
}
