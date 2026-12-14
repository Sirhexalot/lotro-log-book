	function setupLiveShader() {
		const gl = state.gl;
		// Port of the client terrain shader: client_general.dat, record 2B0009C7,
		// VS block 00 (@0x118b63) and PS block 01 (@0x1197fe). The arithmetic
		// bodies are the PoC's verified port (53/53 VS, 86/86 PS against the DAT
		// GLSL, poc-live/shader/terrain-client-2B0009C7.js). The atlas adds two
		// POC bridges only: the A8 layer mask as pass alpha (the engine's blend
		// state) and the live-radius alpha fade for the soft edge to the radar.
		const vertex = `#version 300 es
			precision highp float;
			precision highp int;

			layout(std140) uniform VSConstants {
				vec4 vs_uniforms_vec4[32];
				ivec4 vs_uniforms_ivec4[2];
			};

			const vec4 vs_c32 = vec4(0.0, 1.0, 0.0, 0.0);
			vec4 vs_r0;
			vec4 vs_r1;
			vec4 vs_r2;
			vec4 vs_r3;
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

			layout(location = 0) in vec3 aPos;
			layout(location = 1) in vec3 aNormal;
			layout(location = 2) in vec2 aGrid;
			uniform float uMaskFlip;

			out vec4 vColor;
			out vec4 vTex0;
			out vec4 vTex1;
			out vec2 vMaskUv;
			out vec3 vPosDisplay;
			out vec3 vNormalDisplay;

			#define vs_oPos gl_Position
			#define vs_oD0 vColor
			#define vs_oT0 vTex0
			#define vs_oT1 vTex1

			void main()
			{
				vec4 vs_v0 = vec4(aPos, 1.0);
				vec4 vs_v1 = vec4(aNormal, 0.0);
				vs_r0.x = dot(vs_v1.xyz, vs_c7.xyz);
				vs_r0.y = dot(vs_v1.xyz, vs_c8.xyz);
				vs_r0.z = dot(vs_v1.xyz, vs_c9.xyz);
				vs_r1.xyz = normalize(vs_r0.xyz);
				vs_oT1.xyz = vs_r1.xyz;
				vs_r0.x = dot(vs_v0, vs_c4);
				vs_r0.y = dot(vs_v0, vs_c5);
				vs_r0.z = dot(vs_v0, vs_c6);
				vs_r0.w = vs_c32.y;
				vs_oT0.x = dot(vs_r0, vs_c13);
				vs_oT0.yzw = vs_r0.xyz;
				vs_oPos.x = dot(vs_v0, vs_c0);
				vs_oPos.y = dot(vs_v0, vs_c1);
				vs_oPos.z = dot(vs_v0, vs_c2);
				vs_oPos.w = dot(vs_v0, vs_c3);
				vs_r0.w = 1.0 / vs_c12.x;
				vs_r2.xyz = -vs_r0.xyz + vs_c10.xyz;
				vs_r1.w = dot(vs_r2.xyz, vs_r2.xyz);
				vs_r1.w = inversesqrt(vs_r1.w);
				vs_r1.w = 1.0 / vs_r1.w;
				vs_r2.xyz = vs_c32.xxx;
				{
					int aLend = vs_i0.x + vs_i0.y;
					for (int aL = vs_i0.y; aL < aLend; aL += vs_i0.z) {
						vs_r3.xyz = -vs_r0.xyz + vs_uniforms_vec4[ARRAYBASE_24 + aL].xyz;
						vs_r2.w = dot(vs_r3.xyz, vs_r3.xyz);
						vs_r3.w = inversesqrt(vs_r2.w);
						vs_r3.xyz = vs_r3.www * vs_r3.xyz;
						vs_r3.x = dot(vs_r1.xyz, vs_r3.xyz);
						vs_r3.y = vs_r2.w * vs_uniforms_vec4[ARRAYBASE_24 + aL].w;
						vs_r3.y = vs_r3.y + vs_c32.y;
						vs_r3.y = 1.0 / vs_r3.y;
						vs_r2.w = float(vs_r2.w < vs_uniforms_vec4[ARRAYBASE_16 + aL].w);
						vs_r2.w = vs_r3.y * vs_r2.w;
						vs_r3.x = max(vs_r3.x, vs_c32.x);
						vs_r3.x = min(vs_r3.x, vs_c32.y);
						vs_r2.w = vs_r2.w * vs_r3.x;
						vs_r3.xyz = vs_r2.www * vs_uniforms_vec4[ARRAYBASE_16 + aL].xyz;
						vs_r2.xyz = vs_r2.xyz + vs_r3.xyz;
					}
				}
				vs_r0.x = dot(vs_r1.xyz, -vs_c15.xyz);
				vs_r0.x = max(vs_r0.x, vs_c32.x);
				vs_r0.x = min(vs_r0.x, vs_c32.y);
				vs_r1.xyz = vs_r2.xyz;
				for (int rep1 = 0; rep1 < vs_i1.x; rep1++) {
					vs_r1.xyz = (vs_r0.xxx * vs_c14.xyz) + vs_r1.xyz;
				}
				vs_oD0.xyz = vs_r1.xyz;
				vs_oD0.w = 1.0;
				vs_r0.x = vs_r1.w + -vs_c11.x;
				vs_r0.x = vs_r0.w * vs_r0.x;
				vs_r0.x = max(vs_r0.x, vs_c32.x);
				vs_oT1.w = min(vs_r0.x, vs_c32.y);

				// POC: the layer mask coordinate; the client passes it through its
				// own blend state, not through this shader.
				vMaskUv = vec2(aGrid.x, mix(aGrid.y, 1.0 - aGrid.y, uMaskFlip));
				// POC: display-space position/normal for the atlas's own shadow map.
				vPosDisplay = aPos;
				vNormalDisplay = aNormal;
			}
		`;
		const fragment = `#version 300 es
			precision highp float;

			layout(std140) uniform PSConstants {
				vec4 ps_uniforms_vec4[7];
			};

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

			uniform sampler2D Sampler_ColorAndGloss;
			uniform sampler2D Sampler_ColorAndGloss2;
			uniform sampler2D Sampler_TSNormal;
			uniform sampler2D Sampler_TSNormal2;
			uniform sampler2D Sampler_OpacityAlpha;
			uniform mat2 uMaterialRotation;
			uniform mat2 uOverlayRotation;

			uniform highp sampler2D uShadowNear;
			uniform highp sampler2D uShadowFar;
			uniform mat4 uShadowNearMat;
			uniform mat4 uShadowFarMat;
			uniform vec4 uShadowParams;
			uniform vec3 uShadowCenter;
			uniform float uShadowOn;
			uniform vec2 uLiveCenter;
			uniform float uLiveRadius;

			#define ps_s0 Sampler_ColorAndGloss
			#define ps_s1 Sampler_ColorAndGloss2
			#define ps_s2 Sampler_TSNormal
			#define ps_s3 Sampler_TSNormal2

			in vec4 vTex0;
			in vec4 vTex1;
			in vec4 vColor;
			in vec2 vMaskUv;
			in vec3 vPosDisplay;
			in vec3 vNormalDisplay;
			out vec4 o;

			const vec2 SHADOW_STEP = vec2(1.0 / 2048.0);
			float shadowTap(highp sampler2D map, mat4 matrix, vec3 p, vec3 n, float texel) {
				vec4 lp = matrix * vec4(p + n * texel * 1.5, 1.0);
				vec3 s = lp.xyz * 0.5 + 0.5;
				if (s.x < 0.0 || s.x > 1.0 || s.y < 0.0 || s.y > 1.0 || s.z > 1.0) return 1.0;
				float bias = 0.0005;
				float sum = 0.0;
				for (int i = -1; i <= 1; i += 1) {
					for (int j = -1; j <= 1; j += 1) {
						float d = texture(map, s.xy + vec2(float(i), float(j)) * SHADOW_STEP).r;
						sum += d + bias >= s.z ? 1.0 : 0.0;
					}
				}
				return sum / 9.0;
			}
			float shadowFactor(vec3 p, vec3 n) {
				if (uShadowOn < 0.5) return 1.0;
				float near = shadowTap(uShadowNear, uShadowNearMat, p, n, uShadowParams.z);
				float far = shadowTap(uShadowFar, uShadowFarMat, p, n, uShadowParams.w);
				float d = distance(p.xz, uShadowCenter.xz);
				return mix(near, far, smoothstep(uShadowParams.x * 0.32, uShadowParams.x * 0.48, d));
			}

			// POC: the signed material rotation at the sampler boundary (the readable
			// PS 01 has no rotation slot; the material table stores it).
			vec4 pocNormal(sampler2D source, mat2 rotation, vec2 uv) {
				vec4 sampleValue = texture(source, rotation * uv);
				sampleValue.xy = transpose(rotation) * (sampleValue.xy - 0.5) + 0.5;
				return sampleValue;
			}

			// POC: the client's per-vertex light receives the atlas shadow here.
			vec4 pocVertexLight() {
				if (uShadowOn < 0.5) return vColor;
				return vec4(vColor.rgb * shadowFactor(vPosDisplay, normalize(vNormalDisplay)), vColor.a);
			}

			#define ps_v0 vTex0
			#define ps_oC0 o
			#define ps_v1 vTex1
			#define ps_v2 pocVertexLight()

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
				ps_r5 = pocNormal(ps_s2, uMaterialRotation, ps_r4.xy);
				ps_r4.zw = ps_r5.xy + ps_c8.xx;
				ps_r5.xy = ps_r4.zw + ps_r4.zw;
				ps_r5.z = -ps_r5.x;
				ps_r2.yz = ps_r5.yz + ps_v1.yz;
				ps_r3.xy = ps_r0.zz * -ps_r3.xy;
				ps_r0.zw = ps_r0.zz * -ps_r3.zw;
				ps_r5 = pocNormal(ps_s2, uMaterialRotation, ps_r3.xy);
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
				ps_r7 = pocNormal(ps_s2, uMaterialRotation, ps_r0.zw);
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
				ps_r2 = texture(ps_s0, uMaterialRotation * ps_r0.zw);
				ps_r7 = texture(ps_s0, uMaterialRotation * ps_r4.xy);
				ps_r8 = texture(ps_s0, uMaterialRotation * ps_r3.xy);
				ps_r3 = texture(ps_s1, ps_r3.xy);
				ps_r1.xzw = ps_r6.yyy * ps_r3.xyz;
				ps_r3.xyz = ps_r6.yyy * ps_r8.xyz;
				ps_r3.xyz = (ps_r7.xyz * ps_r6.xxx) + ps_r3.xyz;
				ps_r2.xyz = (ps_r2.xyz * ps_r6.zzz) + ps_r3.xyz;
				ps_r3 = texture(ps_s1, ps_r4.xy);
				ps_r4 = pocNormal(ps_s3, uOverlayRotation, ps_r4.xy);
				ps_r0.y = ps_r4.y + ps_c8.x;
				ps_r0.y = (ps_r0.y * ps_c8.y) + ps_v1.y;
				ps_r0.y = (ps_r0.y * ps_r6.x) + ps_r5.y;
				ps_r1.xzw = (ps_r3.xyz * ps_r6.xxx) + ps_r1.xzw;
				ps_r3 = texture(ps_s1, ps_r0.zw);
				ps_r4 = pocNormal(ps_s3, uOverlayRotation, ps_r0.zw);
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
				// POC: the engine's blend state supplies the layer coverage; here it
				// is the A8 mask, faded out at the live radius for the soft edge.
				ps_oC0.w = texture(Sampler_OpacityAlpha, vMaskUv).r;
				ps_oC0.w *= 1.0 - smoothstep(uLiveRadius - 1.2, uLiveRadius,
					distance(vPosDisplay.xz, uLiveCenter));
			}
		`;
		const program = sceneProgram(vertex, fragment);
		if (!program) return false;
		state.liveProgram = program;

		const vsIndex = gl.getUniformBlockIndex(program, 'VSConstants');
		const psIndex = gl.getUniformBlockIndex(program, 'PSConstants');
		if (vsIndex === gl.INVALID_INDEX || psIndex === gl.INVALID_INDEX) {
			console.error('Live-Shader: Uniform-Bloecke fehlen');
			return false;
		}
		gl.uniformBlockBinding(program, vsIndex, 0);
		gl.uniformBlockBinding(program, psIndex, 1);
		state.liveVsUbo = gl.createBuffer();
		gl.bindBuffer(gl.UNIFORM_BUFFER, state.liveVsUbo);
		gl.bufferData(gl.UNIFORM_BUFFER, 32 * 16 + 2 * 16, gl.DYNAMIC_DRAW);
		state.livePsUbo = gl.createBuffer();
		gl.bindBuffer(gl.UNIFORM_BUFFER, state.livePsUbo);
		gl.bufferData(gl.UNIFORM_BUFFER, 7 * 16, gl.DYNAMIC_DRAW);
		state.liveVsBuffer = new ArrayBuffer(32 * 16 + 2 * 16);
		state.liveVsData = new Float32Array(state.liveVsBuffer, 0, 128);
		state.liveVsInt = new Int32Array(state.liveVsBuffer, 128 * 4, 8);
		state.livePsData = new Float32Array(28);

		state.liveLoc = {
			s0: gl.getUniformLocation(program, 'Sampler_ColorAndGloss'),
			s1: gl.getUniformLocation(program, 'Sampler_ColorAndGloss2'),
			s2: gl.getUniformLocation(program, 'Sampler_TSNormal'),
			s3: gl.getUniformLocation(program, 'Sampler_TSNormal2'),
			mask: gl.getUniformLocation(program, 'Sampler_OpacityAlpha'),
			rot: gl.getUniformLocation(program, 'uMaterialRotation'),
			orot: gl.getUniformLocation(program, 'uOverlayRotation'),
			maskFlip: gl.getUniformLocation(program, 'uMaskFlip'),
			shadowNear: gl.getUniformLocation(program, 'uShadowNear'),
			shadowFar: gl.getUniformLocation(program, 'uShadowFar'),
			shadowNearMat: gl.getUniformLocation(program, 'uShadowNearMat'),
			shadowFarMat: gl.getUniformLocation(program, 'uShadowFarMat'),
			shadowParams: gl.getUniformLocation(program, 'uShadowParams'),
			shadowCenter: gl.getUniformLocation(program, 'uShadowCenter'),
			shadowOn: gl.getUniformLocation(program, 'uShadowOn'),
			center: gl.getUniformLocation(program, 'uLiveCenter'),
			radius: gl.getUniformLocation(program, 'uLiveRadius'),
		};

		// Depth pre-pass: the radar terrain is a coarser mesh, so its depth would
		// win over the finer live surface in concave ground. The live geometry
		// writes its own nearest depth first (depth test off, far to near).
		const depthVs = `#version 300 es
			layout(location = 0) in vec3 aPos;
			uniform mat4 uVP;
			void main() { gl_Position = uVP * vec4(aPos, 1.0); }`;
		const depthFs = `#version 300 es
			precision highp float;
			out vec4 o;
			void main() { o = vec4(0.0); }`;
		state.liveDepthProgram = sceneProgram(depthVs, depthFs);
		if (!state.liveDepthProgram) return false;
		state.liveDepthLoc = { vp: gl.getUniformLocation(state.liveDepthProgram, 'uVP') };

		state.liveFlatNormal = makeFlatNormalTexture();
		state.liveWhite = makeWhiteTexture();
		return true;
	}

	function makeFlatNormalTexture() {
		const gl = state.gl;
		const texture = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D, texture);
		gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE,
			new Uint8Array([128, 128, 255, 255]));
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
		return texture;
	}

	function makeWhiteTexture() {
		const gl = state.gl;
		const texture = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D, texture);
		gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE,
			new Uint8Array([255, 255, 255, 255]));
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
		return texture;
	}
