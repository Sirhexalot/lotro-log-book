/* Bree relief and 3D prototype. Plain DOM plus WebGL2, no external library. */
(() => {
	'use strict';

	const state = {
		meta: null,
		markers: null,
		heights: null,
		all: [],
		mode: 'relief',
		image: 'relief',
		exagg: 2,
		showLandmarks: true,
		showGivers: true,
		webgl: null,
		object: null,
		objectVisible: true,
		occludeMarkers: true,
	};
	const el = {};
	const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
	const $ = (id) => document.getElementById(id);

	function fail(message) {
		const box = state.mode === '3d' ? el.leer3d : el.leer2d;
		box.textContent = message;
		box.hidden = false;
		el.lade.hidden = true;
		console.error(message);
	}

	async function boot() {
		el.buehne2d = $('buehne2d');
		el.welt2d = $('welt2d');
		el.bild2d = $('bild2d');
		el.marker2d = $('marker2d');
		el.buehne3d = $('buehne3d');
		el.szene = $('szene');
		el.marker3d = $('marker3d');
		el.leer2d = $('leer2d');
		el.leer3d = $('leer3d');
		el.lade = $('lade');
		el.status = $('status');
		el.untertitel = $('untertitel');
		el.titel = $('titel');

		let meta, markers;
		let heightBuffer = null;
		try {
			const metaResponse = await fetch('meta.json');
			if (!metaResponse.ok) throw new Error('meta.json: ' + metaResponse.status);
			meta = await metaResponse.json();
			const markerResponse = await fetch('markers.json');
			if (!markerResponse.ok) throw new Error('markers.json: ' + markerResponse.status);
			markers = await markerResponse.json();
			if ((meta.modes || ['relief', '3d']).includes('3d')) {
				const heightResponse = await fetch('height.bin');
				if (!heightResponse.ok) throw new Error('height.bin: ' + heightResponse.status);
				heightBuffer = await heightResponse.arrayBuffer();
				try {
					const objectMeta = await fetch('object.json');
					if (objectMeta.ok) {
						const om = await objectMeta.json();
						const objectBuffer = await fetch('object.bin');
						if (objectBuffer.ok) state.object = { meta: om, buffer: await objectBuffer.arrayBuffer() };
					}
				} catch (_) { state.object = null; }
			}
		} catch (error) {
			fail('Daten konnten nicht geladen werden: ' + error.message);
			return;
		}
		state.meta = meta;
		state.markers = markers;
		if (heightBuffer) state.heights = new Float32Array(heightBuffer);
		const modes = meta.modes || ['relief', '3d'];
		const name = meta.name || 'Bree';
		const has3d = modes.includes('3d');
		document.title = name + (has3d ? ' — Relief & 3D (Prototyp)' : ' — Relief (Prototyp)');
		el.titel.textContent = name + (has3d ? ' — Relief & 3D' : ' — Relief');
		el.untertitel.textContent = 'Prototyp · Blöcke ' + meta.blocks.x0 + '–' + meta.blocks.x1 + ' / ' + meta.blocks.y0 + '–' + meta.blocks.y1;
		const labels = meta.layerLabels || ['Landmarken', 'Questgeber'];
		for (const id of ['label-a', 'label-a3d']) $(id).textContent = labels[0];
		for (const id of ['label-b', 'label-b3d']) $(id).textContent = labels[1];
		const on = meta.markersOn !== false;
		state.showLandmarks = on;
		state.showGivers = on;
		for (const id of ['landmarken', 'landmarken3d', 'geber', 'geber3d']) $(id).checked = on;
		applyVisibility();
		el.bild2d.src = 'relief.webp';
		buildMarkers();
		setup2d();
		if (has3d) {
			const ok = setup3d();
			if (!ok) {
				const tab = document.querySelector('[data-modus="3d"]');
				tab.disabled = true;
				tab.title = 'WebGL2 ist nicht verfügbar.';
			}
		} else {
			document.querySelector('[data-modus="3d"]').hidden = true;
			document.querySelector('[data-fuer="3d"]').hidden = true;
		}
		if (!state.object) {
			const box = $('objekt');
			box.checked = false;
			box.disabled = true;
		}
		el.lade.hidden = true;
		$('mk-zu').addEventListener('click', schliesseMarker);
		document.addEventListener('keydown', (event) => {
			if (event.key === 'Escape') schliesseMarker();
		});
		document.addEventListener('pointerdown', (event) => {
			const target = event.target;
			if (target && target.closest && (target.closest('#marker-karte') || target.closest('.marker'))) return;
			schliesseMarker();
		});
		window.addEventListener('resize', schliesseMarker);
		setupGebieteAuswahl();
		setMode('relief');
		updateStatus();
	}

	function buildMarkers() {
		const meta = state.meta;
		const list = [];
		for (const item of state.markers.landmarks) list.push(Object.assign({}, item, { kind: 'landmark' }));
		for (const item of state.markers.givers) list.push(Object.assign({}, item, { kind: 'giver' }));
		for (const item of list) {
			item.mx = (item.lon - meta.frame.west) / (meta.frame.east - meta.frame.west);
			item.mz = (meta.frame.north - item.lat) / (meta.frame.north - meta.frame.south);
			item.el2d = markerElement(item);
			item.el3d = markerElement(item);
			item.el2d.addEventListener('click', (event) => {
				event.stopPropagation();
				zeigeMarker(item, item.el2d);
			});
			el.marker2d.appendChild(item.el2d);
			el.marker3d.appendChild(item.el3d);
		}
		state.all = list;
	}

	function markerElement(item) {
		const node = document.createElement('div');
		node.className = 'marker ' + item.kind + (item.feature ? ' feature' : '');
		const dot = document.createElement('span');
		dot.className = 'dot';
		const label = document.createElement('span');
		label.className = 'label';
		label.textContent = item.name;
		node.append(dot, label);
		const place = item.ort ? ' · ' + item.ort : '';
		node.title = item.kind === 'giver' ? item.name + place : item.name;
		return node;
	}

	function zeigeMarker(item, node) {
		$('mk-typ').textContent = item.kind === 'giver' ? 'Questgeber' : 'Landmarke';
		$('mk-name').textContent = item.name;
		const ort = $('mk-ort');
		ort.textContent = item.ort || '';
		ort.hidden = !item.ort;
		$('mk-link').href = 'https://llb.sirhexalot.de/de/'
			+ (item.kind === 'giver' ? 'auftraggeber/' : 'landmarke/') + item.id + '/';
		const karte = $('marker-karte');
		karte.hidden = false;
		const rect = node.getBoundingClientRect();
		const box = karte.getBoundingClientRect();
		let left = rect.left + rect.width / 2 - box.width / 2;
		let top = rect.bottom + 10;
		if (top + box.height > window.innerHeight - 8) top = rect.top - box.height - 10;
		karte.style.left = clamp(left, 8, window.innerWidth - box.width - 8) + 'px';
		karte.style.top = clamp(top, 8, window.innerHeight - box.height - 8) + 'px';
	}

	function schliesseMarker() {
		$('marker-karte').hidden = true;
	}

	// Region → Gebiet → Untergebiet. The catalogue lives at the atlas root;
	// a single-area server has no ../gebiete.json and keeps the bar hidden.
	async function setupGebieteAuswahl() {
		const slug = location.pathname.split('/').filter(Boolean)[0] || '';
		if (!slug || slug === 'viewer.html') return;
		let daten;
		try {
			const response = await fetch('../gebiete.json');
			if (!response.ok) return;
			daten = await response.json();
		} catch (_) {
			return;
		}
		if (!daten || !Array.isArray(daten.regionen) || !daten.regionen.length) return;
		const box = $('gebiete');
		const selRegion = $('sel-region');
		const selGebiet = $('sel-gebiet');
		const selUnter = $('sel-untergebiet');
		let aktuell = null;
		for (const region of daten.regionen) {
			for (const gebiet of region.gebiete || []) {
				for (const unter of gebiet.untergebiete || []) {
					if (unter.pfad === slug) aktuell = { region, gebiet, unter };
				}
			}
		}
		if (!aktuell) {
			const region = daten.regionen[0];
			aktuell = { region, gebiet: (region.gebiete || [])[0], unter: null };
		}
		const fuelle = (select, namen, wert) => {
			select.innerHTML = '';
			for (const name of namen) {
				const option = document.createElement('option');
				option.value = name;
				option.textContent = name;
				select.append(option);
			}
			if (wert) select.value = wert;
		};
		const gebieteVon = (region) => (region.gebiete || []).map((gebiet) => gebiet.name);
		const unterVon = (region, name) => {
			const gebiet = (region.gebiete || []).find((entry) => entry.name === name);
			return (gebiet && gebiet.untergebiete) || [];
		};
		const gehe = (unter) => {
			if (!unter || !unter.pfad || unter.pfad === slug) return;
			location.href = '../' + unter.pfad + '/';
		};
		const setzeGebiet = (region, name, unterName) => {
			fuelle(selGebiet, gebieteVon(region), name);
			const unter = unterVon(region, selGebiet.value);
			fuelle(selUnter, unter.map((entry) => entry.name), unterName);
		};
		fuelle(selRegion, daten.regionen.map((region) => region.name), aktuell.region.name);
		const startGebiet = aktuell.gebiet ? aktuell.gebiet.name : gebieteVon(aktuell.region)[0];
		setzeGebiet(aktuell.region, startGebiet, aktuell.unter && aktuell.unter.name);
		selRegion.addEventListener('change', () => {
			const region = daten.regionen.find((entry) => entry.name === selRegion.value);
			if (!region) return;
			const erstesGebiet = (region.gebiete || [])[0];
			const erstesUnter = erstesGebiet && (erstesGebiet.untergebiete || [])[0];
			setzeGebiet(region, gebieteVon(region)[0]);
			gehe(erstesUnter);
		});
		selGebiet.addEventListener('change', () => {
			const region = daten.regionen.find((entry) => entry.name === selRegion.value);
			if (!region) return;
			const unter = unterVon(region, selGebiet.value);
			fuelle(selUnter, unter.map((entry) => entry.name));
			gehe(unter[0]);
		});
		selUnter.addEventListener('change', () => {
			const region = daten.regionen.find((entry) => entry.name === selRegion.value);
			if (!region) return;
			const unter = unterVon(region, selGebiet.value);
			gehe(unter.find((entry) => entry.name === selUnter.value));
		});
		box.hidden = false;
	}

	/* ---- 2D ---------------------------------------------------------------- */

	const view = { scale: 1, fitScale: 1, tx: 0, ty: 0, dragging: null, moved: false };

	function setup2d() {
		el.welt2d.style.width = state.meta.texture.width + 'px';
		el.welt2d.style.height = state.meta.texture.height + 'px';

		$('einpassen2d').addEventListener('click', () => { fit2d(); });
		$('bildwahl').addEventListener('change', (event) => {
			state.image = event.target.value;
			el.bild2d.src = state.image + '.webp';
		});
		$('namen').addEventListener('change', (event) => {
			el.marker2d.classList.toggle('namen', event.target.checked);
		});
		$('namen3d').addEventListener('change', (event) => {
			el.marker3d.classList.toggle('namen', event.target.checked);
		});
		$('landmarken').addEventListener('change', () => {
			state.showLandmarks = $('landmarken').checked;
			$('landmarken3d').checked = state.showLandmarks;
			applyVisibility();
		});
		$('geber').addEventListener('change', () => {
			state.showGivers = $('geber').checked;
			$('geber3d').checked = state.showGivers;
			applyVisibility();
		});

		el.buehne2d.addEventListener('pointerdown', (event) => {
			if (event.button !== 0 || event.target.closest('.marker')) return;
			event.preventDefault();
			view.dragging = { x: event.clientX, y: event.clientY, tx: view.tx, ty: view.ty };
			el.buehne2d.setPointerCapture(event.pointerId);
		});
		el.buehne2d.addEventListener('pointermove', (event) => {
			if (!view.dragging) return;
			view.tx = view.dragging.tx + event.clientX - view.dragging.x;
			view.ty = view.dragging.ty + event.clientY - view.dragging.y;
			view.moved = true;
			apply2d();
		});
		const end = (event) => {
			if (!view.dragging) return;
			view.dragging = null;
			try { el.buehne2d.releasePointerCapture(event.pointerId); } catch (_) {}
		};
		el.buehne2d.addEventListener('pointerup', end);
		el.buehne2d.addEventListener('pointercancel', end);

		el.buehne2d.addEventListener('wheel', (event) => {
			event.preventDefault();
			const rect = el.buehne2d.getBoundingClientRect();
			const cx = event.clientX - rect.left;
			const cy = event.clientY - rect.top;
			const factor = Math.exp(-event.deltaY * 0.0015);
			const next = clamp(view.scale * factor, view.fitScale * 0.35, view.fitScale * 8);
			view.tx = cx - (cx - view.tx) * (next / view.scale);
			view.ty = cy - (cy - view.ty) * (next / view.scale);
			view.scale = next;
			view.moved = true;
			apply2d();
		}, { passive: false });

		el.buehne2d.addEventListener('dblclick', (event) => {
			if (event.target.closest('.marker')) return;
			fit2d();
		});
	}

	function fit2d() {
		const rect = el.buehne2d.getBoundingClientRect();
		const iw = state.meta.texture.width;
		const ih = state.meta.texture.height;
		const s = Math.min(rect.width / iw, rect.height / ih) * 0.94;
		view.fitScale = s || 0.1;
		view.scale = view.fitScale;
		view.tx = (rect.width - iw * s) / 2;
		view.ty = (rect.height - ih * s) / 2;
		view.moved = false;
		apply2d();
	}

	function apply2d() {
		const iw = state.meta.texture.width;
		const ih = state.meta.texture.height;
		el.welt2d.style.transform = 'translate(' + view.tx + 'px,' + view.ty + 'px) scale(' + view.scale + ')';
		el.marker2d.classList.toggle('zoom-labels', view.scale > view.fitScale * 1.35);
		for (const item of state.all) {
			const sx = view.tx + item.mx * iw * view.scale;
			const sy = view.ty + item.mz * ih * view.scale;
			item.el2d.style.left = sx + 'px';
			item.el2d.style.top = sy + 'px';
		}
	}

	function applyVisibility() {
		for (const layer of [el.marker2d, el.marker3d]) {
			layer.classList.toggle('versteckt-landmarken', !state.showLandmarks);
			layer.classList.toggle('versteckt-geber', !state.showGivers);
		}
	}

	/* ---- 3D ---------------------------------------------------------------- */

	const cam = { yaw: 0, pitch: 0.6, dist: 20, target: [0, 0, 0], ortho: false, orthoZoom: 1 };
	let gl = null;
	let program = null;
	let locations = {};
	let buffers = {};
	let objectProgram = null;
	let objectLocations = {};
	let objectBuffers = {};
	let objectIndexCount = 0;
	let objectPositions = null;
	let objectLocalHeights = null;
	let objectPlace = null;
	let indexCount = 0;
	let texture = null;
	let textureReady = false;
	let extX = 0;
	let extZ = 0;
	let gridW = 0;
	let gridH = 0;

	function setup3d() {
		gl = el.szene.getContext('webgl2', { antialias: true, preserveDrawingBuffer: true });
		if (!gl) {
			el.leer3d.hidden = false;
			return false;
		}
		const vertex = [
			'#version 300 es',
			'in vec3 aPos; in vec3 aNormal; in vec2 aUV;',
			'uniform mat4 uMVP;',
			'out vec3 vNormal; out vec2 vUV;',
			'void main() { vNormal = aNormal; vUV = aUV; gl_Position = uMVP * vec4(aPos, 1.0); }',
		].join('\n');
		const fragment = [
			'#version 300 es',
			'precision highp float;',
			'in vec3 vNormal; in vec2 vUV;',
			'uniform sampler2D uTex; uniform vec3 uLight;',
			'out vec4 outColor;',
			'void main() {',
			'  vec3 n = normalize(vNormal);',
			'  float d = max(dot(n, normalize(uLight)), 0.0);',
			'  vec3 c = texture(uTex, vUV).rgb;',
			'  outColor = vec4(c * (0.50 + 0.65 * d) + vec3(0.02, 0.02, 0.03), 1.0);',
			'}',
		].join('\n');
		const vs = compile(gl.VERTEX_SHADER, vertex);
		const fs = compile(gl.FRAGMENT_SHADER, fragment);
		if (!vs || !fs) return false;
		program = gl.createProgram();
		gl.attachShader(program, vs);
		gl.attachShader(program, fs);
		gl.linkProgram(program);
		if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
			console.error('Program link failed: ' + gl.getProgramInfoLog(program));
			return false;
		}
		locations = {
			pos: gl.getAttribLocation(program, 'aPos'),
			normal: gl.getAttribLocation(program, 'aNormal'),
			uv: gl.getAttribLocation(program, 'aUV'),
			mvp: gl.getUniformLocation(program, 'uMVP'),
			tex: gl.getUniformLocation(program, 'uTex'),
			light: gl.getUniformLocation(program, 'uLight'),
		};
		buildGeometry();
		loadTexture('terrain.webp');
		setupObject();
		fit3d();

		$('einpassen3d').addEventListener('click', () => { fit3d(); });
		$('draufsicht').addEventListener('click', () => { cam.ortho = true; cam.orthoZoom = 1; cam.yaw = 0; });
		$('norden').addEventListener('click', () => { cam.ortho = false; cam.yaw = 0; cam.pitch = 0.6; });
		$('ueberhoehung').addEventListener('input', (event) => {
			state.exagg = Number(event.target.value);
			$('ueberhoehung-wert').textContent = state.exagg.toFixed(1).replace('.', ',') + '×';
			updateGeometry();
			applyObjectGround();
			cam.target[1] = (state.meta.height.max - state.meta.height.min) * state.meta.height.verticalScale * state.exagg / 2;
		});
		$('landmarken3d').addEventListener('change', () => {
			state.showLandmarks = $('landmarken3d').checked;
			$('landmarken').checked = state.showLandmarks;
			applyVisibility();
		});
		$('geber3d').addEventListener('change', () => {
			state.showGivers = $('geber3d').checked;
			$('geber').checked = state.showGivers;
			applyVisibility();
		});
		$('objekt').addEventListener('change', () => {
			state.objectVisible = $('objekt').checked;
		});
		$('verdeckung').addEventListener('change', () => {
			state.occludeMarkers = $('verdeckung').checked;
		});
		el.buehne3d.addEventListener('contextmenu', (event) => event.preventDefault());
		el.buehne3d.addEventListener('pointerdown', (event) => {
			event.preventDefault();
			if (!event.target.closest('.marker')) schliesseMarker();
			cam.drag = {
				x: event.clientX, y: event.clientY,
				pan: event.button === 2 || event.shiftKey,
				yaw: cam.yaw, pitch: cam.pitch,
				target: cam.target.slice(),
				marker: event.target.closest('.marker'),
				moved: false,
			};
			el.buehne3d.setPointerCapture(event.pointerId);
		});
		el.buehne3d.addEventListener('pointermove', (event) => {
			if (!cam.drag) return;
			const dx = event.clientX - cam.drag.x;
			const dy = event.clientY - cam.drag.y;
			if (Math.hypot(dx, dy) > 3) cam.drag.moved = true;
			if (cam.drag.pan) {
				const right = [Math.cos(cam.drag.yaw), 0, -Math.sin(cam.drag.yaw)];
				const forward = [-Math.sin(cam.drag.yaw), 0, -Math.cos(cam.drag.yaw)];
				const s = cam.dist * 0.0013;
				cam.target[0] = cam.drag.target[0] - right[0] * dx * s - forward[0] * dy * s;
				cam.target[2] = cam.drag.target[2] - right[2] * dx * s - forward[2] * dy * s;
			} else {
				cam.ortho = false;
				cam.yaw = cam.drag.yaw - dx * 0.007;
				cam.pitch = clamp(cam.drag.pitch + dy * 0.007, 0.05, 1.553);
			}
		});
		const end = (event) => {
			const drag = cam.drag;
			cam.drag = null;
			try { el.buehne3d.releasePointerCapture(event.pointerId); } catch (_) {}
			if (drag && event.type === 'pointerup' && !drag.moved && drag.marker) {
				const item = state.all.find((entry) => entry.el3d === drag.marker);
				if (item) zeigeMarker(item, drag.marker);
			}
		};
		el.buehne3d.addEventListener('pointerup', end);
		el.buehne3d.addEventListener('pointercancel', end);
		el.buehne3d.addEventListener('wheel', (event) => {
			event.preventDefault();
			if (cam.ortho) {
				cam.orthoZoom = clamp(cam.orthoZoom * Math.exp(event.deltaY * 0.0016), 0.12, 8);
			} else {
				cam.dist = clamp(cam.dist * Math.exp(event.deltaY * 0.0016), 0.6, 80);
			}
		}, { passive: false });

		const keys = new Set();
		const editable = (target) => target && /INPUT|SELECT|TEXTAREA/.test(target.tagName || '');
		window.addEventListener('keydown', (event) => {
			if (state.mode !== '3d' || editable(event.target)) return;
			const key = event.key.toLowerCase();
			if (key === 'shift' || 'wasdqe'.includes(key)) {
				keys.add(key);
				event.preventDefault();
			}
		});
		window.addEventListener('keyup', (event) => {
			keys.delete(event.key.toLowerCase());
		});
		window.addEventListener('blur', () => keys.clear());
		state.keys = keys;

		requestAnimationFrame(loop);
		return true;
	}

	function compile(type, source) {
		const shader = gl.createShader(type);
		gl.shaderSource(shader, source);
		gl.compileShader(shader);
		if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
			console.error('Shader compile failed: ' + gl.getShaderInfoLog(shader));
			return null;
		}
		return shader;
	}

	function buildGeometry() {
		gridW = state.meta.grid.width;
		gridH = state.meta.grid.height;
		extX = state.meta.frame.east - state.meta.frame.west;
		extZ = state.meta.frame.north - state.meta.frame.south;
		const count = gridW * gridH;
		const positions = new Float32Array(count * 3);
		const normals = new Float32Array(count * 3);
		const uvs = new Float32Array(count * 2);
		for (let row = 0; row < gridH; row += 1) {
			for (let col = 0; col < gridW; col += 1) {
				const i = row * gridW + col;
				uvs[i * 2] = col / (gridW - 1);
				uvs[i * 2 + 1] = 1 - row / (gridH - 1);
			}
		}
		const indices = new Uint32Array((gridW - 1) * (gridH - 1) * 6);
		let k = 0;
		for (let row = 0; row < gridH - 1; row += 1) {
			for (let col = 0; col < gridW - 1; col += 1) {
				const a = row * gridW + col;
				const b = a + 1;
				const c = a + gridW;
				const d = c + 1;
				indices[k++] = a; indices[k++] = c; indices[k++] = b;
				indices[k++] = b; indices[k++] = c; indices[k++] = d;
			}
		}
		indexCount = indices.length;
		buffers.pos = gl.createBuffer();
		gl.bindBuffer(gl.ARRAY_BUFFER, buffers.pos);
		gl.bufferData(gl.ARRAY_BUFFER, positions, gl.DYNAMIC_DRAW);
		buffers.normal = gl.createBuffer();
		gl.bindBuffer(gl.ARRAY_BUFFER, buffers.normal);
		gl.bufferData(gl.ARRAY_BUFFER, normals, gl.DYNAMIC_DRAW);
		buffers.uv = gl.createBuffer();
		gl.bindBuffer(gl.ARRAY_BUFFER, buffers.uv);
		gl.bufferData(gl.ARRAY_BUFFER, uvs, gl.STATIC_DRAW);
		buffers.index = gl.createBuffer();
		gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, buffers.index);
		gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, indices, gl.STATIC_DRAW);
		updateGeometry();
	}

	function updateGeometry() {
		const meta = state.meta;
		const count = gridW * gridH;
		const base = meta.height.base;
		const vertical = meta.height.verticalScale * state.exagg;
		const positions = new Float32Array(count * 3);
		const normals = new Float32Array(count * 3);
		const stepX = extX / (gridW - 1);
		const stepZ = extZ / (gridH - 1);
		for (let row = 0; row < gridH; row += 1) {
			for (let col = 0; col < gridW; col += 1) {
				const i = row * gridW + col;
				const h = state.heights[i];
				positions[i * 3] = (col / (gridW - 1) - 0.5) * extX;
				positions[i * 3 + 1] = (h - base) * vertical;
				positions[i * 3 + 2] = (row / (gridH - 1) - 0.5) * extZ;
				const r0 = Math.max(row - 1, 0);
				const r1 = Math.min(row + 1, gridH - 1);
				const c0 = Math.max(col - 1, 0);
				const c1 = Math.min(col + 1, gridW - 1);
				const gx = (state.heights[row * gridW + c1] - state.heights[row * gridW + c0]) * vertical / ((c1 - c0) * stepX);
				const gz = (state.heights[r1 * gridW + col] - state.heights[r0 * gridW + col]) * vertical / ((r1 - r0) * stepZ);
				const n = Math.sqrt(gx * gx + 1 + gz * gz) || 1;
				normals[i * 3] = -gx / n;
				normals[i * 3 + 1] = 1 / n;
				normals[i * 3 + 2] = -gz / n;
			}
		}
		gl.bindBuffer(gl.ARRAY_BUFFER, buffers.pos);
		gl.bufferSubData(gl.ARRAY_BUFFER, 0, positions);
		gl.bindBuffer(gl.ARRAY_BUFFER, buffers.normal);
		gl.bufferSubData(gl.ARRAY_BUFFER, 0, normals);
	}

	function loadTexture(url) {
		const image = new Image();
		image.onload = () => {
			texture = gl.createTexture();
			gl.bindTexture(gl.TEXTURE_2D, texture);
			gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
			gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, image);
			gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
			gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
			gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
			gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
			gl.generateMipmap(gl.TEXTURE_2D);
			textureReady = true;
		};
		image.onerror = () => fail('Geländetextur konnte nicht geladen werden.');
		image.src = url;
	}

	function setupObject() {
		if (!state.object) return;
		const vertexShader = [
			'#version 300 es',
			'in vec3 aPos; in vec3 aNormal;',
			'uniform mat4 uMVP;',
			'out vec3 vNormal;',
			'void main() { vNormal = aNormal; gl_Position = uMVP * vec4(aPos, 1.0); }',
		].join('\n');
		const fragmentShader = [
			'#version 300 es',
			'precision highp float;',
			'in vec3 vNormal;',
			'out vec4 outColor;',
			'void main() {',
			'  vec3 n = normalize(vNormal);',
			'  float d = max(dot(n, normalize(vec3(-0.45, 0.78, -0.4))), 0.0);',
			'  outColor = vec4(vec3(0.56, 0.58, 0.50) * (0.35 + 0.65 * d), 1.0);',
			'}',
		].join('\n');
		const vs = compile(gl.VERTEX_SHADER, vertexShader);
		const fs = compile(gl.FRAGMENT_SHADER, fragmentShader);
		if (!vs || !fs) return;
		objectProgram = gl.createProgram();
		gl.attachShader(objectProgram, vs);
		gl.attachShader(objectProgram, fs);
		gl.linkProgram(objectProgram);
		if (!gl.getProgramParameter(objectProgram, gl.LINK_STATUS)) return;
		objectLocations = {
			pos: gl.getAttribLocation(objectProgram, 'aPos'),
			normal: gl.getAttribLocation(objectProgram, 'aNormal'),
			mvp: gl.getUniformLocation(objectProgram, 'uMVP'),
		};

		const meta = state.object.meta;
		const raw = state.object.buffer;
		const count = meta.vertexCount;
		const indexCount = meta.indexCount;
		const posBytes = meta.bytes.positions;
		const uvBytes = meta.bytes.uvs;
		const positions = new Float32Array(raw, 0, count * 3);
		const indices = new Uint16Array(raw, posBytes + uvBytes, indexCount);
		const bounds = meta.bounds;
		const cx = (bounds[0][0] + bounds[1][0]) / 2;
		const cy = (bounds[0][1] + bounds[1][1]) / 2;
		const minZ = bounds[0][2];
		// The sample mesh is tiny compared with the landscape frame. Scale it
		// far beyond real size so that it is recognisable in the prototype and
		// put it on the landmark closest to the middle of the map.
		const scale = Math.max(extX, extZ) * 0.012;
		const yaw = 0.7;
		let spot = null;
		for (const item of state.all) {
			if (item.kind !== 'landmark') continue;
			const distance = Math.hypot(item.mx - 0.5, item.mz - 0.5);
			if (!spot || distance < spot.distance) spot = { item, distance };
		}
		const placeX = spot ? (spot.item.mx - 0.5) * extX : 0;
		const placeZ = spot ? (spot.item.mz - 0.5) * extZ : 0;
		if (!Number.isFinite(terrainYAt(placeX, placeZ))) return;
		const cos = Math.cos(yaw);
		const sin = Math.sin(yaw);

		const scenePositions = new Float32Array(count * 3);
		const localHeights = new Float32Array(count);
		const normals = new Float32Array(count * 3);
		for (let i = 0; i < count; i += 1) {
			const ox = positions[i * 3];
			const oy = positions[i * 3 + 1];
			const oz = positions[i * 3 + 2];
			const dx = (ox - cx) * scale;
			const dz = (oy - cy) * scale;
			scenePositions[i * 3] = placeX + dx * cos - dz * sin;
			localHeights[i] = (oz - minZ) * scale;
			scenePositions[i * 3 + 1] = localHeights[i];
			scenePositions[i * 3 + 2] = placeZ + dx * sin + dz * cos;
		}
		for (let t = 0; t < indices.length; t += 3) {
			const ia = indices[t];
			const ib = indices[t + 1];
			const ic = indices[t + 2];
			const ax = scenePositions[ia * 3], ay = scenePositions[ia * 3 + 1], az = scenePositions[ia * 3 + 2];
			const bx = scenePositions[ib * 3], by = scenePositions[ib * 3 + 1], bz = scenePositions[ib * 3 + 2];
			const cx2 = scenePositions[ic * 3], cy2 = scenePositions[ic * 3 + 1], cz2 = scenePositions[ic * 3 + 2];
			const ux = bx - ax, uy = by - ay, uz = bz - az;
			const vx = cx2 - ax, vy = cy2 - ay, vz = cz2 - az;
			const nx = uy * vz - uz * vy;
			const ny = uz * vx - ux * vz;
			const nz = ux * vy - uy * vx;
			for (const index of [ia, ib, ic]) {
				normals[index * 3] += nx;
				normals[index * 3 + 1] += ny;
				normals[index * 3 + 2] += nz;
			}
		}
		for (let i = 0; i < count; i += 1) {
			const nx = normals[i * 3], ny = normals[i * 3 + 1], nz = normals[i * 3 + 2];
			const n = Math.hypot(nx, ny, nz) || 1;
			normals[i * 3] = nx / n;
			normals[i * 3 + 1] = ny / n;
			normals[i * 3 + 2] = nz / n;
		}
		objectIndexCount = indexCount;
		objectPositions = scenePositions;
		objectLocalHeights = localHeights;
		objectPlace = [placeX, placeZ];
		objectBuffers.pos = gl.createBuffer();
		gl.bindBuffer(gl.ARRAY_BUFFER, objectBuffers.pos);
		gl.bufferData(gl.ARRAY_BUFFER, scenePositions, gl.DYNAMIC_DRAW);
		objectBuffers.normal = gl.createBuffer();
		gl.bindBuffer(gl.ARRAY_BUFFER, objectBuffers.normal);
		gl.bufferData(gl.ARRAY_BUFFER, normals, gl.STATIC_DRAW);
		objectBuffers.index = gl.createBuffer();
		gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, objectBuffers.index);
		gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, indices, gl.STATIC_DRAW);
		applyObjectGround();
	}

	// Keep the sample object on the surface when the exaggeration changes.
	function applyObjectGround() {
		if (!objectPositions || !objectPlace) return;
		const ground = terrainYAt(objectPlace[0], objectPlace[1]);
		if (!Number.isFinite(ground)) return;
		for (let i = 0; i < objectLocalHeights.length; i += 1) {
			objectPositions[i * 3 + 1] = ground + objectLocalHeights[i];
		}
		gl.bindBuffer(gl.ARRAY_BUFFER, objectBuffers.pos);
		gl.bufferSubData(gl.ARRAY_BUFFER, 0, objectPositions);
	}

	function fit3d() {
		const maxY = (state.meta.height.max - state.meta.height.min) * state.meta.height.verticalScale * state.exagg;
		cam.target = [0, maxY / 2, 0];
		const fov = 45 * Math.PI / 180;
		cam.dist = Math.max(extX, extZ) / (2 * Math.tan(fov / 2)) * 1.2;
		cam.pitch = 0.6;
		cam.yaw = 0;
		cam.ortho = false;
		cam.orthoZoom = 1;
	}

	function eye() {
		const cp = Math.cos(cam.pitch);
		return [
			cam.target[0] + cam.dist * Math.sin(cam.yaw) * cp,
			cam.target[1] + cam.dist * Math.sin(cam.pitch),
			cam.target[2] + cam.dist * Math.cos(cam.yaw) * cp,
		];
	}

	function cameraMatrices(pixelW, pixelH) {
		if (cam.ortho) {
			const span = Math.max(extX, extZ) * 1.08 * cam.orthoZoom;
			const aspect = pixelW / Math.max(pixelH, 1);
			let halfW;
			let halfH;
			if (aspect >= 1) {
				halfH = span / 2;
				halfW = Math.max(halfH * aspect, extX / 2 * 1.05);
				halfH = halfW / aspect;
			} else {
				halfW = span / 2;
				halfH = Math.max(halfW / aspect, extZ / 2 * 1.05);
				halfW = halfH * aspect;
			}
			const eyePos = [cam.target[0], cam.target[1] + Math.max(cam.dist, 10), cam.target[2]];
			const viewMatrix = lookAt(eyePos, cam.target, [0, 0, -1]);
			const proj = orthographic(-halfW, halfW, -halfH, halfH, 0.1, 200);
			return { viewMatrix, proj, mvp: multiply(proj, viewMatrix) };
		}
		const viewMatrix = lookAt(eye(), cam.target, [0, 1, 0]);
		const proj = perspective(45 * Math.PI / 180, pixelW / Math.max(pixelH, 1), 0.1, 200);
		return { viewMatrix, proj, mvp: multiply(proj, viewMatrix) };
	}

	function render3d() {
		const width = el.szene.clientWidth;
		const height = el.szene.clientHeight;
		const dpr = Math.min(window.devicePixelRatio || 1, 2);
		const pixelW = Math.max(1, Math.round(width * dpr));
		const pixelH = Math.max(1, Math.round(height * dpr));
		if (el.szene.width !== pixelW || el.szene.height !== pixelH) {
			el.szene.width = pixelW;
			el.szene.height = pixelH;
		}
		gl.viewport(0, 0, pixelW, pixelH);
		gl.clearColor(0.043, 0.047, 0.054, 1);
		gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
		if (!textureReady) return null;
		gl.enable(gl.DEPTH_TEST);
		gl.disable(gl.CULL_FACE);
		gl.useProgram(program);
		const { mvp } = cameraMatrices(pixelW, pixelH);
		gl.uniformMatrix4fv(locations.mvp, false, mvp);
		gl.uniform3fv(locations.light, normalize([-0.5, 0.72, -0.48]));
		gl.activeTexture(gl.TEXTURE0);
		gl.bindTexture(gl.TEXTURE_2D, texture);
		gl.uniform1i(locations.tex, 0);
		gl.bindBuffer(gl.ARRAY_BUFFER, buffers.pos);
		gl.enableVertexAttribArray(locations.pos);
		gl.vertexAttribPointer(locations.pos, 3, gl.FLOAT, false, 0, 0);
		gl.bindBuffer(gl.ARRAY_BUFFER, buffers.normal);
		gl.enableVertexAttribArray(locations.normal);
		gl.vertexAttribPointer(locations.normal, 3, gl.FLOAT, false, 0, 0);
		gl.bindBuffer(gl.ARRAY_BUFFER, buffers.uv);
		gl.enableVertexAttribArray(locations.uv);
		gl.vertexAttribPointer(locations.uv, 2, gl.FLOAT, false, 0, 0);
		gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, buffers.index);
		gl.drawElements(gl.TRIANGLES, indexCount, gl.UNSIGNED_INT, 0);
		if (state.objectVisible && objectProgram && objectIndexCount) {
			gl.useProgram(objectProgram);
			gl.uniformMatrix4fv(objectLocations.mvp, false, mvp);
			gl.bindBuffer(gl.ARRAY_BUFFER, objectBuffers.pos);
			gl.enableVertexAttribArray(objectLocations.pos);
			gl.vertexAttribPointer(objectLocations.pos, 3, gl.FLOAT, false, 0, 0);
			gl.bindBuffer(gl.ARRAY_BUFFER, objectBuffers.normal);
			gl.enableVertexAttribArray(objectLocations.normal);
			gl.vertexAttribPointer(objectLocations.normal, 3, gl.FLOAT, false, 0, 0);
			gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, objectBuffers.index);
			gl.drawElements(gl.TRIANGLES, objectIndexCount, gl.UNSIGNED_SHORT, 0);
		}
		return mvp;
	}

	function update3dMarkers(mvp) {
		const width = el.szene.clientWidth;
		const height = el.szene.clientHeight;
		const meta = state.meta;
		const base = meta.height.base;
		const vertical = meta.height.verticalScale * state.exagg;
		for (const item of state.all) {
			const x = (item.mx - 0.5) * extX;
			const z = (item.mz - 0.5) * extZ;
			const h = sampleHeight(item.mx, item.mz);
			const y = (h - base) * vertical + 0.02;
			const hidden = isOccluded(x, y, z);
			const clip = transform(mvp, [x, y, z, 1]);
			if (hidden || clip[3] <= 0) {
				item.el3d.style.display = 'none';
				continue;
			}
			const nx = clip[0] / clip[3];
			const ny = clip[1] / clip[3];
			if (nx < -1.1 || nx > 1.1 || ny < -1.1 || ny > 1.1) {
				item.el3d.style.display = 'none';
				continue;
			}
			item.el3d.style.display = '';
			item.el3d.style.left = ((nx * 0.5 + 0.5) * width) + 'px';
			item.el3d.style.top = ((0.5 - ny * 0.5) * height) + 'px';
		}
	}

	function sampleHeight(mx, mz) {
		const x = clamp(mx, 0, 1) * (gridW - 1);
		const y = clamp(mz, 0, 1) * (gridH - 1);
		const x0 = Math.floor(x);
		const y0 = Math.floor(y);
		const x1 = Math.min(x0 + 1, gridW - 1);
		const y1 = Math.min(y0 + 1, gridH - 1);
		const fx = x - x0;
		const fy = y - y0;
		const h00 = state.heights[y0 * gridW + x0];
		const h10 = state.heights[y0 * gridW + x1];
		const h01 = state.heights[y1 * gridW + x0];
		const h11 = state.heights[y1 * gridW + x1];
		return (h00 * (1 - fx) + h10 * fx) * (1 - fy) + (h01 * (1 - fx) + h11 * fx) * fy;
	}

	function terrainYAt(wx, wz) {
		if (!extX || !extZ) return -Infinity;
		const mx = wx / extX + 0.5;
		const mz = wz / extZ + 0.5;
		if (mx < 0 || mx > 1 || mz < 0 || mz > 1) return -Infinity;
		const h = sampleHeight(mx, mz);
		return (h - state.meta.height.base) * state.meta.height.verticalScale * state.exagg;
	}

	function isOccluded(x, y, z) {
		if (!state.occludeMarkers || cam.ortho) return false;
		const camera = eye();
		for (let t = 0.05; t < 0.96; t += 0.05) {
			const sx = camera[0] + (x - camera[0]) * t;
			const sy = camera[1] + (y - camera[1]) * t;
			const sz = camera[2] + (z - camera[2]) * t;
			const terrain = terrainYAt(sx, sz);
			if (terrain > sy + 0.02) return true;
		}
		return false;
	}

	let lastFrame = performance.now();
	function loop(now) {
		const dt = Math.min(Math.max((now - lastFrame) / 1000, 0), 0.1);
		lastFrame = now;
		if (state.mode === '3d') {
			el.szene.dataset.dist = cam.dist.toFixed(3);
			moveCamera(dt);
			if (program && textureReady) {
				const mvp = render3d();
				if (mvp) update3dMarkers(mvp);
			}
		}
		requestAnimationFrame(loop);
	}

	function moveCamera(dt) {
		if (!state.keys || !state.keys.size) return;
		const speed = Math.max(0.35, cam.dist * 0.5) * (state.keys.has('shift') ? 2.2 : 1);
		const forward = [-Math.sin(cam.yaw), -Math.cos(cam.yaw)];
		const right = [Math.cos(cam.yaw), -Math.sin(cam.yaw)];
		let dx = 0;
		let dz = 0;
		if (state.keys.has('w')) { dx += forward[0]; dz += forward[1]; }
		if (state.keys.has('s')) { dx -= forward[0]; dz -= forward[1]; }
		if (state.keys.has('d')) { dx += right[0]; dz += right[1]; }
		if (state.keys.has('a')) { dx -= right[0]; dz -= right[1]; }
		const length = Math.hypot(dx, dz);
		if (length > 0) {
			cam.target[0] += dx / length * speed * dt;
			cam.target[2] += dz / length * speed * dt;
		}
		if (state.keys.has('e')) cam.target[1] += speed * dt;
		if (state.keys.has('q')) cam.target[1] -= speed * dt;
	}

	/* ---- modes and chrome ---------------------------------------------- */

	function setMode(mode) {
		state.mode = mode;
		schliesseMarker();
		for (const tab of document.querySelectorAll('[data-modus]')) {
			tab.setAttribute('aria-selected', tab.dataset.modus === mode ? 'true' : 'false');
		}
		el.buehne2d.hidden = mode !== 'relief';
		el.buehne3d.hidden = mode !== '3d';
		el.marker2d.hidden = mode !== 'relief';
		el.marker3d.hidden = mode !== '3d';
		for (const group of document.querySelectorAll('[data-fuer]')) {
			group.hidden = group.dataset.fuer !== mode;
		}
		if (mode === 'relief' && !view.moved) {
			fit2d();
		}
		updateStatus();
	}

	function updateStatus() {
		if (!state.meta) return;
		const m = state.meta;
		const labels = m.layerLabels || ['Landmarken', 'Questgeber'];
		const parts = [
			m.markers.landmarks + ' ' + labels[0],
			m.markers.givers + ' ' + labels[1],
			'Gelände ' + m.texture.present + '/' + m.texture.total,
			'Höhen ' + m.heights.present + '/' + m.heights.total,
			'Frame ' + m.frame.west.toFixed(1) + '…' + m.frame.east.toFixed(1) + ' E, ' + m.frame.south.toFixed(1) + '…' + m.frame.north.toFixed(1) + ' N',
			'Stand ' + m.terrainStand,
		];
		if (state.object) parts.push('Beispielobjekt ' + state.object.meta.mesh);
		el.status.textContent = parts.filter(Boolean).join(' · ');
	}

	/* ---- small matrix helpers ------------------------------------------ */

	function normalize(v) {
		const n = Math.hypot(v[0], v[1], v[2]) || 1;
		return [v[0] / n, v[1] / n, v[2] / n];
	}
	function cross(a, b) {
		return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
	}
	function dot(a, b) {
		return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
	}
	function multiply(a, b) {
		const out = new Float32Array(16);
		for (let col = 0; col < 4; col += 1) {
			for (let row = 0; row < 4; row += 1) {
				let sum = 0;
				for (let k = 0; k < 4; k += 1) sum += a[k * 4 + row] * b[col * 4 + k];
				out[col * 4 + row] = sum;
			}
		}
		return out;
	}
	function lookAt(eyePos, center, up) {
		const z = normalize([eyePos[0] - center[0], eyePos[1] - center[1], eyePos[2] - center[2]]);
		const x = normalize(cross(up, z));
		const y = cross(z, x);
		return new Float32Array([
			x[0], y[0], z[0], 0,
			x[1], y[1], z[1], 0,
			x[2], y[2], z[2], 0,
			-dot(x, eyePos), -dot(y, eyePos), -dot(z, eyePos), 1,
		]);
	}
	function perspective(fovy, aspect, near, far) {
		const f = 1 / Math.tan(fovy / 2);
		return new Float32Array([
			f / aspect, 0, 0, 0,
			0, f, 0, 0,
			0, 0, (far + near) / (near - far), -1,
			0, 0, (2 * far * near) / (near - far), 0,
		]);
	}
	function orthographic(left, right, bottom, top, near, far) {
		return new Float32Array([
			2 / (right - left), 0, 0, 0,
			0, 2 / (top - bottom), 0, 0,
			0, 0, -2 / (far - near), 0,
			-(right + left) / (right - left),
			-(top + bottom) / (top - bottom),
			-(far + near) / (far - near), 1,
		]);
	}
	function transform(m, v) {
		return [
			m[0] * v[0] + m[4] * v[1] + m[8] * v[2] + m[12] * v[3],
			m[1] * v[0] + m[5] * v[1] + m[9] * v[2] + m[13] * v[3],
			m[2] * v[0] + m[6] * v[1] + m[10] * v[2] + m[14] * v[3],
			m[3] * v[0] + m[7] * v[1] + m[11] * v[2] + m[15] * v[3],
		];
	}

	/* ---- tabs ----------------------------------------------------------- */

	for (const tab of document.querySelectorAll('[data-modus]')) {
		tab.addEventListener('click', () => {
			if (tab.disabled) return;
			setMode(tab.dataset.modus);
		});
	}

	window.addEventListener('resize', () => {
		if (!state.meta) return;
		if (state.mode === 'relief' && !view.moved) fit2d();
	});

	boot();
})();
