#version 110
uniform vec4 ps_uniforms_vec4[11];
const vec4 ps_c11 = vec4(-1.0, -0.0, -0.5, 1.0);
const vec4 ps_c12 = vec4(-2.0, 3.0, 10.0, 0.0);
vec4 ps_r0;
vec4 ps_r1;
vec4 ps_r2;
vec4 ps_r3;
#define ps_c0 ps_uniforms_vec4[0]
#define ps_c1 ps_uniforms_vec4[1]
#define ps_c2 ps_uniforms_vec4[2]
#define ps_c3 ps_uniforms_vec4[3]
#define ps_c4 ps_uniforms_vec4[4]
#define ps_c5 ps_uniforms_vec4[5]
#define ps_c6 ps_uniforms_vec4[6]
#define ps_c7 ps_uniforms_vec4[7]
#define ps_c8 ps_uniforms_vec4[8]
#define ps_c9 ps_uniforms_vec4[9]
#define ps_c10 ps_uniforms_vec4[10]
uniform sampler2D ps_s0;
#define ps_v0 gl_TexCoord[0]
#define ps_oC0 gl_FragColor
#define ps_v1 gl_TexCoord[1]

void main()
{
	ps_r0.x = ps_c11.x;
	ps_r0.x = ps_r0.x + ps_c10.x;
	ps_r0 = ((ps_r0.x >= 0.0) ? ps_c11.xxxx : ps_c11.yyyy);
	if (any(lessThan(ps_r0.xyz, vec3(0.0)))) discard;
	ps_r0.xzw = -ps_c9.yxy + ps_v0.zxz;
	ps_r1.xyz = abs(ps_v1.xyz) * abs(ps_v1.xyz);
	ps_r1.xyz = ps_r1.xyz * ps_r1.xyz;
	ps_r1.xyw = ps_r1.xyz * abs(ps_v1.xyz);
	ps_r2.x = ps_r1.y + ps_r1.x;
	ps_r1.z = (abs(ps_v1.z) * ps_r1.z) + ps_r2.x;
	ps_r1.z = 1.0 / ps_r1.z;
	ps_r1.xyz = ps_r1.zzz * ps_r1.xyw;
	ps_r0.y = ps_v0.y;
	ps_r1.w = 1.0 / ps_c6.x;
	ps_r2.xy = -ps_r0.xy * ps_r1.ww;
	ps_r0.xw = -ps_r0.zw * ps_r1.ww;
	ps_r0.yz = -ps_r0.zy * ps_r1.ww;
	ps_r2 = texture2D(ps_s0, ps_r2.xy);
	ps_r3 = texture2D(ps_s0, ps_r0.xw);
	ps_r0 = texture2D(ps_s0, ps_r0.yz);
	ps_r0.zw = ps_r2.xy + ps_c11.zz;
	ps_r2.xy = ps_r0.zw + ps_r0.zw;
	ps_r0.zw = ps_r3.xy + ps_c11.zz;
	ps_r3.xy = ps_r0.zw + ps_r0.zw;
	ps_r0.xy = ps_r0.xy + ps_c11.zz;
	ps_r0.xy = ps_r0.xy + ps_r0.xy;
	ps_r2.z = -ps_r2.x;
	ps_r2.yz = ps_r2.yz + ps_v1.yz;
	ps_r3.z = -ps_r3.x;
	ps_r3.xz = ps_r3.zy + ps_v1.xz;
	ps_r0.z = -ps_r0.x;
	ps_r0.xy = ps_r0.zy + ps_v1.xy;
	ps_r2.x = ps_v1.x;
	ps_r3.y = ps_v1.y;
	ps_r3.xyz = ps_r1.yyy * ps_r3.xyz;
	ps_r1.xyw = (ps_r2.xyz * ps_r1.xxx) + ps_r3.xyz;
	ps_r0.z = ps_v1.z;
	ps_r0.xyz = (ps_r0.xyz * ps_r1.zzz) + ps_r1.xyw;
	ps_r0.w = clamp(ps_v1.y, 0.0, 1.0);
	ps_r1.x = 1.0 / ps_c7.x;
	ps_r1.x = clamp(ps_r0.w * ps_r1.x, 0.0, 1.0);
	ps_r1.y = (ps_r1.x * ps_c12.x) + ps_c12.y;
	ps_r1.x = ps_r1.x * ps_r1.x;
	ps_r1.x = ps_r1.x * ps_r1.y;
	ps_r2.x = mix(ps_r0.w, ps_c11.w, ps_r1.x);
	ps_r1.z = ps_c12.z;
	ps_r0.w = ps_r1.z * ps_c7.x;
	ps_r1.x = clamp(pow(abs(ps_r2.x), ps_r0.w), 0.0, 1.0);
	ps_r0.w = ps_r1.x * ps_c8.x;
	ps_r1.xyz = mix(ps_r0.xyz, ps_v1.xyz, ps_r0.www);
	ps_r0.xyz = normalize(ps_r1.xyz);
	ps_r1.xyz = ps_r0.yyy * ps_c1.xyz;
	ps_r0.xyw = (ps_r0.xxx * ps_c0.xyz) + ps_r1.xyz;
	ps_r0.xyz = (ps_r0.zzz * ps_c2.xyz) + ps_r0.xyw;
	ps_r1.xyz = normalize(ps_r0.xyz);
	ps_r0.x = dot(ps_r1.xyz, ps_c3.xyz);
	ps_r0.y = dot(ps_r1.xyz, ps_c4.xyz);
	ps_r0.z = dot(ps_r1.xyz, ps_c5.xyz);
	ps_oC0.xyz = (ps_r0.xyz * -ps_c11.zzz) + -ps_c11.zzz;
	ps_oC0.w = ps_c11.w;
}
