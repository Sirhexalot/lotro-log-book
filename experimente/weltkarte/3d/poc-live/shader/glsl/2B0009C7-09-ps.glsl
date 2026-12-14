#version 110
uniform vec4 ps_uniforms_vec4[15];
const vec4 ps_c15 = vec4(-0.5, -2.0, 3.0, 1.0);
const vec4 ps_c16 = vec4(10.0, 0.0, 0.0, 0.0);
vec4 ps_r0;
vec4 ps_r1;
vec4 ps_r2;
vec4 ps_r3;
vec4 ps_r4;
vec4 ps_r5;
vec4 ps_r6;
vec4 ps_r7;
vec4 ps_r8;
vec4 ps_r9;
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
#define ps_c11 ps_uniforms_vec4[11]
#define ps_c12 ps_uniforms_vec4[12]
#define ps_c13 ps_uniforms_vec4[13]
#define ps_c14 ps_uniforms_vec4[14]
uniform sampler2D ps_s0;
uniform sampler2D ps_s1;
uniform sampler2D ps_s2;
uniform sampler2D ps_s3;
#define ps_v0 gl_TexCoord[0]
#define ps_oC0 gl_FragColor
#define ps_v1 gl_TexCoord[1]
#define ps_v2 gl_TexCoord[4]
#define ps_v3 gl_TexCoord[5]
#define ps_v4 gl_Color

