	// The live shader works in a world frame where 1 unit = 200 game units on
	// every axis (the horizontal atlas unit). The display height uses a separate
	// vertical scale, so Y is converted here; x and z stay. z is negated so the
	// client's north-positive world matches the atlas (north = -z).
	function liveTransform() {
		const live = state.live;
		if (!live) return null;
		if (!live.frame) {
			const v = vertical();
			const sy = 320 / (65535 * v);
			live.frame = { sy, ty: 2880 / 65535, sz: -1 };
		}
		return live.frame;
	}

	function liveWorld(p) {
		const f = liveTransform();
		return [p[0], f.sy * p[1] + f.ty, f.sz * p[2]];
	}

	function liveRotation(radians) {
		const c = Math.cos(radians);
		const s = Math.sin(radians);
		return [c, s, -s, c];
	}

	function liveSetupConstants(live) {
		if (live.constants) return;
		const f = liveTransform();
		const fogColor = [97 / 255, 118 / 255, 138 / 255];
		const ambient = [0.20 * 226 / 255, 0.20 * 230 / 255, 0.20 * 240 / 255];
		const dir = normalize(LIGHT_DIR);
		const lightW = normalize([dir[0], f.sy * dir[1], f.sz * dir[2]]);
		live.constants = {
			fogColor,
			ambient,
			// Client profile 0x1A000000 (Bree fair weather): 300 / 2500 game
			// units; the shader frame is game/200.
			fogNear: 300 / 200,
			fogRange: 2500 / 200,
			sunColor: [0.55, 0.55, 0.55],
			// The VS reads dot(N, -c15), so c15 is the direction away from the sun.
			lightW: [-lightW[0], -lightW[1], -lightW[2]],
			edge: 0.80,
			opacity: 0,
		};
	}

	function fillLiveVS(live, mvp, eyeW) {
		const gl = state.gl;
		const f = state.liveVsData;
		const i = state.liveVsInt;
		const c = live.constants;
		const fr = live.frame;
		// Model-to-clip rows (display -> clip).
		for (let r = 0; r < 4; r += 1) {
			f[r * 4] = mvp[r];
			f[r * 4 + 1] = mvp[4 + r];
			f[r * 4 + 2] = mvp[8 + r];
			f[r * 4 + 3] = mvp[12 + r];
		}
		// Model-to-world: display -> game/200 (Y scaled, z negated).
		f[16] = 1; f[17] = 0; f[18] = 0; f[19] = 0;
		f[20] = 0; f[21] = fr.sy; f[22] = 0; f[23] = fr.ty;
		f[24] = 0; f[25] = 0; f[26] = fr.sz; f[27] = 0;
		// Normal transform (inverse transpose); the VS normalizes.
		f[28] = 1; f[29] = 0; f[30] = 0; f[31] = 0;
		f[32] = 0; f[33] = 1 / fr.sy; f[34] = 0; f[35] = 0;
		f[36] = 0; f[37] = 0; f[38] = 1 / fr.sz; f[39] = 0;
		f[40] = eyeW[0]; f[41] = eyeW[1]; f[42] = eyeW[2]; f[43] = 1;
		f[44] = c.fogNear; f[45] = 0; f[46] = 0; f[47] = 0;
		f[48] = c.fogRange; f[49] = 0; f[50] = 0; f[51] = 0;
		f[52] = 0; f[53] = 0; f[54] = 0; f[55] = 1;
		f[56] = c.sunColor[0]; f[57] = c.sunColor[1]; f[58] = c.sunColor[2]; f[59] = 0;
		f[60] = c.lightW[0]; f[61] = c.lightW[1]; f[62] = c.lightW[2]; f[63] = 0;
		for (let k = 64; k < 128; k += 1) f[k] = 0;
		i[0] = 0; i[1] = 0; i[2] = 1; i[3] = 0;
		i[4] = 1; i[5] = 0; i[6] = 0; i[7] = 0;
		gl.bindBuffer(gl.UNIFORM_BUFFER, state.liveVsUbo);
		gl.bufferSubData(gl.UNIFORM_BUFFER, 0, state.liveVsBuffer);
	}

	function fillLivePS(live, layer) {
		const gl = state.gl;
		const f = state.livePsData;
		const c = live.constants;
		f[0] = layer.scale; f[1] = 0; f[2] = 0; f[3] = 0;
		f[4] = c.edge; f[5] = 0; f[6] = 0; f[7] = 0;
		f[8] = c.opacity; f[9] = 0; f[10] = 0; f[11] = 0;
		f[12] = c.fogColor[0]; f[13] = c.fogColor[1]; f[14] = c.fogColor[2]; f[15] = 0;
		f[16] = 0; f[17] = 0; f[18] = 0; f[19] = 0;
		f[20] = c.ambient[0]; f[21] = c.ambient[1]; f[22] = c.ambient[2]; f[23] = 0;
		f[24] = 0; f[25] = 0; f[26] = 0; f[27] = 0;
		gl.bindBuffer(gl.UNIFORM_BUFFER, state.livePsUbo);
		gl.bufferSubData(gl.UNIFORM_BUFFER, 0, f);
	}

	function renderLive(planes, mvp, eyePos) {
		const live = state.live;
		if (!state.liveOn || !live?.manifest || !live.blocks.size || !state.liveProgram) return;
		const gl = state.gl;
		const loc = state.liveLoc;
		liveSetupConstants(live);
		const eyeW = liveWorld(eyePos);
		fillLiveVS(live, mvp, eyeW);

		const radius = liveRadius();
		const blocks = [];
		for (const entry of live.blocks.values()) {
			const d = Math.hypot(entry.x - cam.x, entry.z - cam.z);
			entry.dist = d;
			if (d > radius + 2) continue;
			if (!inFrustum(planes, entry.minX, entry.minY, entry.minZ,
				entry.maxX, entry.maxY, entry.maxZ)) continue;
			blocks.push(entry);
		}
		if (!blocks.length) return;

		// Depth pre-pass: far to near, depth test off, so the nearest live surface
		// owns the depth. This replaces the radar terrain's coarser depth and
		// stops it poking through the live ground.
		blocks.sort((a, b) => b.dist - a.dist);
		gl.useProgram(state.liveDepthProgram);
		gl.uniformMatrix4fv(state.liveDepthLoc.vp, false, mvp);
		gl.colorMask(false, false, false, false);
		gl.depthMask(true);
		gl.disable(gl.BLEND);
		gl.disable(gl.DEPTH_TEST);
		gl.enable(gl.POLYGON_OFFSET_FILL);
		gl.polygonOffset(0, 0);
		for (const entry of blocks) {
			gl.bindVertexArray(entry.vao);
			gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, entry.ibo);
			gl.drawElements(gl.TRIANGLES, entry.indexCount, gl.UNSIGNED_SHORT, 0);
		}
		gl.disable(gl.POLYGON_OFFSET_FILL);
		gl.colorMask(true, true, true, true);
		gl.enable(gl.DEPTH_TEST);
		gl.depthFunc(gl.LEQUAL);

		gl.useProgram(state.liveProgram);
		gl.bindBufferBase(gl.UNIFORM_BUFFER, 0, state.liveVsUbo);
		gl.bindBufferBase(gl.UNIFORM_BUFFER, 1, state.livePsUbo);
		gl.uniform1i(loc.s0, 0);
		gl.uniform1i(loc.s1, 1);
		gl.uniform1i(loc.s2, 2);
		gl.uniform1i(loc.s3, 3);
		gl.uniform1i(loc.mask, 4);
		gl.uniform1i(loc.shadowNear, 6);
		gl.uniform1i(loc.shadowFar, 7);
		gl.uniform1f(loc.maskFlip, 0);
		gl.uniformMatrix2fv(loc.orot, false, liveRotation(0));
		gl.uniform2f(loc.center, cam.x, cam.z);
		gl.uniform1f(loc.radius, radius);
		const s = state.shadow;
		const active = s.on && s.ready && s.maps.length > 0 && state.objekte.layerMask !== 0;
		const near = s.maps[0];
		const far = s.count > 1 ? (s.maps[1] || s.maps[0]) : s.maps[0];
		gl.activeTexture(gl.TEXTURE6);
		gl.bindTexture(gl.TEXTURE_2D, active ? near.texture : null);
		gl.activeTexture(gl.TEXTURE7);
		gl.bindTexture(gl.TEXTURE_2D, active ? far.texture : null);
		const nearSpec = s.count > 1 ? s.cascades[0] : s.cascades[1];
		const farSpec = s.cascades[1];
		gl.uniformMatrix4fv(loc.shadowNearMat, false, s.matrices[0]);
		gl.uniformMatrix4fv(loc.shadowFarMat, false, s.count > 1 ? s.matrices[1] : s.matrices[0]);
		gl.uniform4f(loc.shadowParams, nearSpec.extent, farSpec.extent,
			nearSpec.extent / s.size, farSpec.extent / s.size);
		gl.uniform3fv(loc.shadowCenter, s.centers[0] || [0, 0, 0]);
		gl.uniform1f(loc.shadowOn, active ? 1 : 0);

		gl.enable(gl.BLEND);
		gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
		gl.depthMask(false);
		live.draws = 0;
		live.layers = 0;
		for (const entry of blocks) {
			gl.bindVertexArray(entry.vao);
			gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, entry.ibo);
			for (const layer of entry.layers) {
				if (!layer.tex) continue;
				if (state.liveFilterM != null && layer.m !== state.liveFilterM) continue;
				fillLivePS(live, layer);
				gl.activeTexture(gl.TEXTURE0);
				gl.bindTexture(gl.TEXTURE_2D, layer.tex);
				gl.activeTexture(gl.TEXTURE1);
				gl.bindTexture(gl.TEXTURE_2D, layer.tex);
				gl.activeTexture(gl.TEXTURE2);
				gl.bindTexture(gl.TEXTURE_2D, layer.normal || state.liveFlatNormal);
				gl.activeTexture(gl.TEXTURE3);
				gl.bindTexture(gl.TEXTURE_2D, state.liveFlatNormal);
				gl.activeTexture(gl.TEXTURE4);
				gl.bindTexture(gl.TEXTURE_2D, layer.mask || state.liveWhite);
				gl.uniformMatrix2fv(loc.rot, false, liveRotation(layer.rot));
				gl.drawElements(gl.TRIANGLES, layer.c, gl.UNSIGNED_SHORT, layer.s * 2);
				live.draws += 1;
				live.layers += layer.c / 3;
			}
		}
		gl.bindVertexArray(null);
		gl.disable(gl.BLEND);
		gl.depthMask(true);
		gl.depthFunc(gl.LESS);
		if (!live.firstFrameMs) live.firstFrameMs = performance.now() - live.startedAt;
	}
