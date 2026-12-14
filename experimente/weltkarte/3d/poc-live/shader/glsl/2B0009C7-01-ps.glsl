#version 110
uniform vec4 ps_uniforms_vec4[7];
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
uniform sampler2D ps_s0;
uniform sampler2D ps_s1;
uniform sampler2D ps_s2;
uniform sampler2D ps_s3;
#define ps_v0 gl_TexCoord[0]
#define ps_oC0 gl_FragColor
#define ps_v1 gl_TexCoord[1]
#define ps_v2 gl_Color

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
	ps_r5 = texture2D(ps_s2, ps_r4.xy);
	ps_r4.zw = ps_r5.xy + ps_c8.xx;
	ps_r5.xy = ps_r4.zw + ps_r4.zw;
	ps_r5.z = -ps_r5.x;
	ps_r2.yz = ps_r5.yz + ps_v1.yz;
	ps_r3.xy = ps_r0.zz * -ps_r3.xy;
	ps_r0.zw = ps_r0.zz * -ps_r3.zw;
	ps_r5 = texture2D(ps_s2, ps_r3.xy);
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
	ps_r7 = texture2D(ps_s2, ps_r0.zw);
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
	ps_r2 = texture2D(ps_s0, ps_r0.zw);
	ps_r7 = texture2D(ps_s0, ps_r4.xy);
	ps_r8 = texture2D(ps_s0, ps_r3.xy);
	ps_r3 = texture2D(ps_s1, ps_r3.xy);
	ps_r1.xzw = ps_r6.yyy * ps_r3.xyz;
	ps_r3.xyz = ps_r6.yyy * ps_r8.xyz;
	ps_r3.xyz = (ps_r7.xyz * ps_r6.xxx) + ps_r3.xyz;
	ps_r2.xyz = (ps_r2.xyz * ps_r6.zzz) + ps_r3.xyz;
	ps_r3 = texture2D(ps_s1, ps_r4.xy);
	ps_r4 = texture2D(ps_s3, ps_r4.xy);
	ps_r0.y = ps_r4.y + ps_c8.x;
	ps_r0.y = (ps_r0.y * ps_c8.y) + ps_v1.y;
	ps_r0.y = (ps_r0.y * ps_r6.x) + ps_r5.y;
	ps_r1.xzw = (ps_r3.xyz * ps_r6.xxx) + ps_r1.xzw;
	ps_r3 = texture2D(ps_s1, ps_r0.zw);
	ps_r4 = texture2D(ps_s3, ps_r0.zw);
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
}