void main()
{
	ps_r0 = ps_v0.xxxx;
	if (any(lessThan(ps_r0.xyz, vec3(0.0)))) discard;
	ps_r0.x = clamp(ps_v3.y, 0.0, 1.0);
	ps_r0.y = 1.0 / ps_c4.x;
	ps_r0.x = clamp(ps_r0.y * ps_r0.x, 0.0, 1.0);
	ps_r0.z = (ps_r0.x * ps_c15.y) + ps_c15.z;
	ps_r0.x = ps_r0.x * ps_r0.x;
	ps_r0.x = ps_r0.x * ps_r0.z;
	ps_r1.z = ps_v3.z;
	ps_r2.x = ps_v3.x;
	ps_r3.xyz = -ps_c8.xyx + ps_v2.xzx;
	ps_r3.w = ps_v2.y;
	ps_r0.z = 1.0 / ps_c3.x;
	ps_r4.xy = ps_r0.zz * -ps_r3.yw;
	ps_r5 = texture2D(ps_s2, ps_r4.xy);
	ps_r4.zw = ps_r5.xy + ps_c15.xx;
	ps_r5.xy = ps_r4.zw + ps_r4.zw;
	ps_r5.z = -ps_r5.x;
	ps_r2.yz = ps_r5.yz + ps_v3.yz;
	ps_r3.xy = ps_r0.zz * -ps_r3.xy;
	ps_r0.zw = ps_r0.zz * -ps_r3.zw;
	ps_r5 = texture2D(ps_s2, ps_r3.xy);
	ps_r3.zw = ps_r5.xy + ps_c15.xx;
	ps_r5.xy = ps_r3.zw + ps_r3.zw;
	ps_r5.z = -ps_r5.x;
	ps_r5.xz = ps_r5.zy + ps_v3.xz;
	ps_r5.y = ps_v3.y;
	ps_r6.xyz = abs(ps_v3.xyz) * abs(ps_v3.xyz);
	ps_r6.xyz = ps_r6.xyz * ps_r6.xyz;
	ps_r6.xyw = ps_r6.xyz * abs(ps_v3.xyz);
	ps_r1.w = ps_r6.y + ps_r6.x;
	ps_r1.w = (abs(ps_v3.z) * ps_r6.z) + ps_r1.w;
	ps_r1.w = 1.0 / ps_r1.w;
	ps_r6.xyz = ps_r1.www * ps_r6.xyw;
	ps_r5.xyz = ps_r5.xyz * ps_r6.yyy;
	ps_r2.xyz = (ps_r2.xyz * ps_r6.xxx) + ps_r5.xyz;
	ps_r5 = texture2D(ps_s2, ps_r0.zw);
	ps_r3.zw = ps_r5.xy + ps_c15.xx;
	ps_r5.xy = ps_r3.zw + ps_r3.zw;
	ps_r5.z = -ps_r5.x;
	ps_r1.xy = ps_r5.zy + ps_v3.xy;
	ps_r1.xyz = (ps_r1.xyz * ps_r6.zzz) + ps_r2.xyz;
	ps_r1.w = dot(ps_r1.xyz, ps_r1.xyz);
	ps_r1.w = inversesqrt(ps_r1.w);
	ps_r1.w = clamp(ps_r1.w * ps_r1.y, 0.0, 1.0);
	ps_r2.x = mix(ps_r1.w, ps_c15.w, ps_r0.x);
	ps_r0.x = ps_c4.x;
	ps_r0.x = ps_r0.x * ps_c16.x;
	ps_r1.w = clamp(pow(abs(ps_r2.x), ps_r0.x), 0.0, 1.0);
	ps_r0.x = ps_r1.w * ps_c5.x;
	ps_r0.x = clamp(ps_r0.y * ps_r0.x, 0.0, 1.0);
	ps_r0.y = (ps_r0.x * ps_c15.y) + ps_c15.z;
	ps_r0.x = ps_r0.x * ps_r0.x;
	ps_r0.x = ps_r0.x * ps_r0.y;
	ps_r0.x = ps_r0.x * ps_c5.x;
	ps_r2 = texture2D(ps_s0, ps_r0.zw);
	ps_r5 = texture2D(ps_s0, ps_r4.xy);
	ps_r7 = texture2D(ps_s0, ps_r3.xy);
	ps_r7 = ps_r6.yyyy * ps_r7;
	ps_r5 = (ps_r5 * ps_r6.xxxx) + ps_r7;
	ps_r2 = (ps_r2 * ps_r6.zzzz) + ps_r5;
	ps_r5 = texture2D(ps_s1, ps_r0.zw);
	ps_r7 = texture2D(ps_s3, ps_r0.zw);
	ps_r0.yz = ps_r7.xy + ps_c15.xx;
	ps_r7.xy = ps_r0.yz + ps_r0.yz;
	ps_r8 = texture2D(ps_s1, ps_r4.xy);
	ps_r4 = texture2D(ps_s3, ps_r4.xy);
	ps_r0.yz = ps_r4.xy + ps_c15.xx;
	ps_r4.xy = ps_r0.yz + ps_r0.yz;
	ps_r9 = texture2D(ps_s1, ps_r3.xy);
	ps_r3 = texture2D(ps_s3, ps_r3.xy);
	ps_r0.yz = ps_r3.xy + ps_c15.xx;
	ps_r3.xy = ps_r0.yz + ps_r0.yz;
	ps_r9 = ps_r6.yyyy * ps_r9;
	ps_r8 = (ps_r8 * ps_r6.xxxx) + ps_r9;
	ps_r5 = (ps_r5 * ps_r6.zzzz) + ps_r8;
	ps_r8 = mix(ps_r2, ps_r5, ps_r0.xxxx);
	ps_r4.z = -ps_r4.x;
	ps_r2.yz = ps_r4.yz + ps_v3.yz;
	ps_r3.z = -ps_r3.x;
	ps_r3.xz = ps_r3.zy + ps_v3.xz;
	ps_r3.y = ps_v3.y;
	ps_r0.yzw = ps_r6.yyy * ps_r3.xyz;
	ps_r2.x = ps_v3.x;
	ps_r0.yzw = (ps_r2.xyz * ps_r6.xxx) + ps_r0.yzw;
	ps_r7.z = -ps_r7.x;
	ps_r2.xy = ps_r7.zy + ps_v3.xy;
	ps_r2.z = ps_v3.z;
	ps_r0.yzw = (ps_r2.xyz * ps_r6.zzz) + ps_r0.yzw;
	ps_r2.xyz = mix(ps_r1.xyz, ps_r0.yzw, ps_r0.xxx);
	ps_r0.xyz = ps_c9.xyz;
	ps_r0.xyz = clamp((ps_r2.yyy * ps_c14.xyz) + ps_r0.xyz, vec3(0.0), vec3(1.0));
	ps_r0.xyz = ps_r0.xyz + ps_v4.xyz;
	ps_r1.xyz = ps_c11.xyz;
	ps_r3.x = dot(ps_r1.xyz, ps_c0.xyz);
	ps_r3.y = dot(ps_r1.xyz, ps_c1.xyz);
	ps_r3.z = dot(ps_r1.xyz, ps_c2.xyz);
	ps_r1.xyz = normalize(ps_r3.xyz);
	ps_r0.w = clamp(dot(ps_r2.xyz, ps_r1.xyz), 0.0, 1.0);
	ps_r0.xyz = (ps_r0.www * ps_c12.xyz) + ps_r0.xyz;
	ps_r0.xyz = ps_r8.xyz * ps_r0.xyz;
	ps_r0.xyz = ps_r0.xyz + ps_r0.xyz;
	ps_r3.xyz = ps_c6.xyz + -ps_v2.xyz;
	ps_r0.w = dot(ps_r3.xyz, ps_r3.xyz);
	ps_r0.w = inversesqrt(ps_r0.w);
	ps_r1.xyz = (ps_r3.xyz * ps_r0.www) + ps_r1.xyz;
	ps_r3.xyz = normalize(ps_r1.xyz);
	ps_r0.w = clamp(dot(ps_r2.xyz, ps_r3.xyz), 0.0, 1.0);
	ps_r1.x = pow(abs(ps_r0.w), ps_c10.x);
	ps_r0.w = ps_r8.w * ps_r1.x;
	ps_r0.xyz = (ps_r0.www * ps_c13.xyz) + ps_r0.xyz;
	ps_r1.xyz = -ps_r0.xyz + ps_c7.xyz;
	ps_oC0.xyz = (ps_v1.www * ps_r1.xyz) + ps_r0.xyz;
	ps_oC0.w = ps_c9.w;
}
